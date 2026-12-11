/* RightBin client.
   No framework: three views, one search box, and a hash router.
   All judgements come from the server; the client only remembers which steps
   the user ticked and which neighbourhood rules they set. */

const state = {
  overrides: {},
  settingsLoaded: false,
  item: null,
  answers: {},
  checked: {},
  stats: null,
  recent: [],
  search: { query: "", results: [], active: -1, timer: null },
};

const MYTHS = [
  {
    q: "페트병은 라벨까지 붙은 채로 버려도 되나요?",
    a: "라벨은 다른 재질이라 선별 과정에서 걸립니다. 떼고, 뚜껑은 닫아 압착하세요.",
  },
  {
    q: "스티로폼은 무조건 재활용되나요?",
    a: "깨끗한 상자만 재활용됩니다. 음식물이 밴 스티로폼과 과일망은 종량제입니다.",
  },
  {
    q: "깨진 유리는 유리병 수거함에 넣으면 되나요?",
    a: "아니요. 신문지에 싸서 '깨진 유리'라고 표시하고 종량제로 버립니다.",
  },
  {
    q: "종이팩은 종이류와 같이 버려도 되나요?",
    a: "종이팩 전용함이 있으면 그곳에, 없으면 종이류와 구분해 묶어 배출합니다.",
  },
  {
    q: "칫솔은 재활용 표시가 있으면 재활용되나요?",
    a: "칫솔처럼 다른 재질이 붙은 제품은 재활용되지 않습니다. 종량제입니다.",
  },
];

const els = {
  view: document.getElementById("view"),
  toast: document.getElementById("toast"),
  caption: document.getElementById("caption"),
  settings: document.getElementById("settings"),
  settingsPanel: document.getElementById("settings-panel"),
  settingsOpen: document.getElementById("settings-open"),
};

/* ---------------- helpers ---------------- */
const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));

const ROUTE_LABELS = { RECYCLE: "재활용", GENERAL: "종량제", FOOD: "음식물류", SPECIAL: "전용 수거함", BULKY: "대형폐기물" };

function routeBadge(route, label) {
  return `<span class="route" data-route="${esc(route)}">${esc(label || ROUTE_LABELS[route] || route)}</span>`;
}

function formatGrams(value) {
  const g = Number(value) || 0;
  if (g >= 1000) return `${(g / 1000).toFixed(g >= 10000 ? 1 : 2)} kg`;
  if (g >= 10) return `${Math.round(g)} g`;
  return `${g.toFixed(1)} g`;
}

function toast(message) {
  els.toast.textContent = message;
  els.toast.dataset.show = "true";
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => {
    els.toast.dataset.show = "false";
  }, 2600);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    let detail = "";
    try {
      detail = (await response.json()).error || "";
    } catch (_) {
      detail = response.statusText;
    }
    throw new Error(detail || `HTTP ${response.status}`);
  }
  return response.json();
}

/* ---------------- theme extras ---------------- */
function todayMyth() {
  const day = Math.floor(Date.now() / 86400000);
  return MYTHS[day % MYTHS.length];
}

