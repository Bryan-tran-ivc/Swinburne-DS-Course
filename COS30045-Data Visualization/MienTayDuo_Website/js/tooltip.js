/**
 * Purpose: one shared tooltip for mouse hover and keyboard focus.
 * Accessibility: follows the focused or hovered mark; hidden when focus leaves.
 * Generative AI: Claude (Cursor) drafted this file from the Stand-up 2 Design Book.
 */

export function createTooltip() {
  const el = document.createElement("div");
  el.className = "chart-tooltip";
  el.setAttribute("role", "tooltip");
  el.hidden = true;
  document.body.appendChild(el);

  function show(event, html) {
    el.innerHTML = html;
    el.hidden = false;
    move(event);
  }

  function move(event) {
    const pad = 12;
    const x = event.clientX ?? event.target?.getBoundingClientRect().left ?? 0;
    const y = event.clientY ?? event.target?.getBoundingClientRect().top ?? 0;
    const { width, height } = el.getBoundingClientRect();
    let left = x + pad;
    let top = y + pad;
    if (left + width > window.innerWidth - 8) left = x - width - pad;
    if (top + height > window.innerHeight - 8) top = y - height - pad;
    el.style.left = `${left}px`;
    el.style.top = `${top}px`;
  }

  function hide() {
    el.hidden = true;
  }

  return { show, move, hide };
}

export function bindMark(selection, tooltip, htmlFn) {
  selection
    .attr("tabindex", 0)
    .on("pointerenter", (event, d) => tooltip.show(event, htmlFn(d)))
    .on("pointermove", (event) => tooltip.move(event))
    .on("pointerleave", () => tooltip.hide())
    .on("focus", (event, d) => tooltip.show(event, htmlFn(d)))
    .on("blur", () => tooltip.hide());
}
