"""알림톡 템플릿 사전검수 엔진.

외부 라이브러리 없이 동작한다. 본문과 버튼을 받아
검사 항목 12개의 결과와 수정 예시, 수정본 초안을 돌려준다.
"""

from __future__ import annotations

import re

from .lexicon import (
    AD_LABEL,
    AD_WARN,
    APP_BLOCK,
    BUTTON_PROMO_BLOCK,
    BUTTON_PROMO_WARN,
    BUTTON_TYPES,
    CATEGORY_FIX,
    CHANNEL_WARN,
    CHECK_META,
    CIRCUMVENT,
    FREEBIE_BLOCK,
    INFO_MARKERS,
    LIMITS,
    PROMO_BLOCK,
    PROMO_WARN,
    SEVERITY_LABEL,
    SUPERLATIVE,
    TEMPLATE_LIMITS,
    TEMPLATE_TYPES,
)

SEV_RANK = {"block": 3, "warn": 2, "note": 1}

VAR_RE = re.compile(r"#\{([^{}]*)\}")
SENT_RE = re.compile(r"[^\n.!?]*[.!?]+|[^\n.!?]+")
EMOJI_RE = re.compile(
    "[\U0001F000-\U0001F0FF\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]"
)
DECO_RE = re.compile(r"[★☆♥♡◆◇■□●○▲△▼▽▶◀►◄]")
REPEAT_PUNCT_RE = re.compile(r"[!?]{2,}|~{2,}|\.{4,}")
REPEAT_CHAR_RE = re.compile(r"([^\d\s])\1{4,}")

INFO_HINTS = INFO_MARKERS


def _line_no(text: str, pos: int) -> int:
    return text.count("\n", 0, max(0, pos)) + 1


def _sentence_bounds(text: str, pos: int) -> tuple[int, int]:
    start = 0
    for delim in (".", "!", "?", "\n", "。"):
        idx = text.rfind(delim, 0, pos)
        if idx + 1 > start:
            start = idx + 1
    end = len(text)
    for delim in (".", "!", "?", "\n", "。"):
        idx = text.find(delim, pos)
        if idx != -1 and idx + 1 < end:
            end = idx + 1
    return start, end


def _sentence_at(text: str, start: int, end: int) -> str:
    return text[start:end].strip()


def _has_info(text: str) -> bool:
    return any(hint in text for hint in INFO_HINTS)


def _info_only(text: str) -> bool:
    """광고 표현을 걷어낸 뒤에도 정보성 단서가 남는지 본다.

    '배송비 무료'의 '배송'처럼 광고 문구 안의 글자가 정보성으로 잡히는 것을 막는다.
    """
    cleaned = text
    for phrase, _check, _sev, _cat in ROWS:
        if phrase in cleaned:
            cleaned = cleaned.replace(phrase, " ")
    return _has_info(cleaned)


def _clip(text: str, limit: int = 70) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def finding(
    check: str,
    severity: str,
    title: str,
    detail: str,
    *,
    evidence: str | None = None,
    span: tuple[int, int] | None = None,
    where: str | None = None,
    suggestion: dict | None = None,
) -> dict:
    return {
        "check": check,
        "severity": severity,
        "title": title,
        "detail": detail,
        "evidence": evidence,
        "span": list(span) if span else None,
        "where": where,
        "suggestion": suggestion,
    }


# --------------------------------------------------------------------------
# 표현 사전 검사
# --------------------------------------------------------------------------

def _phrase_rows() -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []
    rows += [(p, "promo_urge", "block", c) for p, c in PROMO_BLOCK if c != "price_hype"]
    rows += [(p, "promo_urge", "warn", c) for p, c in PROMO_WARN]
    rows += [(p, "ad_copy", "block", c) for p, c in PROMO_BLOCK if c == "price_hype"]
    rows += [(p, "ad_copy", "block", c) for p, c in FREEBIE_BLOCK]
    rows += [(p, "ad_copy", "warn", c) for p, c in AD_WARN]
    rows += [
        (p, "promo_urge" if c == "urge_purchase" else "ad_copy", "warn", c)
        for p, c in CIRCUMVENT
    ]
    rows += [(p, "app_channel", "block", c) for p, c in APP_BLOCK]
    rows += [(p, "app_channel", "warn", c) for p, c in CHANNEL_WARN]
    rows += [(p, "superlative", "warn", c) for p, c in SUPERLATIVE]
    rows += [(p, "ad_copy", "block", c) for p, c in AD_LABEL]
    return rows


ROWS = _phrase_rows()


def _ad_hits(text: str) -> list[dict]:
    lowered = text.lower()
    candidates = []
    for phrase, check, severity, category in ROWS:
        needle = phrase.lower()
        pos = lowered.find(needle)
        while pos != -1:
            candidates.append(
                {
                    "start": pos,
                    "end": pos + len(phrase),
                    "phrase": phrase,
                    "check": check,
                    "severity": severity,
                    "category": category,
                }
            )
            pos = lowered.find(needle, pos + 1)

    # 긴 표현 우선. 겹치는 짧은 표현은 버린다. (할인쿠폰 > 할인/쿠폰)
    candidates.sort(key=lambda c: (-(c["end"] - c["start"]), c["start"]))
    accepted: list[dict] = []
    for cand in candidates:
        if any(cand["start"] < a["end"] and a["start"] < cand["end"] for a in accepted):
            continue
        accepted.append(cand)
    accepted.sort(key=lambda c: c["start"])
    return accepted


