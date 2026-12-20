// Screenshots: pasted, dropped or chosen by the player, read on this computer, and always confirmed before anything changes.
const shots = {
  drop: what => `<div class="shot" data-shot="${what}"><p><b>Paste a screenshot with Ctrl+V</b>, or drop a picture here.</p>
    <p class="row"><label class="button">Choose a picture<input type="file" accept="image/*" class="away" data-shot-file></label><small>It stays on your computer. The game must be in English.</small></p></div>`,

  // A smaller file for the same text
  async pack(file) {
    const picture = await createImageBitmap(file), canvas = document.createElement("canvas");
    canvas.width = picture.width; canvas.height = picture.height;
    canvas.getContext("2d").drawImage(picture, 0, 0);
    return canvas.toDataURL("image/jpeg", .95).split(",")[1];
  },

  async read(file, what) {
    const box = document.querySelector(`[data-shot="${what}"]`);
    if (!file?.type.startsWith("image/")) return say("This is not a picture.", true);
    if (!box || box.hasAttribute("aria-busy")) return;
    box.setAttribute("aria-busy", "true");
    try {
      let picture;
      try { picture = await this.pack(file); } catch { throw new Error("This picture cannot be read."); }
      const found = await send("screenshot", { picture, what });
      if (what === "gems") {
        await bench.add(found.skills);
        $("bench").scrollIntoView({ block: "start" });
        return say(`${plural(found.skills.length, "skill")} read: ${found.skills.map(s => s.name).join(", ")}`);
      }
      if ($("item-text")) $("item-text").value = found.text;
      await items.check(found.text, found.doubt);
    } catch (e) { say(e.message, true); } finally { box.removeAttribute("aria-busy"); }
  },
};
document.addEventListener("paste", e => {
  const file = [...e.clipboardData?.files ?? []].find(f => f.type.startsWith("image/"));
  if (!file || !app.me || !["gear", "gems"].includes(app.view)) return;
  e.preventDefault();
  if (app.view === "gear" && !document.querySelector("[data-shot]")) actions["find-mode"]("paste");
  shots.read(file, app.view === "gems" ? "gems" : "item");
});
document.addEventListener("change", e => {
  if (e.target.dataset?.shotFile === undefined) return;
  shots.read(e.target.files[0], e.target.closest("[data-shot]").dataset.shot);
  e.target.value = "";
});
document.addEventListener("dragover", e => {
  const box = e.target.closest?.("[data-shot]");
  if (e.dataTransfer?.types.includes("Files")) { e.preventDefault(); box?.classList.add("aimed"); }
});
document.addEventListener("dragleave", e => e.target.closest?.("[data-shot]")?.classList.remove("aimed"));
document.addEventListener("drop", e => {
  if (!e.dataTransfer?.files.length) return;
  e.preventDefault(); // a picture dropped beside the frame must not replace the page
  const box = e.target.closest?.("[data-shot]");
  box?.classList.remove("aimed");
  if (box) shots.read(e.dataTransfer.files[0], box.dataset.shot);
});
