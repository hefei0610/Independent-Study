const COLORS = { "27997": "#087c72", "27999": "#c66145", "28002": "#4968a6" };
const SHORT_NAMES = { "27997": "RBC", "27999": "TD", "28002": "National Bank" };
const state = { institutions: [], measures: [], periods: [], observations: [], quality: null, coverage: null,
  snapshot: null, request: null, view: "ratio", selectedByView: { ratio: "1000", amount: "1606" } };
const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";

async function getJSON(path, signal) {
  const response = await fetch(path, { headers: { Accept: "application/json" }, signal });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : `Request failed (${response.status})`);
  return data;
}

async function getAllObservations(baseParams, signal) {
  const params = new URLSearchParams(baseParams);
  params.set("limit", "500");
  const collected = [];
  let first = null;
  while (true) {
    params.set("offset", String(collected.length));
    const page = await getJSON(`/api/observations?${params}`, signal);
    if (!first) first = page;
    if (page.snapshot.snapshot_id !== first.snapshot.snapshot_id ||
        page.snapshot.scope_id !== first.snapshot.scope_id || page.total !== first.total) {
      throw new Error("The selected source or scope changed during loading. Refresh the page.");
    }
    collected.push(...page.observations);
    if (collected.length >= page.total) return { ...first, observations: collected, returned: collected.length };
    if (!page.returned) throw new Error("The API returned an incomplete observation page.");
  }
}

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
  $("sourcePill").classList.toggle("error", Boolean(message));
}

function displayRetrieval(value) {
  const match = /^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})/.exec(value || "");
  if (match) return `${match[1]}-${match[2]}-${match[3]} ${match[4]}:${match[5]}:${match[6]} UTC`;
  return value || "Unknown";
}

function scopeDisplayName(scopeId) {
  if (scopeId === "major_capital_v2") return "Expanded eight-measure analysis";
  if (scopeId === "two_ratio_audit_v1") return "Original two-measure audit";
  return "Selected analysis";
}

function selectedBanks() {
  return [...document.querySelectorAll('input[name="bank"]:checked')].map((input) => input.value);
}

function selectedMeasure() {
  return $("measureSelect").value || state.selectedByView[state.view];
}

function activeMeasure() {
  return state.measures.find((item) => item.dpa === selectedMeasure());
}

function periodLabel(period) {
  return period.fiscal_quarter.replace(" - ", " ");
}

function makeSvg(tag, attributes = {}, text = "") {
  const element = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text) element.textContent = text;
  return element;
}

function createFilters() {
  renderMeasureSelect();
  $("measureSelect").addEventListener("change", () => {
    state.selectedByView[state.view] = selectedMeasure();
    alignPeriodToMeasure();
    loadSelection();
  });

  const bankOptions = $("bankOptions");
  state.institutions.forEach((bank) => {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.name = "bank";
    input.value = bank.institution_id;
    input.checked = true;
    input.addEventListener("change", () => {
      if (!selectedBanks().length) input.checked = true;
      loadSelection();
    });
    const swatch = document.createElement("span");
    swatch.className = "swatch";
    swatch.style.setProperty("--bank-color", COLORS[bank.institution_id]);
    label.append(input, swatch, document.createTextNode(SHORT_NAMES[bank.institution_id]));
    bankOptions.append(label);
  });

  for (const name of ["startPeriod", "endPeriod"]) {
    const select = $(name);
    state.periods.forEach((period) => {
      const option = document.createElement("option");
      option.value = period.key;
      option.textContent = periodLabel(period);
      select.append(option);
    });
    select.addEventListener("change", () => {
      if ($("startPeriod").selectedIndex > $("endPeriod").selectedIndex) {
        if (name === "startPeriod") $("endPeriod").value = $("startPeriod").value;
        else $("startPeriod").value = $("endPeriod").value;
      }
      loadSelection();
    });
  }
  $("endPeriod").selectedIndex = state.periods.length - 1;
}

function renderMeasureSelect() {
  const measureSelect = $("measureSelect");
  measureSelect.replaceChildren();
  state.measures.filter((measure) => measure.unit_family === state.view).forEach((measure) => {
    const option = document.createElement("option");
    option.value = measure.dpa;
    option.textContent = measure.display_name;
    measureSelect.append(option);
  });
  measureSelect.value = state.selectedByView[state.view];
}

