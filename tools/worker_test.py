"""Worker(index.js)를 브라우저 자바스크립트 런타임에서 실제로 실행해 동작을 확인한다.

Gemini 호출은 가짜 응답으로 바꾸고, CORS·검증·호출 제한·정규화 로직을 확인한다.
브라우저 Request는 Origin 헤더를 막아 두므로, Worker가 읽는 필드만 가진 요청 객체를 만들어 넘긴다.
실행: LD_LIBRARY_PATH=/workspace/.local/chromedeps python3 tools/worker_test.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "worker" / "index.js").read_text(encoding="utf-8")

HARNESS = r"""
window.__run = async function (source) {
  const blob = new Blob([source], { type: "text/javascript" });
  const mod = await import(URL.createObjectURL(blob));
  const worker = mod.default;
  const env = {
    GEMINI_API_KEY: "test-key",
    ALLOWED_ORIGINS: "https://wjddytpq27.github.io",
    DAILY_LIMIT: "3",
    GEMINI_MODEL: "gemini-2.0-flash",
  };
  const PAGE = "https://wjddytpq27.github.io";

  function envelope(text) {
    return JSON.stringify({ candidates: [{ content: { parts: [{ text: text }] } }] });
  }
  const modelJson = JSON.stringify({
    context: {
      summary: "발송 근거가 약합니다.",
      risks: [{ title: "수신 근거", detail: "주문 번호가 본문에 없습니다.", severity: "high" }],
    },
    rewrites: [
      { label: "1안", text: "#{이름}님, 주문번호 #{주문번호} 건이 오늘 출고되었습니다.", why: "사실만 남겼습니다." },
      { label: "2안", text: "#{이름}님, 11월 30일 주문하신 상품이 출고되었습니다.", why: "날짜를 넣었습니다." },
      { label: "3안", text: "세 번째 안은 잘려야 합니다." },
    ],
  });
  const mock = { status: 200, text: envelope(modelJson) };
  window.__geminiCalls = [];
  window.fetch = async function (url, init) {
    window.__geminiCalls.push(String(url));
    return new Response(mock.text, { status: mock.status, headers: { "Content-Type": "application/json" } });
  };
  function setMock(status, text) { mock.status = status; mock.text = text; }

  function makeReq(path, method, body, origin, ip) {
    return {
      method: method,
      url: "https://worker.example" + path,
      headers: {
        get: function (name) {
          const key = String(name).toLowerCase();
          if (key === "origin") return origin || null;
          if (key === "cf-connecting-ip") return ip || null;
          if (key === "content-type") return body === undefined ? null : "application/json";
          return null;
        },
      },
      json: async function () {
        if (body === undefined) throw new SyntaxError("invalid");
        return JSON.parse(body);
      },
    };
  }

  async function call(path, method, body, origin, ip) {
    const res = await worker.fetch(makeReq(path, method, body, origin, ip), env);
    const text = await res.text();
    let parsed = null;
    try { parsed = JSON.parse(text); } catch (e) { parsed = null; }
    return {
      status: res.status,
      json: parsed,
      cors: res.headers.get("Access-Control-Allow-Origin"),
      methods: res.headers.get("Access-Control-Allow-Methods"),
      length: text.length,
    };
  }

  const out = {};
  out.preflight = await call("/check", "OPTIONS", undefined, PAGE, "1.1.1.1");
  out.health = await (async function () {
    const res = await worker.fetch(makeReq("/health", "GET", undefined, "", "1.1.1.1"), { ALLOWED_ORIGINS: "*" });
    return { status: res.status, json: await res.json() };
  })();
  out.no_key = await (async function () {
    const res = await worker.fetch(
      makeReq("/check", "POST", JSON.stringify({ body: "안내" }), PAGE, "1.1.1.1"),
      { ALLOWED_ORIGINS: PAGE }
    );
    return { status: res.status, json: await res.json() };
  })();
  out.bad_json = await call("/check", "POST", "{nope", PAGE, "1.1.1.1");
  out.empty = await call("/check", "POST", JSON.stringify({ body: "   " }), PAGE, "1.1.1.1");
  out.bad_origin = await call("/check", "POST", JSON.stringify({ body: "본문" }), "https://evil.example", "1.1.1.1");

  const okBody = JSON.stringify({
    body: "#{이름}님, 안내드립니다.",
    buttons: [{ type: "DS", name: "배송 조회", link: "" }],
    template_type: "BA",
    extra: "",
    findings: [{ severity: "warn", title: "받는 이유가 드러나지 않음", where: "본문 1줄" }],
  });
  out.ok1 = await call("/check", "POST", okBody, PAGE, "1.1.1.1");
  out.ok2 = await call("/check", "POST", okBody, PAGE, "1.1.1.1");
  out.ok3 = await call("/check", "POST", okBody, PAGE, "1.1.1.1");
  out.limit = await call("/check", "POST", okBody, PAGE, "1.1.1.1");
  out.other_ip = await call("/check", "POST", okBody, PAGE, "9.9.9.9");
  out.no_origin = await call("/check", "POST", okBody, "", "8.8.8.8");

  setMock(500, envelope("{}"));
  out.upstream = await call("/check", "POST", JSON.stringify({ body: "#{이름}님, 오늘 출고되었습니다.", buttons: [] }), PAGE, "2.2.2.2");
  setMock(200, envelope(modelJson));
  out.after_upstream = await call("/check", "POST", JSON.stringify({ body: "#{이름}님, 오늘 출고되었습니다.", buttons: [] }), PAGE, "2.2.2.2");

  setMock(200, envelope("```json\n" + JSON.stringify({ context: { summary: "확인", risks: [] }, rewrites: [{ text: "수정안" }] }) + "\n```"));
  const fresh = await import(URL.createObjectURL(new Blob([source], { type: "text/javascript" })));
  const res9 = await fresh.default.fetch(
    makeReq("/check", "POST", JSON.stringify({ body: "#{이름}님, 오늘 출고되었습니다.", buttons: [] }), PAGE, "3.3.3.3"),
    env
  );
  out.fenced = { status: res9.status, json: await res9.json() };

  out.gemini_calls = window.__geminiCalls.length;
  out.gemini_url = window.__geminiCalls[0] ? window.__geminiCalls[0].replace(/key=[^&]+/, "key=<redacted>") : "";
  return out;
};
"""


def main() -> int:
    env = dict(os.environ)
    env.setdefault("LD_LIBRARY_PATH", "/workspace/.local/chromedeps")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, env=env)
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.set_content("<!doctype html><html><body></body></html>")
        page.add_script_tag(content=HARNESS)
        result = page.evaluate("(src) => window.__run(src)", SOURCE)
        browser.close()

    r = result
    checks = []

    def check(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    check("preflight 204", r["preflight"]["status"] == 204, r["preflight"]["status"])
    check("CORS 허용 주소", r["preflight"]["cors"] == "https://wjddytpq27.github.io", r["preflight"]["cors"])
    check("CORS 메서드", "POST" in (r["preflight"]["methods"] or ""), r["preflight"]["methods"])
    check("health 정보", r["health"]["status"] == 200 and r["health"]["json"]["ok"] is True, r["health"]["json"])
    check("키 없음 503", r["no_key"]["status"] == 503 and r["no_key"]["json"]["error"] == "ai_not_configured", r["no_key"]["status"])
    check("잘못된 JSON 400", r["bad_json"]["status"] == 400 and r["bad_json"]["json"]["error"] == "invalid_json", r["bad_json"]["status"])
    check("빈 본문 400", r["empty"]["status"] == 400, r["empty"]["status"])
    check("허용 안 된 Origin 403", r["bad_origin"]["status"] == 403, r["bad_origin"]["status"])
    check("정상 200", r["ok1"]["status"] == 200 and r["ok1"]["json"]["ok"] is True, r["ok1"]["status"])
    check("2안만 반환", len(r["ok1"]["json"].get("rewrites", [])) == 2, len(r["ok1"]["json"].get("rewrites", [])))
    check("위험 1건", len(r["ok1"]["json"].get("context", {}).get("risks", [])) == 1, r["ok1"]["json"].get("context", {}).get("risks"))
    check("1회차 남은 2", r["ok1"]["json"].get("quota", {}).get("remaining") == 2, r["ok1"]["json"].get("quota"))
    check("3회차 남은 0", r["ok3"]["json"].get("quota", {}).get("remaining") == 0, r["ok3"]["json"].get("quota"))
    check("4회차 429", r["limit"]["status"] == 429 and r["limit"]["json"]["error"] == "quota_exceeded", r["limit"]["status"])
    check("다른 IP는 따로 센다", r["other_ip"]["status"] == 200, r["other_ip"]["status"])
    check("Origin 없음도 처리", r["no_origin"]["status"] == 200, r["no_origin"]["status"])
    check("Gemini 오류 502", r["upstream"]["status"] == 502, r["upstream"]["status"])
    check(
        "실패 호출은 횟수 미차감",
        r["after_upstream"]["status"] == 200 and r["after_upstream"]["json"]["quota"]["remaining"] == 2,
        r["after_upstream"].get("json", {}).get("quota"),
    )
    check("코드블록 응답 파싱", r["fenced"]["status"] == 200 and len(r["fenced"]["json"]["rewrites"]) == 1, r["fenced"]["status"])
    check("Gemini 주소에 키 노출 없음", "<redacted>" in r["gemini_url"] or not r["gemini_url"], r["gemini_url"][:90])

    ok = all(c["passed"] for c in checks) and not errors
    report = {"passed": ok, "checks": checks, "page_errors": errors, "raw": result}
    (ROOT / "qa").mkdir(exist_ok=True)
    (ROOT / "qa" / "worker-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for c in checks:
        print(("통과" if c["passed"] else "실패"), c["name"], "|", str(c["detail"])[:80])
    if errors:
        print("페이지 오류:", errors)
    print("종합:", "통과" if ok else "실패")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