def check_phrases(text: str) -> list[dict]:
    hits = _ad_hits(text)
    if not hits:
        return []

    # 같은 문장에 차단 항목이 있으면 그 문장의 경고·참고는 접는다.
    block_sentences = set()
    for hit in hits:
        if hit["severity"] == "block":
            s, e = _sentence_bounds(text, hit["start"])
            block_sentences.add((s, e))

    groups: dict[tuple, dict] = {}
    order: list[tuple] = []
    for hit in hits:
        s, e = _sentence_bounds(text, hit["start"])
        if hit["severity"] != "block" and (s, e) in block_sentences:
            continue
        key = (hit["check"], hit["category"], s, e)
        if key not in groups:
            groups[key] = {"hits": [], "span": (s, e)}
            order.append(key)
        groups[key]["hits"].append(hit)

    findings: list[dict] = []
    for key in order:
        group = groups[key]
        first = group["hits"][0]
        sentence = _sentence_at(text, *group["span"])
        phrases = list(dict.fromkeys(h["phrase"] for h in group["hits"]))
        severity = first["severity"]
        category = first["category"]
        fix = CATEGORY_FIX.get(category, {})
        detail_note = ""

        if severity == "warn" and _info_only(sentence) and first["check"] in ("ad_copy", "superlative"):
            severity = "note"
            detail_note = " 문장에 결제·발급 같은 사실 정보가 있어 정보성으로 인정될 수 있습니다. 확인 후 유지하세요."

        titles = {
            "urge_purchase": "구매를 재촉하는 문구",
            "urge_urgency": "긴급·희소성을 강조하는 문구",
            "price_hype": "가격·할인을 강조하는 문구",
            "freebie": "사은품·증정 문구",
            "ad_general": "광고성 문구",
            "app_install": "앱 설치 유도",
            "channel_add": "채널 추가 유도",
            "superlative": "최상급·보장 표현",
            "ad_label": "광고 표기 문구",
        }
        base_details = {
            "urge_purchase": "수신자의 구매 행동을 유도하는 표현입니다. 알림톡은 정보성 메시지만 발송할 수 있습니다.",
            "urge_urgency": "마감·수량을 강조해 구매를 재촉하는 표현입니다. 광고성으로 분류됩니다.",
            "price_hype": "가격·할인을 앞세운 표현입니다. 결제 안내에서 금액만 사실로 표기하세요.",
            "freebie": "사은품·증정을 알리는 문구는 광고성으로 분류됩니다.",
            "ad_general": "이벤트·쿠폰·적립을 알리는 표현입니다. 발급·당첨·결제 사실만 남기면 정보성으로 볼 수 있습니다.",
            "app_install": "앱 설치를 유도하는 문구는 알림톡 심사에서 반려 사유입니다.",
            "channel_add": "채널 추가·수신 동의를 요구하는 문구는 광고성으로 볼 수 있습니다.",
            "superlative": "근거 없는 최상급·보장 표현은 심사와 표시광고법에서 문제가 됩니다.",
            "ad_label": "광고 표기가 붙은 문구는 알림톡으로 보낼 수 없습니다.",
        }

        suggestion = None
        if fix:
            suggestion = {
                "before": _clip(sentence) if sentence else _clip(", ".join(phrases)),
                "after": fix.get("after"),
                "note": fix.get("note", ""),
            }

        findings.append(
            finding(
                first["check"],
                severity,
                titles.get(category, "광고성 문구"),
                base_details.get(category, "") + detail_note,
                evidence=", ".join(phrases),
                span=group["span"],
                where=f"본문 {_line_no(text, group['span'][0])}줄",
                suggestion=suggestion,
            )
        )
    return findings


# --------------------------------------------------------------------------
# 변수 규칙
# --------------------------------------------------------------------------

