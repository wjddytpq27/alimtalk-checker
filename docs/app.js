/* 알림톡 검수 — 화면 로직. 외부 라이브러리 없이 동작한다. */
(function () {
  "use strict";

  const ENGINE = window.AlimtalkEngine;
  const LEX = window.ALIMTALK_LEXICON;
  const SAMPLES = window.ALIMTALK_SAMPLES || [];
  const CONFIG = window.ALIMTALK_CONFIG || {};

  const $ = (id) => document.getElementById(id);
  const state = {
    type: "BA",
    samples: SAMPLES,
    result: null,
    aiBusy: false,
  };

  const els = {};
  const ST_LABEL = { block: "차단", warn: "경고", note: "참고", pass: "통과", na: "해당 없음" };
  const ST_CLASS = { block: "st-block", warn: "st-warn", note: "st-note", pass: "st-pass", na: "st-na" };
  const SEV_LABEL = { block: "차단", warn: "경고", note: "참고" };

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function charCount(text) {
    let n = 0;
    for (const _ of String(text || "")) n += 1;
    return n;
  }

  function showToast(message) {
    const toast = els.toast;
    toast.textContent = message;
    toast.hidden = false;
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => {
      toast.hidden = true;
    }, 1800);
  }

  function copyText(text) {
    if (!text) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(
        () => showToast("복사했습니다"),
        () => fallbackCopy(text)
      );
      return;
    }
    fallbackCopy(text);
  }

  function fallbackCopy(text) {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    try {
      document.execCommand("copy");
      showToast("복사했습니다");
    } catch (err) {
      showToast("복사하지 못했습니다");
    }
    document.body.removeChild(area);
  }

  /* ------------------------------------------------------------- 템플릿 유형 */
  function typeMeta(code) {
    return LEX.TEMPLATE_TYPES[code] || LEX.TEMPLATE_TYPES.BA;
  }

  function setType(code) {
    state.type = LEX.TEMPLATE_TYPES[code] ? code : "BA";
    document.querySelectorAll("[data-type]").forEach((btn) => {
      btn.setAttribute("aria-checked", btn.getAttribute("data-type") === state.type ? "true" : "false");
    });
    const meta = typeMeta(state.type);
    els.typeDesc.textContent = meta.label + " · " + meta.desc;
    els.previewType.textContent = meta.label;
    els.extraField.hidden = !(state.type === "EX" || state.type === "MI");
    renderPreview();
    if (state.result) runCheck();
  }

  /* ------------------------------------------------------------------- 버튼 */
  function typeOptions() {
    return Object.keys(LEX.BUTTON_TYPES).map((type) => {
      const option = document.createElement("option");
      option.value = type;
      option.textContent = type + " · " + LEX.BUTTON_TYPES[type];
      return option;
    });
  }

  function syncRowType(row) {
    const type = row.querySelector("select").value;
    const link = row.querySelector(".btn-link");
    const needsLink = type === "WL" || type === "AL";
    link.disabled = !needsLink;
    link.placeholder = needsLink ? "https://example.com/order/#{주문번호}" : "링크 없음";
    if (type === "AC") {
      const name = row.querySelector(".btn-name");
      if (!name.value.trim()) name.value = "채널 추가";
    }
  }

  function addButtonRow(button) {
    const data = button || { type: "WL", name: "", link: "" };
    const row = el("div", "button-row");

    const select = document.createElement("select");
    select.setAttribute("aria-label", "버튼 타입");
    typeOptions().forEach((option) => select.appendChild(option));
    select.value = LEX.BUTTON_TYPES[data.type] ? data.type : "WL";
    select.addEventListener("change", () => {
      syncRowType(row);
      renderPreview();
    });

    const name = el("input", "btn-name");
    name.type = "text";
    name.placeholder = "버튼 이름";
    name.maxLength = 30;
    name.value = data.name || "";
    name.setAttribute("aria-label", "버튼 이름");
    name.addEventListener("input", renderPreview);

    const link = el("input", "btn-link");
    link.type = "text";
    link.placeholder = "https://example.com/order/#{주문번호}";
    link.value = data.link || "";
    link.setAttribute("aria-label", "버튼 링크");
    link.addEventListener("input", renderPreview);

    const remove = el("button", "row-remove", "삭제");
    remove.type = "button";
    remove.addEventListener("click", () => {
      row.remove();
      syncButtonsNote();
      renderPreview();
    });

    row.append(select, name, link, remove);
    els.buttons.appendChild(row);
    syncRowType(row);
    syncButtonsNote();
    renderPreview();
  }

  function renderButtons(buttons) {
    els.buttons.textContent = "";
    (buttons || []).forEach((button) => addButtonRow(button));
    syncButtonsNote();
  }

  function syncButtonsNote() {
    els.buttonsEmpty.hidden = els.buttons.children.length > 0;
  }

  function collectButtons() {
    return Array.from(els.buttons.querySelectorAll(".button-row"))
      .map((row) => ({
        type: row.querySelector("select").value,
        name: row.querySelector(".btn-name").value.trim(),
        link: row.querySelector(".btn-link").value.trim(),
      }))
      .filter((button) => button.name || button.link);
  }

  /* ---------------------------------------------------------------- 미리보기 */
  function renderPreview() {
    const body = els.body.value;
    els.previewBody.textContent = body || "본문을 입력하면 여기에 표시됩니다.";
    els.previewBody.classList.toggle("is-empty", !body);

    const extra = els.extra.value.trim();
    const showExtra = (state.type === "EX" || state.type === "MI") && extra;
    els.previewExtra.hidden = !showExtra;
    els.previewExtra.textContent = showExtra ? extra : "";

    els.previewButtons.textContent = "";
    collectButtons().forEach((button) => {
      const name = button.name || (button.type === "AC" ? "채널 추가" : "(이름 없음)");
      els.previewButtons.appendChild(el("span", "preview-btn", name));
    });

    const vars = body.match(/#\{([^{}]*)\}/g) || [];
    const unique = [];
    vars.forEach((v) => {
      const name = v.slice(2, -1).trim();
      if (name && !unique.includes(name)) unique.push(name);
    });
    els.previewChars.textContent = charCount(body) + "자";
    els.previewVars.textContent = "변수 " + unique.length + "개";
  }

  /* ------------------------------------------------------------------- 검수 */
  function updateCounter() {
    const length = charCount(els.body.value);
    els.counter.textContent = length.toLocaleString("ko-KR") + " / 1,000자";
    els.counter.classList.toggle("over", length > LEX.LIMITS.body_chars);
    const extraLen = charCount(els.extra.value);
    els.extraCounter.textContent = extraLen.toLocaleString("ko-KR") + " / 500자";
    els.extraCounter.classList.toggle("over", extraLen > LEX.TEMPLATE_LIMITS.extra_chars);
    renderPreview();
  }

  function runCheck() {
    const body = els.body.value;
    if (!body.trim()) {
      showToast("본문을 입력하세요");
      els.body.focus();
      return;
    }
    const data = ENGINE.check(body, collectButtons(), state.type, els.extra.value);
    state.result = data;
    renderResult(data);
    els.result.hidden = false;
    if (els.aiButton) {
      els.aiButton.disabled = state.aiBusy || !CONFIG.aiEndpoint;
    }
  }

  function scrollToResult() {
    els.result.hidden = false;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    els.result.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  }

  function onCheckClick() {
    runCheck();
    if (!els.result.hidden) scrollToResult();
  }

  function renderResult(data) {
    const verdict = data.verdict;
    els.verdict.className = "verdict " + verdict.level;
    els.verdictLabel.textContent = verdict.label;
    const counts = [];
    if (verdict.block_count) counts.push("차단 " + verdict.block_count + "건");
    if (verdict.warn_count) counts.push("경고 " + verdict.warn_count + "건");
    if (verdict.note_count) counts.push("참고 " + verdict.note_count + "건");
    els.verdictCounts.textContent = counts.length ? counts.join(" · ") : "차단 0건 · 경고 0건";
    els.verdictReason.textContent = verdict.reason;
    const findingGroups = groupFindings(data.findings || []);
    els.findingCount.textContent = findingGroups.length
      ? findingGroups.length + "건" + (data.findings.length > findingGroups.length ? " · " + data.findings.length + "곳" : "")
      : "";

    renderStats(data.stats);
    renderFindings(data.findings || []);
    renderHighlight(els.body.value, data.findings || []);
    renderRewrite(data.rewrite);
    renderTemplate(data.template);
    renderChecks(data.checks || []);
    resetAIOutput();
  }

  function renderStats(stats) {
    els.stats.textContent = "";
    const rows = [
      ["본문", stats.chars.toLocaleString("ko-KR") + "자"],
      ["줄", stats.lines + "개"],
      ["변수", stats.unique_variables + "개"],
      ["버튼", stats.buttons + "개"],
    ];
    rows.forEach(([label, value]) => {
      const item = el("span");
      item.appendChild(document.createTextNode(label + " "));
      item.appendChild(el("b", null, value));
      els.stats.appendChild(item);
    });
  }

  function groupFindings(findings) {
    const groups = [];
    findings.forEach((finding) => {
      const key = finding.severity + "|" + finding.title + "|" + finding.detail;
      let group = groups.find((g) => g.key === key);
      if (!group) {
        group = { key: key, finding: finding, items: [] };
        groups.push(group);
      }
      group.items.push(finding);
    });
    return groups;
  }

  function renderFindings(findings) {
    els.findings.textContent = "";
    els.noFindings.hidden = findings.length > 0;
    groupFindings(findings).forEach((group) => {
      const finding = group.finding;
      const item = el("li", "finding " + finding.severity);
      const head = el("div", "finding-head");
      head.appendChild(el("span", "tag " + finding.severity, SEV_LABEL[finding.severity] || "참고"));
      head.appendChild(el("span", "finding-title", finding.title));
      if (group.items.length > 1) head.appendChild(el("span", "finding-count", group.items.length + "곳"));
      const wheres = [];
      group.items.forEach((f) => {
        if (f.where && !wheres.includes(f.where)) wheres.push(f.where);
      });
      if (wheres.length) {
        head.appendChild(el("span", "finding-where", wheres.slice(0, 2).join(" · ") + (wheres.length > 2 ? " 외" : "")));
      }
      item.appendChild(head);
      item.appendChild(el("p", "finding-detail", finding.detail));

      const evidence = [];
      group.items.forEach((f) => {
        (f.evidence || "").split(", ").forEach((part) => {
          const phrase = part.trim();
          if (phrase && !evidence.includes(phrase)) evidence.push(phrase);
        });
      });
      if (evidence.length) {
        const box = el("div", "finding-evidence");
        box.appendChild(el("span", null, "걸린 표현"));
        box.appendChild(document.createTextNode(evidence.join(", ")));
        item.appendChild(box);
      }

      const fix = finding.suggestion;
      if (fix) {
        const box = el("div", "fix");
        if (fix.before) {
          const row = el("div", "fix-row");
          row.appendChild(el("span", "fix-label", "수정 전"));
          row.appendChild(el("span", "fix-value before", fix.before));
          box.appendChild(row);
        }
        const afterRow = el("div", "fix-row");
        afterRow.appendChild(el("span", "fix-label", fix.after ? "수정 후" : "고치는 법"));
        if (fix.after) {
          afterRow.appendChild(el("span", "fix-value", fix.after));
          const copy = el("button", "copy", "복사");
          copy.type = "button";
          copy.addEventListener("click", () => copyText(fix.after));
          afterRow.appendChild(copy);
        } else {
          const label = finding.where && finding.where.indexOf("버튼") === 0 ? "이름 변경" : "문장 삭제";
          afterRow.appendChild(el("span", "fix-value delete", label));
        }
        box.appendChild(afterRow);
        if (fix.note) box.appendChild(el("p", "fix-note", fix.note));
        item.appendChild(box);
      }
      els.findings.appendChild(item);
    });
  }

  function renderHighlight(text, findings) {
    els.highlight.textContent = "";
    const rank = { block: 3, warn: 2, note: 1 };
    const marks = new Array(text.length).fill(null);
    findings.forEach((finding) => {
      if (!finding.span) return;
      const start = Math.max(0, finding.span[0]);
      const end = Math.min(text.length, finding.span[1]);
      for (let i = start; i < end; i += 1) {
        if (!marks[i] || rank[finding.severity] > rank[marks[i]]) marks[i] = finding.severity;
      }
    });

    let cursor = 0;
    while (cursor < text.length) {
      const severity = marks[cursor];
      let end = cursor + 1;
      while (end < text.length && marks[end] === severity) end += 1;
      const chunk = text.slice(cursor, end);
      if (severity) els.highlight.appendChild(el("mark", severity, chunk));
      else els.highlight.appendChild(document.createTextNode(chunk));
      cursor = end;
    }
  }

  function renderRewrite(rewrite) {
    if (!rewrite) {
      els.rewriteBlock.hidden = true;
      return;
    }
    els.rewriteBlock.hidden = false;
    els.rewriteText.textContent = rewrite.text;
    els.rewriteNote.textContent = rewrite.note || "";
    els.rewriteBadge.hidden = !rewrite.placeholder;
    els.copyRewrite.onclick = () => copyText(rewrite.text);
  }

  function renderTemplate(template) {
    els.templateRows.textContent = "";
    if (!template) return;
    template.rows.forEach((row) => {
      const line = el("div", "template-row");
      line.appendChild(el("span", null, row.label));
      const right = el("span");
      const mark = el("span", row.status === "pass" ? "dot-pass" : row.status === "fail" ? "dot-fail" : "dot-na");
      mark.textContent = row.status === "pass" ? "확인" : row.status === "fail" ? "확인 필요" : "해당 없음";
      right.appendChild(mark);
      right.appendChild(el("span", "detail", " · " + row.detail));
      line.appendChild(right);
      els.templateRows.appendChild(line);
    });
    els.templateDesc.textContent = template.label + " 기준입니다.";
  }

  function renderChecks(checks) {
    els.checkRows.textContent = "";
    checks.forEach((check) => {
      const row = document.createElement("tr");
      const name = document.createElement("td");
      const meta = LEX.CHECK_META.find((m) => m.id === check.id);
      name.textContent = meta ? meta.name : check.id;
      const status = document.createElement("td");
      const label = el("span", ST_CLASS[check.status] || "", ST_LABEL[check.status] || check.status);
      status.appendChild(label);
      if (check.count > 1 && check.status !== "pass" && check.status !== "na") {
        status.appendChild(document.createTextNode(" " + check.count));
      }
      row.append(name, status);
      els.checkRows.appendChild(row);
    });
  }

  /* --------------------------------------------------------------- AI 검수 */
  function setAIState(text, cls) {
    els.aiState.textContent = text;
    els.aiState.className = "state" + (cls ? " " + cls : "");
  }

  function resetAIOutput() {
    els.aiOutput.hidden = true;
    els.aiOutput.textContent = "";
    if (CONFIG.aiEndpoint) {
      setAIState("연결됨", "on");
      els.aiNote.textContent = "무료 " + (CONFIG.aiLimitPerDay || 3) + "회까지 쓸 수 있습니다. 입력한 문구는 검수용 API로 전송됩니다.";
    } else {
      setAIState("API 연결 전", "");
      els.aiNote.textContent = "AI 심층 검수는 API 연결 후 활성화됩니다. 정밀 룰 검수는 지금 바로 동작합니다.";
    }
  }

  function renderAI(data) {
    els.aiOutput.textContent = "";
    els.aiOutput.hidden = false;
    const context = data.context || {};
    if (context.summary) els.aiOutput.appendChild(el("p", "ai-summary", context.summary));
    (context.risks || []).forEach((risk) => {
      const box = el("div", "ai-risk");
      box.appendChild(el("h3", null, risk.title || "확인할 점"));
      box.appendChild(el("p", null, risk.detail || ""));
      els.aiOutput.appendChild(box);
    });
    (data.rewrites || []).forEach((rewrite, idx) => {
      const box = el("div", "ai-rewrite");
      const head = el("div", "ai-rewrite-head");
      head.appendChild(el("h3", null, rewrite.label || idx + 1 + "안"));
      const copy = el("button", "copy", "복사");
      copy.type = "button";
      copy.addEventListener("click", () => copyText(rewrite.text));
      head.appendChild(copy);
      box.appendChild(head);
      box.appendChild(el("p", null, rewrite.text || ""));
      if (rewrite.why) box.appendChild(el("p", "why", rewrite.why));
      els.aiOutput.appendChild(box);
    });
    if (data.quota) {
      els.aiOutput.appendChild(
        el("p", "ai-quota", "오늘 남은 무료 호출 " + data.quota.remaining + "회 / " + data.quota.limit + "회")
      );
    }
  }

  async function runAI() {
    const endpoint = CONFIG.aiEndpoint;
    if (!endpoint) return;
    if (state.aiBusy) return;
    if (!els.body.value.trim()) {
      showToast("본문을 입력하세요");
      els.body.focus();
      return;
    }
    state.aiBusy = true;
    els.aiButton.disabled = true;
    els.aiButton.textContent = "검수 중";
    setAIState("검수 중", "");
    try {
      const payload = {
        body: els.body.value,
        buttons: collectButtons(),
        template_type: state.type,
        extra: els.extra.value,
        findings: (state.result ? state.result.findings : []).map((f) => ({
          severity: f.severity,
          title: f.title,
          where: f.where,
        })),
      };
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (res.status === 429) {
        setAIState("한도 초과", "err");
        els.aiNote.textContent = "오늘 무료 호출을 모두 사용했습니다. 내일 다시 시도하세요.";
        return;
      }
      if (!res.ok || !data.ok) {
        setAIState("연결 오류", "err");
        els.aiNote.textContent = "AI 검수에 연결하지 못했습니다. 룰 검수 결과는 그대로 확인할 수 있습니다.";
        return;
      }
      setAIState("연결됨", "on");
      els.aiNote.textContent = "AI 제안은 참고용입니다. 금액과 일정 같은 사실관계는 직접 확인하세요.";
      renderAI(data);
    } catch (err) {
      setAIState("연결 오류", "err");
      els.aiNote.textContent = "AI 검수에 연결하지 못했습니다. 룰 검수 결과는 그대로 확인할 수 있습니다.";
    } finally {
      state.aiBusy = false;
      els.aiButton.disabled = false;
      els.aiButton.textContent = "AI 검수 실행";
    }
  }

  /* ------------------------------------------------------------------- 초기화 */
  function bindSamples() {
    document.querySelectorAll("[data-sample]").forEach((button) => {
      button.addEventListener("click", () => {
        const sample = state.samples.find((item) => item.id === button.getAttribute("data-sample"));
        if (!sample) {
          showToast("샘플을 불러오지 못했습니다");
          return;
        }
        els.body.value = sample.body;
        renderButtons(sample.buttons);
        updateCounter();
        onCheckClick();
      });
    });
  }

  function init() {
    els.body = $("body");
    els.extra = $("extra");
    els.extraField = $("extra-field");
    els.extraCounter = $("extra-counter");
    els.counter = $("counter");
    els.buttons = $("buttons");
    els.buttonsEmpty = $("buttons-empty");
    els.addButton = $("add-button");
    els.checkBtn = $("check");
    els.reset = $("reset");
    els.typeDesc = $("type-desc");
    els.result = $("result");
    els.verdict = $("verdict");
    els.verdictLabel = $("verdict-label");
    els.verdictCounts = $("verdict-counts");
    els.verdictReason = $("verdict-reason");
    els.stats = $("stats");
    els.findingCount = $("finding-count");
    els.findings = $("findings");
    els.noFindings = $("no-findings");
    els.highlight = $("highlight");
    els.rewriteBlock = $("rewrite-block");
    els.rewriteText = $("rewrite-text");
    els.rewriteNote = $("rewrite-note");
    els.rewriteBadge = $("rewrite-badge");
    els.copyRewrite = $("copy-rewrite");
    els.templateRows = $("template-rows");
    els.templateDesc = $("template-desc");
    els.checkRows = $("check-rows");
    els.previewBody = $("preview-body");
    els.previewExtra = $("preview-extra");
    els.previewButtons = $("preview-buttons");
    els.previewChars = $("preview-chars");
    els.previewVars = $("preview-vars");
    els.previewType = $("preview-type");
    els.aiButton = $("ai-run");
    els.aiState = $("ai-state");
    els.aiNote = $("ai-note");
    els.aiOutput = $("ai-output");
    els.toast = $("toast");

    document.querySelectorAll("[data-type]").forEach((btn) => {
      btn.addEventListener("click", () => setType(btn.getAttribute("data-type")));
    });

    els.body.addEventListener("input", updateCounter);
    els.extra.addEventListener("input", updateCounter);
    els.body.addEventListener("keydown", (event) => {
      if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
        event.preventDefault();
        onCheckClick();
      }
    });
    els.checkBtn.addEventListener("click", onCheckClick);
    els.addButton.addEventListener("click", () => addButtonRow());
    els.reset.addEventListener("click", () => {
      els.body.value = "";
      els.extra.value = "";
      renderButtons([]);
      updateCounter();
      els.result.hidden = true;
      state.result = null;
      els.body.focus();
    });
    els.aiButton.addEventListener("click", runAI);

    setType("BA");
    updateCounter();
    syncButtonsNote();
    resetAIOutput();
    els.aiButton.disabled = !CONFIG.aiEndpoint;
    bindSamples();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
