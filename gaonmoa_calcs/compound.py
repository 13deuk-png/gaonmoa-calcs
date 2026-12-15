"""복리·적립식 계산식.

출처: https://gaonmoa.com/compound (가이드: https://gaonmoa.com/guides/compound)
- 월복리(월말 적립): 잔액 = 잔액 * (1 + 연수익률/12) + 월 적립금
- 연복리(연말 적립): 잔액 = 잔액 * (1 + 연수익률) + 연 적립금
세전 기준이며 수수료·세금은 반영하지 않는다.
"""

def future_value_monthly(principal, monthly_contribution, annual_rate_pct, months):
    r = annual_rate_pct / 100.0 / 12.0
    balance = float(principal)
    for _ in range(months):
        balance = balance * (1.0 + r) + monthly_contribution
    return balance


def future_value_annual(principal, annual_contribution, annual_rate_pct, years):
    r = annual_rate_pct / 100.0
    balance = float(principal)
    for _ in range(years):
        balance = balance * (1.0 + r) + annual_contribution
    return balance


def rule_of_72(annual_rate_pct):
    """원금이 약 2배가 되는 대략적인 연수 = 72 / 연수익률(%)."""
    if annual_rate_pct <= 0:
        raise ValueError("annual_rate_pct must be positive")
    return 72.0 / annual_rate_pct
