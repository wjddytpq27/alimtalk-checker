"""checker/lexicon.py, checker/samples.py 를 docs/(정적 사이트)용 JS 데이터로 내보낸다.

규칙 사전은 한 곳(파이썬)에서만 고친다. 사이트는 생성물을 쓴다.
실행: python3 tools/gen_web_data.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from checker import lexicon  # noqa: E402
from checker.samples import public_samples  # noqa: E402

WEB = ROOT / "docs"


def js_value(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def main() -> int:
    WEB.mkdir(exist_ok=True)
    payload = {
        "CHECK_META": lexicon.CHECK_META,
        "LIMITS": lexicon.LIMITS,
        "PROMO_BLOCK": lexicon.PROMO_BLOCK,
        "FREEBIE_BLOCK": lexicon.FREEBIE_BLOCK,
        "PROMO_WARN": lexicon.PROMO_WARN,
        "AD_WARN": lexicon.AD_WARN,
        "APP_BLOCK": lexicon.APP_BLOCK,
        "CHANNEL_WARN": lexicon.CHANNEL_WARN,
        "SUPERLATIVE": lexicon.SUPERLATIVE,
        "AD_LABEL": lexicon.AD_LABEL,
        "CIRCUMVENT": lexicon.CIRCUMVENT,
        "BUTTON_PROMO_BLOCK": lexicon.BUTTON_PROMO_BLOCK,
        "BUTTON_PROMO_WARN": lexicon.BUTTON_PROMO_WARN,
        "CATEGORY_FIX": lexicon.CATEGORY_FIX,
        "INFO_MARKERS": lexicon.INFO_MARKERS,
        "BUTTON_TYPES": lexicon.BUTTON_TYPES,
        "TEMPLATE_TYPES": lexicon.TEMPLATE_TYPES,
        "TEMPLATE_LIMITS": lexicon.TEMPLATE_LIMITS,
        "SEVERITY_LABEL": lexicon.SEVERITY_LABEL,
    }
    header = (
        "/* 알림톡 검수 — 어휘 사전.\n"
        "   checker/lexicon.py 에서 tools/gen_web_data.py 로 생성합니다. 직접 고치지 마세요. */\n"
    )
    lexicon_js = (
        header
        + "(function (root) {\n"
        + '  "use strict";\n'
        + "  root.ALIMTALK_LEXICON = " + js_value(payload) + ";\n"
        + '})(typeof globalThis !== "undefined" ? globalThis : this);\n'
    )
    (WEB / "lexicon.js").write_text(lexicon_js, encoding="utf-8")

    samples = public_samples()
    samples_js = (
        header
        + "(function (root) {\n"
        + '  "use strict";\n'
        + "  root.ALIMTALK_SAMPLES = " + js_value(samples) + ";\n"
        + '})(typeof globalThis !== "undefined" ? globalThis : this);\n'
    )
    (WEB / "samples.js").write_text(samples_js, encoding="utf-8")

    term_count = sum(
        len(getattr(lexicon, name))
        for name in (
            "PROMO_BLOCK",
            "FREEBIE_BLOCK",
            "PROMO_WARN",
            "AD_WARN",
            "APP_BLOCK",
            "CHANNEL_WARN",
            "SUPERLATIVE",
            "AD_LABEL",
            "CIRCUMVENT",
            "BUTTON_PROMO_BLOCK",
            "BUTTON_PROMO_WARN",
        )
    )
    print(f"docs/lexicon.js  검사 항목 {len(lexicon.CHECK_META)}개, 표현 {term_count}건")
    print(f"docs/samples.js  샘플 {len(samples)}건")
    return 0


if __name__ == "__main__":
    sys.exit(main())