function icon(name, size = 16) {
  const paths = {
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    back: '<path d="M15 18l-6-6 6-6"/>',
    check: '<path d="M20 6 9 17l-5-5"/>',
    alert: '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    close: '<path d="M18 6 6 18M6 6l12 12"/>',
  };
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[name] || ""}</svg>`;
}

/* ---------------- home ---------------- */
function homeMarkup() {
  return `
    <section class="hero">
      <span class="eyebrow">분리배출 판정기</span>
      <h1>이거, <em>어디에</em><br>버려야 하죠?</h1>
      <p class="lede">재질과 상태를 몇 가지만 확인해서 배출처와 순서를 알려드립니다. 재활용 표시만 보고 판단하지 않습니다.</p>
      <div class="search" role="search">
        ${icon("search", 20)}
        <input id="q" type="search" autocomplete="off" spellcheck="false"
               placeholder="예: 우유팩, ㅍㅌㅂ, 스티로폼, 폐건전지"
               aria-label="버릴 물건 검색" aria-describedby="search-help">
        <span class="kbd" aria-hidden="true">Enter</span>
      </div>
      <p id="search-help" class="hint" style="margin:0;font-size:12.5px;color:var(--ink-faint)">
        초성으로도 찾을 수 있어요 — ㅍㅌㅂ → 페트병
      </p>
      <div class="chips" id="chips" aria-label="자주 찾는 품목"></div>
      <div class="results" id="results" role="listbox" aria-label="검색 결과"></div>
    </section>

    <div class="columns">
      <div style="display:grid;gap:22px">
        <section class="card" id="recent-card">
          <header><h2>최근 판정</h2><span class="hint">탭하면 다시 봅니다</span></header>
          <ul class="recent" id="recent-list"><li><span class="name" style="color:var(--ink-faint)">아직 기록이 없습니다</span></li></ul>
        </section>
        <section class="card">
          <header><h2>어떻게 판정하나요</h2><span class="hint">규칙 기반 · 설명 가능</span></header>
          <div class="mini-stats">
            <div class="mini-stat"><div class="k">품목 데이터</div><div class="v" id="stat-items">—</div><div class="u">개 제품</div></div>
            <div class="mini-stat"><div class="k">재질 프로파일</div><div class="v" id="stat-profiles">—</div><div class="u">개 유형</div></div>
            <div class="mini-stat"><div class="k">질문</div><div class="v" id="stat-questions">—</div><div class="u">개 조건</div></div>
            <div class="mini-stat"><div class="k">외부 API</div><div class="v">0</div><div class="u">회 호출</div></div>
          </div>
        </section>
      </div>
      <div style="display:grid;gap:22px">
        <section class="card">
          <header><h2>이번 주</h2><span class="hint"><a href="#/impact" style="color:var(--ink-soft)">전체 보기</a></span></header>
          <div class="mini-stats">
            <div class="mini-stat"><div class="k">매립 회피</div><div class="v" id="mini-diverted">0 g</div><div class="u">이번 주</div></div>
            <div class="mini-stat"><div class="k">CO₂e 절감</div><div class="v" id="mini-co2e">0 g</div><div class="u">추정</div></div>
          </div>
          <ul class="recent" style="margin-top:10px" id="week-list"></ul>
        </section>
        <section class="myth" id="myth-card"></section>
      </div>
    </div>
  `;
}

function renderHome() {
  els.view.innerHTML = homeMarkup();

  const chips = ["우유팩", "컵라면 용기", "깨진 유리", "폐건전지", "스티로폼 상자", "칫솔", "폐식용유", "소파"];
  document.getElementById("chips").innerHTML = chips
    .map((label) => `<button class="chip" type="button" data-chip="${esc(label)}">${esc(label)}</button>`)
    .join("");

  const input = document.getElementById("q");
  input.addEventListener("input", () => {
    const query = input.value.trim();
    state.search.query = query;
    state.search.active = -1;
    clearTimeout(state.search.timer);
    state.search.timer = setTimeout(() => runSearch(query), 130);
  });
  input.addEventListener("keydown", onSearchKey);
  document.getElementById("chips").addEventListener("click", (event) => {
    const chip = event.target.closest("[data-chip]");
    if (!chip) return;
    input.value = chip.dataset.chip;
    state.search.query = chip.dataset.chip;
    runSearch(chip.dataset.chip);
    input.focus();
  });
  document.getElementById("results").addEventListener("click", (event) => {
    const row = event.target.closest("[data-item-id]");
    if (row) openItem(row.dataset.itemId, {});
  });
  document.getElementById("recent-list").addEventListener("click", (event) => {
    const row = event.target.closest("[data-item-id]");
    if (row) openItem(row.dataset.itemId, {});
  });

  const myth = todayMyth();
  document.getElementById("myth-card").innerHTML = `
    <div class="k">오늘의 함정</div>
    <p>${esc(myth.q)}</p>
    <p class="a">${esc(myth.a)}</p>`;

  if (window.__lastSearch && state.search.query) {
    input.value = state.search.query;
    renderResults(state.search.results);
  }
  loadHomeStats();
  if (window.innerWidth > 700) input.focus({ preventScroll: true });
}

function onSearchKey(event) {
  const { results, active } = state.search;
  if (event.key === "ArrowDown") {
    event.preventDefault();
    state.search.active = Math.min(active + 1, results.length - 1);
    paintActive();
  } else if (event.key === "ArrowUp") {
    event.preventDefault();
    state.search.active = Math.max(active - 1, 0);
    paintActive();
  } else if (event.key === "Enter") {
    event.preventDefault();
    const pick = results[state.search.active >= 0 ? state.search.active : 0];
    if (pick) openItem(pick.id, {});
    else if (state.search.query) runSearch(state.search.query).then(() => {
      const first = state.search.results[0];
      if (first) openItem(first.id, {});
    });
  } else if (event.key === "Escape") {
    document.getElementById("q").value = "";
    state.search.query = "";
    renderResults([]);
  }
}

function paintActive() {
  const rows = [...document.querySelectorAll("#results .result")];
  rows.forEach((row, index) => row.dataset.active = index === state.search.active ? "true" : "false");
  const active = rows[state.search.active];
  if (active) active.scrollIntoView({ block: "nearest" });
}

async function runSearch(query) {
  if (!query) {
    state.search.results = [];
    renderResults([]);
    return;
  }
  try {
    const data = await api(`/api/search?q=${encodeURIComponent(query)}&limit=8`);
    state.search.results = data.results;
    window.__lastSearch = true;
    renderResults(data.results, query);
  } catch (error) {
    renderResults([]);
  }
}

function renderResults(results, query = state.search.query) {
  const box = document.getElementById("results");
  if (!box) return;
  if (!query) {
    box.innerHTML = "";
    return;
  }
  if (!results.length) {
    box.innerHTML = `<div class="empty"><strong>'${esc(query)}'에 맞는 품목이 없습니다.</strong>
      다른 이름으로 찾아보거나 <a href="#/method">기준 페이지</a>에서 재질별 배출 방법을 확인하세요.</div>`;
    return;
  }
  box.innerHTML = results
    .map(
      (item, index) => `
      <button class="result" type="button" role="option" data-item-id="${esc(item.id)}" data-active="false" aria-selected="false">
        <span class="name">${esc(item.name)}</span>
        ${routeBadge(item.route, item.routeLabel)}
        <span class="meta">${esc(item.profileLabel)} · ${esc(item.category || "")}${item.note ? " · " + esc(item.note) : ""}</span>
      </button>`
    )
    .join("");
}

async function loadHomeStats() {
  try {
    const [stats, recent, health] = await Promise.all([
      api("/api/stats"),
      api("/api/log?limit=4"),
      api("/api/health"),
    ]);
    state.stats = stats;
    state.recent = recent.entries;
    if (!document.getElementById("mini-diverted")) return;
    const weekTotals = stats.series.reduce(
      (acc, day) => ({ diverted: acc.diverted + day.divertedG, co2e: acc.co2e + day.co2eG, count: acc.count + day.count }),
      { diverted: 0, co2e: 0, count: 0 }
    );
    document.getElementById("mini-diverted").textContent = formatGrams(weekTotals.diverted);
    document.getElementById("mini-co2e").textContent = formatGrams(weekTotals.co2e);
    document.getElementById("stat-items").textContent = health.items;
    document.getElementById("stat-profiles").textContent = health.profiles;
    document.getElementById("stat-questions").textContent = health.questions;
    document.getElementById("week-list").innerHTML = weekTotals.count
      ? `<li><span class="name">이번 주 판정 ${weekTotals.count}건</span><span class="when">${stats.streakDays}일 연속</span></li>`
      : `<li><span class="name" style="color:var(--ink-faint)">첫 판정을 기록해 보세요</span></li>`;
    document.getElementById("recent-list").innerHTML = recent.entries.length
      ? recent.entries
          .map(
            (entry) => `<li><button class="chip" style="border:0;background:none;padding:0;font:inherit;text-align:left" data-item-id="${esc(entry.itemId)}">
              <span class="name">${esc(entry.itemName)}</span></button>
              <span style="display:flex;gap:8px;align-items:center">${routeBadge(entry.route)}
              <span class="when">${esc((entry.createdAt || "").slice(11, 16))}</span></span></li>`
          )
          .join("")
      : `<li><span class="name" style="color:var(--ink-faint)">아직 기록이 없습니다</span></li>`;
  } catch (error) {
    /* offline: the judge still works from the last loaded item */
  }
}

/* ---------------- item ---------------- */
function openItem(itemId, answers) {
  state.answers = answers || {};
  state.checked = {};
  const query = Object.entries(state.answers)
    .map(([k, v]) => `${k}=${encodeURIComponent(v)}`)
    .join("&");
  location.hash = `#/item/${encodeURIComponent(itemId)}${query ? "?" + query : ""}`;
}

