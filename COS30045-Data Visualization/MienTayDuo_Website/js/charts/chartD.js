/**
 * Purpose: Chart D — bed days per pedestrian admission by the vehicle that hit them (RQ5).
 * Interaction: age-group drop-down; cells with fewer than 20 cases show “too few cases”.
 * Generative AI: Claude (Cursor) drafted this file from the Stand-up 2 Design Book.
 */

import {
  COLOURS,
  VEHICLE_ORDER,
  VEHICLE_LABELS,
  MIN_CASES,
  MIN_BAR_PX,
  duration,
  formatNumber
} from "../constants.js";
import { bindMark } from "../tooltip.js";
import { createFrame, fillTable, wireTable } from "./layout.js";

export function drawChartD(container, data, tooltip) {
  const { g, size } = createFrame(
    container,
    "Horizontal bars of bed days per pedestrian admission by the vehicle that hit them, 2016 to 2021"
  );
  const xAxisG = g.append("g").attr("class", "axis x-axis");
  const yAxisG = g.append("g").attr("class", "axis y-axis");
  const barsG = g.append("g");
  const labelsG = g.append("g");
  const countsG = g.append("g");

  const select = document.querySelector("#chart-d-age");
  const tableBtn = document.querySelector('[data-table="d"]');
  const tableWrap = document.querySelector("#table-d");
  wireTable(tableBtn, tableWrap);

  function rowsFor(age) {
    if (age === "all") {
      return VEHICLE_ORDER.map((vehicle) => {
        const row = data.vehicles.find((d) => d.vehicle === vehicle);
        return {
          vehicle,
          label: VEHICLE_LABELS[vehicle],
          admissions: row.admissions,
          bedDays: row.bedDays,
          bedDaysPerCase: row.bedDaysPerCase,
          tooFew: row.admissions < MIN_CASES
        };
      });
    }
    return VEHICLE_ORDER.map((vehicle) => {
      const row = data.vehiclesByAge.find((d) => d.age === age && d.vehicle === vehicle);
      const admissions = row ? row.admissions : 0;
      return {
        vehicle,
        label: VEHICLE_LABELS[vehicle],
        admissions,
        bedDays: row ? row.bedDays : 0,
        bedDaysPerCase: row ? row.bedDaysPerCase : 0,
        tooFew: admissions < MIN_CASES
      };
    });
  }

  function render() {
    const age = select?.value || "all";
    const rows = rowsFor(age);
    fillTable(
      tableWrap.querySelector("table"),
      ["Vehicle", "Admissions", "Bed days", "Bed days per admission"],
      rows.map((d) => [
        d.label,
        d.tooFew ? `< ${MIN_CASES}` : formatNumber(d.admissions),
        d.tooFew ? "—" : formatNumber(d.bedDays),
        d.tooFew ? "Too few cases" : d.bedDaysPerCase.toFixed(1)
      ])
    );

    const { innerWidth, innerHeight } = size(300);
    const y = d3.scaleBand().domain(VEHICLE_ORDER).range([0, innerHeight]).padding(0.28);
    const x = d3.scaleLinear().domain([0, 40]).range([0, innerWidth]);

    xAxisG.attr("transform", `translate(0,${innerHeight})`).call(
      d3.axisBottom(x).ticks(5).tickFormat((d) => formatNumber(d, 0))
    );
    yAxisG.call(d3.axisLeft(y).tickFormat((d) => VEHICLE_LABELS[d]));
    xAxisG.selectAll(".tick line").attr("y2", -innerHeight).attr("stroke", "none");

    const bars = barsG
      .selectAll("rect")
      .data(rows, (d) => d.vehicle)
      .join("rect")
      .attr("y", (d) => y(d.vehicle))
      .attr("height", Math.max(MIN_BAR_PX, y.bandwidth()))
      .attr("fill", COLOURS.bedDays)
      .attr("opacity", (d) => (d.tooFew ? 0.18 : 1));

    bars
      .transition()
      .duration(duration())
      .attr("x", 0)
      .attr("width", (d) => (d.tooFew ? 0 : x(d.bedDaysPerCase)));

    bindMark(bars.filter((d) => !d.tooFew), tooltip, (d) => {
      return `<strong>${d.label}</strong><br>${d.bedDaysPerCase.toFixed(1)} bed days per pedestrian admission<br>${formatNumber(d.admissions)} admissions · ${formatNumber(d.bedDays)} bed days`;
    });

    labelsG
      .selectAll("text.value")
      .data(rows, (d) => d.vehicle)
      .join("text")
      .attr("class", "value bar-value")
      .attr("y", (d) => y(d.vehicle) + y.bandwidth() / 2 + 4)
      .text((d) => (d.tooFew ? "Too few cases" : d.bedDaysPerCase.toFixed(1)))
      .transition()
      .duration(duration())
      .attr("x", (d) => (d.tooFew ? 8 : x(d.bedDaysPerCase) + 8));

    countsG
      .selectAll("text")
      .data(rows, (d) => d.vehicle)
      .join("text")
      .attr("class", "count-label")
      .attr("x", innerWidth)
      .attr("y", (d) => y(d.vehicle) + y.bandwidth() / 2 + 4)
      .attr("text-anchor", "end")
      .text((d) => (d.tooFew ? "" : `${formatNumber(d.admissions)} cases`));
  }

  select?.addEventListener("change", render);
  render();
  return render;
}