def _variable_findings(text: str) -> tuple[list[dict], list[dict]]:
    findings: list[dict] = []
    format_findings: list[dict] = []

    matches = list(VAR_RE.finditer(text))
    names = [m.group(1) for m in matches]
    unique = list(dict.fromkeys(n.strip() for n in names if n.strip()))

    if unique:
        if len(unique) > LIMITS["variables"]:
            findings.append(
                finding(
                    "variables",
                    "block",
                    "변수 40개 초과",
                    f"변수 {len(unique)}개를 사용했습니다. 카카오 알림톡은 변수를 40개까지 허용합니다.",
                    evidence=f"변수 {len(unique)}개",
                    suggestion={
                        "before": f"#{unique[0]}, #{unique[1]} … 총 {len(unique)}개",
                        "after": None,
                        "note": "반복되는 값은 본문에서 한 번만 쓰고, 나머지는 주문 조회 링크로 넘깁니다.",
                    },
                )
            )
        elif len(names) > LIMITS["variables"]:
            findings.append(
                finding(
                    "variables",
                    "warn",
                    "변수 사용 횟수 40회 초과",
                    f"변수 {len(names)}회, 고유 변수 {len(unique)}개입니다. 반복 사용도 심사에서 확인합니다.",
                    evidence=f"변수 {len(names)}회",
                )
            )

    # 본문이 변수로만 구성
    stripped = VAR_RE.sub("", text)
    stripped = re.sub(r"[\s.,!?~…·:;'\"()\[\]{}<>/\-]", "", stripped)
    if matches and not stripped:
        findings.append(
            finding(
                "variables",
                "block",
                "본문 전체가 변수",
                "변수만으로 본문을 구성하면 정보성 문장이 없어 반려됩니다. 수신자에게 전달할 사실을 문장으로 씁니다.",
                evidence=_clip(text),
                span=(0, len(text)),
                suggestion={
                    "before": _clip(text),
                    "after": "#{이름}님, 주문하신 상품이 오늘 출고됩니다. 주문번호 #{주문번호}",
                    "note": "변수 앞뒤에 주문·배송 사실을 문장으로 붙입니다.",
                },
            )
        )
    elif matches:
        var_chars = sum(m.end() - m.start() for m in matches)
        visible = len(re.sub(r"\s", "", text))
        if visible and var_chars / visible > 0.7:
            findings.append(
                finding(
                    "variables",
                    "warn",
                    "본문 대부분이 변수",
                    "본문의 70% 이상이 변수입니다. 정보성 문장이 부족해 보일 수 있습니다.",
                    evidence=f"변수 비중 {round(var_chars / visible * 100)}%",
                )
            )

    # 변수 연속 배치
    run_re = re.compile(r"#\{[^{}]*\}(?:[ \t]*#\{[^{}]*\})+")
    run = run_re.search(text)
    if run:
        findings.append(
            finding(
                "variables",
                "warn",
                "변수 연속 배치",
                "변수 사이에 문장이 없습니다. 값이 비어 있으면 붙어서 노출됩니다.",
                evidence=_clip(run.group(0), 50),
                span=run.span(),
                where=f"본문 {_line_no(text, run.start())}줄",
                suggestion={
                    "before": _clip(run.group(0), 50),
                    "after": "#{이름}님, 주문번호 #{주문번호}로 출고되었습니다.",
                    "note": "변수 사이에 명사나 조사를 넣어 문장으로 만듭니다.",
                },
            )
        )

    same = re.search(r"#\{([^{}]+)\}[ \t]*#\{\1\}", text)
    if same:
        findings.append(
            finding(
                "variables",
                "warn",
                "같은 변수 연속 사용",
                "동일한 변수를 연달아 쓰면 한 값이 비었을 때 문장이 어색해집니다.",
                evidence=_clip(same.group(0), 40),
                span=same.span(),
                where=f"본문 {_line_no(text, same.start())}줄",
            )
        )

    # 표기 형식
    if re.search(r"#\{\s*\}", text):
        format_findings.append(
            finding(
                "var_format",
                "block",
                "빈 변수",
                "#{} 안에 변수명이 없습니다. 심사 등록 시 오류가 납니다.",
                evidence="#{}",
                span=re.search(r"#\{\s*\}", text).span(),
                suggestion={"before": "#{}", "after": "#{이름}", "note": "변수명을 넣습니다."},
            )
        )

    for m in matches:
        name = m.group(1)
        if name and (name != name.strip() or " " in name.strip()):
            format_findings.append(
                finding(
                    "var_format",
                    "warn",
                    "변수명 공백",
                    f"'#{name}'에 공백이 있습니다. 공백 없이 씁니다.",
                    evidence=m.group(0),
                    span=m.span(),
                    where=f"본문 {_line_no(text, m.start())}줄",
                    suggestion={"before": m.group(0), "after": "#{" + name.strip() + "}", "note": "공백을 지웁니다."},
                )
            )
            break

    for m in matches:
        name = m.group(1)
        if name and len(name) > 20:
            format_findings.append(
                finding(
                    "var_format",
                    "warn",
                    "변수명 20자 초과",
                    "변수명이 길면 심사 화면에서 잘려 보입니다. 20자 이하로 줄입니다.",
                    evidence=_clip(m.group(0), 40),
                    span=m.span(),
                )
            )
            break

    for m in matches:
        name = m.group(1)
        if name and re.search(r"[^가-힣a-zA-Z0-9_]", name):
            format_findings.append(
                finding(
                    "var_format",
                    "warn",
                    "변수명에 특수문자",
                    "변수명에는 한글·영문·숫자·밑줄만 쓸 수 있습니다.",
                    evidence=m.group(0),
                    span=m.span(),
                    suggestion={"before": m.group(0), "after": "#{이름}", "note": "특수문자를 지웁니다."},
                )
            )
            break

    # 닫는 괄호 누락
    if "#{" in text:
        covered = set()
        for m in matches:
            covered.update(range(m.start(), m.end()))
        for m in re.finditer(r"#\{", text):
            if m.start() in covered:
                continue
            eol = text.find("\n", m.start())
            eol = len(text) if eol == -1 else eol
            format_findings.append(
                finding(
                    "var_format",
                    "block",
                    "변수 괄호 누락",
                    "#{ 뒤에 닫는 }가 없습니다. 변수로 인식되지 않습니다.",
                    evidence=_clip(text[m.start():eol], 40),
                    span=(m.start(), min(eol, m.start() + 30)),
                    where=f"본문 {_line_no(text, m.start())}줄",
                    suggestion={"before": _clip(text[m.start():eol], 40), "after": "#{이름}", "note": "닫는 괄호를 넣습니다."},
                )
            )
            break

    extra = re.search(r"#\{[^{}]*\}\}", text)
    if extra:
        format_findings.append(
            finding(
                "var_format",
                "warn",
                "변수 괄호 중복",
                "닫는 괄호가 두 개입니다. #{이름} 형식으로 고칩니다.",
                evidence=extra.group(0),
                span=extra.span(),
                suggestion={"before": extra.group(0), "after": extra.group(0)[:-1], "note": "} 하나를 지웁니다."},
            )
        )

    missing_hash = re.search(r"(?<![#{\w])\{[가-힣A-Za-z][가-힣A-Za-z0-9_]{0,9}\}", text)
    if missing_hash:
        format_findings.append(
            finding(
                "var_format",
                "warn",
                "변수 앞 # 누락",
                "변수는 #{이름} 형식입니다. # 없이 쓰면 일반 문장으로 발송됩니다.",
                evidence=missing_hash.group(0),
                span=missing_hash.span(),
                suggestion={
                    "before": missing_hash.group(0),
                    "after": "#" + missing_hash.group(0),
                    "note": "앞에 #을 붙입니다.",
                },
            )
        )

    space_hash = re.search(r"#\s+\{[^{}]*\}", text)
    if space_hash:
        format_findings.append(
            finding(
                "var_format",
                "warn",
                "변수 형식 오류",
                "#과 { 사이에 공백이 있습니다. 붙여서 씁니다.",
                evidence=space_hash.group(0),
                span=space_hash.span(),
                suggestion={
                    "before": space_hash.group(0),
                    "after": space_hash.group(0).replace(" ", "", 1),
                    "note": "공백을 지웁니다.",
                },
            )
        )

    return findings, format_findings


# --------------------------------------------------------------------------
# 글자수·특수문자·줄바꿈
# --------------------------------------------------------------------------

