# C3_BI — Data Warehouse e ETL de COVID-19 no Espírito Santo

Pipeline de BI que leva as notificações de COVID-19 do ES de CSV bruto a um Data Warehouse em PostgreSQL (modelo estrela), um Data Mart de vigilância e um dashboard Streamlit.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14%2B-4169E1?logo=postgresql&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)

## Sobre

Trabalho da disciplina de Business Intelligence (FAESA, Ciência da Computação, 2026/1). O repositório cobre duas unidades: a Unidade 2 (staging, modelo estrela Kimball, ETL das dimensões, carga da fato e consultas OLAP) e a Unidade 3 (integração de uma segunda fonte, população por município, e Data Mart com taxas por 100 mil habitantes). O dashboard lê direto do Data Mart ou de uma amostra do CSV.

## Funcionalidades

- Staging das notificações brutas (`stg.notificacao_raw`, 45 colunas TEXT) via `COPY`.
- Modelo estrela: fato `dw.fato_notificacao_covid` e 7 dimensões, entre elas `dim_tempo` (chave `YYYYMMDD`, 2020 a 2026, usada em 6 papéis) e duas junk dimensions (sintomas e comorbidades).
- ETL das dimensões em Python (SQLAlchemy) ou em SQL puro, com `ON CONFLICT DO NOTHING` sobre as chaves naturais.
- Integração de segunda fonte (população, região de saúde e macrorregião) em `dw.dim_municipio_populacao`, com upsert.
- Data Mart `mart`: fato semanal por município, sexo e faixa etária, e views com letalidade, incidência e mortalidade por 100k.
- Testes de integridade e 5 consultas OLAP (`sql/07_validacao.sql`).
- Dashboard com 5 abas e dois modos de operação: PostgreSQL (Data Mart) ou CSV com amostragem configurável.

## Arquitetura

```mermaid
flowchart LR
    A["MICRODADOS.csv<br/>notificações"] --> B["stg.notificacao_raw"]
    C["dados_demograficos_es.csv<br/>população"] --> D["stg.populacao_raw"]
    B --> E["dw.dim_* e<br/>dw.fato_notificacao_covid<br/>modelo estrela"]
    D --> F["dw.dim_municipio_populacao"]
    E --> G["mart.fato_monitoramento_semanal"]
    F --> H["mart.v_indicadores_municipais"]
    G --> H
    E --> I["mart.v_letalidade_perfil"]
    H --> J["Dashboard Streamlit"]
    I --> J
    E --> J
    A -. "modo CSV" .-> J
```

O banco `dw_covid` (UTF-8, collation `pt_BR.UTF-8`) tem três schemas: `stg` (dados brutos), `dw` (estrela) e `mart` (agregados para consumo). `etl_dimensoes.py` popula as dimensões a partir da staging; `06_carga_fato.sql` resolve as chaves substitutas com `LEFT JOIN` e calcula as flags e métricas. `etl_datamart.py` carrega a segunda fonte, enriquece `dim_localidade` e refaz a fato semanal do Data Mart (truncate + insert).

## Modelo de dados (PostgreSQL)

