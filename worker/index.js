/**
 * 알림톡 검수 — AI 문맥 검수 Worker (Cloudflare Workers)
 *
 * POST /check  { body, buttons, template_type, extra, findings }
 *   → { ok, context:{summary, risks[]}, rewrites[{label,text,why}], quota:{limit,remaining} }
 *
 * 키는 Worker 시크릿(GEMINI_API_KEY)에만 둔다. 브라우저에는 절대 내려보내지 않는다.
 * 하루 3회 무료 제한: KV 바인딩(QUOTA)이 있으면 IP별로 유지되고, 없으면 인스턴스 메모리로만 센다.
 */

const DAILY_LIMIT_DEFAULT = 3;
const MAX_BODY_CHARS = 4000;
const MAX_EXTRA_CHARS = 2000;
const MAX_BUTTONS = 5;
const TEMPLATE_LABELS = { BA: "기본형", EX: "부가정보형", AD: "채널추가형", MI: "복합형" };
const memoryQuota = new Map();

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin") || "";
    const cors = corsHeaders(origin, env);

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors });
    }

    const url = new URL(request.url);
    if (request.method === "GET" && url.pathname === "/health") {
      return json({ ok: true, model: modelName(env), ai: Boolean(env.GEMINI_API_KEY) }, 200, cors);
    }
    if (request.method !== "POST") {
      return json({ ok: false, error: "method_not_allowed" }, 405, cors);
    }
    if (url.pathname !== "/check" && url.pathname !== "/") {
      return json({ ok: false, error: "not_found" }, 404, cors);
    }
    if (origin && cors["Access-Control-Allow-Origin"] === "null") {
      return json({ ok: false, error: "origin_not_allowed" }, 403, cors);
    }

    let payload;
    try {
      payload = await request.json();
    } catch (err) {
      return json({ ok: false, error: "invalid_json" }, 400, cors);
    }
    const checked = validate(payload);
    if (checked.error) {
      return json({ ok: false, error: checked.error }, checked.status || 400, cors);
    }

    if (!env.GEMINI_API_KEY) {
      return json(
        { ok: false, error: "ai_not_configured", message: "AI 키가 설정되지 않았습니다. 정밀 룰 검수는 앱에서 바로 동작합니다." },
        503,
        cors
      );
    }

    const limit = Number(env.DAILY_LIMIT || DAILY_LIMIT_DEFAULT) || DAILY_LIMIT_DEFAULT;
    const day = kstDay();
    const clientId = request.headers.get("CF-Connecting-IP") || "local";
    const key = "quota:" + day + ":" + clientId;
    const used = await readQuota(env, key);
    if (used >= limit) {
      return json(
        {
          ok: false,
          error: "quota_exceeded",
          message: "오늘 무료 호출 " + limit + "회를 모두 사용했습니다.",
          quota: { limit: limit, remaining: 0 },
        },
        429,
        cors
      );
    }

    let data;
    try {
      data = await callGemini(checked.value, env);
    } catch (err) {
      const status = err.status || 502;
      return json(
        { ok: false, error: "upstream_error", message: "AI 응답을 받지 못했습니다. 잠시 뒤 다시 시도하세요." },
        status,
        cors
      );
    }

    const next = await bumpQuota(env, key, used);
    return json(
      {
        ok: true,
        context: data.context,
        rewrites: data.rewrites,
        quota: { limit: limit, remaining: Math.max(0, limit - next) },
      },
      200,
      cors
    );
  },
};

/* ------------------------------------------------------------------ CORS */

function corsHeaders(origin, env) {
  const allowed = String(env.ALLOWED_ORIGINS || "*")
    .split(",")
    .map((value) => value.trim())
    .filter(Boolean);
  let allowOrigin = "null";
  if (allowed.includes("*")) allowOrigin = origin || "*";
  else if (origin && allowed.includes(origin)) allowOrigin = origin;
  else if (!origin) allowOrigin = allowed[0] || "";
  return {
    "Access-Control-Allow-Origin": allowOrigin,
    "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
    Vary: "Origin",
  };
}