def check_length(text: str) -> list[dict]:
    chars = len(text)
    if chars > LIMITS["body_chars"]:
        return [
            finding(
                "length",
                "block",
                "본문 1,000자 초과",
                f"현재 {chars}자입니다. {chars - LIMITS['body_chars']}자를 줄여야 합니다.",
                evidence=f"{chars}자",
                span=(LIMITS["body_chars"], min(chars, LIMITS["body_chars"] + 60)),
                suggestion={
                    "before": f"{chars}자",
                    "after": "1,000자 이하",
                    "note": "목록은 상품명과 수량만 남기고, 안내 문장은 한 번만 씁니다.",
                },
            )
        ]
    if chars > LIMITS["body_warn_chars"]:
        return [
            finding(
                "length",
                "warn",
                "본문이 1,000자에 근접",
                f"현재 {chars}자입니다. 1,000자를 넘으면 등록이 거부됩니다.",
                evidence=f"{chars}자",
            )
        ]
    return []


def check_special(text: str) -> list[dict]:
    findings: list[dict] = []
    emojis = list(EMOJI_RE.finditer(text))
    if len(emojis) >= 3:
        findings.append(
            finding(
                "special",
                "warn",
                "이모지 과다",
                f"이모지 {len(emojis)}개를 사용했습니다. 심사에서 장식 문자로 지적될 수 있습니다.",
                evidence=" ".join(sorted({m.group(0) for m in emojis}))[:30],
                span=emojis[0].span(),
                where=f"본문 {_line_no(text, emojis[0].start())}줄",
                suggestion={
                    "before": _clip(text[emojis[0].start():emojis[-1].end()], 40),
                    "after": None,
                    "note": "이모지를 지우고 같은 내용을 문장으로 씁니다.",
                },
            )
        )
    elif emojis:
        findings.append(
            finding(
                "special",
                "note",
                "이모지 사용",
                f"이모지 {len(emojis)}개가 있습니다. 정보성 문구에서는 지적된 사례가 있습니다.",
                evidence=emojis[0].group(0),
                span=emojis[0].span(),
            )
        )

    deco = list(DECO_RE.finditer(text))
    if len(deco) >= 3:
        findings.append(
            finding(
                "special",
                "warn",
                "장식 문자 과다",
                f"★, ▶ 같은 장식 문자 {len(deco)}개가 있습니다. 본문은 문장으로 씁니다.",
                evidence="".join(m.group(0) for m in deco[:8]),
                span=(deco[0].start(), deco[-1].end()),
            )
        )

    punct = REPEAT_PUNCT_RE.search(text)
    if punct:
        findings.append(
            finding(
                "special",
                "warn",
                "반복 문장부호",
                f"'{punct.group(0)}'처럼 문장부호를 반복했습니다. 느낌표는 한 번만 씁니다.",
                evidence=punct.group(0),
                span=punct.span(),
                where=f"본문 {_line_no(text, punct.start())}줄",
                suggestion={"before": punct.group(0), "after": ".", "note": "문장부호를 하나로 줄입니다."},
            )
        )

    repeat = REPEAT_CHAR_RE.search(text)
    if repeat:
        findings.append(
            finding(
                "special",
                "warn",
                "같은 문자 반복",
                f"'{repeat.group(0)}'처럼 같은 문자를 5회 이상 반복했습니다.",
                evidence=repeat.group(0),
                span=repeat.span(),
                where=f"본문 {_line_no(text, repeat.start())}줄",
            )
        )
    return findings


def check_layout(text: str) -> list[dict]:
    findings: list[dict] = []
    blank = re.search(r"\n[ \t]*\n[ \t]*\n", text)
    if blank:
        findings.append(
            finding(
                "layout",
                "warn",
                "빈 줄 반복",
                "빈 줄이 두 줄 이상 이어집니다. 모바일에서 여백이 크게 보입니다.",
                evidence="빈 줄 2줄",
                span=blank.span(),
                where=f"본문 {_line_no(text, blank.start())}줄",
                suggestion={"before": "빈 줄 2줄", "after": "빈 줄 1줄", "note": "빈 줄은 한 줄까지만 둡니다."},
            )
        )
    lines = text.split("\n")
    long_line = next(((i, ln) for i, ln in enumerate(lines) if len(ln) > LIMITS["line_chars"]), None)
    if long_line:
        idx, ln = long_line
        findings.append(
            finding(
                "layout",
                "note",
                "긴 줄",
                f"{idx + 1}줄이 {len(ln)}자입니다. 모바일에서 줄바꿈 위치가 달라집니다.",
                evidence=_clip(ln, 50),
                where=f"본문 {idx + 1}줄",
            )
        )
    if len(lines) > 20:
        findings.append(
            finding(
                "layout",
                "note",
                "줄 수 많음",
                f"본문이 {len(lines)}줄입니다. 목록은 상품명과 수량만 남깁니다.",
                evidence=f"{len(lines)}줄",
            )
        )
    return findings


# --------------------------------------------------------------------------
# 버튼·링크
# --------------------------------------------------------------------------

def _normalize_buttons(buttons) -> list[dict]:
    result = []
    if not isinstance(buttons, list):
        return result
    for item in buttons[:20]:
        if not isinstance(item, dict):
            continue
        result.append(
            {
                "type": str(item.get("type", "")).strip().upper(),
                "name": str(item.get("name", "")).strip(),
                "link": str(item.get("link", "")).strip(),
            }
        )
    return result


def _is_public_host(host: str) -> bool:
    if not host:
        return False
    host = host.split(":")[0].lower()
    if host in ("localhost", "127.0.0.1", "0.0.0.0") or host.endswith(".local"):
        return False
    if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host):
        return False
    return "." in host


