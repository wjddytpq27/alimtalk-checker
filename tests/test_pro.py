"""프로급 보강 규칙 테스트 — 버튼명 광고성, 템플릿 유형, 우회 광고, 발송 맥락."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from checker.engine import check, normalize_template_type  # noqa: E402


def sev(result, title):
    return {f["severity"] for f in result["findings"] if f["title"] == title}


def has(result, title):
    return any(f["title"] == title for f in result["findings"])


BODY_OK = "#{이름}님, 주문번호 #{주문번호} 건이 오늘 출고되었습니다."


class ButtonCopy(unittest.TestCase):
    def test_promo_button_blocked(self):
        r = check(BODY_OK, [{"type": "WL", "name": "특가 보러가기", "link": "https://example.com/a"}])
        self.assertEqual(r["verdict"]["level"], "block")
        self.assertIn("block", sev(r, "버튼 이름에 구매 유도"))

    def test_weak_promo_button_warned(self):
        r = check(BODY_OK, [{"type": "WL", "name": "쿠폰 안내", "link": "https://example.com/a"}])
        self.assertEqual(r["verdict"]["level"], "warn")
        self.assertIn("warn", sev(r, "버튼 이름에 광고성 표현"))

    def test_plain_button_passes(self):
        r = check(BODY_OK, [{"type": "WL", "name": "배송 조회", "link": "https://example.com/a"}])
        self.assertEqual(r["verdict"]["level"], "pass")

    def test_button_check_reported_under_buttons(self):
        r = check(BODY_OK, [{"type": "WL", "name": "구매하기", "link": "https://example.com/a"}])
        self.assertTrue(all(f["check"] == "buttons" for f in r["findings"]))


class TemplateType(unittest.TestCase):
    def test_normalize_aliases(self):
        self.assertEqual(normalize_template_type("기본형"), "BA")
        self.assertEqual(normalize_template_type("부가정보형"), "EX")
        self.assertEqual(normalize_template_type("mi"), "MI")
        self.assertEqual(normalize_template_type("모르는값"), "BA")

    def test_extra_type_requires_extra(self):
        r = check(BODY_OK, [], "EX", "")
        self.assertIn("warn", sev(r, "부가정보가 비어 있음"))
        self.assertEqual(r["template"]["type"], "EX")
        self.assertEqual([row["status"] for row in r["template"]["rows"]], ["pass", "fail", "na"])

    def test_extra_over_limit_blocked(self):
        r = check(BODY_OK, [], "EX", "안" * 501)
        self.assertIn("block", sev(r, "부가정보 500자 초과"))

    def test_extra_variable_blocked(self):
        r = check(BODY_OK, [], "EX", "예약번호 #{예약번호}")
        self.assertIn("block", sev(r, "부가정보에 변수 사용"))

    def test_channel_type_requires_ac(self):
        r = check(BODY_OK, [{"type": "DS", "name": "배송 조회", "link": ""}], "AD", "")
        self.assertIn("warn", sev(r, "채널 추가 버튼 없음"))
        self.assertEqual(r["template"]["rows"][2]["status"], "fail")

    def test_channel_type_with_ac_passes(self):
        r = check(BODY_OK, [{"type": "AC", "name": "채널 추가", "link": ""}], "AD", "")
        self.assertEqual(r["verdict"]["level"], "pass")

    def test_ac_in_basic_type_warned(self):
        r = check(BODY_OK, [{"type": "AC", "name": "채널 추가", "link": ""}], "BA", "")
        self.assertIn("warn", sev(r, "유형과 맞지 않는 채널 추가 버튼"))

    def test_composite_type(self):
        r = check(
            BODY_OK,
            [{"type": "AC", "name": "채널 추가", "link": ""}],
            "MI",
            "■ 이용안내\n- 운영시간: 평일 09:00~18:00",
        )
        self.assertEqual(r["verdict"]["level"], "pass")
        self.assertEqual([row["status"] for row in r["template"]["rows"]], ["pass", "pass", "pass"])

    def test_extra_in_basic_type_noted(self):
        r = check(BODY_OK, [], "BA", "가끔 쓰는 안내")
        self.assertIn("note", sev(r, "유형에 없는 부가정보"))
        self.assertEqual(r["verdict"]["level"], "pass")


class Circumvention(unittest.TestCase):
    def test_vip_and_surprise(self):
        body = "#{이름}님, VIP 전용 깜짝 혜택을 준비했습니다. 주문번호 #{주문번호}"
        r = check(body)
        self.assertEqual(r["verdict"]["level"], "warn")
        self.assertIn("ad_copy", {f["check"] for f in r["findings"]})

    def test_more_info_link(self):
        body = "#{이름}님, 주문번호 #{주문번호} 배송이 시작되었습니다. 더 알아보기"
        r = check(body)
        self.assertIn("warn", sev(r, "광고성 문구"))

    def test_plain_notice_unaffected(self):
        body = "#{이름}님, 주문번호 #{주문번호} 배송이 시작되었습니다. 자세한 내용은 아래에서 확인하실 수 있습니다."
        r = check(body)
        self.assertEqual(r["verdict"]["level"], "pass")


class Context(unittest.TestCase):
    def test_only_notice_word_warned(self):
        r = check("#{이름}님, 안내드립니다.")
        self.assertIn("warn", sev(r, "받는 이유가 드러나지 않음"))
        self.assertEqual(r["verdict"]["level"], "warn")

    def test_no_recipient_warned(self):
        r = check("배송이 하루 지연되고 있습니다. 양해 부탁드립니다.")
        self.assertIn("warn", sev(r, "받는 사람이 드러나지 않음"))

    def test_reference_number_ok(self):
        r = check("주문번호 2026-1130-00417 건이 오늘 출고되었습니다.")
        self.assertEqual(r["verdict"]["level"], "pass")

    def test_missing_time_noted(self):
        r = check("#{이름}님, 쿠폰이 발급되었습니다. 사용기간은 11월 30일까지입니다.")
        self.assertNotIn("note", sev(r, "발송 시점 표현이 없음"))
        r2 = check("#{이름}님, 쿠폰이 발급되었습니다.")
        self.assertIn("note", sev(r2, "발송 시점 표현이 없음"))


if __name__ == "__main__":
    unittest.main()
