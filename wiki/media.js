/* The sounds, models and pictures taken out of the cartridge are never published: each reader writes them from a
   cartridge of their own; the screenshots are published. Where a picture is not there, this puts a quiet frame in its
   place, and one line at the top of the page says how to write it. */
(() => {
  "use strict";
  const WORDS = {
    fr: { export: "à exporter",
          line: "Des images ou des sons de cette page sont des données du jeu et ne sont pas publiés. " +
                "Pour les avoir, écrivez-les depuis votre cartouche : " },
    en: { export: "to be exported",
          line: "Some pictures or sounds of this page are data of the game and are not published. " +
                "To have them, write them from your own cartridge: " },
  };
  const COMMAND = "python scripts/export_media.py --rom baserom.gba";
  const words = WORDS[document.documentElement.lang] || WORDS.en;
  let told = false;

  function tell() {
    const title = document.querySelector("main h1");
    if (told || !title) return;
    told = true;
    const line = document.createElement("p"), code = document.createElement("code");
    line.className = "notice";
    code.textContent = COMMAND;
    line.append(words.line, code);
    title.after(line);
  }

  function replace(element) {
    const frame = document.createElement("span");
    frame.className = "absent";
    frame.textContent = words.export;
    if (element.alt) {
      frame.setAttribute("role", "img");
      frame.setAttribute("aria-label", `${element.alt} (${frame.textContent})`);
    }
    element.replaceWith(frame);
    tell();
  }

  // an error does not bubble: it is caught on its way down, from before the first picture is read
  document.addEventListener("error", event => {
    if (event.target instanceof HTMLImageElement) replace(event.target);
    else if (event.target instanceof HTMLAudioElement) tell();
  }, true);
})();
