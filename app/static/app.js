const $ = (selector) => document.querySelector(selector);
let currentJob = null;
let animationFrame = null;
let appHealthState = null;

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try { detail = (await response.json()).detail || detail; } catch (_) {}
    throw new Error(detail);
  }
  return response.json();
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.remove("hidden");
  window.setTimeout(() => toast.classList.add("hidden"), 5000);
}

function setBusy(button, busy, text) {
  if (busy) {
    button.dataset.original = button.textContent;
    button.textContent = text;
    button.disabled = true;
  } else {
    button.textContent = button.dataset.original || button.textContent;
    button.disabled = false;
  }
}

function setStages(stage) {
  const order = ["plan", "geometry", "validate", "simulate", "execute", "observe", "report"];
  const current = order.indexOf(stage);
  document.querySelectorAll(".flow-rail span").forEach((element) => {
    element.classList.toggle("active", order.indexOf(element.dataset.stage) <= current);
  });
}

async function loadInitialState() {
  try {
    const [samples, health] = await Promise.all([api("/api/sample-prompts"), api("/health")]);
    appHealthState = health;
    const container = $("#sample-prompts");
    samples.prompts.forEach((prompt, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = `Sample ${index + 1}`;
      button.title = prompt;
      button.addEventListener("click", () => { $("#prompt").value = prompt; });
      container.appendChild(button);
    });
  } catch (error) { showToast(error.message); }
  refreshMoonraker();
}

async function refreshMoonraker() {
  try {
    const status = await api("/api/moonraker/status");
    $("#moonraker-state").textContent = status.connected ? (status.simulated ? "simulated / connected" : "connected") : "disconnected";
    $("#klipper-state").textContent = status.printer?.state || status.server?.klippy_state || "unknown";
    const badge = $("#moonraker-badge");
    badge.textContent = status.simulated ? "MOONRAKER SIM" : (status.connected ? "MOONRAKER ONLINE" : "MOONRAKER OFFLINE");
    badge.className = `badge ${status.connected ? "safe" : "locked"}`;
  } catch (error) {
    $("#moonraker-state").textContent = "unavailable";
  }
}

async function createPlan() {
  const button = $("#plan-button");
  setBusy(button, true, "Planning + validating…");
  try {
    currentJob = await api("/api/jobs", { method: "POST", body: JSON.stringify({ prompt: $("#prompt").value }) });
    renderJob(currentJob);
    $("#workspace").classList.remove("hidden");
    $("#workspace").scrollIntoView({ behavior: "smooth", block: "start" });
    setStages(currentJob.validation.valid ? "simulate" : "validate");
  } catch (error) { showToast(error.message); }
  finally { setBusy(button, false); }
}

function renderJob(job) {
  const label = $("#planner-label");
  label.classList.remove("hidden");
  label.textContent = job.planner.cached ? job.planner.cache_label : `Live planning response: ${job.planner.model_used}`;
  $("#svg-preview").innerHTML = job.svg;
  $("#spec-view").textContent = JSON.stringify(job.spec, null, 2);
  $("#gcode-view").textContent = job.gcode?.content || "G-code was not generated because validation failed.";
  $("#simulation-view").textContent = JSON.stringify(job.simulation, null, 2);
  $("#path-length").textContent = `${job.validation.path_length_mm.toFixed(1)} mm`;
  $("#segments").textContent = job.validation.segment_count.toLocaleString();
  $("#duration").textContent = `${job.validation.estimated_duration_s.toFixed(1)} s`;
  const validationBadge = $("#validation-badge");
  validationBadge.textContent = job.validation.valid ? "PASS" : "REJECTED";
  validationBadge.className = `result ${job.validation.valid ? "pass" : "fail"}`;
  const issues = $("#safety-issues");
  issues.replaceChildren();
  if (!job.validation.issues.length) {
    const item = document.createElement("li"); item.className = "ok"; item.textContent = "All deterministic safety checks passed."; issues.appendChild(item);
  } else {
    job.validation.issues.forEach((issue) => { const item = document.createElement("li"); item.textContent = `${issue.code}: ${issue.message}`; issues.appendChild(item); });
  }
  const repairButton = $("#repair-button");
  repairButton.classList.toggle("hidden", job.status !== "rejected");
  repairButton.disabled = job.status !== "rejected";
  $("#bounds-result").textContent = job.validation.valid ? "inside limits" : "failed";
  $("#gcode-result").textContent = job.gcode_validation?.valid ? "whitelist pass" : "failed / unavailable";
  $("#pen-result").textContent = job.gcode_validation?.pen_is_up ? "safe final state" : "failed";
  $("#execution-status").textContent = `Job ${job.id} · ${job.status}`;
  $("#approve-button").disabled = !(job.status === "awaiting_approval" && job.validation.valid && job.gcode_validation?.valid);
  $("#execute-button").disabled = job.status !== "approved";
  $("#physical-button").disabled = !(job.status === "approved" && appHealthState?.physical_execution_enabled);
  $("#physical-button").textContent = appHealthState?.physical_execution_enabled ? "Execute physical G-code" : "Physical execution locked";
  $("#pause-button").disabled = job.status !== "running";
  $("#resume-button").disabled = job.status !== "paused";
  $("#cancel-button").disabled = !["running", "paused"].includes(job.status);
  $("#replay-button").disabled = false;
  updateVision(job.vision);
  if (job.report) renderReport(job.report);
}

