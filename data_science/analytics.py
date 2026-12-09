from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from database.models import Case, Document, DeadlineTask, User, CaseStatus, ItemStatus

def build_office_analytics(db: Session, tenant_id: int) -> Dict[str, Any]:
    cases = db.query(Case).filter(Case.tenant_id == tenant_id).all()
    docs = db.query(Document).filter(Document.tenant_id == tenant_id).all()
    tasks = db.query(DeadlineTask).filter(DeadlineTask.tenant_id == tenant_id).all()
    users = db.query(User).filter(User.tenant_id == tenant_id).all()

    user_map = {u.id: u.name for u in users}
    now = datetime.now(timezone.utc)

    # DataFrame de Processos
    df_cases = pd.DataFrame([
        {
            "id": c.id,
            "case_number": c.case_number,
            "title": c.title,
            "category": c.category,
            "status": c.status.value,
            "claim_value": float(c.claim_value or 0),
            "responsible": user_map.get(c.responsible_id, "N/A"),
            "created_month": c.created_at.strftime("%Y-%m") if c.created_at else "N/A"
        }
        for c in cases
    ])

    # DataFrame de Prazos e Tarefas
    df_tasks = pd.DataFrame([
        {
            "id": t.id,
            "case_id": t.case_id,
            "title": t.title,
            "type": t.item_type.value,
            "status": t.status.value,
            "assigned_to": user_map.get(t.assigned_to, "N/A"),
            "due_date": t.due_date,
            "ai_suggested": t.ai_suggested
        }
        for t in tasks
    ])

    # 1. KPIs Principais
    total_cases = len(df_cases)
    active_cases = int((df_cases["status"] == CaseStatus.ACTIVE.value).sum()) if not df_cases.empty else 0
    closed_cases = int((df_cases["status"] == CaseStatus.CLOSED.value).sum()) if not df_cases.empty else 0
    total_claim_value = round(float(df_cases["claim_value"].sum()), 2) if not df_cases.empty else 0.0

    pending_tasks = 0
    upcoming_deadlines = 0
    pending_ai_validation = 0

    if not df_tasks.empty:
        pending_tasks = int((df_tasks["status"] != ItemStatus.COMPLETED.value).sum())
        pending_ai_validation = int((df_tasks["status"] == ItemStatus.PENDING_VALIDATION.value).sum())
        df_tasks["due_dt"] = pd.to_datetime(df_tasks["due_date"], utc=True)
        upcoming_deadlines = int(
            ((df_tasks["due_dt"] >= now) & (df_tasks["due_dt"] <= now + timedelta(days=7)) & (df_tasks["status"] != ItemStatus.COMPLETED.value)).sum()
        )

    # 2. Distribuições e Produtividade
    by_category = df_cases["category"].value_counts().to_dict() if not df_cases.empty else {}
    by_status = df_cases["status"].value_counts().to_dict() if not df_cases.empty else {}
    monthly_cases = df_cases.groupby("created_month").size().sort_index().to_dict() if not df_cases.empty else {}

    team_productivity = {}
    if not df_tasks.empty:
        for member, grp in df_tasks.groupby("assigned_to"):
            completed = int((grp["status"] == ItemStatus.COMPLETED.value).sum())
            total_m = len(grp)
            team_productivity[member] = {
                "total_atividades": total_m,
                "concluidas": completed,
                "taxa_conclusao_pct": round((completed / total_m) * 100, 1) if total_m else 0.0
            }

    # 3. Detector de Inconsistências Cadastrais
    inconsistencies: List[Dict[str, str]] = []
    if not df_cases.empty:
        cases_with_tasks = set(df_tasks["case_id"].unique()) if not df_tasks.empty else set()
        for _, row in df_cases.iterrows():
            if row["status"] == CaseStatus.ACTIVE.value and row["id"] not in cases_with_tasks:
                inconsistencies.append({
                    "processo": row["case_number"],
                    "tipo": "Processo Ativo sem Prazo/Tarefa",
                    "severidade": "Alta"
                })
            if row["claim_value"] <= 0:
                inconsistencies.append({
                    "processo": row["case_number"],
                    "tipo": "Valor da Causa zerado ou ausente",
                    "severidade": "Média"
                })

    # 4. Previsão Simples de Demanda Operacional (Próximo Mês)
    forecast_next_month = 0
    if len(monthly_cases) >= 2:
        counts = list(monthly_cases.values())
        x = np.arange(len(counts))
        slope, intercept = np.polyfit(x, counts, 1)
        forecast_next_month = max(1, int(round(slope * len(counts) + intercept)))
    elif len(monthly_cases) == 1:
        forecast_next_month = list(monthly_cases.values())[0]

    return {
        "kpis": {
            "total_processos": total_cases,
            "processos_ativos": active_cases,
            "processos_encerrados": closed_cases,
            "valor_total_causas": total_claim_value,
            "documentos_analisados": len(docs),
            "tarefas_pendentes": pending_tasks,
            "prazos_proximos_7d": upcoming_deadlines,
            "aguardando_validacao_humana": pending_ai_validation
        },
        "por_categoria": by_category,
        "por_status": by_status,
        "evolucao_mensal": monthly_cases,
        "produtividade_equipe": team_productivity,
        "inconsistencias_cadastrais": inconsistencies[:15],
        "previsao_demanda": {
            "novos_processos_estimados_30d": forecast_next_month,
            "aviso_metodologico": "Estimativa estatística baseada exclusivamente no histórico operacional interno. Não representa garantia ou previsão de resultado judicial."
        }
    }