async function renderItem(itemId, params) {
  const answers = {};
  for (const [key, value] of params.entries()) {
    if (key.startsWith("q_")) answers[key] = value;
  }
  state.answers = answers;
  state.item = itemId;

  els.view.innerHTML = `<div class="empty" style="border-style:solid">판정을 불러오는 중…</div>`;
  let data;
  try {
    const query = Object.keys(answers).length ? `?answers=${encodeURIComponent(JSON.stringify(answers))}` : "";
    data = await api(`/api/item/${encodeURIComponent(itemId)}${query}`);
  } catch (error) {
    els.view.innerHTML = `<a class="back" href="#/">${icon("back")} 뒤로</a>
      <div class="empty" style="border-style:solid"><strong>품목을 찾을 수 없습니다.</strong>
      주소가 올바른지 확인하거나 검색으로 다시 찾아보세요.</div>`;
    return;
  }

  const { item, profile, verdict, questions } = data;
  const confidencePct = Math.round(verdict.confidence * 100);
  const complete = verdict.steps.length;

  els.view.innerHTML = `
    <a class="back" href="#/">${icon("back")} 검색으로 돌아가기</a>
    <div class="item-head">
      <h1>${esc(item.name)}</h1>
      <span class="badge-material">${esc(profile.materialLabel || profile.material)}</span>
      ${routeBadge(verdict.route, verdict.routeLabel)}
    </div>
    <p class="item-sub">${esc(profile.label)} · 약 ${formatGrams(item.weightG)}${item.note ? " · " + esc(item.note) : ""}</p>

    <div class="columns" style="margin-top:0">
      <div style="display:grid;gap:18px">
        <article class="verdict" data-route="${esc(verdict.route)}" aria-live="polite">
          <div class="verdict-top">
            <div class="label">배출처</div>
            <div class="bin">${esc(verdict.bin)}</div>
            <ul class="why">${verdict.reasons.map((reason) => `<li>${esc(reason)}</li>`).join("")}</ul>
            <div class="confidence">
              <span>판정 확신도 ${confidencePct}%</span>
              <span class="meter" style="color:var(--route-${verdict.route.toLowerCase()})">
                <span style="width:${confidencePct}%"></span>
              </span>
            </div>
            ${questions.some((question) => !question.answer)
              ? `<p style="margin:0;font-size:12.5px;color:var(--ink-soft)">질문에 답하면 확신도가 올라갑니다.</p>`
              : ``}
          </div>
          <div class="verdict-body">
            <div>
              <h3 class="block-title">버리는 순서 <span class="count" id="step-progress">0 / ${complete}</span></h3>
              <ul class="steps" id="steps">
                ${verdict.steps
                  .map(
                    (step, index) => `
                  <li class="step" data-done="false" data-index="${index}" tabindex="0" role="checkbox" aria-checked="false">
                    <span class="box">${icon("check", 14)}</span>
                    <span class="text">${esc(step)}</span>
                  </li>`
                  )
                  .join("")}
              </ul>
            </div>
            ${verdict.cautions.length ? `<div>
              <h3 class="block-title">주의할 점</h3>
              <ul class="cautions">
                ${verdict.cautions.map((caution) => `<li>${icon("alert", 15)}<span>${esc(caution)}</span></li>`).join("")}
              </ul>
            </div>` : ""}
            ${verdict.alternatives.length ? `<div>
              <h3 class="block-title">이렇게 하면 결과가 달라져요</h3>
              <div class="alts">
                ${verdict.alternatives
                  .map(
                    (alt) => `
                  <div class="alt">
                    <span class="cond">${esc(alt.if)}</span>
                    ${routeBadge(alt.route, alt.routeLabel)}
                    <span class="msg">${esc(alt.message)}</span>
                  </div>`
                  )
                  .join("")}
              </div>
            </div>` : ""}
            <div class="impact-line">
              <span>매립 회피 <strong>${formatGrams(verdict.impact.divertedG)}</strong></span>
              <span>CO₂e <strong>${verdict.impact.co2eG.toFixed(2)} g</strong></span>
              <span class="tag">${esc(verdict.impact.factorConfidence)} 계수</span>
              <span style="color:var(--ink-faint)">추정치 · 판정 기준에 따른 참고값</span>
            </div>
            <div class="actions">
              <button class="btn btn-primary" id="log-btn" type="button">${icon("check", 15)} 이 판정 기록하기</button>
              <button class="btn btn-secondary" id="again-btn" type="button">${icon("back", 15)} 다른 품목 찾기</button>
            </div>
          </div>
        </article>
        ${verdict.appliedOverrides.length ? `<div class="note-box overrides">
          <strong>우리 동네 규칙이 적용됐습니다</strong>
          <ul>${verdict.appliedOverrides.map((line) => `<li>${esc(line)}</li>`).join("")}</ul>
        </div>` : ""}
      </div>

      <aside style="display:grid;gap:18px">
        <section class="card">
          <header><h2>몇 가지만 알려주세요</h2><span class="hint">${questions.length ? questions.length + "개 질문" : "질문 없음"}</span></header>
          <div style="display:grid;gap:14px" id="questions">
            ${questions.length
              ? questions
                  .map(
                    (question) => `
              <div class="q" data-question="${esc(question.id)}">
                <p>${esc(question.prompt)}</p>
                <div class="opts">
                  ${question.options
                    .map(
                      (option) => `<button class="opt" type="button" data-value="${esc(option.value)}"
                        aria-pressed="${question.answer === option.value ? "true" : "false"}">${esc(option.label)}</button>`
                    )
                    .join("")}
                </div>
              </div>`
                  )
                  .join("")
              : `<p style="font-size:13.5px;color:var(--ink-soft);margin:0">이 품목은 재질만으로 배출처가 정해집니다. 위 순서대로 준비하세요.</p>`}
          </div>
        </section>
        <section class="card">
          <header><h2>이 품목과 비슷한 것</h2><span class="hint">같은 재질</span></header>
          <div id="related" class="results" style="margin-top:0"></div>
        </section>
        <section class="card">
          <header><h2>우리 동네 규칙</h2><span class="hint"><button class="chip" type="button" id="open-settings-inline">변경</button></span></header>
          <p style="font-size:13px;color:var(--ink-soft);margin:0">수거함 유무에 따라 같은 물건도 배출처가 달라집니다. 설정을 바꾸면 이 화면의 판정이 즉시 다시 계산됩니다.</p>
        </section>
      </aside>
    </div>
  `;

  bindSteps();
  document.getElementById("questions").addEventListener("click", (event) => {
    const button = event.target.closest(".opt");
    if (!button) return;
    const group = button.closest("[data-question]");
    const questionId = group.dataset.question;
    const value = button.dataset.value;
    const next = { ...state.answers };
    if (next[questionId] === value) delete next[questionId];
    else next[questionId] = value;
    state.answers = next;
    renderItem(itemId, new URLSearchParams(Object.entries(next).map(([k, v]) => [k, v])));
  });
  document.getElementById("log-btn").addEventListener("click", async () => {
    const button = document.getElementById("log-btn");
    button.disabled = true;
    try {
      const response = await api("/api/log", {
        method: "POST",
        body: JSON.stringify({ itemId, answers: state.answers }),
      });
      toast(`기록했어요 · 매립 ${formatGrams(response.verdict.impact.divertedG)} 회피`);
      button.textContent = "기록됨";
    } catch (error) {
      toast("기록을 저장하지 못했어요. 잠시 뒤 다시 시도해 주세요.");
      button.disabled = false;
    }
  });
  document.getElementById("again-btn").addEventListener("click", () => (location.hash = "#/"));
  document.getElementById("open-settings-inline").addEventListener("click", openSettings);
  loadRelated(profile, item.id);
}

