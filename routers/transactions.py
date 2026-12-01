from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session
from database import get_db
from models.transaction import Transaction
from models.user import User
from services.pdf_parser import parse_statement_pdf
from services.ml_categorizer import ml_categorize
from routers.auth import get_current_user
import shutil
import os
import tempfile
from datetime import date, datetime

router = APIRouter()


def _key(transaction_date, merchant, amount):
    return (transaction_date, merchant, round(float(amount), 2))


@router.post("/upload")
def upload_statement(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    try:
        with tmp:
            shutil.copyfileobj(file.file, tmp)
        try:
            transactions = parse_statement_pdf(tmp.name)
        except Exception:
            raise HTTPException(status_code=422, detail="Could not read this PDF")
    finally:
        os.remove(tmp.name)

    if not transactions:
        raise HTTPException(status_code=422, detail="No transactions found in this PDF")

    existing = {
        _key(d, m, a)
        for d, m, a in db.query(Transaction.date, Transaction.merchant, Transaction.amount)
        .filter(Transaction.user_id == current_user.id)
        .all()
    }

    saved = 0
    skipped = 0
    for t in transactions:
        if t["direction"] == "credit":
            continue
        try:
            transaction_date = datetime.strptime(t["date"], "%d%b,%Y").date()
        except ValueError:
            raise HTTPException(status_code=422, detail="Statement contains an invalid transaction date")
        if _key(transaction_date, t["merchant"], t["amount"]) in existing:
            skipped += 1
            continue
        category = ml_categorize(t["merchant"])
        db.add(Transaction(
            user_id=current_user.id,
            merchant=t["merchant"],
            amount=t["amount"],
            category=category,
            date=transaction_date,
            payment_method=t["payment_method"]
        ))
        saved += 1

    db.commit()
    return {"message": f"Successfully saved {saved} transactions ({skipped} duplicates skipped)"}


@router.get("/")
def get_transactions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    transactions = db.query(Transaction).filter(Transaction.user_id == current_user.id).all()
    return jsonable_encoder(transactions, custom_encoder={date: lambda value: value.strftime("%d%b,%Y")})


@router.get("/summary")
def get_summary(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    transactions = db.query(Transaction).filter(Transaction.user_id == current_user.id).all()
    if not transactions:
        return {}
    latest = max(t.date for t in transactions)
    summary = {}
    for t in transactions:
        if (t.date.year, t.date.month) == (latest.year, latest.month) and t.category != "Pass-Through":
            summary[t.category] = summary.get(t.category, 0) + t.amount
    return summary


@router.get("/latest-month")
def latest_month(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = db.query(Transaction.date).filter(Transaction.user_id == current_user.id).all()
    if not rows:
        return {"label": None}
    latest = max(r[0] for r in rows)
    return {"label": latest.strftime("%b %Y")}


@router.post("/backfill")
def backfill(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    from services.ml_categorizer import backfill_categories
    backfill_categories(current_user.id)
    return {"message": "Backfill complete"}
