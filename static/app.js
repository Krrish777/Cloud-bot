const state = {
  mode: "dry-run",
};

const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 2,
});

const colors = {
  Active: "#2d7d46",
  Idle: "#b16a00",
  Stopped: "#bd4b45",
  Unattached: "#3468a3",
};

function qs(selector) {
  return document.querySelector(selector);
}

function qsa(selector) {
  return Array.from(document.querySelectorAll(selector));
}

function selectedResourceTypes() {
  return qsa(".check-row input:checked").map((item) => item.value);
}

function setMode(mode) {
  state.mode = mode;
  qs("#dryRunMode").classList.toggle("selected", mode === "dry-run");
  qs("#liveMode").classList.toggle("selected", mode === "live");
}

function statusClass(status) {
  return `status-${String(status || "").toLowerCase().replace(/\s+/g, "")}`;
}

function renderBars(costs) {
  const container = qs("#serviceBars");
  const entries = Object.entries(costs || {});
  if (!entries.length) {
    container.innerHTML = '<div class="muted">No cost data</div>';
    return;
  }
  const max = Math.max(...entries.map(([, value]) => Number(value)));
  container.innerHTML = entries
    .map(([service, value]) => {
      const width = max ? Math.max(4, (Number(value) / max) * 100) : 0;
      return `
        <div class="bar-row">
          <div class="bar-label" title="${service}">${service}</div>
          <div class="bar-track"><div class="bar-fill" style="width:${width}%"></div></div>
          <div class="bar-value">${money.format(value)}</div>
        </div>
      `;
    })
    .join("");
}

function renderDonut(summary) {
  const entries = Object.entries(summary || {});
  const total = entries.reduce((sum, [, value]) => sum + Number(value), 0);
  const chart = qs("#donutChart");
  const legend = qs("#utilizationLegend");
  if (!total) {
    chart.style.background = "#edf0ec";
    legend.innerHTML = '<div class="muted">No utilization data</div>';
    return;
  }

  let cursor = 0;
  const stops = entries.map(([label, value]) => {
    const start = cursor;
    const end = cursor + (Number(value) / total) * 360;
    cursor = end;
    return `${colors[label] || "#6b7377"} ${start}deg ${end}deg`;
  });
  chart.style.background = `conic-gradient(${stops.join(", ")})`;
  legend.innerHTML = entries
    .map(([label, value]) => {
      const percent = Math.round((Number(value) / total) * 100);
      return `
        <div class="legend-row">
          <span class="legend-key"><span class="swatch" style="background:${colors[label] || "#6b7377"}"></span>${label}</span>
          <strong>${value} (${percent}%)</strong>
        </div>
      `;
    })
    .join("");
}

function renderRecommendations(rows) {
  const body = qs("#recommendationsBody");
  if (!rows || !rows.length) {
    body.innerHTML = '<tr><td colspan="7" class="muted">No recommendations generated</td></tr>';
    return;
  }
  body.innerHTML = rows
    .map(
      (item) => `
        <tr>
          <td>${item.Priority || ""}</td>
          <td><strong>${item.ResourceName || item.ResourceID}</strong><br><span class="muted">${item.ResourceID}</span></td>
          <td>${item.ResourceType}</td>
          <td>${item.Action}</td>
          <td>${item.Reason}</td>
          <td>${money.format(item.EstimatedMonthlySavings || 0)}</td>
          <td>${item.Risk || "Low"}</td>
        </tr>
      `
    )
    .join("");
}

function renderActions(rows) {
  const body = qs("#actionsBody");
  if (!rows || !rows.length) {
    body.innerHTML = '<tr><td colspan="6" class="muted">No actions processed</td></tr>';
    return;
  }
  body.innerHTML = rows
    .map(
      (item) => `
        <tr>
          <td><strong>${item.ResourceName || item.ResourceId}</strong><br><span class="muted">${item.ResourceId}</span></td>
          <td>${item.ResourceType}</td>
          <td>${item.ActionType}</td>
          <td><span class="${statusClass(item.Status)}">${item.Status}</span></td>
          <td>${money.format(item.EstimatedSavings || 0)}</td>
          <td>${item.Timestamp || ""}</td>
        </tr>
      `
    )
    .join("");
}

function renderAudit(rows) {
  const container = qs("#auditList");
  if (!rows || !rows.length) {
    container.innerHTML = '<div class="muted">No audit records</div>';
    return;
  }
  container.innerHTML = rows
    .slice()
    .reverse()
    .map(
      (item) => `
        <div class="audit-item">
          <div>
            <strong>${item.ResourceID} | ${item.ActionType}</strong>
            <span class="muted">${item.ExecutionTimestamp} | Request ${item.LambdaRequestID}</span>
          </div>
          <span class="${statusClass(item.ExecutionStatus)}">${item.ExecutionStatus}</span>
        </div>
      `
    )
    .join("");
}

function renderResult(data) {
  const summary = data.summary || {};
  qs("#totalSpend").textContent = money.format(summary.TotalSpend || 0);
  qs("#totalSavings").textContent = money.format(summary.TotalEstimatedSavings || 0);
  qs("#recommendationCount").textContent = summary.RecommendationsCount || 0;
  qs("#actionCount").textContent = summary.ActionsCount || 0;
  qs("#runStatus").textContent = data.ExecutionMode || "Ready";
  qs("#requestId").textContent = data.RequestId ? `Request ${data.RequestId}` : "";
  qs("#reportLink").innerHTML = data.ReportURL
    ? `<a href="${data.ReportURL}" target="_blank" rel="noreferrer">CSV Report</a>`
    : "";

  renderBars(data.service_costs);
  renderDonut(data.utilization_summary);
  renderRecommendations(data.recommendations);
  renderActions(data.action_results);
  renderAudit(data.audit_records);
}

async function runScan() {
  const runButton = qs("#runButton");
  const threshold = Number(qs("#threshold").value);
  const lookback = Number(qs("#lookback").value);
  runButton.disabled = true;
  runButton.textContent = "Running...";
  qs("#runStatus").textContent = "Running";

  try {
    const response = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mode: state.mode,
        source: "demo",
        dry_run: state.mode !== "live",
        resource_types: selectedResourceTypes(),
        policy_overrides: {
          idle_cpu_threshold: threshold,
          lookback_days: lookback,
        },
      }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Run failed");
    }
    renderResult(data);
  } catch (error) {
    qs("#runStatus").textContent = "Error";
    console.error(error);
  } finally {
    runButton.disabled = false;
    runButton.textContent = "Run Optimization";
  }
}

function init() {
  qs("#threshold").addEventListener("input", (event) => {
    qs("#thresholdValue").textContent = `${event.target.value}%`;
  });
  qs("#dryRunMode").addEventListener("click", () => setMode("dry-run"));
  qs("#liveMode").addEventListener("click", () => setMode("live"));
  qs("#runButton").addEventListener("click", runScan);
  runScan();
}

document.addEventListener("DOMContentLoaded", init);
