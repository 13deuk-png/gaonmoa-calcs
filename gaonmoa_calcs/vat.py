"""부가가치세 계산식 (세율 10%).

출처: https://gaonmoa.com/vat (가이드: https://gaonmoa.com/guides/vat)
근거: 부가가치세법 제30조 (세율 10%)
- 공급가액 -> 부가세: round(공급가액 * 0.1), 합계 = 공급가액 + 부가세
- 합계 역산: 공급가액 = round(합계 / 1.1), 부가세 = 합계 - 공급가액
공급가액을 먼저 반올림한 뒤 차액으로 세액을 맞춰 합계가 1원 어긋나는 것을 막는다.
"""

import math

VAT_RATE = 0.10


def _round_half_up(x):
    return int(math.floor(x + 0.5))


def vat_from_supply(supply_amount):
    tax = _round_half_up(supply_amount * VAT_RATE)
    return {"supply": supply_amount, "vat": tax, "total": supply_amount + tax}


def supply_from_total(total_amount):
    supply = _round_half_up(total_amount / (1.0 + VAT_RATE))
    return {"supply": supply, "vat": total_amount - supply, "total": total_amount}