def check_buttons(buttons: list[dict]) -> list[dict]:
    if not buttons:
        return []
    findings: list[dict] = []
    if len(buttons) > LIMITS["buttons"]:
        findings.append(
            finding(
                "buttons",
                "block",
                "버튼 5개 초과",
                f"버튼이 {len(buttons)}개입니다. 알림톡은 버튼을 5개까지 붙일 수 있습니다.",
                evidence=f"버튼 {len(buttons)}개",
                suggestion={
                    "before": f"버튼 {len(buttons)}개",
                    "after": "버튼 5개 이하",
                    "note": "우선순위가 낮은 버튼은 빼고, 본문 링크로 안내합니다.",
                },
            )
        )
    seen = set()
    for i, btn in enumerate(buttons, start=1):
        where = f"버튼 {i}"
        if not btn["name"]:
            findings.append(
                finding(
                    "buttons",
                    "block",
                    "버튼 이름 없음",
                    f"{where}에 이름이 없습니다. 심사 등록 시 오류가 납니다.",
                    where=where,
                )
            )
        elif len(btn["name"]) > LIMITS["button_name"]:
            findings.append(
                finding(
                    "buttons",
                    "warn",
                    "버튼 이름 14자 초과",
                    f"{where} '{btn['name']}'은 {len(btn['name'])}자입니다. 카카오 기준은 14자입니다.",
                    evidence=btn["name"],
                    where=where,
                    suggestion={
                        "before": btn["name"],
                        "after": btn["name"][:12],
                        "note": "14자 이하로 줄입니다.",
                    },
                )
            )
        if btn["name"] and btn["name"] in seen:
            findings.append(
                finding(
                    "buttons",
                    "warn",
                    "버튼 이름 중복",
                    f"'{btn['name']}' 버튼이 두 번 있습니다.",
                    evidence=btn["name"],
                    where=where,
                )
            )
        seen.add(btn["name"])
        if btn["type"] and btn["type"] not in BUTTON_TYPES:
            findings.append(
                finding(
                    "buttons",
                    "warn",
                    "지원하지 않는 버튼 타입",
                    f"'{btn['type']}'는 알림톡 버튼 타입이 아닙니다. WL, AL, DS, BK, MD, AC, BT, BC 중 하나를 씁니다.",
                    evidence=btn["type"],
                    where=where,
                )
            )
        if btn["type"] == "WL" and btn["link"].startswith("http://"):
            findings.append(
                finding(
                    "links",
                    "warn",
                    "http 링크",
                    f"{where} 링크가 http://입니다. https://로 바꿉니다.",
                    evidence=btn["link"],
                    where=where,
                    suggestion={
                        "before": btn["link"],
                        "after": "https://" + btn["link"][len("http://"):],
                        "note": "보안 연결(https)을 씁니다.",
                    },
                )
            )
    return findings


def check_links(buttons: list[dict]) -> list[dict]:
    findings: list[dict] = []
    for i, btn in enumerate(buttons, start=1):
        where = f"버튼 {i}"
        link = btn["link"]
        if btn["type"] == "WL":
            if not link:
                findings.append(
                    finding(
                        "links",
                        "block",
                        "웹링크 버튼에 URL 없음",
                        f"{where} '{btn['name'] or '(이름 없음)'}'에 링크가 없습니다.",
                        where=where,
                        suggestion={"before": "", "after": "https://example.com/order", "note": "심사 시 접근 가능한 주소를 넣습니다."},
                    )
                )
                continue
            if not re.match(r"^https?://", link, re.I):
                findings.append(
                    finding(
                        "links",
                        "block",
                        "URL에 http·https 누락",
                        f"{where} '{link}'에 http:// 또는 https://가 없습니다. 심사에서 링크 오류로 반려됩니다.",
                        evidence=link,
                        where=where,
                        suggestion={
                            "before": link,
                            "after": "https://" + link.lstrip("/"),
                            "note": "주소 앞에 https://를 붙입니다.",
                        },
                    )
                )
                continue
        if btn["type"] == "AL" and link and "://" not in link:
            findings.append(
                finding(
                    "links",
                    "warn",
                    "앱링크 형식 오류",
                    f"{where} 앱링크 '{link}'에 앱 스킴이 없습니다.",
                    evidence=link,
                    where=where,
                )
            )
        if btn["type"] not in ("WL", "AL") or not link:
            continue
        if " " in link:
            findings.append(
                finding(
                    "links",
                    "block",
                    "URL에 공백",
                    f"{where} 링크에 공백이 있습니다. 인코딩하거나 공백을 지웁니다.",
                    evidence=_clip(link, 60),
                    where=where,
                )
            )
        if re.search(r"#\{[^{}]*\}", link):
            scheme_end = link.find("://")
            host_end = link.find("/", scheme_end + 3) if scheme_end >= 0 else -1
            host_end = len(link) if host_end == -1 else host_end
            for m in re.finditer(r"#\{[^{}]*\}", link):
                if scheme_end >= 0 and m.start() < host_end:
                    findings.append(
                        finding(
                            "links",
                            "block",
                            "도메인에 변수 사용",
                            f"{where} 링크의 도메인에 변수를 쓸 수 없습니다. 도메인은 고정입니다.",
                            evidence=link,
                            where=where,
                            suggestion={
                                "before": link,
                                "after": "https://example.com/order/#{주문번호}",
                                "note": "변수는 경로 마지막에만 둡니다.",
                            },
                        )
                    )
                else:
                    tail = link[m.end():].split("?")[0]
                    if "/" in tail or (tail and not tail.startswith(("?", "#"))):
                        findings.append(
                            finding(
                                "links",
                                "warn",
                                "링크 안 변수 위치",
                                f"{where} 변수가 경로 중간에 있습니다. 변수는 링크 마지막 경로에만 둡니다.",
                                evidence=link,
                                where=where,
                                suggestion={
                                    "before": link,
                                    "after": link[: m.start()] + "#{주문번호}",
                                    "note": "변수를 주소 끝으로 옮깁니다.",
                                },
                            )
                        )
                    break
        m = re.match(r"^https?://([^/?#]+)", link, re.I)
        if m and not _is_public_host(m.group(1)):
            findings.append(
                finding(
                    "links",
                    "warn",
                    "접속할 수 없는 주소",
                    f"{where} '{m.group(1)}'은 외부에서 접속할 수 없는 주소입니다. 심사에서 링크 확인이 실패합니다.",
                    evidence=m.group(1),
                    where=where,
                )
            )
    return findings


