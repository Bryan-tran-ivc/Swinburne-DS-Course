/**
 * Purpose: Chart B — paired bars of case share and bed-day share by age (bridge).
 * Interaction: hover keeps one age pair at full colour and fades the rest.
 * Generative AI: Claude (Cursor) drafted this file from the Stand-up 2 Design Book.
 */

import { COLOURS, AGE_ORDER, MIN_BAR_PX, formatPct, formatNumber } from "../constants.js";
import { bindMark } from "../tooltip.js";
import { createFrame, fillTable, wireTable } from "./layout.js";

export function drawChartB(container, data, tooltip) {
  const { g, size } = createFrame(
    container,
    "Paired bars of pedestrian case share and bed-day share by age group in 2021"
  );
  const xAxisG = g.append("g").attr("class", "axis x-axis");
  const yAxisG = g.append("g").attr("class", "axis y-axis");
  const barsG = g.append("g");
  const labelsG = g.append("g");
  const noteG = g.append("g");

  d3.select(container.parentElement).select(".chart-legend").html(`
    <span class="swatch swatch-admissions"></span> Share of pedestrian cases
    <span class="swatch swatch-beddays"></span> Share of pedestrian bed days
  `);

  const tableBtn = document.querySelector('[data-table="b"]');
  const tableWrap = document.querySelector("#table-b");
  wireTable(tableBtn, tableWrap);
  fillTable(
    tableWrap.querySelector("table"),
    ["Age group", "Admissions", "Share of cases (%)", "Bed days", "Share of bed days (%)"],
    data.age.map((d) => [
      d.age,
      formatNumber(d.admissions),
      d.caseShare.toFixed(1),
      formatNumber(d.bedDays),
      d.bedDayShare.toFixed(1)
    ])
  );

  const under40 = data.age.filter((d) => ["0-7", "8-16", "17-25", "26-39"].includes(d.age));
  const under40Cases = d3.sum(under40, (d) => d.caseShare);
  const under40Beds = d3.sum(under40, (d) => d.bedDayShare);

  function render() {
    const { innerWidth, innerHeight } = size(300);
    const x0 = d3.scaleBand().domain(AGE_ORDER).range([0, innerWidth]).padding(0.22);
    const x1 = d3.scaleBand().domain(["caseShare", "bedDayShare"]).range([0, x0.bandwidth()]).padding(0.12);
    const y = d3.scaleLinear().domain([0, 30]).range([innerHeight, 0]);

    xAxisG.attr("transform", `translate(0,${innerHeight})`).call(d3.axisBottom(x0));
    yAxisG.call(d3.axisLeft(y).ticks(5).tickFormat((d) => `${d}%`));
    yAxisG.selectAll(".tick line").attr("x2", innerWidth).attr("stroke", "#eee");

    const flat = data.age.flatMap((d) => [
      { age: d.age, key: "caseShare", value: d.caseShare, colour: COLOURS.admissions, admissions: d.admissions, bedDays: d.bedDays, other: d.bedDayShare },
      { age: d.age, key: "bedDayShare", value: d.bedDayShare, colour: COLOURS.bedDays, admissions: d.admissions, bedDays: d.bedDays, other: d.caseShare }
    ]);

    const bars = barsG
      .selectAll("rect")
      .data(flat, (d) => d.age + d.key)
      .join("rect")
      .attr("x", (d) => x0(d.age) + x1(d.key))
      .attr("y", (d) => y(d.value))
      .attr("width", Math.max(MIN_BAR_PX, x1.bandwidth()))
      .attr("height", (d) => innerHeight - y(d.value))
      .attr("fill", (d) => d.colour)
      .attr("data-age", (d) => d.age);

    bindMark(bars, tooltip, (d) => {
      return `<strong>Age ${d.age}</strong><br>Share of cases: ${formatPct(d.key === "caseShare" ? d.value : d.other)}<br>Share of bed days: ${formatPct(d.key === "bedDayShare" ? d.value : d.other)}<br>${formatNumber(d.admissions)} admissions · ${formatNumber(d.bedDays)} bed days`;
    });

    bars
      .on("pointerenter.fade", (_, d) => fade(d.age))
      .on("pointerleave.fade", () => fade(null))
      .on("focus.fade", (_, d) => fade(d.age))
      .on("blur.fade", () => fade(null));

    function fade(age) {
      bars.attr("opacity", (d) => (age && d.age !== age ? 0.25 : 1));
    }

    labelsG
      .selectAll("text")
      .data(flat.filter((d) => d.value > 8))
      .join("text")
      .attr("class", "bar-value")
      .attr("x", (d) => x0(d.age) + x1(d.key) + x1.bandwidth() / 2)
      .attr("y", (d) => y(d.value) - 4)
      .attr("text-anchor", "middle")
      .text((d) => formatPct(d.value, 0));

    noteG
      .selectAll("text")
      .data([0])
      .join("text")
      .attr("class", "annotation")
      .attr("x", innerWidth)
      .attr("y", 8)
      .attr("text-anchor", "end")
      .text(`Under 40: ${under40Cases.toFixed(0)}% of cases, ${under40Beds.toFixed(0)}% of bed days`);
  }

  render();
  return render;
}