```mermaid
erDiagram
    DIM_TEMPO ||--o{ FATO_NOTIFICACAO_COVID : "6 papeis de data"
    DIM_LOCALIDADE ||--o{ FATO_NOTIFICACAO_COVID : sk_local
    DIM_PERFIL_PACIENTE ||--o{ FATO_NOTIFICACAO_COVID : sk_perfil
    DIM_CLASSIFICACAO ||--o{ FATO_NOTIFICACAO_COVID : sk_class
    DIM_SINTOMAS ||--o{ FATO_NOTIFICACAO_COVID : sk_sint
    DIM_COMORBIDADE ||--o{ FATO_NOTIFICACAO_COVID : sk_como
    DIM_TESTE ||--o{ FATO_NOTIFICACAO_COVID : sk_teste
    DIM_MUNICIPIO_POPULACAO ||..o{ FATO_MONITORAMENTO_SEMANAL : "municipio por nome"
    DIM_MUNICIPIO_POPULACAO ||..o{ DIM_LOCALIDADE : "enriquece regiao"

    FATO_NOTIFICACAO_COVID {
        bigserial sk_fato PK
        int sk_data_notificacao FK
        int sk_data_cadastro FK
        int sk_data_diagnostico FK
        int sk_data_coleta FK
        int sk_data_encerramento FK
        int sk_data_obito FK
        int sk_local FK
        int sk_perfil FK
        int sk_class FK
        int sk_sint FK
        int sk_como FK
        int sk_teste FK
        smallint qtd_notificacao
        smallint flag_confirmado
        smallint flag_obito_covid
        smallint flag_internado
        smallint flag_cura
        smallint idade_anos
        int dias_notif_encerramento
        int dias_notif_obito
    }
    DIM_TEMPO {
        int sk_tempo PK "YYYYMMDD, -1 desconhecido"
        date data
        char ano_mes
        boolean eh_fim_de_semana
        smallint semana_epidemiologica
    }
    DIM_LOCALIDADE {
        serial sk_local PK
        varchar municipio UK
        varchar bairro UK
        varchar regiao_es
        varchar macrorregiao
    }
    DIM_PERFIL_PACIENTE {
        serial sk_perfil PK
        varchar sexo
        varchar faixa_etaria
        varchar raca_cor
        varchar escolaridade
    }
    DIM_CLASSIFICACAO {
        serial sk_class PK
        varchar classificacao
        varchar evolucao
        varchar criterio_confirmacao
        varchar status_notificacao
    }
    DIM_SINTOMAS {
        serial sk_sint PK
        varchar febre
        varchar tosse
        varchar dif_respiratoria
    }
    DIM_COMORBIDADE {
        serial sk_como PK
        varchar com_cardio
        varchar com_diabetes
        varchar com_obesidade
    }
    DIM_TESTE {
        serial sk_teste PK
        varchar resultado_rt_pcr
        varchar tipo_teste_rapido
    }
    DIM_MUNICIPIO_POPULACAO {
        varchar municipio PK
        int populacao
        varchar regiao_saude
        varchar macrorregiao
    }
    FATO_MONITORAMENTO_SEMANAL {
        int sk_semana PK "YYYYWW"
        varchar municipio PK
        varchar faixa_etaria PK
        varchar sexo PK
        int qtd_notificacoes
        int qtd_confirmados
        int qtd_obitos
        int qtd_internados
        int qtd_curados
    }
```

As linhas sólidas são `FOREIGN KEY` de verdade (`REFERENCES ... NOT NULL`); as tracejadas são junções lógicas por nome do município, sem constraint. Algumas dimensões mostram só parte das colunas.

O que o DDL ([`03_modelo_estrela.sql`](sql/03_modelo_estrela.sql) e [`08_data_mart.sql`](sql/08_data_mart.sql)) define:

- **Grão da fato**: uma notificação, ou seja, uma linha do CSV vira uma linha da fato.
- **Chaves substitutas**: `SERIAL` nas dimensões, `BIGSERIAL` na fato e `INT` no formato `YYYYMMDD` em `dim_tempo`.
- **Chave natural com `UNIQUE`** em cada dimensão (ex.: `UNIQUE (municipio, bairro)`), que é o alvo do `ON CONFLICT`.
- **Membro "Desconhecido" com SK `-1`** em todas as dimensões, inserido no DDL. Toda FK da fato é `NOT NULL`, e o que não casa vai para `-1`.
- **Índices B-tree** nas FKs mais filtradas da fato: `sk_data_notificacao`, `sk_local`, `sk_class` e `sk_perfil`.
- **Data Mart** com chave primária composta `(sk_semana, municipio, faixa_etaria, sexo)` e duas views (`v_indicadores_municipais`, `v_letalidade_perfil`).

## Fluxo do ETL

