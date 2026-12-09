from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import Case, User
from api.dependencies import get_current_user
from data_science.analytics import build_office_analytics
from machine_learning.legal_ml import classifier_instance, cluster_similar_cases

router = APIRouter(prefix="/analytics", tags=["Ciência de Dados & Machine Learning"])

class ClassifyRequest(BaseModel):
    text: str

@router.get("/dashboard")
def get_dashboard_metrics(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return build_office_analytics(db, current_user.tenant_id)

@router.post("/ml/classify-text")
def classify_legal_text(payload: ClassifyRequest, current_user: User = Depends(get_current_user)):
    return classifier_instance.predict_category(payload.text)

@router.get("/ml/clusters")
def get_case_clusters(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    cases = db.query(Case).filter(Case.tenant_id == current_user.tenant_id).all()
    data = [
        {
            "id": c.id,
            "case_number": c.case_number,
            "title": c.title,
            "category": c.category,
            "description": c.description or ""
        }
        for c in cases
    ]
    return cluster_similar_cases(data, n_clusters=3)