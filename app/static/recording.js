const record$ = (selector) => document.querySelector(selector);
let recordJob = null;
let healthState = null;
let pollHandle = null;

async function recordApi(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json", ...(options.headers || {}) }, ...options });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try { detail = (await response.json()).detail || detail; } catch (_) {}
    throw new Error(detail);
  }
  return response.json();
}

function recordToast(message) {
  const toast = record$("#record-toast");
  toast.textContent = message;
  toast.classList.remove("hidden");
  window.setTimeout(() => toast.classList.add("hidden"), 5000);
}

function statusClass(element, state) {
  element.className = `status ${state}`;
}

function setCameraState(name, available) {
  const label = record$(`#${name}-live`);
  const image = record$(`#${name}-stream`);
  label.textContent = available ? "LIVE" : "OFFLINE";
  label.style.color = available ? "var(--safe)" : "var(--danger)";
  image.closest(".media-stage").classList.toggle("offline", !available);
}

async function loadRecordingState() {
  try {
    const [health, moonraker, cameras] = await Promise.all([
      recordApi("/health"), recordApi("/api/moonraker/status"), recordApi("/api/cameras/status"),
    ]);
    healthState = health;
    const klipper = record$("#klipper-badge");
    const homedAxes = moonraker.machine?.toolhead?.homed_axes || "";
    const unhomed = moonraker.connected && !moonraker.simulated && !["xyz", "zyx"].includes(homedAxes);
    klipper.textContent = !moonraker.connected ? "KLIPPER OFFLINE" : (unhomed ? `KLIPPER UNHOMED (${homedAxes || "none"})` : `KLIPPER ${(moonraker.printer?.state || moonraker.server?.klippy_state || "ONLINE").toUpperCase()}`);
    statusClass(klipper, moonraker.connected && !unhomed ? "safe" : "danger");
    const physical = record$("#physical-badge");
    physical.textContent = health.physical_execution_enabled ? "PHYSICAL ARMED" : "PHYSICAL LOCKED";
    statusClass(physical, health.physical_execution_enabled ? "warning" : "danger");
    const homingReady = moonraker.connected && !moonraker.simulated
      && moonraker.server?.klippy_state === "ready" && moonraker.printer?.state === "ready";
    record$("#home-record").disabled = !(health.physical_execution_enabled && homingReady);
    const names = new Set(cameras.cameras.filter((camera) => camera.configured).map((camera) => camera.name));
    for (const name of ["canvas", "nozzle"]) {
      const label = record$(`#${name}-live`);
      label.textContent = names.has(name) ? "CONFIGURED" : "OFFLINE";
      label.style.color = names.has(name) ? "var(--warning)" : "var(--danger)";
    }
  } catch (error) { recordToast(error.message); }

  const savedJob = new URLSearchParams(window.location.search).get("job_id") || sessionStorage.getItem("plotterJobId");
  if (savedJob) {
    try { renderRecordingJob(await recordApi(`/api/jobs/${savedJob}`)); } catch (_) { sessionStorage.removeItem("plotterJobId"); }
  }
}

function renderVision(metrics) {
  if (!metrics) return;
  record$("#vision-progress-record").textContent = `${(metrics.execution_progress * 100).toFixed(1)}%`;
  record$("#vision-coverage-record").textContent = `${(metrics.planned_path_coverage * 100).toFixed(1)}%`;
  record$("#vision-deviation-record").textContent = `${metrics.mean_path_deviation_mm.toFixed(2)} mm`;
  record$("#vision-missing-record").textContent = metrics.possible_missing_segments;
  record$("#vision-bounds-record").textContent = metrics.out_of_bounds_detected ? "YES / STOP" : "NO";
  record$("#vision-confidence-record").textContent = `${(metrics.camera_confidence * 100).toFixed(0)}%`;
}