function alignPeriodToMeasure() {
  const minimum = activeMeasure().start_period;
  if ($("startPeriod").value < minimum) $("startPeriod").value = minimum;
  if ($("endPeriod").value < minimum) $("endPeriod").value = minimum;
}

function visiblePeriods() {
  const firstAvailable = state.periods.findIndex((period) => period.key === activeMeasure().start_period);
  const start = Math.max($("startPeriod").selectedIndex, firstAvailable);
  const end = $("endPeriod").selectedIndex;
  return state.periods.slice(start, end + 1);
}

function drawChart(observations) {
  const svg = $("chart");
  svg.replaceChildren();
  const periods = visiblePeriods();
  const banks = selectedBanks();
  const compact = window.innerWidth < 650 && periods.length <= 6;
  const width = compact ? 480 : 980;
  svg.setAttribute("viewBox", `0 0 ${width} 340`);
  svg.style.minWidth = compact ? "0" : "780px";
  const amountView = activeMeasure().unit_family === "amount";
  const scale = amountView ? 1000000 : 1;
  const numeric = observations.filter((row) => row.value !== null).map((row) => Number(row.value) / scale);
  if (!periods.length || !numeric.length) {
    svg.append(makeSvg("text", { x: width / 2, y: 170, "text-anchor": "middle", class: "empty-label" }, "No numeric observations in this selection"));
    return;
  }
  const left = 56, right = width - 24, top = 24, bottom = 278;
  const low = Math.min(...numeric), high = Math.max(...numeric);
  const padding = Math.max((high - low) * 0.14, amountView ? 1 : 0.5);
  const minY = Math.floor((low - padding) * 2) / 2;
  const maxY = Math.ceil((high + padding) * 2) / 2;
  const x = (index) => left + (periods.length === 1 ? (right - left) / 2 : index * (right - left) / (periods.length - 1));
  const y = (value) => bottom - (value - minY) * (bottom - top) / (maxY - minY);
  for (let index = 0; index <= 4; index++) {
    const value = minY + (maxY - minY) * index / 4;
    const py = y(value);
    svg.append(makeSvg("line", { x1: left, y1: py, x2: right, y2: py, class: "gridline" }));
    svg.append(makeSvg("text", { x: left - 11, y: py + 4, "text-anchor": "end", class: "axis-text" },
      amountView ? `${value.toFixed(1)}bn` : `${value.toFixed(1)}%`));
  }
  periods.forEach((period, index) => {
    const label = `${period.key.slice(5)} '${period.key.slice(2, 4)}`;
    svg.append(makeSvg("text", { x: x(index), y: bottom + 27, "text-anchor": "middle", class: "axis-text" }, label));
  });
  const byKey = new Map(observations.map((row) => [`${row.institution_id}|${row.fiscal_period}`, row]));
  banks.forEach((bankId) => {
    const color = COLORS[bankId];
    let path = "";
    let connected = false;
    const markers = [];
    periods.forEach((period, index) => {
      const row = byKey.get(`${bankId}|${period.key}`);
      if (!row || row.value === null) { connected = false; return; }
      const px = x(index), py = y(Number(row.value) / scale);
      path += `${connected ? " L" : " M"}${px.toFixed(2)} ${py.toFixed(2)}`;
      connected = true;
      const marker = makeSvg("circle", { cx: px, cy: py, r: 4.5, fill: color, class: "point" });
      marker.append(makeSvg("title", {}, `${SHORT_NAMES[bankId]} · ${row.fiscal_quarter} · ${row.raw_value} ${row.unit}`));
      markers.push(marker);
    });
    if (path) svg.append(makeSvg("path", { d: path.trim(), stroke: color, class: "series-line" }));
    markers.forEach((marker) => svg.append(marker));
  });
}

