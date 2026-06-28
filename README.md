# C3_BI — Data Warehouse & Data Mart COVID-19 · Espírito Santo

> Disciplina: **Business Intelligence** — FAESA · Ciência da Computação · 2026/1  
> Prof. Otávio Lube  
> Aluno: **Lucas Paton** (lcspaton@gmail.com)

---

## 📋 Descrição

Projeto completo de arquitetura de **Business Intelligence (BI)** para análise das notificações de COVID-19 do estado do Espírito Santo, atualizado para os requisitos da **Unidade 3 (Data Warehouses, Data Marts e Processos de ETL)**.

O projeto foi expandido para demonstrar:
1. **Integração de Múltiplas Fontes de Dados**: Cruzamento dos microdados brutos de notificações da COVID-19 com os dados populacionais oficiais do Censo IBGE (através do arquivo `dados_demograficos_es.csv`).
2. **Carga e Processamento de Data Warehouse (Kimball)**: Modelo estrela com dimensões conformadas e tabelas de fatos.
3. **Data Mart Setorial (Vigilância em Saúde)**: Criação de tabelas agregadas de alta performance no schema `mart` para análises municipais de série temporal, calculando taxas epidemiológicas de **Incidência por 100k habitantes** e **Mortalidade por 100k habitantes**.
4. **Dashboard de Alta Performance (Streamlit)**: Painel interativo capaz de alternar entre o processamento local em CSV (amostra) e a conexão em tempo real com o PostgreSQL Data Mart.

---

## 🏗️ Arquitetura de Dados

```
[MICRODADOS.csv] ───────→ stg.notificacao_raw ───┐
  (Notificações)                                 ├──→ dw.fato_notificacao_covid ──→ [dw.dim_*]
                                                 │                                      │
[dados_demograficos.csv] → stg.populacao_raw ────┴──→ dw.dim_municipio_populacao ───────┤
  (IBGE População)                                                                      ↓
                                                                             mart.fato_monitoramento_semanal
                                                                                        ↓
                                                                              mart.v_indicadores_municipais
                                                                                        ↓
                                                                                Dashboard Streamlit
```

---

## 🚀 Instalação e Execução

### Pré-requisitos

Certifique-se de ter instalado:
- **Python 3.10+**
- **PostgreSQL 14+**
- **Git**

### Passo 1 — Clonar o repositório

```bash
git clone https://github.com/LucasPaton/C3_BI.git
cd C3_BI
```

### Passo 2 — Criar e ativar o ambiente virtual

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Passo 3 — Instalar as dependências

```bash
pip install -r requirements.txt
```

---

## 🗄️ Estruturação do Banco de Dados (PostgreSQL)

Execute os scripts na ordem recomendada para inicializar o DW e o Data Mart:

```bash
# 1. Criar banco e schemas (stg, dw, mart)
psql -U postgres -f sql/01_criar_banco.sql

# 2. Criar e popular staging de notificações (ajuste o caminho do CSV no script!)
psql -U postgres -d dw_covid -f sql/02_staging.sql

# 3. Criar modelo estrela do Data Warehouse
psql -U postgres -d dw_covid -f sql/03_modelo_estrela.sql

# 4. Popular dimensão de tempo conformada (smart key)
psql -U postgres -d dw_covid -f sql/04_dim_tempo.sql

# 5. Executar carga inicial das dimensões do DW (Opção Python ou SQL)
python etl_dimensoes.py                                       # Opção A
psql -U postgres -d dw_covid -f sql/05_etl_dimensoes_sql.sql  # Opção B

# 6. Carregar a fato de notificações (JOINs na staging)
psql -U postgres -d dw_covid -f sql/06_carga_fato.sql

# 7. Criar tabelas e views do Data Mart (Unidade 3)
psql -U postgres -d dw_covid -f sql/08_data_mart.sql

# 8. Executar o pipeline de integração do Data Mart (Python)
python etl_datamart.py
```

---

## ▶️ Executando o Dashboard Streamlit

Inicie o dashboard interativo localmente com:

```bash
streamlit run app.py
```

### Como utilizar o Dashboard:
1. **Modo CSV (Amostra Local)**: Ideal para exploração rápida sem necessidade do banco de dados configurado. Defina a taxa de amostragem na barra lateral.
2. **Modo Data Mart (PostgreSQL)**: Conecte diretamente ao PostgreSQL informando suas credenciais na barra lateral. Este modo carrega os indicadores agregados do Data Mart instantaneamente, exibindo as taxas oficiais de incidência e mortalidade por 100k habitantes integradas com o IBGE.

---

## 📁 Estrutura do Projeto

```
C3_BI/
├── .venv/                           # Ambiente virtual (gerado localmente)
├── .gitignore                       # Arquivos ignorados pelo Git
├── README.md                        # Este arquivo de documentação
├── requirements.txt                 # Dependências do projeto
├── dados_demograficos_es.csv        # [NOVO] Fonte complementar de população (IBGE)
├── app.py                           # [ATUALIZADO] Dashboard Streamlit com suporte a DB
├── etl_dimensoes.py                 # ETL das dimensões do DW (Python)
├── etl_datamart.py                  # [NOVO] ETL de integração e população do Data Mart
└── sql/
    ├── 01_criar_banco.sql           # Inicialização física do banco e schemas
    ├── 02_staging.sql               # Staging de notificações brutas
    ├── 03_modelo_estrela.sql        # DDL das tabelas dimensionais e fato do DW
    ├── 04_dim_tempo.sql             # Geração de registros de tempo
    ├── 05_etl_dimensoes_sql.sql     # ETL das dimensões (alternativa em SQL puro)
    ├── 06_carga_fato.sql            # Carga da fato usando JOINs nas dimensões
    ├── 07_validacao.sql             # Queries analíticas OLAP para teste do DW
    └── 08_data_mart.sql             # [NOVO] DDL e views agregadas do Data Mart (Unidade 3)
```

---

*Projeto Acadêmico atualizado — FAESA 2026/1 • Unidade 3 - Data Warehouses e Data Marts*
