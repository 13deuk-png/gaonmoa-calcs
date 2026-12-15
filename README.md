# gaonmoa-calcs

가온모아([gaonmoa.com](https://gaonmoa.com)) 한국어 생활·금융·세무 계산기의
공개 계산식을 파이썬으로 정리한 오픈소스 저장소입니다.

각 공식은 가온모아 계산기 페이지와 계산 가이드에 적힌 산식을 옮긴 것이며,
각 모듈의 docstring에 원본 페이지 URL과 기준(2026-12-15 페이지 표기)을 함께 적었습니다.
법령·요율은 바뀔 수 있으므로 실제 업무 적용 전 공식 출처(국세청, 고용노동부, 법제처 등)를 확인하세요.
본 저장소는 참고용 자료이며 세무·법률·금융 자문이 아닙니다.

## 공식 목록

| 모듈 | 내용 | 원본 계산기 | 계산 가이드 |
|---|---|---|---|
| `gaonmoa_calcs.loan` | 원리금균등·원금균등·만기일시 상환식과 상환표 | https://gaonmoa.com/loan | https://gaonmoa.com/guides/loan |
| `gaonmoa_calcs.compound` | 월복리·연복리 적립식 미래가치, 72의 법칙 | https://gaonmoa.com/compound | https://gaonmoa.com/guides/compound |
| `gaonmoa_calcs.salary` | 2026년 4대보험 근로자 부담 요율 (국민연금 상·하한 포함) | https://gaonmoa.com/salary | https://gaonmoa.com/guides/salary |
| `gaonmoa_calcs.severance` | 퇴직금: 3개월 평균임금, 상여·연차수당 3/12 산입 | https://gaonmoa.com/severance | https://gaonmoa.com/guides/severance |
| `gaonmoa_calcs.vat` | 부가가치세 10% 정산·역산 (공급가액 먼저 반올림) | https://gaonmoa.com/vat | https://gaonmoa.com/guides/vat |
| `gaonmoa_calcs.freelancer` | 인적용역 사업소득 3.3% 원천징수(10원 절사)와 역산(÷0.967) | https://gaonmoa.com/freelancer_tax | https://gaonmoa.com/guides/freelancer_tax |
| `gaonmoa_calcs.jeonse` | 전월세 전환율 법정 상한 min(10%, 기준금리+2%p)과 양방향 환산 | https://gaonmoa.com/jeonse_wolse | https://gaonmoa.com/guides/jeonse_wolse |
| `gaonmoa_calcs.brokerage` | 중개보수 상한요율 적용, 월세 환산보증금(×100/×70) | https://gaonmoa.com/brokerage | https://gaonmoa.com/guides/brokerage |
| `gaonmoa_calcs.pyeong` | 평수↔㎡ 환산 (1평 = 400/121㎡) | https://gaonmoa.com/pyeong | https://gaonmoa.com/guides/pyeong |
| `gaonmoa_calcs.bmi` | BMI와 대한비만학회 성인 분류, 정상체중 범위 | https://gaonmoa.com/bmi | https://gaonmoa.com/guides/bmi |

전체 계산기와 가이드는 https://gaonmoa.com 에서 확인할 수 있습니다.

## 사용 예

표준 라이브러리만 사용합니다. 설치 없이 저장소 루트에서 바로 임포트할 수 있습니다.

```python
from gaonmoa_calcs import loan, freelancer, vat

# 대출 1억 원, 연 4.2%, 120개월 원리금균등 월 납입액
loan.equal_payment(100_000_000, 4.2, 120)   # 약 1,021,984원

# 세전 100만 원 프리랜서 정산 (3.3% 원천징수)
freelancer.withholding(1_000_000)           # 실수령 967,000원

# 부가세 포함 110만 원에서 공급가액 역산
vat.supply_from_total(1_100_000)            # 공급가액 1,000,000원
```

## 테스트

가온모아 페이지의 예시값을 기대값으로 검증합니다.

```bash
python -m unittest discover -s tests -v
```

## 템플릿 다운로드

회의록·주간보고·견적서 등 사무용 템플릿 샘플은
[Releases](https://github.com/13deuk-png/gaonmoa-calcs/releases) 페이지에서 내려받을 수 있습니다.
사이트의 전체 템플릿 안내: https://gaonmoa.com/tools

## 라이선스

MIT License. 자세한 내용은 `LICENSE`를 확인하세요.
공식을 인용할 때는 출처로 가온모아([gaonmoa.com](https://gaonmoa.com))를 표기해 주세요.

---

## English summary

Python implementations of the public calculation formulas used by the Korean
calculator site [gaonmoa.com](https://gaonmoa.com) (loan amortization, compound
growth, 2026 Korean payroll insurance rates, severance pay averaging, VAT 10%
split/reverse split, 3.3% freelancer withholding, jeonse-to-monthly conversion
cap, brokerage fee conversion, pyeong/m² conversion, and BMI categories).
Each module cites its source page. Rates follow the site's 2026-12-15 published
tables; verify against official sources before real-world use. MIT licensed.
