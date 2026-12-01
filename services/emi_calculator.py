def calculate_emi(principal: float, annual_rate: float, months: int) -> dict:
    if months <= 0:
        raise ValueError("Loan tenure must be greater than zero")
    r = annual_rate / 1200
    emi = principal / months if r == 0 else principal * r / (1 - (1 + r) ** -months)
    total_payment = emi * months
    total_interest = total_payment - principal
    return {
        "monthly_emi": round(emi, 2),
        "total_payment": round(total_payment, 2),
        "total_interest": round(total_interest, 2)
    }
