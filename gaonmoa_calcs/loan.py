"""대출 이자 계산식.

출처: https://gaonmoa.com/loan (가이드: https://gaonmoa.com/guides/loan)
기준: 금융 표준 월할 공식. 월 이자율 r = 연 이자율(%) / 100 / 12.
- 원리금균등: 월 납입액 P * r(1+r)^n / ((1+r)^n - 1) 로 일정
- 원금균등: 매월 원금 P/n + 직전 잔여원금 * r
- 만기일시: 매월 이자 P * r 만 납부
은행의 일할 계산·원 단위 절사 방식에 따라 실제 금액과 소액 차이가 날 수 있다.
"""

def monthly_rate(annual_rate_pct):
    return annual_rate_pct / 100.0 / 12.0


def equal_payment(principal, annual_rate_pct, months):
    """원리금균등 월 납입액."""
    r = monthly_rate(annual_rate_pct)
    if months <= 0:
        raise ValueError("months must be positive")
    if r == 0:
        return principal / months
    f = (1.0 + r) ** months
    return principal * r * f / (f - 1.0)


def schedule(principal, annual_rate_pct, months, method="equal_payment"):
    """회차별 상환표. 반환: dict 목록(month, payment, interest, principal, balance)."""
    if method not in ("equal_payment", "equal_principal", "interest_only"):
        raise ValueError(f"unknown method: {method}")
    r = monthly_rate(annual_rate_pct)
    fixed = equal_payment(principal, annual_rate_pct, months) if method == "equal_payment" else 0.0
    principal_part_base = principal / months if method == "equal_principal" else 0.0
    balance = float(principal)
    rows = []
    for m in range(1, months + 1):
        interest = balance * r
        if method == "equal_payment":
            principal_part = fixed - interest
        elif method == "equal_principal":
            principal_part = principal_part_base
        else:  # interest_only
            principal_part = 0.0
        payment = interest + principal_part
        balance -= principal_part
        if m == months:
            balance = 0.0
        rows.append({
            "month": m, "payment": payment, "interest": interest,
            "principal": principal_part, "balance": balance,
        })
    return rows


def total_interest(principal, annual_rate_pct, months, method="equal_payment"):
    return sum(row["interest"] for row in schedule(principal, annual_rate_pct, months, method))
