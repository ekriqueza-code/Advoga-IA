<img width="1882" height="893" alt="Advoga-IA" src="https://github.com/user-attachments/assets/05c24468-57fd-4cd3-b8d7-bad7ab8ab535" />
# ⚖️ Advoga IA — Plataforma de Inteligência Artificial & Data Science Jurídico

O **Advoga IA** é uma plataforma SaaS corporativa desenvolvida para automatizar fluxos jurídicos e administrativos de escritórios de advocacia com rigor de segurança, auditabilidade e conformidade com a **LGPD**.

## 📸 Visão Geral da Plataforma

<img width="1831" height="838" alt="tarefas Advoga IA" src="https://github.com/user-attachments/assets/eb375d6e-0936-4453-8d10-d6e3d3b0b182" />
<img width="1837" height="823" alt="gestao Ad" src="https://github.com/user-attachments/assets/c4b446e9-910e-4b4a-b198-714cf037dbfb" />
<img width="1835" height="826" alt="dashboard Advoga-IA" src="https://github.com/user-attachments/assets/c28fa6d2-de79-4706-878a-5eecbae69672" />

<img width="1842" height="857" alt="machine" src="https://github.com/user-attachments/assets/b3f714a2-dbe7-4e41-9e59-7bfc066f3a3e" />

## 🚀 Principais Recursos
- **🤖 Assistente Jurídico RAG Auditável:** Responde perguntas exclusivamente com base nos documentos autorizados do escritório, citando arquivo e página exata (`[Documento, Pág. X]`). Suporta execução **100% offline via Ollama (`llama3.2`)** ou APIs em nuvem.
- **📄 Análise Inteligente de Peças:** Upload de PDF, DOCX e TXT com extração automática (e OCR), resumo, versionamento e detecção de datas, valores monetários e dispositivos legais.
- **⏳ Governança de Prazos (Human-in-the-Loop):** Datas extraídas pela IA entram como sugestão e exigem validação humana obrigatória por um advogado.
- **🧠 Machine Learning & Ciência de Dados:** Classificação automática de peças jurídicas (NLP), agrupamento de processos semelhantes (*K-Means Clustering*), auditoria de inconsistências cadastrais e previsão de demanda operacional.
- **📊 Dashboard Executivo:** Indicadores de desempenho, produtividade da equipe e gráficos interativos em Plotly.
- **🔒 Segurança & LGPD:** Criptografia simétrica de dados sensíveis (CPF/CNPJ), isolamento multi-tenant, controle de acesso por perfil (RBAC) e trilha de auditoria.

## 🛠️ Stack Tecnológica
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy
- **Banco de Dados & Vetores:** PostgreSQL + `pgvector` (com suporte local SQLite)
- **IA & ML:** Sentence-Transformers, Ollama / OpenAI, Scikit-learn, Pandas, NumPy
- **Frontend & Visualização:** Streamlit, Plotly
- **Qualidade:** Pytest
