"""BMI(체질량지수) 계산식.

출처: https://gaonmoa.com/bmi (가이드: https://gaonmoa.com/guides/bmi)
- BMI = 체중(kg) / (신장(m))^2
- 정상체중 범위 = 18.5 * 신장(m)^2 ~ 22.9 * 신장(m)^2 (대한비만학회 성인 기준)
분류(성인): 저체중 < 18.5, 정상 18.5~22.9, 과체중(비만 전단계) 23~24.9,
비만 1단계 25~29.9, 비만 2단계 30~34.9, 고도비만(3단계) >= 35.
근육량·체지방률·허리둘레·연령에 따라 의학적 판정이 달라질 수 있다.
"""

def bmi(height_cm, weight_kg):
    height_m = height_cm / 100.0
    return weight_kg / (height_m * height_m)


def normal_weight_range(height_cm):
    height_m = height_cm / 100.0
    return (18.5 * height_m * height_m, 22.9 * height_m * height_m)


def category(bmi_value):
    if bmi_value < 18.5:
        return "저체중"
    if bmi_value < 23.0:
        return "정상"
    if bmi_value < 25.0:
        return "과체중"
    if bmi_value < 30.0:
        return "비만 1단계"
    if bmi_value < 35.0:
        return "비만 2단계"
    return "고도비만"
