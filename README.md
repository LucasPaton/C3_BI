# C3_BI — Data Warehouse e ETL de COVID-19 no Espírito Santo

Pipeline de BI que leva as notificações de COVID-19 do ES de CSV bruto a um Data Warehouse em PostgreSQL (modelo estrela), um Data Mart de vigilância e um dashboard Streamlit.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14%2B-4169E1?logo=postgresql&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)

## Sobre

Trabalho da disciplina de Business Intelligence (FAESA, Ciência da Computação, 2026/1). O repositório cobre duas unidades: a Unidade 2 (staging, modelo estrela Kimball, ETL das dimensões, carga da fato e consultas OLAP) e a Unidade 3 (integração de uma segunda fonte, população por município, e Data Mart com taxas por 100 mil habitantes). O dashboard lê direto do Data Mart ou de uma amostra do CSV.

## Funcionalidades

- Staging das notificações brutas (`stg.notificacao_raw`, colunas TEXT) via `COPY`.
- Modelo estrela: fato `dw.fato_notificacao_covid` e 7 dimensões, entre elas `dim_tempo` (chave `YYYYMMDD`, 2020 a 2026) e duas junk dimensions (sintomas e comorbidades).
- ETL das dimensões em Python (SQLAlchemy) ou em SQL puro, idempotente com `ON CONFLICT DO NOTHING`.
- Integração de segunda fonte (população, região de saúde e macrorregião) em `dw.dim_municipio_populacao`.
- Data Mart `mart`: fato semanal por município, sexo e faixa etária, e views com letalidade, incidência e mortalidade por 100k.
- Testes de integridade e 5 consultas OLAP (`sql/07_validacao.sql`).
- Dashboard com 5 abas e dois modos de operação: PostgreSQL (Data Mart) ou CSV com amostragem configurável.

## Arquitetura

```mermaid
flowchart LR
    A[MICRODADOS.csv<br/>notificações] --> B[stg.notificacao_raw]
    C[dados_demograficos_es.csv<br/>população] --> D[stg.populacao_raw]
    B --> E[dw.dim_* e<br/>dw.fato_notificacao_covid<br/>modelo estrela]
    D --> F[dw.dim_municipio_populacao]
    E --> G[mart.fato_monitoramento_semanal]
    F --> H[mart.v_indicadores_municipais]
    G --> H
    E --> I[mart.v_letalidade_perfil]
    H --> J[Dashboard Streamlit]
    I --> J
    E --> J
    A -. modo CSV .-> J
```

O banco `dw_covid` tem três schemas: `stg` (dados brutos), `dw` (estrela) e `mart` (agregados para consumo). `etl_dimensoes.py` popula as dimensões a partir da staging; `06_carga_fato.sql` resolve as chaves substitutas com `LEFT JOIN` e calcula as flags e métricas. `etl_datamart.py` carrega a segunda fonte, enriquece `dim_localidade` e refaz a fato semanal do Data Mart (truncate + insert).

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
```

Construção do banco, nesta ordem:

```bash
psql -U postgres -f sql/01_criar_banco.sql
# antes do próximo: ajuste o caminho absoluto do CSV no COPY de sql/02_staging.sql
psql -U postgres -d dw_covid -f sql/02_staging.sql
psql -U postgres -d dw_covid -f sql/03_modelo_estrela.sql
psql -U postgres -d dw_covid -f sql/04_dim_tempo.sql
python etl_dimensoes.py                                       # opção A
psql -U postgres -d dw_covid -f sql/05_etl_dimensoes_sql.sql  # opção B (use só uma)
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
- **Falha de conexão nos scripts Python**: copie `.env.example` para `.env` e ajuste `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` e `DB_PASS` (ou defina essas variáveis no ambiente). Sem `.env`, o padrão é `postgres:postgres@localhost:5432/dw_covid`.
- **`etl_datamart.py` diz que o CSV não foi encontrado**: rode o script da raiz do projeto, com `dados_demograficos_es.csv` ali.
- **`Activate.ps1` bloqueado no PowerShell**: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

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
    ├── 03_modelo_estrela.sql       # DDL das dimensões e da fato
    ├── 04_dim_tempo.sql            # generate_series, semana epidemiológica
    ├── 05_etl_dimensoes_sql.sql    # dimensões em SQL puro
    ├── 06_carga_fato.sql           # carga da fato
    ├── 07_validacao.sql            # integridade + consultas OLAP
    └── 08_data_mart.sql            # tabelas e views do Data Mart
```

## Decisões técnicas

- **Staging toda em TEXT**: a carga bruta nunca falha por tipo; a limpeza (`TRIM`, `NULLIF`, `COALESCE`) acontece na passagem para as dimensões.
- **Junk dimensions para sintomas e comorbidades**: reúnem flags de baixa cardinalidade em uma dimensão, em vez de dezenas de colunas na fato.
- **Chave de tempo `YYYYMMDD`**: legível e ordenável, no padrão Kimball, usada em papéis diferentes (role-playing) na fato.
- **ETL idempotente**: `ON CONFLICT DO NOTHING` nas dimensões e `TRUNCATE` + `INSERT` na fato do Data Mart permitem reexecutar sem duplicar.
- **Data Mart separado do DW**: o dashboard consulta agregados semanais e views prontas, não a fato de milhões de linhas.

## Autor

Lucas Paton — [LinkedIn](https://www.linkedin.com/in/lucas-paton-120620268) · [GitHub](https://github.com/LucasPaton)
