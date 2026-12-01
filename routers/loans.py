from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models.loan import Loan
from models.user import User
from routers.auth import get_current_user
from pydantic import BaseModel, Field
from services.emi_calculator import calculate_emi

router = APIRouter(prefix="/loans", tags=["Loans"])

class LoanCreate(BaseModel):
    loan_type: str
    principal: float
    annual_rate: float = Field(ge=0)
    tenure_months: int = Field(gt=0)
    status: str = "active"

def serialize_loan(loan: Loan, emi_details=None):
    data = {
        "id": loan.id,
        "loan_type": loan.loan_type,
        "principal": loan.principal,
        "annual_rate": loan.annual_rate,
        "tenure_months": loan.tenure_months,
        "status": loan.status,
    }
    if emi_details is not None:
        data["emi_details"] = emi_details
    return data

@router.post("/")
def create_loan(loan: LoanCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    emi = calculate_emi(loan.principal, loan.annual_rate, loan.tenure_months)
    new_loan = Loan(
        user_id=current_user.id,
        loan_type=loan.loan_type,
        principal=loan.principal,
        annual_rate=loan.annual_rate,
        tenure_months=loan.tenure_months,
        status=loan.status
    )
    db.add(new_loan)
    db.commit()
    db.refresh(new_loan)
    return serialize_loan(new_loan, emi)

@router.get("/")
def get_loans(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    loans = db.query(Loan).filter(Loan.user_id == current_user.id).all()
    result = []
    for loan in loans:
        emi = calculate_emi(loan.principal, loan.annual_rate, loan.tenure_months) if loan.tenure_months > 0 else None
        result.append(serialize_loan(loan, emi))
    return result

@router.delete("/{loan_id}")
def delete_loan(loan_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    loan = db.query(Loan).filter(Loan.id == loan_id, Loan.user_id == current_user.id).first()
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    db.delete(loan)
    db.commit()
    return {"message": "Loan deleted"}