function renderRecordingJob(job) {
  recordJob = job;
  sessionStorage.setItem("plotterJobId", job.id);
  record$("#record-svg").innerHTML = job.svg;
  record$("#preview-state").textContent = job.validation.valid ? "DETERMINISTIC" : "REJECTED";
  record$("#path-value").textContent = `${job.validation.path_length_mm.toFixed(0)} mm`;
  record$("#segments-value").textContent = job.validation.segment_count.toLocaleString();
  record$("#duration-value").textContent = `${job.validation.estimated_duration_s.toFixed(0)} s`;
  record$("#spec-title").textContent = job.spec.title;
  record$("#spec-canvas").textContent = `${job.spec.canvas.width_mm} × ${job.spec.canvas.height_mm} mm`;
  record$("#spec-primitive").textContent = [...new Set(job.spec.objects.map((item) => item.library_id || item.type))].join(", ");
  record$("#gcode-status").textContent = job.gcode_validation?.valid ? `${job.gcode.line_count} lines / whitelist PASS` : "not generated";
  record$("#planner-kind").textContent = job.planner.cached ? "CACHED GPT-5.6 FIXTURE" : "LIVE GPT-5.6";
  record$("#model-badge").textContent = `MODEL ${job.planner.model_used}`;
  statusClass(record$("#model-badge"), job.planner.cached ? "warning" : "safe");
  record$("#safety-badge").textContent = job.validation.valid && job.gcode_validation?.valid ? "SAFETY PASS" : "SAFETY REJECTED";
  statusClass(record$("#safety-badge"), job.validation.valid && job.gcode_validation?.valid ? "safe" : "danger");
  record$("#job-id").textContent = job.id;
  record$("#job-status").textContent = job.status.replaceAll("_", " ");
  renderVision(job.vision);
  record$("#observation-overlay").src = `/api/jobs/${job.id}/overlay.jpg?_=${Date.now()}`;

  const confirmation = record$("#confirmation");
  const awaitingApproval = job.status === "awaiting_approval";
  const approved = job.status === "approved";
  confirmation.disabled = !(awaitingApproval || approved);
  confirmation.value = "";
  confirmation.placeholder = awaitingApproval ? job.approval_phrase : (approved ? job.execution_phrase : "No confirmation required now");
  record$("#approve-record").disabled = !awaitingApproval;
  record$("#simulate-record").disabled = !approved;
  const physicalButton = record$("#physical-record");
  physicalButton.disabled = !(approved && healthState?.physical_execution_enabled);
  physicalButton.textContent = "Execute G-code";
  record$("#pause-record").disabled = job.status !== "running";
  record$("#resume-record").disabled = job.status !== "paused";
  record$("#cancel-record").disabled = !["running", "paused"].includes(job.status);

  if (["running", "paused"].includes(job.status)) startJobPolling();
  else stopJobPolling();
}

async function generateRecordingPlan() {
  const button = record$("#generate-record");
  const original = button.textContent;
  button.disabled = true; button.textContent = "GPT-5.6 → schema → validation…";
  try {
    renderRecordingJob(await recordApi("/api/jobs", { method: "POST", body: JSON.stringify({ prompt: record$("#record-prompt").value }) }));
  } catch (error) { recordToast(error.message); }
  finally { button.disabled = false; button.textContent = original; }
}

async function approveRecordingPlan() {
  if (!recordJob) return;
  try {
    renderRecordingJob(await recordApi(`/api/jobs/${recordJob.id}/approve`, { method: "POST", body: JSON.stringify({ confirmation: record$("#confirmation").value }) }));
  } catch (error) { recordToast(error.message); }
}

async function executeRecording(physical) {
  if (!recordJob) return;
  const phrase = record$("#confirmation").value;
  if (physical && !window.confirm(`Physical motion will start for validated job ${recordJob.id}. Continue?`)) return;
  try {
    renderRecordingJob(await recordApi(`/api/jobs/${recordJob.id}/execute`, { method: "POST", body: JSON.stringify({ confirmation: phrase, physical }) }));
  } catch (error) { recordToast(error.message); }
}

async function homeMachine() {
  if (!window.confirm("HOME XYZ starts physical motion. Confirm that the plotter is clear and emergency stop is reachable.")) return;
  const phrase = window.prompt("Type HOME ALL to start homing:", "");
  if (phrase === null) return;
  try {
    const result = await recordApi("/api/machine/home", { method: "POST", body: JSON.stringify({ confirmation: phrase }) });
    recordToast(`${result.status}: ${result.command}`);
    window.setTimeout(loadRecordingState, 1000);
  } catch (error) { recordToast(error.message); }
}

async function recordingControl(action) {
  if (!recordJob) return;
  try { renderRecordingJob(await recordApi(`/api/jobs/${recordJob.id}/${action}`, { method: "POST", body: "{}" })); }
  catch (error) { recordToast(error.message); }
}

function stopJobPolling() {
  if (pollHandle) window.clearInterval(pollHandle);
  pollHandle = null;
}

function startJobPolling() {
  if (pollHandle || !recordJob) return;
  pollHandle = window.setInterval(async () => {
    try { renderRecordingJob(await recordApi(`/api/jobs/${recordJob.id}`)); }
    catch (error) { stopJobPolling(); recordToast(error.message); }
  }, 1000);
}

document.addEventListener("DOMContentLoaded", () => {
  record$("#canvas-stream").addEventListener("load", () => setCameraState("canvas", true));
  record$("#canvas-stream").addEventListener("error", () => setCameraState("canvas", false));
  record$("#nozzle-stream").addEventListener("load", () => setCameraState("nozzle", true));
  record$("#nozzle-stream").addEventListener("error", () => setCameraState("nozzle", false));
  record$("#generate-record").addEventListener("click", generateRecordingPlan);
  record$("#home-record").addEventListener("click", homeMachine);
  record$("#approve-record").addEventListener("click", approveRecordingPlan);
  record$("#simulate-record").addEventListener("click", () => executeRecording(false));
  record$("#physical-record").addEventListener("click", () => executeRecording(true));
  record$("#pause-record").addEventListener("click", () => recordingControl("pause"));
  record$("#resume-record").addEventListener("click", () => recordingControl("resume"));
  record$("#cancel-record").addEventListener("click", () => recordingControl("cancel"));
  loadRecordingState();
});
