"""Checagens do ETL sobre a amostra sintética tests/amostra_microdados.csv.

Pressupõe o banco já carregado pelo workflow .github/workflows/ci.yml
(schemas, staging, dimensões, fato e Data Mart). Conexão pelas variáveis DB_*.
"""

import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from config import database_url  # noqa: E402

ENGINE = create_engine(database_url())
DIMENSOES = ["dim_localidade", "dim_perfil_paciente", "dim_classificacao",
             "dim_sintomas", "dim_comorbidade", "dim_teste"]


def valor(sql, **params):
    with ENGINE.connect() as conn:
        return conn.execute(text(sql), params).scalar()


@pytest.mark.parametrize("data, esperado", [
    ("2019-12-29", 202001),  # domingo: começa a SE 1 de 2020
    ("2020-01-01", 202001),
    ("2020-12-31", 202053),
    ("2021-01-01", 202053),  # ainda é a SE 53 de 2020
    ("2021-01-02", 202053),
    ("2021-01-03", 202101),  # domingo: SE 1 de 2021
    ("2022-01-01", 202152),
    ("2022-01-02", 202201),
    ("2024-01-01", 202401),  # SE 1 de 2024 começou em 31/12/2023
])
def test_semana_epidemiologica(data, esperado):
    assert valor("SELECT dw.sk_semana_epi(CAST(:d AS DATE))", d=data) == esperado


def test_dim_tempo_usa_semana_epidemiologica():
    assert valor("SELECT semana_epidemiologica FROM dw.dim_tempo WHERE sk_tempo = 20210101") == 53
    assert valor("SELECT semana_epidemiologica FROM dw.dim_tempo WHERE sk_tempo = 20210103") == 1


@pytest.mark.parametrize("texto, esperado", [
    ("2021-03-01", "2021-03-01"), (" 2021-03-01 ", "2021-03-01"), ("2020-02-29", "2020-02-29"),
    ("2021-02-29", None), ("2021-02-30", None), ("2021-04-31", None), ("2021-13-01", None),
    ("31/12/2020", None), ("abc", None), ("", None), (None, None),
])
def test_data_segura(texto, esperado):
    r = valor("SELECT CAST(dw.data_segura(:t) AS TEXT)", t=texto)
    assert r == esperado


def test_fato_carrega_todas_as_linhas():
    stg = valor("SELECT COUNT(*) FROM stg.notificacao_raw")
    assert stg == 30
    assert valor("SELECT COUNT(*) FROM dw.fato_notificacao_covid") == stg


def test_datas_invalidas_viram_menos_um():
    # 2021-02-30, 31/12/2020, abc, vazio e 2030-01-01 (fora da dim_tempo)
    assert valor("SELECT COUNT(*) FROM dw.fato_notificacao_covid WHERE sk_data_notificacao = -1") == 5
    assert valor("SELECT COUNT(*) FROM dw.fato_notificacao_covid WHERE sk_data_notificacao = 20210301") == 1


@pytest.mark.parametrize("dim", DIMENSOES)
def test_vazios_nao_caem_no_menos_um(dim):
    # Só a linha com todas as colunas da dimensão vazias vai para o membro -1.
    sk = valor("""SELECT a.attname FROM pg_index i JOIN pg_attribute a
                  ON a.attrelid = i.indrelid AND a.attnum = i.indkey[0]
                  WHERE i.indrelid = CAST(:t AS regclass) AND i.indisprimary""", t=f"dw.{dim}")
    assert valor(f"SELECT COUNT(*) FROM dw.fato_notificacao_covid WHERE {sk} = -1") == 1


def test_vazio_parcial_vira_rotulo_desconhecido():
    assert valor("""SELECT COUNT(*) FROM dw.fato_notificacao_covid f
                    JOIN dw.dim_localidade l USING (sk_local)
                    WHERE l.municipio = 'SERRA' AND l.bairro = 'Desconhecido'""") == 1
    assert valor("""SELECT COUNT(*) FROM dw.fato_notificacao_covid f
                    JOIN dw.dim_perfil_paciente p USING (sk_perfil)
                    WHERE p.sexo = 'Desconhecido' AND p.faixa_etaria = 'Desconhecida'
                      AND f.sk_perfil <> -1""") == 1
    # "  VITORIA " / " CENTRO" casam com o mesmo membro, sem criar outro
    assert valor("SELECT COUNT(*) FROM dw.dim_localidade WHERE municipio <> TRIM(municipio)"
                 " OR bairro <> TRIM(bairro)") == 0


def contagens():
    return {d: valor(f"SELECT COUNT(*) FROM dw.{d}") for d in DIMENSOES}


def test_dimensoes_idempotentes_e_sem_null():
    antes = contagens()
    # opção A (Python) de novo e opção B (SQL puro) por cima: nada pode mudar
    subprocess.run([sys.executable, "etl_dimensoes.py"], cwd=RAIZ, check=True)
    with ENGINE.begin() as conn:
        conn.exec_driver_sql((RAIZ / "sql" / "05_etl_dimensoes_sql.sql").read_text(encoding="utf-8"))
    assert contagens() == antes
    assert valor("""SELECT COUNT(*) FROM dw.dim_localidade
                    WHERE municipio IS NULL OR bairro IS NULL""") == 0


def test_mart_usa_ano_epidemiologico():
    semanas = {r[0] for r in ENGINE.connect().execute(
        text("SELECT DISTINCT sk_semana FROM mart.fato_monitoramento_semanal"))}
    assert {202001, 202053, 202101, 202152, 202201} <= semanas
    assert 202153 not in semanas
    # toda notificação com data válida entra no mart (25 = 30 - 5 datas inválidas)
    assert valor("SELECT SUM(qtd_notificacoes) FROM mart.fato_monitoramento_semanal") == 25


def test_app_filtro_municipio_com_aspas():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=120).run()
    at.sidebar.button[0].click().run()  # Conectar ao Banco
    assert not at.exception
    mun = next(s for s in at.sidebar.selectbox if s.label == "Município")
    assert "MUNICIPIO D'OESTE" in mun.options
    mun.set_value("MUNICIPIO D'OESTE").run()
    assert not at.exception, at.exception


def test_flags_e_idade_com_campos_vazios():
    # classificação/evolução vazias contam 0 (antes: NULL numa coluna NOT NULL abortava a carga)
    assert valor("SELECT SUM(flag_obito_covid) FROM dw.fato_notificacao_covid") == 1
    assert valor("SELECT SUM(flag_confirmado) FROM dw.fato_notificacao_covid") == 28
    assert valor("SELECT COUNT(*) FROM dw.fato_notificacao_covid WHERE idade_anos IS NULL") == 1
