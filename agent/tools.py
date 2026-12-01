from typing import Annotated
from langchain.tools import tool
from langgraph.prebuilt import InjectedState
from sqlalchemy import func
from database import SessionLocal
from models.transaction import Transaction
from models.user import User
from services.forecaster import get_forecast
from routers.predictions import calculate_affordability
from agent.vector_store import search_transactions
from services.sip_calculator import calculate_sip
from models.sip_plan import SIPPlan
from models.loan import Loan
from services.emi_calculator import calculate_emi


def get_db():
    return SessionLocal()

@tool
def get_spending_summary(user_id: Annotated[int, InjectedState("user_id")])-> str:
    """Get total spending grouped by category for a user.
    Use this when the iser asks where their money goes,
    spending habits , or category breakdown."""
    db = get_db()
    try:
        result= db.query(
            Transaction.category,
            func.sum(Transaction.amount).label("total")
        ).filter(
            Transaction.user_id== user_id
        ).group_by(Transaction.category).all()

        if not result:
            return "No Transactions found for this user."
        
        summary="\n".join([
            f"{cat}: ₹{total:.2f}" for cat,total in result
        ])
        return f"Spending by category:\n {summary}"
    finally:
        db.close()


@tool
def get_recent_transactions(user_id: Annotated[int, InjectedState("user_id")]) -> str:
    """Get the 10 most recent transactions for a user.
    Use this when the user asks about recent spending,
    last purchase, or what they bought recently."""
    db = get_db()
    try:
        txns = (
            db.query(Transaction)
            .filter(Transaction.user_id == user_id)
            .order_by(Transaction.date.desc(), Transaction.id.desc())
            .limit(10)
            .all()
        )
        if not txns:
            return "No transactions found"
        result = "\n".join([
            f"{t.date} | {t.merchant} | ₹{t.amount} | {t.category}"
            for t in txns
        ])
        return f"Recent transactions:\n{result}"
    finally:
        db.close()


@tool
def get_monthly_total(user_id: Annotated[int, InjectedState("user_id")]) -> str:
    """Get the total amount spent in a month by a user.
    Use this when the user asks how much they spent this month or wants their monthly total."""
    db = get_db()
    try:
        txns = db.query(Transaction).filter(Transaction.user_id == user_id).all()
        if not txns:
            return "No transactions found."
        latest = max(t.date for t in txns)
        total = sum(
            t.amount for t in txns
            if (t.date.year, t.date.month) == (latest.year, latest.month)
            and t.category != "Pass-Through"
        )
        return f"Total spent in {latest.strftime('%b %Y')} (the most recent month with data): ₹{total:.2f}"
    finally:
        db.close()

@tool
def semantic_search_transactions(query: str,user_id: Annotated[int, InjectedState("user_id")]) ->str:
    """Search transactions by meaning and context.
    Use this when the user asks conceptual questions like
    'when was I careless with money', 'find my impulsive spending',
    'show me unnecessary purchases', or any question that
    can't be answered with exact category filters."""
    return search_transactions(query=query,user_id=user_id)

@tool
def check_affordability(amount: float, user_id: Annotated[int, InjectedState("user_id")])-> dict:
    """Use this when the user asks if they can afford to buy something at a given price.
    Checks their current balance against this month's forecasted spending plus a safety buffer.
    Returns whether they can afford it, with reasoning."""
    db=get_db()
    try:
        user = db.query(User).filter(User.id == user_id).first()

        if not user:
            return "User Not found"
        
        forecast = get_forecast(user_id)
        predicted = forecast["predicted_total"]
        balance = user.current_balance if user.current_balance is not None else 0.0
        return calculate_affordability(amount,balance,predicted)

    finally:
        db.close() 
    
@tool
def get_sip_summary(user_id: Annotated[int, InjectedState("user_id")]) -> str:
    """Return a summary of the user's active SIP plans and total monthly commitment"""
    db = get_db()
    try:
        sips= db.query(SIPPlan).filter(SIPPlan.user_id == user_id, SIPPlan.status =="active").all()
        if not sips:
            return "No active SIP plans found"
        total= sum (s.amount for s in sips)
        details= "\n".join([f"{s.fund_name} - ₹{s.amount} on {s.due_date}th every month" for s in sips])
        return f"Active SIPs:\n{details}\n\nTotal monthly commitment: ₹{total}"               
    finally:
        db.close()