function renderTable(observations) {
  const body = $("tableBody");
  body.replaceChildren();
  $("tableCount").textContent = `${observations.length} records`;
  if (!observations.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.textContent = "No observations match this fiscal selection.";
    row.append(cell);
    body.append(row);
    return;
  }
  observations.forEach((observation) => {
    const row = document.createElement("tr");
    const displayedValue = observation.value_status === "numeric"
      ? observation.raw_value
      : observation.value_status === "invalid"
        ? `Invalid (${observation.raw_value})`
        : "Missing";
    const values = [observation.fiscal_quarter, observation.institution_name,
      displayedValue,
      observation.unit, observation.api_record_id || "CSV"];
    values.forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    body.append(row);
  });
}

function renderCoverage(coverage) {
  const absent = coverage.missing_observations + coverage.missing_or_invalid_values;
  $("coverageSummary").innerHTML = `<strong>${coverage.present} of ${coverage.expected_cells}</strong> selected bank × measure × fiscal-quarter cells present`;
  const gaps = $("gapList");
  gaps.hidden = absent === 0;
  gaps.replaceChildren();
  if (absent) {
    const heading = document.createElement("strong");
    heading.textContent = `${absent} selected coverage gap${absent === 1 ? "" : "s"}`;
    gaps.append(heading);
    coverage.gaps.forEach((gap) => {
      const line = document.createElement("div");
      line.textContent = `${SHORT_NAMES[gap.institution_id] || gap.institution_id} · DPA ${gap.dpa} · ${gap.fiscal_quarter}: ${gap.status.replaceAll("_", " ")}`;
      gaps.append(line);
    });
  }
}

function renderScopeCoverage(matrix) {
  $("matrixCount").textContent = `${matrix.rows.length} measure / bank pairs`;
  $("matrixIntro").textContent = `${matrix.expected_cells} expected fiscal cells, ${matrix.numeric_present} numeric present, `
    + `${matrix.missing_cells} missing within the measure-specific selected ranges below.`;
  const body = $("matrixBody");
  body.replaceChildren();
  matrix.rows.forEach((item) => {
    const row = document.createElement("tr");
    if (item.missing_cells) row.classList.add("has-gap");
    const observed = item.observed_start_period
      ? `${item.observed_start_period} to ${item.observed_end_period}` : "No records";
    const values = [
      `${item.measure_name} (DPA ${item.dpa})`, SHORT_NAMES[item.institution_id] || item.institution_name,
      `${item.selected_start_period} to ${item.selected_end_period}`, observed,
      item.record_count, item.numeric_count, item.expected_cells, item.missing_cells,
    ];
    values.forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    body.append(row);
  });
}

function renderSource() {
  const measure = activeMeasure();
  const source = state.snapshot;
  $("chartTitle").textContent = measure.display_name;
  $("sourceMeasure").textContent = measure.display_name;
  $("unitLabel").textContent = measure.unit_family === "amount"
    ? "Chart: CAD billions | Source: CAD thousands" : `Percent (${measure.unit})`;
  $("sourceLabel").textContent = `Official source label: ${measure.source_label}`;
  $("comparability").textContent = measure.comparability_note;
  $("sourceDpa").textContent = measure.dpa;
  $("sourceUnit").textContent = measure.unit;
  $("retrievedAt").textContent = displayRetrieval(source.retrieved_utc);
  $("snapshotId").textContent = source.snapshot_id;
  $("sourceUrl").href = source.source_url;
  $("sourcePill").textContent = `Snapshot ${source.snapshot_id.slice(0, 8)}`;
  $("globalQuality").textContent = `${scopeDisplayName(source.scope_id)} | Snapshot retrieved ${displayRetrieval(source.retrieved_utc)} | `
    + `${state.quality.present} present, ${state.quality.missing_observations + state.quality.missing_or_invalid_values} missing `
    + `within each measure's selected analysis range through the latest observed fiscal quarter.`;
  $("printSelection").textContent = `${measure.display_name} | ${selectedBanks().map((id) => SHORT_NAMES[id]).join(", ")} | `
    + `Fiscal ${$("startPeriod").value} to ${$("endPeriod").value} | Source unit: ${measure.unit}`;
}

