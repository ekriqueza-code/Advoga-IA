import re
import hashlib
from pathlib import Path
from typing import Dict, List, Tuple
import fitz  # PyMuPDF
from docx import Document as DocxDocument

def compute_file_hash(file_bytes: bytes) -> str:
    return hashlib.sha256(file_bytes).hexdigest()

def extract_pages_from_pdf(file_path: str) -> List[Tuple[int, str]]:
    """Extrai texto página a página via PyMuPDF com fallback para OCR se necessário."""
    pages_content: List[Tuple[int, str]] = []
    doc = fitz.open(file_path)

    for page_idx in range(len(doc)):
        page = doc.load_page(page_idx)
        text = page.get_text("text").strip()

        # Se a página tiver menos de 30 caracteres, tenta OCR (caso seja PDF escaneado)
        if len(text) < 30:
            try:
                import pytesseract
                from PIL import Image
                import io
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                text = pytesseract.image_to_string(img, lang="por").strip()
            except Exception:
                # Mantém o texto extraído caso Tesseract não esteja instalado no SO
                pass

        if text:
            pages_content.append((page_idx + 1, text))

    doc.close()
    return pages_content

def extract_pages_from_docx(file_path: str) -> List[Tuple[int, str]]:
    """Extrai parágrafos de arquivos DOCX agrupando em blocos lógicos."""
    doc = DocxDocument(file_path)
    full_text = "\n".join([p.text.strip() for p in doc.paragraphs if p.text.strip()])
    if not full_text:
        return []
    # Divide a cada ~2500 caracteres simulando páginas para rastreabilidade
    chunk_size = 2500
    pages = []
    for idx, start in enumerate(range(0, len(full_text), chunk_size)):
        pages.append((idx + 1, full_text[start:start + chunk_size]))
    return pages

def extract_document_content(file_path: str) -> List[Tuple[int, str]]:
    ext = Path(file_path).suffix.lower()
    if ext == ".pdf":
        return extract_pages_from_pdf(file_path)
    elif ext == ".docx":
        return extract_pages_from_docx(file_path)
    elif ext == ".txt":
        text = Path(file_path).read_text(encoding="utf-8", errors="ignore").strip()
        return [(1, text)] if text else []
    raise ValueError(f"Formato não suportado: {ext}")

def extract_legal_entities(text: str) -> Dict[str, List[str]]:
    """Identifica datas, valores monetários e referências legais no texto jurídico."""
    dates = list(set(re.findall(r"\b\d{2}/\d{2}/\d{4}\b", text)))
    money_values = list(set(re.findall(r"R\$\s?\d{1,3}(?:\.\d{3})*,\d{2}", text)))
    laws = list(set(re.findall(r"(?:Art\.?|Artigo)\s?\d+[º°]?(?:\s?(?:da|do)\s?[A-Z]{2,10})?", text)))
    cnj_numbers = list(set(re.findall(r"\b\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\b", text)))

    return {
        "datas_identificadas": sorted(dates)[:15],
        "valores_monetarios": sorted(money_values)[:15],
        "dispositivos_legais": sorted(laws)[:15],
        "processos_citados": sorted(cnj_numbers)[:10]
    }

def generate_extractive_summary(text: str, max_sentences: int = 4) -> str:
    """Gera um resumo objetivo baseado nas sentenças iniciais e conclusivas do documento."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 40]
    if not sentences:
        return text[:400] + "..." if len(text) > 400 else text
    if len(sentences) <= max_sentences:
        return " ".join(sentences)
    selected = sentences[:2] + sentences[-2:]
    return " ".join(selected)