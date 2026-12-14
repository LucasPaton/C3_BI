-- ============================================================================
-- 06_carga_fato.sql
-- Passo 6: Carga da Tabela Fato
-- ============================================================================
-- FAESA — Ciência da Computação — Business Intelligence 2026/1
-- Projeto: Data Warehouse COVID-19 — Espírito Santo
-- ============================================================================

-- Executar conectado ao dw_covid:
--   psql -U postgres -d dw_covid -f sql/06_carga_fato.sql

-- A carga da fato é um INSERT ... SELECT com LEFT JOINs nas dimensões
-- para substituir os valores de texto pelas surrogate keys. Cada coluna passa
-- pela mesma limpeza das dimensões (COALESCE/NULLIF/TRIM), então campo vazio
-- casa com o rótulo "Desconhecido" e não cai no -1.

-- Pontos didáticos:
--   • LEFT JOIN + COALESCE(-1): garante que toda linha da staging vira uma
--     linha da fato, mesmo que alguma dimensão não tenha a combinação exata.
--     Evita perda silenciosa de dados.
--   • Flags 0/1 em vez de texto: permitem somar diretamente
--     (ex.: SUM(flag_confirmado) = total de casos confirmados).
--   • Smart key de tempo: YYYYMMDD facilita filtros de período.
--   • Data de coleta consolidada: preferimos a primeira não-nula entre as
--     4 datas de coleta para simplificar o grão.

-- Conversão segura de datas: texto vazio, fora do formato AAAA-MM-DD ou
-- inexistente (ex.: 2021-02-30) vira NULL em vez de abortar a carga inteira.
CREATE OR REPLACE FUNCTION dw.data_segura(t TEXT) RETURNS DATE
LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE
    v DATE;
BEGIN
    t := TRIM(t);
    IF t IS NULL OR t !~ '^[12]\d{3}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$' THEN
        RETURN NULL;
    END IF;
    -- monta a data sem cast (não depende do DateStyle) e rejeita 30/02, 31/04...
    v := make_date(LEFT(t, 4)::INT, SUBSTR(t, 6, 2)::INT, 1) + (SUBSTR(t, 9, 2)::INT - 1);
    RETURN CASE WHEN EXTRACT(MONTH FROM v) = SUBSTR(t, 6, 2)::INT THEN v END;
END $$;

-- SK de tempo: -1 quando a data é inválida ou está fora do intervalo da dim_tempo
-- (assim a FK nunca é violada).
CREATE OR REPLACE FUNCTION dw.sk_data(t TEXT) RETURNS INT
LANGUAGE sql STABLE AS $$
    SELECT COALESCE((SELECT sk_tempo FROM dw.dim_tempo
                     WHERE sk_tempo = TO_CHAR(dw.data_segura(t), 'YYYYMMDD')::INT), -1)
$$;

INSERT INTO dw.fato_notificacao_covid (
    sk_data_notificacao, sk_data_cadastro, sk_data_diagnostico,
    sk_data_coleta, sk_data_encerramento, sk_data_obito,
    sk_local, sk_perfil, sk_class, sk_sint, sk_como, sk_teste,
    qtd_notificacao, flag_confirmado, flag_obito_covid,
    flag_internado, flag_cura, idade_anos,
    dias_notif_encerramento, dias_notif_obito
)
SELECT
    -- ── TEMPO: texto vira SK no formato YYYYMMDD; -1 quando ausente ou inválido ──
    dw.sk_data(s.data_notificacao),
    dw.sk_data(s.data_cadastro),
    dw.sk_data(s.data_diagnostico),
    dw.sk_data(COALESCE(
        NULLIF(TRIM(s.data_coleta_rt_pcr),''),
        NULLIF(TRIM(s.data_coleta_teste_rap),''),
        NULLIF(TRIM(s.data_coleta_sorologia),''),
        NULLIF(TRIM(s.data_coleta_sorolog_igg),''))),
    dw.sk_data(s.data_encerramento),
    dw.sk_data(s.data_obito),

    -- ── DIMENSÕES DESCRITIVAS ──
    COALESCE(dl.sk_local,   -1),
    COALESCE(dp.sk_perfil,  -1),
    COALESCE(dc.sk_class,   -1),
    COALESCE(ds.sk_sint,    -1),
    COALESCE(dm.sk_como,    -1),
    COALESCE(dt.sk_teste,   -1),

    -- ── MEDIDAS ──
    1                                               AS qtd_notificacao,
    -- COALESCE(..., FALSE): campo vazio conta 0 em vez de NULL (as flags são NOT NULL)
    COALESCE(TRIM(s.classificacao) = 'Confirmados', FALSE)::INT     AS flag_confirmado,
    COALESCE(TRIM(s.evolucao) = 'Óbito pelo COVID-19', FALSE)::INT  AS flag_obito_covid,
    COALESCE(TRIM(s.ficou_internado) = 'Sim', FALSE)::INT           AS flag_internado,
    COALESCE(TRIM(s.evolucao) = 'Cura', FALSE)::INT                 AS flag_cura,
    -- '35 anos, 2 meses, 1 dias' -> 35; formato inesperado vira NULL
    SUBSTRING(s.idade_na_notificacao FROM '^\s*(\d{1,3}) anos')::INT
                                                    AS idade_anos,
    dw.data_segura(s.data_encerramento)
        - dw.data_segura(s.data_notificacao)        AS dias_notif_encerramento,
    dw.data_segura(s.data_obito)
        - dw.data_segura(s.data_notificacao)        AS dias_notif_obito

