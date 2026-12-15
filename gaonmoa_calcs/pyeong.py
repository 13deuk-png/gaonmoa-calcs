"""평수 <-> 제곱미터 환산식.

출처: https://gaonmoa.com/pyeong (가이드: https://gaonmoa.com/guides/pyeong)
근거: 계량에 관한 법률 (1평 = 400/121 ㎡)
- 평 = ㎡ * 121/400  (= ㎡ * 0.3025)
- ㎡ = 평 * 400/121  (약 3.305785)
계약서·등기부등본은 법정 단위 ㎡가 기준이다.
"""

M2_PER_PYEONG = 400.0 / 121.0


def m2_to_pyeong(m2):
    return m2 * 121.0 / 400.0


def pyeong_to_m2(pyeong):
    return pyeong * M2_PER_PYEONG
