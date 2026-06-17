"use strict";

/*
 * EcoTrack frontend.
 * - Emission factors come from GET /categories (single source of truth with
 *   the backend — no duplicated factor tables here).
 * - All AI-generated text is HTML-escaped before insertion (XSS prevention).
 * - Insights/tips refreshes are debounced so rapid entry logging triggers one
 *   refresh, not N (efficiency).
 */

const API = ""; // same origin

let CATEGORIES = { labels: {}, descriptions: {}, factors: {} };

// ---- security: escape any text before putting it in the DOM ----
function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str == null ? "" : String(str);
  return div.innerHTML;
}

// ---- tiny debounce so we don't refetch AI on every keystroke/entry ----
function debounce(fn, ms) {
  let t;
  return (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), ms);
  };
}

async function api(path, options) {
  const res = await fetch(API + path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail || detail;
    } catch (_) {}
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.status === 204 ? null : res.json();
}

// ---------------------------------------------------------------------------
// Category / subtype dropdowns (populated from backend)
// ---------------------------------------------------------------------------
function populateCategorySelect() {
  const sel = document.getElementById("category");
  sel.innerHTML = "";
  Object.entries(CATEGORIES.labels).forEach(([key, label]) => {
    const opt = document.createElement("option");
    opt.value = key;
    opt.textContent = label;
    sel.appendChild(opt);
  });
  populateSubtypeSelect();
}

function populateSubtypeSelect() {
  const category = document.getElementById("category").value;
  const subtypeSel = document.getElementById("subtype");
  const simSel = document.getElementById("sim-subtype");
  subtypeSel.innerHTML = "";
  const subtypes = CATEGORIES.factors[category] || {};
  Object.keys(subtypes).forEach((sub) => {
    const opt = document.createElement("option");
    opt.value = sub;
    opt.textContent = `${sub.replace(/_/g, " ")} (${subtypes[sub]} kg/unit)`;
    subtypeSel.appendChild(opt);
  });
  document.getElementById("factor-hint").textContent =
    CATEGORIES.descriptions[category] || "";

  // simulator uses the same category's subtypes
  simSel.innerHTML = "";
  Object.keys(subtypes).forEach((sub) => {
    const opt = document.createElement("option");
    opt.value = `${category}|${sub}`;
    opt.textContent = sub.replace(/_/g, " ");
    simSel.appendChild(opt);
  });
}

// ---------------------------------------------------------------------------
// TRACK: summary + entries
// ---------------------------------------------------------------------------
async function refreshSummary() {
  const summary = await api("/summary");
  document.getElementById("total-co2e").textContent =
    summary.total_co2e_kg.toFixed(1);

  // category bars
  const barsEl = document.getElementById("category-bars");
  const cats = summary.by_category;
  const max = Math.max(1, ...Object.values(cats));
  barsEl.innerHTML = "";
  Object.entries(cats).forEach(([cat, val]) => {
    const pct = Math.round((val / max) * 100);
    const row = document.createElement("div");
    row.className = "bar-row";
    row.innerHTML = `
      <div class="bar-label"><span>${escapeHtml(
        CATEGORIES.labels[cat] || cat
      )}</span><span>${val.toFixed(1)} kg</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>`;
    barsEl.appendChild(row);
  });
  if (!Object.keys(cats).length) {
    barsEl.innerHTML = '<p class="muted">No entries yet.</p>';
  }

  renderBenchmark(summary);
}

function renderBenchmark(summary) {
  const fill = document.getElementById("benchmark-fill");
  const text = document.getElementById("benchmark-text");
  const avg = summary.benchmark_global_avg_kg;
  const pct = Math.min(100, Math.round((summary.total_co2e_kg / (avg * 2)) * 100));
  fill.style.width = pct + "%";
  if (summary.vs_global_avg_pct == null) {
    text.textContent = "Log activities to compare against the global average.";
  } else if (summary.vs_global_avg_pct <= 0) {
    text.textContent = `You're ${Math.abs(
      summary.vs_global_avg_pct
    )}% below the global average for this period — great work!`;
  } else {
    text.textContent = `You're ${summary.vs_global_avg_pct}% above the global average (${avg} kg) for this period.`;
  }
}

async function refreshEntries() {
  const entries = await api("/entries?days=30");
  const list = document.getElementById("entries-list");
  list.innerHTML = "";
  entries
    .slice(-8)
    .reverse()
    .forEach((e) => {
      const li = document.createElement("li");
      li.innerHTML = `<span>${escapeHtml(
        e.subtype.replace(/_/g, " ")
      )} · ${e.amount} → <strong>${e.co2e_kg.toFixed(
        2
      )} kg</strong></span>`;
      const btn = document.createElement("button");
      btn.className = "del";
      btn.textContent = "Delete";
      btn.setAttribute("aria-label", "Delete this entry");
      btn.onclick = async () => {
        await api(`/entries/${e.id}`, { method: "DELETE" });
        refreshAll();
      };
      li.appendChild(btn);
      list.appendChild(li);
    });
  if (!entries.length) {
    list.innerHTML = '<li class="muted">No entries yet.</li>';
  }
}

