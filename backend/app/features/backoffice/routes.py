from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ...database import get_db
from ...routers.auth import require_admin
from ..accounts.access import require_staff
from .models import AuditLog
from .service import build_dashboard_metrics

router = APIRouter(prefix="/operations", tags=["shop operations"])


@router.get("/dashboard", dependencies=[Depends(require_staff)])
def dashboard(db: Session = Depends(get_db)):
    return build_dashboard_metrics(db)


@router.get("/audit-logs", dependencies=[Depends(require_admin)])
def audit_logs(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": str(row.id),
            "actor_username": row.actor_username,
            "action": row.action,
            "target_type": row.target_type,
            "target_id": row.target_id,
            "detail": row.detail,
            "created_at": row.created_at,
        }
        for row in rows
    ]