function json(payload, status, headers) {
  return new Response(JSON.stringify(payload), {
    status: status,
    headers: Object.assign({ "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" }, headers),
  });
}

/* ---------------------------------------------------------------- 입력 검사 */

function validate(payload) {
  if (!payload || typeof payload !== "object") return { error: "invalid_payload" };
  const body = typeof payload.body === "string" ? payload.body : "";
  if (!body.trim()) return { error: "empty_body" };
  if (body.length > MAX_BODY_CHARS) return { error: "body_too_long", status: 413 };
  const extra = typeof payload.extra === "string" ? payload.extra.slice(0, MAX_EXTRA_CHARS) : "";
  const type = String(payload.template_type || "BA").toUpperCase();
  const templateType = TEMPLATE_LABELS[type] ? type : "BA";
  const buttons = Array.isArray(payload.buttons) ? payload.buttons.slice(0, MAX_BUTTONS) : [];
  const cleanButtons = buttons
    .filter((item) => item && typeof item === "object")
    .map((item) => ({
      type: String(item.type || "").slice(0, 8),
      name: String(item.name || "").slice(0, 40),
      link: String(item.link || "").slice(0, 500),
    }));
  const findings = Array.isArray(payload.findings) ? payload.findings.slice(0, 12) : [];
  return {
    value: {
      body: body,
      extra: extra,
      templateType: templateType,
      buttons: cleanButtons,
      findings: findings.map((item) => ({
        severity: String(item.severity || "").slice(0, 10),
        title: String(item.title || "").slice(0, 80),
        where: String(item.where || "").slice(0, 40),
      })),
    },
  };
}

/* ------------------------------------------------------------------ 호출 제한 */

function kstDay() {
  return new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
}

async function readQuota(env, key) {
  if (env.QUOTA && typeof env.QUOTA.get === "function") {
    const value = await env.QUOTA.get(key);
    return Number(value) || 0;
  }
  return memoryQuota.get(key) || 0;
}

async function bumpQuota(env, key, used) {
  const next = used + 1;
  if (env.QUOTA && typeof env.QUOTA.put === "function") {
    await env.QUOTA.put(key, String(next), { expirationTtl: 60 * 60 * 26 });
  } else {
    memoryQuota.set(key, next);
  }
  return next;
}

/* ------------------------------------------------------------------- Gemini */

function modelName(env) {
  return env.GEMINI_MODEL || "gemini-2.5-flash";
}

function buildPrompt(value, env) {
  const lines = [];
  lines.push("카카오 알림톡 심사 담당자 입장에서 아래 템플릿을 검토한다.");
  lines.push("알림톡은 정보성 메시지만 보낼 수 있다. 광고성 문구, 구매 유도, 채널 추가 유도는 반려 사유다.");
  lines.push("");
  lines.push("[템플릿 유형] " + (TEMPLATE_LABELS[value.templateType] || value.templateType));
  lines.push("[본문]");
  lines.push(value.body);
  if (value.extra) {
    lines.push("[부가정보]");
    lines.push(value.extra);
  }
  if (value.buttons.length) {
    lines.push("[버튼]");
    value.buttons.forEach((btn, idx) => {
      lines.push(idx + 1 + ". " + btn.type + " / " + btn.name + (btn.link ? " / " + btn.link : ""));
    });
  }
  if (value.findings.length) {
    lines.push("[규칙 검수에서 이미 잡힌 항목]");
    value.findings.forEach((f) => lines.push("- " + f.severity + ": " + f.title + (f.where ? " (" + f.where + ")" : "")));
  }
  lines.push("");
  lines.push("할 일:");
  lines.push("1. 규칙이 놓치기 쉬운 우회 광고 뉘앙스, 발송 맥락(누가 왜 받는지) 부족, 유형과 맞지 않는 구성을 찾아 2~4개로 정리한다. 없으면 risks를 빈 배열로 둔다.");
  lines.push("2. 정보성을 유지하면서 심사를 통과할 만한 자연스러운 수정 문장을 서로 다른 표현으로 2개 만든다. 원문의 사실(금액, 날짜, 상품, 변수)은 바꾸지 않는다.");
  lines.push("3. 새 사실을 만들지 않는다. 변수는 #{이름} 형식을 유지한다. 각 수정안은 1,000자 이하.");
  lines.push("4. 출력은 정해진 JSON 스키마만 사용한다. 설명 문장을 JSON 밖에 쓰지 않는다.");
  lines.push("5. summary, title, detail, label, why 등 모든 출력 문장은 반드시 자연스러운 한국어로 작성한다.");
  return lines.join("\n");
}

