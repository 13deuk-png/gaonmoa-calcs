"""가온모아 페이지 예시값으로 검증하는 테스트.

기대값 출처는 각 테스트에 적었다. 법령·요율 기대값은 2026-12-15 기준
가온모아 페이지 표기를 따른다 (https://gaonmoa.com).
"""

import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gaonmoa_calcs import bmi, brokerage, compound, freelancer, jeonse, loan, pyeong, salary, severance, vat


class TestLoan(unittest.TestCase):
    def test_equal_payment_example(self):
        # 원금 1억, 연 4.2%, 120개월 원리금균등 월 납입액 1,021,984원 (페이지 예시)
        pay = loan.equal_payment(100_000_000, 4.2, 120)
        self.assertEqual(round(pay), 1_021_984)

    def test_equal_principal_total_interest(self):
        # 같은 조건 원금균등 총이자 21,175,000원 (페이지 예시)
        total = loan.total_interest(100_000_000, 4.2, 120, "equal_principal")
        self.assertAlmostEqual(total, 21_175_000, places=2)

    def test_schedule_ends_at_zero(self):
        rows = loan.schedule(10_000_000, 5.0, 12)
        self.assertEqual(rows[-1]["balance"], 0.0)
        self.assertAlmostEqual(sum(r["principal"] for r in rows), 10_000_000, places=2)

    def test_zero_rate(self):
        self.assertEqual(loan.equal_payment(1_200_000, 0.0, 12), 100_000)


class TestCompound(unittest.TestCase):
    def test_zero_rate_is_sum_of_contributions(self):
        fv = compound.future_value_monthly(1_000_000, 100_000, 0.0, 12)
        self.assertEqual(fv, 1_000_000 + 100_000 * 12)

    def test_monthly_beats_annual_same_rate(self):
        monthly = compound.future_value_monthly(10_000_000, 60_000_000 / 12, 7.0, 120)
        annual = compound.future_value_annual(10_000_000, 60_000_000, 7.0, 10)
        self.assertGreater(monthly, annual)

    def test_rule_of_72(self):
        self.assertAlmostEqual(compound.rule_of_72(7.2), 10.0)


class TestSalaryInsurance(unittest.TestCase):
    def test_pension_cap(self):
        # 기준소득월액 상한 637만 원 * 4.75% = 302,575원
        prem = salary.insurance_premiums(10_000_000)
        self.assertEqual(prem["pension"], 302_575)

    def test_health_and_ltc(self):
        prem = salary.insurance_premiums(10_000_000)
        self.assertEqual(prem["health"], 359_500)
        # 장기요양 = 건강보험료 * 13.14%
        self.assertEqual(prem["long_term_care"], round(359_500 * 0.1314))
        self.assertEqual(prem["employment"], 90_000)


class TestSeverance(unittest.TestCase):
    def test_guide_example(self):
        # 계속근로 3년(1,095일), 직전 3개월 급여 1,050만 원(92일), 연간 상여 240만 원
        # -> 3개월 총액 1,110만 원, 1일 평균임금 약 120,652원, 세전 퇴직금 10,858,696원 (가이드 예시)
        result = severance.severance_pay(10_500_000, 92, 1095, annual_bonus=2_400_000)
        self.assertEqual(result["three_month_total"], 11_100_000)
        self.assertAlmostEqual(result["daily_average_wage"], 120_652.17, places=2)
        self.assertEqual(round(result["severance_pay"]), 10_858_696)


class TestVat(unittest.TestCase):
    def test_from_supply(self):
        # 공급가액 100만 원 -> 부가세 10만 원, 합계 110만 원
        r = vat.vat_from_supply(1_000_000)
        self.assertEqual((r["vat"], r["total"]), (100_000, 1_100_000))

    def test_unsplit(self):
        # 합계 100만 원 역산 -> 공급가액 909,091원, 부가세 90,909원 (가이드 예시)
        r = vat.supply_from_total(1_000_000)
        self.assertEqual((r["supply"], r["vat"]), (909_091, 90_909))


class TestFreelancer(unittest.TestCase):
    def test_withholding_example(self):
        # 세전 100만 원 -> 소득세 30,000원, 지방소득세 3,000원, 실수령 967,000원
        r = freelancer.withholding(1_000_000)
        self.assertEqual((r["income_tax"], r["local_tax"], r["net"]), (30_000, 3_000, 967_000))

    def test_gross_up_example(self):
        # 세후 100만 원 수령 시 청구액 1,034,126원 (가이드 예시)
        self.assertEqual(freelancer.gross_up(1_000_000), 1_034_126)


class TestJeonse(unittest.TestCase):
    def test_cap(self):
        self.assertEqual(jeonse.conversion_cap(3.25), 5.25)
        self.assertEqual(jeonse.conversion_cap(9.5), 10.0)

    def test_jeonse_to_monthly(self):
        # 전세 3억, 월세보증금 1억, 전환율 5.25% -> 월세 875,000원
        pay = jeonse.jeonse_to_monthly(300_000_000, 100_000_000, 5.25)
        self.assertEqual(pay, 875_000)

    def test_roundtrip(self):
        monthly = jeonse.jeonse_to_monthly(300_000_000, 100_000_000, 5.25)
        equiv = jeonse.monthly_to_jeonse_equivalent(100_000_000, monthly, 5.25)
        self.assertAlmostEqual(equiv, 300_000_000, places=2)
        self.assertAlmostEqual(jeonse.implied_rate_pct(300_000_000, 100_000_000, monthly), 5.25)


class TestBrokerage(unittest.TestCase):
    def test_converted_deposit_under_50m_uses_70(self):
        # 보증금 1,000만 + 월세 35만: x100 환산이 4,500만 원이라 x70 적용 -> 3,450만 원 (가이드 예시)
        self.assertEqual(brokerage.converted_deposit(10_000_000, 350_000), 34_500_000)

    def test_converted_deposit_over_50m_uses_100(self):
        self.assertEqual(brokerage.converted_deposit(10_000_000, 500_000), 60_000_000)

    def test_fee_cap_and_floor(self):
        self.assertEqual(brokerage.brokerage_fee(500_000_000, 0.004), 2_000_000)
        self.assertEqual(brokerage.brokerage_fee(500_000_000, 0.009, cap=3_000_000), 3_000_000)


class TestPyeong(unittest.TestCase):
    def test_m2_to_pyeong(self):
        # 84.9㎡ = 25.68평 (페이지 예시)
        self.assertAlmostEqual(pyeong.m2_to_pyeong(84.9), 25.68225, places=4)
        self.assertEqual(round(pyeong.m2_to_pyeong(84.9), 2), 25.68)

    def test_roundtrip(self):
        self.assertAlmostEqual(pyeong.pyeong_to_m2(pyeong.m2_to_pyeong(59.9)), 59.9)


class TestBmi(unittest.TestCase):
    def test_example(self):
        # 170cm, 65kg -> BMI 22.49, 정상 (가이드 예시)
        value = bmi.bmi(170, 65)
        self.assertAlmostEqual(value, 22.49, places=2)
        self.assertEqual(bmi.category(value), "정상")

    def test_normal_range(self):
        lo, hi = bmi.normal_weight_range(170)
        self.assertAlmostEqual(lo, 53.5, places=1)
        self.assertAlmostEqual(hi, 66.2, places=1)


if __name__ == "__main__":
    unittest.main()
