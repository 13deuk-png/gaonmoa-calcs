"""전월세 전환율 계산식.

출처: https://gaonmoa.com/jeonse_wolse (가이드: https://gaonmoa.com/guides/jeonse_wolse)
근거: 주택임대차보호법 제7조의2 및 시행령 제9조
- 법정 상한 = min(10%, 한국은행 기준금리 + 2%p)
- 전세 -> 월세: 월세 = (전세보증금 - 월세보증금) * (전환율/100) / 12
- 월세 -> 전세 환산: 전세보증금 환산액 = 월세보증금 + 월세*12 / (전환율/100)
- 적용 전환율 역산(%) = 월세*12 / (전세보증금 - 월세보증금) * 100
법정 상한은 기존 계약의 보증금 전환에 적용되며 신규 계약은 당사자 합의가 우선한다.
"""

def conversion_cap(base_rate_pct):
    """법정 전환율 상한(%)."""
    return min(10.0, base_rate_pct + 2.0)


def jeonse_to_monthly(jeonse_deposit, monthly_deposit, rate_pct):
    return (jeonse_deposit - monthly_deposit) * (rate_pct / 100.0) / 12.0


def monthly_to_jeonse_equivalent(monthly_deposit, monthly_rent, rate_pct):
    if rate_pct <= 0:
        raise ValueError("rate_pct must be positive")
    return monthly_deposit + monthly_rent * 12 / (rate_pct / 100.0)


def implied_rate_pct(jeonse_deposit, monthly_deposit, monthly_rent):
    diff = jeonse_deposit - monthly_deposit
    if diff <= 0:
        raise ValueError("jeonse_deposit must exceed monthly_deposit")
    return monthly_rent * 12 / diff * 100.0
