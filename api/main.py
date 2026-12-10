from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config.settings import get_settings
from database.connection import init_db, SessionLocal
from database.models import Tenant, User, UserRole
from authentication.security import get_password_hash
from api.routers import auth, clients, cases, deadlines, documents, ai_chat, analytics

settings = get_settings()

app = FastAPI(
    title="Advoga IA",
    description="API Corporativa para Automação Jurídica, RAG e Ciência de Dados",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    init_db()
    db = SessionLocal()
    try:
        # Cria o escritório padrão se não existir
        tenant = db.query(Tenant).first()
        if not tenant:
            tenant = Tenant(name="Advoga IA", cnpj="00.000.000/0001-00")
            db.add(tenant)
            db.commit()
            db.refresh(tenant)

        # Cria o seu usuário administrador se não existir
        meu_email = "erick@advogaia.com"
        user = db.query(User).filter(User.email == meu_email).first()
        if not user:
            user = User(
                tenant_id=tenant.id,
                name="Erick",
                email=meu_email,
                password_hash=get_password_hash("erick123"),
                role=UserRole.ADMIN if hasattr(UserRole, "ADMIN") else list(UserRole)[0],
                is_active=True
            )
            db.add(user)
            db.commit()
    finally:
        db.close()

app.include_router(auth.router)
app.include_router(clients.router)
app.include_router(cases.router)
app.include_router(deadlines.router)
app.include_router(documents.router)
app.include_router(ai_chat.router)
app.include_router(analytics.router)

@app.get("/health", tags=["Sistema"])
def health_check():
    return {"status": "online", "app": "Advoga IA"}
