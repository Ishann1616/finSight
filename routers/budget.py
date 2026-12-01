from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models.budget import Budget
from models.user import User
from datetime import date
from pydantic import BaseModel, Field
from routers.auth import get_current_user
from routers.transactions import get_summary

router = APIRouter()

class BudgetCreate(BaseModel):
    category: str
    limit: float = Field(gt=0)

@router.post("/")
def set_budget(budget: BudgetCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    existing = db.query(Budget).filter(
        Budget.user_id == current_user.id,
        Budget.category == budget.category
    ).first()
    if existing:
        existing.limit = budget.limit
    else:
        db.add(Budget(user_id=current_user.id, category=budget.category, limit=budget.limit))
    db.commit()
    return {"message": f"Budget set for {budget.category}"}

@router.get("/alerts")
def get_alerts(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    budgets = db.query(Budget).filter(Budget.user_id == current_user.id).all()
    summary = get_summary(db=db, current_user=current_user)
    alerts = []
    for b in budgets:
        if b.limit <= 0:
            continue
        spent = summary.get(b.category, 0)
        percent = round((spent / b.limit) * 100, 1)
        if percent >= 100:
            alerts.append({"category": b.category, "status": "EXCEEDED", "percent": percent})
        elif percent >= 80:
            alerts.append({"category": b.category, "status": "WARNING", "percent": percent})
    return alerts

@router.get("/upload-reminder")
def upload_reminder(current_user: User = Depends(get_current_user)):
    today = date.today()
    if today.day <= 5:
        return {"reminder": True, "message": "Don't forget to upload this month's bank statement!"}
    return {"reminder": False, "message": "No reminder needed"}


