"""프리랜서·인적용역 사업소득 원천징수 3.3% 계산식.

출처: https://gaonmoa.com/freelancer_tax (가이드: https://gaonmoa.com/guides/freelancer_tax)
- 사업소득세 = floor10(세전 * 3%)
- 지방소득세 = floor10(사업소득세 * 10%)
- 실수령액 = 세전 - (사업소득세 + 지방소득세)
- 세전 역산: round(목표 실수령액 / 0.967)
floor10은 10원 미만 금액 절사(원천징수 단위)이다. 3.3%는 기납부세액이며
다음 해 5월 종합소득세 신고에서 정산한다.
"""

import math


def _floor10(x):
    return int(math.floor(x / 10.0) * 10)


def _round_half_up(x):
    return int(math.floor(x + 0.5))


def withholding(gross_amount):
    income_tax = _floor10(gross_amount * 0.03)
    local_tax = _floor10(income_tax * 0.10)
    return {
        "gross": gross_amount,
        "income_tax": income_tax,
        "local_tax": local_tax,
        "net": gross_amount - income_tax - local_tax,
    }


def gross_up(net_amount):
    """목표 실수령액을 받기 위한 세전 청구액 (10원 절사 때문에 근사값)."""
    return _round_half_up(net_amount / 0.967)