```mermaid
sequenceDiagram
    participant CSV as MICRODADOS.csv
    participant STG as schema stg
    participant DW as schema dw
    participant PY as etl_datamart.py
    participant MART as schema mart
    CSV->>STG: COPY csv com delimitador ponto e virgula e LATIN1
    STG->>DW: generate_series popula dim_tempo 2020 a 2026
    STG->>DW: INSERT SELECT DISTINCT nas 6 dimensoes, ON CONFLICT DO NOTHING
    STG->>DW: INSERT SELECT com LEFT JOIN resolve as SKs da fato
    PY->>STG: TRUNCATE e to_sql de populacao_raw
    PY->>DW: upsert em dim_municipio_populacao
    PY->>DW: UPDATE FROM enriquece regiao em dim_localidade
    PY->>MART: TRUNCATE e INSERT SELECT GROUP BY semana, municipio, faixa, sexo
    MART-->>MART: views calculam taxas por 100 mil
```

## Detalhes de implementação

- **Carga bruta com `COPY`**: a staging tem todas as colunas `TEXT` e recebe o CSV com `COPY ... WITH (FORMAT csv, HEADER true, DELIMITER ';', ENCODING 'LATIN1', NULL '')`. Nada falha por tipo nessa etapa.
- **Dimensão tempo em SQL puro**, sem laço em Python:

```sql
INSERT INTO dw.dim_tempo (sk_tempo, data, dia, mes, ano, trimestre,
    nome_mes, dia_semana, ano_mes, eh_fim_de_semana, semana_epidemiologica)
SELECT CAST(TO_CHAR(d, 'YYYYMMDD') AS INT), d,
       EXTRACT(DAY FROM d)::SMALLINT, EXTRACT(MONTH FROM d)::SMALLINT,
       EXTRACT(YEAR FROM d)::SMALLINT, EXTRACT(QUARTER FROM d)::SMALLINT,
       TO_CHAR(d, 'TMMonth'), TO_CHAR(d, 'TMDay'), TO_CHAR(d, 'YYYY-MM'),
       EXTRACT(ISODOW FROM d) >= 6, EXTRACT(WEEK FROM d)::SMALLINT
FROM generate_series('2020-01-01'::DATE, '2026-12-31'::DATE, '1 day'::INTERVAL) d;
```

- **Limpeza na passagem para o DW** (opção SQL): `COALESCE(NULLIF(TRIM(col), ''), 'Desconhecido')` transforma vazio e nulo num rótulo único antes do `INSERT ... ON CONFLICT (chave natural) DO NOTHING`.
- **Carga da fato num único `INSERT ... SELECT`**: seis `LEFT JOIN` nas dimensões com `COALESCE(sk, -1)`, datas convertidas com `TO_CHAR(col::DATE, 'YYYYMMDD')`, a data de coleta como a primeira não nula entre 4 colunas, e flags calculadas com cast de booleano, por exemplo `(s.classificacao = 'Confirmados')::INT`. Durações saem de subtração de `DATE` (resultado em dias).
- **Upsert da segunda fonte**: `INSERT ... ON CONFLICT (municipio) DO UPDATE SET populacao = EXCLUDED.populacao, ...`, seguido de `UPDATE dw.dim_localidade ... FROM dw.dim_municipio_populacao` com `UPPER(TRIM())` dos dois lados.
- **Indicadores na view**, com divisão protegida: `ROUND(100.0 * SUM(qtd_obitos) / NULLIF(SUM(qtd_confirmados), 0), 2)` para letalidade e `100000.0 * SUM(...) / populacao` para incidência e mortalidade.
- **Consultas do dashboard** no modo PostgreSQL: a visão geral lê `mart.v_indicadores_municipais`; os gráficos de sexo e faixa etária agregam `mart.fato_monitoramento_semanal`; sintomas e comorbidades usam `SUM(CASE WHEN ... = 'Sim' THEN qtd_notificacao ELSE 0 END)` sobre a fato e as junk dimensions; a série temporal agrupa por `dim_tempo.ano_mes`. Resultados ficam em `st.cache_data`.
- **Configuração por ambiente**: [`config.py`](config.py) lê `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` e `DB_PASS` com prioridade ambiente > `.env` > padrão, e monta a URL com `sqlalchemy.URL.create`, que escapa senhas com `@`, `:` ou `/`. O próprio arquivo tem um autoteste (`python config.py`).

