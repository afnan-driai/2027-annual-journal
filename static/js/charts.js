const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function renderTrackerChart(canvas, tracker) {
  if (!canvas || typeof Chart === "undefined") return;
  if (canvas._chartInstance) {
    canvas._chartInstance.destroy();
  }

  const options = tracker.options || [];
  const entries = tracker.entries || {};
  const countsByOpt = Object.fromEntries(options.map((o) => [o.id, 0]));

  Object.values(entries).forEach((optId) => {
    if (countsByOpt[optId] !== undefined) countsByOpt[optId] += 1;
  });

  const labels = options.map((o) => o.label);
  const colors = options.map((o) => o.color_hex);
  const values = options.map((o) => countsByOpt[o.id]);

  const baseOptions = {
    responsive: true,
    maintainAspectRatio: false,
  };

  let config;
  const type = tracker.chart_type;

  if (type === "bar") {
    config = {
      type: "bar",
      data: { labels, datasets: [{ label: tracker.name, data: values, backgroundColor: colors }] },
      options: { ...baseOptions, indexAxis: "y", plugins: { legend: { display: false } } },
    };
  } else if (type === "radar") {
    const maxVal = Math.max(1, ...values);
    config = {
      type: "radar",
      data: {
        labels,
        datasets: [{
          label: tracker.name,
          data: values,
          backgroundColor: `${colors[0] || "#4B7BEC"}33`,
          borderColor: colors[0] || "#4B7BEC",
          borderWidth: 2,
        }],
      },
      options: {
        ...baseOptions,
        scales: { r: { beginAtZero: true, suggestedMax: maxVal } },
      },
    };
  } else if (type === "area" || type === "line") {
    const datasets = options.map((opt) => {
      const monthly = Array(12).fill(0);
      Object.entries(entries).forEach(([dateStr, optId]) => {
        if (optId === opt.id) {
          const monthIdx = Number(dateStr.split("-")[1]) - 1;
          if (monthIdx >= 0 && monthIdx < 12) monthly[monthIdx] += 1;
        }
      });
      return {
        label: opt.label,
        data: monthly,
        borderColor: opt.color_hex,
        backgroundColor: type === "area" ? `${opt.color_hex}55` : opt.color_hex,
        fill: type === "area",
        tension: 0.35,
      };
    });
    config = { type: "line", data: { labels: MONTHS, datasets }, options: baseOptions };
  } else {
    config = {
      type: "pie",
      data: { labels, datasets: [{ data: values, backgroundColor: colors }] },
      options: baseOptions,
    };
  }

  canvas._chartInstance = new Chart(canvas, config);
}