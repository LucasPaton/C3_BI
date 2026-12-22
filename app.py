import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import os
from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Engine

from config import config_db
from formatos import br, faixa_curta

# ── Configuração da página ────────────────────────────────────────────────────
st.set_page_config(
    page_title="COVID-19 ES · Dashboard BI (C3_BI)",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS customizado ───────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@300;400;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'IBM Plex Sans', sans-serif;
}

/* Fundo geral */
.stApp { background-color: #0d1117; }

/* Sidebar */
section[data-testid="stSidebar"] {
    background-color: #161b22;
    border-right: 1px solid #30363d;
}

/* Títulos */
h1, h2, h3, h4 { font-family: 'IBM Plex Mono', monospace; color: #e6edf3; }

/* Métricas */
[data-testid="metric-container"], [data-testid="stMetric"] {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
    padding: 16px;
}
[data-testid="stMetric"] label, [data-testid="metric-container"] label { color: #8b949e !important; font-size: 12px !important; }
[data-testid="stMetricValue"] {
    color: #58a6ff !important;
    font-family: 'IBM Plex Mono', monospace;
    font-size: 28px !important;
}
[data-testid="metric-container"] [data-testid="stMetricDelta"] { font-size: 12px !important; }

/* Divisor */
hr { border-color: #30363d; }

/* Selectbox / slider labels */
label { color: #8b949e !important; }

/* Scrollbar */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: #0d1117; }
::-webkit-scrollbar-thumb { background: #30363d; border-radius: 3px; }
</style>
""", unsafe_allow_html=True)

# ── Tema matplotlib ───────────────────────────────────────────────────────────
plt.rcParams.update({
    "figure.facecolor": "#161b22",
    "axes.facecolor":   "#161b22",
    "axes.edgecolor":   "#30363d",
    "axes.labelcolor":  "#8b949e",
    "xtick.color":      "#8b949e",
    "ytick.color":      "#8b949e",
    "text.color":       "#e6edf3",
    "grid.color":       "#21262d",
    "grid.linestyle":   "--",
    "grid.alpha":       0.6,
    "font.family":      "monospace",
    "axes.titlesize":   12,
    "axes.labelsize":   10,
})

ACCENT    = "#58a6ff"
ACCENT2   = "#3fb950"
DANGER    = "#f78166"
WARNING   = "#d29922"
PURPLE    = "#a371f7"
GRAY      = "#8b949e"

# ── Funções para Modo CSV ─────────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def carregar_dados_csv(caminho: str, taxa: float, seed: int) -> pd.DataFrame:
    np.random.seed(seed)
    with open(caminho, "r", encoding="latin-1") as f:
        total_linhas = sum(1 for _ in f) - 1
    n_amostrar  = int(total_linhas * taxa)
    todas       = np.arange(1, total_linhas + 1)
    linhas_pular = np.sort(
        np.random.choice(todas, size=total_linhas - n_amostrar, replace=False)
    )
    df = pd.read_csv(caminho, sep=";", encoding="latin-1",
                     low_memory=False, skiprows=linhas_pular)
    df["DataNotificacao"] = pd.to_datetime(df["DataNotificacao"], errors="coerce")
    df["AnoMes"] = df["DataNotificacao"].dt.to_period("M")
    return df

# ── Funções para Modo PostgreSQL (DW & Data Mart) ─────────────────────────────
def obter_engine_db(host, port, dbname, user, password):
    url = URL.create("postgresql+psycopg2", username=user, password=password,
                     host=host, port=int(port), database=dbname)
    return create_engine(url)

# A chave do cache inclui a URL do banco (sem a senha): trocar de banco na mesma
# sessão não devolve o resultado do banco anterior.
@st.cache_data(show_spinner=False, hash_funcs={Engine: lambda e: str(e.url)})
def query_db(sql_query: str, engine: Engine, params: dict | None = None) -> pd.DataFrame:
    with engine.connect() as conn:
        df = pd.read_sql(text(sql_query), conn, params=params)
    return df

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## COVID-19 · ES")
    st.markdown("**Dashboard de Business Intelligence**")
    st.markdown("---")
    
    st.markdown("### Modo de operação")
    modo = st.radio(
        "Selecione a fonte de dados",
        ["Modo Data Mart (PostgreSQL)", "Modo CSV (Amostra Local)"]
    )
    
    st.markdown("---")

    if modo == "Modo CSV (Amostra Local)":
        st.markdown("### Fonte de dados CSV")
        caminho_csv = st.text_input("Caminho do arquivo CSV", value="MICRODADOS.csv")
        taxa_amostra = st.slider("Taxa de amostragem (%)", 1, 100, 10, step=1)
        seed_val = st.number_input("Seed aleatória", value=42, step=1)
        carregar = st.button("Carregar dados do CSV", use_container_width=True)
    else:
        st.markdown("### Conexão PostgreSQL (DW / Mart)")
        cfg = config_db()
        db_host = st.text_input("Host", value=cfg["DB_HOST"])
        db_port = st.text_input("Porta", value=cfg["DB_PORT"])
        db_name = st.text_input("Banco de Dados", value=cfg["DB_NAME"])
        db_user = st.text_input("Usuário", value=cfg["DB_USER"])
        db_pass = st.text_input("Senha", type="password", value=cfg["DB_PASS"])
        carregar = st.button("Conectar ao banco", use_container_width=True)

# ── Estado de sessão ──────────────────────────────────────────────────────────
if "dados_carregados" not in st.session_state:
    st.session_state.dados_carregados = False
if "dados_modo" not in st.session_state:
    st.session_state.dados_modo = None
if "df_csv" not in st.session_state:
    st.session_state.df_csv = None
if "db_engine" not in st.session_state:
    st.session_state.db_engine = None
if "erro_con" not in st.session_state:
    st.session_state.erro_con = None

if carregar:
    st.session_state.erro_con = None
    if modo == "Modo CSV (Amostra Local)":
        if not os.path.exists(caminho_csv):
            st.session_state.erro_con = f"Arquivo não encontrado: `{caminho_csv}`"
            st.session_state.dados_carregados = False
        else:
            with st.spinner("Carregando amostra do CSV..."):
                try:
                    st.session_state.df_csv = carregar_dados_csv(caminho_csv, taxa_amostra / 100, seed_val)
                    st.session_state.dados_carregados = True
                    st.session_state.dados_modo = "CSV"
                except Exception as e:
                    st.session_state.erro_con = f"Erro ao ler CSV: {e}"
                    st.session_state.dados_carregados = False
    else:
        with st.spinner("Conectando ao PostgreSQL..."):
            try:
                engine = obter_engine_db(db_host, db_port, db_name, db_user, db_pass)
                # Testa conexão
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                st.session_state.db_engine = engine
                st.session_state.dados_carregados = True
                st.session_state.dados_modo = "SQL"
            except Exception as e:
                st.session_state.erro_con = f"Erro de conexão: {e}"
                st.session_state.dados_carregados = False

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<h1 style='font-size:2rem; margin-bottom:0;'>
  <span style='color:#58a6ff;'>COVID-19</span>
  <span style='color:#e6edf3;'> · Espírito Santo</span>
</h1>
<p style='color:#8b949e; font-family:IBM Plex Mono,monospace; font-size:0.85rem; margin-top:4px;'>
  Análise de Negócio · Integrando Múltiplas Fontes (Notificações + IBGE)
</p>
""", unsafe_allow_html=True)
st.markdown("---")

# ── Tela inicial (sem dados) ──────────────────────────────────────────────────
if not st.session_state.dados_carregados:
    if st.session_state.erro_con:
        st.error(f"{st.session_state.erro_con}")
    
    st.markdown(f"""
    <div style='text-align:center; padding: 60px 20px;'>
      <h2 style='color:#8b949e;'>Nenhum dado ativo no momento</h2>
      <p style='color:#8b949e;'>
        Configure e conecte à sua fonte de dados (<strong>PostgreSQL Data Mart</strong> ou <strong>Arquivo CSV local</strong>) na barra lateral.
      </p>
      <hr style='border-color:#21262d; margin: 30px auto; width:40%;'>
      <p style='color:#8b949e; font-size:0.8rem;'>
        Para usar o modo banco de dados, certifique-se de executar os scripts ETL SQL e Python no seu banco de dados local.
      </p>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

# ── Modo de Execução ──────────────────────────────────────────────────────────
modo_ativo = st.session_state.dados_modo

if modo_ativo == "CSV":
    df_raw = st.session_state.df_csv
    # Filtros locais para CSV
    with st.sidebar:
        st.markdown("### Filtros globais")
        classificacoes_disp = ["Todas"] + sorted(df_raw["Classificacao"].dropna().unique().tolist())
        filtro_class = st.selectbox("Classificação", classificacoes_disp)
        
        municipios_disp = ["Todos"] + sorted(df_raw["Municipio"].dropna().unique().tolist())
        filtro_mun = st.selectbox("Município", municipios_disp)
        
        datas_validas = df_raw["DataNotificacao"].dropna()
        if not datas_validas.empty:
            d_min = datas_validas.min().date()
            d_max = datas_validas.max().date()
            intervalo = st.date_input("Período", value=(d_min, d_max), min_value=d_min, max_value=d_max, format="DD/MM/YYYY")
        else:
            intervalo = None

    # Aplica filtros locais
    df_filtrado = df_raw.copy()
    if filtro_class != "Todas":
        df_filtrado = df_filtrado[df_filtrado["Classificacao"] == filtro_class]
    if filtro_mun != "Todos":
        df_filtrado = df_filtrado[df_filtrado["Municipio"] == filtro_mun]
    if intervalo and len(intervalo) == 2:
        df_filtrado = df_filtrado[
            (df_filtrado["DataNotificacao"].dt.date >= intervalo[0]) &
            (df_filtrado["DataNotificacao"].dt.date <= intervalo[1])
        ]
else:
    # Modo SQL - Carrega os dados pré-agregados do Data Mart de alta performance
    engine = st.session_state.db_engine
    
    with st.sidebar:
        st.markdown("### Filtros do banco de dados")
        
        # Obter municípios disponíveis da dimensão de população
        try:
            df_mun_list = query_db("SELECT municipio FROM dw.dim_municipio_populacao ORDER BY municipio", engine)
            municipios_disp = ["Todos"] + df_mun_list["municipio"].tolist()
        except Exception:
            municipios_disp = ["Todos"]
            
        filtro_mun = st.selectbox("Município", municipios_disp)
        
        # Filtro de Região de Saúde
        try:
            df_reg_list = query_db("SELECT DISTINCT regiao_saude FROM dw.dim_municipio_populacao WHERE regiao_saude <> '' ORDER BY regiao_saude", engine)
            regioes_disp = ["Todas"] + df_reg_list["regiao_saude"].tolist()
        except Exception:
            regioes_disp = ["Todas"]
        filtro_reg = st.selectbox("Região de Saúde", regioes_disp)

# ── Abas do Dashboard ─────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Visão geral",
    "Casos e Data Mart",
    "Perfil epidemiológico",
    "Clínico (DW)",
    "Temporal (DW e Mart)",
])

# ═══════════════════════════════════════════════════════════════════════════════
# TAB 1 · VISÃO GERAL
# ═══════════════════════════════════════════════════════════════════════════════
with tab1:
    st.markdown("### Métricas Gerais de Saúde Pública")
    c1, c2, c3, c4, c5 = st.columns(5)
    
    if modo_ativo == "CSV":
        total = len(df_filtrado)
        confirmados_n = (df_filtrado["Classificacao"] == "Confirmados").sum() if "Classificacao" in df_filtrado.columns else 0
        obitos_n = (df_filtrado.get("Evolucao", pd.Series(dtype=str)) == "Óbito pelo COVID-19").sum()
        curas_n  = (df_filtrado.get("Evolucao", pd.Series(dtype=str)) == "Cura").sum()
        taxa_let = (obitos_n / confirmados_n * 100) if confirmados_n > 0 else 0
        
        c1.metric("Registros (amostra)", f"{br(total)}")
        c2.metric("Confirmados", f"{br(confirmados_n)}")
        c3.metric("Óbitos COVID", f"{br(obitos_n)}")
        c4.metric("Curas", f"{br(curas_n)}")
        c5.metric("Letalidade", f"{br(taxa_let, 2)}%")
        
        st.info("No modo CSV, as taxas epidemiológicas por 100k não estão disponíveis por falta de dados populacionais integrados.")
    
    else:
        # Carregar do Data Mart view v_indicadores_municipais
        query_ind = "SELECT * FROM mart.v_indicadores_municipais"
        df_ind = query_db(query_ind, engine)
        
        # Filtra o dataframe da view conforme filtros da sidebar
        df_ind_fil = df_ind.copy()
        if filtro_mun != "Todos":
            df_ind_fil = df_ind_fil[df_ind_fil["municipio"] == filtro_mun]
        if filtro_reg != "Todas":
            df_ind_fil = df_ind_fil[df_ind_fil["regiao_saude"] == filtro_reg]
            
        total_pop = df_ind_fil["populacao"].sum()
        confirmados_n = df_ind_fil["total_confirmados"].sum()
        obitos_n = df_ind_fil["total_obitos"].sum()
        curas_n = df_ind_fil["total_curados"].sum()
        notificacoes_total = df_ind_fil["total_notificacoes"].sum()
        
        taxa_let = (obitos_n / confirmados_n * 100) if confirmados_n > 0 else 0
        incidencia_100k = (confirmados_n / total_pop * 100000) if total_pop > 0 else 0
        mortalidade_100k = (obitos_n / total_pop * 100000) if total_pop > 0 else 0
        
        c1.metric("Total Notificações", f"{br(notificacoes_total)}")
        c2.metric("Casos Confirmados", f"{br(confirmados_n)}")
        c3.metric("Óbitos COVID", f"{br(obitos_n)}")
        c4.metric("Taxa Incidência /100k", f"{br(incidencia_100k, 1)}")
        c5.metric("Taxa Letalidade", f"{br(taxa_let, 2)}%")
        
        # Segunda linha de KPIs populacionais
        st.markdown("#### Indicadores Populacionais Integrados (Censo IBGE)")
        k1, k2, k3 = st.columns(3)
        k1.metric("População Total Sob Análise", f"{br(total_pop)} hab.")
        k2.metric("Curas Registradas", f"{br(curas_n)}")
        k3.metric("Taxa Mortalidade /100k", f"{br(mortalidade_100k, 1)}")
        
    st.markdown("---")
    
    col_a, col_b = st.columns(2)
    
    with col_a:
        st.markdown("#### Distribuição Regional dos Indicadores")
        if modo_ativo == "CSV":
            st.warning("Dados geográficos agrupados indisponíveis no arquivo de amostra simplificado.")
        else:
            # Agrupar indicadores por Região de Saúde
            df_reg_grp = df_ind_fil.groupby("regiao_saude").agg({
                "populacao": "sum",
                "total_confirmados": "sum",
                "total_obitos": "sum"
            }).reset_index()
            
            df_reg_grp["Incidência /100k"] = (df_reg_grp["total_confirmados"] / df_reg_grp["populacao"] * 100000).round(1)
            df_reg_grp["Mortalidade /100k"] = (df_reg_grp["total_obitos"] / df_reg_grp["populacao"] * 100000).round(1)
            df_reg_grp.columns = ["Região de Saúde", "População", "Casos Confirmados", "Óbitos", "Incidência / 100k", "Mortalidade / 100k"]
            st.dataframe(df_reg_grp, use_container_width=True, hide_index=True)
            
    with col_b:
        st.markdown("#### Visualização dos Primeiros Dados")
        if modo_ativo == "CSV":
            colunas = {"DataNotificacao": "Notificação", "Municipio": "Município",
                       "Classificacao": "Classificação",
                       "FaixaEtaria": "Faixa etária"}
            previa = df_filtrado.head(20)[list(colunas)].rename(columns=colunas)
            previa["Notificação"] = previa["Notificação"].dt.strftime("%d/%m/%Y")
            previa = previa.astype(object).where(previa.notna(), "—")
            st.dataframe(previa, use_container_width=True, hide_index=True)
        else:
            st.dataframe(df_ind_fil.sort_values(by="total_confirmados", ascending=False).head(20), use_container_width=True, hide_index=True)

# ═══════════════════════════════════════════════════════════════════════════════
# TAB 2 · CASOS & DATA MART
# ═══════════════════════════════════════════════════════════════════════════════
with tab2:
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("#### Notificações por Classificação")
        if modo_ativo == "CSV":
            freq = df_filtrado["Classificacao"].value_counts()
            fig, ax = plt.subplots(figsize=(6, 3.5))
            colors = [ACCENT, DANGER, WARNING, ACCENT2, PURPLE][:len(freq)]
            bars = ax.barh(freq.index, freq.values, color=colors)
            for bar, val in zip(bars, freq.values):
                ax.text(bar.get_width() + max(freq.values) * 0.01,
                        bar.get_y() + bar.get_height() / 2,
                        f"{br(val)}", va="center", fontsize=9, color=GRAY)
            ax.set_xlabel("Notificações")
            ax.grid(axis="x")
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
        else:
            # Query do DW para obter distribuição de todas classificações reais
            sql_class = """
                SELECT c.classificacao, SUM(f.qtd_notificacao) as total
                FROM dw.fato_notificacao_covid f
                JOIN dw.dim_classificacao c ON c.sk_class = f.sk_class
                GROUP BY c.classificacao
                ORDER BY total DESC;
            """
            freq = query_db(sql_class, engine)
            fig, ax = plt.subplots(figsize=(6, 3.5))
            colors = [ACCENT, DANGER, WARNING, ACCENT2, PURPLE][:len(freq)]
            bars = ax.barh(freq["classificacao"], freq["total"], color=colors)
            for bar, val in zip(bars, freq["total"]):
                ax.text(bar.get_width() + max(freq["total"]) * 0.01,
                        bar.get_y() + bar.get_height() / 2,
                        f"{br(val)}", va="center", fontsize=9, color=GRAY)
            ax.set_xlabel("Notificações")
            ax.grid(axis="x")
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
            
    with col2:
        st.markdown("#### Top 10 Municípios por Casos")
        if modo_ativo == "CSV":
            top10 = df_filtrado["Municipio"].value_counts().head(10)
            fig, ax = plt.subplots(figsize=(6, 3.5))
            palette = plt.cm.Blues_r(np.linspace(0.25, 0.85, 10))
            bars = ax.barh(top10.index[::-1], top10.values[::-1], color=palette)
            for bar, val in zip(bars, top10.values[::-1]):
                ax.text(bar.get_width() + max(top10.values) * 0.01,
                        bar.get_y() + bar.get_height() / 2,
                        f"{br(val)}", va="center", fontsize=8, color=GRAY)
            ax.grid(axis="x")
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
        else:
            top10 = df_ind_fil.sort_values(by="total_confirmados", ascending=False).head(10)
            fig, ax = plt.subplots(figsize=(6, 3.5))
            palette = plt.cm.Blues_r(np.linspace(0.25, 0.85, 10))
            bars = ax.barh(top10["municipio"].values[::-1], top10["total_confirmados"].values[::-1], color=palette)
            for bar, val in zip(bars, top10["total_confirmados"].values[::-1]):
                ax.text(bar.get_width() + max(top10["total_confirmados"]) * 0.01,
                        bar.get_y() + bar.get_height() / 2,
                        f"{br(val)}", va="center", fontsize=8, color=GRAY)
            ax.grid(axis="x")
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)

    st.markdown("---")
    
    st.markdown("#### Tabela Cruzada – Top 5 Municípios × Evolução Clínico-Estatística")
    if modo_ativo == "CSV":
        if all(c in df_filtrado.columns for c in ["Classificacao", "Municipio", "Evolucao"]):
            conf_df = df_filtrado[df_filtrado["Classificacao"] == "Confirmados"]
            top5_mun = conf_df["Municipio"].value_counts().head(5).index.tolist()
            conf5    = conf_df[conf_df["Municipio"].isin(top5_mun)]
            cross    = pd.crosstab(conf5["Municipio"], conf5["Evolucao"])
            st.dataframe(cross, use_container_width=True)
    else:
        # Consulta avançada no DW extraindo cruzamento da fato com localidade e classificação
        sql_cross = """
            SELECT 
                l.municipio,
                c.evolucao,
                SUM(f.qtd_notificacao) as total
            FROM dw.fato_notificacao_covid f
            JOIN dw.dim_localidade l ON l.sk_local = f.sk_local
            JOIN dw.dim_classificacao c ON c.sk_class = f.sk_class
            WHERE l.municipio IN (
                SELECT municipio 
                FROM mart.v_indicadores_municipais 
                ORDER BY total_confirmados DESC 
                LIMIT 5
            ) AND c.classificacao = 'Confirmados'
            GROUP BY l.municipio, c.evolucao;
        """
        try:
            df_cross = query_db(sql_cross, engine)
            df_pivot = df_cross.pivot(index="municipio", columns="evolucao", values="total").fillna(0).astype(int)
            st.dataframe(df_pivot, use_container_width=True)
        except Exception as e:
            st.error(f"Erro ao processar tabela cruzada: {e}")

# ═══════════════════════════════════════════════════════════════════════════════
# TAB 3 · PERFIL EPIDEMIOLÓGICO
# ═══════════════════════════════════════════════════════════════════════════════
with tab3:
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("#### Distribuição por Sexo")
        if modo_ativo == "CSV":
            sexo_counts = df_filtrado["Sexo"].value_counts(dropna=True)
            labels_map  = {"F": "Feminino", "M": "Masculino", "I": "Ignorado"}
            labels      = [labels_map.get(x, x) for x in sexo_counts.index]
            fig, ax = plt.subplots(figsize=(5, 4))
            wedge_kw = {"edgecolor": "#0d1117", "linewidth": 2}
            ax.pie(sexo_counts.values, labels=labels, autopct=lambda p: br(p, 1) + "%",
                   colors=[PURPLE, ACCENT, GRAY], startangle=90,
                   wedgeprops=wedge_kw, textprops={"fontsize": 11})
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
        else:
            # Query agregada rápida na fato do data mart
            mun_filter_sql = "" if filtro_mun == "Todos" else "WHERE municipio = :mun"
            sql_sex = f"""
                SELECT sexo, SUM(qtd_notificacoes) as total
                FROM mart.fato_monitoramento_semanal
                {mun_filter_sql}
                GROUP BY sexo;
            """
            df_sex = query_db(sql_sex, engine, {"mun": filtro_mun})
            labels_map = {"F": "Feminino", "M": "Masculino", "I": "Ignorado", "Desconhecido": "Ignorado"}
            df_sex["sexo_label"] = df_sex["sexo"].map(labels_map).fillna(df_sex["sexo"])
            
            fig, ax = plt.subplots(figsize=(5, 4))
            wedge_kw = {"edgecolor": "#0d1117", "linewidth": 2}
            ax.pie(df_sex["total"], labels=df_sex["sexo_label"], autopct=lambda p: br(p, 1) + "%",
                   colors=[PURPLE, ACCENT, GRAY], startangle=90,
                   wedgeprops=wedge_kw, textprops={"fontsize": 11})
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
            
    with col2:
        st.markdown("#### Casos por Faixa Etária")
        if modo_ativo == "CSV":
            ordem = ["0-4","5-9","10-19","20-29","30-39","40-49","50-59","60-69","70-79","80+"]
            fe = df_filtrado["FaixaEtaria"].map(faixa_curta).value_counts().reindex(ordem, fill_value=0)
            fig, ax = plt.subplots(figsize=(6, 3.8))
            cores = [DANGER if v == fe.max() else ACCENT for v in fe.values]
            bars = ax.bar(fe.index, fe.values, color=cores)
            for bar, val in zip(bars, fe.values):
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(fe.values) * 0.01,
                        f"{br(val)}", ha="center", fontsize=8, color=GRAY)
            ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: br(v)))
            plt.xticks(rotation=30)
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
        else:
            mun_filter_sql = "" if filtro_mun == "Todos" else "WHERE municipio = :mun"
            sql_age = f"""
                SELECT faixa_etaria, SUM(qtd_notificacoes) as total
                FROM mart.fato_monitoramento_semanal
                {mun_filter_sql}
                GROUP BY faixa_etaria;
            """
            fe = query_db(sql_age, engine, {"mun": filtro_mun})
            
            # Ordena a faixa etária de forma lógica
            ordem = ["0-4","5-9","10-19","20-29","30-39","40-49","50-59","60-69","70-79","80+","Desconhecida"]
            fe["faixa_etaria"] = pd.Categorical(fe["faixa_etaria"], categories=ordem, ordered=True)
            fe = fe.sort_values("faixa_etaria")
            
            fig, ax = plt.subplots(figsize=(6, 3.8))
            cores = [DANGER if v == fe["total"].max() else ACCENT for v in fe["total"]]
            bars = ax.bar(fe["faixa_etaria"].astype(str), fe["total"], color=cores)
            for bar, val in zip(bars, fe["total"]):
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + fe["total"].max() * 0.01,
                        f"{br(val)}", ha="center", fontsize=8, color=GRAY)
            ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: br(v)))
            plt.xticks(rotation=30)
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)

# ═══════════════════════════════════════════════════════════════════════════════
# TAB 4 · CLÍNICO (DW)
# ═══════════════════════════════════════════════════════════════════════════════
with tab4:
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("#### Sintomas mais Frequentes (Sim)")
        if modo_ativo == "CSV":
            cols_sint = {
                "Febre": "Febre", "DificuldadeRespiratoria": "Dif. Respiratória",
                "Tosse": "Tosse", "Coriza": "Coriza", "DorGarganta": "Dor de Garganta",
                "Diarreia": "Diarreia", "Cefaleia": "Cefaleia"
            }
            sint_data = {nome: (df_filtrado[col] == "Sim").sum()
                         for col, nome in cols_sint.items() if col in df_filtrado.columns}
            if sint_data:
                sint_s = pd.Series(sint_data).sort_values(ascending=True)
                fig, ax = plt.subplots(figsize=(6, 4))
                bars = ax.barh(sint_s.index, sint_s.values, color=plt.cm.YlOrRd(np.linspace(0.3, 0.9, len(sint_s))))
                for bar, val in zip(bars, sint_s.values):
                    ax.text(bar.get_width() + max(sint_s.values) * 0.01,
                            bar.get_y() + bar.get_height() / 2,
                            f"{br(val)}", va="center", fontsize=9, color=GRAY)
                ax.grid(axis="x")
                fig.tight_layout()
                st.pyplot(fig)
                plt.close(fig)
        else:
            # Query direta na dimensão dw.dim_sintomas via DW
            sql_sint = """
                SELECT 
                    SUM(CASE WHEN s.febre = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Febre",
                    SUM(CASE WHEN s.dif_respiratoria = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Dif. Respiratória",
                    SUM(CASE WHEN s.tosse = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Tosse",
                    SUM(CASE WHEN s.coriza = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Coriza",
                    SUM(CASE WHEN s.dor_garganta = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Dor de Garganta",
                    SUM(CASE WHEN s.diarreia = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Diarreia",
                    SUM(CASE WHEN s.cefaleia = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Cefaleia"
                FROM dw.fato_notificacao_covid f
                JOIN dw.dim_sintomas s ON s.sk_sint = f.sk_sint;
            """
            try:
                df_sint = query_db(sql_sint, engine)
                sint_s = df_sint.iloc[0].sort_values(ascending=True)
                fig, ax = plt.subplots(figsize=(6, 4))
                bars = ax.barh(sint_s.index, sint_s.values, color=plt.cm.YlOrRd(np.linspace(0.3, 0.9, len(sint_s))))
                for bar, val in zip(bars, sint_s.values):
                    ax.text(bar.get_width() + max(sint_s.values) * 0.01,
                            bar.get_y() + bar.get_height() / 2,
                            f"{br(val)}", va="center", fontsize=9, color=GRAY)
                ax.grid(axis="x")
                fig.tight_layout()
                st.pyplot(fig)
                plt.close(fig)
            except Exception as e:
                st.error(f"Erro ao carregar sintomas do DW: {e}")
                
    with col2:
        st.markdown("#### Comorbidades presentes nos Óbitos por COVID-19")
        if modo_ativo == "CSV":
            if "Evolucao" in df_filtrado.columns:
                obitos_df = df_filtrado[df_filtrado["Evolucao"] == "Óbito pelo COVID-19"]
                cols_comor = {
                    "ComorbidadePulmao": "Doença Pulmonar", "ComorbidadeCardio": "Cardiovascular",
                    "ComorbidadeRenal": "Doença Renal", "ComorbidadeDiabetes": "Diabetes",
                    "ComorbidadeTabagismo": "Tabagismo", "ComorbidadeObesidade": "Obesidade"
                }
                comor_data = {nome: (obitos_df[col] == "Sim").sum()
                              for col, nome in cols_comor.items() if col in obitos_df.columns}
                if comor_data:
                    comor_s = pd.Series(comor_data).sort_values(ascending=True)
                    fig, ax = plt.subplots(figsize=(6, 4))
                    bars = ax.barh(comor_s.index, comor_s.values, color=plt.cm.Reds(np.linspace(0.4, 0.9, len(comor_s))))
                    for bar, val in zip(bars, comor_s.values):
                        ax.text(bar.get_width() + max(comor_s.values, default=1) * 0.01,
                                bar.get_y() + bar.get_height() / 2,
                                f"{br(val)}", va="center", fontsize=9, color=GRAY)
                    ax.grid(axis="x")
                    fig.tight_layout()
                    st.pyplot(fig)
                    plt.close(fig)
        else:
            # Query com joins no DW para verificar comorbidade nos óbitos
            sql_comor = """
                SELECT 
                    SUM(CASE WHEN c.com_pulmao = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Doença Pulmonar",
                    SUM(CASE WHEN c.com_cardio = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Cardiovascular",
                    SUM(CASE WHEN c.com_renal = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Doença Renal",
                    SUM(CASE WHEN c.com_diabetes = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Diabetes",
                    SUM(CASE WHEN c.com_tabagismo = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Tabagismo",
                    SUM(CASE WHEN c.com_obesidade = 'Sim' THEN f.qtd_notificacao ELSE 0 END) as "Obesidade"
                FROM dw.fato_notificacao_covid f
                JOIN dw.dim_comorbidade c ON c.sk_como = f.sk_como
                JOIN dw.dim_classificacao cl ON cl.sk_class = f.sk_class
                WHERE cl.evolucao = 'Óbito pelo COVID-19';
            """
            try:
                df_comor = query_db(sql_comor, engine)
                comor_s = df_comor.iloc[0].sort_values(ascending=True)
                fig, ax = plt.subplots(figsize=(6, 4))
                bars = ax.barh(comor_s.index, comor_s.values, color=plt.cm.Reds(np.linspace(0.4, 0.9, len(comor_s))))
                for bar, val in zip(bars, comor_s.values):
                    ax.text(bar.get_width() + max(comor_s.values) * 0.01,
                            bar.get_y() + bar.get_height() / 2,
                            f"{br(val)}", va="center", fontsize=9, color=GRAY)
                ax.grid(axis="x")
                fig.tight_layout()
                st.pyplot(fig)
                plt.close(fig)
            except Exception as e:
                st.error(f"Erro ao carregar comorbidades do DW: {e}")

# ═══════════════════════════════════════════════════════════════════════════════
# TAB 5 · TEMPORAL (DW & Mart)
# ═══════════════════════════════════════════════════════════════════════════════
with tab5:
    st.markdown("#### Evolução Temporal das Notificações")
    if modo_ativo == "CSV":
        if "DataNotificacao" in df_filtrado.columns:
            df_temp = df_filtrado.dropna(subset=["DataNotificacao"]).copy()
            df_temp["AnoMes"] = df_temp["DataNotificacao"].dt.to_period("M")
            serie = df_temp.groupby("AnoMes").size().reset_index(name="Notificacoes")
            serie["AnoMes_str"] = serie["AnoMes"].astype(str)
            
            fig, ax = plt.subplots(figsize=(14, 5))
            x = np.arange(len(serie))
            ax.fill_between(x, serie["Notificacoes"], alpha=0.15, color=ACCENT)
            ax.plot(x, serie["Notificacoes"], color=ACCENT, linewidth=2, marker="o", markersize=4)
            
            idx_pico = serie["Notificacoes"].idxmax()
            ax.scatter(idx_pico, serie["Notificacoes"].iloc[idx_pico], color=DANGER, s=120, zorder=5)
            ax.annotate(
                f"Pico\n{serie['AnoMes_str'].iloc[idx_pico]}\n{br(serie['Notificacoes'].iloc[idx_pico])}",
                xy=(idx_pico, serie["Notificacoes"].iloc[idx_pico]),
                xytext=(idx_pico, serie["Notificacoes"].iloc[idx_pico] * 1.12),
                ha="center", fontsize=8, color=DANGER,
                arrowprops=dict(arrowstyle="->", color=DANGER),
            )
            
            tick_step = max(1, len(serie) // 12)
            ax.set_xticks(x[::tick_step])
            ax.set_xticklabels(serie["AnoMes_str"].iloc[::tick_step], rotation=45, ha="right")
            ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{br(int(v))}"))
            ax.grid(axis="y")
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
    else:
        # PostgreSQL Temporal analysis - query grouped temporal trends from dim_tempo
        sql_temp = """
            SELECT 
                t.ano_mes,
                SUM(f.qtd_notificacao) as total
            FROM dw.fato_notificacao_covid f
            JOIN dw.dim_tempo t ON t.sk_tempo = f.sk_data_notificacao
            WHERE t.sk_tempo <> -1
            GROUP BY t.ano_mes
            ORDER BY t.ano_mes;
        """
        try:
            serie = query_db(sql_temp, engine)
            fig, ax = plt.subplots(figsize=(14, 5))
            x = np.arange(len(serie))
            ax.fill_between(x, serie["total"], alpha=0.15, color=ACCENT)
            ax.plot(x, serie["total"], color=ACCENT, linewidth=2, marker="o", markersize=4)
            
            idx_pico = serie["total"].idxmax()
            ax.scatter(idx_pico, serie["total"].iloc[idx_pico], color=DANGER, s=120, zorder=5)
            ax.annotate(
                f"Pico\n{serie['ano_mes'].iloc[idx_pico]}\n{br(serie['total'].iloc[idx_pico])}",
                xy=(idx_pico, serie["total"].iloc[idx_pico]),
                xytext=(idx_pico, serie["total"].iloc[idx_pico] * 1.12),
                ha="center", fontsize=8, color=DANGER,
                arrowprops=dict(arrowstyle="->", color=DANGER),
            )
            
            tick_step = max(1, len(serie) // 12)
            ax.set_xticks(x[::tick_step])
            ax.set_xticklabels(serie["ano_mes"].iloc[::tick_step], rotation=45, ha="right")
            ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{br(int(v))}"))
            ax.grid(axis="y")
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
        except Exception as e:
            st.error(f"Erro ao carregar dados temporais do DW: {e}")

# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown(
    "<p style='text-align:center; color:#8b949e; font-size:0.75rem; font-family:IBM Plex Mono,monospace;'>"
    "Dashboard BI · COVID-19 Espírito Santo · Arquitetura Data Warehouse & Data Mart (Unidade 3)"
    "</p>",
    unsafe_allow_html=True
)
