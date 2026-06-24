const maxPoints = 240;
const labels = [];
const values = [];
const samples = [];

let paused = false;

function fmtTime(tsSeconds) {
  const d = new Date(tsSeconds * 1000);
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function nowLabel() {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function pillColor(quality) {
  if (quality === "clear") return "var(--good)";
  if (quality === "moderate") return "var(--mid)";
  if (quality === "dirty") return "var(--bad)";
  return "rgba(255,255,255,0.35)";
}

function setConnection(state, label) {
  const dot = document.getElementById("conn-dot");
  const lab = document.getElementById("conn-label");
  lab.textContent = label;
  if (state === "ok") dot.style.background = "var(--good)";
  else if (state === "warn") dot.style.background = "var(--mid)";
  else if (state === "err") dot.style.background = "var(--bad)";
  else dot.style.background = "rgba(255,255,255,0.35)";
}

const ctx = document.getElementById("chart").getContext("2d");
const chart = new Chart(ctx, {
  type: "line",
  data: {
    labels,
    datasets: [
      {
        label: "Rate (Hz)",
        data: values,
        borderColor: "rgba(0, 122, 204, 0.95)",
        backgroundColor: "rgba(0, 122, 204, 0.18)",
        tension: 0.25,
        fill: true,
        pointRadius: 0,
        borderWidth: 2,
      },
    ],
  },
  options: {
    responsive: true,
    animation: false,
    scales: {
      x: { ticks: { color: "rgba(212,212,212,0.65)" }, grid: { color: "rgba(255,255,255,0.06)" } },
      y: { ticks: { color: "rgba(212,212,212,0.65)" }, grid: { color: "rgba(255,255,255,0.06)" } },
    },
    plugins: {
      legend: { labels: { color: "rgba(212,212,212,0.78)" } },
      tooltip: { enabled: true },
    },
  },
});

function updateUI(sample) {
  document.getElementById("rate").textContent = sample.rate_hz.toFixed(3);
  document.getElementById("count").textContent = String(sample.count);
  document.getElementById("window").textContent = String(sample.window_ms);
  document.getElementById("updated").textContent = fmtTime(sample.ts);

  const pill = document.getElementById("quality-pill");
  pill.textContent = sample.quality;
  const c = pillColor(sample.quality);
  pill.style.borderColor = c;
  pill.style.boxShadow = `0 0 0 1px ${c} inset`;

  document.getElementById("samples").textContent = String(samples.length);
  document.getElementById("last-rate").textContent = sample.rate_hz.toFixed(3);
}

function pushPoint(rate) {
  labels.push(nowLabel());
  values.push(rate);
  if (labels.length > maxPoints) {
    labels.shift();
    values.shift();
  }
  chart.update("none");
}

function updateStats() {
  const n = 60;
  const tail = samples.slice(-n);
  if (tail.length === 0) return;
  let min = Infinity;
  let max = -Infinity;
  let sum = 0;
  for (const s of tail) {
    min = Math.min(min, s.rate_hz);
    max = Math.max(max, s.rate_hz);
    sum += s.rate_hz;
  }
  document.getElementById("stat-min").textContent = min.toFixed(3);
  document.getElementById("stat-avg").textContent = (sum / tail.length).toFixed(3);
  document.getElementById("stat-max").textContent = max.toFixed(3);
}

function addRow(sample) {
  const rows = document.getElementById("rows");
  const tr = document.createElement("tr");
  tr.className = `row-${sample.quality}`;
  tr.innerHTML = `
    <td>${fmtTime(sample.ts)}</td>
    <td>${sample.rate_hz.toFixed(3)}</td>
    <td>${sample.count}</td>
    <td>${sample.window_ms}</td>
    <td>${sample.quality}</td>
  `;
  rows.prepend(tr);
  while (rows.children.length > 25) rows.removeChild(rows.lastChild);
}

function toCsv() {
  const header = ["ts_iso", "rate_hz", "count", "window_ms", "quality"];
  const lines = [header.join(",")];
  for (const s of samples) {
    const iso = new Date(s.ts * 1000).toISOString();
    lines.push([iso, s.rate_hz, s.count, s.window_ms, s.quality].join(","));
  }
  return lines.join("\n");
}

function download(filename, text) {
  const blob = new Blob([text], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

document.getElementById("btn-pause").addEventListener("click", () => {
  paused = !paused;
  document.getElementById("btn-pause").textContent = paused ? "Resume" : "Pause";
  document.getElementById("mode").textContent = paused ? "paused" : "live";
  setConnection(paused ? "warn" : "ok", paused ? "paused" : "connected");
});

document.getElementById("btn-clear").addEventListener("click", () => {
  labels.length = 0;
  values.length = 0;
  samples.length = 0;
  document.getElementById("rows").innerHTML = "";
  chart.update("none");
  document.getElementById("samples").textContent = "0";
  document.getElementById("last-rate").textContent = "—";
  document.getElementById("stat-min").textContent = "—";
  document.getElementById("stat-avg").textContent = "—";
  document.getElementById("stat-max").textContent = "—";
});

document.getElementById("btn-export").addEventListener("click", () => {
  const csv = toCsv();
  const stamp = new Date().toISOString().replaceAll(":", "-").slice(0, 19);
  download(`turbidity_${stamp}.csv`, csv);
});

async function loadThresholds() {
  try {
    const res = await fetch("/api/thresholds", { cache: "no-store" });
    if (!res.ok) return;
    const t = await res.json();
    document.getElementById("th-clear").textContent = Number(t.clear_max_hz).toFixed(3);
    document.getElementById("th-mod").textContent = Number(t.moderate_max_hz).toFixed(3);
  } catch {}
}

function startEvents() {
  setConnection("idle", "connecting");
  const es = new EventSource("/events");
  es.onopen = () => {
    if (!paused) setConnection("ok", "connected");
  };
  es.onmessage = (ev) => {
    if (paused) return;
    const sample = JSON.parse(ev.data);
    samples.push(sample);
    updateUI(sample);
    pushPoint(sample.rate_hz);
    updateStats();
    addRow(sample);
  };
  es.onerror = () => {
    if (!paused) setConnection("err", "disconnected");
  };
}

setConnection("idle", "connecting");
loadThresholds();
startEvents();
