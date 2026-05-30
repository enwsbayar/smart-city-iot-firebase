"use strict";

// ─────────────────────────────────────────────────────────────
// Constants
// ─────────────────────────────────────────────────────────────
const LOCATIONS    = ["downtown", "airport", "university", "hospital", "park"];
const SENSOR_TYPES = ["temperature", "humidity", "traffic", "air_quality"];
const MAX_POINTS   = 20;   // rolling window per chart series

const SENSOR_COLORS = {
  temperature: "#f97316",
  humidity:    "#38bdf8",
  traffic:     "#a78bfa",
  air_quality: "#34d399",
};

const LOC_COLORS = [
  "#4f8ef7", "#f97316", "#34d399", "#a78bfa", "#fbbf24",
];

// Max values used to compute the KPI progress bar widths
const SENSOR_MAX = {
  temperature: 45,
  humidity:    100,
  traffic:     200,
  air_quality: 300,
};

// ─────────────────────────────────────────────────────────────
// State
// ─────────────────────────────────────────────────────────────

// live[location][sensor_type] = { value, unit, timestamp, category? }
const live = {};
let latestSnapshotData = null;  // raw Firebase snapshot, used for KPI averages

// history[sensor_type] = { labels: [], datasets: [{ location, data: [] }] }
const history = {};

LOCATIONS.forEach(loc => { live[loc] = {}; });
SENSOR_TYPES.forEach(st => {
  history[st] = {
    labels: [],
    datasets: LOCATIONS.map((loc, i) => ({
      label: loc,
      data: [],
      borderColor: LOC_COLORS[i],
      backgroundColor: LOC_COLORS[i] + "22",
      tension: 0.4,
      pointRadius: 2,
      borderWidth: 2,
    })),
  };
});

// ─────────────────────────────────────────────────────────────
// Firebase initialisation  (window.FIREBASE_CONFIG from firebase-config.js)
// ─────────────────────────────────────────────────────────────
let db;
try {
  firebase.initializeApp(window.FIREBASE_CONFIG);
  db = firebase.database();
} catch (err) {
  console.error("Firebase init failed:", err);
  setConnectionStatus("error", "Firebase config error — see firebase-config.js");
}

// ─────────────────────────────────────────────────────────────
// DOM helpers
// ─────────────────────────────────────────────────────────────
function setConnectionStatus(state, label) {
  const dot   = document.getElementById("conn-dot");
  const lbl   = document.getElementById("conn-label");
  dot.className = `dot dot-${state}`;
  lbl.textContent = label;
}

function updateLastUpdated() {
  document.getElementById("last-update").textContent =
    "Updated " + new Date().toLocaleTimeString();
}

// ─────────────────────────────────────────────────────────────
// Location card DOM
// ─────────────────────────────────────────────────────────────
function buildLocationCards() {
  const grid = document.getElementById("location-grid");
  LOCATIONS.forEach(loc => {
    const card = document.createElement("div");
    card.className = "loc-card";
    card.id = `loc-${loc}`;
    card.innerHTML = `
      <div class="loc-card-header">
        <span class="loc-name">${loc}</span>
        <span class="loc-badge">LIVE</span>
      </div>
      <div class="loc-metrics">
        ${SENSOR_TYPES.map(st => `
        <div class="loc-metric" id="metric-${loc}-${st}">
          <div class="loc-metric-label">${sensorLabel(st)}</div>
          <div>
            <span class="loc-metric-value" id="val-${loc}-${st}">–</span>
            <span class="loc-metric-unit" id="unit-${loc}-${st}"></span>
            <span id="cat-${loc}-${st}"></span>
          </div>
        </div>`).join("")}
      </div>`;
    grid.appendChild(card);
  });
}

function sensorLabel(st) {
  return { temperature: "🌡 Temp", humidity: "💧 Humidity",
           traffic: "🚗 Traffic", air_quality: "🌫 AQI" }[st] || st;
}

// ─────────────────────────────────────────────────────────────
// Charts — one per sensor type
// ─────────────────────────────────────────────────────────────
const charts = {};

function initCharts() {
  Chart.defaults.color = "#64748b";
  Chart.defaults.borderColor = "#2e3350";

  SENSOR_TYPES.forEach(st => {
    const ctx = document.getElementById(`chart-${st}`).getContext("2d");
    charts[st] = new Chart(ctx, {
      type: "line",
      data: history[st],
      options: {
        animation: { duration: 400 },
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: "bottom",
            labels: { boxWidth: 10, padding: 12, font: { size: 11 } },
          },
          tooltip: { mode: "index", intersect: false },
        },
        scales: {
          x: {
            ticks: { maxTicksLimit: 6, font: { size: 10 } },
            grid:  { color: "#2e3350" },
          },
          y: {
            grid: { color: "#2e3350" },
            ticks: { font: { size: 10 } },
          },
        },
      },
    });
  });
}

