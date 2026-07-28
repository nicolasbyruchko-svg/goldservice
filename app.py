import os
from datetime import datetime, date, timedelta
import pandas as pd
import streamlit as st

DB_URL = os.getenv("DATABASE_URL", "")
P = "%s" if DB_URL else "?"

if DB_URL:
    import psycopg2
    import psycopg2.extras
else:
    import sqlite3

# ─── CONFIGURAÇÃO DA PÁGINA ────────────────────────────────────────────────

st.set_page_config(
    page_title="Gestão de Estoque - Uniformes e EPIs",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── SISTEMA DE CORES E ESPAÇAMENTO ────────────────────────────────────────
# Paleta única usada em toda a aplicação. Alterar aqui reflete em tudo.

AZUL = "#1E3A5F"          # cor primária (marca)
AZUL_ESCURO = "#132A45"   # sidebar / hover escuro
AZUL_CLARO = "#EAF1FA"    # fundos suaves sobre branco
DOURADO = "#D4AF37"       # cor de destaque (marca)
DOURADO_SUAVE = "#FBF3DC" # fundo de alertas/avisos
FUNDO = "#F4F7FB"         # fundo geral da página
BRANCO = "#FFFFFF"
TEXTO = "#1A202C"         # texto principal
TEXTO_SUAVE = "#5B6577"   # texto secundário / captions
BORDA = "#E2E8F0"         # bordas sutis
SUCESSO = "#1E7A46"
ERRO = "#B3261E"
RAIO = "10px"             # raio de borda padrão (cards, inputs, botões)
SOMBRA = "0 1px 3px rgba(16, 30, 54, 0.06)"

# ─── BANCO DE DADOS ────────────────────────────────────────────────────────

def get_connection():
    if DB_URL:
        return psycopg2.connect(DB_URL)
    conn = sqlite3.connect("estoque.db", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _sql(sql):
    """Substitui placeholders ? por %s se estiver usando PostgreSQL."""
    return sql.replace("?", "%s") if DB_URL else sql


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    if DB_URL:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categorias (
                id SERIAL PRIMARY KEY,
                nome VARCHAR NOT NULL UNIQUE
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS itens (
                id SERIAL PRIMARY KEY,
                nome VARCHAR NOT NULL,
                categoria_id INTEGER NOT NULL,
                modelo VARCHAR NOT NULL DEFAULT '',
                tamanho VARCHAR NOT NULL,
                quantidade INTEGER NOT NULL DEFAULT 0,
                estoque_minimo INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (categoria_id) REFERENCES categorias(id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS movimentacoes_entrada (
                id SERIAL PRIMARY KEY,
                item_id INTEGER NOT NULL,
                quantidade INTEGER NOT NULL,
                data DATE NOT NULL DEFAULT CURRENT_DATE,
                observacao TEXT DEFAULT '',
                FOREIGN KEY (item_id) REFERENCES itens(id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS movimentacoes_ajuste (
                id SERIAL PRIMARY KEY,
                item_id INTEGER NOT NULL,
                quantidade_anterior INTEGER NOT NULL,
                quantidade_nova INTEGER NOT NULL,
                diferenca INTEGER NOT NULL,
                data DATE NOT NULL DEFAULT CURRENT_DATE,
                observacao TEXT DEFAULT '',
                FOREIGN KEY (item_id) REFERENCES itens(id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS movimentacoes_saida (
                id SERIAL PRIMARY KEY,
                item_id INTEGER NOT NULL,
                quantidade INTEGER NOT NULL,
                colaborador_nome VARCHAR NOT NULL,
                colaborador_matricula VARCHAR NOT NULL,
                centro_custo VARCHAR NOT NULL,
                data DATE NOT NULL DEFAULT CURRENT_DATE,
                hora VARCHAR NOT NULL,
                FOREIGN KEY (item_id) REFERENCES itens(id)
            )
        """)
        placeholder = "%s"
    else:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categorias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL UNIQUE
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS itens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                categoria_id INTEGER NOT NULL,
                modelo TEXT NOT NULL DEFAULT '',
                tamanho TEXT NOT NULL,
                quantidade INTEGER NOT NULL DEFAULT 0,
                estoque_minimo INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (categoria_id) REFERENCES categorias(id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS movimentacoes_entrada (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                quantidade INTEGER NOT NULL,
                data DATE NOT NULL DEFAULT (date('now')),
                observacao TEXT DEFAULT '',
                FOREIGN KEY (item_id) REFERENCES itens(id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS movimentacoes_ajuste (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                quantidade_anterior INTEGER NOT NULL,
                quantidade_nova INTEGER NOT NULL,
                diferenca INTEGER NOT NULL,
                data DATE NOT NULL DEFAULT (date('now')),
                observacao TEXT DEFAULT '',
                FOREIGN KEY (item_id) REFERENCES itens(id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS movimentacoes_saida (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                quantidade INTEGER NOT NULL,
                colaborador_nome TEXT NOT NULL,
                colaborador_matricula TEXT NOT NULL,
                centro_custo TEXT NOT NULL,
                data DATE NOT NULL DEFAULT (date('now')),
                hora TEXT NOT NULL,
                FOREIGN KEY (item_id) REFERENCES itens(id)
            )
        """)
        placeholder = "?"

    cursor.execute("SELECT COUNT(*) FROM categorias")
    if cursor.fetchone()[0] == 0:
        for cat in ["Jaleco", "Calça", "Sapato EPI"]:
            cursor.execute(f"INSERT INTO categorias (nome) VALUES ({placeholder})", (cat,))

    conn.commit()
    conn.close()


def seed_exemplo():
    conn = get_connection()
    cursor = conn.cursor()
    p = "%s" if DB_URL else "?"

    cursor.execute(
        "CREATE TABLE IF NOT EXISTS app_config (chave VARCHAR PRIMARY KEY, valor VARCHAR)"
    )
    cursor.execute(f"SELECT valor FROM app_config WHERE chave = 'seed_aplicado'")
    if cursor.fetchone():
        conn.close()
        return

    cursor.execute("SELECT COUNT(*) FROM itens")
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT id, nome FROM categorias")
        rows = cursor.fetchall()
        if DB_URL:
            cats = {row[1]: row[0] for row in rows}
        else:
            cats = {row["nome"]: row["id"] for row in rows}

        exemplos = [
            ("Jaleco Manga Longa", "Jaleco", "Tradicional", "PP", 10, 5),
            ("Jaleco Manga Longa", "Jaleco", "Tradicional", "P", 15, 5),
            ("Jaleco Manga Longa", "Jaleco", "Tradicional", "M", 20, 5),
            ("Jaleco Manga Longa", "Jaleco", "Tradicional", "G", 18, 5),
            ("Jaleco Manga Longa", "Jaleco", "Tradicional", "GG", 12, 5),
            ("Jaleco Manga Longa", "Jaleco", "Tradicional", "XGG", 8, 5),
            ("Calça Profissional", "Calça", "Brim", "PP", 10, 5),
            ("Calça Profissional", "Calça", "Brim", "P", 12, 5),
            ("Calça Profissional", "Calça", "Brim", "M", 18, 5),
            ("Calça Profissional", "Calça", "Brim", "G", 16, 5),
            ("Calça Profissional", "Calça", "Brim", "GG", 10, 5),
            ("Calça Profissional", "Calça", "Brim", "XGG", 6, 5),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "34", 5, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "35", 5, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "36", 8, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "37", 10, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "38", 12, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "39", 14, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "40", 15, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "41", 12, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "42", 10, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "43", 8, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "44", 6, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "45", 4, 3),
            ("Sapato EPI Bico de Aço", "Sapato EPI", "Couro", "46", 3, 3),
        ]
        for nome, cat_nome, modelo, tamanho, qtd_ex, minimo in exemplos:
            cursor.execute(
                f"""INSERT INTO itens (nome, categoria_id, modelo, tamanho, quantidade, estoque_minimo)
                   VALUES ({p}, {p}, {p}, {p}, {p}, {p})""",
                (nome, cats[cat_nome], modelo, tamanho, qtd_ex, minimo),
            )

    if DB_URL:
        cursor.execute(
            "INSERT INTO app_config (chave, valor) VALUES ('seed_aplicado', '1') ON CONFLICT (chave) DO UPDATE SET valor = '1'"
        )
    else:
        cursor.execute(
            "INSERT OR REPLACE INTO app_config (chave, valor) VALUES ('seed_aplicado', '1')"
        )
    conn.commit()
    conn.close()


# ─── FUNÇÕES DE CONSULTA ───────────────────────────────────────────────────

def carregar_itens():
    conn = get_connection()
    df = pd.read_sql_query(
        """SELECT i.id, i.nome AS "Item", c.nome AS "Categoria",
                  i.modelo AS "Modelo", i.tamanho AS "Tamanho",
                  i.quantidade AS "Estoque", i.estoque_minimo AS "Estoque Mínimo"
           FROM itens i
           JOIN categorias c ON i.categoria_id = c.id
           ORDER BY c.nome, i.nome, i.tamanho""",
        conn,
    )
    conn.close()
    return df


def carregar_entradas():
    conn = get_connection()
    df = pd.read_sql_query(
        """SELECT e.id, i.nome AS "Item", c.nome AS "Categoria",
                  i.modelo AS "Modelo", i.tamanho AS "Tamanho",
                  e.quantidade AS "Quantidade",
                  e.observacao AS "Observacao",
                  e.data AS "Data"
           FROM movimentacoes_entrada e
           JOIN itens i ON e.item_id = i.id
           JOIN categorias c ON i.categoria_id = c.id
           ORDER BY e.data DESC, e.id DESC""",
        conn,
    )
    conn.close()
    if not df.empty:
        df["Colaborador"] = df["Observacao"].str.extract(r'Colaborador:\s*(.*?)\s*\|\s*Contrato:')
        df["Contrato"] = df["Observacao"].str.extract(r'Contrato:\s*(.*)')
        df = df.drop(columns=["Observacao"])
    return df


def carregar_ajustes():
    conn = get_connection()
    df = pd.read_sql_query(
        """SELECT a.id, i.nome AS "Item", c.nome AS "Categoria",
                  i.modelo AS "Modelo", i.tamanho AS "Tamanho",
                  a.quantidade_anterior AS "Qtde Anterior",
                  a.quantidade_nova AS "Qtde Nova",
                  a.diferenca AS "Diferença",
                  a.data AS "Data", a.observacao AS "Observação"
           FROM movimentacoes_ajuste a
           JOIN itens i ON a.item_id = i.id
           JOIN categorias c ON i.categoria_id = c.id
           ORDER BY a.data DESC, a.id DESC""",
        conn,
    )
    conn.close()
    return df


def carregar_saidas():
    conn = get_connection()
    df = pd.read_sql_query(
        """SELECT s.id, i.nome AS "Item", c.nome AS "Categoria",
                  i.modelo AS "Modelo", i.tamanho AS "Tamanho",
                  s.quantidade AS "Quantidade",
                  s.colaborador_nome AS "Colaborador",
                  s.colaborador_matricula AS "Matrícula",
                  s.centro_custo AS "Centro de Custo",
                  s.data AS "Data", s.hora AS "Hora"
           FROM movimentacoes_saida s
           JOIN itens i ON s.item_id = i.id
           JOIN categorias c ON i.categoria_id = c.id
           ORDER BY s.data DESC, s.hora DESC""",
        conn,
    )
    conn.close()
    return df


# ─── CSS CUSTOMIZADO ───────────────────────────────────────────────────────

def aplicar_estilo():
    st.markdown(
        f"""
        <style>
            /* ── BASE ─────────────────────────────────────────────────── */
            html, body, [class*="css"] {{
                font-family: 'Segoe UI', 'Poppins', sans-serif;
            }}

            .stApp, section[data-testid="stMain"] {{
                background-color: {FUNDO} !important;
            }}

            /* respiro lateral e vertical mais confortável no conteúdo */
            div[data-testid="stMainBlockContainer"] {{
                padding-top: 2rem;
                max-width: 1200px;
            }}

            /* ── TIPOGRAFIA ───────────────────────────────────────────── */
            h1 {{
                color: {AZUL};
                font-weight: 700;
                font-size: 1.9rem;
                margin-bottom: 0.2rem;
            }}
            h2, h3, h4 {{ color: {AZUL}; font-weight: 600; }}
            p, li, span, label {{ color: {TEXTO}; }}
            [data-testid="stCaptionContainer"] {{
                color: {TEXTO_SUAVE} !important;
                font-size: 0.92rem;
            }}

            /* ── BOTÕES ───────────────────────────────────────────────── */
            .stButton > button, .stFormSubmitButton > button {{
                background-color: {AZUL};
                color: {BRANCO};
                border-radius: {RAIO};
                border: none;
                padding: 0.5rem 1.3rem;
                font-weight: 600;
                transition: background-color 0.15s ease, color 0.15s ease;
            }}
            .stButton > button:hover, .stFormSubmitButton > button:hover {{
                background-color: {DOURADO};
                color: {AZUL};
            }}
            .stDownloadButton > button {{
                background-color: {BRANCO};
                color: {AZUL};
                border: 1.5px solid {AZUL};
                border-radius: {RAIO};
                font-weight: 600;
            }}
            .stDownloadButton > button:hover {{
                background-color: {AZUL_CLARO};
                border-color: {DOURADO};
            }}

            /* ── CARDS DE MÉTRICA (Dashboard) ────────────────────────── */
            div[data-testid="stMetric"] {{
                background: linear-gradient(135deg, {AZUL} 0%, #2A507A 100%);
                border-radius: 12px;
                padding: 1.1rem 1.3rem;
                box-shadow: {SOMBRA};
            }}
            div[data-testid="stMetric"] label {{
                color: rgba(255,255,255,0.8) !important;
                font-weight: 500;
                font-size: 0.85rem;
            }}
            div[data-testid="stMetric"] [data-testid="stMetricValue"] {{
                color: {BRANCO} !important;
                font-weight: 700;
            }}

            /* ── ALERTA EM DESTAQUE (dourado) ────────────────────────── */
            .card-dourado {{
                background: {DOURADO_SUAVE};
                border-left: 5px solid {DOURADO};
                padding: 1rem 1.5rem;
                border-radius: {RAIO};
                margin: 0.5rem 0 1rem 0;
                color: {TEXTO};
            }}

            /* ── FORMULÁRIOS: cada formulário vira um "cartão" ───────── */
            div[data-testid="stForm"] {{
                background: {BRANCO};
                border: 1px solid {BORDA};
                border-radius: 14px;
                padding: 1.6rem 1.8rem 1.2rem 1.8rem;
                box-shadow: {SOMBRA};
            }}

            /* ── CAIXAS DE INFORMAÇÃO / ALERTA NATIVAS DO STREAMLIT ──── */
            div[data-testid="stAlert"] {{
                border-radius: {RAIO};
            }}

            /* ── EXPANDERS ────────────────────────────────────────────── */
            div[data-testid="stExpander"] {{
                border: 1px solid {BORDA};
                border-radius: {RAIO};
                background: {BRANCO};
            }}

            /* ── TABELAS ──────────────────────────────────────────────── */
            div[data-testid="stDataFrame"] {{
                border-radius: {RAIO};
                overflow: hidden;
                border: 1px solid {BORDA};
            }}

            /* ── CAMPOS DE ENTRADA ────────────────────────────────────── */
            .stTextInput input, .stNumberInput input, .stDateInput input,
            div[data-baseweb="select"] > div {{
                background-color: {BRANCO} !important;
                color: {TEXTO} !important;
                border-radius: 8px !important;
                border: 1px solid #CBD5E0 !important;
            }}
            .stTextInput label, .stSelectbox label, .stNumberInput label,
            .stDateInput label, .stMultiSelect label {{
                color: {TEXTO} !important;
                font-weight: 500;
                font-size: 0.92rem;
            }}

            /* ── SIDEBAR ──────────────────────────────────────────────── */
            section[data-testid="stSidebar"] {{
                background: linear-gradient(180deg, {AZUL} 0%, {AZUL_ESCURO} 100%);
            }}
            section[data-testid="stSidebar"] * {{
                color: {BRANCO} !important;
            }}
            section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {{
                color: rgba(255,255,255,0.65) !important;
            }}

            .sidebar-logo {{
                text-align: center;
                padding: 0.5rem 0 1rem 0;
            }}
            .sidebar-logo h2 {{
                margin: 0.2rem 0 0 0;
                font-size: 1.25rem;
                letter-spacing: 0.3px;
            }}
            .sidebar-logo .sub {{
                color: {DOURADO} !important;
                font-weight: 600;
                font-size: 0.85rem;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }}

            /* itens do menu de navegação com estado "selecionado" evidente */
            section[data-testid="stSidebar"] div[role="radiogroup"] label {{
                padding: 0.55rem 0.8rem;
                border-radius: 8px;
                margin-bottom: 0.15rem;
                transition: background-color 0.15s ease;
            }}
            section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {{
                background-color: rgba(255,255,255,0.08);
            }}
            section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{
                background-color: {DOURADO};
            }}
            section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) * {{
                color: {AZUL} !important;
                font-weight: 700;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def cabecalho(icone: str, titulo: str, subtitulo: str):
    """Renderiza o título e a legenda de cada aba de forma padronizada,
    garantindo a mesma hierarquia visual em toda a aplicação."""
    st.markdown(f"<h1>{icone} {titulo}</h1>", unsafe_allow_html=True)
    st.caption(subtitulo)
    st.write("")


# ─── PAINEL LATERAL ────────────────────────────────────────────────────────

def sidebar_nav():
    with st.sidebar:
        logo_path = r"C:\Users\Nicolas Byruchko\Desktop\PAGINAS GOLD\Página GS Ext\logo.png"
        if os.path.exists(logo_path):
            import base64
            with open(logo_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            st.markdown(
                f"""<div style="text-align:center; padding:0.5rem 0 1rem 0;">
                    <img src="data:image/png;base64,{b64}" style="width:160px;" />
                </div>""",
                unsafe_allow_html=True,
            )
        st.markdown(
            """<div style="text-align:center;">
                <div class="sub">Uniformes &amp; EPIs</div>
            </div>""",
            unsafe_allow_html=True,
        )
        st.divider()

        st.caption("Escolha uma opção para começar")
        pagina = st.radio(
            "Navegação",
            [
                "📊 Dashboard",
                "📦 Cadastro de Itens",
                "📥 Devolução de Uniforme",
                "📤 Retirada de EPI",
                "🗑️ Excluir Itens",
                "⚖️ Ajuste de Estoque",
                "📋 Relatórios de Saída",
                "📋 Relatório de Devolução",
                "📋 Relatório de Ajustes",
            ],
            label_visibility="collapsed",
        )

        st.divider()
        st.caption(f"📅 {datetime.now().strftime('%d/%m/%Y %H:%M')}")

    return pagina


# ─── ABAS ──────────────────────────────────────────────────────────────────

def aba_dashboard():
    cabecalho(
        "📊", "Dashboard e Visão Geral",
        "Métricas principais, alertas de itens críticos e a tabela completa do estoque.",
    )

    df = carregar_itens()

    total_itens = len(df)
    total_pecas = int(df["Estoque"].sum())
    estoque_baixo = df[df["Estoque"] <= df["Estoque Mínimo"]]
    alertas = len(estoque_baixo)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total de Itens Cadastrados", total_itens)
    with col2:
        st.metric("Total de Peças em Estoque", total_pecas)
    with col3:
        st.metric("Alertas de Estoque Baixo", alertas, delta_color="inverse")

    if alertas > 0:
        st.markdown(
            f"""
            <div class="card-dourado">
                <strong>⚠️ Atenção:</strong> {alertas} item(ns) com estoque abaixo do mínimo definido.
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.expander("Ver itens com estoque crítico"):
            st.dataframe(
                estoque_baixo.drop(columns=["id"] if "id" in estoque_baixo.columns else []),
                width="stretch",
                hide_index=True,
            )
    else:
        st.success("✅ Todos os itens estão com estoque dentro do esperado.")

    st.divider()
    st.subheader("Estoque Completo")
    st.caption("Tabela com todos os itens. Itens com estoque abaixo do mínimo aparecem destacados em amarelo.")

    categorias = df["Categoria"].unique().tolist()
    filtro_cat = st.multiselect(
        "Filtrar por Categoria",
        categorias,
        default=categorias,
        help="Selecione quais categorias exibir na tabela. Deixe todas marcadas para ver o estoque completo.",
    )
    df_filtrado = df[df["Categoria"].isin(filtro_cat)] if filtro_cat else df

    # Destaque visual para linhas com estoque baixo
    def destaca_linha(row):
        if row["Estoque"] <= row["Estoque Mínimo"]:
            return ["background-color: #FFF3CD"] * len(row)
        return [""] * len(row)

    st.dataframe(
        df_filtrado.style.apply(destaca_linha, axis=1),
        width="stretch",
        hide_index=True,
        height=400,
    )


def aba_cadastro():
    cabecalho(
        "📦", "Cadastro de Itens",
        "Cadastre um novo modelo de uniforme ou EPI em todos os tamanhos de uma só vez.",
    )

    conn = get_connection()
    categorias = pd.read_sql("SELECT id, nome FROM categorias", conn)
    conn.close()

    categoria_nome = st.selectbox(
        "Categoria*",
        categorias["nome"].tolist(),
        help="Tipo do item: Jaleco (roupa superior), Calça (roupa inferior) ou Sapato EPI (calçado de segurança).",
    )

    with st.form("form_cadastro", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            nome = st.text_input(
                "Nome do Item*",
                placeholder="Ex: Jaleco Manga Longa, Calça Profissional, Sapato EPI Bico de Aço",
                help="Nome genérico do uniforme ou EPI (sem o tamanho). Ex: 'Jaleco Manga Longa' serve para todos os tamanhos.",
            )
        with col2:
            modelo = st.text_input(
                "Modelo*",
                placeholder="Ex: Tradicional, Brim, Couro, PVC",
                help="Variação específica do item. Ex: Jaleco pode ser 'Tradicional' ou 'Descartável'. Sapato pode ser 'Couro' ou 'PVC'.",
            )
            estoque_minimo = st.number_input(
                "Estoque Mínimo*",
                min_value=0,
                value=5,
                help="Quantidade mínima para disparar alerta. Quando o estoque cair abaixo deste número, aparecerá um aviso no Dashboard.",
            )

        # Grade de tamanhos
        st.markdown("#### Grade de Tamanhos")
        st.caption("Escolha em quais tamanhos este item existe. Será criado um registro para cada tamanho selecionado.")
        if categoria_nome in ["Jaleco", "Calça"]:
            tamanhos_disponiveis = ["PP", "P", "M", "G", "GG", "XGG"]
        elif categoria_nome == "Sapato EPI":
            tamanhos_disponiveis = [str(n) for n in range(34, 47)]

        tamanhos_selecionados = st.multiselect(
            "Selecione os tamanhos a cadastrar",
            tamanhos_disponiveis,
            default=tamanhos_disponiveis,
            help="PP, P, M, G, GG, XGG para roupas | 34 a 46 para sapatos.",
        )
        quantidade_inicial = st.number_input(
            "Quantidade Inicial (para cada tamanho)",
            min_value=0,
            value=10,
            help="Quantidade que será cadastrada em CADA tamanho selecionado. Ex: se escolheu P, M, G e colocou 10, serão 30 peças no total.",
        )

        submitted = st.form_submit_button("📦 Cadastrar Itens", width="stretch")

    if submitted:
        if not nome or not modelo:
            st.error("Preencha todos os campos obrigatórios (*).")
        elif not tamanhos_selecionados:
            st.error("Selecione pelo menos um tamanho.")
        else:
            conn = get_connection()
            cursor = conn.cursor()

            cat_id = int(categorias[categorias["nome"] == categoria_nome]["id"].values[0])

            registros = 0
            for tam in tamanhos_selecionados:
                cursor.execute(
                    _sql("SELECT id FROM itens WHERE nome=? AND categoria_id=? AND modelo=? AND tamanho=?"),
                    (nome, cat_id, modelo, tam),
                )
                existe = cursor.fetchone()
                if existe:
                    st.warning(f"⚠️  {nome} / {modelo} / {tam} já existe. Ignorado.")
                    continue
                cursor.execute(
                    _sql("""INSERT INTO itens (nome, categoria_id, modelo, tamanho, quantidade, estoque_minimo)
                       VALUES (?, ?, ?, ?, ?, ?)"""),
                    (nome, cat_id, modelo, tam, quantidade_inicial, estoque_minimo),
                )
                registros += 1
            conn.commit()
            conn.close()
            if registros > 0:
                st.success(f"✅ {registros} variação(ões) cadastrada(s) com sucesso!")
            else:
                st.info("Nenhum novo item foi cadastrado (todos já existem).")


def aba_entrada():
    cabecalho(
        "📥", "Devolução de Uniforme",
        "Registre a chegada de múltiplos uniformes ou EPIs de uma só vez. Adicione quantas linhas precisar.",
    )

    conn = get_connection()
    df_itens = pd.read_sql(
        """SELECT i.id, i.nome || ' / ' || i.modelo || ' - Tam. ' || i.tamanho
                  || ' (Estq: ' || i.quantidade || ')' AS descricao
           FROM itens i ORDER BY i.nome, i.modelo, i.tamanho""",
        conn,
    )
    conn.close()

    if df_itens.empty:
        st.info("Nenhum item cadastrado. Vá em 'Cadastro de Itens' primeiro.")
        return

    opcoes_lista = df_itens["descricao"].tolist()
    opcoes_dict = dict(zip(df_itens["descricao"], df_itens["id"]))

    with st.form("form_entrada_batch", clear_on_submit=True):
        st.markdown("#### Itens para entrada")
        st.caption("Use a tabela abaixo para adicionar um ou mais itens. Clique no '+' para incluir mais linhas.")

        df_edicao = st.data_editor(
            pd.DataFrame([{"Item": "", "Quantidade": 1}]),
            column_config={
                "Item": st.column_config.SelectboxColumn(
                    "Item",
                    options=opcoes_lista,
                    required=True,
                    width="large",
                ),
                "Quantidade": st.column_config.NumberColumn(
                    "Quantidade",
                    min_value=1,
                    required=True,
                ),
            },
            num_rows="dynamic",
            use_container_width=True,
        )

        st.markdown("#### Dados da Devolução")
        col1, col2 = st.columns(2)
        with col1:
            nome_colab_dev = st.text_input(
                "Nome do Colaborador*",
                placeholder="Ex: João Silva",
                help="Nome do colaborador que está devolvendo os uniformes ou EPIs.",
            )
        with col2:
            contrato = st.text_input(
                "Contrato*",
                placeholder="Ex: CT-12345",
                help="Número do contrato ou ordem de serviço relacionado à devolução.",
            )
        submitted = st.form_submit_button("📥 Confirmar Devolução", width="stretch")

    if submitted:
        validos = df_edicao[
            df_edicao["Item"].notna() & (df_edicao["Item"] != "")
        ]
        if validos.empty:
            st.error("Adicione pelo menos um item com quantidade antes de confirmar.")
        else:
            conn = get_connection()
            cursor = conn.cursor()
            registros = 0
            for _, row in validos.iterrows():
                item_id = opcoes_dict[row["Item"]]
                qtd = int(row["Quantidade"])
                cursor.execute(
                    "UPDATE itens SET quantidade = quantidade + %s WHERE id = %s",
                    (qtd, item_id),
                )
                agora = datetime.now()
                observacao = f"Colaborador: {nome_colab_dev} | Contrato: {contrato}"
                cursor.execute(
                    "INSERT INTO movimentacoes_entrada (item_id, quantidade, observacao, data) VALUES (%s, %s, %s, %s)",
                    (item_id, qtd, observacao, agora.strftime("%Y-%m-%d")),
                )
                registros += 1
            conn.commit()
            conn.close()
            st.success(f"✅ {registros} devolução(ões) registrada(s) para {nome_colab_dev}!")


def aba_saida():
    cabecalho(
        "📤", "Retirada de EPI / Uniforme",
        "Registre a retirada de um ou mais itens para o mesmo colaborador de uma só vez.",
    )

    conn = get_connection()
    df_itens = pd.read_sql(
        """SELECT i.id, i.nome, i.modelo, i.tamanho, i.quantidade,
                  i.nome || ' / ' || i.modelo || ' - Tam. ' || i.tamanho
                  || ' (Estq: ' || i.quantidade || ')' AS descricao
           FROM itens i ORDER BY i.nome, i.modelo, i.tamanho""",
        conn,
    )
    conn.close()

    if df_itens.empty:
        st.info("Nenhum item cadastrado. Vá em 'Cadastro de Itens' primeiro.")
        return

    opcoes_lista = df_itens["descricao"].tolist()
    opcoes_dict = dict(zip(df_itens["descricao"], df_itens["id"]))
    estoques_dict = dict(zip(df_itens["descricao"], df_itens["quantidade"].astype(int)))

    with st.form("form_saida_batch", clear_on_submit=True):
        st.markdown("#### Dados do Colaborador")
        st.caption("Identificação de quem está retirando (vale para todos os itens abaixo).")
        col1, col2, col3 = st.columns(3)
        with col1:
            nome_colab = st.text_input(
                "Nome Completo*",
                placeholder="Ex: João Silva",
                help="Nome completo do colaborador que está recebendo os uniformes ou EPIs.",
            )
        with col2:
            matricula = st.text_input(
                "Matrícula*",
                placeholder="Ex: 12345",
                help="Número de matrícula ou crachá do colaborador.",
            )
        with col3:
            centro_custo = st.text_input(
                "Centro de Custo / Local de Trabalho*",
                placeholder="Ex: Produção - Setor A",
                help="Setor, departamento ou local onde o colaborador trabalha.",
            )

        st.markdown("#### Itens para Retirada")
        st.caption("Adicione um ou mais itens. O estoque disponível aparece entre parênteses ao lado do nome.")

        df_edicao = st.data_editor(
            pd.DataFrame([{"Item": "", "Quantidade": 1}]),
            column_config={
                "Item": st.column_config.SelectboxColumn(
                    "Item",
                    options=opcoes_lista,
                    required=True,
                    width="large",
                ),
                "Quantidade": st.column_config.NumberColumn(
                    "Quantidade",
                    min_value=1,
                    required=True,
                ),
            },
            num_rows="dynamic",
            use_container_width=True,
        )

        submitted = st.form_submit_button("📤 Confirmar Retirada", width="stretch")

    if submitted:
        if not nome_colab or not matricula or not centro_custo:
            st.error("Preencha todos os campos do colaborador (*).")
        else:
            validos = df_edicao[
                df_edicao["Item"].notna() & (df_edicao["Item"] != "")
            ]
            if validos.empty:
                st.error("Adicione pelo menos um item antes de confirmar.")
            else:
                erros = []
                for _, row in validos.iterrows():
                    qtd = int(row["Quantidade"])
                    estoque = int(estoques_dict[row["Item"]])
                    if qtd > estoque:
                        erros.append(f"❌ {row['Item']}: solicitado {qtd}, disponível {estoque}")

                if erros:
                    for e in erros:
                        st.error(e)
                else:
                    conn = get_connection()
                    cursor = conn.cursor()
                    agora = datetime.now()
                    registros = 0
                    for _, row in validos.iterrows():
                        item_id = opcoes_dict[row["Item"]]
                        qtd = int(row["Quantidade"])
                        cursor.execute(
                            _sql("UPDATE itens SET quantidade = quantidade - ? WHERE id = ?"),
                            (qtd, item_id),
                        )
                        cursor.execute(
                            _sql("""INSERT INTO movimentacoes_saida
                               (item_id, quantidade, colaborador_nome, colaborador_matricula, centro_custo, data, hora)
                               VALUES (?, ?, ?, ?, ?, ?, ?)"""),
                            (
                                item_id,
                                qtd,
                                nome_colab,
                                matricula,
                                centro_custo,
                                agora.strftime("%Y-%m-%d"),
                                agora.strftime("%H:%M:%S"),
                            ),
                        )
                        registros += 1
                    conn.commit()
                    conn.close()
                    st.success(f"✅ {registros} item(ns) retirado(s) com sucesso para {nome_colab}!")


def aba_relatorios():
    cabecalho(
        "📋", "Relatórios de Saída",
        "Histórico completo das retiradas de uniformes e EPIs. Use os filtros abaixo para refinar a busca.",
    )

    df = carregar_saidas()

    if df.empty:
        st.info("Nenhuma retirada registrada ainda.")
        return

    st.markdown("#### Filtros")
    st.caption("Selecione um ou mais filtros para refinar os resultados. Deixe em 'Todos' para não filtrar.")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        centros = ["Todos"] + sorted(df["Centro de Custo"].unique().tolist())
        filtro_centro = st.selectbox(
            "Centro de Custo",
            centros,
            help="Filtre as retiradas por setor ou local de trabalho. Ex: Produção, Administrativo.",
        )
    with col2:
        cats = ["Todas"] + sorted(df["Categoria"].unique().tolist())
        filtro_cat = st.selectbox(
            "Categoria",
            cats,
            help="Filtre por tipo de item: Jaleco, Calça ou Sapato EPI.",
        )
    with col3:
        tamanhos = ["Todos"] + sorted(df["Tamanho"].unique().tolist())
        filtro_tam = st.selectbox(
            "Tamanho",
            tamanhos,
            help="Filtre por tamanho do uniforme/EPI. Ex: M, G, 42.",
        )
    with col4:
        periodos = ["Últimos 7 dias", "Últimos 30 dias", "Últimos 90 dias", "Personalizado", "Tudo"]
        filtro_periodo = st.selectbox(
            "Período",
            periodos,
            help="Escolha um período pré-definido ou selecione 'Personalizado' para escolher as datas manualmente.",
        )

    df_filtrado = df.copy()
    df_filtrado["Data"] = pd.to_datetime(df_filtrado["Data"]).dt.date

    if filtro_centro != "Todos":
        df_filtrado = df_filtrado[df_filtrado["Centro de Custo"] == filtro_centro]
    if filtro_cat != "Todas":
        df_filtrado = df_filtrado[df_filtrado["Categoria"] == filtro_cat]
    if filtro_tam != "Todos":
        df_filtrado = df_filtrado[df_filtrado["Tamanho"] == filtro_tam]

    hoje = date.today()
    if filtro_periodo == "Últimos 7 dias":
        inicio = pd.Timestamp(hoje - timedelta(days=7))
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["Data"]) >= inicio]
    elif filtro_periodo == "Últimos 30 dias":
        inicio = pd.Timestamp(hoje - timedelta(days=30))
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["Data"]) >= inicio]
    elif filtro_periodo == "Últimos 90 dias":
        inicio = pd.Timestamp(hoje - timedelta(days=90))
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["Data"]) >= inicio]
    elif filtro_periodo == "Personalizado":
        col_d1, col_d2 = st.columns(2)
        with col_d1:
            data_ini = st.date_input("Data Início", value=hoje.replace(day=1))
        with col_d2:
            data_fim = st.date_input("Data Fim", value=hoje)
        df_filtrado = df_filtrado[
            (pd.to_datetime(df_filtrado["Data"]) >= pd.Timestamp(data_ini))
            & (pd.to_datetime(df_filtrado["Data"]) <= pd.Timestamp(data_fim))
        ]

    st.divider()
    st.subheader(f"Registros encontrados: {len(df_filtrado)}")

    colunas_exibir = [c for c in df_filtrado.columns if c != "id"] if "id" in df_filtrado.columns else df_filtrado.columns
    st.dataframe(
        df_filtrado[colunas_exibir],
        width="stretch",
        hide_index=True,
        height=400,
    )

    if not df_filtrado.empty:
        csv = df_filtrado[colunas_exibir].to_csv(index=False, encoding="utf-8-sig")
        st.download_button(
            label="📥 Exportar para CSV",
            data=csv,
            file_name=f"relatorio_saidas_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            width="stretch",
        )


def aba_ajuste():
    cabecalho(
        "⚖️", "Ajuste de Estoque",
        "Corrija a quantidade de um ou mais itens definindo o novo valor absoluto. O registro aparece como 'ajuste' nos relatórios.",
    )

    conn = get_connection()
    df_itens = pd.read_sql(
        """SELECT i.id, i.nome || ' / ' || i.modelo || ' - Tam. ' || i.tamanho
                  || ' (Estq: ' || i.quantidade || ')' AS descricao,
                  i.quantidade
           FROM itens i ORDER BY i.nome, i.modelo, i.tamanho""",
        conn,
    )
    conn.close()

    if df_itens.empty:
        st.info("Nenhum item cadastrado. Vá em 'Cadastro de Itens' primeiro.")
        return

    opcoes_lista = df_itens["descricao"].tolist()
    opcoes_dict = dict(zip(df_itens["descricao"], df_itens["id"]))
    estoques_dict = dict(zip(df_itens["descricao"], df_itens["quantidade"].astype(int)))

    with st.form("form_ajuste", clear_on_submit=True):
        st.markdown("#### Itens para ajustar")
        st.caption("Adicione um ou mais itens e informe a nova quantidade desejada.")

        df_edicao = st.data_editor(
            pd.DataFrame([{"Item": "", "Nova Quantidade": 0}]),
            column_config={
                "Item": st.column_config.SelectboxColumn(
                    "Item",
                    options=opcoes_lista,
                    required=True,
                    width="large",
                ),
                "Nova Quantidade": st.column_config.NumberColumn(
                    "Nova Quantidade",
                    min_value=0,
                    required=True,
                ),
            },
            num_rows="dynamic",
            use_container_width=True,
        )

        observacao = st.text_input(
            "Motivo do Ajuste",
            placeholder="Ex: Inventário, diferença de fabricação, avaria...",
            help="Descreva o motivo do ajuste para registro nos relatórios.",
        )
        submitted = st.form_submit_button("⚖️ Confirmar Ajuste", width="stretch")

    if submitted:
        validos = df_edicao[
            df_edicao["Item"].notna() & (df_edicao["Item"] != "")
        ]
        if validos.empty:
            st.error("Adicione pelo menos um item antes de confirmar.")
        else:
            conn = get_connection()
            cursor = conn.cursor()
            agora = datetime.now()
            registros = 0
            for _, row in validos.iterrows():
                item_id = opcoes_dict[row["Item"]]
                desc = row["Item"]
                qtd_nova = int(row["Nova Quantidade"])
                qtd_antiga = int(estoques_dict[desc])
                diferenca = qtd_nova - qtd_antiga
                cursor.execute(
                    _sql("UPDATE itens SET quantidade = ? WHERE id = ?"),
                    (qtd_nova, item_id),
                )
                cursor.execute(
                    _sql("""INSERT INTO movimentacoes_ajuste
                       (item_id, quantidade_anterior, quantidade_nova, diferenca, data, observacao)
                       VALUES (?, ?, ?, ?, ?, ?)"""),
                    (
                        item_id,
                        qtd_antiga,
                        qtd_nova,
                        diferenca,
                        agora.strftime("%Y-%m-%d"),
                        observacao,
                    ),
                )
                registros += 1
            conn.commit()
            conn.close()
            st.success(f"✅ {registros} ajuste(s) realizado(s) com sucesso!")


def aba_relatorio_ajustes():
    cabecalho(
        "📋", "Relatório de Ajustes",
        "Histórico completo dos ajustes de estoque. Use os filtros abaixo para refinar a busca.",
    )

    df = carregar_ajustes()

    if df.empty:
        st.info("Nenhum ajuste registrado ainda.")
        return

    st.markdown("#### Filtros")
    st.caption("Selecione um ou mais filtros para refinar os resultados. Deixe em 'Todos' para não filtrar.")
    col1, col2, col3 = st.columns(3)

    with col1:
        cats = ["Todas"] + sorted(df["Categoria"].unique().tolist())
        filtro_cat = st.selectbox(
            "Categoria",
            cats,
            help="Filtre por tipo de item: Jaleco, Calça ou Sapato EPI.",
        )
    with col2:
        periodos = ["Últimos 7 dias", "Últimos 30 dias", "Últimos 90 dias", "Personalizado", "Tudo"]
        filtro_periodo = st.selectbox(
            "Período",
            periodos,
        )
    with col3:
        tipos_diff = ["Todos", "Positiva (entrada)", "Negativa (saída)"]
        filtro_diff = st.selectbox(
            "Tipo de Ajuste",
            tipos_diff,
            help="Filtre se o ajuste aumentou (positiva) ou diminuiu (negativa) o estoque.",
        )

    df_filtrado = df.copy()
    df_filtrado["Data"] = pd.to_datetime(df_filtrado["Data"]).dt.date

    if filtro_cat != "Todas":
        df_filtrado = df_filtrado[df_filtrado["Categoria"] == filtro_cat]

    if filtro_diff == "Positiva (entrada)":
        df_filtrado = df_filtrado[df_filtrado["Diferença"] > 0]
    elif filtro_diff == "Negativa (saída)":
        df_filtrado = df_filtrado[df_filtrado["Diferença"] < 0]

    hoje = date.today()
    if filtro_periodo == "Últimos 7 dias":
        inicio = pd.Timestamp(hoje - timedelta(days=7))
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["Data"]) >= inicio]
    elif filtro_periodo == "Últimos 30 dias":
        inicio = pd.Timestamp(hoje - timedelta(days=30))
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["Data"]) >= inicio]
    elif filtro_periodo == "Últimos 90 dias":
        inicio = pd.Timestamp(hoje - timedelta(days=90))
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["Data"]) >= inicio]
    elif filtro_periodo == "Personalizado":
        col_d1, col_d2 = st.columns(2)
        with col_d1:
            data_ini = st.date_input("Data Início", value=hoje.replace(day=1))
        with col_d2:
            data_fim = st.date_input("Data Fim", value=hoje)
        df_filtrado = df_filtrado[
            (pd.to_datetime(df_filtrado["Data"]) >= pd.Timestamp(data_ini))
            & (pd.to_datetime(df_filtrado["Data"]) <= pd.Timestamp(data_fim))
        ]

    st.divider()
    st.subheader(f"Registros encontrados: {len(df_filtrado)}")

    colunas_exibir = [c for c in df_filtrado.columns if c != "id"] if "id" in df_filtrado.columns else df_filtrado.columns
    st.dataframe(
        df_filtrado[colunas_exibir],
        width="stretch",
        hide_index=True,
        height=400,
    )

    if not df_filtrado.empty:
        csv = df_filtrado[colunas_exibir].to_csv(index=False, encoding="utf-8-sig")
        st.download_button(
            label="📥 Exportar para CSV",
            data=csv,
            file_name=f"relatorio_ajustes_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            width="stretch",
        )


