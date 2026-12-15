"""퇴직금(예상 세전) 계산식.

출처: https://gaonmoa.com/severance (가이드: https://gaonmoa.com/guides/severance)
- 3개월 임금 총액 = 직전 3개월 급여 + (연간 상여금 * 3/12) + (연차수당 * 3/12)
- 1일 평균임금 = 3개월 임금 총액 / 직전 3개월 총 일수 (89~92일)
- 퇴직금(세전) = 1일 평균임금 * 30일 * (총 계속근로일수 / 365)
근거: 근로자퇴직급여 보장법 제8조, 근로기준법 제2조(평균임금). 세전 기준이며
1일 평균임금이 통상임금보다 낮으면 통상임금이 적용될 수 있다.
"""

def severance_pay(last_3months_wages, days_in_last_3months, total_service_days,
                  annual_bonus=0, unused_leave_allowance=0):
    three_month_total = (
        last_3months_wages
        + annual_bonus * 3 / 12
        + unused_leave_allowance * 3 / 12
    )
    daily_average_wage = three_month_total / days_in_last_3months
    amount = daily_average_wage * 30 * (total_service_days / 365)
    return {
        "three_month_total": three_month_total,
        "daily_average_wage": daily_average_wage,
        "severance_pay": amount,
    }
