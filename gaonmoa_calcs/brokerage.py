"""부동산 중개보수(복비) 계산식의 공통 부분.

출처: https://gaonmoa.com/brokerage (가이드: https://gaonmoa.com/guides/brokerage)
근거: 공인중개사법 시행규칙 별표 1 (법정 상한요율)
- 중개보수 = 산정 거래금액 * 상한요율 (한도액이 있는 구간은 한도액까지, 원 미만 절사)
- 상한요율은 고정요율이 아니므로 계약 전에 협의해 정한다.
- 월세 환산보증금: 보증금 + 월세*100. 단 환산액이 5,000만 원 미만이면 월세*70으로 다시 계산한다.
- 주거용 오피스텔(전용 85㎡ 이하 등): 매매 0.5%, 임대차 0.4% 상한.
  그 밖의 오피스텔·상가·토지는 0.9% 이내.
- 일반과세 중개사무소는 보수의 10% 부가세가 별도이다. 주택 구간별 요율표는
  시·도 조례와 함께 원본 페이지 표를 확인해야 하므로 이 모듈은 요율을 인자로 받는다.
"""

import math

RESIDENTIAL_OFFICETEL_CAP = {"sale": 0.005, "lease": 0.004}
OTHER_PROPERTY_CAP = 0.009


def converted_deposit(monthly_deposit, monthly_rent):
    """월세 거래금액(환산보증금)."""
    converted_at_100 = monthly_deposit + monthly_rent * 100
    if converted_at_100 < 50_000_000:
        return monthly_deposit + monthly_rent * 70
    return converted_at_100


def brokerage_fee(amount, rate, cap=None):
    fee = amount * rate
    if cap is not None:
        fee = min(fee, cap)
    return int(math.floor(fee))


def with_vat(fee, general_taxpayer=True):
    if general_taxpayer:
        return int(math.floor(fee * 1.10))
    return fee