async function repairPlan() {
  if (!currentJob || currentJob.status !== "rejected") return;
  const button = $("#repair-button");
  setBusy(button, true, "Requesting typed correction…");
  try {
    currentJob = await api(`/api/jobs/${currentJob.id}/repair`, { method: "POST", body: "{}" });
    renderJob(currentJob);
    setStages(currentJob.validation.valid ? "simulate" : "validate");
  } catch (error) { showToast(error.message); }
  finally { setBusy(button, false); }
}

function updateVision(metrics) {
  if (!metrics) return;
  $("#vision-progress").textContent = `${(metrics.execution_progress * 100).toFixed(1)}%`;
  $("#progress-bar").value = metrics.execution_progress;
  $("#coverage").textContent = `${(metrics.planned_path_coverage * 100).toFixed(1)}%`;
  $("#deviation").textContent = `${metrics.mean_path_deviation_mm.toFixed(3)} mm`;
  $("#missing").textContent = metrics.possible_missing_segments;
  $("#out-bounds").textContent = metrics.out_of_bounds_detected ? "YES — stop" : "No";
  $("#confidence").textContent = `${(metrics.camera_confidence * 100).toFixed(0)}%`;
}

async function approvePlan() {
  if (!currentJob) return;
  try {
    currentJob = await api(`/api/jobs/${currentJob.id}/approve`, { method: "POST", body: JSON.stringify({ confirmation: currentJob.approval_phrase }) });
    $("#approve-button").disabled = true;
    $("#execute-button").disabled = false;
    $("#physical-button").disabled = !appHealthState?.physical_execution_enabled;
    $("#execution-status").textContent = `Job ${currentJob.id} · explicitly approved`;
    setStages("execute");
  } catch (error) { showToast(error.message); }
}

async function executeSimulation() {
  if (!currentJob) return;
  const button = $("#execute-button");
  setBusy(button, true, "Simulating execution…");
  try {
    currentJob = await api(`/api/jobs/${currentJob.id}/execute`, { method: "POST", body: JSON.stringify({ confirmation: currentJob.execution_phrase, physical: false }) });
    $("#pause-button").disabled = false; $("#cancel-button").disabled = false;
    await playCamera();
    currentJob = await api(`/api/jobs/${currentJob.id}`);
    renderJob(currentJob);
    setStages("report");
  } catch (error) { showToast(error.message); }
  finally {
    button.textContent = button.dataset.original || "Run simulated execution";
    button.disabled = currentJob?.status !== "approved";
  }
}

async function executePhysical() {
  if (!currentJob) return;
  const button = $("#physical-button");
  setBusy(button, true, "Starting physical jobвЂ¦");
  try {
    currentJob = await api(`/api/jobs/${currentJob.id}/execute`, { method: "POST", body: JSON.stringify({ confirmation: currentJob.execution_phrase, physical: true }) });
    renderJob(currentJob);
    setStages("execute");
  } catch (error) { showToast(error.message); }
  finally {
    button.textContent = appHealthState?.physical_execution_enabled ? "Execute physical G-code" : "Physical execution locked";
    button.disabled = !(currentJob?.status === "approved" && appHealthState?.physical_execution_enabled);
  }
}

