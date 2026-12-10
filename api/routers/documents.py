import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import pandas as pd
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.orm import Session
from config.settings import get_settings
from database.connection import get_db
from database.models import (
    Document, DocumentChunk, Case, Client, User, UserRole,
    DeadlineTask, ItemType, ItemStatus
)
from authentication.security import encrypt_sensitive_data
from authentication.audit import log_action
from api.dependencies import get_current_user, require_roles
from document_processing.extractor import (
    compute_file_hash, extract_document_content,
    extract_legal_entities, generate_extractive_summary
)
from ai_engine.rag_pipeline import chunk_page_text, embed_texts

router = APIRouter(prefix="/documents", tags=["Documentos & Análise IA"])
settings = get_settings()

def extract_spreadsheet_content(file_path: str, ext: str):
    pages = []
    if ext == ".csv":
        try:
            df = pd.read_csv(file_path, sep=None, engine="python")
        except Exception:
            df = pd.read_csv(file_path, encoding="latin1", sep=None, engine="python")
        sheets = {"Planilha CSV": df}
    else:
        sheets = pd.read_excel(file_path, sheet_name=None)

    for idx, (sheet_name, df) in enumerate(sheets.items(), start=1):
        df = df.dropna(how="all")
        if df.empty:
            continue
        lines = [f"Aba/Planilha: {sheet_name} | Total de registros: {len(df)}"]
        lines.append("Colunas: " + ", ".join([str(c) for c in df.columns]))
        for row_idx, row in df.iterrows():
            row_items = [f"{col}: {val}" for col, val in row.items() if pd.notna(val) and str(val).strip() != ""]
            if row_items:
                lines.append(f"Linha {row_idx + 1}: " + " | ".join(row_items))
        pages.append((idx, "\n".join(lines)))
    return pages

def get_or_create_default_case(db: Session, current_user: User) -> Case:
    default_case = db.query(Case).filter(
        Case.tenant_id == current_user.tenant_id,
        Case.case_number == "ANALISE-DIRETA-IA"
    ).first()
    if default_case:
        return default_case

    client = db.query(Client).filter(Client.tenant_id == current_user.tenant_id).first()
    if not client:
        client = Client(
            tenant_id=current_user.tenant_id,
            name="Análises Diretas IA",
            person_type="PJ",
            encrypted_tax_id=encrypt_sensitive_data("00.000.000/0001-00"),
            encrypted_contact=encrypt_sensitive_data("sistema@advogaia.com")
        )
        db.add(client)
        db.flush()

    default_case = Case(
        tenant_id=current_user.tenant_id,
        client_id=client.id,
        responsible_id=current_user.id,
        case_number="ANALISE-DIRETA-IA",
        title="Análises Avulsas de Documentos e Planilhas",
        category="Geral",
        court="Análise IA",
        claim_value=0.0,
        is_confidential=False
    )
    db.add(default_case)
    db.flush()
    return default_case

@router.get("/")
def list_documents(
    case_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    q = db.query(Document).filter(Document.tenant_id == current_user.tenant_id)
    if case_id:
        q = q.filter(Document.case_id == case_id)
    if current_user.role not in [UserRole.ADMIN, UserRole.SENIOR_LAWYER]:
        q = q.filter(Document.is_confidential == False)
    docs = q.order_by(Document.created_at.desc()).all()
    return [
        {
            "id": d.id,
            "case_id": d.case_id,
            "filename": d.filename,
            "doc_type": d.doc_type,
            "version": d.version,
            "is_confidential": d.is_confidential,
            "ai_summary": d.ai_summary,
            "extracted_entities": d.extracted_entities,
            "created_at": d.created_at
        }
        for d in docs
    ]

@router.post("/upload")
async def upload_document(
    case_id: int = Form(0),
    doc_type: str = Form("Documento / Planilha"),
    is_confidential: bool = Form(False),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SENIOR_LAWYER, UserRole.LAWYER]))
):
    if case_id and case_id > 0:
        case = db.query(Case).filter(Case.id == case_id, Case.tenant_id == current_user.tenant_id).first()
        if not case:
            raise HTTPException(status_code=404, detail="Processo não encontrado.")
    else:
        case = get_or_create_default_case(db, current_user)

    ext = Path(file.filename).suffix.lower()
    allowed_exts = [".pdf", ".docx", ".txt", ".xlsx", ".xls", ".csv"]
    if ext not in allowed_exts:
        raise HTTPException(status_code=400, detail="Apenas arquivos PDF, DOCX, TXT, XLSX, XLS ou CSV são permitidos.")

    content_bytes = await file.read()
    file_hash = compute_file_hash(content_bytes)

    existing_versions = db.query(Document).filter(
        Document.case_id == case.id,
        Document.filename == file.filename
    ).count()
    version = existing_versions + 1

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    safe_name = f"tenant{current_user.tenant_id}_case{case.id}_v{version}_{file.filename}"
    storage_path = os.path.join(settings.UPLOAD_DIR, safe_name)

    with open(storage_path, "wb") as f:
        f.write(content_bytes)

    if ext in [".xlsx", ".xls", ".csv"]:
        pages = extract_spreadsheet_content(storage_path, ext)
    else:
        pages = extract_document_content(storage_path)

    if not pages:
        raise HTTPException(status_code=422, detail="Não foi possível extrair texto ou dados legíveis do arquivo.")

    full_text = "\n\n".join([p[1] for p in pages])
    entities = extract_legal_entities(full_text)
    summary = generate_extractive_summary(full_text)

    doc = Document(
        tenant_id=current_user.tenant_id,
        case_id=case.id,
        uploaded_by=current_user.id,
        filename=file.filename,
        storage_path=storage_path,
        file_hash=file_hash,
        doc_type=doc_type,
        version=version,
        is_confidential=is_confidential or case.is_confidential,
        raw_text=full_text,
        ai_summary=summary,
        extracted_entities=entities
    )
    db.add(doc)
    db.flush()

    all_chunks_meta = []
    for page_num, page_text in pages:
        for c_idx, c_text in enumerate(chunk_page_text(page_text)):
            all_chunks_meta.append((page_num, c_idx, c_text))

    embeddings = embed_texts([item[2] for item in all_chunks_meta])
    for (page_num, c_idx, c_text), emb in zip(all_chunks_meta, embeddings):
        db.add(DocumentChunk(
            tenant_id=current_user.tenant_id,
            document_id=doc.id,
            case_id=case.id,
            page_number=page_num,
            chunk_index=c_idx,
            content=c_text,
            embedding=emb
        ))

    if entities.get("datas_identificadas"):
        db.add(DeadlineTask(
            tenant_id=current_user.tenant_id,
            case_id=case.id,
            assigned_to=case.responsible_id,
            title=f"[IA] Conferir datas extraídas de {file.filename}",
            description=f"Datas detectadas no arquivo: {', '.join(entities['datas_identificadas'][:5])}. Validação humana obrigatória.",
            item_type=ItemType.DEADLINE,
            due_date=datetime.now(timezone.utc),
            status=ItemStatus.PENDING_VALIDATION,
            ai_suggested=True
        ))

    db.commit()
    db.refresh(doc)

    log_action(db, current_user.tenant_id, "UPLOAD_AND_INDEX_DOC", "DOCUMENT", current_user.id, str(doc.id))
    return {
        "id": doc.id,
        "filename": doc.filename,
        "version": doc.version,
        "pages_processed": len(pages),
        "chunks_indexed": len(all_chunks_meta),
        "ai_summary": doc.ai_summary,
        "extracted_entities": doc.extracted_entities
    }