def check_purpose(text: str) -> list[dict]:
    if not text.strip():
        return []
    if _has_info(text) or VAR_RE.search(text):
        return []
    return [
        finding(
            "purpose",
            "warn",
            "정보성 목적이 드러나지 않음",
            "주문·배송·예약 같은 발송 목적을 찾지 못했습니다. 정보성 문장을 넣습니다.",
            evidence="",
            suggestion={
                "before": _clip(text, 40),
                "after": "#{이름}님, 주문하신 상품이 오늘 출고됩니다.",
                "note": "누구에게 무엇을 알리는 메시지인지 첫 문장에 씁니다.",
            },
        )
    ]


# --------------------------------------------------------------------------
# 수정본 초안
# --------------------------------------------------------------------------

def build_rewrite(text: str, findings: list[dict]) -> dict | None:
    if not text.strip():
        return None
    drop_spans: list[tuple[int, int]] = []
    for f in findings:
        if f["severity"] != "block" or f["check"] not in ("ad_copy", "promo_urge", "app_channel"):
            continue
        if not f["span"]:
            continue
        s, e = f["span"]
        sentence = text[s:e]
        if _info_only(sentence):
            continue
        drop_spans.append((s, e))

    drop_spans.sort()
    merged: list[tuple[int, int]] = []
    for s, e in drop_spans:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    kept = []
    cursor = 0
    for s, e in merged:
        kept.append(text[cursor:s])
        cursor = e
    kept.append(text[cursor:])
    draft = "".join(kept)

    draft = re.sub(r"#\{\s*([^{}]*?)\s*\}", lambda m: "#{" + m.group(1).strip() + "}", draft)
    draft = re.sub(r"#\{\s*\}", "", draft)
    draft = EMOJI_RE.sub("", draft)
    draft = DECO_RE.sub("", draft)
    draft = REPEAT_PUNCT_RE.sub(lambda m: "." if m.group(0)[0] in "!?." else "", draft)
    draft = re.sub(r"[ \t]+\n", "\n", draft)
    draft = re.sub(r"\n[ \t]*\n[ \t]*\n+", "\n\n", draft)
    draft = re.sub(r"[ \t]{2,}", " ", draft)
    draft = re.sub(r"\s+([,.!?])", r"\1", draft)
    draft = draft.strip()
    if not draft:
        return {
            "text": "#{이름}님, 주문하신 상품이 오늘 출고되었습니다.\n주문번호: #{주문번호}",
            "note": "광고성 문장만 있어 남는 문장이 없습니다. 정보성 문구 예시로 바꿔 두었습니다.",
            "placeholder": True,
        }
    note = "광고성 문장을 빼고 남은 문장만 정리한 초안입니다. 사실관계는 직접 확인하세요."
    if len(draft) > LIMITS["body_chars"]:
        draft = draft[: LIMITS["body_chars"]].rstrip()
        note += " 1,000자에서 잘랐습니다."
    return {"text": draft, "note": note}


# --------------------------------------------------------------------------
# 버튼 이름 자체의 광고성
# --------------------------------------------------------------------------

def check_button_copy(buttons: list[dict]) -> list[dict]:
    findings: list[dict] = []
    for i, btn in enumerate(buttons, start=1):
        name = btn["name"]
        if not name:
            continue
        lowered = name.lower()
        where = f"버튼 {i}"
        block_hit = next((p for p in BUTTON_PROMO_BLOCK if p.lower() in lowered), None)
        if block_hit:
            findings.append(
                finding(
                    "buttons",
                    "block",
                    "버튼 이름에 구매 유도",
                    f"{where} '{name}'은 누르는 일이 아니라 사고 싶게 만드는 이름입니다. 버튼 이름에는 기능만 적습니다.",
                    evidence=block_hit,
                    where=where,
                    suggestion={
                        "before": name,
                        "after": None,
                        "note": "주문 조회, 배송 조회처럼 버튼을 눌렀을 때 되는 일을 이름으로 씁니다.",
                    },
                )
            )
            continue
        warn_hit = next((p for p in BUTTON_PROMO_WARN if p.lower() in lowered), None)
        if warn_hit:
            findings.append(
                finding(
                    "buttons",
                    "warn",
                    "버튼 이름에 광고성 표현",
                    f"{where} '{name}'에 '{warn_hit}'가 들어 있습니다. 버튼 이름은 화면에 그대로 노출됩니다.",
                    evidence=warn_hit,
                    where=where,
                    suggestion={
                        "before": name,
                        "after": None,
                        "note": "이벤트·혜택 대신 이동한 곳에서 할 일을 적습니다.",
                    },
                )
            )
    return findings


# --------------------------------------------------------------------------
# 템플릿 유형(기본형·부가정보형·채널추가형·복합형)
# --------------------------------------------------------------------------

def normalize_template_type(value) -> str:
    raw = str(value or "BA").strip()
    if raw.upper() in TEMPLATE_TYPES:
        return raw.upper()
    for code, meta in TEMPLATE_TYPES.items():
        if raw == meta["label"]:
            return code
    return "BA"