@tool
def calculate_sip_corpus(amount:float, months:int, risk:str )-> dict:
    """Calculate projected SIP corpus based on amount, duration, and risk apetite.
    Use when user asks how much they'll earn from SIP, wants to plan investment,
    or asks about return for conservative/moderate/aggressive risk."""
    return calculate_sip(amount, months, risk)

@tool
def get_fund_recommendations(risk_profile:str)-> str:
    """Recommend mutual funds based on user's risk profile.
    Use when user asks for fund recommendations, what funds to invest in,
    or wants suggestions for conservative/moderate/aggressive risk."""
    db=get_db()
    try:
        from models.fund import Fund
        funds=db.query(Fund).filter(Fund.risk_profile== risk_profile.lower()).all()
        if not funds:
            return f"No funds found for {risk_profile} risk profile."
        result= "\n".join([f"{f.fund_name} | {f.category}{f.expected_return}% expected return" for f in funds])
        return f"Recommended funds for {risk_profile} risk:\n{result}"
    finally:
        db.close()
        

@tool
def get_emi_summary(user_id: Annotated[int, InjectedState("user_id")]) -> str:
    """Return a summary of the user's active loans and monthly EMI commitment.
    Use when user asks about their loans, EMIs, or monthly loan payments."""
    db = get_db()
    try:
        loans= db.query(Loan).filter(Loan.user_id == user_id, Loan.status =="active").all()
        if not loans:
            return "No active loans found."
        details=[]
        total_emi=0 
        for loan in loans:
           if loan.tenure_months <= 0:
               details.append(f"{loan.loan_type} | Invalid loan tenure")
               continue
           emi= calculate_emi(loan.principal,loan.annual_rate,loan.tenure_months)
           total_emi +=emi["monthly_emi"]
           details.append(f"{loan.loan_type} | ₹{loan.principal} | EMI: ₹{emi['monthly_emi']}/month")
        return f"Active Loans:\n" + "\n".join(details) + f"\n\nTotal monthly EMI: ₹{round(total_emi, 2)}"
    finally:
        db.close()

from services.tax_calculator import calculate_tax

@tool
def get_tax_estimate(annual_income: float) -> dict:
    """Calculate income tax based on annual income using new regime slabs.
    Use when user asks how much tax they owe, tax estimate, or income tax calculation."""
    return calculate_tax(annual_income)

from services.loan_advisor import loan_advisor

@tool
def get_loan_advice(loan_type: str, amount: float, tenure_months: int) -> dict:
    """Provide loan advice, EMI calculation, and verdict for home, car, or personal loans.
    Use when user asks about taking a loan, loan interest rates, whether a loan is worth it,
    or wants to know EMI for a specific loan amount and duration.
    DO NOT use get_spending_summary for loan questions."""
    return loan_advisor(loan_type, amount, tenure_months)

from models.banks import Bank

@tool
def get_bank_recommendations(loan_type: str, bank_name: str= None) ->str:
    """Recommend banks for a loan type sorted by lowest interest rate.
    Use when user asks which bank is best for home/car/personal loan,
    or wants to compare bank loan rates, or mentions their specific bank."""
    db= get_db()
    try:
        all_bank = db.query(Bank).filter(Bank.loan_type == loan_type.lower())
        if bank_name:
            user_bank= db.query(Bank).filter(
                Bank.loan_type == loan_type.lower(),
                Bank.bank_name.ilike(f"%{bank_name}%")
            ).first()
        banks= all_bank.order_by(Bank.interest_rate).all()
        if not banks:
            return f"No data found for {loan_type} loans."
        result="\n".join([
            f"{b.bank_name} | {b.interest_rate}% |  Processing: {b.processing_fee}% | Max tenure: {b.max_tenure_months} months"
            for b in banks
        ])
        if bank_name and user_bank :
            return f"Your bank ({user_bank.bank_name}) offers {user_bank.interest_rate}% for {loan_type} loans.\n\nAll banks sorted by rate:\n{result}\n\nNote: Rates as of 2026. Verify with bank before applying."
        return f"Best banks for {loan_type} loan (sorted by rate):\n{result}\n\nNote: Rates as of 2026. Verify with bank before applying."
    finally:
        db.close()