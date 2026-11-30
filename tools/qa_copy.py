"""출시 전 카피·UI 자체 점검. saas-candidates.md §8-6 기준.

실행: python3 tools/qa_copy.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "docs/index.html").read_text(encoding="utf-8")
CSS = (ROOT / "docs/styles.css").read_text(encoding="utf-8")
JS = (ROOT / "docs/app.js").read_text(encoding="utf-8")

EMOJI_RE = re.compile(
    "[\U0001F000-\U0001F0FF\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]"
)
BANNED = ["혁신", "차세대", "압도적", "완벽", "무제한", "지금 바로 시작", "놓치면 후회", "스마트"]
HYPE_AI = ["AI 기반", "AI가 분석", "AI가 찾아", "인공지능", "AI-powered", "AI가 완성"]
TRANSLATIONESE = ["할 수 있습니다", "볼 수 있습니다", "를 통해", "에 대한", "되어집니다", "지금 바로 시작하세요"]


def visible_text(html: str) -> str:
    text = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text)


def main() -> int:
    text = visible_text(HTML)
    results = []

    emojis = EMOJI_RE.findall(text)
    results.append(("이모지 0", len(emojis) == 0, f"{len(emojis)}개"))

    bangs = text.count("!")
    results.append(("느낌표 0", bangs == 0, f"{bangs}개"))

    # 기능 이름("AI 문맥 검수")은 그대로 두고, AI를 앞세운 홍보 문구만 막는다.
    hype = {word: text.count(word) for word in HYPE_AI if text.count(word)}
    results.append(("AI 홍보 문구 0", not hype, json.dumps(hype, ensure_ascii=False)))

    banned_hits = {word: text.count(word) for word in BANNED if text.count(word)}
    results.append(("금지 표현 0", not banned_hits, json.dumps(banned_hits, ensure_ascii=False)))

    # 보장: '보장하지 않습니다'와 검사 항목명 '보장 표현'만 허용
    guarantee = text.count("보장")
    allowed = sum(
        text.count(phrase)
        for phrase in ("보장하지 않습니다", "보장 표현", "보장처럼", "승인을 보장하나요")
    )
    results.append(("보장 단정 없음", guarantee == allowed, f"전체 {guarantee} / 허용 {allowed}"))

    trans = {word: text.count(word) for word in TRANSLATIONESE if text.count(word)}
    results.append(("번역투 0", not trans, json.dumps(trans, ensure_ascii=False)))

    gradients = len(re.findall(r"gradient\(", CSS, re.I))
    results.append(("그라데이션 0", gradients == 0, f"{gradients}건"))

    shadows = re.findall(r"box-shadow:\s*([^;]+);", CSS)
    heavy = [s for s in shadows if re.search(r"\d+px\s+\d+px\s+[2-9]\d", s)]
    results.append(("그림자 최소", not heavy, f"{len(shadows)}종"))

    fonts = re.findall(r"font-family:\s*([^;]+);", CSS)
    results.append(("폰트 Pretendard", any("Pretendard" in f for f in fonts), f"{len(fonts)}선언"))

    faq_ok = "보장하지 않습니다" in text and text.find("승인을 보장하나요") < text.find("어떤 기준으로 검수하나요")
    results.append(("FAQ 첫 항목 고지", faq_ok, "승인 보장 질문이 첫 항목"))

    disclaimer = "카카오 심사 결과를 보장하지 않습니다" in text
    results.append(("보장 아님 고지", disclaimer, "히어로·푸터 포함"))

    radius = [int(v) for v in re.findall(r"border-radius:\s*(\d+)px", CSS)]
    results.append(("모서리 8px 이하", bool(radius) and max(radius) <= 8, f"최대 {max(radius) if radius else 0}px"))

    ok = all(passed for _, passed, _ in results)
    print(f"{'결과':<4} {'항목':<18} 근거")
    for name, passed, detail in results:
        print(f"{'통과' if passed else '실패':<4} {name:<18} {detail}")
    print()
    print("종합:", "통과" if ok else "실패")

    report = [{"check": n, "passed": p, "detail": d} for n, p, d in results]
    out = ROOT / "qa" / "qa-copy-report.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"passed": ok, "results": report}, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
