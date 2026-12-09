from typing import List, Optional, Dict, Any
import numpy as np
from sqlalchemy.orm import Session
from config.settings import get_settings
from database.models import DocumentChunk, Document, Case, User, UserRole

settings = get_settings()
_embedding_model = None

def get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        from sentence_transformers import SentenceTransformer
        _embedding_model = SentenceTransformer(settings.EMBEDDING_MODEL)
    return _embedding_model

def embed_texts(texts: List[str]) -> List[List[float]]:
    model = get_embedding_model()
    vectors = model.encode(texts, normalize_embeddings=True)
    return [v.tolist() for v in vectors]

def chunk_page_text(text: str, chunk_size: int = 800, overlap: int = 150) -> List[str]:
    if len(text) <= chunk_size:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += (chunk_size - overlap)
    return chunks

def retrieve_relevant_chunks(
    db: Session,
    user: User,
    query: str,
    case_id: Optional[int] = None,
    top_k: int = 5
) -> List[Dict[str, Any]]:
    """Busca semântica respeitando isolamento de escritório (tenant) e sigilo processual (RBAC)."""
    query_vec = np.array(embed_texts([query])[0], dtype=np.float32)

    q = (
        db.query(DocumentChunk, Document, Case)
        .join(Document, DocumentChunk.document_id == Document.id)
        .join(Case, DocumentChunk.case_id == Case.id)
        .filter(DocumentChunk.tenant_id == user.tenant_id)
    )

    if case_id:
        q = q.filter(DocumentChunk.case_id == case_id)

    if user.role not in [UserRole.ADMIN, UserRole.SENIOR_LAWYER]:
        q = q.filter(Case.is_confidential == False, Document.is_confidential == False)

    rows = q.all()
    scored_results = []

    for chunk, doc, case in rows:
        if not chunk.embedding:
            continue
        doc_vec = np.array(chunk.embedding, dtype=np.float32)
        score = float(np.dot(query_vec, doc_vec))
        scored_results.append({
            "score": round(score, 4),
            "document_id": doc.id,
            "filename": doc.filename,
            "doc_type": doc.doc_type,
            "case_number": case.case_number,
            "case_title": case.title,
            "page_number": chunk.page_number,
            "content": chunk.content
        })

    scored_results.sort(key=lambda x: x["score"], reverse=True)
    return scored_results[:top_k]

def generate_rag_answer(question: str, contexts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Sintetiza resposta exclusivamente a partir dos documentos recuperados, com citação de fontes."""
    if not contexts or contexts[0]["score"] < 0.25:
        return {
            "answer": (
                "⚠️ **Evidência documental insuficiente:** Não localizei trechos nos documentos "
                "autorizados do escritório que respondam com segurança a esta pergunta. "
                "Verifique se a peça processual já foi anexada ao sistema ou se você possui permissão de acesso."
            ),
            "sources": [],
            "disclaimer": "Assistente de apoio jurídico (Advoga IA). Nenhuma informação externa foi inventada."
        }

    context_block = "\n\n".join([
        f"[Fonte {i+1}: {c['filename']} | Processo {c['case_number']} | Pág. {c['page_number']}]\n{c['content']}"
        for i, c in enumerate(contexts)
    ])

    system_prompt = (
        "Você é o Advoga IA, assistente jurídico interno do escritório de advocacia. "
        "Responda em português do Brasil, de forma técnica e objetiva, APENAS com base nos trechos fornecidos abaixo. "
        "NUNCA invente leis, jurisprudências, datas ou fatos. "
        "Cite obrigatoriamente a fonte entre colchetes, ex: [Nome_do_Arquivo.pdf, Pág. 2]. "
        "Se os trechos não contiverem a resposta completa, declare explicitamente o que falta."
    )

    if settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY:
        from openai import OpenAI
        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        resp = client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            temperature=0.1,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Contexto documental:\n{context_block}\n\nPergunta do advogado: {question}"}
            ]
        )
        answer_text = resp.choices[0].message.content

    elif settings.LLM_PROVIDER == "ollama":
        import requests
        resp = requests.post(
            f"{settings.OLLAMA_BASE_URL}/api/chat",
            json={
                "model": settings.OLLAMA_MODEL,
                "stream": False,
                "options": {"temperature": 0.1},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Contexto documental:\n{context_block}\n\nPergunta do advogado: {question}"}
                ]
            },
            timeout=120
        )
        resp.raise_for_status()
        answer_text = resp.json()["message"]["content"]

    else:
        top_hits = contexts[:3]
        bullets = "\n".join([
            f"- **[{c['filename']}, Pág. {c['page_number']}]** *(Relevância: {int(c['score']*100)}%)*: \"{c['content'][:320].strip()}...\""
            for c in top_hits
        ])
        answer_text = (
            f"Com base exclusivamente nos documentos autorizados do escritório, encontrei os seguintes fundamentos relevantes para sua consulta:\n\n"
            f"{bullets}\n\n"
            f"**Síntese Técnica:** Os trechos acima pertencem ao processo `{top_hits[0]['case_number']}` ({top_hits[0]['case_title']}). "
            f"Recomenda-se a conferência integral das páginas citadas antes de qualquer manifestação nos autos."
        )

    return {
        "answer": answer_text,
        "sources": [
            {
                "document_id": c["document_id"],
                "filename": c["filename"],
                "case_number": c["case_number"],
                "page_number": c["page_number"],
                "similarity_score": c["score"],
                "excerpt": c["content"][:250] + "..."
            }
            for c in contexts
        ],
        "disclaimer": "Ferramenta de apoio à decisão jurídica (Advoga IA). A revisão final cabe exclusivamente ao advogado."
    }