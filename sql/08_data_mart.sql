-- ============================================================================
-- 08_data_mart.sql
-- Passo 8: Criação da Estrutura do Data Mart (DDL + Views)
-- ============================================================================
-- FAESA — Ciência da Computação — Business Intelligence 2026/1
-- Projeto: Data Warehouse COVID-19 — Espírito Santo
-- ============================================================================

-- Executar conectado ao dw_covid:
--   psql -U postgres -d dw_covid -f sql/08_data_mart.sql

-- 1) Tabela de Staging para a segunda fonte (População e Divisão Territorial)
DROP TABLE IF EXISTS stg.populacao_raw CASCADE;
CREATE TABLE stg.populacao_raw (
    municipio       TEXT,
    populacao       TEXT,
    regiao_saude    TEXT,
    macrorregiao    TEXT
);

-- 2) Tabela de Dimensão Demográfica (Lookup de Municípios e População do IBGE)
DROP TABLE IF EXISTS dw.dim_municipio_populacao CASCADE;
CREATE TABLE dw.dim_municipio_populacao (
    municipio       VARCHAR(100)    PRIMARY KEY,
    populacao       INT             NOT NULL,
    regiao_saude    VARCHAR(50)     NOT NULL,
    macrorregiao    VARCHAR(50)     NOT NULL
);

-- 3) Tabela Fato do Data Mart (mart.fato_monitoramento_semanal)
-- Grão: Agregado por semana epidemiológica, município, sexo e faixa etária.
DROP TABLE IF EXISTS mart.fato_monitoramento_semanal CASCADE;
CREATE TABLE mart.fato_monitoramento_semanal (
    sk_semana               INT,            -- Formato: YYYYWW
    municipio               VARCHAR(100),
    faixa_etaria            VARCHAR(30),
    sexo                    VARCHAR(20),
    qtd_notificacoes        INT             NOT NULL DEFAULT 0,
    qtd_confirmados         INT             NOT NULL DEFAULT 0,
    qtd_obitos              INT             NOT NULL DEFAULT 0,
    qtd_internados          INT             NOT NULL DEFAULT 0,
    qtd_curados             INT             NOT NULL DEFAULT 0,
    PRIMARY KEY (sk_semana, municipio, faixa_etaria, sexo)
);

-- 4) View de Indicadores Municipais e Regionais com Taxas por 100k Habitantes
-- Integra os dados do Data Mart com a tabela de população do IBGE.
CREATE OR REPLACE VIEW mart.v_indicadores_municipais AS
SELECT
    m.municipio,
    m.regiao_saude,
    m.macrorregiao,
    m.populacao,
    COALESCE(SUM(f.qtd_notificacoes), 0) AS total_notificacoes,
    COALESCE(SUM(f.qtd_confirmados), 0) AS total_confirmados,
    COALESCE(SUM(f.qtd_obitos), 0) AS total_obitos,
    COALESCE(SUM(f.qtd_internados), 0) AS total_internados,
    COALESCE(SUM(f.qtd_curados), 0) AS total_curados,
    -- Letalidade (%)
    ROUND(100.0 * COALESCE(SUM(f.qtd_obitos), 0) 
        / NULLIF(COALESCE(SUM(f.qtd_confirmados), 0), 0), 2) AS taxa_letalidade_pct,
    -- Taxa de Incidência por 100k
    ROUND(100000.0 * COALESCE(SUM(f.qtd_confirmados), 0) 
        / m.populacao, 2) AS incidencia_por_100k,
    -- Taxa de Mortalidade por 100k
    ROUND(100000.0 * COALESCE(SUM(f.qtd_obitos), 0) 
        / m.populacao, 2) AS mortalidade_por_100k
FROM dw.dim_municipio_populacao m
LEFT JOIN mart.fato_monitoramento_semanal f 
    ON UPPER(TRIM(f.municipio)) = UPPER(TRIM(m.municipio))
GROUP BY m.municipio, m.regiao_saude, m.macrorregiao, m.populacao;

-- 5) View de Perfil Epidemiológico de Letalidade
-- Exibe a taxa de letalidade cruzada por sexo, faixa etária e raça/cor.
CREATE OR REPLACE VIEW mart.v_letalidade_perfil AS
SELECT
    p.faixa_etaria,
    p.sexo,
    p.raca_cor,
    SUM(f.flag_confirmado) AS casos_confirmados,
    SUM(f.flag_obito_covid) AS obitos_covid,
    ROUND(100.0 * SUM(f.flag_obito_covid)
        / NULLIF(SUM(f.flag_confirmado), 0), 2) AS taxa_letalidade_pct
FROM dw.fato_notificacao_covid f
JOIN dw.dim_perfil_paciente p ON p.sk_perfil = f.sk_perfil
GROUP BY p.faixa_etaria, p.sexo, p.raca_cor;