def check_template(template_type, text: str, extra: str, buttons: list[dict]) -> tuple[list[dict], dict]:
    code = normalize_template_type(template_type)
    meta = TEMPLATE_TYPES[code]
    label = meta["label"]
    needs_extra = code in ("EX", "MI")
    needs_channel = code in ("AD", "MI")
    extra = (extra or "").strip()
    ac_buttons = [b for b in buttons if b["type"] == "AC"]
    findings: list[dict] = []

    if needs_extra:
        if not extra:
            findings.append(
                finding(
                    "length",
                    "warn",
                    "부가정보가 비어 있음",
                    f"{label}은 본문 아래 부가정보를 함께 등록합니다. 비워 두면 유형이 기본형으로 바뀝니다.",
                    where="부가정보",
                    suggestion={
                        "before": "",
                        "after": "■ 이용안내\n- 운영시간: 평일 09:00~18:00\n- 고객센터: 1588-1234",
                        "note": "매번 같은 안내(운영시간, 고객센터)를 부가정보에 둡니다.",
                    },
                )
            )
        else:
            if len(extra) > TEMPLATE_LIMITS["extra_chars"]:
                findings.append(
                    finding(
                        "length",
                        "block",
                        "부가정보 500자 초과",
                        f"부가정보가 {len(extra)}자입니다. 부가정보는 500자까지 쓸 수 있습니다.",
                        evidence=f"{len(extra)}자",
                        where="부가정보",
                        suggestion={"before": f"{len(extra)}자", "after": "500자 이하", "note": "반복 안내는 한 줄로 줄입니다."},
                    )
                )
            var_hit = VAR_RE.search(extra)
            if var_hit:
                findings.append(
                    finding(
                        "var_format",
                        "block",
                        "부가정보에 변수 사용",
                        "부가정보에는 변수를 쓸 수 없습니다. #{ }가 글자 그대로 노출됩니다.",
                        evidence=var_hit.group(0),
                        where="부가정보",
                        suggestion={"before": var_hit.group(0), "after": None, "note": "변수는 본문으로 옮기고 부가정보는 고정 문구로 씁니다."},
                    )
                )
            total = len(text) + len(extra)
            if total > TEMPLATE_LIMITS["total_chars"]:
                findings.append(
                    finding(
                        "length",
                        "note",
                        "본문과 부가정보 합계 1,000자 초과",
                        f"본문 {len(text)}자 + 부가정보 {len(extra)}자 = {total}자입니다. 유형별 총 길이 기준은 콘솔 안내를 확인하세요.",
                        evidence=f"{total}자",
                        where="부가정보",
                    )
                )
    elif extra:
        findings.append(
            finding(
                "length",
                "note",
                "유형에 없는 부가정보",
                f"{label}에는 부가정보가 없습니다. 부가정보를 쓰려면 부가정보형이나 복합형을 고릅니다.",
                evidence=f"{len(extra)}자",
                where="부가정보",
            )
        )

    if needs_channel:
        if not ac_buttons:
            findings.append(
                finding(
                    "buttons",
                    "warn",
                    "채널 추가 버튼 없음",
                    f"{label}은 AC(채널추가) 버튼이 있어야 합니다. 없으면 유형이 기본형으로 바뀝니다.",
                    where="버튼",
                    suggestion={
                        "before": "",
                        "after": "AC · 채널 추가",
                        "note": "채널 추가 버튼 이름은 '채널 추가'로 고정됩니다.",
                    },
                )
            )
        elif len(ac_buttons) > 1:
            findings.append(
                finding(
                    "buttons",
                    "warn",
                    "채널 추가 버튼 중복",
                    f"AC 버튼이 {len(ac_buttons)}개입니다. 채널 추가 버튼은 하나만 붙입니다.",
                    evidence=f"AC {len(ac_buttons)}개",
                    where="버튼",
                )
            )
    elif ac_buttons:
        findings.append(
            finding(
                "buttons",
                "warn",
                "유형과 맞지 않는 채널 추가 버튼",
                f"{label}에 AC 버튼을 붙였습니다. 채널추가형이나 복합형을 고르거나 AC 버튼을 빼야 합니다.",
                evidence="AC",
                where="버튼",
                suggestion={"before": "AC", "after": None, "note": "채널 추가 버튼은 채널추가형과 복합형에서만 씁니다."},
            )
        )

    extra_ok = bool(extra) and len(extra) <= TEMPLATE_LIMITS["extra_chars"] and not VAR_RE.search(extra)
    if needs_extra and extra:
        if VAR_RE.search(extra):
            extra_detail = "변수 사용"
        elif len(extra) > TEMPLATE_LIMITS["extra_chars"]:
            extra_detail = f"{len(extra)}자"
        else:
            extra_detail = f"{len(extra)}자"
    else:
        extra_detail = "필요"
    channel_ok = len(ac_buttons) == 1
    rows = [
        {
            "id": "body",
            "label": "본문 1,000자",
            "status": "fail" if len(text) > LIMITS["body_chars"] else "pass",
            "detail": f"{len(text)}자",
        },
        {
            "id": "extra",
            "label": "부가정보 500자",
            "status": ("pass" if extra_ok else "fail") if needs_extra else "na",
            "detail": extra_detail if needs_extra else "이 유형에는 없음",
        },
        {
            "id": "channel",
            "label": "채널 추가(AC) 버튼",
            "status": ("pass" if channel_ok else "fail") if needs_channel else "na",
            "detail": (f"{len(ac_buttons)}개" if needs_channel else ("이 유형에는 없음" if not ac_buttons else "유형 불일치")),
        },
    ]
    return findings, {"type": code, "label": label, "desc": meta["desc"], "rows": rows}


# --------------------------------------------------------------------------
# 발송 맥락(받는 사람·근거·시점)
# --------------------------------------------------------------------------

RECIPIENT_RE = re.compile(r"#\{\s*(?:이름|고객명|회원명|수신자|성함|고객|회원)[^}]*\}|(?:고객|회원|수신자|성함)\s*님")
REFERENCE_RE = re.compile(
    r"#\{\s*(?:주문|예약|접수|운송장|계약|회원|청구|결제|신청|상담)[^}]*\}|"
    r"(?:주문|예약|접수|운송장|계약|회원|청구|결제|신청|상담)\s*(?:번호|no\.?)\s*[:：]?\s*[\w-]{4,}|"
    r"\d{6,}",
    re.I,
)
TIME_RE = re.compile(
    r"오늘|내일|모레|어제|오전|오후|\d{1,2}\s*시|\d{1,2}\s*월\s*\d{1,2}\s*일|"
    r"\d{4}[-./]\d{1,2}[-./]\d{1,2}|까지|이내|당일|D-\d"
)


