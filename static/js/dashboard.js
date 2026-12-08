const COLOURS = { green: "#1e6b45", blue: "#1d5c96", risk: ["#3d8b5f", "#d6a500", "#e07a1f", "#b3261e"] };

function drawChart(id, type, data, colour, options = {}) {
  const canvas = document.getElementById(id);
  const hasData = data.values.some((value) => value !== null && value > 0) ||
    (id === "complianceChart" && data.values.some((value) => value !== null));
  if (!hasData) {
    canvas.parentElement.innerHTML = '<p class="empty">No data yet.</p>';
    return;
  }
  new Chart(canvas, {
    type,
    data: { labels: data.labels, datasets: [{ data: data.values, backgroundColor: colour, borderColor: colour }] },
    options: {
      maintainAspectRatio: false,
      animation: false,
      plugins: { legend: { display: type === "doughnut", position: "right" } },
      scales: type === "doughnut" ? {} : { y: { beginAtZero: true, ticks: { precision: 0 } } },
      ...options,
    },
  });
}

fetch("/api/charts")
  .then((response) => response.json())
  .then((charts) => {
    drawChart("riskChart", "doughnut", charts.risk, COLOURS.risk);
    drawChart("trendChart", "line", charts.trend, COLOURS.blue);
    drawChart("typeChart", "bar", charts.types, COLOURS.blue);
    drawChart("complianceChart", "bar", charts.compliance, COLOURS.green,
      { scales: { y: { min: 0, max: 100 } } });
  });
