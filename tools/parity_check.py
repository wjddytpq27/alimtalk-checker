"""파이썬 엔진과 웹(자바스크립트) 엔진의 판정이 같은지 대조한다.

같은 입력을 두 엔진에 넣고 판정·건수·항목 제목·수정본·템플릿 상태를 비교한다.
실행: LD_LIBRARY_PATH=/workspace/.local/chromedeps python3 tools/parity_check.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from checker.engine import check as py_check  # noqa: E402
from checker.samples import SAMPLE_AD, SAMPLE_LINK, SAMPLE_PASS, SAMPLE_VARS  # noqa: E402

OUT = ROOT / "qa"


def cases() -> list[dict]:
    items: list[dict] = []
    for sample in (SAMPLE_AD, SAMPLE_VARS, SAMPLE_LINK, SAMPLE_PASS):
        items.append({"name": "sample:" + sample["id"], "body": sample["body"], "buttons": sample["buttons"], "type": "BA", "extra": ""})

    plain = [
        ("empty", "", [], "BA", ""),
        ("order_shipped", "#{이름}님, 주문하신 상품이 오늘 출고되었습니다.\n주문번호: 2026-1130-00417", [], "BA", ""),
        ("reservation", "#{이름}님, 11월 30일 오후 3시 상담 예약이 확정되었습니다.\n장소: 서울시 강남구\n예약번호: #{예약번호}", [], "BA", ""),
        ("coupon_issue", "#{이름}님, 쿠폰이 발급되었습니다. 사용기간은 11월 30일까지입니다.", [], "BA", ""),
        ("payment_discount", "#{이름}님, 12,900원이 결제되었습니다. 할인이 적용된 금액입니다.", [], "BA", ""),
        ("vars_40", "#{이름}님 안내\n" + "\n".join(f"항목{i}: #{{값{i}}}" for i in range(1, 40)), [], "BA", ""),
        ("vars_41", "".join(f"#{{값{i}}}" for i in range(1, 42)), [], "BA", ""),
        ("vars_only", "#{이름}#{주문번호}", [], "BA", ""),
        ("vars_consecutive", "#{이름}#{주문번호}님 안내", [], "BA", ""),
        ("vars_empty", "#{이름}님 주문 #{ } 안내", [], "BA", ""),
        ("vars_no_close", "#{이름 님 주문 안내", [], "BA", ""),
        ("vars_no_hash", "{이름}님 주문 안내", [], "BA", ""),
        ("vars_space", "#{ 이름 }님 주문 안내", [], "BA", ""),
        ("vars_long_name", "#{" + "가" * 21 + "}님 주문 안내", [], "BA", ""),
        ("vars_special", "#{주문-번호} 안내", [], "BA", ""),
        ("vars_double_close", "#{이름}}님 주문 안내", [], "BA", ""),
        ("vars_hash_space", "# {이름}님 주문 안내", [], "BA", ""),
        ("length_1000", ("주문 안내 " * 200).strip(), [], "BA", ""),
        ("length_950", ("주문 안내 " * 120).strip()[:950], [], "BA", ""),
        ("emoji_three", "#{이름}님 😀😀😀 주문 안내", [], "BA", ""),
        ("emoji_one", "#{이름}님 😀 주문 안내", [], "BA", ""),
        ("punct", "#{이름}님 주문이 완료되었습니다!!!", [], "BA", ""),
        ("repeat_char", "#{이름}님 주문 완료~~~~~~~~", [], "BA", ""),
        ("deco", "#{이름}님 ★★★ 주문 안내", [], "BA", ""),
        ("blank_lines", "#{이름}님 주문 안내\n\n\n출고되었습니다.", [], "BA", ""),
        ("long_line", "#{이름}님 " + "주문 안내 " * 20, [], "BA", ""),
        ("purpose_missing", "겨울 신상 라인업을 소개합니다.", [], "BA", ""),
        ("context_only_notice", "#{이름}님, 안내드립니다.", [], "BA", ""),
        ("context_no_recipient", "배송이 하루 지연되고 있습니다. 양해 부탁드립니다.", [], "BA", ""),
        ("context_reference", "주문번호 2026-1130-00417 건이 오늘 출고되었습니다.", [], "BA", ""),
        ("circumvent_vip", "#{이름}님, VIP 전용 깜짝 혜택을 준비했습니다. 주문번호 #{주문번호}", [], "BA", ""),
        ("circumvent_more", "#{이름}님, 주문번호 #{주문번호} 배송이 시작되었습니다. 더 알아보기", [], "BA", ""),
        ("plain_notice", "#{이름}님, 주문번호 #{주문번호} 배송이 시작되었습니다. 자세한 내용은 아래에서 확인하실 수 있습니다.", [], "BA", ""),
        ("ad_label", "(광고) #{이름}님, 이번 주 배송 일정을 안내합니다.", [], "BA", ""),
        ("app_channel", "#{이름}님, 앱 설치하고 채널 추가하면 소식을 먼저 받습니다.", [], "BA", ""),
        ("purchase", "#{이름}님, 지금 구매하시면 오늘 출고됩니다.", [], "BA", ""),
        ("price_hype", "#{이름}님, 최저가 특가로 모십니다.", [], "BA", ""),
        ("superlative", "#{이름}님, 업계 1위 보장 서비스입니다.", [], "BA", ""),
        ("freebie", "#{이름}님, 주문하시면 사은품 증정합니다.", [], "BA", ""),
    ]
    for name, body, buttons, tpl, extra in plain:
        items.append({"name": name, "body": body, "buttons": buttons, "type": tpl, "extra": extra})

    link_cases = [
        ("link_missing_scheme", "#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "example.com/o/1"}]),
        ("link_http", "#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "http://example.com/o/1"}]),
        ("link_domain_var", "#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "https://#{도메인}.com/o"}]),
        ("link_mid_var", "#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "https://example.com/o/#{주문번호}/detail"}]),
        ("link_end_var", "#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "https://example.com/o/#{주문번호}"}]),
        ("link_localhost", "#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "https://localhost:3000/o"}]),
        ("link_no_url", "#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": ""}]),
        ("link_space", "#{이름}님 주문 안내", [{"type": "WL", "name": "주문 조회", "link": "https://example.com/a b"}]),
        ("link_al_error", "#{이름}님 주문 안내", [{"type": "AL", "name": "앱으로 보기", "link": "myapp://order"}]),
        ("link_unknown_type", "#{이름}님 주문 안내", [{"type": "XX", "name": "조회", "link": "https://example.com"}]),
        ("buttons_six", "#{이름}님 주문 안내", [{"type": "WL", "name": f"조회{i}", "link": f"https://example.com/{i}"} for i in range(6)]),
        ("button_long", "#{이름}님 주문 안내", [{"type": "WL", "name": "주문상세페이지로바로이동하세요", "link": "https://example.com"}]),
        ("button_dup", "#{이름}님 주문 안내", [{"type": "WL", "name": "조회", "link": "https://example.com"}, {"type": "WL", "name": "조회", "link": "https://example.com/2"}]),
        ("button_blank", "#{이름}님 주문 안내", [{"type": "WL", "name": "", "link": "https://example.com"}]),
        ("button_promo_block", "#{이름}님, 주문번호 #{주문번호} 건이 오늘 출고되었습니다.", [{"type": "WL", "name": "특가 보러가기", "link": "https://example.com/a"}]),
        ("button_promo_warn", "#{이름}님, 주문번호 #{주문번호} 건이 오늘 출고되었습니다.", [{"type": "WL", "name": "쿠폰 안내", "link": "https://example.com/a"}]),
        ("button_plain", "#{이름}님, 주문번호 #{주문번호} 건이 오늘 출고되었습니다.", [{"type": "WL", "name": "배송 조회", "link": "https://example.com/a"}]),
    ]
    for name, body, buttons in link_cases:
        items.append({"name": name, "body": body, "buttons": buttons, "type": "BA", "extra": ""})

    tpl_body = "#{이름}님, 주문번호 #{주문번호} 건이 오늘 출고되었습니다."
    template_cases = [
        ("tpl_ba_extra", tpl_body, [], "BA", "가끔 쓰는 안내"),
        ("tpl_ex_empty", tpl_body, [], "EX", ""),
        ("tpl_ex_ok", tpl_body, [], "EX", "■ 이용안내\n- 운영시간: 평일 09:00~18:00"),
        ("tpl_ex_long", tpl_body, [], "EX", "안" * 501),
        ("tpl_ex_var", tpl_body, [], "EX", "예약번호 #{예약번호}"),
        ("tpl_ad_no_ac", tpl_body, [{"type": "DS", "name": "배송 조회", "link": ""}], "AD", ""),
        ("tpl_ad_ok", tpl_body, [{"type": "AC", "name": "채널 추가", "link": ""}], "AD", ""),
        ("tpl_ad_two_ac", tpl_body, [{"type": "AC", "name": "채널 추가", "link": ""}, {"type": "AC", "name": "채널추가", "link": ""}], "AD", ""),
        ("tpl_mi_ok", tpl_body, [{"type": "AC", "name": "채널 추가", "link": ""}], "MI", "■ 이용안내\n- 고객센터 1588-1234"),
        ("tpl_mi_empty", tpl_body, [{"type": "AC", "name": "채널 추가", "link": ""}], "MI", ""),
        ("tpl_alias_label", tpl_body, [{"type": "AC", "name": "채널 추가", "link": ""}], "복합형", "안내"),
    ]
    for name, body, buttons, tpl, extra in template_cases:
        items.append({"name": name, "body": body, "buttons": buttons, "type": tpl, "extra": extra})
    return items


JS_RUNNER = """
window.__results = window.__cases.map(function (c) {
  return window.AlimtalkEngine.check(c.body, c.buttons, c.type, c.extra);
});
window.__results.length;
"""


def main() -> int:
    OUT.mkdir(exist_ok=True)
    corpus = cases()
    expected = [py_check(c["body"], c["buttons"], c["type"], c["extra"]) for c in corpus]

    env = dict(os.environ)
    env.setdefault("LD_LIBRARY_PATH", "/workspace/.local/chromedeps")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, env=env)
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.set_content("<!doctype html><html><body></body></html>")
        page.add_script_tag(path=str(ROOT / "docs" / "lexicon.js"))
        page.add_script_tag(path=str(ROOT / "docs" / "engine.js"))
        page.evaluate("window.__cases = " + json.dumps(corpus, ensure_ascii=False))
        page.evaluate("window.__results = window.__cases.map(function (c) {"
                      "return window.AlimtalkEngine.check(c.body, c.buttons, c.type, c.extra); });")
        actual = page.evaluate("window.__results")
        engine_ok = page.evaluate("typeof window.AlimtalkEngine.check === 'function'")
        browser.close()

    def summary(r):
        return {
            "level": r["verdict"]["level"],
            "blocks": r["verdict"]["block_count"],
            "warns": r["verdict"]["warn_count"],
            "notes": r["verdict"]["note_count"],
            "findings": sorted(f["severity"] + "|" + f["check"] + "|" + f["title"] for f in r["findings"]),
            "checks": [c["id"] + ":" + c["status"] for c in r["checks"]],
            "template": [row["status"] for row in r["template"]["rows"]],
            "rewrite": (r["rewrite"] or {}).get("text"),
            "stats": [r["stats"]["chars"], r["stats"]["lines"], r["stats"]["unique_variables"], r["stats"]["buttons"]],
        }

    diffs = []
    for case, exp, act in zip(corpus, expected, actual):
        e, a = summary(exp), summary(act)
        for key in e:
            if e[key] != a[key]:
                diffs.append({"case": case["name"], "field": key, "python": e[key], "js": a[key]})

    report = {
        "engine_loaded": engine_ok,
        "page_errors": errors,
        "cases": len(corpus),
        "diffs": diffs,
        "match": not diffs and engine_ok and not errors,
    }
    (OUT / "parity-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"engine_loaded": engine_ok, "cases": len(corpus), "diff_count": len(diffs), "page_errors": errors}, ensure_ascii=False))
    for d in diffs[:20]:
        print("-", d["case"], d["field"], "\n  py:", d["python"], "\n  js:", d["js"])
    return 0 if report["match"] else 1


if __name__ == "__main__":
    sys.exit(main())