def aba_relatorio_devolucao():
    cabecalho(
        "📋", "Relatório de Devolução",
        "Histórico completo das devoluções de uniformes e EPIs. Use os filtros abaixo para refinar a busca.",
    )

    df = carregar_entradas()

    if df.empty:
        st.info("Nenhuma devolução registrada ainda.")
        return

    st.markdown("#### Filtros")
    st.caption("Selecione um ou mais filtros para refinar os resultados. Deixe em 'Todos' para não filtrar.")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        colaboradores = ["Todos"] + sorted(df["Colaborador"].dropna().unique().tolist())
        filtro_colab = st.selectbox(
            "Colaborador",
            colaboradores,
            help="Filtre as devoluções por nome do colaborador.",
        )
    with col2:
        contratos = ["Todos"] + sorted(df["Contrato"].dropna().unique().tolist())
        filtro_contrato = st.selectbox(
            "Contrato",
            contratos,
            help="Filtre por número de contrato.",
        )
    with col3:
        cats = ["Todas"] + sorted(df["Categoria"].unique().tolist())
        filtro_cat = st.selectbox(
            "Categoria",
            cats,
            help="Filtre por tipo de item: Jaleco, Calça ou Sapato EPI.",
        )
    with col4:
        periodos = ["Últimos 7 dias", "Últimos 30 dias", "Últimos 90 dias", "Personalizado", "Tudo"]
        filtro_periodo = st.selectbox(
            "Período",
            periodos,
            help="Escolha um período pré-definido ou selecione 'Personalizado' para escolher as datas manualmente.",
        )

    df_filtrado = df.copy()
    df_filtrado["Data"] = pd.to_datetime(df_filtrado["Data"]).dt.date

    if filtro_colab != "Todos":
        df_filtrado = df_filtrado[df_filtrado["Colaborador"] == filtro_colab]
    if filtro_contrato != "Todos":
        df_filtrado = df_filtrado[df_filtrado["Contrato"] == filtro_contrato]
    if filtro_cat != "Todas":
        df_filtrado = df_filtrado[df_filtrado["Categoria"] == filtro_cat]

    hoje = date.today()
    if filtro_periodo == "Últimos 7 dias":
        inicio = pd.Timestamp(hoje - timedelta(days=7))
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["Data"]) >= inicio]
    elif filtro_periodo == "Últimos 30 dias":
        inicio = pd.Timestamp(hoje - timedelta(days=30))
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["Data"]) >= inicio]
    elif filtro_periodo == "Últimos 90 dias":
        inicio = pd.Timestamp(hoje - timedelta(days=90))
        df_filtrado = df_filtrado[pd.to_datetime(df_filtrado["Data"]) >= inicio]
    elif filtro_periodo == "Personalizado":
        col_d1, col_d2 = st.columns(2)
        with col_d1:
            data_ini = st.date_input("Data Início", value=hoje.replace(day=1))
        with col_d2:
            data_fim = st.date_input("Data Fim", value=hoje)
        df_filtrado = df_filtrado[
            (pd.to_datetime(df_filtrado["Data"]) >= pd.Timestamp(data_ini))
            & (pd.to_datetime(df_filtrado["Data"]) <= pd.Timestamp(data_fim))
        ]

    st.divider()
    st.subheader(f"Registros encontrados: {len(df_filtrado)}")

    colunas_exibir = [c for c in df_filtrado.columns if c != "id"] if "id" in df_filtrado.columns else df_filtrado.columns
    st.dataframe(
        df_filtrado[colunas_exibir],
        width="stretch",
        hide_index=True,
        height=400,
    )

    if not df_filtrado.empty:
        csv = df_filtrado[colunas_exibir].to_csv(index=False, encoding="utf-8-sig")
        st.download_button(
            label="📥 Exportar para CSV",
            data=csv,
            file_name=f"relatorio_devolucoes_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            width="stretch",
        )