const SCHEMA = {
  type: "OBJECT",
  properties: {
    context: {
      type: "OBJECT",
      properties: {
        summary: { type: "STRING" },
        risks: {
          type: "ARRAY",
          items: {
            type: "OBJECT",
            properties: {
              title: { type: "STRING" },
              detail: { type: "STRING" },
              severity: { type: "STRING" },
            },
            required: ["title", "detail"],
          },
        },
      },
      required: ["summary", "risks"],
    },
    rewrites: {
      type: "ARRAY",
      items: {
        type: "OBJECT",
        properties: {
          label: { type: "STRING" },
          text: { type: "STRING" },
          why: { type: "STRING" },
        },
        required: ["text"],
      },
    },
  },
  required: ["context", "rewrites"],
};

async function callGemini(value, env) {
  const endpoint =
    "https://generativelanguage.googleapis.com/v1beta/models/" +
    encodeURIComponent(modelName(env)) +
    ":generateContent?key=" +
    encodeURIComponent(env.GEMINI_API_KEY);
  const res = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      contents: [{ role: "user", parts: [{ text: buildPrompt(value, env) }] }],
      generationConfig: {
        temperature: 0.4,
        topP: 0.9,
        maxOutputTokens: 2048,
        responseMimeType: "application/json",
        responseSchema: SCHEMA,
      },
    }),
  });
  if (!res.ok) {
    const error = new Error("gemini_failed");
    error.status = res.status === 429 ? 429 : 502;
    throw error;
  }
  const body = await res.json();
  const text =
    body && body.candidates && body.candidates[0] && body.candidates[0].content &&
    body.candidates[0].content.parts && body.candidates[0].content.parts[0] &&
    body.candidates[0].content.parts[0].text;
  if (!text) {
    const error = new Error("empty_candidate");
    error.status = 502;
    throw error;
  }
  return normalize(parseJson(text));
}

function parseJson(text) {
  const trimmed = String(text).trim().replace(/^```(?:json)?/i, "").replace(/```$/, "").trim();
  try {
    return JSON.parse(trimmed);
  } catch (err) {
    const start = trimmed.indexOf("{");
    const end = trimmed.lastIndexOf("}");
    if (start >= 0 && end > start) return JSON.parse(trimmed.slice(start, end + 1));
    throw err;
  }
}

function normalize(raw) {
  const context = raw && raw.context ? raw.context : {};
  const risks = Array.isArray(context.risks) ? context.risks.slice(0, 4) : [];
  const rewrites = Array.isArray(raw && raw.rewrites) ? raw.rewrites.slice(0, 2) : [];
  return {
    context: {
      summary: String(context.summary || "룰 검수에서 걸리지 않은 문맥 위험을 찾지 못했습니다.").slice(0, 600),
      risks: risks
        .filter((risk) => risk && risk.title)
        .map((risk) => ({
          title: String(risk.title).slice(0, 80),
          detail: String(risk.detail || "").slice(0, 400),
          severity: ["high", "medium", "low"].includes(risk.severity) ? risk.severity : "medium",
        })),
    },
    rewrites: rewrites
      .filter((item) => item && item.text)
      .map((item, idx) => ({
        label: String(item.label || idx + 1 + "안").slice(0, 12),
        text: String(item.text).slice(0, 1000),
        why: String(item.why || "").slice(0, 300),
      })),
  };
}