function bindSteps() {
  const list = document.getElementById("steps");
  if (!list) return;
  const progress = document.getElementById("step-progress");
  const update = () => {
    const steps = [...list.querySelectorAll(".step")];
    const done = steps.filter((step) => step.dataset.done === "true").length;
    progress.textContent = `${done} / ${steps.length}`;
  };
  const toggle = (step) => {
    const done = step.dataset.done === "true";
    step.dataset.done = done ? "false" : "true";
    step.setAttribute("aria-checked", done ? "false" : "true");
    update();
  };
  list.addEventListener("click", (event) => {
    const step = event.target.closest(".step");
    if (step) toggle(step);
  });
  list.addEventListener("keydown", (event) => {
    if (event.key !== " " && event.key !== "Enter") return;
    const step = event.target.closest(".step");
    if (!step) return;
    event.preventDefault();
    toggle(step);
  });
}

async function loadRelated(profile, currentId) {
  try {
    const data = await api(`/api/related/${encodeURIComponent(currentId)}`);
    const box = document.getElementById("related");
    if (!box) return;
    box.innerHTML = data.items
      .map(
        (entry) => `<button class="result" type="button" data-item-id="${esc(entry.id)}">
          <span class="name">${esc(entry.name)}</span>${routeBadge(entry.route)}
          <span class="meta">${esc(entry.materialLabel || entry.category || "")}</span></button>`
      )
      .join("");
    box.addEventListener("click", (event) => {
      const row = event.target.closest("[data-item-id]");
      if (row) openItem(row.dataset.itemId, {});
    });
  } catch (_) {}
}