## Segurança

- Credenciais fora do código: `.env` está no `.gitignore` e só o `.env.example` vai para o repositório.
- A senha não é concatenada numa string de conexão: `URL.create` faz o escape, e o autoteste confere isso com uma senha cheia de símbolos.
- No dashboard, o campo de senha usa `type="password"`.
- O que o projeto **não** faz: as consultas por município no dashboard montam o `WHERE` com f-string em vez de parâmetro ligado. O valor vem de uma lista carregada do próprio banco, mas o certo seria `text()` com bind (ver Limitações).

## Stack

| Camada | Tecnologia |
|---|---|
| Banco | PostgreSQL 14+ (schemas `stg`, `dw`, `mart`) |
| ETL | Python, SQLAlchemy, psycopg2, pandas, tqdm; SQL puro |
| Dashboard | Streamlit, matplotlib, numpy |
| Análise exploratória | Jupyter Notebook (`atividade_bi_covid19_es.ipynb`) |

## Como rodar

Pré-requisitos: Python 3.10+, PostgreSQL 14+ e Git. Os CSVs não vão no repositório (`*.csv` está no `.gitignore`): coloque `MICRODADOS.csv` e `dados_demograficos_es.csv` (colunas: município, população, região de saúde, macrorregião; separador `;`) na raiz.

```bash
git clone https://github.com/LucasPaton/C3_BI.git
cd C3_BI
```

Ambiente virtual:

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
```

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
cp .env.example .env    # ajuste as credenciais (no Windows: copy .env.example .env)
```

Construção do banco, nesta ordem:

```bash
psql -U postgres -f sql/01_criar_banco.sql
# antes do próximo: ajuste o caminho absoluto do CSV no COPY de sql/02_staging.sql
psql -U postgres -d dw_covid -f sql/02_staging.sql
psql -U postgres -d dw_covid -f sql/03_modelo_estrela.sql
psql -U postgres -d dw_covid -f sql/04_dim_tempo.sql
python etl_dimensoes.py                                       # opção A
psql -U postgres -d dw_covid -f sql/05_etl_dimensoes_sql.sql  # opção B (use só uma; recomendada, ver Limitações)
psql -U postgres -d dw_covid -f sql/06_carga_fato.sql
psql -U postgres -d dw_covid -f sql/07_validacao.sql          # opcional: testes e OLAP
psql -U postgres -d dw_covid -f sql/08_data_mart.sql
python etl_datamart.py
```

Dashboard:

```bash
streamlit run app.py
```

Na barra lateral, escolha o **Modo Data Mart (PostgreSQL)** (host, porta, banco, usuário e senha, já preenchidos a partir do `.env`) ou o **Modo CSV (Amostra Local)**, que não exige banco.

### Problemas comuns

- **`psql` não encontrado**: adicione a pasta `bin` do PostgreSQL ao `PATH`.
- **Erro no `COPY` da staging**: o caminho do CSV em `02_staging.sql` precisa ser absoluto e legível pelo servidor PostgreSQL.
- **`CREATE DATABASE` falha por locale**: `01_criar_banco.sql` pede `pt_BR.UTF-8`; se o servidor não tiver esse locale, troque por um disponível (ex.: `C.UTF-8`).
- **Falha de conexão nos scripts Python**: copie `.env.example` para `.env` e ajuste `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` e `DB_PASS` (ou defina essas variáveis no ambiente). Sem `.env`, o padrão é `postgres:postgres@localhost:5432/dw_covid`.
- **`etl_datamart.py` diz que o CSV não foi encontrado**: rode o script da raiz do projeto, com `dados_demograficos_es.csv` ali.
- **`Activate.ps1` bloqueado no PowerShell**: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Testes

Não há suíte automatizada. A validação é feita em SQL e no autoteste da configuração:

```bash
python config.py                                       # monta a URL e confere o escape da senha
psql -U postgres -d dw_covid -f sql/07_validacao.sql   # FKs nulas, staging x fato, cardinalidades e 5 consultas OLAP
```

