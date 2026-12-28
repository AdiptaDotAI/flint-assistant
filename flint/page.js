// What Streamlit has no widget for: smooth page changes, the light and dark switch, the sidebar button, the dashboard's
// message box, the monthly story, saving an infographic as an image, and suggestions while typing.
// The page runs this once per visit. window.flintQuestions, set by app.py, holds the questions to suggest.
(() => {
  if (window.flintReady) return;
  window.flintReady = true;
  const find = (selector) => document.querySelector(selector);
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));
  const mode = () => getComputedStyle(find(".stApp")).colorScheme;

  // ---- Light and dark ----
  // Streamlit's own theme choice sits in a menu this page hides. Using it changes every widget at once and is
  // remembered by the browser.

  // Menus and dialogs open outside .stApp, so the page as a whole has to know the theme as well.
  const follow = () => { document.documentElement.style.colorScheme = mode(); };
  new MutationObserver(follow).observe(find(".stApp"), { attributes: true, attributeFilter: ["class"] });
  follow();

  async function choose(name) {
    const menu = find('[data-testid="stMainMenuButton"]');
    menu?.click();
    for (let i = 0; i < 20 && !find(`[data-testid="stMainMenuItem-theme-${name}"]`); i++) await wait(25);
    find(`[data-testid="stMainMenuItem-theme-${name}"]`)?.click();
    await wait(60);
    if (menu?.getAttribute("aria-expanded") === "true") menu.click();
    for (let i = 0; i < 20 && mode() !== name.toLowerCase(); i++) await wait(25);
  }

  let passing = false;
  document.addEventListener("click", async (event) => {
    const button = event.target.closest?.(".st-key-theme_switch button");
    if (!button || passing) return;
    event.stopPropagation();
    event.preventDefault();
    await choose(mode() === "dark" ? "Light" : "Dark");
    // The charts are drawn on the server, so the page is refreshed once the colours have changed.
    passing = true;
    find(".st-key-theme_switch button")?.click();
    passing = false;
  }, true);

  // ---- Changing page ----
  // Streamlit swaps one page for the next piece by piece, which makes everything jump. So the old page fades out,
  // the new one is put together out of sight, and it fades in once its charts are drawn.

  const root = document.documentElement;
  const running = () => find('[data-testid="stApp"]')?.getAttribute("data-test-script-state") !== "notRunning";
  let move = 0;

  // The pill under Chat and Dashboard slides at once, without waiting for the page.
  function pill(name) {
    const tab = name || (find(".st-key-tab_dashboard button")?.getAttribute("kind") === "primary" ? "dashboard" : "chat");
    const button = find(`.st-key-tab_${tab} button`), tabs = find(".st-key-flint_tabs");
    if (!button || !tabs) return;
    const at = button.getBoundingClientRect(), from = tabs.getBoundingClientRect();
    root.dataset.tab = tab;
    root.style.setProperty("--pill-x", `${at.left - from.left - tabs.clientLeft}px`);
    root.style.setProperty("--pill-w", `${at.width}px`);
  }

  async function leave(to) {
    const mine = ++move, start = performance.now(), from = location.search;
    let ran = false, steady = 0;
    root.dataset.moving = "";
    if (to) pill(to === "dashboard" ? to : "chat");
    while (mine === move && performance.now() - start < 6000) {
      await wait(30);
      const past = performance.now() - start;
      if (past > 600) root.dataset.slow = "";  // Shows the breathing logo, so a slow page never looks empty.
      ran ||= running();
      // An answer being worked out keeps the page running, so a chat only has to have arrived.
      const chat = to === "chat" && location.search !== from && find(".st-key-flint_thread .askf-user") && !find(".st-key-flint_board_head");
      const still = !running() && !find('.block-container [data-stale="true"]') && [...document.querySelectorAll('.block-container [data-testid="stPlotlyChart"]')].every((c) => c.querySelector(".main-svg"));
      steady = chat || (still && (ran || past > 900)) ? steady + 1 : 0;
      if (past > 240 && steady > 2) break;
    }
    if (mine !== move) return;  // Another page was chosen meanwhile, and it takes over.
    if (to === "chat" && find(".st-key-flint_thread")) await wait(260);  // Its newest question scrolls into place first.
    if (mine !== move) return;
    delete root.dataset.slow;
    delete root.dataset.moving;
    pill();
  }

  function goes(button) {
    const at = (...keys) => keys.some((k) => button.closest(`[class*="st-key-${k}"]`));
    const home = find(".st-key-flint_hero"), board = find(".st-key-flint_board_head");
    if (button.disabled) return null;
    if (at("home", "new_chat")) return home && !board ? null : "home";
    if (at("tab_dashboard")) return board ? null : "dashboard";
    if (at("tab_chat")) return board ? "chat" : null;
    if (at("chat_row_")) return button.closest('[class*="st-key-chat_"]:not([class*="st-key-chat_row_"])') && !at("chat_row_on_") ? "chat" : null;
    if (button.dataset.testid === "stChatInputSubmitButton") return find(".st-key-flint_thread") || !find(".st-key-askf_composer textarea")?.value.trim() ? null : "chat";
    if (at("card_", "ask_", "story_ask_", "pick_idea_")) return "chat";
    return null;
  }

  document.addEventListener("click", (event) => {
    const button = event.target.closest?.("button");
    const to = button && goes(button);
    if (to) leave(to);
  }, true);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing && active < 0 && event.target.closest?.(".st-key-askf_composer") && event.target.value.trim() && !find(".st-key-flint_thread")) leave("chat");
  }, true);
  addEventListener("popstate", () => leave());
  addEventListener("resize", () => pill());
  new MutationObserver(() => { if (!("moving" in root.dataset)) pill(); }).observe(find(".st-key-flint_tabs"), { subtree: true, attributes: true, attributeFilter: ["kind"] });
  pill();
  document.fonts?.ready.then(() => pill());

  // The charts' code is large, so it is fetched before the dashboard is opened.
  const code = document.querySelector('script[type="module"][src]')?.src;
  if (window.flintCharts && code) wait(1500).then(() => import(new URL(window.flintCharts, code).href)).catch(() => {});

  // Where the middle of the page is, beside the sidebar, for the logo shown while a slow page is built.
  const measure = () => {
    const bar = find(".st-key-flint_bar").getBoundingClientRect();
    root.style.setProperty("--mid", `${bar.left + bar.width / 2}px`);
  };
  new ResizeObserver(measure).observe(find(".st-key-flint_bar"));
  measure();

  // ---- Editing in place ----
  // The field is ready to type in as it opens. Enter saves and Escape cancels, as in the message box.

  new MutationObserver(() => {
    const field = find(".st-key-flint_rename input, .st-key-flint_edit_end") && find('.st-key-flint_rename input, [data-testid="stForm"] textarea');
    if (!field || field.dataset.ready) return;
    field.dataset.ready = "1";
    field.focus({ preventScroll: true });
    if (field.tagName === "INPUT") field.select(); else field.setSelectionRange(field.value.length, field.value.length);
  }).observe(document.body, { childList: true, subtree: true });
  document.addEventListener("keydown", (e) => {
    const naming = e.target.closest?.(".st-key-flint_rename"), editing = e.target.closest?.('[class*="st-key-flint_asked_"]');
    if ((!naming && !editing) || e.isComposing) return;
    if (e.key === "Escape") find(naming ? ".st-key-name_cancel button" : ".st-key-resend_cancel button")?.click();
    else if (e.key === "Enter" && !e.shiftKey && e.target.tagName === "TEXTAREA") find(".st-key-resend_go button")?.click();
    else return;
    e.preventDefault();
    e.stopPropagation();
  }, true);

  // ---- Light that follows the pointer over a card ----

  document.addEventListener("pointermove", (e) => {
    const card = e.target.closest?.('[class*="st-key-flint_news_"], [class*="st-key-flint_kpi_"]');
    if (!card) return;
    const at = card.getBoundingClientRect();
    card.style.setProperty("--mx", `${e.clientX - at.left}px`);
    card.style.setProperty("--my", `${e.clientY - at.top}px`);
  }, { passive: true });

  // ---- Sidebar ----

  document.addEventListener("click", (event) => {
    if (event.target.closest?.(".st-key-open_side button")) {
      event.stopPropagation();
      find('[data-testid="stExpandSidebarButton"]')?.click();
    } else if (innerWidth < 768 && event.target.closest?.('[data-testid="stSidebar"] :is([class*="st-key-chat_"]:not([class*="st-key-chat_row_"]), .st-key-home, .st-key-new_chat, .st-key-flint_side_end) button')) {
      // It covers the page on a phone, so choosing something closes it.
      setTimeout(() => find('[data-testid="stSidebarCollapseButton"] button')?.click(), 60);
    }
  }, true);

  // ---- The monthly story ----

  const story = () => document.getElementById("flint-story");
  const slideOf = (box) => [...box.querySelectorAll("section")].findIndex((s) => s.classList.contains("on"));

  function turn(by, to = null) {
    const box = story();
    if (!box) return;
    const slides = [...box.querySelectorAll("section")];
    const next = Math.min(Math.max(to ?? slideOf(box) + by, 0), slides.length - 1);
    slides.forEach((s, i) => { s.classList.toggle("on", i === next); s.setAttribute("aria-hidden", String(i !== next)); });
    box.querySelectorAll(".bars i").forEach((bar, i) => { bar.className = i < next ? "past" : ""; if (i === next) { void bar.offsetWidth; bar.className = "now"; } });
    document.querySelectorAll(".st-key-story_asks > *").forEach((ask, i) => ask.classList.toggle("on", i === next));
  }

  document.addEventListener("animationend", (e) => {
    const box = story();
    if (e.animationName === "fill" && box && slideOf(box) < box.querySelectorAll("section").length - 1) turn(1);
  });
  function pause() {
    const label = find(".st-key-story_pause p"), icon = find('.st-key-story_pause [data-testid="stIconMaterial"]');
    const paused = story().classList.toggle("paused");
    if (label) label.textContent = paused ? "Play" : "Pause";
    if (icon) icon.textContent = paused ? "play_arrow" : "pause";
  }
  document.addEventListener("click", (e) => {
    const button = e.target.closest?.(".st-key-story_back button, .st-key-story_next button, .st-key-story_pause button");
    if (!button || !story()) return;
    e.stopPropagation();
    if (button.closest(".st-key-story_pause")) pause();
    else turn(button.closest(".st-key-story_next") ? 1 : -1);
  }, true);
  document.addEventListener("keydown", (e) => {
    if (!story() || e.target.matches?.("input, textarea")) return;
    if (e.key === "ArrowRight") turn(1);
    else if (e.key === "ArrowLeft") turn(-1);
  });
  let swipe = 0;
  document.addEventListener("touchstart", (e) => { swipe = e.target.closest?.("#flint-story") ? e.touches[0].clientX : 0; }, { passive: true });
  document.addEventListener("touchend", (e) => {
    const moved = e.changedTouches[0].clientX - swipe;
    if (swipe && Math.abs(moved) > 45) turn(moved < 0 ? 1 : -1);
  }, { passive: true });
  new MutationObserver(() => { const box = story(); if (box && !box.dataset.started) { box.dataset.started = "1"; turn(0, 0); } }).observe(document.body, { childList: true, subtree: true });

  // ---- Saving an infographic ----

  // An image can't reach the page's fonts and colours, so both are copied into it.
  async function font() {
    try {
      const css = await (await fetch("https://fonts.googleapis.com/css2?family=Urbanist:wght@400..700&display=swap")).text();
      const url = css.split("/* latin */")[1].match(/url\((.+?)\)/)[1];
      const bytes = new Uint8Array(await (await fetch(url)).arrayBuffer());
      return `@font-face { font-family: Urbanist; font-weight: 400 700; src: url(data:font/woff2;base64,${btoa(Array.from(bytes, (b) => String.fromCharCode(b)).join(""))}) }`;
    } catch { return ""; }  // Without a connection the image uses a standard font.
  }

  document.addEventListener("click", async (e) => {
    const button = e.target.closest?.('[class*="st-key-save_poster_"] button');
    if (!button) return;
    e.stopPropagation();
    const svg = button.closest('[class*="st-key-askf_chart_"]').querySelector(".poster > svg"), copy = svg.cloneNode(true);
    const from = [svg, ...svg.querySelectorAll("*")], to = [copy, ...copy.querySelectorAll("*")];
    from.forEach((el, i) => { const look = getComputedStyle(el); for (const k of ["fill", "stop-color"]) if (!el.getAttribute("fill")?.startsWith("url")) to[i].style.setProperty(k, look.getPropertyValue(k)); });
    const style = document.createElementNS("http://www.w3.org/2000/svg", "style");
    style.textContent = `${await font()} text { font-family: Urbanist, system-ui, sans-serif }`;
    copy.prepend(style);
    const { width, height } = svg.viewBox.baseVal;
    copy.setAttribute("width", width * 3); copy.setAttribute("height", height * 3);
    const image = new Image();
    image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(copy))}`;
    await image.decode();
    await wait(100);  // Safari needs a moment to use the font.
    const canvas = Object.assign(document.createElement("canvas"), { width: width * 3, height: height * 3 });
    canvas.getContext("2d").drawImage(image, 0, 0);
    window.flintSaved = [canvas.width, canvas.height];
    Object.assign(document.createElement("a"), { download: "flint-infographic.png", href: canvas.toDataURL("image/png") }).click();
  }, true);

  // ---- Suggestions while typing ----

  const list = document.createElement("div");
  list.id = "flint-suggest";
  list.setAttribute("role", "listbox");
  list.setAttribute("aria-label", "Suggested questions");
  let box = null, options = [], active = -1;

  const words = (text) => text.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean);
  const boxOf = (target) => target?.matches?.('[data-testid="stChatInput"] textarea') ? target : null;

  function matches(text) {
    const typed = words(text), start = text.trim().toLowerCase();
    if (start.length < 2) return [];
    const all = window.flintQuestions || [];
    if (all.some((q) => q.toLowerCase() === start)) return [];
    const fits = all.filter((q) => { const has = words(q); return typed.every((t) => has.some((w) => w.startsWith(t))); });
    const starts = (q) => q.toLowerCase().startsWith(start);
    return [...fits.filter(starts), ...fits.filter((q) => !starts(q))].slice(0, 5);
  }

  function close() {
    list.remove();
    options = []; active = -1;
    box?.setAttribute("aria-expanded", "false");
    box?.removeAttribute("aria-activedescendant");
  }

  function mark(i) {
    active = i;
    [...list.children].forEach((el, n) => el.setAttribute("aria-selected", String(n === i)));
    if (i < 0) box.removeAttribute("aria-activedescendant");
    else box.setAttribute("aria-activedescendant", list.children[i].id);
  }

  function open(target) {
    const found = matches(target.value);
    if (!found.length) return close();
    box = target; options = found;
    const typed = words(target.value);
    list.replaceChildren(...found.map((question, i) => {
      const row = document.createElement("div");
      row.id = `flint-suggest-${i}`;
      row.setAttribute("role", "option");
      for (const part of question.split(/(\s+)/)) {  // What was typed is quiet, and what it adds stands out.
        const el = document.createElement(typed.some((t) => words(part)[0]?.startsWith(t)) ? "span" : "b");
        el.textContent = part;
        row.append(el);
      }
      row.addEventListener("mousedown", (e) => { e.preventDefault(); fill(question); });
      row.addEventListener("mousemove", () => active !== i && mark(i));
      return row;
    }));
    const hint = document.createElement("div");
    hint.className = "hint";
    hint.setAttribute("aria-hidden", "true");
    hint.textContent = "↑ ↓ to choose, Tab to fill in";
    find(".stApp").append(list);
    const around = (target.closest(".st-key-askf_composer") || target).getBoundingClientRect();
    list.append(hint);
    list.style.left = `${around.left}px`;
    list.style.width = `${around.width}px`;
    const below = innerHeight - around.bottom > list.offsetHeight + 16;
    list.style.top = below ? `${around.bottom + 8}px` : `${Math.max(8, around.top - list.offsetHeight - 8)}px`;
    target.setAttribute("role", "combobox");
    target.setAttribute("aria-autocomplete", "list");
    target.setAttribute("aria-controls", list.id);
    target.setAttribute("aria-expanded", "true");
    active = -1;
    target.removeAttribute("aria-activedescendant");
  }

  // Puts the question in the box rather than sending it, so that it can be changed first.
  function fill(question) {
    const target = box;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value").set.call(target, question);
    target.dispatchEvent(new Event("input", { bubbles: true }));
    target.focus();
    target.setSelectionRange(question.length, question.length);
    close();
  }

  document.addEventListener("input", (e) => boxOf(e.target) && open(e.target));
  document.addEventListener("focusout", (e) => boxOf(e.target) && close());
  addEventListener("resize", close);
  document.addEventListener("scroll", (e) => options.length && !list.contains(e.target) && e.target !== box && close(), true);
  document.addEventListener("keydown", (e) => {
    if (!options.length || !boxOf(e.target) || e.isComposing) return;
    const last = options.length - 1;
    if (e.key === "ArrowDown") mark(active >= last ? 0 : active + 1);
    else if (e.key === "ArrowUp") mark(active <= 0 ? last : active - 1);
    else if (e.key === "Tab" && !e.shiftKey) fill(options[Math.max(active, 0)]);
    else if (e.key === "Enter" && !e.shiftKey && active >= 0) fill(options[active]);
    else if (e.key === "Escape") close();
    else { if (e.key === "Enter") close(); return; }
    e.preventDefault();
    e.stopImmediatePropagation();
  }, true);
})();
