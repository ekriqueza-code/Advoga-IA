import requests
import pandas as pd
import streamlit as st

API_URL = "https://advoga-ia-api-31am.onrender.com"

def render_extra_pages(menu: str, headers: dict):
    if menu == "Processos":
        st.title("📁 Gestão de Processos")

        with st.expander("➕ Cadastrar Novo Processo"):
            clients_resp = requests.get(f"{API_URL}/clients/", headers=headers)
            clients_list = clients_resp.json() if clients_resp.status_code == 200 else []
            client_map = {f"{c['name']} ({c['person_type']})": c["id"] for c in clients_list}

            if client_map:
                with st.form("new_case_form"):
                    c1, c2 = st.columns(2)
                    sel_client = c1.selectbox("Cliente", list(client_map.keys()))
                    case_num = c2.text_input("Número do Processo (CNJ)", placeholder="0001234-56.2026.8.19.0001")
                    title = st.text_input("Título / Ação", placeholder="Ação de Indenização por Danos Morais")
                    c3, c4, c5 = st.columns(3)
                    category = c3.selectbox("Categoria", ["Cível", "Trabalhista", "Tributário", "Empresarial", "Consumidor"])
                    court = c4.text_input("Vara / Tribunal", placeholder="TJRJ - 4ª Vara Cível")
                    claim_val = c5.number_input("Valor da Causa (R$)", min_value=0.0, step=1000.0)
                    is_conf = st.checkbox("Processo Sigiloso (Restrito a Admin/Sênior)")
                    desc = st.text_area("Resumo / Observações Iniciais")

                    if st.form_submit_button("Salvar Processo") and case_num and title:
                        me = requests.get(f"{API_URL}/auth/me", headers=headers).json()
                        payload = {
                            "client_id": client_map[sel_client],
                            "responsible_id": me["id"],
                            "case_number": case_num,
                            "title": title,
                            "category": category,
                            "court": court,
                            "claim_value": claim_val,
                            "is_confidential": is_conf,
                            "description": desc
                        }
                        r = requests.post(f"{API_URL}/cases/", json=payload, headers=headers)
                        if r.status_code == 200:
                            st.success("Processo cadastrado com sucesso!")
                            st.rerun()
                        else:
                            st.error(f"Erro ao cadastrar: {r.text}")
            else:
                st.warning("Cadastre um cliente primeiro na aba 'Clientes (LGPD)'.")

        resp = requests.get(f"{API_URL}/cases/", headers=headers)
        if resp.status_code == 200:
            df = pd.DataFrame(resp.json())
            if not df.empty:
                st.dataframe(df[["case_number", "title", "category", "court", "claim_value", "status", "is_confidential"]], use_container_width=True, hide_index=True)

    elif menu == "Clientes (LGPD)":
        st.title("👤 Cadastro de Clientes (Proteção LGPD)")
        with st.expander("➕ Cadastrar Novo Cliente"):
            with st.form("new_client_form"):
                c_name = st.text_input("Nome ou Razão Social")
                c_type = st.selectbox("Tipo", ["PF", "PJ"])
                c_tax = st.text_input("CPF ou CNPJ")
                c_contact = st.text_input("E-mail ou Telefone")
                c_notes = st.text_area("Observações")
                if st.form_submit_button("Salvar Cliente") and c_name and c_tax:
                    payload = {"name": c_name, "person_type": c_type, "tax_id": c_tax, "contact": c_contact, "notes": c_notes}
                    r = requests.post(f"{API_URL}/clients/", json=payload, headers=headers)
                    if r.status_code == 200:
                        st.success("Cliente cadastrado com criptografia LGPD!")
                        st.rerun()
        resp = requests.get(f"{API_URL}/clients/", headers=headers)
        if resp.status_code == 200:
            st.dataframe(pd.DataFrame(resp.json()), use_container_width=True, hide_index=True)

    elif menu == "Prazos & Tarefas":
        st.title("⏳ Gestão de Prazos e Tarefas")
        resp = requests.get(f"{API_URL}/deadlines/", headers=headers)
        if resp.status_code == 200:
            for item in resp.json():
                col1, col2, col3 = st.columns([3, 1.5, 1])
                badge = "🤖 Sugerido pela IA" if item["ai_suggested"] else "👤 Manual"
                col1.markdown(f"**{item['title']}**  \n{badge} | Vencimento: `{item['due_date'][:10]}`")
                col2.markdown(f"Status: **{item['status']}**")
                if item["status"] == "Aguardando Validação Humana":
                    if col3.button("✅ Validar", key=f"val_{item['id']}"):
                        v = requests.patch(f"{API_URL}/deadlines/{item['id']}/validate", headers=headers)
                        if v.status_code == 200:
                            st.rerun()
                st.divider()

    elif menu == "Relatórios & ML":
        st.title("🧠 Machine Learning & Ciência de Dados Jurídica")
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("🏷️ Classificador Automático de Peças")
            txt = st.text_area("Trecho jurídico:", value="Excelentíssimo Senhor Doutor Juiz de Direito, vem propor ação de indenização...")
            if st.button("Classificar"):
                r = requests.post(f"{API_URL}/analytics/ml/classify-text", json={"text": txt}, headers=headers)
                if r.status_code == 200:
                    res = r.json()
                    st.success(f"Categoria: **{res['predicted_type']}** (`{int(res['confidence']*100)}%`)")
        with col2:
            st.subheader("📈 Previsão de Demanda")
            dash = requests.get(f"{API_URL}/analytics/dashboard", headers=headers)
            if dash.status_code == 200:
                prev = dash.json()["previsao_demanda"]
                st.metric("Novos Processos Estimados (30 dias)", prev["novos_processos_estimados_30d"])
                st.warning(prev["aviso_metodologico"])
        st.subheader("🔍 Agrupamento de Processos Semelhantes (K-Means)")
        cl = requests.get(f"{API_URL}/analytics/ml/clusters", headers=headers)
        if cl.status_code == 200:
            st.dataframe(pd.DataFrame(cl.json()), use_container_width=True, hide_index=True)
