"""룰 엔진 단위 테스트.

실행: python3 -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from checker.engine import check  # noqa: E402
from checker.samples import SAMPLE_AD, SAMPLE_LINK, SAMPLE_PASS, SAMPLE_VARS  # noqa: E402


def ids(result):
    return {f["check"] for f in result["findings"]}


def sev_for(result, check_id):
    return {f["severity"] for f in result["findings"] if f["check"] == check_id}


def titles(result):
    return [f["title"] for f in result["findings"]]


class RejectCases(unittest.TestCase):
    """반려 문구 7건 — 차단 판정이 나와야 한다."""

    def test_ad_sample_is_blocked(self):
        r = check(SAMPLE_AD["body"], SAMPLE_AD["buttons"])
        self.assertEqual(r["verdict"]["level"], "block")
        self.assertIn("ad_copy", ids(r))
        self.assertIn("promo_urge", ids(r))
        self.assertIn("links", ids(r))
        self.assertGreaterEqual(r["verdict"]["block_count"], 3)

    def test_var_sample_is_blocked(self):
        r = check(SAMPLE_VARS["body"], SAMPLE_VARS["buttons"])
        self.assertEqual(r["verdict"]["level"], "block")
        self.assertIn("block", sev_for(r, "variables"))
        self.assertIn("block", sev_for(r, "var_format"))
        self.assertGreaterEqual(r["stats"]["unique_variables"], 41)

    def test_link_sample_is_blocked(self):
        r = check(SAMPLE_LINK["body"], SAMPLE_LINK["buttons"])
        self.assertEqual(r["verdict"]["level"], "block")
        self.assertIn("buttons", ids(r))
        self.assertIn("links", ids(r))

    def test_body_over_1000_chars(self):
        body = ("주문 안내 " * 200).strip()
        self.assertGreater(len(body), 1000)
        r = check(body)
        self.assertEqual(r["verdict"]["level"], "block")
        self.assertIn("length", ids(r))
        self.assertIn("본문 1,000자 초과", titles(r))

    def test_app_install_and_channel(self):
        body = "#{이름}님, 앱 설치하고 채널 추가하면 소식을 먼저 받습니다."
        r = check(body)
        self.assertEqual(r["verdict"]["level"], "block")
        self.assertIn("app_channel", ids(r))

    def test_ad_label_is_blocked(self):
        body = "(광고) #{이름}님, 이번 주 배송 일정을 안내합니다."
        r = check(body)
        self.assertEqual(r["verdict"]["level"], "block")
        self.assertIn("ad_copy", ids(r))

    def test_purchase_urge_only(self):
        body = "#{이름}님, 지금 구매하시면 오늘 출고됩니다."
        r = check(body)
        self.assertEqual(r["verdict"]["level"], "block")
        self.assertIn("promo_urge", ids(r))


class PassCases(unittest.TestCase):
    """정보성 문구 5건 — 차단·경고 없이 통과해야 한다."""

    def assert_clean(self, r):
        self.assertNotEqual(r["verdict"]["level"], "block", titles(r))
        self.assertNotEqual(r["verdict"]["level"], "warn", titles(r))
        self.assertEqual(r["verdict"]["block_count"], 0)
        self.assertEqual(r["verdict"]["warn_count"], 0)

    def test_order_shipped(self):
        r = check(SAMPLE_PASS["body"], SAMPLE_PASS["buttons"])
        self.assert_clean(r)
        self.assertEqual(r["verdict"]["label"], "통과 가능")

    def test_reservation_confirmed(self):
        body = (
            "#{이름}님, 11월 30일 오후 3시 상담 예약이 확정되었습니다.\n"
            "장소: 서울시 강남구 테헤란로 12\n"
            "예약번호: #{예약번호}"
        )
        self.assert_clean(check(body, [{"type": "WL", "name": "예약 확인", "link": "https://example.com/r/123"}]))

    def test_coupon_issue_is_information(self):
        body = "#{이름}님, 쿠폰이 발급되었습니다. 사용기간은 11월 30일까지입니다."
        r = check(body)
        self.assertEqual(r["verdict"]["level"], "pass")
        self.assertIn("ad_copy", ids(r))
        self.assertIn("note", sev_for(r, "ad_copy"))

    def test_payment_receipt_with_discount(self):
        body = "#{이름}님, 12,900원이 결제되었습니다. 할인이 적용된 금액입니다."
        r = check(body)
        self.assertEqual(r["verdict"]["level"], "pass")
        self.assertIn("note", sev_for(r, "ad_copy"))

    def test_delivery_started(self):
        body = "#{이름}님, 주문하신 상품이 오늘 출고되었습니다.\n운송장 번호는 #{운송장번호}입니다."
        r = check(body, [{"type": "DS", "name": "배송 조회", "link": ""}])
        self.assert_clean(r)
        self.assertEqual(r["checks"][-1]["status"], "pass")


class VariableRules(unittest.TestCase):
    def test_40_variables_allowed(self):
        body = "#{이름}님 안내\n" + "\n".join(f"항목{i}: #{{값{i}}}" for i in range(1, 40))
        r = check(body)
        self.assertNotIn("변수 40개 초과", titles(r))
        self.assertEqual(r["stats"]["unique_variables"], 40)

    def test_41_variables_blocked(self):
        body = "".join(f"#{{값{i}}}" for i in range(1, 42))
        r = check(body)
        self.assertIn("변수 40개 초과", titles(r))

    def test_body_only_variables(self):
        r = check("#{이름}#{주문번호}")
        self.assertIn("본문 전체가 변수", titles(r))
        self.assertEqual(r["verdict"]["level"], "block")

    def test_consecutive_variables_warn(self):
        r = check("#{이름}#{주문번호}님 안내")
        self.assertIn("변수 연속 배치", titles(r))

    def test_empty_variable_blocked(self):
        r = check("#{이름}님 주문 #{ } 안내")
        self.assertIn("빈 변수", titles(r))

    def test_missing_closing_brace(self):
        r = check("#{이름 님 주문 안내")
        self.assertIn("변수 괄호 누락", titles(r))

    def test_missing_hash(self):
        r = check("{이름}님 주문 안내")
        self.assertIn("변수 앞 # 누락", titles(r))

    def test_whitespace_in_variable(self):
        r = check("#{ 이름 }님 주문 안내")
        self.assertIn("변수명 공백", titles(r))
        self.assertEqual(r["variables"][0], "이름")


class LinkRules(unittest.TestCase):
    def test_missing_scheme_blocked(self):
        r = check("#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "example.com/o/1"}])
        self.assertIn("URL에 http·https 누락", titles(r))

    def test_http_warned(self):
        r = check("#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "http://example.com/o/1"}])
        self.assertIn("http 링크", titles(r))
        self.assertEqual(r["verdict"]["level"], "warn")

    def test_domain_variable_blocked(self):
        r = check("#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "https://#{도메인}.com/o"}])
        self.assertIn("도메인에 변수 사용", titles(r))

    def test_variable_mid_path_warned(self):
        r = check("#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "https://example.com/o/#{주문번호}/detail"}])
        self.assertIn("링크 안 변수 위치", titles(r))

    def test_variable_at_end_ok(self):
        r = check("#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "https://example.com/o/#{주문번호}"}])
        self.assertNotIn("링크 안 변수 위치", titles(r))
        self.assertNotIn("도메인에 변수 사용", titles(r))

    def test_localhost_warned(self):
        r = check("#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "https://localhost:3000/o"}])
        self.assertIn("접속할 수 없는 주소", titles(r))


class ButtonRules(unittest.TestCase):
    def test_six_buttons_blocked(self):
        buttons = [{"type": "WL", "name": f"조회{i}", "link": f"https://example.com/{i}"} for i in range(6)]
        r = check("#{이름}님 주문 안내", buttons)
        self.assertIn("버튼 5개 초과", titles(r))

    def test_long_button_name_warned(self):
        r = check("#{이름}님 주문 안내", [{"type": "WL", "name": "주문상세페이지로바로이동하세요", "link": "https://example.com"}])
        self.assertIn("버튼 이름 14자 초과", titles(r))

    def test_unknown_type_warned(self):
        r = check("#{이름}님 주문 안내", [{"type": "XX", "name": "조회", "link": "https://example.com"}])
        self.assertIn("지원하지 않는 버튼 타입", titles(r))


class FormatRules(unittest.TestCase):
    def test_emoji_three_warned(self):
        r = check("#{이름}님 😀😀😀 주문 안내")
        self.assertIn("이모지 과다", titles(r))

    def test_single_emoji_note(self):
        r = check("#{이름}님 😀 주문 안내")
        self.assertIn("이모지 사용", titles(r))
        self.assertEqual(r["verdict"]["level"], "pass")

    def test_repeated_punctuation(self):
        r = check("#{이름}님 주문이 완료되었습니다!!!")
        self.assertIn("반복 문장부호", titles(r))

    def test_blank_lines(self):
        r = check("#{이름}님 주문 안내\n\n\n출고되었습니다.")
        self.assertIn("빈 줄 반복", titles(r))

    def test_purpose_missing(self):
        r = check("겨울 신상 라인업을 소개합니다.")
        self.assertIn("정보성 목적이 드러나지 않음", titles(r))


class Rewrite(unittest.TestCase):
    def test_rewrite_removes_promo_lines(self):
        r = check(SAMPLE_AD["body"], SAMPLE_AD["buttons"])
        self.assertIsNotNone(r["rewrite"])
        draft = r["rewrite"]["text"]
        self.assertNotIn("지금 구매", draft)
        self.assertNotIn("서두르세요", draft)
        self.assertNotIn("사은품", draft)

    def test_rewrite_fixes_variables(self):
        r = check("#{이름 }님 안내")
        self.assertIn("#{이름}", r["rewrite"]["text"])

    def test_no_rewrite_for_empty(self):
        r = check("")
        self.assertIsNone(r["rewrite"])
        self.assertEqual(r["verdict"]["label"], "통과 가능")

    def test_spans_valid(self):
        for sample in (SAMPLE_AD, SAMPLE_VARS, SAMPLE_LINK, SAMPLE_PASS):
            body = sample["body"]
            r = check(body, sample["buttons"])
            for f in r["findings"]:
                if f["span"]:
                    start, end = f["span"]
                    self.assertGreaterEqual(start, 0)
                    self.assertLessEqual(end, len(body))
                    self.assertLessEqual(start, end)


class Stats(unittest.TestCase):
    def test_stats_shape(self):
        r = check(SAMPLE_PASS["body"], SAMPLE_PASS["buttons"])
        self.assertEqual(r["stats"]["buttons"], 1)
        self.assertEqual(len(r["checks"]), 12)
        self.assertEqual(len(r["variables"]), 3)
        self.assertEqual(r["stats"]["char_limit"], 1000)
        self.assertIn("보장하지 않습니다", r["disclaimer"])

    def test_empty_body(self):
        r = check("")
        self.assertEqual(r["verdict"]["level"], "pass")
        self.assertEqual(r["stats"]["chars"], 0)


if __name__ == "__main__":
    unittest.main()