FROM stg.notificacao_raw s

LEFT JOIN dw.dim_localidade dl
    ON  dl.municipio = COALESCE(NULLIF(TRIM(s.municipio),''), 'Desconhecido')
    AND dl.bairro    = COALESCE(NULLIF(TRIM(s.bairro),''), 'Desconhecido')

LEFT JOIN dw.dim_perfil_paciente dp
    ON  dp.sexo                = COALESCE(NULLIF(TRIM(s.sexo),''), 'Desconhecido')
    AND dp.faixa_etaria        = COALESCE(NULLIF(TRIM(s.faixa_etaria),''), 'Desconhecida')
    AND dp.raca_cor            = COALESCE(NULLIF(TRIM(s.raca_cor),''), 'Desconhecida')
    AND dp.escolaridade        = COALESCE(NULLIF(TRIM(s.escolaridade),''), 'Desconhecida')
    AND dp.gestante            = COALESCE(NULLIF(TRIM(s.gestante),''), 'Desconhecido')
    AND dp.profissional_saude  = COALESCE(NULLIF(TRIM(s.profissional_saude),''), 'Desconhecido')
    AND dp.morador_rua         = COALESCE(NULLIF(TRIM(s.morador_rua),''), 'Desconhecido')
    AND dp.possui_deficiencia  = COALESCE(NULLIF(TRIM(s.possui_deficiencia),''), 'Desconhecido')

LEFT JOIN dw.dim_classificacao dc
    ON  dc.classificacao         = COALESCE(NULLIF(TRIM(s.classificacao),''), 'Desconhecida')
    AND dc.evolucao              = COALESCE(NULLIF(TRIM(s.evolucao),''), 'Desconhecida')
    AND dc.criterio_confirmacao  = COALESCE(NULLIF(TRIM(s.criterio_confirmacao),''), 'Desconhecido')
    AND dc.status_notificacao    = COALESCE(NULLIF(TRIM(s.status_notificacao),''), 'Desconhecido')

LEFT JOIN dw.dim_sintomas ds
    ON  ds.febre            = COALESCE(NULLIF(TRIM(s.febre),''), 'Desconhecido')
    AND ds.dif_respiratoria = COALESCE(NULLIF(TRIM(s.dif_respiratoria),''), 'Desconhecido')
    AND ds.tosse            = COALESCE(NULLIF(TRIM(s.tosse),''), 'Desconhecido')
    AND ds.coriza           = COALESCE(NULLIF(TRIM(s.coriza),''), 'Desconhecido')
    AND ds.dor_garganta     = COALESCE(NULLIF(TRIM(s.dor_garganta),''), 'Desconhecido')
    AND ds.diarreia         = COALESCE(NULLIF(TRIM(s.diarreia),''), 'Desconhecido')
    AND ds.cefaleia         = COALESCE(NULLIF(TRIM(s.cefaleia),''), 'Desconhecido')

LEFT JOIN dw.dim_comorbidade dm
    ON  dm.com_pulmao     = COALESCE(NULLIF(TRIM(s.com_pulmao),''), 'Desconhecido')
    AND dm.com_cardio     = COALESCE(NULLIF(TRIM(s.com_cardio),''), 'Desconhecido')
    AND dm.com_renal      = COALESCE(NULLIF(TRIM(s.com_renal),''), 'Desconhecido')
    AND dm.com_diabetes   = COALESCE(NULLIF(TRIM(s.com_diabetes),''), 'Desconhecido')
    AND dm.com_tabagismo  = COALESCE(NULLIF(TRIM(s.com_tabagismo),''), 'Desconhecido')
    AND dm.com_obesidade  = COALESCE(NULLIF(TRIM(s.com_obesidade),''), 'Desconhecido')

LEFT JOIN dw.dim_teste dt
    ON  dt.tipo_teste_rapido   = COALESCE(NULLIF(TRIM(s.tipo_teste_rapido),''), 'Desconhecido')
    AND dt.resultado_rt_pcr    = COALESCE(NULLIF(TRIM(s.resultado_rt_pcr),''), 'Desconhecido')
    AND dt.resultado_teste_rap = COALESCE(NULLIF(TRIM(s.resultado_teste_rap),''), 'Desconhecido')
    AND dt.resultado_sorologia = COALESCE(NULLIF(TRIM(s.resultado_sorologia),''), 'Desconhecido')
    AND dt.resultado_sorol_igg = COALESCE(NULLIF(TRIM(s.resultado_sorol_igg),''), 'Desconhecido');

-- ── Verificação rápida ──
SELECT COUNT(*) AS linhas_fato FROM dw.fato_notificacao_covid;
