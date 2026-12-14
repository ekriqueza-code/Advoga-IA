import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from datetime import datetime, timezone

import pandas as pd
import requests
import streamlit as st

from app.pages_extra import render_extra_pages
from dashboards.charts import (
    plot_cases_by_category,
    plot_cases_by_status,
    plot_monthly_trend,
)

# ---------------------------------------------------------------------------
# Configuração
# ---------------------------------------------------------------------------
DEFAULT_API_URL = "https://advoga-ia-api-31am.onrender.com"


def _get_api_url() -> str:
    """Lê a URL da API de st.secrets, variável de ambiente ou valor padrão."""
    try:
        if "API_URL" in st.secrets:
            return str(st.secrets["API_URL"]).rstrip("/")
    except Exception:
        pass
    return os.environ.get("API_URL", DEFAULT_API_URL).rstrip("/")


API_URL = _get_api_url()
REQUEST_TIMEOUT = 90  # o plano gratuito do Render pode levar ~1 min para acordar

st.set_page_config(page_title="Advoga IA", page_icon="⚖️", layout="wide")

st.markdown(
    """
<style>
    .stApp { background-color: #F4F6F9; }
    section[data-testid="stSidebar"] { background-color: #0F2537; color: #FFFFFF; }
    section[data-testid="stSidebar"] * { color: #FFFFFF !important; }
    section[data-testid="stSidebar"] code { background-color: #1E4363 !important; color: #FFFFFF !important; }
    .stButton > button { background-color: #0F2537; color: #FFFFFF; border-radius: 6px; border: none; font-weight: 600; }
    div[data-testid="stMetric"] { background-color: #FFFFFF; padding: 16px; border-radius: 8px; border-left: 4px solid #0F2537; }
    .resumo-card { background-color: #FFFFFF; padding: 20px; border-radius: 10px; border-left: 5px solid #0F2537; box-shadow: 0 2px 6px rgba(0,0,0,0.06); margin-bottom: 16px; }
    .badge-plano { background-color: #1E4363; padding: 10px 12px; border-radius: 6px; border-left: 4px solid #F59E0B; font-size: 13px; margin-top: 6px; color: #FFFFFF; }
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Estado da sessão (sempre inicializado, chave por chave)
# ---------------------------------------------------------------------------
SESSION_DEFAULTS = {
    "token": None,
    "user_name": "",
    "user_role": "",
    "plano": "trial",
    "validade_acesso": None,
    "chat_history": [
        {
            "role": "assistant",
            "content": (
                "Olá! Sou o **Advoga IA**, seu assistente jurídico interno. "
                "Você pode **anexar um PDF ou planilha acima** ou fazer perguntas "
                "agora sobre os documentos já indexados."
            ),
            "sources": [],
        }
    ],
}
for _key, _value in SESSION_DEFAULTS.items():
    if _key not in st.session_state:
        st.session_state[_key] = _value


def logout():
    st.session_state.token = None
    st.session_state.user_name = ""
    st.session_state.user_role = ""
    st.session_state.plano = "trial"
    st.session_state.validade_acesso = None
    st.session_state.chat_history = list(SESSION_DEFAULTS["chat_history"])


def auth_headers() -> dict:
    return {"Authorization": f"Bearer {st.session_state.token}"}


class _OfflineResponse:
    """Resposta falsa para quando a API não responde (evita quebrar a tela)."""

    status_code = 503
    text = "API indisponível. Tente novamente em instantes."

    def json(self):
        return {}


def api(method: str, path: str, **kwargs):
    """Chamada à API com timeout, tratamento de erro de rede e sessão expirada."""
    kwargs.setdefault("timeout", REQUEST_TIMEOUT)
    try:
        resp = requests.request(method, f"{API_URL}{path}", **kwargs)
    except requests.exceptions.RequestException:
        return _OfflineResponse()
    if resp.status_code == 401 and st.session_state.token:
        logout()
        st.warning("Sua sessão expirou. Entre novamente.")
        st.stop()
    return resp


def formatar_resumo_executivo(res: dict):
    filename = res.get("filename", "Documento")
    chunks = res.get("chunks_indexed", 0)
    raw_summary = (res.get("ai_summary") or "").strip()
    entities = res.get("extracted_entities") or {}

    datas = entities.get("datas_identificadas") or entities.get("dates") or []
    valores = entities.get("valores_monetarios") or entities.get("monetary_values") or []
    leis = entities.get("dispositivos_legais") or entities.get("legal_articles") or []

    linhas_limpas = [l.strip() for l in raw_summary.splitlines() if l.strip()]
    sintese = "\n".join(linhas_limpas[:6])
    if len(sintese) > 650:
        sintese = sintese[:650].rsplit(" ", 1)[0] + "..."

    st.markdown(
        f"""
    <div class="resumo-card">
        <h4>📋 Resumo Executivo da IA — {filename}</h4>
        <p><strong>Base Indexada:</strong> {chunks} bloco(s) semântico(s) pronto(s) para consulta no chat.</p>
    </div>
    """,
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    c1.info("📅 **Datas / Prazos:**\n\n" + (", ".join(map(str, datas[:5])) if datas else "Nenhuma data crítica isolada"))
    c2.success("💰 **Valores:**\n\n" + (", ".join(map(str, valores[:5])) if valores else "Nenhum valor isolado"))
    c3.warning("⚖️ **Referências:**\n\n" + (", ".join(map(str, leis[:5])) if leis else "Análise geral documental"))

    st.markdown("#### 🔍 Síntese Analítica")
    st.markdown(sintese if sintese else "Documento processado com sucesso.")

    with st.expander("🛠️ Ver Dados Estruturados Brutos (JSON)"):
        st.json(entities)


# ---------------------------------------------------------------------------
# Tela de login / cadastro
# ---------------------------------------------------------------------------
def render_login():
    _, col2, _ = st.columns([1, 1.25, 1])
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("## ⚖️ Advoga IA")
        st.caption("Plataforma Corporativa de Inteligência Artificial & Ciência de Dados Jurídicos")

        tab_login, tab_cadastro = st.tabs(["🔐 Entrar na Conta", "💼 Criar Conta de Teste (7 dias)"])

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("E-mail")
                senha = st.text_input("Senha", type="password")
                enviar = st.form_submit_button("Entrar", use_container_width=True)
            if enviar:
                if not email or not senha:
                    st.error("Informe e-mail e senha.")
                else:
                    with st.spinner("Conectando... o servidor pode levar até 1 minuto para acordar."):
                        resp = api("POST", "/auth/login", data={"username": email.strip(), "password": senha})
                    if resp.status_code == 200:
                        dados = resp.json()
                        st.session_state.token = dados.get("access_token")
                        st.session_state.user_name = dados.get("user_name", "")
                        st.session_state.user_role = dados.get("role", "")
                        st.session_state.plano = dados.get("plano") or "trial"
                        st.session_state.validade_acesso = dados.get("validade_acesso")
                        st.rerun()
                    elif resp.status_code == 401:
                        st.error("E-mail ou senha incorretos.")
                    elif resp.status_code == 503:
                        st.error(resp.text)
                    else:
                        st.error(f"Não foi possível entrar (erro {resp.status_code}).")

        with tab_cadastro:
            with st.form("register_form"):
                nome = st.text_input("Nome completo")
                email_r = st.text_input("E-mail", key="reg_email")
                oab = st.text_input("Número da OAB (opcional)")
                senha_r = st.text_input("Senha (mínimo 8 caracteres)", type="password", key="reg_pw")
                criar = st.form_submit_button("Criar conta", use_container_width=True)
            if criar:
                if not nome or not email_r or len(senha_r) < 8:
                    st.error("Preencha nome, e-mail e uma senha com pelo menos 8 caracteres.")
                else:
                    payload = {"name": nome, "email": email_r.strip(), "password": senha_r}
                    if oab:
                        payload["oab_number"] = oab
                    with st.spinner("Criando conta..."):
                        resp = api("POST", "/auth/register", json=payload)
                    if resp.status_code == 201:
                        st.success("Conta criada! Volte para a aba **Entrar** e faça login.")
                    elif resp.status_code == 400:
                        st.error("Este e-mail já está cadastrado.")
                    elif resp.status_code == 422:
                        st.error("Dados inválidos. Use um e-mail válido (ex.: nome@empresa.com.br).")
                    elif resp.status_code == 503:
                        st.error(resp.text)
                    else:
                        st.error(f"Não foi possível criar a conta (erro {resp.status_code}).")


if not st.session_state.token:
    render_login()
    st.stop()

# ---------------------------------------------------------------------------
# Daqui para baixo o usuário está autenticado
# ---------------------------------------------------------------------------
is_admin = (st.session_state.user_role == "admin") or (st.session_state.plano == "vitalicio_admin")
dias_restantes = 365

if not is_admin and st.session_state.get("validade_acesso"):
    try:
        validade_dt = datetime.fromisoformat(str(st.session_state["validade_acesso"]).replace("Z", "+00:00"))
        if validade_dt.tzinfo is None:
            validade_dt = validade_dt.replace(tzinfo=timezone.utc)
        agora_dt = datetime.now(timezone.utc)
        dias_restantes = max(0, (validade_dt - agora_dt).days)
        if agora_dt > validade_dt:
            st.error("⏳ Sua assinatura expirou. Entre em contato com o suporte para renovar seu acesso.")
            if st.button("Sair"):
                logout()
                st.rerun()
            st.stop()
    except ValueError:
        pass

with st.sidebar:
    st.markdown("## ⚖️ Advoga IA")
    st.markdown(f"**Usuário:** {st.session_state.user_name}")
    st.markdown(f"**Perfil:** `{st.session_state.user_role}`")
    if is_admin:
        st.markdown('<div class="badge-plano">👑 <b>Plano:</b> Administrador Vitalício</div>', unsafe_allow_html=True)
    else:
        st.markdown(
            f'<div class="badge-plano">✅ <b>Plano Ativo:</b> {dias_restantes} dia(s) restante(s)</div>',
            unsafe_allow_html=True,
        )
    st.divider()
    menu = st.radio(
        "Navegação",
        [
            "Dashboard Executivo",
            "Assistente Jurídico IA",
            "Documentos & Análise IA",
            "Processos",
            "Clientes (LGPD)",
            "Prazos & Tarefas",
            "Relatórios & ML",
        ],
    )
    st.divider()
    if st.button("Sair do Sistema", use_container_width=True):
        logout()
        st.rerun()

# ---------------------------------------------------------------------------
# Páginas
# ---------------------------------------------------------------------------
if menu == "Dashboard Executivo":
    st.title("📊 Dashboard Executivo — Advoga IA")
    resp = api("GET", "/analytics/dashboard", headers=auth_headers())
    if resp.status_code == 200:
        data = resp.json()
        kpis = data["kpis"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total de Processos", kpis["total_processos"], f"{kpis['processos_ativos']} ativos")
        c2.metric("Valor Total em Disputa", f"R$ {kpis['valor_total_causas']:,.2f}")
        c3.metric("Documentos Analisados", kpis["documentos_analisados"])
        c4.metric(
            "Prazos Próximos (7 dias)",
            kpis["prazos_proximos_7d"],
            f"{kpis['aguardando_validacao_humana']} pendentes IA",
        )
        g1, g2 = st.columns(2)
        g1.plotly_chart(plot_cases_by_category(data["por_categoria"]), use_container_width=True)
        g2.plotly_chart(plot_cases_by_status(data["por_status"]), use_container_width=True)
        st.plotly_chart(plot_monthly_trend(data["evolucao_mensal"]), use_container_width=True)
    else:
        st.error(f"Erro ao carregar Dashboard: {resp.status_code}")

elif menu == "Assistente Jurídico IA":
    st.title("🤖 Assistente Jurídico Interno (Advoga IA)")
    cases_resp = api("GET", "/cases/", headers=auth_headers())
    cases = cases_resp.json() if cases_resp.status_code == 200 else []
    opts = {"Todos os Documentos e Planilhas": None}
    for c in cases:
        opts[f"{c['case_number']} — {c['title']}"] = c["id"]

    col_scope, col_clear = st.columns([4, 1])
    sel_id = opts[col_scope.selectbox("Escopo da Pesquisa:", list(opts.keys()))]
    if col_clear.button("🗑️ Limpar Chat", use_container_width=True):
        st.session_state.chat_history = [st.session_state.chat_history[0]]
        st.rerun()

    with st.expander("📎 Anexar PDF ou Planilha direto nesta conversa", expanded=False):
        c_up1, c_up2 = st.columns([3, 1])
        chat_file = c_up1.file_uploader(
            "Arquivo (PDF, XLSX, XLS, CSV, DOCX, TXT)",
            type=["pdf", "xlsx", "xls", "csv", "docx", "txt"],
            key="chat_up",
        )
        chat_dtype = c_up2.selectbox(
            "Tipo", ["Planilha de Processos", "Petição Inicial", "Contrato", "Sentença"], key="chat_dt"
        )
        if chat_file and st.button("Enviar e Indexar", key="btn_chat_up"):
            with st.spinner("Processando arquivo..."):
                r_up = api(
                    "POST",
                    "/documents/upload",
                    files={"file": (chat_file.name, chat_file.getvalue())},
                    data={"case_id": sel_id or 0, "doc_type": chat_dtype, "is_confidential": "false"},
                    headers=auth_headers(),
                )
            if r_up.status_code == 200:
                res_up = r_up.json()
                st.session_state.chat_history.append(
                    {
                        "role": "assistant",
                        "content": f"📎 Arquivo **{res_up['filename']}** indexado ({res_up['chunks_indexed']} trechos). Pode perguntar!",
                        "sources": [],
                    }
                )
                st.rerun()
            else:
                st.error(f"Erro ao anexar: {r_up.text}")

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("disclaimer"):
                st.caption(f"⚖️ {msg['disclaimer']}")
            if msg.get("sources"):
                with st.expander("📚 Fontes Citadas"):
                    for s in msg["sources"]:
                        st.markdown(
                            f"- **{s['filename']}** (Pág./Aba **{s['page_number']}** | "
                            f"Similaridade: `{int(s['similarity_score'] * 100)}%`)"
                        )

    question = st.chat_input("Pergunte sobre os PDFs e planilhas anexados...")
    if question:
        st.session_state.chat_history.append({"role": "user", "content": question})
        with st.spinner("Consultando base vetorial..."):
            resp_ai = api("POST", "/ai/ask", json={"question": question, "case_id": sel_id}, headers=auth_headers())
        if resp_ai.status_code == 200:
            ans = resp_ai.json()
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": ans["answer"],
                    "disclaimer": ans.get("disclaimer", ""),
                    "sources": ans.get("sources", []),
                }
            )
        else:
            st.session_state.chat_history.append(
                {"role": "assistant", "content": f"⚠️ Erro ao consultar a IA ({resp_ai.status_code})."}
            )
        st.rerun()

elif menu == "Documentos & Análise IA":
    st.title("📄 Análise Inteligente de PDF e Planilhas")
    cases_resp = api("GET", "/cases/", headers=auth_headers())
    cases = cases_resp.json() if cases_resp.status_code == 200 else []
    cmap = {"Análise Direta (Sem vínculo)": 0}
    for c in cases:
        cmap[f"{c['case_number']} — {c['title']}"] = c["id"]

    with st.expander("⬆️ Anexar PDF ou Planilha para Análise da IA", expanded=True):
        c1, c2, c3 = st.columns([2, 1, 1])
        sel = c1.selectbox("Vincular a (Opcional)", list(cmap.keys()))
        dtype = c2.selectbox(
            "Tipo de Arquivo",
            [
                "Planilha de Processos",
                "Planilha de Cálculos",
                "Petição Inicial",
                "Contestação",
                "Sentença",
                "Contrato",
                "Procuração",
                "Recurso",
            ],
        )
        conf = c3.checkbox("Sigiloso")
        up = st.file_uploader(
            "Arraste ou selecione seu PDF ou Planilha", type=["pdf", "xlsx", "xls", "csv", "docx", "txt"]
        )

        if up is not None and up.name.lower().endswith((".xlsx", ".xls", ".csv")):
            try:
                if up.name.lower().endswith(".csv"):
                    df_preview = pd.read_csv(up, sep=None, engine="python")
                else:
                    df_preview = pd.read_excel(up)
                up.seek(0)
                st.caption(f"Pré-visualização da planilha ({len(df_preview)} linhas):")
                st.dataframe(df_preview.head(10), use_container_width=True, hide_index=True)
            except Exception as e:
                st.warning(f"Não foi possível exibir prévia: {e}")

        if st.button("Analisar com IA") and up:
            with st.spinner("Extraindo dados e gerando relatório executivo..."):
                r = api(
                    "POST",
                    "/documents/upload",
                    files={"file": (up.name, up.getvalue())},
                    data={"case_id": cmap[sel], "doc_type": dtype, "is_confidential": str(conf).lower()},
                    headers=auth_headers(),
                )
            if r.status_code == 200:
                res = r.json()
                st.success(f"Arquivo analisado com sucesso: {res['filename']}")
                formatar_resumo_executivo(res)
            else:
                st.error(f"Erro ao processar arquivo: {r.text}")

    st.subheader("📚 Arquivos Analisados")
    docs_resp = api("GET", "/documents/", headers=auth_headers())
    if docs_resp.status_code == 200 and docs_resp.json():
        df_docs = pd.DataFrame(docs_resp.json())[
            ["id", "filename", "doc_type", "version", "is_confidential", "ai_summary"]
        ]
        st.dataframe(df_docs, use_container_width=True, hide_index=True)

elif menu == "Clientes (LGPD)":
    # pages_extra.py usa o rótulo "Clientes"
    render_extra_pages("Clientes", auth_headers())

else:
    render_extra_pages(menu, auth_headers())
