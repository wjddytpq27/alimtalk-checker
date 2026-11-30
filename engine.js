/* 알림톡 검수 — 검수 엔진(순수 자바스크립트).
   checker/engine.py 를 정적 호스팅에서 그대로 쓰기 위해 옮긴 것이다.
   어휘는 web/lexicon.js(생성물), 규칙 로직은 이 파일만 고친다. */
(function (root) {
  "use strict";

  const L = root.ALIMTALK_LEXICON;
  if (!L) throw new Error("lexicon.js를 먼저 불러와야 합니다");

  const SEV_RANK = { block: 3, warn: 2, note: 1 };
  const SEV_LABEL = { block: "차단", warn: "경고", note: "참고" };

  const VAR_SRC = "#\\{([^{}]*)\\}";
  const VAR_ONE = new RegExp(VAR_SRC);
  const VAR_ALL = new RegExp(VAR_SRC, "g");
  const EMOJI_SRC = "[\\u{1F000}-\\u{1F0FF}\\u{1F300}-\\u{1FAFF}\\u{2600}-\\u{27BF}\\u{2B00}-\\u{2BFF}\\uFE0F]";
  const EMOJI_ALL = new RegExp(EMOJI_SRC, "gu");
  const DECO_SRC = "[★☆♥♡◆◇■□●○▲△▼▽▶◀►◄]";
  const DECO_ALL = new RegExp(DECO_SRC, "g");
  const REPEAT_PUNCT = /[!?]{2,}|~{2,}|\.{4,}/;
  const REPEAT_PUNCT_ALL = /[!?]{2,}|~{2,}|\.{4,}/g;
  const REPEAT_CHAR = /([^\d\s])\1{4,}/;

  const RECIPIENT_RE = /#\{\s*(?:이름|고객명|회원명|수신자|성함|고객|회원)[^}]*\}|(?:고객|회원|수신자|성함)\s*님/;
  const REFERENCE_RE = new RegExp(
    "#\\{\\s*(?:주문|예약|접수|운송장|계약|회원|청구|결제|신청|상담)[^}]*\\}|" +
      "(?:주문|예약|접수|운송장|계약|회원|청구|결제|신청|상담)\\s*(?:번호|no\\.?)\\s*[:：]?\\s*[\\w-]{4,}|" +
      "\\d{6,}",
    "i"
  );
  const TIME_RE = /오늘|내일|모레|어제|오전|오후|\d{1,2}\s*시|\d{1,2}\s*월\s*\d{1,2}\s*일|\d{4}[-./]\d{1,2}[-./]\d{1,2}|까지|이내|당일|D-\d/;

  /* 값 길이는 파이썬처럼 코드포인트 기준으로 센다. (이모지 1자) */
  function cpLen(text) {
    let n = 0;
    for (const _ of text) n += 1;
    return n;
  }

  function lineNo(text, pos) {
    let count = 1;
    const upto = Math.max(0, pos);
    for (let i = 0; i < upto && i < text.length; i += 1) {
      if (text[i] === "\n") count += 1;
    }
    return count;
  }

  function sentenceBounds(text, pos) {
    let start = 0;
    for (const delim of [".", "!", "?", "\n", "。"]) {
      const idx = text.lastIndexOf(delim, pos - 1);
      if (idx + 1 > start) start = idx + 1;
    }
    let end = text.length;
    for (const delim of [".", "!", "?", "\n", "。"]) {
      const idx = text.indexOf(delim, pos);
      if (idx !== -1 && idx + 1 < end) end = idx + 1;
    }
    return [start, end];
  }

  function sentenceAt(text, start, end) {
    return text.slice(start, end).trim();
  }

  function hasInfo(text) {
    return L.INFO_MARKERS.some((hint) => text.includes(hint));
  }

  function infoOnly(text) {
    let cleaned = text;
    for (const row of ROWS) {
      const phrase = row[0];
      if (cleaned.includes(phrase)) cleaned = cleaned.split(phrase).join(" ");
    }
    return hasInfo(cleaned);
  }

  function clip(text, limit) {
    const max = limit || 70;
    const flat = text.split(/\s+/).filter(Boolean).join(" ");
    if (cpLen(flat) <= max) return flat;
    return Array.from(flat).slice(0, max - 1).join("") + "…";
  }

  function finding(check, severity, title, detail, extra) {
    const opt = extra || {};
    return {
      check: check,
      severity: severity,
      title: title,
      detail: detail,
      evidence: opt.evidence === undefined ? null : opt.evidence,
      span: opt.span ? [opt.span[0], opt.span[1]] : null,
      where: opt.where === undefined ? null : opt.where,
      suggestion: opt.suggestion || null,
    };
  }

  /* ------------------------------------------------------------ 표현 사전 */
  const ROWS = (function buildRows() {
    const rows = [];
    L.PROMO_BLOCK.forEach(([phrase, category]) => {
      if (category !== "price_hype") rows.push([phrase, "promo_urge", "block", category]);
    });
    L.PROMO_WARN.forEach(([phrase, category]) => rows.push([phrase, "promo_urge", "warn", category]));
    L.PROMO_BLOCK.forEach(([phrase, category]) => {
      if (category === "price_hype") rows.push([phrase, "ad_copy", "block", category]);
    });
    L.FREEBIE_BLOCK.forEach(([phrase, category]) => rows.push([phrase, "ad_copy", "block", category]));
    L.AD_WARN.forEach(([phrase, category]) => rows.push([phrase, "ad_copy", "warn", category]));
    L.CIRCUMVENT.forEach(([phrase, category]) =>
      rows.push([phrase, category === "urge_purchase" ? "promo_urge" : "ad_copy", "warn", category])
    );
    L.APP_BLOCK.forEach(([phrase, category]) => rows.push([phrase, "app_channel", "block", category]));
    L.CHANNEL_WARN.forEach(([phrase, category]) => rows.push([phrase, "app_channel", "warn", category]));
    L.SUPERLATIVE.forEach(([phrase, category]) => rows.push([phrase, "superlative", "warn", category]));
    L.AD_LABEL.forEach(([phrase, category]) => rows.push([phrase, "ad_copy", "block", category]));
    return rows;
  })();

  function adHits(text) {
    const lowered = text.toLowerCase();
    const candidates = [];
    for (const row of ROWS) {
      const phrase = row[0];
      const needle = phrase.toLowerCase();
      let pos = lowered.indexOf(needle);
      while (pos !== -1) {
        candidates.push({
          start: pos,
          end: pos + phrase.length,
          phrase: phrase,
          check: row[1],
          severity: row[2],
          category: row[3],
        });
        pos = lowered.indexOf(needle, pos + 1);
      }
    }
    candidates.sort((a, b) => b.end - b.start - (a.end - a.start) || a.start - b.start);
    const accepted = [];
    for (const cand of candidates) {
      if (accepted.some((a) => cand.start < a.end && a.start < cand.end)) continue;
      accepted.push(cand);
    }
    accepted.sort((a, b) => a.start - b.start);
    return accepted;
  }

  const TITLES = {
    urge_purchase: "구매를 재촉하는 문구",
    urge_urgency: "긴급·희소성을 강조하는 문구",
    price_hype: "가격·할인을 강조하는 문구",
    freebie: "사은품·증정 문구",
    ad_general: "광고성 문구",
    app_install: "앱 설치 유도",
    channel_add: "채널 추가 유도",
    superlative: "최상급·보장 표현",
    ad_label: "광고 표기 문구",
  };

  const BASE_DETAILS = {
    urge_purchase: "수신자의 구매 행동을 유도하는 표현입니다. 알림톡은 정보성 메시지만 발송할 수 있습니다.",
    urge_urgency: "마감·수량을 강조해 구매를 재촉하는 표현입니다. 광고성으로 분류됩니다.",
    price_hype: "가격·할인을 앞세운 표현입니다. 결제 안내에서 금액만 사실로 표기하세요.",
    freebie: "사은품·증정을 알리는 문구는 광고성으로 분류됩니다.",
    ad_general: "이벤트·쿠폰·적립을 알리는 표현입니다. 발급·당첨·결제 사실만 남기면 정보성으로 볼 수 있습니다.",
    app_install: "앱 설치를 유도하는 문구는 알림톡 심사에서 반려 사유입니다.",
    channel_add: "채널 추가·수신 동의를 요구하는 문구는 광고성으로 볼 수 있습니다.",
    superlative: "근거 없는 최상급·보장 표현은 심사와 표시광고법에서 문제가 됩니다.",
    ad_label: "광고 표기가 붙은 문구는 알림톡으로 보낼 수 없습니다.",
  };

  function checkPhrases(text) {
    const hits = adHits(text);
    if (!hits.length) return [];

    const blockSentences = new Set();
    for (const hit of hits) {
      if (hit.severity === "block") {
        const [s, e] = sentenceBounds(text, hit.start);
        blockSentences.add(s + ":" + e);
      }
    }

    const groups = new Map();
    const order = [];
    for (const hit of hits) {
      const [s, e] = sentenceBounds(text, hit.start);
      if (hit.severity !== "block" && blockSentences.has(s + ":" + e)) continue;
      const key = hit.check + "|" + hit.category + "|" + s + "|" + e;
      if (!groups.has(key)) {
        groups.set(key, { hits: [], span: [s, e] });
        order.push(key);
      }
      groups.get(key).hits.push(hit);
    }

    const findings = [];
    for (const key of order) {
      const group = groups.get(key);
      const first = group.hits[0];
      const sentence = sentenceAt(text, group.span[0], group.span[1]);
      const phrases = [];
      for (const h of group.hits) if (!phrases.includes(h.phrase)) phrases.push(h.phrase);
      let severity = first.severity;
      const category = first.category;
      const fix = L.CATEGORY_FIX[category] || {};
      let detailNote = "";

      if (severity === "warn" && infoOnly(sentence) && (first.check === "ad_copy" || first.check === "superlative")) {
        severity = "note";
        detailNote = " 문장에 결제·발급 같은 사실 정보가 있어 정보성으로 인정될 수 있습니다. 확인 후 유지하세요.";
      }

      let suggestion = null;
      if (Object.keys(fix).length) {
        suggestion = {
          before: sentence ? clip(sentence) : clip(phrases.join(", ")),
          after: fix.after === undefined ? null : fix.after,
          note: fix.note || "",
        };
      }

      findings.push(
        finding(
          first.check,
          severity,
          TITLES[category] || "광고성 문구",
          (BASE_DETAILS[category] || "") + detailNote,
          {
            evidence: phrases.join(", "),
            span: group.span,
            where: "본문 " + lineNo(text, group.span[0]) + "줄",
            suggestion: suggestion,
          }
        )
      );
    }
    return findings;
  }

  /* --------------------------------------------------------------- 변수 */
  function matchAll(text, re) {
    return Array.from(text.matchAll(re));
  }

  function variableFindings(text) {
    const findings = [];
    const formatFindings = [];
    const matches = matchAll(text, VAR_ALL);
    const names = matches.map((m) => m[1]);
    const unique = [];
    for (const raw of names) {
      const name = raw.trim();
      if (name && !unique.includes(name)) unique.push(name);
    }

    if (unique.length) {
      if (unique.length > L.LIMITS.variables) {
        findings.push(
          finding(
            "variables",
            "block",
            "변수 40개 초과",
            "변수 " + unique.length + "개를 사용했습니다. 카카오 알림톡은 변수를 40개까지 허용합니다.",
            {
              evidence: "변수 " + unique.length + "개",
              suggestion: {
                before: "#" + "{" + unique[0] + "}, #" + "{" + (unique[1] || "") + "} … 총 " + unique.length + "개",
                after: null,
                note: "반복되는 값은 본문에서 한 번만 쓰고, 나머지는 주문 조회 링크로 넘깁니다.",
              },
            }
          )
        );
      } else if (names.length > L.LIMITS.variables) {
        findings.push(
          finding(
            "variables",
            "warn",
            "변수 사용 횟수 40회 초과",
            "변수 " + names.length + "회, 고유 변수 " + unique.length + "개입니다. 반복 사용도 심사에서 확인합니다.",
            { evidence: "변수 " + names.length + "회" }
          )
        );
      }
    }

    const strippedRaw = text.replace(VAR_ALL, "");
    const stripped = strippedRaw.replace(/[\s.,!?~…·:;'"()[\]{}<>/\-]/g, "");
    if (matches.length && !stripped) {
      findings.push(
        finding(
          "variables",
          "block",
          "본문 전체가 변수",
          "변수만으로 본문을 구성하면 정보성 문장이 없어 반려됩니다. 수신자에게 전달할 사실을 문장으로 씁니다.",
          {
            evidence: clip(text),
            span: [0, text.length],
            suggestion: {
              before: clip(text),
              after: "#{이름}님, 주문하신 상품이 오늘 출고됩니다. 주문번호 #{주문번호}",
              note: "변수 앞뒤에 주문·배송 사실을 문장으로 붙입니다.",
            },
          }
        )
      );
    } else if (matches.length) {
      const varChars = matches.reduce((sum, m) => sum + cpLen(m[0]), 0);
      const visible = cpLen(text.replace(/\s/g, ""));
      if (visible && varChars / visible > 0.7) {
        findings.push(
          finding(
            "variables",
            "warn",
            "본문 대부분이 변수",
            "본문의 70% 이상이 변수입니다. 정보성 문장이 부족해 보일 수 있습니다.",
            { evidence: "변수 비중 " + Math.round((varChars / visible) * 100) + "%" }
          )
        );
      }
    }

    const run = text.match(/#\{[^{}]*\}(?:[ \t]*#\{[^{}]*\})+/);
    if (run) {
      const start = run.index;
      findings.push(
        finding("variables", "warn", "변수 연속 배치", "변수 사이에 문장이 없습니다. 값이 비어 있으면 붙어서 노출됩니다.", {
          evidence: clip(run[0], 50),
          span: [start, start + run[0].length],
          where: "본문 " + lineNo(text, start) + "줄",
          suggestion: {
            before: clip(run[0], 50),
            after: "#{이름}님, 주문번호 #{주문번호}로 출고되었습니다.",
            note: "변수 사이에 명사나 조사를 넣어 문장으로 만듭니다.",
          },
        })
      );
    }

    const same = text.match(/#\{([^{}]+)\}[ \t]*#\{\1\}/);
    if (same) {
      const start = same.index;
      findings.push(
        finding("variables", "warn", "같은 변수 연속 사용", "동일한 변수를 연달아 쓰면 한 값이 비었을 때 문장이 어색해집니다.", {
          evidence: clip(same[0], 40),
          span: [start, start + same[0].length],
          where: "본문 " + lineNo(text, start) + "줄",
        })
      );
    }

    const empty = text.match(/#\{\s*\}/);
    if (empty) {
      formatFindings.push(
        finding("var_format", "block", "빈 변수", "#{} 안에 변수명이 없습니다. 심사 등록 시 오류가 납니다.", {
          evidence: "#{}",
          span: [empty.index, empty.index + empty[0].length],
          suggestion: { before: "#{}", after: "#{이름}", note: "변수명을 넣습니다." },
        })
      );
    }

    const spaced = matches.find((m) => m[1] && (m[1] !== m[1].trim() || m[1].trim().includes(" ")));
    if (spaced) {
      const name = spaced[1];
      formatFindings.push(
        finding("var_format", "warn", "변수명 공백", "'#" + "{" + name + "}'에 공백이 있습니다. 공백 없이 씁니다.", {
          evidence: spaced[0],
          span: [spaced.index, spaced.index + spaced[0].length],
          where: "본문 " + lineNo(text, spaced.index) + "줄",
          suggestion: { before: spaced[0], after: "#{" + name.trim() + "}", note: "공백을 지웁니다." },
        })
      );
    }

    const longName = matches.find((m) => m[1] && cpLen(m[1]) > 20);
    if (longName) {
      formatFindings.push(
        finding("var_format", "warn", "변수명 20자 초과", "변수명이 길면 심사 화면에서 잘려 보입니다. 20자 이하로 줄입니다.", {
          evidence: clip(longName[0], 40),
          span: [longName.index, longName.index + longName[0].length],
        })
      );
    }

    const weird = matches.find((m) => m[1] && /[^가-힣a-zA-Z0-9_]/.test(m[1]));
    if (weird) {
      formatFindings.push(
        finding("var_format", "warn", "변수명에 특수문자", "변수명에는 한글·영문·숫자·밑줄만 쓸 수 있습니다.", {
          evidence: weird[0],
          span: [weird.index, weird.index + weird[0].length],
          suggestion: { before: weird[0], after: "#{이름}", note: "특수문자를 지웁니다." },
        })
      );
    }

    if (text.includes("#{")) {
      const covered = new Set();
      for (const m of matches) {
        for (let i = m.index; i < m.index + m[0].length; i += 1) covered.add(i);
      }
      const openers = matchAll(text, /#\{/g);
      for (const m of openers) {
        if (covered.has(m.index)) continue;
        let eol = text.indexOf("\n", m.index);
        if (eol === -1) eol = text.length;
        formatFindings.push(
          finding("var_format", "block", "변수 괄호 누락", "#{ 뒤에 닫는 }가 없습니다. 변수로 인식되지 않습니다.", {
            evidence: clip(text.slice(m.index, eol), 40),
            span: [m.index, Math.min(eol, m.index + 30)],
            where: "본문 " + lineNo(text, m.index) + "줄",
            suggestion: { before: clip(text.slice(m.index, eol), 40), after: "#{이름}", note: "닫는 괄호를 넣습니다." },
          })
        );
        break;
      }
    }

    const extra = text.match(/#\{[^{}]*\}\}/);
    if (extra) {
      formatFindings.push(
        finding("var_format", "warn", "변수 괄호 중복", "닫는 괄호가 두 개입니다. #{이름} 형식으로 고칩니다.", {
          evidence: extra[0],
          span: [extra.index, extra.index + extra[0].length],
          suggestion: { before: extra[0], after: extra[0].slice(0, -1), note: "} 하나를 지웁니다." },
        })
      );
    }

    const missingHash = text.match(/(?<![#{\p{L}\p{N}_])\{[\uAC00-\uD7A3A-Za-z][\uAC00-\uD7A3A-Za-z0-9_]{0,9}\}/u);
    if (missingHash) {
      formatFindings.push(
        finding("var_format", "warn", "변수 앞 # 누락", "변수는 #{이름} 형식입니다. # 없이 쓰면 일반 문장으로 발송됩니다.", {
          evidence: missingHash[0],
          span: [missingHash.index, missingHash.index + missingHash[0].length],
          suggestion: { before: missingHash[0], after: "#" + missingHash[0], note: "앞에 #을 붙입니다." },
        })
      );
    }

    const spaceHash = text.match(/#\s+\{[^{}]*\}/);
    if (spaceHash) {
      formatFindings.push(
        finding("var_format", "warn", "변수 형식 오류", "#과 { 사이에 공백이 있습니다. 붙여서 씁니다.", {
          evidence: spaceHash[0],
          span: [spaceHash.index, spaceHash.index + spaceHash[0].length],
          suggestion: { before: spaceHash[0], after: spaceHash[0].replace(" ", ""), note: "공백을 지웁니다." },
        })
      );
    }

    return [findings, formatFindings];
  }

  /* --------------------------------------------------- 글자수·특수문자·줄 */
  function checkLength(text) {
    const chars = cpLen(text);
    if (chars > L.LIMITS.body_chars) {
      return [
        finding(
          "length",
          "block",
          "본문 1,000자 초과",
          "현재 " + chars + "자입니다. " + (chars - L.LIMITS.body_chars) + "자를 줄여야 합니다.",
          {
            evidence: chars + "자",
            span: [L.LIMITS.body_chars, Math.min(chars, L.LIMITS.body_chars + 60)],
            suggestion: {
              before: chars + "자",
              after: "1,000자 이하",
              note: "목록은 상품명과 수량만 남기고, 안내 문장은 한 번만 씁니다.",
            },
          }
        ),
      ];
    }
    if (chars > L.LIMITS.body_warn_chars) {
      return [
        finding("length", "warn", "본문이 1,000자에 근접", "현재 " + chars + "자입니다. 1,000자를 넘으면 등록이 거부됩니다.", {
          evidence: chars + "자",
        }),
      ];
    }
    return [];
  }

  function checkSpecial(text) {
    const findings = [];
    const emojis = matchAll(text, EMOJI_ALL);
    if (emojis.length >= 3) {
      const unique = [];
      for (const m of emojis) if (!unique.includes(m[0])) unique.push(m[0]);
      findings.push(
        finding("special", "warn", "이모지 과다", "이모지 " + emojis.length + "개를 사용했습니다. 심사에서 장식 문자로 지적될 수 있습니다.", {
          evidence: unique.sort().join(" ").slice(0, 30),
          span: [emojis[0].index, emojis[0].index + emojis[0][0].length],
          where: "본문 " + lineNo(text, emojis[0].index) + "줄",
          suggestion: {
            before: clip(text.slice(emojis[0].index, emojis[emojis.length - 1].index + emojis[emojis.length - 1][0].length), 40),
            after: null,
            note: "이모지를 지우고 같은 내용을 문장으로 씁니다.",
          },
        })
      );
    } else if (emojis.length) {
      findings.push(
        finding("special", "note", "이모지 사용", "이모지 " + emojis.length + "개가 있습니다. 정보성 문구에서는 지적된 사례가 있습니다.", {
          evidence: emojis[0][0],
          span: [emojis[0].index, emojis[0].index + emojis[0][0].length],
        })
      );
    }

    const deco = matchAll(text, DECO_ALL);
    if (deco.length >= 3) {
      findings.push(
        finding("special", "warn", "장식 문자 과다", "★, ▶ 같은 장식 문자 " + deco.length + "개가 있습니다. 본문은 문장으로 씁니다.", {
          evidence: deco.slice(0, 8).map((m) => m[0]).join(""),
          span: [deco[0].index, deco[deco.length - 1].index + deco[deco.length - 1][0].length],
        })
      );
    }

    const punct = text.match(REPEAT_PUNCT);
    if (punct) {
      findings.push(
        finding("special", "warn", "반복 문장부호", "'" + punct[0] + "'처럼 문장부호를 반복했습니다. 느낌표는 한 번만 씁니다.", {
          evidence: punct[0],
          span: [punct.index, punct.index + punct[0].length],
          where: "본문 " + lineNo(text, punct.index) + "줄",
          suggestion: { before: punct[0], after: ".", note: "문장부호를 하나로 줄입니다." },
        })
      );
    }

    const repeat = text.match(REPEAT_CHAR);
    if (repeat) {
      findings.push(
        finding("special", "warn", "같은 문자 반복", "'" + repeat[0] + "'처럼 같은 문자를 5회 이상 반복했습니다.", {
          evidence: repeat[0],
          span: [repeat.index, repeat.index + repeat[0].length],
          where: "본문 " + lineNo(text, repeat.index) + "줄",
        })
      );
    }
    return findings;
  }

  function checkLayout(text) {
    const findings = [];
    const blank = text.match(/\n[ \t]*\n[ \t]*\n/);
    if (blank) {
      findings.push(
        finding("layout", "warn", "빈 줄 반복", "빈 줄이 두 줄 이상 이어집니다. 모바일에서 여백이 크게 보입니다.", {
          evidence: "빈 줄 2줄",
          span: [blank.index, blank.index + blank[0].length],
          where: "본문 " + lineNo(text, blank.index) + "줄",
          suggestion: { before: "빈 줄 2줄", after: "빈 줄 1줄", note: "빈 줄은 한 줄까지만 둡니다." },
        })
      );
    }
    const lines = text.split("\n");
    const longIdx = lines.findIndex((ln) => cpLen(ln) > L.LIMITS.line_chars);
    if (longIdx !== -1) {
      findings.push(
        finding("layout", "note", "긴 줄", longIdx + 1 + "줄이 " + cpLen(lines[longIdx]) + "자입니다. 모바일에서 줄바꿈 위치가 달라집니다.", {
          evidence: clip(lines[longIdx], 50),
          where: "본문 " + (longIdx + 1) + "줄",
        })
      );
    }
    if (lines.length > 20) {
      findings.push(
        finding("layout", "note", "줄 수 많음", "본문이 " + lines.length + "줄입니다. 목록은 상품명과 수량만 남깁니다.", {
          evidence: lines.length + "줄",
        })
      );
    }
    return findings;
  }

  /* ------------------------------------------------------------- 버튼 */
  function normalizeButtons(buttons) {
    const result = [];
    if (!Array.isArray(buttons)) return result;
    for (const item of buttons.slice(0, 20)) {
      if (!item || typeof item !== "object") continue;
      result.push({
        type: String(item.type === undefined ? "" : item.type).trim().toUpperCase(),
        name: String(item.name === undefined ? "" : item.name).trim(),
        link: String(item.link === undefined ? "" : item.link).trim(),
      });
    }
    return result;
  }

  function isPublicHost(host) {
    if (!host) return false;
    const bare = host.split(":")[0].toLowerCase();
    if (["localhost", "127.0.0.1", "0.0.0.0"].includes(bare) || bare.endsWith(".local")) return false;
    if (/^\d{1,3}(\.\d{1,3}){3}$/.test(bare)) return false;
    return bare.includes(".");
  }

  function checkButtons(buttons) {
    if (!buttons.length) return [];
    const findings = [];
    if (buttons.length > L.LIMITS.buttons) {
      findings.push(
        finding(
          "buttons",
          "block",
          "버튼 5개 초과",
          "버튼이 " + buttons.length + "개입니다. 알림톡은 버튼을 5개까지 붙일 수 있습니다.",
          {
            evidence: "버튼 " + buttons.length + "개",
            suggestion: {
              before: "버튼 " + buttons.length + "개",
              after: "버튼 5개 이하",
              note: "우선순위가 낮은 버튼은 빼고, 본문 링크로 안내합니다.",
            },
          }
        )
      );
    }
    const seen = new Set();
    buttons.forEach((btn, idx) => {
      const where = "버튼 " + (idx + 1);
      if (!btn.name) {
        findings.push(finding("buttons", "block", "버튼 이름 없음", where + "에 이름이 없습니다. 심사 등록 시 오류가 납니다.", { where: where }));
      } else if (cpLen(btn.name) > L.LIMITS.button_name) {
        findings.push(
          finding(
            "buttons",
            "warn",
            "버튼 이름 14자 초과",
            where + " '" + btn.name + "'은 " + cpLen(btn.name) + "자입니다. 카카오 기준은 14자입니다.",
            {
              evidence: btn.name,
              where: where,
              suggestion: { before: btn.name, after: btn.name.slice(0, 12), note: "14자 이하로 줄입니다." },
            }
          )
        );
      }
      if (btn.name && seen.has(btn.name)) {
        findings.push(
          finding("buttons", "warn", "버튼 이름 중복", "'" + btn.name + "' 버튼이 두 번 있습니다.", { evidence: btn.name, where: where })
        );
      }
      seen.add(btn.name);
      if (btn.type && !L.BUTTON_TYPES[btn.type]) {
        findings.push(
          finding(
            "buttons",
            "warn",
            "지원하지 않는 버튼 타입",
            "'" + btn.type + "'는 알림톡 버튼 타입이 아닙니다. WL, AL, DS, BK, MD, AC, BT, BC 중 하나를 씁니다.",
            { evidence: btn.type, where: where }
          )
        );
      }
      if (btn.type === "WL" && btn.link.startsWith("http://")) {
        findings.push(
          finding("links", "warn", "http 링크", where + " 링크가 http://입니다. https://로 바꿉니다.", {
            evidence: btn.link,
            where: where,
            suggestion: {
              before: btn.link,
              after: "https://" + btn.link.slice("http://".length),
              note: "보안 연결(https)을 씁니다.",
            },
          })
        );
      }
    });
    return findings;
  }

  function checkButtonCopy(buttons) {
    const findings = [];
    buttons.forEach((btn, idx) => {
      const name = btn.name;
      if (!name) return;
      const lowered = name.toLowerCase();
      const where = "버튼 " + (idx + 1);
      const blockHit = L.BUTTON_PROMO_BLOCK.find((p) => lowered.includes(p.toLowerCase()));
      if (blockHit) {
        findings.push(
          finding(
            "buttons",
            "block",
            "버튼 이름에 구매 유도",
            where + " '" + name + "'은 누르는 일이 아니라 사고 싶게 만드는 이름입니다. 버튼 이름에는 기능만 적습니다.",
            {
              evidence: blockHit,
              where: where,
              suggestion: {
                before: name,
                after: null,
                note: "주문 조회, 배송 조회처럼 버튼을 눌렀을 때 되는 일을 이름으로 씁니다.",
              },
            }
          )
        );
        return;
      }
      const warnHit = L.BUTTON_PROMO_WARN.find((p) => lowered.includes(p.toLowerCase()));
      if (warnHit) {
        findings.push(
          finding(
            "buttons",
            "warn",
            "버튼 이름에 광고성 표현",
            where + " '" + name + "'에 '" + warnHit + "'가 들어 있습니다. 버튼 이름은 화면에 그대로 노출됩니다.",
            {
              evidence: warnHit,
              where: where,
              suggestion: {
                before: name,
                after: null,
                note: "이벤트·혜택 대신 이동한 곳에서 할 일을 적습니다.",
              },
            }
          )
        );
      }
    });
    return findings;
  }

  function checkLinks(buttons) {
    const findings = [];
    buttons.forEach((btn, idx) => {
      const where = "버튼 " + (idx + 1);
      const link = btn.link;
      if (btn.type === "WL") {
        if (!link) {
          findings.push(
            finding("links", "block", "웹링크 버튼에 URL 없음", where + " '" + (btn.name || "(이름 없음)") + "'에 링크가 없습니다.", {
              where: where,
              suggestion: { before: "", after: "https://example.com/order", note: "심사 시 접근 가능한 주소를 넣습니다." },
            })
          );
          return;
        }
        if (!/^https?:\/\//i.test(link)) {
          findings.push(
            finding("links", "block", "URL에 http·https 누락", where + " '" + link + "'에 http:// 또는 https://가 없습니다. 심사에서 링크 오류로 반려됩니다.", {
              evidence: link,
              where: where,
              suggestion: { before: link, after: "https://" + link.replace(/^\/+/, ""), note: "주소 앞에 https://를 붙입니다." },
            })
          );
          return;
        }
      }
      if (btn.type === "AL" && link && !link.includes("://")) {
        findings.push(
          finding("links", "warn", "앱링크 형식 오류", where + " 앱링크 '" + link + "'에 앱 스킴이 없습니다.", { evidence: link, where: where })
        );
      }
      if ((btn.type !== "WL" && btn.type !== "AL") || !link) return;
      if (link.includes(" ")) {
        findings.push(
          finding("links", "block", "URL에 공백", where + " 링크에 공백이 있습니다. 인코딩하거나 공백을 지웁니다.", {
            evidence: clip(link, 60),
            where: where,
          })
        );
      }
      if (/#\{[^{}]*\}/.test(link)) {
        const schemeEnd = link.indexOf("://");
        let hostEnd = schemeEnd >= 0 ? link.indexOf("/", schemeEnd + 3) : -1;
        if (hostEnd === -1) hostEnd = link.length;
        for (const m of matchAll(link, /#\{[^{}]*\}/g)) {
          if (schemeEnd >= 0 && m.index < hostEnd) {
            findings.push(
              finding("links", "block", "도메인에 변수 사용", where + " 링크의 도메인에 변수를 쓸 수 없습니다. 도메인은 고정입니다.", {
                evidence: link,
                where: where,
                suggestion: {
                  before: link,
                  after: "https://example.com/order/#{주문번호}",
                  note: "변수는 경로 마지막에만 둡니다.",
                },
              })
            );
          } else {
            const tail = link.slice(m.index + m[0].length).split("?")[0];
            if (tail.includes("/") || (tail && !tail.startsWith("?") && !tail.startsWith("#"))) {
              findings.push(
                finding("links", "warn", "링크 안 변수 위치", where + " 변수가 경로 중간에 있습니다. 변수는 링크 마지막 경로에만 둡니다.", {
                  evidence: link,
                  where: where,
                  suggestion: { before: link, after: link.slice(0, m.index) + "#{주문번호}", note: "변수를 주소 끝으로 옮깁니다." },
                })
              );
            }
            break;
          }
        }
      }
      const hostMatch = link.match(/^https?:\/\/([^/?#]+)/i);
      if (hostMatch && !isPublicHost(hostMatch[1])) {
        findings.push(
          finding("links", "warn", "접속할 수 없는 주소", where + " '" + hostMatch[1] + "'은 외부에서 접속할 수 없는 주소입니다. 심사에서 링크 확인이 실패합니다.", {
            evidence: hostMatch[1],
            where: where,
          })
        );
      }
    });
    return findings;
  }

  /* ------------------------------------------------------------- 목적 */
  function checkPurpose(text) {
    if (!text.trim()) return [];
    if (hasInfo(text) || VAR_ONE.test(text)) return [];
    return [
      finding("purpose", "warn", "정보성 목적이 드러나지 않음", "주문·배송·예약 같은 발송 목적을 찾지 못했습니다. 정보성 문장을 넣습니다.", {
        evidence: "",
        suggestion: {
          before: clip(text, 40),
          after: "#{이름}님, 주문하신 상품이 오늘 출고됩니다.",
          note: "누구에게 무엇을 알리는 메시지인지 첫 문장에 씁니다.",
        },
      }),
    ];
  }

  function checkContext(text) {
    if (!text.trim()) return [];
    if (!hasInfo(text) && !VAR_ONE.test(text)) return [];
    const recipient = RECIPIENT_RE.test(text);
    const reference = REFERENCE_RE.test(text);
    const markers = L.INFO_MARKERS.filter((hint) => text.includes(hint));
    const findings = [];
    if (markers.length && markers.every((m) => m === "안내")) {
      findings.push(
        finding(
          "purpose",
          "warn",
          "받는 이유가 드러나지 않음",
          "'안내드립니다'만으로는 왜 이 메시지를 받는지 알 수 없습니다. 주문·예약·접수 중 무엇에 대한 안내인지 적습니다.",
          {
            evidence: clip(text, 40),
            suggestion: {
              before: clip(text, 40),
              after: "#{이름}님, 11월 30일 주문하신 상품의 배송 일정을 안내드립니다.",
              note: "첫 문장에 발송 근거(주문·예약·접수)와 시점을 함께 씁니다.",
            },
          }
        )
      );
    } else if (!recipient && !reference) {
      findings.push(
        finding(
          "purpose",
          "warn",
          "받는 사람이 드러나지 않음",
          "누구에게 보내는 메시지인지, 무엇을 근거로 보내는지가 본문에 없습니다. 수신자는 받는 이유를 알 수 없어 반려되기 쉬운 형태입니다.",
          {
            evidence: clip(text, 40),
            suggestion: {
              before: clip(text, 40),
              after: "#{이름}님, 주문번호 #{주문번호} 건을 안내드립니다.",
              note: "첫 문장에 받는 사람과 근거(주문·예약·접수 번호)를 씁니다.",
            },
          }
        )
      );
    } else if (!TIME_RE.test(text)) {
      findings.push(
        finding("purpose", "note", "발송 시점 표현이 없음", "날짜나 시간 표현이 없습니다. 언제 기준 안내인지 밝히면 정보성 메시지로 읽힙니다.", {
          evidence: "",
        })
      );
    }
    return findings;
  }

  /* ------------------------------------------------------- 템플릿 유형 */
  function normalizeTemplateType(value) {
    const raw = String(value === undefined || value === null || value === "" ? "BA" : value).trim();
    if (L.TEMPLATE_TYPES[raw.toUpperCase()]) return raw.toUpperCase();
    for (const code of Object.keys(L.TEMPLATE_TYPES)) {
      if (raw === L.TEMPLATE_TYPES[code].label) return code;
    }
    return "BA";
  }

  function checkTemplate(templateType, text, extraRaw, buttons) {
    const code = normalizeTemplateType(templateType);
    const meta = L.TEMPLATE_TYPES[code];
    const label = meta.label;
    const needsExtra = code === "EX" || code === "MI";
    const needsChannel = code === "AD" || code === "MI";
    const extra = String(extraRaw || "").trim();
    const acButtons = buttons.filter((b) => b.type === "AC");
    const findings = [];

    if (needsExtra) {
      if (!extra) {
        findings.push(
          finding(
            "length",
            "warn",
            "부가정보가 비어 있음",
            label + "은 본문 아래 부가정보를 함께 등록합니다. 비워 두면 유형이 기본형으로 바뀝니다.",
            {
              where: "부가정보",
              suggestion: {
                before: "",
                after: "■ 이용안내\n- 운영시간: 평일 09:00~18:00\n- 고객센터: 1588-1234",
                note: "매번 같은 안내(운영시간, 고객센터)를 부가정보에 둡니다.",
              },
            }
          )
        );
      } else {
        if (cpLen(extra) > L.TEMPLATE_LIMITS.extra_chars) {
          findings.push(
            finding("length", "block", "부가정보 500자 초과", "부가정보가 " + cpLen(extra) + "자입니다. 부가정보는 500자까지 쓸 수 있습니다.", {
              evidence: cpLen(extra) + "자",
              where: "부가정보",
              suggestion: { before: cpLen(extra) + "자", after: "500자 이하", note: "반복 안내는 한 줄로 줄입니다." },
            })
          );
        }
        const varHit = extra.match(VAR_ONE);
        if (varHit) {
          findings.push(
            finding("var_format", "block", "부가정보에 변수 사용", "부가정보에는 변수를 쓸 수 없습니다. #{ }가 글자 그대로 노출됩니다.", {
              evidence: varHit[0],
              where: "부가정보",
              suggestion: { before: varHit[0], after: null, note: "변수는 본문으로 옮기고 부가정보는 고정 문구로 씁니다." },
            })
          );
        }
        const total = cpLen(text) + cpLen(extra);
        if (total > L.TEMPLATE_LIMITS.total_chars) {
          findings.push(
            finding(
              "length",
              "note",
              "본문과 부가정보 합계 1,000자 초과",
              "본문 " + cpLen(text) + "자 + 부가정보 " + cpLen(extra) + "자 = " + total + "자입니다. 유형별 총 길이 기준은 콘솔 안내를 확인하세요.",
              { evidence: total + "자", where: "부가정보" }
            )
          );
        }
      }
    } else if (extra) {
      findings.push(
        finding("length", "note", "유형에 없는 부가정보", label + "에는 부가정보가 없습니다. 부가정보를 쓰려면 부가정보형이나 복합형을 고릅니다.", {
          evidence: cpLen(extra) + "자",
          where: "부가정보",
        })
      );
    }

    if (needsChannel) {
      if (!acButtons.length) {
        findings.push(
          finding("buttons", "warn", "채널 추가 버튼 없음", label + "은 AC(채널추가) 버튼이 있어야 합니다. 없으면 유형이 기본형으로 바뀝니다.", {
            where: "버튼",
            suggestion: { before: "", after: "AC · 채널 추가", note: "채널 추가 버튼 이름은 '채널 추가'로 고정됩니다." },
          })
        );
      } else if (acButtons.length > 1) {
        findings.push(
          finding("buttons", "warn", "채널 추가 버튼 중복", "AC 버튼이 " + acButtons.length + "개입니다. 채널 추가 버튼은 하나만 붙입니다.", {
            evidence: "AC " + acButtons.length + "개",
            where: "버튼",
          })
        );
      }
    } else if (acButtons.length) {
      findings.push(
        finding("buttons", "warn", "유형과 맞지 않는 채널 추가 버튼", label + "에 AC 버튼을 붙였습니다. 채널추가형이나 복합형을 고르거나 AC 버튼을 빼야 합니다.", {
          evidence: "AC",
          where: "버튼",
          suggestion: { before: "AC", after: null, note: "채널 추가 버튼은 채널추가형과 복합형에서만 씁니다." },
        })
      );
    }

    const extraOk = !!extra && cpLen(extra) <= L.TEMPLATE_LIMITS.extra_chars && !VAR_ONE.test(extra);
    const channelOk = acButtons.length === 1;
    let extraDetail = "이 유형에는 없음";
    if (needsExtra) {
      if (!extra) extraDetail = "필요";
      else if (VAR_ONE.test(extra)) extraDetail = "변수 사용";
      else extraDetail = cpLen(extra) + "자";
    }
    const rows = [
      {
        id: "body",
        label: "본문 1,000자",
        status: cpLen(text) > L.LIMITS.body_chars ? "fail" : "pass",
        detail: cpLen(text) + "자",
      },
      {
        id: "extra",
        label: "부가정보 500자",
        status: needsExtra ? (extraOk ? "pass" : "fail") : "na",
        detail: extraDetail,
      },
      {
        id: "channel",
        label: "채널 추가(AC) 버튼",
        status: needsChannel ? (channelOk ? "pass" : "fail") : "na",
        detail: needsChannel ? acButtons.length + "개" : acButtons.length ? "유형 불일치" : "이 유형에는 없음",
      },
    ];
    return [findings, { type: code, label: label, desc: meta.desc, rows: rows }];
  }

  /* --------------------------------------------------------- 수정본 초안 */
  function buildRewrite(text, findings) {
    if (!text.trim()) return null;
    const dropSpans = [];
    for (const f of findings) {
      if (f.severity !== "block" || !["ad_copy", "promo_urge", "app_channel"].includes(f.check)) continue;
      if (!f.span) continue;
      const [s, e] = f.span;
      const sentence = text.slice(s, e);
      if (infoOnly(sentence)) continue;
      dropSpans.push([s, e]);
    }
    dropSpans.sort((a, b) => a[0] - b[0]);
    const merged = [];
    for (const [s, e] of dropSpans) {
      if (merged.length && s <= merged[merged.length - 1][1]) {
        merged[merged.length - 1] = [merged[merged.length - 1][0], Math.max(merged[merged.length - 1][1], e)];
      } else {
        merged.push([s, e]);
      }
    }
    let draft = "";
    let cursor = 0;
    for (const [s, e] of merged) {
      draft += text.slice(cursor, s);
      cursor = e;
    }
    draft += text.slice(cursor);

    draft = draft.replace(/#\{\s*([^{}]*?)\s*\}/g, (m, g1) => "#{" + g1.trim() + "}");
    draft = draft.replace(/#\{\s*\}/g, "");
    draft = draft.replace(EMOJI_ALL, "");
    draft = draft.replace(DECO_ALL, "");
    draft = draft.replace(REPEAT_PUNCT_ALL, (m) => ("!?.".includes(m[0]) ? "." : ""));
    draft = draft.replace(/[ \t]+\n/g, "\n");
    draft = draft.replace(/\n[ \t]*\n[ \t]*\n+/g, "\n\n");
    draft = draft.replace(/[ \t]{2,}/g, " ");
    draft = draft.replace(/\s+([,.!?])/g, "$1");
    draft = draft.trim();

    if (!draft) {
      return {
        text: "#{이름}님, 주문하신 상품이 오늘 출고되었습니다.\n주문번호: #{주문번호}",
        note: "광고성 문장만 있어 남는 문장이 없습니다. 정보성 문구 예시로 바꿔 두었습니다.",
        placeholder: true,
      };
    }
    let note = "광고성 문장을 빼고 남은 문장만 정리한 초안입니다. 사실관계는 직접 확인하세요.";
    if (cpLen(draft) > L.LIMITS.body_chars) {
      draft = Array.from(draft).slice(0, L.LIMITS.body_chars).join("").replace(/\s+$/, "");
      note += " 1,000자에서 잘랐습니다.";
    }
    return { text: draft, note: note };
  }

  /* ------------------------------------------------------------ 전체 검사 */
  function check(body, buttons, templateType, extra) {
    const text = String(body || "").replace(/\r\n/g, "\n").replace(/\r/g, "\n");
    const btns = normalizeButtons(buttons);
    const tpl = checkTemplate(templateType, text, extra || "", btns);
    const templateFindings = tpl[0];
    const template = tpl[1];

    const varPair = variableFindings(text);
    const all = []
      .concat(checkPhrases(text))
      .concat(varPair[0])
      .concat(varPair[1])
      .concat(checkLength(text))
      .concat(checkSpecial(text))
      .concat(checkLayout(text))
      .concat(checkButtons(btns))
      .concat(checkButtonCopy(btns))
      .concat(checkLinks(btns))
      .concat(checkPurpose(text))
      .concat(checkContext(text))
      .concat(templateFindings);

    const grouped = new Map();
    const order = [];
    for (const f of all) {
      if (!grouped.has(f.check)) {
        grouped.set(f.check, []);
        order.push(f.check);
      }
      grouped.get(f.check).push(f);
    }

    const final = [];
    for (const checkId of order) {
      const items = grouped.get(checkId).slice();
      items.sort((a, b) => SEV_RANK[b.severity] - SEV_RANK[a.severity] || (a.span ? a.span[0] : 1e9) - (b.span ? b.span[0] : 1e9));
      final.push.apply(final, items.slice(0, 5));
      if (items.length > 5) {
        const extraCount = items.length - 5;
        final.push(
          finding(checkId, "note", "같은 항목 " + extraCount + "건 더 있음", "목록에는 위 5건만 표시했습니다. 같은 항목이 " + extraCount + "건 더 있습니다.")
        );
      }
    }

    final.sort((a, b) => SEV_RANK[b.severity] - SEV_RANK[a.severity] || (a.span ? a.span[0] : 1e9) - (b.span ? b.span[0] : 1e9));

    const blockCount = final.filter((f) => f.severity === "block").length;
    const warnCount = final.filter((f) => f.severity === "warn").length;
    const noteCount = final.filter((f) => f.severity === "note").length;

    let level;
    let label;
    let reason;
    if (blockCount) {
      level = "block";
      label = "반려 유력";
      reason = "차단 " + blockCount + "건이 있습니다. 그대로 제출하면 반려될 가능성이 높습니다.";
    } else if (warnCount) {
      level = "warn";
      label = "수정 권장";
      reason = "차단 항목은 없습니다. 경고 " + warnCount + "건을 고치면 통과 가능성이 올라갑니다.";
    } else {
      level = "pass";
      label = "통과 가능";
      reason = "차단·경고 항목이 없습니다. 심사 결과를 보장하지 않습니다.";
    }

    const checks = L.CHECK_META.map((meta) => {
      const items = final.filter((f) => f.check === meta.id);
      const sevs = new Set(items.map((f) => f.severity));
      let status;
      if ((meta.id === "buttons" || meta.id === "links") && !btns.length) status = "na";
      else if (["variables", "var_format", "length", "special", "layout", "purpose"].includes(meta.id) && !text.trim()) status = "na";
      else if (sevs.has("block")) status = "block";
      else if (sevs.has("warn")) status = "warn";
      else if (sevs.has("note")) status = "note";
      else status = "pass";
      return { id: meta.id, status: status, count: items.length };
    });

    const matches = matchAll(text, VAR_ALL);
    const uniqueVars = [];
    for (const m of matches) {
      const name = m[1].trim();
      if (name && !uniqueVars.includes(name)) uniqueVars.push(name);
    }

    return {
      verdict: {
        level: level,
        label: label,
        reason: reason,
        block_count: blockCount,
        warn_count: warnCount,
        note_count: noteCount,
      },
      checks: checks,
      findings: final,
      stats: {
        chars: cpLen(text),
        char_limit: L.LIMITS.body_chars,
        lines: text ? text.split("\n").length : 0,
        variables: matches.length,
        unique_variables: uniqueVars.length,
        buttons: btns.length,
        emoji: matchAll(text, EMOJI_ALL).length,
      },
      variables: uniqueVars,
      template: template,
      rewrite: buildRewrite(text, final),
      disclaimer: "카카오 심사 결과를 보장하지 않습니다. 반려 가능성을 줄이는 사전 점검입니다.",
    };
  }

  root.AlimtalkEngine = {
    check: check,
    normalizeTemplateType: normalizeTemplateType,
    META: {
      checks: L.CHECK_META,
      limits: L.LIMITS,
      buttonTypes: L.BUTTON_TYPES,
      templateTypes: L.TEMPLATE_TYPES,
      templateLimits: L.TEMPLATE_LIMITS,
      severityLabel: SEV_LABEL,
    },
  };
})(typeof globalThis !== "undefined" ? globalThis : this);
