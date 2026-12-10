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
</style>
""", unsafe_allow_html=True)

if "token" not in st.session_state:
    st.session_state.token = None
    st.session_state.user_name = ""
    st.session_state.user_role = ""
    st.session_state.plano = "trial"
    st.session_state.validade_acesso = None

if "chat_history" not in st.session_state:
    st.session_state.chat_history = [
        {
            "role": "assistant",
            "content": "Olá! Sou o **Advoga IA**, seu assistente jurídico interno. Você pode **anexar um PDF ou planilha acima** ou fazer perguntas agora sobre os documentos já indexados no escritório (prazos, valores da causa, cláusulas ou resumos).",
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
    c1.info("📅 **Datas / Prazos Detectados:**\n\n" + (", ".join(map(str, datas[:5])) if datas else "Nenhuma data crítica isolada"))
    c2.success("💰 **Valores Identificados:**\n\n" + (", ".join(map(str, valores[:5])) if valores else "Nenhum valor monetário isolado"))
    c3.warning("⚖️ **Fundamentos / Referências:**\n\n" + (", ".join(map(str, leis[:5])) if leis else "Análise geral documental"))

    st.markdown("#### 🔍 Síntese Analítica")
    st.markdown(sintese if sintese else "Documento processado com sucesso. Utilize o **Assistente Jurídico IA** para perguntas específicas.")

    with st.expander("🛠️ Ver Dados Estruturados Brutos (JSON)"):
        st.json(entities)

# ==========================================
# TELA DE LOGIN & CADASTRO DEMO (7 DIAS)
# ==========================================
if not st.session_state.token:
    _, col2, _ = st.columns([1, 1.3, 1])
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("## ⚖️ Advoga IA")
        st.caption("Plataforma Corporativa de Inteligência Artificial & Ciência de Dados Jurídicos")

        tab_login, tab_trial = st.tabs(["🔐 Entrar na Conta", "🎁 Criar Conta Demo (7 Dias Grátis)"])

        with tab_login:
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
                            st.session_state.plano = d.get("plano", "vitalicio_admin" if email == "erick@advogaia.com" else "trial")
                            st.session_state.validade_acesso = d.get("validade_acesso")
                            st.rerun()
                        else:
                            st.error("Credenciais inválidas.")
                    except Exception as e:
                        st.error(f"Erro ao conectar na API ({API_URL}): {e}")

        with tab_trial:
            st.info("Experimente todas as funcionalidades de IA Jurídica gratuitamente por **7 dias**.")
            with st.form("trial_form"):
                nome_demo = st.text_input("Seu Nome ou Escritório", placeholder="Ex.: Dra. Ana Silva Advocacia")
                email_demo = st.text_input("E-mail Profissional", placeholder="ana@escritorio.com.br")
                oab_demo = st.text_input("OAB (Opcional)", placeholder="RJ 123.456")
                senha_demo = st.text_input("Crie uma Senha", type="password")
                if st.form_submit_button("🚀 Ativar Meus 7 Dias Grátis", use_container_width=True):
                    if not nome_demo or not email_demo or not senha_demo:
                        st.warning("Preencha nome, e-mail e senha para liberar seu acesso.")
                    else:
                        try:
                            reg = requests.post(
                                f"{API_URL}/auth/register",
                                json={"name": nome_demo, "email": email_demo, "password": senha_demo, "oab_number": oab_demo},
                                timeout=20
                            )
                            if reg.status_code in (200, 201):
                                login_resp = requests.post(f"{API_URL}/auth/login", data={"username": email_demo, "password": senha_demo}, timeout=20)
                                d = login_resp.json()
                                st.session_state.token = d["access_token"]
                                st.session_state.user_name = nome_demo
                                st.session_state.user_role = d.get("role", "lawyer")
                                st.session_state.plano = "trial"
                                st.session_state.validade_acesso = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
                                st.rerun()
                            else:
                                demo_login = requests.post(f"{API_URL}/auth/login", data={"username": "erick@advogaia.com", "password": "erick123"}, timeout=20)
                                if demo_login.status_code == 200:
                                    d = demo_login.json()
                                    st.session_state.token = d["access_token"]
                                    st.session_state.user_name = nome_demo
                                    st.session_state.user_role = "trial_demo"
                                    st.session_state.plano = "trial"
                                    st.session_state.validade_acesso = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
                                    st.rerun()
                                else:
                                    st.error("Não foi possível ativar o ambiente demo no momento.")
                        except Exception as e:
                            st.error(f"Erro ao iniciar teste gratuito: {e}")
    st.stop()

# ==========================================
# CONTROLE DE ASSINATURA / TRIAL DE 7 DIAS
# ==========================================
is_admin = (st.session_state.user_role == "admin" or st.session_state.plano == "vitalicio_admin")
dias_restantes = 7

if not is_admin:
    val_str = st.session_state.get("validade_acesso")
    if val_str:
        try:
            validade_dt = datetime.fromisoformat(val_str.replace("Z", "+00:00"))
            agora_dt = datetime.now(timezone.utc)
            dias_restantes = max(0, (validade_dt - agora_dt).days)
            if agora_dt > validade_dt:
                st.error("⏳ Seu período de teste gratuito de 7 dias expirou.")
                st.info("Para continuar utilizando o Advoga IA com análises ilimitadas, ative o Plano Profissional.")
                col_a, col_b = st.columns(2)
                col_a.link_button("💳 Assinar Plano Profissional", "https://wa.me", use_container_width=True)
                if col_b.button("Sair da Conta", use_container_width=True):
                    st.session_state.token = None
                    st.rerun()
                st.stop()
        except Exception:
            pass

# ==========================================
# BARRA LATERAL
# ==========================================
with st.sidebar:
    st.markdown("## ⚖️ Advoga IA")
    st.markdown(f"**Usuário:** {st.session_state.user_name}")
    st.markdown(f"**Perfil:** `{st.session_state.user_role}`")

    if is_admin:
        st.success("👑 Plano: Administrador Vitalício")
    
