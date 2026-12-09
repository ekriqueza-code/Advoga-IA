import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, DateTime,
    ForeignKey, Enum, Numeric, JSON, Index
)
from sqlalchemy.orm import relationship
from database.connection import Base
from config.settings import get_settings

settings = get_settings()
is_sqlite = settings.DATABASE_URL.startswith("sqlite")

if not is_sqlite:
    from pgvector.sqlalchemy import Vector
    EmbeddingType = Vector(settings.EMBEDDING_DIM)
else:
    EmbeddingType = JSON

class UserRole(str, enum.Enum):
    ADMIN = "admin"
    SENIOR_LAWYER = "advogado_senior"
    LAWYER = "advogado"
    INTERN = "estagiario"

class CaseStatus(str, enum.Enum):
    ACTIVE = "Ativo"
    SUSPENDED = "Suspenso"
    CLOSED = "Encerrado"
    ARCHIVED = "Arquivado"

class ItemType(str, enum.Enum):
    DEADLINE = "PRAZO"
    TASK = "TAREFA"

class ItemStatus(str, enum.Enum):
    PENDING_VALIDATION = "Aguardando Validação Humana"
    OPEN = "Em Aberto"
    IN_PROGRESS = "Em Andamento"
    COMPLETED = "Concluído"
    OVERDUE = "Atrasado"

class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    cnpj = Column(String(20), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    users = relationship("User", back_populates="tenant")
    clients = relationship("Client", back_populates="tenant")
    cases = relationship("Case", back_populates="tenant")

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(120), unique=True, nullable=False, index=True)
    oab_number = Column(String(30), nullable=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), default=UserRole.LAWYER, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    tenant = relationship("Tenant", back_populates="users")
    assigned_cases = relationship("Case", back_populates="responsible")

class Client(Base):
    __tablename__ = "clients"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    name = Column(String(150), nullable=False, index=True)
    person_type = Column(String(10), nullable=False)
    encrypted_tax_id = Column(String(255), nullable=False)
    encrypted_contact = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    tenant = relationship("Tenant", back_populates="clients")
    cases = relationship("Case", back_populates="client")

class Case(Base):
    __tablename__ = "cases"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    responsible_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    case_number = Column(String(50), unique=True, nullable=False, index=True)
    title = Column(String(200), nullable=False)
    category = Column(String(80), nullable=False, index=True)
    court = Column(String(120), nullable=True)
    claim_value = Column(Numeric(15, 2), default=0.0)
    status = Column(Enum(CaseStatus), default=CaseStatus.ACTIVE, nullable=False, index=True)
    is_confidential = Column(Boolean, default=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    tenant = relationship("Tenant", back_populates="cases")
    client = relationship("Client", back_populates="cases")
    responsible = relationship("User", back_populates="assigned_cases")
    documents = relationship("Document", back_populates="case", cascade="all, delete-orphan")
    deadlines_tasks = relationship("DeadlineTask", back_populates="case", cascade="all, delete-orphan")

class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=False)

    filename = Column(String(255), nullable=False)
    storage_path = Column(String(500), nullable=False)
    file_hash = Column(String(64), nullable=False)
    doc_type = Column(String(80), default="Não Classificado", index=True)
    version = Column(Integer, default=1)
    is_confidential = Column(Boolean, default=False)

    raw_text = Column(Text, nullable=True)
    ai_summary = Column(Text, nullable=True)
    extracted_entities = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    case = relationship("Case", back_populates="documents")
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")

class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)

    page_number = Column(Integer, default=1)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    embedding = Column(EmbeddingType)

    document = relationship("Document", back_populates="chunks")

if not is_sqlite:
    Index(
        "ix_document_chunks_embedding",
        DocumentChunk.embedding,
        postgresql_using="hnsw",
        postgresql_with={"m": 16, "ef_construction": 64},
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )

class DeadlineTask(Base):
    __tablename__ = "deadlines_tasks"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False, index=True)
    assigned_to = Column(Integer, ForeignKey("users.id"), nullable=False)

    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    item_type = Column(Enum(ItemType), default=ItemType.DEADLINE, nullable=False)
    due_date = Column(DateTime(timezone=True), nullable=False, index=True)
    status = Column(Enum(ItemStatus), default=ItemStatus.OPEN, nullable=False)

    ai_suggested = Column(Boolean, default=False)
    validated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    validated_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    case = relationship("Case", back_populates="deadlines_tasks")

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String(100), nullable=False)
    resource_type = Column(String(50), nullable=False)
    resource_id = Column(String(50), nullable=True)
    details = Column(JSON, default=dict)
    ip_address = Column(String(45), nullable=True)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)