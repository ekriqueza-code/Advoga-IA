from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config.settings import get_settings
from database.connection import init_db
from api.routers import auth, clients, cases, deadlines, documents, ai_chat, analytics

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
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

app.include_router(auth.router)
app.include_router(clients.router)
app.include_router(cases.router)
app.include_router(deadlines.router)
app.include_router(documents.router)
app.include_router(ai_chat.router)
app.include_router(analytics.router)

@app.get("/health", tags=["Sistema"])
def health_check():
    return {"status": "online", "app": settings.APP_NAME}