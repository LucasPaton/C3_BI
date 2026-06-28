"""
ETL do Data Mart: Integração de múltiplas fontes e povoamento do Data Mart de Vigilância em Saúde.

Passo 9 do tutorial:
1. Lê o arquivo complementar dados_demograficos_es.csv
2. Grava os dados brutos na staging (stg.populacao_raw)
3. Alimenta a dimensão de municípios (dw.dim_municipio_populacao)
4. Enriquece as regiões da dimensão dw.dim_localidade
5. Executa a carga incremental/carga total agregada de mart.fato_monitoramento_semanal

FAESA — Ciência da Computação — Business Intelligence 2026/1
Projeto: Data Warehouse COVID-19 — Espírito Santo (C3_BI)
"""

import os
import pandas as pd
from sqlalchemy import create_engine, text
from tqdm import tqdm

# Configuração de conexão
# A connection string pode ser lida de variáveis de ambiente futuramente
DB_CONN = "postgresql+psycopg2://postgres:postgres@localhost:5432/dw_covid"
ENGINE = create_engine(DB_CONN)

CSV_PATH = "dados_demograficos_es.csv"

def executar_query(sql: str, descricao: str):
    """Auxiliar para executar comandos SQL no engine."""
    print(f"[Executando] {descricao}...")
    with ENGINE.begin() as conn:
        conn.execute(text(sql))
    print(f"[OK] {descricao} concluída com sucesso.")

def main():
    # 1. Carregar CSV complementar (IBGE)
    if not os.path.exists(CSV_PATH):
        print(f"❌ Arquivo '{CSV_PATH}' não encontrado na raiz do projeto!")
        return
    
    print(f"📖 Lendo dados complementares IBGE de: {CSV_PATH}")
    df = pd.read_csv(CSV_PATH, sep=";", encoding="utf-8")
    
    # Garantir nomes de coluna correspondentes ao SQL
    df.columns = ["municipio", "populacao", "regiao_saude", "macrorregiao"]
    
    # 2. Carga na Staging
    print("🧹 Truncando staging stg.populacao_raw...")
    executar_query("TRUNCATE TABLE stg.populacao_raw CASCADE;", "Limpeza de stg.populacao_raw")
    
    print("📥 Inserindo dados brutos na staging...")
    df.to_sql("populacao_raw", schema="stg", con=ENGINE, if_exists="append", index=False)
    print(f"[OK] {len(df)} registros carregados na staging do IBGE.")
    
    # 3. Povoar dim_municipio_populacao (Data Warehouse)
    sql_dw_mun = """
        INSERT INTO dw.dim_municipio_populacao (municipio, populacao, regiao_saude, macrorregiao)
        SELECT 
            TRIM(municipio), 
            CAST(populacao AS INT), 
            TRIM(regiao_saude), 
            TRIM(macrorregiao)
        FROM stg.populacao_raw
        ON CONFLICT (municipio) DO UPDATE 
        SET populacao = EXCLUDED.populacao,
            regiao_saude = EXCLUDED.regiao_saude,
            macrorregiao = EXCLUDED.macrorregiao;
    """
    executar_query(sql_dw_mun, "Alimentando a dimensão dw.dim_municipio_populacao")
    
    # 4. Enriquecer dw.dim_localidade
    sql_enriquecer_local = """
        UPDATE dw.dim_localidade dl
        SET regiao_es = p.regiao_saude,
            macrorregiao = p.macrorregiao
        FROM dw.dim_municipio_populacao p
        WHERE UPPER(TRIM(dl.municipio)) = UPPER(TRIM(p.municipio));
    """
    executar_query(sql_enriquecer_local, "Enriquecendo regiões em dw.dim_localidade")
    
    # 5. Carga e Agregação do Data Mart (fato_monitoramento_semanal)
    print("🔄 Processando agregações para a Fato do Data Mart...")
    
    # Truncando para garantir idempotência na carga completa
    executar_query("TRUNCATE TABLE mart.fato_monitoramento_semanal CASCADE;", "Limpeza de mart.fato_monitoramento_semanal")
    
    sql_carga_mart = """
        INSERT INTO mart.fato_monitoramento_semanal (
            sk_semana, municipio, faixa_etaria, sexo,
            qtd_notificacoes, qtd_confirmados, qtd_obitos, qtd_internados, qtd_curados
        )
        SELECT
            (t.ano * 100) + t.semana_epidemiologica AS sk_semana,
            l.municipio,
            p.faixa_etaria,
            p.sexo,
            SUM(f.qtd_notificacao) AS qtd_notificacoes,
            SUM(f.flag_confirmado) AS qtd_confirmados,
            SUM(f.flag_obito_covid) AS qtd_obitos,
            SUM(f.flag_internado) AS qtd_internados,
            SUM(f.flag_cura) AS qtd_curados
        FROM dw.fato_notificacao_covid f
        JOIN dw.dim_tempo t ON t.sk_tempo = f.sk_data_notificacao
        JOIN dw.dim_localidade l ON l.sk_local = f.sk_local
        JOIN dw.dim_perfil_paciente p ON p.sk_perfil = f.sk_perfil
        WHERE t.semana_epidemiologica IS NOT NULL AND t.ano IS NOT NULL
        GROUP BY (t.ano * 100) + t.semana_epidemiologica, l.municipio, p.faixa_etaria, p.sexo;
    """
    executar_query(sql_carga_mart, "Carga na Fato do Data Mart mart.fato_monitoramento_semanal")
    
    print("\n✅ ETL do Data Mart concluído com sucesso!")
    print("📊 Dados integrados e agregados prontos para consumo no Dashboard BI.")

if __name__ == "__main__":
    main()
