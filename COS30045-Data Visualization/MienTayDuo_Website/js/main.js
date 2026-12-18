/**
 * Purpose: load data once, draw charts A–F, connect controls, and redraw on resize.
 * Generative AI: Claude (Cursor) drafted this file from the Stand-up 2 Design Book.
 */

import { loadData } from "./data.js";
import { createTooltip } from "./tooltip.js";
import { initNav } from "./nav.js";
import { formatNumber, formatPct } from "./constants.js";
import { drawChartA } from "./charts/chartA.js";
import { drawChartB } from "./charts/chartB.js";
import { drawChartC } from "./charts/chartC.js";
import { drawChartD } from "./charts/chartD.js";
import { drawChartE } from "./charts/chartE.js";
import { drawChartF } from "./charts/chartF.js";

initNav();

const status = document.querySelector("#load-status");

try {
  const data = await loadData();
  const tooltip = createTooltip();
  hydrateHero(data.hero);

  const drawers = [
    () => drawChartA(document.querySelector("#chart-a"), data, tooltip),
    () => drawChartB(document.querySelector("#chart-b"), data, tooltip),
    () => drawChartC(document.querySelector("#chart-c"), data, tooltip),
    () => drawChartD(document.querySelector("#chart-d"), data, tooltip),
    () => drawChartE(document.querySelector("#chart-e"), data, tooltip),
    () => drawChartF(document.querySelector("#chart-f"), data, tooltip)
  ];

  const redraws = [];
  const figures = document.querySelectorAll(".chart-frame");
  const io = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const index = [...figures].indexOf(entry.target);
        if (index >= 0 && !redraws[index]) {
          redraws[index] = drawers[index]();
          io.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.15 }
  );
  figures.forEach((el) => io.observe(el));

  let timer;
  window.addEventListener("resize", () => {
    clearTimeout(timer);
    timer = setTimeout(() => redraws.forEach((fn) => fn && fn()), 150);
  });

  if (status) status.hidden = true;
} catch (error) {
  console.error(error);
  if (status) {
    status.hidden = false;
    status.textContent = `The data files could not be loaded. Serve this folder over HTTP and keep the data/ CSV files next to the page. (${error.message})`;
  }
}

function hydrateHero(hero) {
  const beds = document.querySelector("#hero-beds");
  const shareLine = document.querySelector("#hero-share");
  if (beds) beds.textContent = formatNumber(Math.round(hero.bedsPerDay));
  if (shareLine) {
    shareLine.textContent = `In 2021 pedestrians were ${formatPct(hero.admissionShare)} of road-injury admissions but ${formatPct(hero.bedDayShare)} of bed days.`;
  }
}
