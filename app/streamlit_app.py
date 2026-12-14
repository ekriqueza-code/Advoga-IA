import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from datetime import datetime, timedelta, timezone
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
    .resumo-card { background-color: #FFFFFF; padding: 20px; border-radius: 10px; border-left: 5px solid #0F2537; box-shadow: 0 2px 6px rgba(0,0,0,0.06); margin-bottom: 16px; }
    .badge-plano { background-color: #1E4363; padding: 10px 12px; border-radius: 6px; border-left: 4px solid #F59E0B; font-size: 13px; margin-top: 6px; color: #FFFFFF; }
</style>
""", unsafe_allow_html=True)

if "token" not in st.session_state:
    st.session_state.token = None
    st.session_state.user_name = ""
    st.session_state.user_role = ""
    st.session_state.plano = "anual"
    st.session_state.validade_acesso = None

if "chat_history" not in st.session_state:
    st.session_state.chat_history = [
        {
            "role": "assistant",
            "content": "Olá! Sou o **Advoga IA**, seu assistente jurídico interno. Você pode **anexar um PDF ou planilha acima** ou fazer perguntas agora sobre os documentos já indexados.",
            "sources": []
        }
    ]

def auth_headers():
    return {"Authorization": f"Bearer {st.session_state.token}"}

def formatar_resumo_executivo(res: dict):
    filename = res.get("filename", "Documento")
    chunks = res.get("chunks_indexed", 0)
    raw_summary = res.get("ai_summary", "").strip()
    entities = res.get("extracted_entities") or {}

    datas = entities.get("dates") or entities.get("datas") or []
    valores = entities.get("monetary_values") or entities.get("valores") or []
    leis = entities.get("legal_articles") or entities.get("leis") or []

    linhas_limpas = [l.strip() for l in raw_summary.splitlines() if l.strip()]
    sintese = "\n".join(linhas_limpas[:6])
    if len(sintese) > 650:
        sintese = sintese[:650].rsplit(" ", 1)[0] + "..."

    st.markdown(f"""
    <div class="resumo-card">
        <h4>📋 Resumo Executivo da IA — {filename}</h4>
        <p><strong>Base Indexada:</strong> {chunks} bloco(s) semântico(s) pronto(s) para consulta no chat.</p>
    </div>
    """, unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    c1.info("📅 **Datas / Prazos:**\n\n" + (", ".join(map(str, datas[:5])) if datas else "Nenhuma data crítica isolada"))
    c2.success("💰 **Valores:**\n\n" + (", ".join(map(str, valores[:5])) if valores else "Nenhum valor isolado"))
    c3.warning("⚖️ **Referências:**\n\n" + (", ".join(map(str, leis[:5])) if leis else "Análise geral documental"))

    st.markdown("#### 🔍 Síntese Analítica")
    st.markdown(sintese if sintese else "Documento processado com sucesso.")

    with st.expander("🛠️ Ver Dados Estruturados Brutos (JSON)"):
        st.json(entities)

if not st.session_state.token:
    _, col2, _ = st.columns([1, 1.35, 1])
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("## ⚖️ Advoga IA")
        st.caption("Plataforma Corporativa de Inteligência Artificial & Ciência de Dados Jurídicos")

        tab_login, tab_trial, tab_contato = st.tabs([
            "🔐 Entrar na Conta",
            "🎁 Testar Grátis (7 Dias)",
            "💼 Solicitar Acesso / Planos"
        ])

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("E-mail Corporativo", placeholder="seuemail@escritorio.com.br")
                password = st.text_input("Senha", type="password", placeholder="••••••••")
                if st.form_submit_button("Acessar Plataforma", use_container_width=True):
                    if not email or not password:
                        st.warning("Informe seu e-mail e senha.")
                    else:
                        try:
                            resp = requests.post(f"{API_URL}/auth/login", data={"username": email, "password": password}, timeout=30)
                            if resp.status_code == 200:
                                d = resp.json()
                                st.session_state.token = d["access_token"]
                                st.session_state.user_name = d["user_name"]
                                st.session_state.user_role = d["role"]
                                st.session_state.plano = d.get("plano", "vitalicio_admin" if email == "erick@advogaia.com" else "anual")
                                st.session_state.validade_acesso = d.get("validade_acesso")
                                st.rerun()
                            else:
                                st.error("Credenciais inválidas. Verifique seu e-mail e senha.")
                        except Exception as e:
                            st.error(f"Erro ao conectar na API: {e}")

        with tab_trial:
            st.info("Experimente o sistema gratuitamente por **7 dias** em um ambiente exclusivo.")
            with st.form("trial_form"):
                nome_demo = st.text_input("Seu Nome ou Escritório", placeholder="Ex.: Dra. Ana Silva")
                email_demo = st.text_input("E-mail Profissional", placeholder="ana@escritorio.com.br")
                oab_demo = st.text_input("OAB (Opcional)", placeholder="RJ 123.456")
                senha_demo = st.text_input("Crie uma Senha", type="password", placeholder="••••••••")
                if st.form_submit_button("🚀 Ativar Meus 7 Dias Grátis", use_container_width=True):
                    if not nome_demo or not email_demo or not senha_demo:
                        st.warning("Preencha nome, e-mail e senha.")
                    else:
                        try:
                            reg = requests.post(
                                f"{API_URL}/auth/register",
                                json={"name": nome_demo, "email": email_demo, "password": senha_demo, "oab_number": oab_demo},
                                timeout=20
                            )
                            if reg.status_code in (200, 201):
                                d = requests.post(f"{API_URL}/auth/login", data={"username": email_demo, "password": senha_demo}, timeout=20).json()
                                st.session_state.token = d["access_token"]
                                st.session_state.user_name = nome_demo
                                st.session_state.user_role = d.get("role", "advogado")
                                st.session_state.plano = "trial"
                                st.session_state.validade_acesso = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
                                st.rerun()
                            else:
                                st.error(reg.json().get("detail", "Não foi possível criar a conta."))
                        except Exception as e:
                            st.error(f"Erro ao iniciar teste: {e}")

        with tab_contato:
            st.markdown("#### Licenciamento Corporativo")
            st.caption("Preencha os dados abaixo para receber uma proposta comercial.")
            with st.form("lead_form"):
                lead_nome = st.text_input("Nome Completo", placeholder="Dr(a). Nome Sobrenome")
                lead_escritorio = st.text_input("Escritório / Empresa", placeholder="Ex.: Silva & Associados")
                lead_email = st.text_input("E-mail Corporativo", placeholder="contato@escritorio.com.br")
                lead_tel = st.text_input("Telefone / WhatsApp", placeholder="(21) 99999-9999")
                if st.form_submit_button("📩 Enviar Solicitação", use_container_width=True):
                    if not lead_nome or not lead_email or not lead_tel:
                        st.warning("Por favor, preencha nome, e-mail e telefone.")
                    else:
                        try:
                            requests.post(
                                f"{API_URL}/auth/leads",
                                json={"nome": lead_nome, "escritorio": lead_escritorio, "email": lead_email, "telefone": lead_tel},
                                timeout=15
                            )
                        except Exception:
                            pass
                        st.success("✅ Solicitação registrada com sucesso! Entraremos em contato em breve.")
        st.stop()
    is_admin = (st.session_state.user_role == "admin" or st.session_state.plano == "vitalicio_admin")
    dias_restantes = 7

if not is_admin and st.session_state.get("validade_acesso"):
    try:
        validade_dt = datetime.fromisoformat(st.session_state["validade_acesso"].replace("Z", "+00:00"))
        agora_dt = datetime.now(timezone.utc)
        dias_restantes = max(0, (validade_dt - agora_dt).days)
        if agora_dt > validade_dt:
            st.error("⏳ Sua assinatura ou período de teste expirou. Entre em contato para renovar seu acesso.")
            if st.button("Sair"):
                st.session_state.token = None
                st.rerun()
            st.stop()
    except Exception:
        pass

with st.sidebar:
    st.markdown("## ⚖️ Advoga IA")
    st.markdown(f"**Usuário:** {st.session_state.user_name}")
    st.markdown(f"**Perfil:** `{st.session_state.user_role}`")
    if is_admin:
        st.markdown('<div class="badge-plano">👑 <b>Plano:</b> Administrador Vitalício</div>', unsafe_allow_html=True)
    elif st.session_state.plano == "trial":
        st.markdown(f'<div class="badge-plano">⏳ <b>Teste Grátis:</b> {dias_restantes} dia(s) restante(s)</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="badge-plano">✅ <b>Plano Ativo:</b> {dias_restantes} dia(s) restante(s)</div>', unsafe_allow_html=True)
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
    else:
        st.error(f"Erro ao carregar Dashboard: {resp.status_code}")

elif menu == "Assistente Jurídico IA":
    st.title("🤖 Assistente Jurídico Interno (Advoga IA)")
    cases_resp = requests.get(f"{API_URL}/cases/", headers=auth_headers())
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
        chat_file = c_up1.file_uploader("Arquivo (PDF, XLSX, XLS, CSV, DOCX, TXT)", type=["pdf", "xlsx", "xls", "csv", "docx", "txt"], key="chat_up")
        chat_dtype = c_up2.selectbox("Tipo", ["Planilha de Processos", "Petição Inicial", "Contrato", "Sentença"], key="chat_dt")
        if chat_file and st.button("Enviar e Indexar", key="btn_chat_up"):
            with st.spinner("Processando arquivo..."):
                r_up = requests.post(
                    f"{API_URL}/documents/upload",
                    files={"file": (chat_file.name, chat_file.getvalue())},
                    data={"case_id": sel_id or 0, "doc_type": chat_dtype, "is_confidential": "false"},
                    headers=auth_headers()
                )
            if r_up.status_code == 200:
                res_up = r_up.json()
                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": f"📎 Arquivo **{res_up['filename']}** indexado ({res_up['chunks_indexed']} trechos). Pode perguntar!",
                    "sources": []
                })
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
                        st.markdown(f"- **{s['filename']}** (Pág./Aba **{s['page_number']}** | Similaridade: `{int(s['similarity_score']*100)}%`)")

    question = st.chat_input("Pergunte sobre os PDFs e planilhas anexados...")
    if question:
        st.session_state.chat_history.append({"role": "user", "content": question})
        with st.spinner("Consultando base vetorial..."):
            resp_ai = requests.post(f"{API_URL}/ai/ask", json={"question": question, "case_id": sel_id}, headers=auth_headers())
        if resp_ai.status_code == 200:
            ans = resp_ai.json()
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": ans["answer"],
                "disclaimer": ans.get("disclaimer", ""),
                "sources": ans.get("sources", [])
            })
        else:
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": f"⚠️ Erro ao consultar a IA ({resp_ai.status_code})."
            })
        st.rerun()

elif menu == "Documentos & Análise IA":
    st.title("📄 Análise Inteligente de PDF e Planilhas")
    cases_resp = requests.get(f"{API_URL}/cases/", headers=auth_headers())
    cases = cases_resp.json() if cases_resp.status_code == 200 else []
    cmap = {"Análise Direta (Sem vínculo)": 0}
    for c in cases:
        cmap[f"{c['case_number']} — {c['title']}"] = c["id"]

    with st.expander("⬆️ Anexar PDF ou Planilha para Análise da IA", expanded=True):
        c1, c2, c3 = st.columns([2, 1, 1])
        sel = c1.selectbox("Vincular a (Opcional)", list(cmap.keys()))
        dtype = c2.selectbox("Tipo de Arquivo", [
            "Planilha de Processos", "Planilha de Cálculos", "Petição Inicial",
            "Contestação", "Sentença", "Contrato", "Procuração", "Recurso"
        ])
        conf = c3.checkbox("Sigiloso")
        up = st.file_uploader("Arraste ou selecione seu PDF ou Planilha", type=["pdf", "xlsx", "xls", "csv", "docx", "txt"])

        if up is not None and up.name.lower().endswith((".xlsx", ".xls", ".csv")):
            try:
                df_preview = pd.read_csv(up, sep=None, engine="python") if up.name.lower().endswith(".csv") else pd.read_excel(up)
                up.seek(0)
                st.caption(f"Pré-visualização da planilha ({len(df_preview)} linhas):")
                st.dataframe(df_preview.head(10), use_container_width=True, hide_index=True)
            except Exception as e:
                st.warning(f"Não foi possível exibir prévia: {e}")

        if st.button("Analisar com IA") and up:
            with st.spinner("Extraindo dados e gerando relatório executivo..."):
                r = requests.post(
                    f"{API_URL}/documents/upload",
                    files={"file": (up.name, up.getvalue())},
                    data={"case_id": cmap[sel], "doc_type": dtype, "is_confidential": str(conf).lower()},
                    headers=auth_headers()
                )
            if r.status_code == 200:
                res = r.json()
                st.success(f"Arquivo analisado com sucesso: {res['filename']}")
                formatar_resumo_executivo(res)
            else:
                st.error(f"Erro ao processar arquivo: {r.text}")

    st.subheader("📚 Arquivos Analisados")
    docs_resp = requests.get(f"{API_URL}/documents/", headers=auth_headers())
    if docs_resp.status_code == 200 and docs_resp.json():
        df_docs = pd.DataFrame(docs_resp.json())[["id", "filename", "doc_type", "version", "is_confidential", "ai_summary"]]
        st.dataframe(df_docs, use_container_width=True, hide_index=True)

else:
    render_extra_pages(menu, auth_headers())
