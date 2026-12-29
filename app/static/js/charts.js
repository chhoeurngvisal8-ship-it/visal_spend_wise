// Draws the charts on the dashboard and analytics pages from data in the page.
(function () {
  "use strict";
  const data = JSON.parse(document.getElementById("chart-data").textContent);
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const money = (value) => {
    const riel = data.currency === "KHR";
    const text = Math.abs(value).toLocaleString("en-US", {
      minimumFractionDigits: riel ? 0 : 2,
      maximumFractionDigits: riel ? 0 : 2,
    });
    return riel ? text + " ៛" : "$" + text;
  };
  const short = (value) => {
    const text = value.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 1 });
    return data.currency === "KHR" ? text + " ៛" : "$" + text;
  };

  let charts = [];

  function tooltip() {
    return {
      backgroundColor: css("--tip-bg"),
      titleColor: css("--text"),
      bodyColor: css("--text"),
      borderColor: css("--line"),
      borderWidth: 1,
      padding: 12,
      boxPadding: 6,
      callbacks: {
        label: (item) => {
          const value = typeof item.parsed === "number" ? item.parsed : item.parsed.y;
          const name = item.dataset.label || item.label;
          return " " + name + ": " + money(value);
        },
      },
    };
  }

  function columns(series, datasets, legend) {
    const compact = window.innerWidth < 576;
    return {
      type: "bar",
      data: {
        // "Dec 2026" becomes two short lines on narrow screens.
        labels: series.labels.map((l) => (compact || series.labels.length > 6 ? l.split(" ") : l)),
        datasets: datasets.map((d) => ({
          borderRadius: 4,
          maxBarThickness: 44,
          categoryPercentage: 0.7,
          barPercentage: 0.92,
          ...d,
        })),
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            display: legend,
            align: "start",
            labels: { color: css("--muted"), boxWidth: 10, boxHeight: 10, useBorderRadius: true, borderRadius: 3 },
          },
          tooltip: tooltip(),
        },
        scales: {
          x: { grid: { display: false }, border: { color: css("--line") }, ticks: { color: css("--muted"), maxRotation: 0 } },
          y: {
            beginAtZero: true,
            grid: { color: css("--grid") },
            border: { display: false },
            ticks: { color: css("--muted"), maxTicksLimit: 5, callback: short },
          },
        },
      },
    };
  }

  const builders = {
    spending: () =>
      columns(data.spending, [{ label: "Spent", data: data.spending.values, backgroundColor: css("--blue") }], false),
    trend: () =>
      columns(data.trend, [{ label: "Spent", data: data.trend.values, backgroundColor: css("--blue") }], false),
    comparison: () =>
      columns(
        data.income,
        [
          { label: "Income", data: data.income.values, backgroundColor: css("--income-fill") },
          { label: "Expenses", data: data.expenses.values, backgroundColor: css("--expense-fill") },
        ],
        true
      ),
    categories: () => ({
      type: "doughnut",
      data: {
        labels: data.categories.labels,
        datasets: [
          {
            data: data.categories.values,
            backgroundColor: data.categories.slots.map((slot) => css("--cat-" + slot)),
            borderColor: css("--card"),
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "66%",
        plugins: { legend: { display: false }, tooltip: tooltip() },
      },
    }),
  };

  function draw() {
    charts.forEach((chart) => chart.destroy());
    Chart.defaults.font.family = css("--font");
    Chart.defaults.font.size = 12;
    Chart.defaults.animation = matchMedia("(prefers-reduced-motion: reduce)").matches ? false : { duration: 350 };
    charts = [...document.querySelectorAll("canvas[data-chart]")].map(
      (canvas) => new Chart(canvas, builders[canvas.dataset.chart]())
    );
  }

  document.fonts.ready.then(draw);
  document.addEventListener("themechange", draw);
})();
