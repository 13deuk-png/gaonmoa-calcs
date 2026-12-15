"""4대보험 근로자 부담액 계산식 (2026년 페이지 표기 요율).

출처: https://gaonmoa.com/salary (가이드: https://gaonmoa.com/guides/salary)
요율(근로자 부담):
- 국민연금 4.75% (기준소득월액 하한 400,000원 · 상한 6,370,000원 적용)
- 건강보험 3.595%
- 장기요양보험 = 건강보험료 * 13.14%
- 고용보험 0.9%
근로소득세·지방소득세는 국세청 간이세액표 기반 근사치라 이 모듈 범위 밖이라 제외한다.
입력은 월 과세급여(세전급여 - 비과세액) 기준이다.
"""

PENSION_RATE = 0.0475
PENSION_BASE_MIN = 400_000
PENSION_BASE_MAX = 6_370_000
HEALTH_RATE = 0.03595
LONG_TERM_CARE_RATE_ON_HEALTH = 0.1314
EMPLOYMENT_RATE = 0.009


def _round_half_up(x):
    import math
    return int(math.floor(x + 0.5))


def insurance_premiums(monthly_taxable_wage):
    pension_base = min(max(monthly_taxable_wage, PENSION_BASE_MIN), PENSION_BASE_MAX)
    pension = _round_half_up(pension_base * PENSION_RATE)
    health = _round_half_up(monthly_taxable_wage * HEALTH_RATE)
    long_term_care = _round_half_up(health * LONG_TERM_CARE_RATE_ON_HEALTH)
    employment = _round_half_up(monthly_taxable_wage * EMPLOYMENT_RATE)
    return {
        "pension": pension,
        "health": health,
        "long_term_care": long_term_care,
        "employment": employment,
        "total": pension + health + long_term_care + employment,
    }