def aba_excluir():
    cabecalho(
        "🗑️", "Excluir Itens",
        "Remova um ou mais itens do cadastro. Essa ação é definitiva e não pode ser desfeita.",
    )

    # Mensagem de sucesso da exclusão anterior (guardada antes do st.rerun(),
    # pois uma mensagem exibida logo antes de um rerun nunca chega a aparecer na tela).
    msg_sucesso = st.session_state.pop("msg_exclusao_sucesso", None)
    if msg_sucesso:
        st.success(msg_sucesso)

    df = carregar_itens()
    if df.empty:
        st.info("Nenhum item cadastrado.")
        return

    df["descricao"] = (
        df["Item"] + " / " + df["Modelo"] + " - Tam. " + df["Tamanho"]
        + " (Estoque: " + df["Estoque"].astype(str) + ")"
    )

    categorias = sorted(df["Categoria"].unique().tolist())
    filtro_cat = st.multiselect(
        "Filtrar por categoria (opcional)",
        categorias,
        help="Reduz a lista abaixo para facilitar encontrar os itens que você quer excluir.",
    )
    df_disponivel = df[df["Categoria"].isin(filtro_cat)] if filtro_cat else df

    selecionados = st.multiselect(
        "Itens a excluir",
        df_disponivel["descricao"].tolist(),
        key="ms_itens_excluir",
        help="Você pode selecionar quantos itens quiser e excluir todos de uma vez.",
    )

    if not selecionados:
        st.session_state.pop("exclusao_pendente", None)
        return

    ids_selecionados = [int(i) for i in df[df["descricao"].isin(selecionados)]["id"].tolist()]

    conn = get_connection()
    cursor = conn.cursor()
    placeholders = ",".join(P for _ in ids_selecionados)
    cursor.execute(
        f"""SELECT
                (SELECT COUNT(*) FROM movimentacoes_entrada WHERE item_id IN ({placeholders}))
                +
                (SELECT COUNT(*) FROM movimentacoes_saida WHERE item_id IN ({placeholders}))""",
        ids_selecionados + ids_selecionados,
    )
    tem_movimentacao = cursor.fetchone()[0]
    conn.close()

    excluir_historico = False
    if tem_movimentacao > 0:
        st.warning(
            "⚠️ Um ou mais itens selecionados já possuem histórico de entrada e/ou saída. "
            "Para excluí-los é preciso apagar também esse histórico de movimentações."
        )
        excluir_historico = st.checkbox(
            "Excluir também o histórico de movimentações desses itens",
            value=False,
            key="chk_excluir_historico",
        )

    st.write("")
    if st.button(
        f"🗑️ Excluir {len(ids_selecionados)} item(ns) selecionado(s)",
        width="stretch",
    ):
        st.session_state["exclusao_pendente"] = {
            "ids": ids_selecionados,
            "descricoes": selecionados,
        }

    pendente = st.session_state.get("exclusao_pendente")
    if pendente:
        st.markdown(
            f"""
            <div class="card-dourado">
                <strong>Confirma a exclusão definitiva de {len(pendente['ids'])} item(ns)?</strong><br>
                Essa ação não pode ser desfeita.
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.expander("Ver itens que serão excluídos", expanded=True):
            for d in pendente["descricoes"]:
                st.write(f"- {d}")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("✅ Sim, excluir definitivamente", width="stretch"):
                ids = pendente["ids"]
                # Lê o estado ATUAL da caixinha (não um valor congelado do primeiro clique),
                # assim funciona mesmo se ela for marcada depois de uma tentativa que falhou.
                com_historico_agora = st.session_state.get("chk_excluir_historico", False)
                conn = get_connection()
                cursor = conn.cursor()
                placeholders_ids = ",".join(P for _ in ids)
                try:
                    if com_historico_agora:
                        cursor.execute(
                            f"DELETE FROM movimentacoes_entrada WHERE item_id IN ({placeholders_ids})",
                            ids,
                        )
                        cursor.execute(
                            f"DELETE FROM movimentacoes_saida WHERE item_id IN ({placeholders_ids})",
                            ids,
                        )
                    cursor.execute(f"DELETE FROM itens WHERE id IN ({placeholders_ids})", ids)
                    conn.commit()
                    st.session_state.pop("exclusao_pendente", None)
                    st.session_state.pop("ms_itens_excluir", None)
                    st.session_state.pop("chk_excluir_historico", None)
                    st.session_state["msg_exclusao_sucesso"] = (
                        f"✅ {len(ids)} item(ns) excluído(s) com sucesso!"
                    )
                    st.rerun()
                except (psycopg2.errors.IntegrityError if DB_URL else sqlite3.IntegrityError):
                    conn.rollback()
                    st.error(
                        "❌ Não foi possível excluir: os itens ainda possuem histórico de "
                        "movimentações. Marque a opção acima para excluir o histórico junto."
                    )
                except (psycopg2.Error if DB_URL else sqlite3.Error) as e:
                    conn.rollback()
                    st.error(f"❌ Erro ao excluir no banco de dados: {e}")
                finally:
                    conn.close()
        with col2:
            if st.button("Cancelar", width="stretch"):
                st.session_state.pop("exclusao_pendente", None)
                st.rerun()


# ─── MAIN ──────────────────────────────────────────────────────────────────

def main():
    init_db()
    seed_exemplo()
    aplicar_estilo()

    pagina = sidebar_nav()

    paginas = {
        "📊 Dashboard": aba_dashboard,
        "📦 Cadastro de Itens": aba_cadastro,
        "📥 Devolução de Uniforme": aba_entrada,
        "📤 Retirada de EPI": aba_saida,
        "🗑️ Excluir Itens": aba_excluir,
        "⚖️ Ajuste de Estoque": aba_ajuste,
        "📋 Relatórios de Saída": aba_relatorios,
        "📋 Relatório de Devolução": aba_relatorio_devolucao,
        "📋 Relatório de Ajustes": aba_relatorio_ajustes,
    }

    paginas[pagina]()


if __name__ == "__main__":
    main()


