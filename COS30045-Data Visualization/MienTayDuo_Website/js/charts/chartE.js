/**
 * Purpose: Chart E — seasonal pattern of pedestrian admissions (RQ6).
 * Interaction: toggle between seasonal index bars (2011–2019) and year-by-year winter vs summer shares.
 * Generative AI: Claude (Cursor) drafted this file from the Stand-up 2 Design Book.
 */

import { COLOURS, SEASON_ORDER, MIN_BAR_PX, MIN_DOT_PX, formatPct, formatNumber } from "../constants.js";
import { bindMark } from "../tooltip.js";
import { createFrame, fillTable, wireTable } from "./layout.js";

export function drawChartE(container, data, tooltip) {
  const { g, size } = createFrame(
    container,
    "Seasonal index of pedestrian admissions compared with all road injuries, 2011 to 2019"
  );
  const xAxisG = g.append("g").attr("class", "axis x-axis");
  const yAxisG = g.append("g").attr("class", "axis y-axis");
  const marksG = g.append("g");
  const labelsG = g.append("g");

  const legend = d3.select(container.parentElement).select(".chart-legend");
  const tableBtn = document.querySelector('[data-table="e"]');
  const tableWrap = document.querySelector("#table-e");
  wireTable(tableBtn, tableWrap);

  let view = "average";
  const buttons = document.querySelectorAll("[data-chart-e]");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      view = btn.dataset.chartE;
      buttons.forEach((b) => {
        b.classList.toggle("is-active", b === btn);
        b.setAttribute("aria-pressed", String(b === btn));
      });
      render();
    });
  });

  function winterSummer() {
    const years = d3.range(2011, 2022);
    return years.map((year) => {
      const winter = data.seasonsYear.find((d) => d.year === year && d.season === "Winter");
      const summer = data.seasonsYear.find((d) => d.year === year && d.season === "Summer");
      return {
        year,
        winter: winter.pedShare,
        summer: summer.pedShare,
        winterCases: winter.pedAdmissions,
        summerCases: summer.pedAdmissions
      };
    });
  }

  function render() {
    const { innerWidth, innerHeight } = size(300);
    marksG.selectAll("*").remove();
    labelsG.selectAll("*").remove();

    if (view === "average") {
      legend.html(`
        <span class="swatch swatch-admissions"></span> Pedestrians
        <span class="swatch swatch-grey"></span> All road injuries
      `);
      fillTable(
        tableWrap.querySelector("table"),
        ["Season", "Pedestrian admissions", "Pedestrian index", "All road injuries index", "Pedestrian share (%)"],
        SEASON_ORDER.map((season) => {
          const d = data.seasons.find((s) => s.season === season);
          return [season, formatNumber(d.pedAdmissions), d.pedIndex.toFixed(1), d.allIndex.toFixed(1), d.pedShare.toFixed(1)];
        })
      );

      const x0 = d3.scaleBand().domain(SEASON_ORDER).range([0, innerWidth]).padding(0.24);
      const x1 = d3.scaleBand().domain(["pedIndex", "allIndex"]).range([0, x0.bandwidth()]).padding(0.12);
      const y = d3.scaleLinear().domain([0, 130]).range([innerHeight, 0]);

      xAxisG.attr("transform", `translate(0,${innerHeight})`).call(d3.axisBottom(x0));
      yAxisG.call(d3.axisLeft(y).ticks(5));
      yAxisG.selectAll(".tick line").attr("x2", innerWidth).attr("stroke", "#eee");

      marksG
        .append("line")
        .attr("class", "ref-line")
        .attr("x1", 0)
        .attr("x2", innerWidth)
        .attr("y1", y(100))
        .attr("y2", y(100))
        .attr("stroke", COLOURS.comparison)
        .attr("stroke-dasharray", "5 4");

      labelsG
        .append("text")
        .attr("class", "ref-label")
        .attr("x", innerWidth)
        .attr("y", y(100) - 6)
        .attr("text-anchor", "end")
        .attr("fill", COLOURS.comparison)
        .text("100 = average season");

      const flat = data.seasons.flatMap((d) => [
        { season: d.season, key: "pedIndex", value: d.pedIndex, colour: COLOURS.admissions, cases: d.pedAdmissions },
        { season: d.season, key: "allIndex", value: d.allIndex, colour: COLOURS.comparison, cases: d.admissions }
      ]);

      const bars = marksG
        .selectAll("rect")
        .data(flat)
        .join("rect")
        .attr("x", (d) => x0(d.season) + x1(d.key))
        .attr("y", (d) => y(d.value))
        .attr("width", Math.max(MIN_BAR_PX, x1.bandwidth()))
        .attr("height", (d) => innerHeight - y(d.value))
        .attr("fill", (d) => d.colour);

      bindMark(bars, tooltip, (d) => {
        const who = d.key === "pedIndex" ? "Pedestrians" : "All road injuries";
        return `<strong>${d.season}</strong><br>${who}: index ${d.value.toFixed(1)}<br>${formatNumber(d.cases)} admissions`;
      });

      labelsG
        .selectAll("text.bar-value")
        .data(flat.filter((d) => d.key === "pedIndex"))
        .join("text")
        .attr("class", "bar-value")
        .attr("x", (d) => x0(d.season) + x1(d.key) + x1.bandwidth() / 2)
        .attr("y", (d) => y(d.value) - 6)
        .attr("text-anchor", "middle")
        .text((d) => (d.season === "Winter" ? "+12%" : d.season === "Summer" ? "−13%" : ""));
    } else {
      legend.html(`
        <span class="swatch swatch-admissions"></span> Winter share
        <span class="swatch swatch-summer"></span> Summer share
      `);
      const rows = winterSummer();
      fillTable(
        tableWrap.querySelector("table"),
        ["Year", "Winter pedestrian share (%)", "Summer pedestrian share (%)"],
        rows.map((d) => [d.year, d.winter.toFixed(2), d.summer.toFixed(2)])
      );

      const x = d3.scaleLinear().domain([2011, 2021]).range([0, innerWidth]);
      const y = d3.scaleLinear().domain([4, 11]).range([innerHeight, 0]);

      xAxisG.attr("transform", `translate(0,${innerHeight})`).call(
        d3.axisBottom(x).tickValues(d3.range(2011, 2022)).tickFormat(d3.format("d"))
      );
      yAxisG.call(d3.axisLeft(y).ticks(6).tickFormat((d) => `${d}%`));
      yAxisG.selectAll(".tick line").attr("x2", innerWidth).attr("stroke", "#eee");

      const connectors = marksG
        .selectAll("line.dumbbell")
        .data(rows)
        .join("line")
        .attr("class", "dumbbell")
        .attr("x1", (d) => x(d.year))
        .attr("x2", (d) => x(d.year))
        .attr("y1", (d) => y(d.summer))
        .attr("y2", (d) => y(d.winter))
        .attr("stroke", "#cfcfc8")
        .attr("stroke-width", 2);

      const winterDots = marksG
        .selectAll("circle.winter")
        .data(rows)
        .join("circle")
        .attr("class", "winter")
        .attr("cx", (d) => x(d.year))
        .attr("cy", (d) => y(d.winter))
        .attr("r", Math.max(4, MIN_DOT_PX / 2))
        .attr("fill", COLOURS.admissions);

      const summerDots = marksG
        .selectAll("circle.summer")
        .data(rows)
        .join("circle")
        .attr("class", "summer")
        .attr("cx", (d) => x(d.year))
        .attr("cy", (d) => y(d.summer))
        .attr("r", Math.max(4, MIN_DOT_PX / 2))
        .attr("fill", COLOURS.summer);

      bindMark(winterDots, tooltip, (d) => `<strong>${d.year} winter</strong><br>Pedestrian share ${formatPct(d.winter)}<br>${formatNumber(d.winterCases)} pedestrian admissions`);
      bindMark(summerDots, tooltip, (d) => `<strong>${d.year} summer</strong><br>Pedestrian share ${formatPct(d.summer)}<br>${formatNumber(d.summerCases)} pedestrian admissions`);
      void connectors;
    }
  }

  render();
  return render;
}
