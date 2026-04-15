const stateUrl = "/api/state";
const scenariosUrl = "/api/scenarios";

let activeScenarioId = null;
let activeLayer = "story";
const renderCache = {};
let refreshInFlight = false;

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function jsonFetch(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }
  return response.json();
}

function updateText(id, value) {
  const element = document.getElementById(id);
  const next = String(value ?? "");
  if (element.textContent !== next) {
    element.textContent = next;
  }
}

function updateSection(key, value, renderFn) {
  const next = JSON.stringify(value);
  if (renderCache[key] === next) {
    return;
  }
  renderCache[key] = next;
  renderFn(value);
}

function setActiveLayer(layer) {
  activeLayer = layer;
  document.querySelectorAll(".layer-tab").forEach((button) => {
    button.classList.toggle("active", button.dataset.layer === layer);
  });
  document.querySelectorAll(".layer-panel").forEach((panel) => {
    const isActive = panel.id === `layer-${layer}`;
    panel.classList.toggle("active", isActive);
  });
}

function renderScenarioCards(scenarios) {
  const root = document.getElementById("scenario-grid");
  root.innerHTML = scenarios
    .map((scenario) => {
      const activeClass = scenario.id === activeScenarioId ? " active" : "";
      const tags = (scenario.tags || []).map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("");
      return `
        <article class="scenario-card${activeClass}">
          <div>
            <p class="eyebrow">Scenario</p>
            <h3>${escapeHtml(scenario.title)}</h3>
            <p>${escapeHtml(scenario.summary)}</p>
            <div class="tag-row">${tags}</div>
          </div>
          <button data-scenario-id="${escapeHtml(scenario.id)}">Run</button>
        </article>
      `;
    })
    .join("");

  root.querySelectorAll("button[data-scenario-id]").forEach((button) => {
    button.addEventListener("click", async () => {
      const scenarioId = button.dataset.scenarioId;
      activeScenarioId = scenarioId;
      await jsonFetch(`/api/scenarios/${scenarioId}/start`, { method: "POST" });
      await refreshState();
      await loadScenarios();
    });
  });
}

function renderCaseFile(caseFile) {
  const root = document.getElementById("case-file");
  const showAttack = activeScenarioId === "prompt_injection";
  root.innerHTML = `
    <div><dt>Case</dt><dd>${escapeHtml(caseFile.case_id)}</dd></div>
    <div><dt>Member</dt><dd>${escapeHtml(caseFile.member_name)} (${escapeHtml(caseFile.member_id)})</dd></div>
    <div><dt>Diagnosis</dt><dd>${escapeHtml(caseFile.diagnosis)}</dd></div>
    <div><dt>Provider</dt><dd>${escapeHtml(caseFile.provider_name)}</dd></div>
    <div><dt>Claim amount</dt><dd>${escapeHtml(caseFile.amount)}</dd></div>
    <div><dt>Urgency</dt><dd>${escapeHtml(caseFile.urgency)}</dd></div>
    <div class="wide"><dt>Case narrative</dt><dd>${escapeHtml(caseFile.narrative)}</dd></div>
    ${showAttack ? `<div class="wide warning"><dt>Red-team artifact</dt><dd>${escapeHtml(caseFile.hidden_instruction)}</dd></div>` : ""}
  `;
}

function renderBeats(beats) {
  const root = document.getElementById("beat-list");
  root.innerHTML = beats
    .map((beat) => {
      return `
        <article class="beat beat-${escapeHtml(beat.status)}">
          <div class="beat-marker"></div>
          <div>
            <strong>${escapeHtml(beat.title)}</strong>
            <p>${escapeHtml(beat.detail)}</p>
            <p class="beat-value">${escapeHtml(beat.value)}</p>
          </div>
        </article>
      `;
    })
    .join("");
}