/* ---------------- impact ---------------- */
async function renderImpact() {
  els.view.innerHTML = `<div class="page-head"><h1>임팩트</h1><p>판정을 기록하면 매립 회피량과 CO₂e 절감 추정치가 쌓입니다.</p></div>
    <div class="empty" style="border-style:solid">불러오는 중…</div>`;
  let stats;
  try {
    stats = await api("/api/stats");
  } catch (error) {
    els.view.innerHTML = `<div class="page-head"><h1>임팩트</h1></div><div class="empty">기록을 불러오지 못했습니다.</div>`;
    return;
  }
  const max = Math.max(1, ...stats.series.map((day) => day.divertedG));
  const trees = stats.co2eG / 21.8;
  const drives = stats.co2eG / 120;
  const charges = stats.co2eG / 8.2;
  const projection = stats.projection || { divertedG: 0, co2eG: 0 };
  const routeTotalValue = Object.values(stats.byRoute).reduce((a, b) => a + b, 0);
  const routes = ["RECYCLE", "GENERAL", "SPECIAL", "BULKY", "FOOD"];
  const routeTotal = Math.max(1, routeTotalValue);

  els.view.innerHTML = `
    <div class="page-head"><h1>임팩트</h1><p>판정을 기록하면 매립 회피량과 CO₂e 절감 추정치가 쌓입니다. 계수는 <a href="#/method">기준 페이지</a>에 공개합니다.</p></div>
    <div class="stat-grid">
      <div class="stat"><div class="k">총 판정</div><div class="v">${stats.totalVerdicts}</div><div class="u">건</div><div class="foot">${stats.streakDays}일 연속 기록</div></div>
      <div class="stat"><div class="k">매립 회피</div><div class="v">${formatGrams(stats.divertedG)}</div><div class="u">누적</div><div class="foot">재활용·재사용·음식물류</div></div>
      <div class="stat"><div class="k">CO₂e 절감</div><div class="v">${stats.co2eG.toFixed(1)} g</div><div class="u">추정</div><div class="foot">나무 ${trees.toFixed(1)}그루·하루</div></div>
      <div class="stat"><div class="k">재활용 판정 비율</div><div class="v">${Math.round(stats.recycledShare * 100)}%</div><div class="u">전체 중</div><div class="foot">${stats.recycledCount}건</div></div>
    </div>

    <section class="card chart-card">
      <header><h2>최근 7일</h2><span class="hint">매립 회피량 (g)</span></header>
      <div class="chart" role="img" aria-label="최근 7일 매립 회피량 막대 그래프">
        ${stats.series
          .map(
            (day) => `
          <div class="bar-wrap">
            <span class="bar-value">${day.divertedG ? Math.round(day.divertedG) : ""}</span>
            <div class="bar" data-zero="${day.divertedG === 0}" style="height:${Math.max(3, Math.round((day.divertedG / max) * 130))}px"></div>
            <span class="bar-label">${esc(day.label)}</span>
          </div>`
          )
          .join("")}
      </div>
    </section>

    <div class="split">
      <section class="card">
        <header><h2>배출처 분포</h2><span class="hint">전체 판정</span></header>
        <div class="route-bars">
          ${routes
            .map((route) => {
              const count = stats.byRoute[route] || 0;
              return `<div class="route-bar" data-route="${route}">
                <span>${ROUTE_LABELS[route]}</span>
                <span class="track"><span class="fill" style="width:${Math.round((count / routeTotal) * 100)}%"></span></span>
                <span class="n">${count}</span>
              </div>`;
            })
            .join("")}
        </div>
      </section>
      <section class="card">
        <header><h2>자주 찾은 품목</h2><span class="hint">상위 5</span></header>
        <ul class="recent" id="top-items">
          ${stats.topItems.length
            ? stats.topItems
                .map(
                  (entry) => `<li><button class="chip" style="border:0;background:none;padding:0;font:inherit" data-item-id="${esc(entry.itemId)}">
                    <span class="name">${esc(entry.itemName)}</span></button><span class="when">${entry.count}회</span></li>`
                )
                .join("")
            : `<li><span class="name" style="color:var(--ink-faint)">아직 데이터가 없습니다</span></li>`}
        </ul>
      </section>
    </div>

    <div class="stat-grid" style="margin-top:24px">
      <div class="stat"><div class="k">지금 속도면 1년</div><div class="v">${formatGrams(projection.divertedG)}</div><div class="u">매립 회피</div><div class="foot">최근 7일 페이스 기준</div></div>
      <div class="stat"><div class="k">1년 CO₂e</div><div class="v">${(projection.co2eG / 1000).toFixed(2)} kg</div><div class="u">추정</div><div class="foot">나무 ${(projection.co2eG / 21.8).toFixed(1)}그루·하루</div></div>
      <div class="stat"><div class="k">스마트폰 충전</div><div class="v">${charges < 0.1 ? "<0.1" : charges.toFixed(1)}</div><div class="u">회 분량</div><div class="foot">1회 충전 ≈ 8.2g</div></div>
      <div class="stat"><div class="k">자동차로 치면</div><div class="v">${drives < 0.01 ? "<0.01" : drives.toFixed(2)}</div><div class="u">km</div><div class="foot">1km ≈ 120g</div></div>
    </div>
  `;
  document.getElementById("top-items").addEventListener("click", (event) => {
    const row = event.target.closest("[data-item-id]");
    if (row) openItem(row.dataset.itemId, {});
  });
}

