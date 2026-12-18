/**
 * Purpose: shared colours, orders, labels, breakpoints and series-break notes.
 * Generative AI: Claude (Cursor) drafted this file from the Stand-up 2 Design Book;
 * both team members are responsible for the values.
 */

export const COLOURS = {
  admissions: "#2a78d6",
  bedDays: "#eb6834",
  comparison: "#8c8b85",
  summer: "#7eb6e8",
  ink: "#1c1c1a",
  muted: "#5c5b56",
  line: "#e6e5e0",
  page: "#fcfcfb",
  bandA: "#f4efe8",
  bandB: "#eef4f8"
};

export const MARGIN = { top: 28, right: 72, bottom: 48, left: 56 };
export const BREAKPOINT = 768;
export const TRANSITION_MS = 600;
export const MIN_CASES = 20;
export const MIN_BAR_PX = 8;
export const MIN_DOT_PX = 8;

export const AGE_ORDER = ["0-7", "8-16", "17-25", "26-39", "40-64", "65-74", "75+"];
export const SEASON_ORDER = ["Summer", "Autumn", "Winter", "Spring"];
export const VEHICLE_ORDER = [
  "Pedal cycle",
  "2- or 3- wheeled motor vehicle",
  "Car, pick-up truck or van",
  "Heavy transport vehicle or bus",
  "Train"
];

export const VEHICLE_LABELS = {
  "Pedal cycle": "Pedal cycle",
  "2- or 3- wheeled motor vehicle": "Motorcycle",
  "Car, pick-up truck or van": "Car, ute or van",
  "Heavy transport vehicle or bus": "Truck or bus",
  Train: "Train"
};

export const SERIES_BREAKS = [
  {
    year: 2012,
    label: "Vic. rule change (2012)",
    detail: "From 2012, Victoria no longer counted cases treated only in emergency departments."
  },
  {
    year: 2015.5,
    label: "Bed-day rule change (Jul 2015)",
    detail: "From July 2015, new national rules for counting transfer and rehabilitation bed days. Bed days before and after 2015 should not be compared directly."
  },
  {
    year: 2017.5,
    label: "NSW rule change (2017)",
    detail: "From June 2017, New South Wales applied the same emergency-department change as Victoria."
  }
];

export function prefersReducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function duration() {
  return prefersReducedMotion() ? 0 : TRANSITION_MS;
}

export function formatPct(value, digits = 1) {
  return `${value.toFixed(digits)}%`;
}

export function formatNumber(value, digits = 0) {
  return new Intl.NumberFormat("en-AU", {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits
  }).format(value);
}

export function formatRate(value) {
  return formatNumber(value, 1);
}
