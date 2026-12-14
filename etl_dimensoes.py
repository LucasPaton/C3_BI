"""
ETL: Popula as dimensões a partir de stg.notificacao_raw.

Passo 5 do tutorial — opção Python com SQLAlchemy.
Extrai combinações DISTINCT da staging e insere nas dimensões
usando ON CONFLICT DO NOTHING para idempotência. Vazios e NULL viram o rótulo
"Desconhecido"/"Desconhecida" (mesma limpeza de sql/05_etl_dimensoes_sql.sql):
como UNIQUE trata NULL como distinto, um NULL na dimensão faria o ON CONFLICT
nunca disparar e cada reexecução duplicaria linhas.

FAESA — Ciência da Computação — Business Intelligence 2026/1
Projeto: Data Warehouse COVID-19 — Espírito Santo
"""

from sqlalchemy import create_engine, text

from config import database_url

# ── Configuração ──────────────────────────────────────────────────────────────
# Conexão lida das variáveis DB_* ou do .env (veja .env.example)
ENGINE = create_engine(database_url())


def carregar_dimensao(nome_tabela: str, colunas: dict):
    """
    Extrai combinações distintas (já limpas) da staging e insere na dimensão.
    `colunas` mapeia coluna -> rótulo usado quando o valor vem vazio ou NULL.
    Usa ON CONFLICT DO NOTHING para idempotência.
    """
    col_src = ", ".join(f"COALESCE(NULLIF(TRIM({c}),''), '{rotulo}')"
                        for c, rotulo in colunas.items())
    col_dst = ", ".join(colunas)
    sql = f"""
        INSERT INTO dw.{nome_tabela} ({col_dst})
        SELECT DISTINCT {col_src}
        FROM stg.notificacao_raw
        ON CONFLICT ({col_dst}) DO NOTHING;
    """
    with ENGINE.begin() as conn:
        conn.execute(text(sql))
    print(f"[OK] Dimensão {nome_tabela} carregada.")


D, DA = "Desconhecido", "Desconhecida"

# ── DIM_LOCALIDADE ────────────────────────────────────────────────────────────
carregar_dimensao("dim_localidade", {"municipio": D, "bairro": D})

# ── DIM_CLASSIFICACAO ─────────────────────────────────────────────────────────
carregar_dimensao("dim_classificacao", {
    "classificacao": DA, "evolucao": DA,
    "criterio_confirmacao": D, "status_notificacao": D})

# ── DIM_PERFIL_PACIENTE ───────────────────────────────────────────────────────
carregar_dimensao("dim_perfil_paciente", {
    "sexo": D, "faixa_etaria": DA, "raca_cor": DA, "escolaridade": DA,
    "gestante": D, "profissional_saude": D, "morador_rua": D,
    "possui_deficiencia": D})

# ── DIM_SINTOMAS (junk dimension) ────────────────────────────────────────────
carregar_dimensao("dim_sintomas", dict.fromkeys(
    ["febre", "dif_respiratoria", "tosse", "coriza",
     "dor_garganta", "diarreia", "cefaleia"], D))

# ── DIM_COMORBIDADE (junk dimension) ─────────────────────────────────────────
carregar_dimensao("dim_comorbidade", dict.fromkeys(
    ["com_pulmao", "com_cardio", "com_renal",
     "com_diabetes", "com_tabagismo", "com_obesidade"], D))

# ── DIM_TESTE ─────────────────────────────────────────────────────────────────
carregar_dimensao("dim_teste", dict.fromkeys(
    ["tipo_teste_rapido", "resultado_rt_pcr", "resultado_teste_rap",
     "resultado_sorologia", "resultado_sorol_igg"], D))

print("\n✅ Todas as dimensões foram carregadas com sucesso!")