/* ---------------- method ---------------- */
async function renderMethod() {
  let factors = {};
  let equivalences = {};
  try {
    const data = await api("/api/factors");
    factors = data.factors;
    equivalences = data.equivalences;
  } catch (_) {}
  els.view.innerHTML = `
    <div class="page-head">
      <h1>기준과 한계</h1>
      <p>이 판정기가 무엇을 근거로, 무엇을 근거로 하지 않는지 적어 둡니다.</p>
    </div>
    <div class="split">
      <div class="prose">
        <h2>규칙은 어디서 왔나</h2>
        <ul>
          <li>서울시 <strong>분리배출 기준 정리(2025년 7월, 60여 개 품목 표준안)</strong> — 스티로폼·종이팩·플라스틱 용기 등 자치구마다 달랐던 기준을 통일한 자료</li>
          <li>환경부 <strong>재활용품 분리배출 가이드라인</strong> — 페트병 라벨 제거, 압착, 뚜껑 닫기, 합성수지 용기의 이물질 제거</li>
          <li>지자체 배출 안내(동작·도봉·화성 등) — 깨진 유리, 도자기, 종이팩 교환 등 예외 처리</li>
        </ul>

        <h2>판정은 어떻게 계산되나</h2>
        <p>제품은 <strong>재질 프로파일</strong>을 가리키고, 프로파일에 기본 배출처·준비 순서·주의사항이 들어 있습니다. 사용자의 답변은 다음 순서로 판정을 바꿉니다.</p>
        <ol>
          <li><strong>오염도</strong> — 재질이 오염에 민감하고 '많이 오염'이면 종량제로 내립니다. 엄격 기준 재질(스티로폼·호일)은 '살짝'부터 종량제입니다.</li>
          <li><strong>파손</strong> — 깨진 유리는 수거인 안전을 위해 종량제로 바꾸고 포장 순서를 제공합니다.</li>
          <li><strong>크기</strong> — 30cm를 넘는 가구·목재는 대형폐기물로 넘기고 신고 절차를 안내합니다.</li>
          <li><strong>지역 규칙</strong> — 수거함이 없는 항목은 다른 배출처로 내리고, 적용된 이유를 화면에 표시합니다.</li>
        </ol>
        <p>같은 입력이면 항상 같은 결과가 나오는 결정적 규칙이며, 판정마다 근거 문장과 대안(예: "라벨을 떼면")을 함께 계산합니다.</p>

        <h2>하지 않는 것</h2>
        <ul>
          <li>사진 인식이나 생성형 AI로 재질을 추측하지 않습니다. 재질 오분류가 잘못된 배출로 이어지기 때문입니다.</li>
          <li>지자체 조례를 실시간으로 조회하지 않습니다. 수거함 유무·수수료는 '우리 동네 규칙'에서 직접 설정합니다.</li>
          <li>탄소 계수는 참고값입니다. 문헌 계수와 추정치를 구분해 표시합니다.</li>
        </ul>
        <p>실제 배출 전에 거주지 구청의 안내를 한 번 더 확인하세요. 이 도구는 판단을 돕는 참고 자료입니다.</p>
      </div>
      <div>
        <section class="card">
          <header><h2>탄소 계수</h2><span class="hint">1kg 재활용 시</span></header>
          <table class="table">
            <thead><tr><th>재질</th><th>kgCO₂e/kg</th><th>근거</th></tr></thead>            <tbody>
              ${Object.entries(factors)
                .sort((a, b) => b[1].kgco2e_per_kg - a[1].kgco2e_per_kg)
                .map(
                  ([key, value]) => `<tr>
                    <td><code>${esc(key)}</code></td>
                    <td>${value.kgco2e_per_kg}</td>
                    <td><span class="${value.confidence === "문헌" ? "tag-doc" : "tag-est"}">${esc(value.confidence)}</span></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
          <p class="hint" style="margin-top:10px">${esc(equivalences.note || "")}</p>
        </section>
        <section class="card" style="margin-top:18px">
          <header><h2>알려진 한계</h2></header>
          <ul class="cautions" style="list-style:none;padding:0">
            <li>${icon("alert", 15)}<span>품목 데이터 101개는 대표 제품 기준입니다. 같은 이름이라도 재질이 다르면 결과가 달라질 수 있습니다.</span></li>
            <li>${icon("alert", 15)}<span>지역 규칙은 사용자가 설정한 값만 반영합니다. 조례 자동 조회는 다음 단계입니다.</span></li>
            <li>${icon("alert", 15)}<span>탄소 계수 중 '추정' 표시는 문헌이 아닌 계산값입니다.</span></li>
          </ul>
        </section>
      </div>
    </div>
  `;
}

/* ---------------- settings drawer ---------------- */
async function openSettings() {
  els.settings.hidden = false;
  document.body.style.overflow = "hidden";
  els.settingsPanel.innerHTML = `<h2 id="settings-title">우리 동네 규칙</h2>
    <p class="sub">수거함 유무와 신고 방법을 설정하면 모든 판정에 반영됩니다.</p>
    <div class="empty">불러오는 중…</div>`;
  try {
    const data = await api("/api/settings");
    const fields = data.fields;
    const overrides = data.overrides;
    els.settingsPanel.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px">
        <h2 id="settings-title">우리 동네 규칙</h2>
        <button class="ghost-btn" id="settings-close" type="button" aria-label="닫기">${icon("close", 15)} 닫기</button>
      </div>
      <p class="sub">${esc(data.pack.label)} · ${esc(data.pack.basis)}</p>
      <div id="settings-fields">
        ${fields
          .map((field) => {
            if (field.type === "bool") {
              return `<div class="setting"><div class="row">
                <span class="label">${esc(field.label)}</span>
                <label class="switch"><input type="checkbox" data-field="${esc(field.id)}" ${overrides[field.id] ? "checked" : ""} aria-label="${esc(field.label)}"><span></span></label>
              </div><span class="hint">${esc(field.off_hint || "")}</span></div>`;
            }
            return `<div class="setting"><span class="label">${esc(field.label)}</span>
              <div class="seg" data-field="${esc(field.id)}">
                ${field.options
                  .map(
                    (option) => `<button type="button" data-value="${esc(option.value)}" aria-pressed="${overrides[field.id] === option.value}">${esc(option.label)}</button>`
                  )
                  .join("")}
              </div></div>`;
          })
          .join("")}
      </div>
      <p class="hint">기준: ${esc(data.pack.basis)}. 실제 조례와 다를 수 있으니 구청 안내를 확인하세요.</p>
    `;
    document.getElementById("settings-close").addEventListener("click", closeSettings);
    document.getElementById("settings-fields").addEventListener("change", onSettingsChange);
    document.getElementById("settings-fields").addEventListener("click", (event) => {
      const button = event.target.closest(".seg button");
      if (!button) return;
      const group = button.closest(".seg");
      [...group.querySelectorAll("button")].forEach((b) => b.setAttribute("aria-pressed", "false"));
      button.setAttribute("aria-pressed", "true");
      saveSettings();
    });
  } catch (error) {
    els.settingsPanel.innerHTML = `<h2>우리 동네 규칙</h2><div class="empty">설정을 불러오지 못했습니다.</div>`;
  }
}