O teste principal de `07_validacao.sql` compara `COUNT(*)` da staging com o da fato: como a carga usa `LEFT JOIN`, os dois têm de bater.

## Estrutura do projeto

```
C3_BI/
├── app.py                          # dashboard Streamlit
├── etl_dimensoes.py                # ETL das dimensões (Python)
├── etl_datamart.py                 # 2ª fonte, dimensão de população e fato do Data Mart
├── atividade_bi_covid19_es.ipynb   # análise exploratória
├── requirements.txt
├── config.py                       # conexão lida das variáveis DB_* ou do .env
├── .env.example                    # modelo do .env (copie para .env)
└── sql/
    ├── 01_criar_banco.sql          # banco dw_covid e schemas
    ├── 02_staging.sql              # staging + COPY
    ├── 03_modelo_estrela.sql       # DDL das dimensões, da fato e índices
    ├── 04_dim_tempo.sql            # generate_series de 2020 a 2026
    ├── 05_etl_dimensoes_sql.sql    # dimensões em SQL puro
    ├── 06_carga_fato.sql           # carga da fato
    ├── 07_validacao.sql            # integridade + consultas OLAP
    └── 08_data_mart.sql            # tabelas e views do Data Mart
```

## Decisões técnicas

- **Staging toda em TEXT** em vez de tipar no `COPY`: a carga bruta nunca falha por tipo e o dado original fica disponível para reprocessar. Custo: a conversão acontece depois, e uma data malformada derruba a carga da fato inteira.
- **Junk dimensions para sintomas e comorbidades** em vez de 13 colunas de flag na fato: a fato fica estreita e as combinações reais são poucas. Custo: perguntar por um sintoma isolado exige `CASE` sobre a dimensão.
- **Chave de tempo `YYYYMMDD`** (smart key) em vez de `SERIAL`: legível, ordenável sem join e calculável direto da data na carga da fato, sem lookup. Custo: a dimensão precisa cobrir todo o intervalo de antemão (2020 a 2026).
- **Membro `-1` com `LEFT JOIN`** em vez de `INNER JOIN`: nenhuma notificação se perde na carga, e a contagem staging x fato bate. Custo: linhas que não casam ficam agrupadas como "Desconhecido" sem aviso.
- **Data Mart separado do DW**, recarregado com `TRUNCATE` + `INSERT`: o dashboard consulta agregados semanais e views prontas. Custo: carga total a cada execução, sem incremental.

## Limitações conhecidas

- **`semana_epidemiologica` é a semana ISO**: `EXTRACT(WEEK FROM d)` começa na segunda-feira, e a semana epidemiológica oficial começa no domingo. Além disso, `sk_semana = ano * 100 + semana` mistura o ano civil com a semana ISO, então 1º/01/2021 vira `202153`.
- **Junções da fato usam o valor bruto**: em `06_carga_fato.sql`, só `bairro` passa por `COALESCE(NULLIF(TRIM()))`. As demais colunas são comparadas sem tratamento, então uma linha com qualquer campo vazio numa dimensão não casa com o membro "Desconhecido" correspondente e cai na SK `-1`.
- **A opção A (`etl_dimensoes.py`) não limpa os valores**: insere o `DISTINCT` cru, com `NULL`. Como `UNIQUE` no PostgreSQL trata `NULL` como distinto, o `ON CONFLICT` não dispara para essas linhas e reexecutar o script duplica combinações com campo nulo. A opção B (SQL) não tem esse problema.
- `data_notificacao` e `data_cadastro` são convertidas com `::DATE` sem `NULLIF`; um valor vazio ou inválido faz o `INSERT` da fato falhar.
- O dashboard monta o filtro de município com f-string; trocar por parâmetro ligado (`text()` + `params`).
- `query_db` cacheia pelo texto da consulta e ignora o engine; trocar de banco na mesma sessão pode mostrar resultado antigo.

## Autor

Lucas Paton — [LinkedIn](https://www.linkedin.com/in/lucas-paton-120620268) · [GitHub](https://github.com/LucasPaton)
