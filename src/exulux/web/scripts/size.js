// Size of the interface, in percent, kept with the characters. The passive tree has its own zoom.
const size = {
  STEPS: [70, 75, 80, 85, 90, 95, 100, 110, 120, 130],
  now: 85,
  ratio: () => size.now / 100, // divide a position of the mouse by it before using it in the page
  show(percent = this.now) {
    this.now = percent;
    const s = document.documentElement.style;
    s.setProperty("--z", percent / 100); s.setProperty("--vh", `${innerHeight / percent * 100}px`);
  },
  html() {
    const at = this.STEPS.indexOf(this.now), step = (by, label, sign) => `<button class="button" data-act="size" data-v="${this.STEPS[at + by] ?? this.now}" aria-label="${label}"${this.STEPS[at + by] ? "" : " disabled"}>${sign}</button>`;
    return `<p class="row" id="size">${step(-1, "Smaller", "−")}<output aria-live="polite">${this.now}%</output>${step(1, "Larger", "+")}</p>`;
  },
};
addEventListener("resize", () => size.show());
actions.size = async (percent, button) => {
  const label = button.getAttribute("aria-label");
  size.show(percent); $("size").outerHTML = size.html();
  (document.querySelector(`#size [aria-label="${label}"]:not(:disabled)`) ?? document.querySelector("#size button:not(:disabled)")).focus();
  try { await request("size", { size: percent }); } catch (e) { say(e.message, true); }
};