def check_context(text: str) -> list[dict]:
    if not text.strip():
        return []
    has_info = _has_info(text)
    if not has_info and not VAR_RE.search(text):
        return []
    recipient = bool(RECIPIENT_RE.search(text))
    reference = bool(REFERENCE_RE.search(text))
    markers = {hint for hint in INFO_HINTS if hint in text}
    findings: list[dict] = []
    if markers and markers <= {"안내"}:
        findings.append(
            finding(
                "purpose",
                "warn",
                "받는 이유가 드러나지 않음",
                "'안내드립니다'만으로는 왜 이 메시지를 받는지 알 수 없습니다. 주문·예약·접수 중 무엇에 대한 안내인지 적습니다.",
                evidence=_clip(text, 40),
                suggestion={
                    "before": _clip(text, 40),
                    "after": "#{이름}님, 11월 30일 주문하신 상품의 배송 일정을 안내드립니다.",
                    "note": "첫 문장에 발송 근거(주문·예약·접수)와 시점을 함께 씁니다.",
                },
            )
        )
    elif not recipient and not reference:
        findings.append(
            finding(
                "purpose",
                "warn",
                "받는 사람이 드러나지 않음",
                "누구에게 보내는 메시지인지, 무엇을 근거로 보내는지가 본문에 없습니다. 수신자는 받는 이유를 알 수 없어 반려되기 쉬운 형태입니다.",
                evidence=_clip(text, 40),
                suggestion={
                    "before": _clip(text, 40),
                    "after": "#{이름}님, 주문번호 #{주문번호} 건을 안내드립니다.",
                    "note": "첫 문장에 받는 사람과 근거(주문·예약·접수 번호)를 씁니다.",
                },
            )
        )
    elif not TIME_RE.search(text):
        findings.append(
            finding(
                "purpose",
                "note",
                "발송 시점 표현이 없음",
                "날짜나 시간 표현이 없습니다. 언제 기준 안내인지 밝히면 정보성 메시지로 읽힙니다.",
                evidence="",
            )
        )
    return findings


# --------------------------------------------------------------------------
# 전체 검사
# --------------------------------------------------------------------------

def check(body: str, buttons=None, template_type="BA", extra="") -> dict:
    text = (body or "").replace("\r\n", "\n").replace("\r", "\n")
    buttons = _normalize_buttons(buttons)
    template_findings, template = check_template(template_type, text, extra or "", buttons)

    var_findings, format_findings = _variable_findings(text)
    findings = (
        check_phrases(text)
        + var_findings
        + format_findings
        + check_length(text)
        + check_special(text)
        + check_layout(text)
        + check_buttons(buttons)
        + check_button_copy(buttons)
        + check_links(buttons)
        + check_purpose(text)
        + check_context(text)
        + template_findings
    )

    # 같은 항목이 너무 많으면 접는다.
    grouped: dict[str, list[dict]] = {}
    order: list[str] = []
    for f in findings:
        if f["check"] not in grouped:
            grouped[f["check"]] = []
            order.append(f["check"])
        grouped[f["check"]].append(f)

    final: list[dict] = []
    for check_id in order:
        items = grouped[check_id]
        items.sort(key=lambda f: (-SEV_RANK[f["severity"]], f["span"][0] if f["span"] else 10**9))
        final.extend(items[:5])
        if len(items) > 5 and items[5:]:
            extra = len(items[5:])
            final.append(
                finding(
                    check_id,
                    "note",
                    f"같은 항목 {extra}건 더 있음",
                    f"목록에는 위 5건만 표시했습니다. 같은 항목이 {extra}건 더 있습니다.",
                )
            )

    final.sort(key=lambda f: (-SEV_RANK[f["severity"]], f["span"][0] if f["span"] else 10**9))

    block_count = sum(1 for f in final if f["severity"] == "block")
    warn_count = sum(1 for f in final if f["severity"] == "warn")
    note_count = sum(1 for f in final if f["severity"] == "note")

    if block_count:
        level, label = "block", "반려 유력"
        reason = f"차단 {block_count}건이 있습니다. 그대로 제출하면 반려될 가능성이 높습니다."
    elif warn_count:
        level, label = "warn", "수정 권장"
        reason = f"차단 항목은 없습니다. 경고 {warn_count}건을 고치면 통과 가능성이 올라갑니다."
    else:
        level, label = "pass", "통과 가능"
        reason = "차단·경고 항목이 없습니다. 심사 결과를 보장하지 않습니다."

    checks = []
    for meta in CHECK_META:
        items = [f for f in final if f["check"] == meta["id"]]
        sevs = {f["severity"] for f in items}
        if meta["id"] in ("buttons", "links") and not buttons:
            status = "na"
        elif meta["id"] in ("variables", "var_format", "length", "special", "layout", "purpose") and not text.strip():
            status = "na"
        elif "block" in sevs:
            status = "block"
        elif "warn" in sevs:
            status = "warn"
        elif "note" in sevs:
            status = "note"
        else:
            status = "pass"
        checks.append({"id": meta["id"], "status": status, "count": len(items)})

    matches = list(VAR_RE.finditer(text))
    unique_vars = list(dict.fromkeys(m.group(1).strip() for m in matches if m.group(1).strip()))
    emoji_count = len(EMOJI_RE.findall(text))

    return {
        "verdict": {
            "level": level,
            "label": label,
            "reason": reason,
            "block_count": block_count,
            "warn_count": warn_count,
            "note_count": note_count,
        },
        "checks": checks,
        "findings": final,
        "stats": {
            "chars": len(text),
            "char_limit": LIMITS["body_chars"],
            "lines": len(text.split("\n")) if text else 0,
            "variables": len(matches),
            "unique_variables": len(unique_vars),
            "buttons": len(buttons),
            "emoji": emoji_count,
        },
        "variables": unique_vars,
        "template": template,
        "rewrite": build_rewrite(text, final),
        "disclaimer": "카카오 심사 결과를 보장하지 않습니다. 반려 가능성을 줄이는 사전 점검입니다.",
    }
