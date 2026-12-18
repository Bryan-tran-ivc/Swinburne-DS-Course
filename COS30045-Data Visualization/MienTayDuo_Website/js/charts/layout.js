/**
 * Purpose: responsive SVG frame shared by charts A–F.
 * Accessibility: each SVG has a role and aria-label.
 */

import { MARGIN, duration } from "../constants.js";

export function createFrame(container, ariaLabel) {
  const svg = d3
    .select(container)
    .append("svg")
    .attr("role", "img")
    .attr("aria-label", ariaLabel);

  const g = svg.append("g");
  const plot = {
    width: 0,
    height: 0,
    innerWidth: 0,
    innerHeight: 0
  };

  function size(minHeight = 280) {
    const width = Math.max(container.clientWidth, 280);
    const height = Math.max(minHeight, Math.round(width * 0.52));
    const right = width < 520 ? 16 : MARGIN.right;
    const left = width < 520 ? 44 : MARGIN.left;
    plot.width = width;
    plot.height = height;
    plot.innerWidth = width - left - right;
    plot.innerHeight = height - MARGIN.top - MARGIN.bottom;
    svg.attr("viewBox", `0 0 ${width} ${height}`).attr("width", width).attr("height", height);
    g.attr("transform", `translate(${left},${MARGIN.top})`);
    return { ...plot, left, right, top: MARGIN.top, bottom: MARGIN.bottom };
  }

  return { svg, g, size, duration: duration() };
}

export function addGrid(g, xScale, innerHeight) {
  g.selectAll(".grid-line").remove();
  g.selectAll(".grid-line")
    .data(xScale.ticks ? xScale.ticks(5) : xScale.domain())
    .join("line")
    .attr("class", "grid-line")
    .attr("x1", (d) => (xScale.bandwidth ? xScale(d) : xScale(d)))
    .attr("x2", (d) => (xScale.bandwidth ? xScale(d) : xScale(d)))
    .attr("y1", 0)
    .attr("y2", innerHeight);
}

export function wireTable(button, tableWrap) {
  button?.addEventListener("click", () => {
    const open = tableWrap.hasAttribute("hidden") === false;
    if (open) {
      tableWrap.hidden = true;
      button.setAttribute("aria-expanded", "false");
      button.textContent = "Show data table";
    } else {
      tableWrap.hidden = false;
      button.setAttribute("aria-expanded", "true");
      button.textContent = "Hide data table";
    }
  });
}

export function fillTable(table, columns, rows) {
  table.innerHTML = "";
  const thead = document.createElement("thead");
  const tr = document.createElement("tr");
  columns.forEach((col) => {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = col;
    tr.appendChild(th);
  });
  thead.appendChild(tr);
  const tbody = document.createElement("tbody");
  rows.forEach((row) => {
    const r = document.createElement("tr");
    row.forEach((cell) => {
      const td = document.createElement("td");
      td.textContent = cell;
      r.appendChild(td);
    });
    tbody.appendChild(r);
  });
  table.appendChild(thead);
  table.appendChild(tbody);
}
