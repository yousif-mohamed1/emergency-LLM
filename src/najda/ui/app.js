"use strict";
const $ = id => document.getElementById(id);
let token = "", currentResult = null, busy = false;
const examples = {
  en: "He is not responding when I speak to him. We are at 12 Garden Street.",
  "ar-EG": "في نار في البيت وفي ناس محبوسة جوه. إحنا في شارع النيل رقم ١٢."
};
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function humanize(name) { return name.replaceAll("_", " ").replace(/^./, letter => letter.toUpperCase()); }
function showError(message) { $("error").textContent = message; $("error").hidden = false; }
function edited() {
  $("count").textContent = `${$("report").value.length.toLocaleString()} / 4,000`;
  const stale = currentResult && (currentResult.report !== $("report").value || currentResult.language !== $("language").value);
  $("stale").hidden = !stale;
  $("download").disabled = !currentResult || busy || !!stale;
}
async function checkConnection() {
  $("refresh").disabled = true;
  $("connection").textContent = "Checking local model…";
  try {
    const response = await fetch("/api/status", {signal: AbortSignal.timeout(6000)});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    token = data.token;
    $("connection").textContent = data.message;
    $("connection").dataset.ready = String(data.ready);
    $("threshold").textContent = data.ambulance_threshold === "HIGH" ? "HIGH + CRITICAL" : "CRITICAL";
    $("policy").textContent = `${data.rules_version} · ${data.rules_status}`;
  } catch (error) {
    token = "";
    $("connection").textContent = error.message || "Local server unavailable. Restart NAJDA.";
    $("connection").dataset.ready = "false";
  } finally { $("refresh").disabled = false; }
}
function render(result) {
  currentResult = result;
  $("overall").textContent = result.overall_level;
  $("result-meta").textContent = `${(result.latency_ms / 1000).toFixed(1)}s · ${result.language} · rules ${result.rules_version}`;
  $("services").replaceChildren();
  for (const [name, service] of Object.entries(result.services)) {
    const section = element("article", undefined, "service");
    const header = element("div", undefined, "service-header");
    header.append(element("h3", humanize(name)), element("span", service.level, `level ${service.level}`));
    section.append(header, element("p", service.recommendation));
    const quotes = element("div", undefined, "quotes");
    for (const quote of new Set(Object.values(service.evidence))) {
      const node = element("blockquote", quote); node.dir = "auto"; quotes.append(node);
    }
    if (quotes.childElementCount) section.append(quotes);
    section.append(element("div", service.rules_fired.length ? `Rules: ${service.rules_fired.join(" · ")}` : "No matching rule", "rule-ids"));
    $("services").append(section);
  }
  $("questions").replaceChildren();
  for (const question of result.questions_to_ask.length ? result.questions_to_ask : ["No follow-up questions suggested by the current rules."]) {
    const item = element("li", question); item.dir = "auto"; $("questions").append(item);
  }
  $("review-badge").textContent = result.needs_human_review ? "Review required" : "Advisory only";
  $("review-list").replaceChildren(...result.review_reasons.map(reason => element("li", reason)));
  $("notes").replaceChildren(...result.notes.map(note => element("p", note)));
  const notes = result.understanding || [];
  $("note-count").textContent = `(${notes.length})`;
  $("understanding").replaceChildren();
  for (const note of notes) {
    const row = element("div", undefined, "observation");
    const head = element("div", undefined, "observation-header");
    const quote = element("span", note.quote); quote.dir = "auto";
    head.append(quote, element("span", note.status.replaceAll("_", " ").toUpperCase(), "value"));
    row.append(head, element("p", `${note.meaning} (about ${note.about})`, "muted"));
    $("understanding").append(row);
  }
  if (!notes.length) $("understanding").append(element("p", "The understanding step returned no notes; flags come from the flag step only.", "muted"));
  $("flags").replaceChildren();
  const entries = Object.entries(result.flags);
  $("flag-count").textContent = `(${entries.length})`;
  for (const [name, flag] of entries) {
    const row = element("div", undefined, "observation");
    const head = element("div", undefined, "observation-header");
    head.append(element("span", humanize(name)), element("span", flag.value.toUpperCase(), "value"));
    const quote = element("blockquote", flag.evidence); quote.dir = "auto";
    row.append(head, quote); $("flags").append(row);
  }
  if (!entries.length) $("flags").append(element("p", "No supported observations were extracted.", "muted"));
  $("cleanup").textContent = result.cleared_flags.length ? `Cleared to unknown: ${result.cleared_flags.map(humanize).join(", ")}.` : "No flags were cleared during cleanup.";
  $("source-report").textContent = result.report;
  $("results").hidden = false;
  $("empty").hidden = true;
  edited();
}
function setBusy(value) {
  busy = value;
  for (const id of ["analyze", "clear", "report", "language", "example-en", "example-ar"]) $(id).disabled = value;
  $("activity").hidden = !value;
  $("report-form").setAttribute("aria-busy", String(value));
  $("download").disabled = value || !currentResult;
  $("analyze").textContent = value ? "Analyzing locally…" : "Analyze report ↗";
}
$("report-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  const report = $("report").value, language = $("language").value;
  if (!report.trim()) { showError("Enter the caller’s report first."); $("report").focus(); return; }
  $("error").hidden = true;
  currentResult = null;
  $("results").hidden = true;
  $("empty").hidden = true;
  setBusy(true);
  const start = Date.now();
  const timer = setInterval(() => { $("elapsed").textContent = `Analyzing locally · ${Math.floor((Date.now() - start) / 1000)}s elapsed. Checking facts, quotes and rules…`; }, 1000);
  try {
    if (!token) await checkConnection();
    if (!token) throw new Error("Cannot reach the local server. Restart NAJDA and check the connection.");
    // Fetch resolves on HTTP errors too; check response.ok before rendering.
    // https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch
    const response = await fetch("/api/analyze", {method: "POST", headers: {"Content-Type": "application/json", "X-Najda-Token": token}, body: JSON.stringify({report, language}), signal: AbortSignal.timeout(260000)});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Analysis did not complete.");
    render(data);
  } catch (error) {
    const message = error.name === "TimeoutError" ? "Analysis timed out. The model may still be finishing; wait before retrying. No recommendation is available." : error.message;
    showError(message || "Cannot reach NAJDA. Check that the local server is still running.");
    $("empty").hidden = false;
  } finally {
    clearInterval(timer); setBusy(false); edited();
    $("elapsed").textContent = "Extracting facts locally, then checking quotes and applying rules…";
    if (currentResult) { $("output-title").tabIndex = -1; $("output-title").focus({preventScroll: true}); }
  }
});
$("report").addEventListener("input", edited);
$("language").addEventListener("change", edited);
$("refresh").addEventListener("click", checkConnection);
for (const [id, lang] of [["example-en", "en"], ["example-ar", "ar-EG"]]) {
  $(id).addEventListener("click", () => { $("report").value = examples[lang]; $("language").value = lang; edited(); $("report").focus(); });
}
$("clear").addEventListener("click", () => {
  currentResult = null; $("report").value = ""; $("results").hidden = true;
  $("empty").hidden = false; $("error").hidden = true; edited(); $("report").focus();
});
$("download").addEventListener("click", () => {
  if (!currentResult || $("download").disabled) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(currentResult, null, 2)], {type: "application/json;charset=utf-8"}));
  const link = element("a"); link.href = url; link.download = `najda-${currentResult.incident_id}.json`;
  document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
});
checkConnection();