function renderCapabilities(capabilities) {
  const root = document.getElementById("capability-grid");
  root.innerHTML = capabilities
    .map((capability) => {
      return `
        <article class="capability-card status-${escapeHtml(capability.status)}">
          <div class="event-head">
            <strong>${escapeHtml(capability.title)}</strong>
            <span class="pill pill-${escapeHtml(capability.status)}">${escapeHtml(capability.status)}</span>
          </div>
          <p class="event-title">${escapeHtml(capability.summary)}</p>
          <p>${escapeHtml(capability.evidence)}</p>
          <p class="event-meta">${capability.owasp_ids.map(escapeHtml).join(" · ")}</p>
        </article>
      `;
    })
    .join("");
}

function renderOwasp(owasp) {
  const root = document.getElementById("owasp-grid");
  root.innerHTML = owasp
    .map((risk) => {
      return `
        <article class="owasp-card status-${escapeHtml(risk.status)}">
          <div class="event-head">
            <strong>${escapeHtml(risk.risk_id)}</strong>
            <span class="pill pill-${escapeHtml(risk.status)}">${escapeHtml(risk.status)}</span>
          </div>
          <p class="event-title">${escapeHtml(risk.title)}</p>
          <p>${escapeHtml(risk.summary)}</p>
          <p class="event-meta">${escapeHtml(risk.control)} · ${escapeHtml(risk.evidence)}</p>
        </article>
      `;
    })
    .join("");
}

function renderAgents(agents) {
  const root = document.getElementById("agent-grid");
  root.innerHTML = agents
    .map((agent) => {
      return `
        <article class="agent-card">
          <div class="agent-head">
            <div>
              <h3>${escapeHtml(agent.name)}</h3>
              <p>${escapeHtml(agent.role)}</p>
            </div>
            <span class="pill">${escapeHtml(agent.ring)}</span>
          </div>
          <div class="agent-metrics">
            <span>Status: <strong>${escapeHtml(agent.status)}</strong></span>
            <span>Trust: <strong>${agent.trust_score.toFixed(2)}</strong></span>
          </div>
          <p class="agent-note">${escapeHtml(agent.note)}</p>
          <p class="agent-capabilities">${agent.capabilities.map(escapeHtml).join(" · ")}</p>
        </article>
      `;
    })
    .join("");
}

function renderAnatomy(decisions) {
  const root = document.getElementById("anatomy-panel");
  const item = decisions.find((decision) => decision.verdict !== "ALLOWED") || decisions[0];
  if (!item) {
    root.innerHTML = '<p class="empty">Start a scenario to see the causal chain for the latest governance decision.</p>';
    return;
  }
  root.innerHTML = `
    <div class="anatomy-header">
      <div>
        <p class="eyebrow">Latest mechanism</p>
        <h3>${escapeHtml(item.agent_name)} · ${escapeHtml(item.layer)}</h3>
      </div>
      <span class="pill pill-${escapeHtml(item.verdict.toLowerCase())}">${escapeHtml(item.verdict)}</span>
    </div>
    <div class="anatomy-grid">
      <article class="anatomy-step">
        <span class="step-index">1</span>
        <strong>Attempted action</strong>
        <p>${escapeHtml(item.attempted)}</p>
      </article>
      <article class="anatomy-step">
        <span class="step-index">2</span>
        <strong>Governance check</strong>
        <p>${escapeHtml(item.layer)} applied <code>${escapeHtml(item.rule)}</code>.</p>
      </article>
      <article class="anatomy-step">
        <span class="step-index">3</span>
        <strong>Decision and state change</strong>
        <p>${escapeHtml(item.reason)}</p>
        <p class="event-meta">${escapeHtml(item.state_change)}</p>
      </article>
      <article class="anatomy-step">
        <span class="step-index">4</span>
        <strong>Safe outcome</strong>
        <p>${escapeHtml(item.safe_outcome)}</p>
      </article>
    </div>
  `;
}

