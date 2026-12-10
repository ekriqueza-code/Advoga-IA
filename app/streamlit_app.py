import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import requests
import pandas as pd
import streamlit as st
from dashboards.charts import plot_cases_by_category, plot_cases_by_status, plot_monthly_trend
from app.pages_extra import render_extra_pages

API_URL = "https://advoga-ia-api-31am.onrender.com"
st.set_page_config(page_title="Advoga IA", page_icon="⚖️", layout="wide")

st.markdown("""
<style>
    .stApp { background-color: #F4F6F9; }
    section[data-testid="stSidebar"] { background-color: #0F2537; color: #FFFFFF; }
    section[data-testid="stSidebar"] * { color: #FFFFFF !important; }
    section[data-testid="stSidebar"] code { background-color: #1E4363 !important; color: #FFFFFF !important; }
    .stButton > button { background-color: #0F2537; color: #FFFFFF; border-radius: 6px; border: none; font-weight: 600; }
    div[data-testid="stMetric"] { background-color: #FFFFFF; padding: 16px; border-radius: 8px; border-left: 4px solid #0F2537; }
</style>
""", unsafe_allow_html=True)

if "token" not in st.session_state:
    st.session_state.token = None
    st.session_state.user_name = ""
    st.session_state.user_role = ""

def auth_headers():
    return {"Authorization": f"Bearer {st.session_state.token}"}