async function playCamera() {
  setStages("observe");
  for (let step = 0; step <= 10; step += 1) {
    const progress = step / 10;
    const stamp = Date.now();
    $("#camera-frame").src = `/api/jobs/${currentJob.id}/camera.jpg?progress=${progress}&_=${stamp}`;
    await new Promise((resolve) => window.setTimeout(resolve, 120));
    $("#overlay-frame").src = `/api/jobs/${currentJob.id}/overlay.jpg?_=${stamp}`;
    const snapshot = await api(`/api/jobs/${currentJob.id}`);
    updateVision(snapshot.vision);
  }
}

function replayToolpath() {
  if (!currentJob) return;
  if (animationFrame) cancelAnimationFrame(animationFrame);
  const svg = $("#svg-preview svg");
  if (!svg) return;
  let marker = svg.querySelector("#tool-marker");
  if (!marker) {
    marker = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    marker.id = "tool-marker"; marker.setAttribute("r", "2.2"); marker.setAttribute("fill", "#d65d36"); marker.setAttribute("stroke", "#fff"); marker.setAttribute("stroke-width", ".6");
    svg.appendChild(marker);
  }
  const points = currentJob.simulation.points;
  const start = performance.now();
  const visualDuration = Math.min(12000, Math.max(3500, currentJob.simulation.duration_s * 20));
  function tick(now) {
    const fraction = Math.min(1, (now - start) / visualDuration);
    const targetTime = currentJob.simulation.duration_s * fraction;
    let index = points.findIndex((point) => point.t_s >= targetTime);
    if (index < 0) index = points.length - 1;
    const point = points[index];
    marker.setAttribute("cx", point.x_mm); marker.setAttribute("cy", point.y_mm); marker.style.opacity = point.pen_down ? "1" : ".48";
    if (fraction < 1) animationFrame = requestAnimationFrame(tick);
  }
  animationFrame = requestAnimationFrame(tick);
}

function renderReport(report) {
  $("#report-panel").classList.remove("hidden");
  $("#report-json").href = `/api/jobs/${currentJob.id}/report.json`;
  $("#report-md").href = `/api/jobs/${currentJob.id}/report.md`;
  const values = [
    ["Status", report.status], ["Mode", report.mode],
    ["Model", report.planning.model_used],
    ["Coverage estimate", report.observed ? `${(report.observed.planned_path_coverage * 100).toFixed(1)}%` : "n/a"],
  ];
  const summary = $("#report-summary"); summary.replaceChildren();
  values.forEach(([label, value]) => { const item = document.createElement("div"); const small = document.createElement("small"); const strong = document.createElement("strong"); small.textContent = label; strong.textContent = value; item.append(small, strong); summary.appendChild(item); });
}

async function control(action) {
  if (!currentJob) return;
  try {
    currentJob = await api(`/api/jobs/${currentJob.id}/${action}`, { method: "POST", body: "{}" });
    $("#execution-status").textContent = `Job ${currentJob.id} · ${currentJob.status}`;
    $("#resume-button").disabled = currentJob.status !== "paused";
  } catch (error) { showToast(error.message); }
}

document.addEventListener("DOMContentLoaded", () => {
  loadInitialState();
  $("#plan-button").addEventListener("click", createPlan);
  $("#repair-button").addEventListener("click", repairPlan);
  $("#approve-button").addEventListener("click", approvePlan);
  $("#execute-button").addEventListener("click", executeSimulation);
  $("#physical-button").addEventListener("click", executePhysical);
  $("#replay-button").addEventListener("click", replayToolpath);
  $("#pause-button").addEventListener("click", () => control("pause"));
  $("#resume-button").addEventListener("click", () => control("resume"));
  $("#cancel-button").addEventListener("click", () => control("cancel"));
  document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => {
    document.querySelectorAll(".tab,.tab-content").forEach((element) => element.classList.remove("active"));
    tab.classList.add("active"); $(`#${tab.dataset.tab}-view`).classList.add("active");
  }));
});
