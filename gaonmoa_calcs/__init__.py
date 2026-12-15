"""가온모아 계산 공식 라이브러리 (표준 라이브러리만 사용).

각 모듈은 가온모아(https://gaonmoa.com) 계산기 페이지의 공개 계산식을
파이썬으로 옮긴 것으로, 페이지마다 출처 URL과 기준일을 docstring에 적었다.
법령·요율은 2026-12-15 기준 페이지 표기를 따르며, 실제 적용 전 공식 출처 확인이 필요하다.
"""

from . import bmi, brokerage, compound, freelancer, jeonse, loan, pyeong, salary, severance, vat

__all__ = [
    "loan", "compound", "salary", "severance", "vat",
    "freelancer", "jeonse", "brokerage", "pyeong", "bmi",
]
__version__ = "0.1.0"