// ---------------------------------------------------------------------------
// PERSONALIZED INSIGHTS
// ---------------------------------------------------------------------------
async function refreshInsights() {
  const panel = document.getElementById("insights-panel");
  panel.innerHTML = '<p class="muted">Generating your personalized insights…</p>';
  try {
    const ins = await api("/insights");
    panel.innerHTML = `
      <p class="insights-headline">${escapeHtml(ins.headline)}</p>
      <p>${escapeHtml(ins.narrative)}</p>`;
  } catch (err) {
    panel.innerHTML = `<p class="muted">Insights are unavailable right now: ${escapeHtml(
      err.message
    )}</p>`;
  }
}

// ---------------------------------------------------------------------------
// REDUCE: tips, goal, simulate
// ---------------------------------------------------------------------------
async function refreshTips() {
  const list = document.getElementById("tips-list");
  list.innerHTML = '<li class="muted">Loading tips…</li>';
  try {
    const data = await api("/tips");
    list.innerHTML = "";
    data.tips.forEach((t) => {
      const li = document.createElement("li");
      li.innerHTML = `
        <div class="tip-title">${escapeHtml(t.title)}
          <span class="tip-meta">${escapeHtml(t.effort)} effort · ~${Number(
        t.impact_kg_co2e_per_year
      ).toFixed(0)} kg/yr</span></div>
        <div class="muted">${escapeHtml(t.explanation)}</div>`;
      list.appendChild(li);
    });
  } catch (err) {
    list.innerHTML = `<li class="muted">Tips unavailable: ${escapeHtml(
      err.message
    )}</li>`;
  }
}

async function refreshGoal() {
  const goal = await api("/goals");
  const fill = document.getElementById("goal-fill");
  const text = document.getElementById("goal-text");
  if (!goal) {
    fill.style.width = "0%";
    text.textContent = "No goal set yet.";
    return;
  }
  const pct = Math.min(100, goal.progress_pct);
  fill.style.width = pct + "%";
  text.textContent = goal.on_track
    ? `On track: ${goal.current_month_kg_co2e.toFixed(1)} of ${goal.target_kg_co2e_per_month} kg (${goal.progress_pct}%).`
    : `Over target: ${goal.current_month_kg_co2e.toFixed(1)} of ${goal.target_kg_co2e_per_month} kg (${goal.progress_pct}%).`;
}

// debounced AI refresh — batch rapid entry logging into one call
const refreshAI = debounce(() => {
  refreshInsights();
  refreshTips();
}, 600);

async function refreshAll() {
  await Promise.all([refreshSummary(), refreshEntries(), refreshGoal()]);
  refreshAI();
}

// ---------------------------------------------------------------------------
// Wiring
// ---------------------------------------------------------------------------
function wireEvents() {
  document
    .getElementById("category")
    .addEventListener("change", populateSubtypeSelect);

  document.getElementById("entry-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const status = document.getElementById("form-status");
    const body = {
      category: document.getElementById("category").value,
      subtype: document.getElementById("subtype").value,
      amount: parseFloat(document.getElementById("amount").value),
      note: document.getElementById("note").value || null,
    };
    try {
      await api("/entries", { method: "POST", body: JSON.stringify(body) });
      status.textContent = "✅ Logged!";
      e.target.reset();
      populateSubtypeSelect();
      refreshAll();
    } catch (err) {
      status.textContent = "⚠️ " + err.message;
    }
  });

  document.getElementById("goal-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const target = parseFloat(document.getElementById("goal-target").value);
    if (!target) return;
    await api("/goals", {
      method: "POST",
      body: JSON.stringify({ target_kg_co2e_per_month: target }),
    });
    refreshGoal();
  });

  document
    .getElementById("simulate-form")
    .addEventListener("submit", async (e) => {
      e.preventDefault();
      const [category, subtype] = document
        .getElementById("sim-subtype")
        .value.split("|");
      const body = {
        category,
        subtype,
        current_amount: parseFloat(document.getElementById("sim-current").value) || 0,
        new_amount: parseFloat(document.getElementById("sim-new").value) || 0,
      };
      const out = document.getElementById("simulate-text");
      try {
        const r = await api("/simulate", {
          method: "POST",
          body: JSON.stringify(body),
        });
        out.textContent =
          r.saved_co2e_kg >= 0
            ? `You'd save ${r.saved_co2e_kg} kg CO₂e (${r.percent_reduction}% less).`
            : `That increases emissions by ${Math.abs(r.saved_co2e_kg)} kg CO₂e.`;
      } catch (err) {
        out.textContent = "⚠️ " + err.message;
      }
    });

  document
    .getElementById("refresh-insights")
    .addEventListener("click", () => {
      refreshInsights();
      refreshTips();
    });
}

async function init() {
  CATEGORIES = await api("/categories");
  populateCategorySelect();
  wireEvents();
  refreshAll();
}

init();