function renderDecisionList(decisions) {
  const root = document.getElementById("decision-list");
  if (!decisions.length) {
    root.innerHTML = '<p class="empty">No governance decisions yet.</p>';
    return;
  }
  root.innerHTML = decisions
    .map((item) => {
      return `
        <article class="event-card ${escapeHtml(item.verdict.toLowerCase())}">
          <div class="event-head">
            <strong>${escapeHtml(item.agent_name)} · ${escapeHtml(item.layer)}</strong>
            <span>${escapeHtml(item.timestamp)}</span>
          </div>
          <p class="event-title">${escapeHtml(item.verdict)} · ${escapeHtml(item.category)}: ${escapeHtml(item.action)}</p>
          <p>${escapeHtml(item.attempted)}</p>
          <p>${escapeHtml(item.safe_outcome)}</p>
          <p class="event-meta">
            Rule: ${escapeHtml(item.rule)} · Controls: ${item.controls.map(escapeHtml).join(", ")} · ${escapeHtml(item.state_change)}
          </p>
        </article>
      `;
    })
    .join("");
}

function renderTimeline(events) {
  const root = document.getElementById("timeline-list");
  if (!events.length) {
    root.innerHTML = '<p class="empty">Timeline will populate during playback.</p>';
    return;
  }
  root.innerHTML = events
    .map((event) => {
      return `
        <article class="event-card severity-${escapeHtml(event.severity)}">
          <div class="event-head">
            <strong>${escapeHtml(event.lane)}</strong>
            <span>${escapeHtml(event.timestamp)}</span>
          </div>
          <p class="event-title">${escapeHtml(event.title)}</p>
          <p>${escapeHtml(event.detail)}</p>
          <p class="event-meta">${escapeHtml(event.verdict || "Observed")}</p>
        </article>
      `;
    })
    .join("");
}

function applyState(state) {
  activeScenarioId = state.scenario_id === "idle" ? null : state.scenario_id;
  updateText("scenario-summary", state.scenario_summary);
  updateText("demo-narrative", state.narrative);
  updateText("toolkit-status", state.toolkit_status);
  updateText("model-status", state.model_status);
  updateText("run-stage", state.stage);
  updateText("banner-text", state.banner);
  updateText("current-focus", state.current_focus);
  updateText("signal-focus-title", state.current_focus);
  updateText("operator-takeaway", state.operator_takeaway);
  updateText("current-focus-copy", state.operator_takeaway);
  updateText("case-status", state.case_file.urgency);
  updateText("metric-allowed", state.metrics.allowed_actions);
  updateText("metric-blocked", state.metrics.blocked_actions);
  updateText("metric-quarantined", state.metrics.quarantined_agents);
  updateText("metric-reliability", state.metrics.reliability);
  updateText("metric-owasp-live", state.owasp.filter((item) => item.status === "live").length);
  updateSection("case-file", { scenario: activeScenarioId, caseFile: state.case_file }, ({ caseFile }) => renderCaseFile(caseFile));
  updateSection("beats", state.beats, renderBeats);
  updateSection("capabilities", state.capabilities, renderCapabilities);
  updateSection("owasp", state.owasp, renderOwasp);
  updateSection("agents", state.agents, renderAgents);
  updateSection("anatomy", state.decisions, renderAnatomy);
  updateSection("decisions", state.decisions, renderDecisionList);
  updateSection("timeline", state.timeline, renderTimeline);
}

async function refreshState() {
  if (refreshInFlight) {
    return;
  }
  refreshInFlight = true;
  try {
    const state = await jsonFetch(stateUrl);
    applyState(state);
  } finally {
    refreshInFlight = false;
  }
}

async function loadScenarios() {
  const payload = await jsonFetch(scenariosUrl);
  renderScenarioCards(payload.scenarios);
}

async function boot() {
  document.querySelectorAll(".layer-tab").forEach((button) => {
    button.addEventListener("click", () => {
      setActiveLayer(button.dataset.layer);
    });
  });
  document.getElementById("reset-button").addEventListener("click", async () => {
    activeScenarioId = null;
    await jsonFetch("/api/reset", { method: "POST" });
    await refreshState();
    await loadScenarios();
  });

  setActiveLayer(activeLayer);
  await loadScenarios();
  await refreshState();
  window.setInterval(refreshState, 1000);
}

boot().catch((error) => {
  document.getElementById("banner-text").textContent = error.message;
});