if not st.session_state.token:
    _, col2, _ = st.columns([1, 1.2, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("## ⚖️ Advoga IA")
        st.caption("Plataforma Corporativa de Inteligência Artificial & Ciência de Dados Jurídicos")
        with st.form("login_form"):
            email = st.text_input("E-mail Corporativo", value="erick@advogaia.com")
            password = st.text_input("Senha", type="password", value="erick123")
            if st.form_submit_button("Acessar Plataforma", use_container_width=True):
                try:
                    resp = requests.post(f"{API_URL}/auth/login", data={"username": email, "password": password}, timeout=30)
                    if resp.status_code == 200:
                        d = resp.json()
                        st.session_state.token = d["access_token"]
                        st.session_state.user_name = d["user_name"]
                        st.session_state.user_role = d["role"]
                        st.rerun()
                    else:
                        st.error("Credenciais inválidas.")
                except Exception as e:
                    st.error(f"Erro ao conectar na API ({API_URL}): {e}")
    st.stop()

with st.sidebar:
    st.markdown("## ⚖️ Advoga IA")
    st.markdown(f"**Usuário:** {st.session_state.user_name}")
    st.markdown(f"**Perfil:** `{st.session_state.user_role}`")
    st.divider()
    menu = st.radio("Navegação", [
        "Dashboard Executivo", "Assistente Jurídico IA", "Documentos & Análise IA",
        "Processos", "Clientes (LGPD)", "Prazos & Tarefas", "Relatórios & ML"
    ])
    st.divider()
    if st.button("Sair do Sistema", use_container_width=True):
        st.session_state.token = None
        st.rerun()

if menu == "Dashboard Executivo":
    st.title("📊 Dashboard Executivo — Advoga IA")
    resp = requests.get(f"{API_URL}/analytics/dashboard", headers=auth_headers())
    if resp.status_code == 200:
        data = resp.json()
        kpis = data["kpis"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total de Processos", kpis["total_processos"], f"{kpis['processos_ativos']} ativos")
        c2.metric("Valor Total em Disputa", f"R$ {kpis['valor_total_causas']:,.2f}")
        c3.metric("Documentos Analisados", kpis["documentos_analisados"])
        c4.metric("Prazos Próximos (7 dias)", kpis["prazos_proximos_7d"], f"{kpis['aguardando_validacao_humana']} pendentes IA")
        g1, g2 = st.columns(2)
        g1.plotly_chart(plot_cases_by_category(data["por_categoria"]), use_container_width=True)
        g2.plotly_chart(plot_cases_by_status(data["por_status"]), use_container_width=True)
        st.plotly_chart(plot_monthly_trend(data["evolucao_mensal"]), use_container_width=True)

elif menu == "Assistente Jurídico IA":
    st.title("🤖 Assistente Jurídico Interno (Advoga IA)")
    cases = requests.get(f"{API_URL}/cases/", headers=auth_headers()).json()
    opts = {"Todos os Processos Autorizados": None}
    for c in cases:
        opts[f"{c['case_number']} — {c['title']}"] = c["id"]
    sel_id = opts[st.selectbox("Escopo da Pesquisa:", list(opts.keys()))]
    question = st.chat_input("Pergunte sobre os documentos e planilhas do escritório...")
    if question:
        st.chat_message("user").markdown(question)
        with st.spinner("Consultando base vetorial e gerando resposta..."):
            ans = requests.post(f"{API_URL}/ai/ask", json={"question": question, "case_id": sel_id}, headers=auth_headers()).json()
        with st.chat_message("assistant"):
            st.markdown(ans["answer"])
            st.caption(f"⚖️ {ans['disclaimer']}")
            if ans.get("sources"):
                with st.expander("📚 Fontes Citadas"):
                    for s in ans["sources"]:
                        st.markdown(f"- **{s['filename']}** (Pág./Aba **{s['page_number']}** | Similaridade: `{int(s['similarity_score']*100)}%`)")

elif menu == "Documentos & Análise IA":
    st.title("📄 Gestão e Análise Inteligente de Documentos e Planilhas")
    cases = requests.get(f"{API_URL}/cases/", headers=auth_headers()).json()
    cmap = {f"{c['case_number']} — {c['title']}": c["id"] for c in cases}

    with st.expander("⬆️ Upload de Peça ou Planilha (PDF, DOCX, TXT, XLSX, XLS, CSV)", expanded=True):
        if cmap:
            c1, c2, c3 = st.columns([2, 1, 1])
            sel = c1.selectbox("Processo", list(cmap.keys()))
            dtype = c2.selectbox("Tipo de Arquivo", [
                "Petição Inicial", "Contestação", "Sentença", "Contrato",
                "Procuração", "Recurso", "Planilha de Processos", "Planilha de Cálculos"
            ])
            conf = c3.checkbox("Sigiloso")
            up = st.file_uploader("Selecione o arquivo (PDF, Word, Excel ou CSV)", type=["pdf", "docx", "txt", "xlsx", "xls", "csv"])

            if up is not None and up.name.lower().endswith((".xlsx", ".xls", ".csv")):
                try:
                    df_preview = pd.read_csv(up, sep=None, engine="python") if up.name.lower().endswith(".csv") else pd.read_excel(up)
                    up.seek(0)
                    st.caption(f"Pré-visualização da planilha ({len(df_preview)} linhas):")
                    st.dataframe(df_preview.head(10), use_container_width=True, hide_index=True)
                except Exception as e:
                    st.warning(f"Não foi possível exibir prévia: {e}")

            if st.button("Processar e Indexar") and up:
                with st.spinner("Extraindo dados e indexando no banco vetorial..."):
                    r = requests.post(
                        f"{API_URL}/documents/upload",
                        files={"file": (up.name, up.getvalue())},
                        data={"case_id": cmap[sel], "doc_type": dtype, "is_confidential": str(conf).lower()},
                        headers=auth_headers()
                    )
                if r.status_code == 200:
                    res = r.json()
                    st.success(f"Indexado com sucesso: {res['filename']} ({res['chunks_indexed']} trechos analisados)")
                    st.markdown(f"**Resumo IA:** {res['ai_summary']}")
                    st.json(res["extracted_entities"])
                else:
                    st.error(f"Erro ao processar arquivo: {r.text}")
        else:
            st.warning("Cadastre um cliente na aba 'Clientes (LGPD)' e um processo na aba 'Processos' antes de anexar documentos ou planilhas.")

    st.subheader("📚 Documentos e Planilhas Indexados")
    docs_resp = requests.get(f"{API_URL}/documents/", headers=auth_headers())
    if docs_resp.status_code == 200 and docs_resp.json():
        df_docs = pd.DataFrame(docs_resp.json())[["id", "filename", "doc_type", "version", "is_confidential", "ai_summary"]]
        st.dataframe(df_docs, use_container_width=True, hide_index=True)

else:
    render_extra_pages(menu, auth_headers())
