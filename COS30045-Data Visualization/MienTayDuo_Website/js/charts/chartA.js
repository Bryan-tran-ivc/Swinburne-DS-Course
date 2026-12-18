/**
 * Purpose: Chart A — pedestrian admission share vs bed-day share, 2011–2021 (RQ1, RQ3).
 * Interaction: checkbox adds bed-day share without deaths; hover explains series breaks.
 * Generative AI: Claude (Cursor) drafted this file from the Stand-up 2 Design Book.
 */

import { COLOURS, SERIES_BREAKS, formatPct, formatNumber } from "../constants.js";
import { bindMark } from "../tooltip.js";
import { createFrame, fillTable, wireTable } from "./layout.js";

export function drawChartA(container, data, tooltip) {
  const { svg, g, size } = createFrame(
    container,
    "Line chart of pedestrian share of admissions and bed days from 2011 to 2021"
  );
  const xAxisG = g.append("g").attr("class", "axis x-axis");
  const yAxisG = g.append("g").attr("class", "axis y-axis");
  const breaksG = g.append("g").attr("class", "breaks");
  const linesG = g.append("g");
  const dotsG = g.append("g");
  const labelsG = g.append("g");
  const legend = d3.select(container.parentElement).select(".chart-legend");

  legend.html(`
    <span class="swatch swatch-admissions"></span> Share of admissions
    <span class="swatch swatch-beddays"></span> Share of bed days
    <span class="swatch swatch-dashed"></span> Bed-day share without deaths
  `);

  const checkbox = document.querySelector("#chart-a-deaths");
  const tableBtn = document.querySelector('[data-table="a"]');
  const tableWrap = document.querySelector("#table-a");
  const table = tableWrap.querySelector("table");
  wireTable(tableBtn, tableWrap);

  fillTable(
    table,
    ["Year", "Admission share (%)", "Bed-day share (%)", "Without died bed days (%)"],
    data.years.map((d) => [
      d.year,
      d.admissionShare.toFixed(2),
      d.bedDayShare.toFixed(2),
      d.bedDayShareExclDied == null ? "Not available" : d.bedDayShareExclDied.toFixed(2)
    ])
  );

  let showAdjusted = false;

  function render() {
    const { innerWidth, innerHeight } = size(320);
    const x = d3.scaleLinear().domain([2011, 2021]).range([0, innerWidth]);
    const y = d3.scaleLinear().domain([0, 16]).range([innerHeight, 0]);

    xAxisG.attr("transform", `translate(0,${innerHeight})`).call(
      d3.axisBottom(x).tickValues(d3.range(2011, 2022)).tickFormat(d3.format("d"))
    );
    yAxisG.call(d3.axisLeft(y).ticks(5).tickFormat((d) => `${d}%`));
    yAxisG.selectAll(".tick line").attr("x2", innerWidth).attr("stroke", "#eee");

    const line = (key) =>
      d3
        .line()
        .defined((d) => d[key] != null)
        .x((d) => x(d.year))
        .y((d) => y(d[key]));

    const series = [
      { key: "admissionShare", colour: COLOURS.admissions, cls: "admissions" },
      { key: "bedDayShare", colour: COLOURS.bedDays, cls: "beddays" }
    ];
    if (showAdjusted) {
      series.push({ key: "bedDayShareExclDied", colour: COLOURS.bedDays, cls: "adjusted", dashed: true });
    }

    breaksG
      .selectAll("line")
      .data(SERIES_BREAKS)
      .join("line")
      .attr("class", "break-line")
      .attr("tabindex", 0)
      .attr("x1", (d) => x(d.year))
      .attr("x2", (d) => x(d.year))
      .attr("y1", 0)
      .attr("y2", innerHeight)
      .attr("stroke-dasharray", "4 4")
      .attr("stroke", "#b3b1aa")
      .each(function (d) {
        d3.select(this)
          .on("pointerenter", (event) => tooltip.show(event, `<strong>${d.label}</strong><br>${d.detail}`))
          .on("pointermove", (event) => tooltip.move(event))
          .on("pointerleave", () => tooltip.hide())
          .on("focus", (event) => tooltip.show(event, `<strong>${d.label}</strong><br>${d.detail}`))
          .on("blur", () => tooltip.hide());
      });

    breaksG
      .selectAll("text")
      .data(SERIES_BREAKS)
      .join("text")
      .attr("class", "break-label")
      .attr("x", (d) => x(d.year) + 4)
      .attr("y", 10)
      .text((d) => d.label);

    linesG
      .selectAll("path.series")
      .data(series, (d) => d.key)
      .join("path")
      .attr("class", (d) => `series ${d.cls}`)
      .attr("fill", "none")
      .attr("stroke", (d) => d.colour)
      .attr("stroke-width", 2.4)
      .attr("stroke-dasharray", (d) => (d.dashed ? "6 4" : null))
      .attr("d", (d) => line(d.key)(data.years));

    const dots = series.flatMap((s) =>
      data.years
        .filter((d) => d[s.key] != null)
        .map((d) => ({ ...d, key: s.key, colour: s.colour, value: d[s.key] }))
    );

    const marks = dotsG
      .selectAll("circle")
      .data(dots, (d) => `${d.year}-${d.key}`)
      .join("circle")
      .attr("cx", (d) => x(d.year))
      .attr("cy", (d) => y(d.value))
      .attr("r", 4)
      .attr("fill", (d) => d.colour);

    bindMark(marks, tooltip, (d) => {
      const name =
        d.key === "admissionShare"
          ? "Admission share"
          : d.key === "bedDayShare"
            ? "Bed-day share"
            : "Bed-day share without deaths";
      return `<strong>${d.year}</strong><br>${name}: ${formatPct(d.value)}<br>${formatNumber(d.admissions)} pedestrian admissions`;
    });

    const endLabels = [
      { year: 2011, key: "bedDayShare", dy: -10 },
      { year: 2011, key: "admissionShare", dy: 16 },
      { year: 2021, key: "bedDayShare", dy: -10 },
      { year: 2021, key: "admissionShare", dy: 16 }
    ].map((item) => {
      const row = data.years.find((d) => d.year === item.year);
      return { ...item, value: row[item.key], colour: item.key === "admissionShare" ? COLOURS.admissions : COLOURS.bedDays };
    });

    labelsG
      .selectAll("text")
      .data(endLabels)
      .join("text")
      .attr("class", "direct-label")
      .attr("x", (d) => x(d.year))
      .attr("y", (d) => y(d.value) + d.dy)
      .attr("text-anchor", (d) => (d.year === 2011 ? "start" : "end"))
      .attr("fill", (d) => d.colour)
      .text((d) => formatPct(d.value));
  }

  checkbox?.addEventListener("change", () => {
    showAdjusted = checkbox.checked;
    render();
  });

  render();
  return render;
}