async function loadSelection() {
  if (state.request) state.request.abort();
  const request = new AbortController();
  state.request = request;
  $("exportButton").disabled = true;
  const params = new URLSearchParams();
  selectedBanks().forEach((id) => params.append("institution_id", id));
  params.set("dpa", selectedMeasure());
  params.set("start_period", $("startPeriod").value);
  params.set("end_period", $("endPeriod").value);
  const coverageParams = params.toString();
  try {
    showError("");
    const [records, coverage, quality, matrix] = await Promise.all([
      getAllObservations(params, request.signal),
      getJSON(`/api/coverage?${coverageParams}`, request.signal),
      getJSON("/api/quality", request.signal),
      getJSON("/api/coverage/matrix", request.signal),
    ]);
    if (request.signal.aborted) return;
    if (records.snapshot.snapshot_id !== coverage.snapshot.snapshot_id ||
        records.snapshot.snapshot_id !== quality.snapshot.snapshot_id ||
        records.snapshot.snapshot_id !== matrix.snapshot.snapshot_id ||
        records.snapshot.scope_id !== coverage.snapshot.scope_id ||
        records.snapshot.scope_id !== quality.snapshot.scope_id ||
        records.snapshot.scope_id !== matrix.snapshot.scope_id) {
      throw new Error("The selected source or scope changed during loading. Refresh the page.");
    }
    if (matrix.expected_cells !== quality.expected_cells || matrix.numeric_present !== quality.present ||
        matrix.missing_cells !== quality.missing_observations + quality.missing_or_invalid_values) {
      throw new Error("The modeled coverage summaries disagree. Rebuild the models and refresh the page.");
    }
    state.observations = records.observations;
    state.coverage = coverage;
    state.quality = quality;
    state.snapshot = records.snapshot;
    $("selectionCount").textContent = records.total.toString();
    $("selectionCaption").textContent = records.total === 1 ? "fiscal observation" : "fiscal observations";
    $("exportButton").disabled = !records.observations.length;
    renderSource();
    renderCoverage(coverage);
    renderScopeCoverage(matrix);
    renderLegend();
    drawChart(records.observations);
    renderTable(records.observations);
  } catch (error) {
    if (error.name !== "AbortError") showError(error.message);
  }
}

function renderLegend() {
  const legend = $("legend");
  legend.replaceChildren();
  selectedBanks().forEach((id) => {
    const label = document.createElement("span");
    const swatch = document.createElement("i");
    swatch.style.setProperty("--bank-color", COLORS[id]);
    label.append(swatch, document.createTextNode(SHORT_NAMES[id]));
    legend.append(label);
  });
}

function csvCell(value) {
  const text = value === null || value === undefined ? "" : String(value);
  return `"${text.replaceAll('"', '""')}"`;
}

function exportCSV() {
  const fields = ["institution_id", "institution_name", "fiscal_year", "fiscal_quarter", "fiscal_period",
    "dpa", "measure_label", "raw_value", "value", "value_status", "unit", "unit_family", "source_url",
    "snapshot_id", "retrieved_utc", "api_record_id"];
  const lines = [fields.map(csvCell).join(","), ...state.observations.map((row) => fields.map((field) => csvCell(row[field])).join(","))];
  const blob = new Blob(["\ufeff", lines.join("\r\n"), "\r\n"], { type: "text/csv;charset=utf-8" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `bcar_${selectedMeasure()}_${$("startPeriod").value}_to_${$("endPeriod").value}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

async function initialize() {
  $("exportButton").addEventListener("click", exportCSV);
  window.addEventListener("resize", () => drawChart(state.observations));
  for (const view of ["ratio", "amount"]) {
    $(`${view}View`).addEventListener("click", () => {
      if (state.view === view) return;
      state.view = view;
      $("ratioView").setAttribute("aria-pressed", String(view === "ratio"));
      $("amountView").setAttribute("aria-pressed", String(view === "amount"));
      renderMeasureSelect();
      alignPeriodToMeasure();
      loadSelection();
    });
  }
  try {
    const [banks, measures, periods] = await Promise.all([
      getJSON("/api/institutions"), getJSON("/api/measures"), getJSON("/api/periods"),
    ]);
    state.institutions = banks.institutions;
    state.measures = measures.measures;
    state.periods = periods.periods;
    if (!state.periods.length) throw new Error("No modeled fiscal periods. Run dbt build; see README.md.");
    createFilters();
    await loadSelection();
  } catch (error) {
    showError(error.message);
    $("sourcePill").textContent = "Source unavailable";
    $("tableBody").replaceChildren();
  }
}

initialize();
