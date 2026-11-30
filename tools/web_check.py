"""웹(정적) 화면을 실제 브라우저로 열어 흐름과 레이아웃을 확인하고 스크린샷을 남긴다.

대상은 두 가지다.
- 로컬: docs/ 디렉터리를 임시 서버로 띄워 확인
- 배포: --url https://... 로 공개 주소 확인

실행:
  LD_LIBRARY_PATH=/workspace/.local/chromedeps python3 tools/web_check.py
  LD_LIBRARY_PATH=/workspace/.local/chromedeps python3 tools/web_check.py --url https://wjddytpq27.github.io/alimtalk-checker/
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import socket
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "docs"
SHOTS = ROOT / "screenshots"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def serve_web(directory: Path = WEB) -> tuple[ThreadingHTTPServer, int]:
    port = free_port()
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, port


def wait_text(page, selector: str, expected: str, timeout: float = 8.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if page.inner_text(selector).strip() == expected:
                return
        except Exception:
            pass
        time.sleep(0.15)
    raise RuntimeError(f"{selector} did not become {expected!r}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="")
    parser.add_argument("--tag", default="")
    parser.add_argument("--mobile-only", action="store_true")
    parser.add_argument("--dir", default="", help="서빙할 디렉터리 (기본: docs/)")
    parser.add_argument("--mount", default="", help="하위 경로로 서빙할 때 (예: alimtalk-checker)")
    args = parser.parse_args()

    SHOTS.mkdir(exist_ok=True)
    tag = args.tag or ("live" if args.url else "local")
    env = dict(os.environ)
    env.setdefault("LD_LIBRARY_PATH", "/workspace/.local/chromedeps")

    server = None
    if args.url:
        base = args.url.rstrip("/") + "/"
    else:
        serve_dir = Path(args.dir) if args.dir else WEB
        server, port = serve_web(serve_dir)
        mount = args.mount.strip("/")
        base = f"http://127.0.0.1:{port}/" + (mount + "/" if mount else "")

    report: dict = {"base": base, "tag": tag, "steps": [], "console": [], "errors": [], "failed_requests": []}
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, env=env)

            def hook(page):
                page.on("console", lambda msg: report["console"].append({"type": msg.type, "text": msg.text}) if msg.type in ("error", "warning") else None)
                page.on("pageerror", lambda exc: report["errors"].append(str(exc)))
                page.on("requestfailed", lambda req: report["failed_requests"].append({"url": req.url, "failure": req.failure}))
                page.on("response", lambda res: report["failed_requests"].append({"url": res.url, "status": res.status}) if res.status >= 400 else None)

            # ------------------------------------------------------- 데스크톱
            if not args.mobile_only:
                desktop = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=2, locale="ko-KR")
                page = desktop.new_page()
                hook(page)
                page.goto(base, wait_until="networkidle")
                page.wait_for_selector("[data-sample]")
                report["steps"].append({
                    "step": "load",
                    "title": page.title(),
                    "font": page.evaluate("document.fonts.check('16px Pretendard')"),
                    "h1": page.inner_text("h1"),
                })
                page.screenshot(path=str(SHOTS / f"{tag}-desktop-01-landing.png"))
                page.screenshot(path=str(SHOTS / f"{tag}-desktop-02-landing-full.png"), full_page=True)

                # 샘플: 광고성
                page.click('[data-sample="ad"]')
                page.wait_for_selector("#result:not([hidden])")
                wait_text(page, "#verdict-label", "반려 유력")
                time.sleep(0.4)
                report["steps"].append({
                    "step": "sample_ad",
                    "verdict": page.inner_text("#verdict-label"),
                    "counts": page.inner_text("#verdict-counts"),
                    "findings": page.locator("#findings .finding").count(),
                    "checks": page.locator("#check-rows tr").count(),
                    "template_rows": page.locator(".template-row").count(),
                })
                page.screenshot(path=str(SHOTS / f"{tag}-desktop-03-result-ad.png"))
                page.locator("#result").screenshot(path=str(SHOTS / f"{tag}-desktop-04-result-panel.png"))

                # 통과 예시
                page.click('[data-sample="pass"]')
                wait_text(page, "#verdict-label", "통과 가능")
                report["steps"].append({"step": "sample_pass", "verdict": page.inner_text("#verdict-label")})
                page.screenshot(path=str(SHOTS / f"{tag}-desktop-05-result-pass.png"))

                # 유형 전환: 채널추가형
                page.click('[data-type="AD"]')
                time.sleep(0.4)
                report["steps"].append({
                    "step": "type_ad",
                    "verdict": page.inner_text("#verdict-label"),
                    "type_desc": page.inner_text("#type-desc"),
                    "template": page.inner_text("#template-rows").replace("\n", " | "),
                })
                page.screenshot(path=str(SHOTS / f"{tag}-desktop-06-type-channel.png"))

                # 버튼 이름 광고성
                page.click("#reset")
                page.click('[data-type="BA"]')
                page.fill("#body", "#{이름}님, 주문번호 #{주문번호} 건이 오늘 출고되었습니다.")
                page.click("#add-button")
                page.fill(".button-row .btn-name", "특가 보러가기")
                page.fill(".button-row .btn-link", "https://example.com/sale")
                page.click("#check")
                wait_text(page, "#verdict-label", "반려 유력")
                titles = page.locator("#findings .finding-title").all_inner_texts()
                report["steps"].append({"step": "button_promo", "verdict": page.inner_text("#verdict-label"), "titles": titles})
                page.screenshot(path=str(SHOTS / f"{tag}-desktop-07-button-promo.png"))

                # AI 패널 상태
                report["steps"].append({
                    "step": "ai_panel",
                    "state": page.inner_text("#ai-state"),
                    "note": page.inner_text("#ai-note"),
                    "disabled": page.locator("#ai-run").is_disabled(),
                })
                page.locator("#ai-panel").screenshot(path=str(SHOTS / f"{tag}-desktop-08-ai-panel.png"))
                desktop.close()

            # --------------------------------------------------------- 모바일
            mobile = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True, locale="ko-KR")
            mpage = mobile.new_page()
            hook(mpage)
            mpage.goto(base, wait_until="networkidle")
            mpage.wait_for_selector("[data-sample]")
            mpage.screenshot(path=str(SHOTS / f"{tag}-mobile-01-landing.png"))
            mpage.click('[data-sample="ad"]')
            mpage.wait_for_selector("#result:not([hidden])")
            wait_text(mpage, "#verdict-label", "반려 유력")
            time.sleep(0.4)
            overflow = mpage.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            report["steps"].append({"step": "mobile_result", "verdict": mpage.inner_text("#verdict-label"), "overflow_px": overflow})
            mpage.screenshot(path=str(SHOTS / f"{tag}-mobile-02-result-top.png"))
            mpage.mouse.wheel(0, 1200)
            time.sleep(0.3)
            mpage.screenshot(path=str(SHOTS / f"{tag}-mobile-03-findings.png"))
            mpage.goto(base + "#rules", wait_until="networkidle")
            time.sleep(0.3)
            mpage.screenshot(path=str(SHOTS / f"{tag}-mobile-04-rules.png"))
            mpage.goto(base + "#faq", wait_until="networkidle")
            time.sleep(0.3)
            mpage.screenshot(path=str(SHOTS / f"{tag}-mobile-05-faq.png"))
            mobile.close()
            browser.close()
    finally:
        if server:
            server.shutdown()
            server.server_close()

    (SHOTS / f"qa-web-{tag}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "base": report["base"],
        "steps": report["steps"],
        "errors": report["errors"],
        "console": report["console"][:5],
        "failed_requests": report["failed_requests"][:10],
    }, ensure_ascii=False, indent=2))
    bad = report["errors"] or [r for r in report["failed_requests"] if r.get("status", 0) >= 400] or report["console"]
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
