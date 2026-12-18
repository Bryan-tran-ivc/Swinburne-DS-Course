/**
 * Purpose: Chart F — pedestrian share of each age group’s road-injury admissions, 2021 (RQ7).
 * Interaction: hover shows the share and the number of pedestrian admissions.
 * Generative AI: Claude (Cursor) drafted this file from the Stand-up 2 Design Book.
 */

import { COLOURS, AGE_ORDER, MIN_BAR_PX, formatPct, formatNumber } from "../constants.js";
import { bindMark } from "../tooltip.js";
import { createFrame, fillTable, wireTable } from "./layout.js";

export function drawChartF(container, data, tooltip) {
  const { g, size } = createFrame(
    container,
    "Bar chart of the pedestrian share of each age group’s road-injury admissions in 2021"
  );
  const xAxisG = g.append("g").attr("class", "axis x-axis");
  const yAxisG = g.append("g").attr("class", "axis y-axis");
  const refG = g.append("g");
  const barsG = g.append("g");
  const labelsG = g.append("g");

  const tableBtn = document.querySelector('[data-table="f"]');
  const tableWrap = document.querySelector("#table-f");
  wireTable(tableBtn, tableWrap);
  fillTable(
    tableWrap.querySelector("table"),
    ["Age group", "Pedestrian admissions", "Share of that age group’s road injuries (%)"],
    data.age.map((d) => [d.age, formatNumber(d.admissions), d.shareOfAgeRoadInjuries.toFixed(1)])
  );

  function render() {
    const { innerWidth, innerHeight } = size(300);
    const x = d3.scaleBand().domain(AGE_ORDER).range([0, innerWidth]).padding(0.28);
    const y = d3.scaleLinear().domain([0, 20]).range([innerHeight, 0]);
    const ref = data.allAges.shareOfAgeRoadInjuries;

    xAxisG.attr("transform", `translate(0,${innerHeight})`).call(d3.axisBottom(x));
    yAxisG.call(d3.axisLeft(y).ticks(5).tickFormat((d) => `${d}%`));
    yAxisG.selectAll(".tick line").attr("x2", innerWidth).attr("stroke", "#eee");

    const bars = barsG
      .selectAll("rect")
      .data(data.age, (d) => d.age)
      .join("rect")
      .attr("x", (d) => x(d.age))
      .attr("y", (d) => y(d.shareOfAgeRoadInjuries))
      .attr("width", Math.max(MIN_BAR_PX, x.bandwidth()))
      .attr("height", (d) => innerHeight - y(d.shareOfAgeRoadInjuries))
      .attr("fill", COLOURS.admissions);

    bindMark(bars, tooltip, (d) => {
      return `<strong>Age ${d.age}</strong><br>${formatPct(d.shareOfAgeRoadInjuries)} of this age group’s road-injury admissions were pedestrians<br>${formatNumber(d.admissions)} pedestrian admissions`;
    });

    labelsG
      .selectAll("text")
      .data(data.age)
      .join("text")
      .attr("class", "bar-value")
      .attr("x", (d) => x(d.age) + x.bandwidth() / 2)
      .attr("y", (d) => y(d.shareOfAgeRoadInjuries) - 6)
      .attr("text-anchor", "middle")
      .text((d) => formatPct(d.shareOfAgeRoadInjuries, 1));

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
      .text(`All ages ${formatPct(ref)}`);
  }

  render();
  return render;
}