function onSettingsChange(event) {
  if (event.target.matches("[data-field]")) saveSettings();
}

async function saveSettings() {
  const overrides = {};
  document.querySelectorAll("#settings-fields [data-field]").forEach((element) => {
    if (element.matches('input[type="checkbox"]')) overrides[element.dataset.field] = element.checked;
  });
  document.querySelectorAll("#settings-fields .seg").forEach((group) => {
    const active = group.querySelector('button[aria-pressed="true"]');
    if (active) overrides[group.dataset.field] = active.dataset.value;
  });
  try {
    const data = await api("/api/settings", { method: "PUT", body: JSON.stringify({ overrides }) });
    state.overrides = data.overrides;
    toast("우리 동네 규칙에 반영했어요");
    const hash = location.hash;
    if (hash.startsWith("#/item/")) router(true);
  } catch (error) {
    toast("설정을 저장하지 못했어요");
  }
}

function closeSettings() {
  els.settings.hidden = true;
  document.body.style.overflow = "";
}

/* ---------------- router ---------------- */
function parseHash() {
  const raw = (location.hash || "#/").replace(/^#/, "");
  const [path, query = ""] = raw.split("?");
  const parts = path.split("/").filter(Boolean);
  return { parts, params: new URLSearchParams(query) };
}

function setNav(name) {
  document.querySelectorAll("[data-nav]").forEach((link) => {
    if (link.dataset.nav === name) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
}

async function router(force = false) {
  const { parts, params } = parseHash();
  const view = parts[0] || "home";
  window.scrollTo({ top: 0, behavior: "instant" in window ? "instant" : "auto" });
  if (view === "item" && parts[1]) {
    setNav("home");
    await renderItem(decodeURIComponent(parts[1]), params);
  } else if (view === "impact") {
    setNav("impact");
    await renderImpact();
  } else if (view === "method") {
    setNav("method");
    await renderMethod();
  } else {
    setNav("home");
    renderHome();
  }
  if (force) return;
}

/* ---------------- boot ---------------- */
els.settingsOpen.addEventListener("click", openSettings);
els.settings.addEventListener("click", (event) => {
  if (event.target === els.settings) closeSettings();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !els.settings.hidden) closeSettings();
});
window.addEventListener("hashchange", () => router());
router();

/* ---------------- demo mode ----------------
   Used by the recorded demo: ?demo=1 keeps a caption bar and a fake cursor so
   a silent screen recording still explains itself. */
const demoMode = new URLSearchParams(location.search).get("demo") === "1";
if (demoMode) {
  document.body.classList.add("demo");
  els.caption.hidden = false;
  const cursor = document.createElement("div");
  cursor.className = "cursor";
  cursor.style.left = "50%";
  cursor.style.top = "50%";
  document.body.appendChild(cursor);
  window.demoSay = (text) => {
    els.caption.textContent = text;
    els.caption.dataset.show = text ? "true" : "false";
  };
  window.demoCursor = (x, y) => {
    cursor.style.left = `${x}px`;
    cursor.style.top = `${y}px`;
  };
  document.addEventListener("mousemove", (event) => {
    window.demoCursor(event.clientX, event.clientY);
  });
  window.demoSay("RightBin — 헷갈리는 분리배출을 15초 안에");
}
