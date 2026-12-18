/**
 * Purpose: Chart C — pedestrian rates per 100,000 by age, 2021 (RQ4).
 * Interaction: toggle switches admissions per 100,000 and bed days per 100,000.
 * Generative AI: Claude (Cursor) drafted this file from the Stand-up 2 Design Book.
 */

import { COLOURS, AGE_ORDER, MIN_BAR_PX, duration, formatRate, formatNumber } from "../constants.js";
import { bindMark } from "../tooltip.js";
import { createFrame, fillTable, wireTable } from "./layout.js";

export function drawChartC(container, data, tooltip) {
  const { g, size } = createFrame(
    container,
    "Bar chart of pedestrian hospital rates per 100,000 people by age group in 2021"
  );
  const xAxisG = g.append("g").attr("class", "axis x-axis");
  const yAxisG = g.append("g").attr("class", "axis y-axis");
  const refG = g.append("g");
  const barsG = g.append("g");
  const labelsG = g.append("g");
  const noteG = g.append("g");

  const tableBtn = document.querySelector('[data-table="c"]');
  const tableWrap = document.querySelector("#table-c");
  wireTable(tableBtn, tableWrap);
  fillTable(
    tableWrap.querySelector("table"),
    ["Age group", "Admissions per 100,000", "Bed days per 100,000", "Admissions", "Population"],
    data.age.map((d) => [
      d.age,
      d.admissionRate.toFixed(1),
      d.bedDayRate.toFixed(1),
      formatNumber(d.admissions),
      formatNumber(d.population)
    ])
  );

  let measure = "bedDayRate";
  const buttons = document.querySelectorAll("[data-chart-c]");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      measure = btn.dataset.chartC;
      buttons.forEach((b) => {
        b.classList.toggle("is-active", b === btn);
        b.setAttribute("aria-pressed", String(b === btn));
      });
      render();
    });
  });

  function render() {
    const { innerWidth, innerHeight } = size(300);
    const isBeds = measure === "bedDayRate";
    const colour = isBeds ? COLOURS.bedDays : COLOURS.admissions;
    const ref = isBeds ? data.allAges.bedDayRate : data.allAges.admissionRate;
    const ymax = isBeds ? 280 : 18;
    const x = d3.scaleBand().domain(AGE_ORDER).range([0, innerWidth]).padding(0.28);
    const y = d3.scaleLinear().domain([0, ymax]).range([innerHeight, 0]);

    xAxisG.attr("transform", `translate(0,${innerHeight})`).call(d3.axisBottom(x));
    yAxisG.call(d3.axisLeft(y).ticks(5));
    yAxisG.selectAll(".tick line").attr("x2", innerWidth).attr("stroke", "#eee");

    const bars = barsG
      .selectAll("rect")
      .data(data.age, (d) => d.age)
      .join("rect")
      .attr("x", (d) => x(d.age))
      .attr("width", Math.max(MIN_BAR_PX, x.bandwidth()));

    bars
      .transition()
      .duration(duration())
      .attr("y", (d) => y(d[measure]))
      .attr("height", (d) => innerHeight - y(d[measure]))
      .attr("fill", colour);

    bindMark(bars, tooltip, (d) => {
      const label = isBeds ? "Bed days per 100,000" : "Admissions per 100,000";
      return `<strong>Age ${d.age}</strong><br>${label}: ${formatRate(d[measure])}<br>${formatNumber(d.admissions)} admissions from ${formatNumber(d.population)} people`;
    });

    labelsG
      .selectAll("text")
      .data(data.age, (d) => d.age)
      .join("text")
      .attr("class", "bar-value")
      .attr("x", (d) => x(d.age) + x.bandwidth() / 2)
      .attr("text-anchor", "middle")
      .transition()
      .duration(duration())
      .attr("y", (d) => y(d[measure]) - 6)
      .text((d) => formatRate(d[measure]));

    refG
      .selectAll("line")
      .data([ref])
      .join("line")
      .attr("class", "ref-line")
      .attr("x1", 0)
      .attr("x2", innerWidth)
      .attr("y1", y(ref))
      .attr("y2", y(ref))
      .attr("stroke", COLOURS.comparison)
      .attr("stroke-dasharray", "5 4");

    refG
      .selectAll("text")
      .data([ref])
      .join("text")
      .attr("class", "ref-label")
      .attr("x", innerWidth)
      .attr("y", y(ref) - 6)
      .attr("text-anchor", "end")
      .attr("fill", COLOURS.comparison)
      .text(`All ages ${formatRate(ref)}`);

    const peak = data.age.find((d) => d.age === "75+");
    const ratio = peak.bedDayRate / data.allAges.bedDayRate;
    noteG
      .selectAll("text")
      .data(isBeds ? [0] : [])
      .join("text")
      .attr("class", "annotation")
      .attr("x", x("75+") + x.bandwidth() / 2)
      .attr("y", y(peak.bedDayRate) - 22)
      .attr("text-anchor", "middle")
      .text(`${ratio.toFixed(1)} times the average`);
  }

  render();
  return render;
}
