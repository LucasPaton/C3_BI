<p align="center"><img src="docs/banner.svg" width="100%" alt="C3_BI: data warehouse e painel da COVID-19 no Espírito Santo"></p>

<p align="center">
  <a href="https://github.com/LucasPaton/C3_BI/actions/workflows/ci.yml"><img src="https://github.com/LucasPaton/C3_BI/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python_3.10+-0D1117?style=flat-square&logo=python&logoColor=58A6FF" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/PostgreSQL-0D1117?style=flat-square&logo=postgresql&logoColor=58A6FF" alt="PostgreSQL">
  <img src="https://img.shields.io/badge/Streamlit-0D1117?style=flat-square&logo=streamlit&logoColor=58A6FF" alt="Streamlit">
  <img src="https://img.shields.io/badge/Modelo_estrela-0D1117?style=flat-square&logo=databricks&logoColor=58A6FF" alt="Modelo estrela">
</p>

**Das notificações brutas de COVID-19 do Espírito Santo a indicadores por 100 mil habitantes, com um pipeline de BI completo.**
Staging em PostgreSQL, modelo estrela (Kimball), Data Mart de vigilância com uma segunda fonte (população) e dashboard Streamlit que lê o Data Mart ou uma amostra do CSV.

**[Arquitetura](#arquitetura) · [Como rodar](#como-rodar) · [Detalhes técnicos](docs/detalhes-tecnicos.md)**

![Evolução mensal das notificações no dashboard, com o pico de janeiro de 2022 destacado](docs/temporal.png)

## Visão geral

Trabalho da disciplina de Business Intelligence (FAESA, Ciência da Computação, 2026/1). O repositório cobre duas unidades: a Unidade 2 (staging, modelo estrela Kimball, ETL das dimensões, carga da fato e consultas OLAP) e a Unidade 3 (integração de uma segunda fonte, população por município, e Data Mart com taxas por 100 mil habitantes). O dashboard lê direto do Data Mart ou de uma amostra do CSV.

- Staging das notificações brutas (`stg.notificacao_raw`, 45 colunas TEXT) via `COPY`.
- Modelo estrela: fato `dw.fato_notificacao_covid` e 7 dimensões, entre elas `dim_tempo` (chave `YYYYMMDD`, 2020 a 2026, usada em 6 papéis) e duas junk dimensions (sintomas e comorbidades).
- ETL das dimensões em Python (SQLAlchemy) ou em SQL puro, com `ON CONFLICT DO NOTHING` sobre as chaves naturais.
- Integração de segunda fonte (população, região de saúde e macrorregião) em `dw.dim_municipio_populacao`, com upsert.
- Data Mart `mart`: fato semanal por município, sexo e faixa etária, e views com letalidade, incidência e mortalidade por 100k.
- Testes de integridade e 5 consultas OLAP (`sql/07_validacao.sql`).
- Dashboard com 5 abas e dois modos de operação: PostgreSQL (Data Mart) ou CSV com amostragem configurável.

| Visão geral | Perfil epidemiológico |
|---|---|
| ![Métricas gerais no modo CSV com amostra de 10%](docs/dashboard.png) | ![Distribuição por sexo e por faixa etária](docs/perfil.png) |

Capturas do modo CSV com amostra de 10% dos microdados públicos.

## O que o projeto demonstra

- **Modelagem dimensional**: fato de notificações, 7 dimensões, `dim_tempo` com smart key em 6 papéis e junk dimensions.
- **ETL idempotente** em SQL e em Python, com `ON CONFLICT`, membro "Desconhecido" e datas validadas sem derrubar a carga.
- **Integração de segunda fonte** (população por município) e Data Mart com taxas por 100 mil habitantes.
- **Semana epidemiológica no padrão SINAN/MS**, calculada em SQL e testada em datas de virada de ano.
- **CI com banco de verdade**: PostgreSQL 16 em service container, pipeline inteiro na amostra e asserts com pytest.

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

### Stack

| Camada | Tecnologia |
|---|---|
| Banco | PostgreSQL 14+ (schemas `stg`, `dw`, `mart`) |
| ETL | Python, SQLAlchemy, psycopg2, pandas, tqdm; SQL puro |
| Dashboard | Streamlit, matplotlib, numpy |
| Análise exploratória | Jupyter Notebook (`atividade_bi_covid19_es.ipynb`) |

Modelo de dados completo, fluxo do ETL, detalhes de implementação, segurança e estrutura de pastas: [docs/detalhes-tecnicos.md](docs/detalhes-tecnicos.md).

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
psql -U postgres -d dw_covid -f sql/05_etl_dimensoes_sql.sql  # opção B (use uma das duas; o resultado é o mesmo)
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

Problemas comuns (PATH do `psql`, `COPY`, locale, `.env`): [docs/detalhes-tecnicos.md](docs/detalhes-tecnicos.md#problemas-comuns).

## Testes e CI

O workflow [`ci.yml`](.github/workflows/ci.yml) roda a cada push na `main` e em todo pull request: sobe um `postgres:16` como service container, cria os schemas, carrega na staging a amostra sintética [`tests/amostra_microdados.csv`](tests/amostra_microdados.csv) (30 linhas em LATIN1, com campos vazios, datas inválidas e virada de ano), executa `03`, `04`, `etl_dimensoes.py`, `06`, `08`, `etl_datamart.py` e `07`, e então o pytest de [`tests/test_etl.py`](tests/test_etl.py). Ele confere:

- a semana epidemiológica em datas conhecidas (01/01/2021 = SE 53 de 2020; 03/01/2021 = SE 1 de 2021; 01/01/2022 = SE 52 de 2021) e as chaves `AAAASS` do Data Mart;
- `dw.data_segura` com datas válidas, 29/02 em ano bissexto e não bissexto, 31/04, mês 13, formato `dd/mm/aaaa`, lixo e vazio;
- staging x fato com 30 linhas, datas inválidas ou fora da `dim_tempo` em `-1`, e campos vazios caindo no rótulo "Desconhecido" (só a linha com todas as colunas da dimensão vazias vai para `-1`);
- idempotência: rodar `etl_dimensoes.py` de novo e depois `05_etl_dimensoes_sql.sql` não muda a contagem de nenhuma dimensão;
- o dashboard, via `streamlit.testing`, conectando ao banco e filtrando por `MUNICIPIO D'OESTE` sem exceção.
- a formatação do dashboard (`tests/test_formatos.py`): números em pt-BR e faixas etárias padronizadas.

Localmente, com um PostgreSQL de teste carregado do mesmo jeito: `pytest -v tests`. O autoteste da configuração continua em `python config.py`, e `sql/07_validacao.sql` segue como checagem manual sobre a base completa.

## Decisões técnicas

- **Staging toda em TEXT** em vez de tipar no `COPY`: a carga bruta nunca falha por tipo e o dado original fica disponível para reprocessar. Custo: a conversão acontece depois e precisa ser defensiva (`dw.data_segura`), e uma data malformada vira "Desconhecida" em vez de ser recuperada.
- **Junk dimensions para sintomas e comorbidades** em vez de 13 colunas de flag na fato: a fato fica estreita e as combinações reais são poucas. Custo: perguntar por um sintoma isolado exige `CASE` sobre a dimensão.
- **Chave de tempo `YYYYMMDD`** (smart key) em vez de `SERIAL`: legível, ordenável sem join e calculável direto da data na carga da fato, sem lookup. Custo: a dimensão precisa cobrir todo o intervalo de antemão (2020 a 2026).
- **Membro `-1` com `LEFT JOIN`** em vez de `INNER JOIN`: nenhuma notificação se perde na carga, e a contagem staging x fato bate. Custo: linhas que não casam ficam agrupadas como "Desconhecido" sem aviso.
- **Data Mart separado do DW**, recarregado com `TRUNCATE` + `INSERT`: o dashboard consulta agregados semanais e views prontas. Custo: carga total a cada execução, sem incremental.

## Limitações e próximos passos

- A `dim_tempo` cobre de 2020-01-01 a 2026-12-31; datas fora disso vão para a SK `-1` (e para fora do Data Mart).
- Datas só são aceitas no formato `AAAA-MM-DD` do CSV oficial; outro formato vira "Desconhecida" em vez de ser interpretado.
- No modo CSV, as faixas etárias são agrupadas pelo primeiro número do rótulo (`formatos.faixa_curta`); um rótulo sem número ("Ignorado") fica de fora do gráfico.
- O CI valida o pipeline com 30 linhas sintéticas; o desempenho com os ~5 milhões de linhas reais não é medido.

## Autor

Lucas Paton — [LinkedIn](https://www.linkedin.com/in/lucas-paton-120620268) · [GitHub](https://github.com/LucasPaton)