// ─────────────────────────────────────────────────────────────
// Data update logic
// ─────────────────────────────────────────────────────────────
function onLiveSensorsUpdate(snapshot) {
  const data = snapshot.val();
  if (!data) return;
  latestSnapshotData = data;

  const timeLabel = new Date().toLocaleTimeString("en-GB", { hour12: false });
  let anyChange = false;

  LOCATIONS.forEach(loc => {
    if (!data[loc]) return;
    SENSOR_TYPES.forEach(st => {
      const reading = data[loc][st];
      if (!reading) return;

      live[loc][st] = reading;
      anyChange = true;

      // Update location card
      const valEl  = document.getElementById(`val-${loc}-${st}`);
      const unitEl = document.getElementById(`unit-${loc}-${st}`);
      const catEl  = document.getElementById(`cat-${loc}-${st}`);
      if (valEl) {
        valEl.textContent  = typeof reading.value === "number"
          ? reading.value.toFixed(st === "traffic" ? 0 : 1)
          : reading.value;
        valEl.style.color  = SENSOR_COLORS[st];
      }
      if (unitEl) unitEl.textContent = reading.unit || "";
      if (catEl && reading.category) {
        catEl.innerHTML = `<span class="aqi-pill ${aqiClass(reading.category)}">${reading.category}</span>`;
      }

      // Push to history
      const hist = history[st];
      const dsIdx = LOCATIONS.indexOf(loc);
      if (dsIdx >= 0) {
        if (hist.labels.length === 0 || hist.labels[hist.labels.length - 1] !== timeLabel) {
          hist.labels.push(timeLabel);
          if (hist.labels.length > MAX_POINTS) hist.labels.shift();
          hist.datasets.forEach(ds => {
            ds.data.push(null);
            if (ds.data.length > MAX_POINTS) ds.data.shift();
          });
        }
        const lastIdx = hist.datasets[dsIdx].data.length - 1;
        hist.datasets[dsIdx].data[lastIdx] = reading.value;
      }
    });
  });

  if (!anyChange) return;

  updateKpiCards();
  SENSOR_TYPES.forEach(st => {
    if (charts[st]) charts[st].update("none");
  });
  updateLastUpdated();
}

function updateKpiCards() {
  const data = latestSnapshotData;
  if (!data) return;

  SENSOR_TYPES.forEach(st => {
    const values = LOCATIONS
      .map(loc => Number(data[loc]?.[st]?.value))
      .filter(v => !isNaN(v));

    if (!values.length) return;

    const avg = values.reduce((a, b) => a + b, 0) / values.length;
    const el  = document.getElementById(`avg-${st}`);
    const bar = document.getElementById(`bar-${st}`);
    if (el) el.textContent = avg.toFixed(st === "traffic" ? 0 : 1);
    if (bar) bar.style.width = Math.min(100, (avg / SENSOR_MAX[st]) * 100) + "%";
  });
}

function aqiClass(category) {
  const c = category.toLowerCase();
  if (c.includes("good"))      return "aqi-good";
  if (c.includes("moderate"))  return "aqi-moderate";
  if (c.includes("sensitive")) return "aqi-sensitive";
  if (c.includes("unhealthy")) return "aqi-unhealthy";
  return "aqi-hazardous";
}

// ─────────────────────────────────────────────────────────────
// Bootstrap
// ─────────────────────────────────────────────────────────────
function start() {
  buildLocationCards();
  initCharts();

  if (!db) return;

  setConnectionStatus("connecting", "Connecting to Firebase…");

  const ref = db.ref("live_sensors");

  ref.on("value",
    snapshot => {
      setConnectionStatus("live", "Live");
      onLiveSensorsUpdate(snapshot);
    },
    error => {
      console.error("Firebase read error:", error);
      setConnectionStatus("error", "Firebase error");
    }
  );

  // Refresh KPI averages every 6 s as a fallback
  setInterval(updateKpiCards, 6000);

  // Confirm we're connected
  db.ref(".info/connected").on("value", snap => {
    if (snap.val() === true) {
      setConnectionStatus("live", "Live");
    } else {
      setConnectionStatus("connecting", "Reconnecting…");
    }
  });
}

document.addEventListener("DOMContentLoaded", start);
