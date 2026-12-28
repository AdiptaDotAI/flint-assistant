"""Page styles. Change the colours at the top to rebrand Flint, and the chart colours in theme.py."""

from base64 import b64encode
from pathlib import Path

LOGO = "data:image/svg+xml;base64," + b64encode((Path(__file__).resolve().parents[1] / "assets" / "logo.svg").read_bytes()).decode()

# How fast an answer appears, in seconds: between groups of words, between steps and before each chart.
WORD_S, STEP_S, CHART_S = 0.04, 0.3, 0.5

_CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Urbanist:wght@400;500;600;700&display=swap');

  :root {
/* Each colour as light, then dark. The browser picks by the theme in use. */
    --pearl: light-dark(#0B1B38, #F8F0E9);
    --sky: light-dark(#1F57C4, #A8C9F3);
    --blue: light-dark(#2463DB, #3478F6);
    --pink: light-dark(#D93A83, #EB5699);
    --solid: light-dark(#0B1B38, #F8F0E9);
    --solid-hover: light-dark(#23406F, #FFFFFF);
    --on-solid: light-dark(#FFFFFF, #092145);

    --bg: light-dark(#FBF7F3, #060E20);
    --edge: light-dark(#FBF7F3, #080D1F);
    --card: light-dark(#FFFFFF, #0C1C3A);
    --text: var(--pearl);
    --body: light-dark(#22314E, #E4E3E8);
    --muted: light-dark(#51607C, #A9B7D0);
    --line: light-dark(rgba(11, 27, 56, 0.13), rgba(168, 201, 243, 0.16));
    --line-strong: light-dark(rgba(11, 27, 56, 0.22), rgba(168, 201, 243, 0.3));
    --glass: light-dark(rgba(255, 255, 255, 0.66), rgba(20, 40, 80, 0.42));
    --box: light-dark(rgba(255, 255, 255, 0.94), rgba(15, 31, 64, 0.9));
    --tint: light-dark(rgba(36, 99, 219, 0.09), rgba(168, 201, 243, 0.12));
    --tint-strong: light-dark(rgba(36, 99, 219, 0.13), rgba(52, 120, 246, 0.32));
    --bar: light-dark(rgba(36, 99, 219, 0.24), rgba(168, 201, 243, 0.26));
    --shadow: light-dark(rgba(11, 27, 56, 0.1), rgba(2, 6, 18, 0.45));
    --news-from: light-dark(#FDE6EF, rgba(120, 22, 66, 0.78));
    --news-to: light-dark(#F9D7E4, rgba(75, 11, 38, 0.72));
    --news-line: light-dark(rgba(184, 32, 95, 0.24), rgba(235, 86, 153, 0.32));
    --news-text: light-dark(#5A1534, #EFD9DF);
    --soft: light-dark(#C6D4EE, #2F4876);
    --worse: light-dark(#B8205F, #FF8DBB);
    --better: light-dark(#0B7A4B, #7FDCB4);
    --ease: cubic-bezier(0.22, 1, 0.36, 1);  /* Sets off at once and settles slowly. Everything that moves uses it. */
    --quick: 0.32s;
    --calm: 0.65s;
    --font: 'Urbanist', system-ui, -apple-system, sans-serif;
  }

  /* Set the font without overriding Material Symbols icon spans */
  html, body, .stApp, [data-testid="stDialog"] :is(p, li, td, th, button, h2, strong, [role="heading"]), [data-testid="stPopoverBody"] p, [data-testid="stPopoverBody"] button, [data-testid="stPopoverBody"] li,
  .stApp p, .stApp button, .stApp input, .stApp textarea, .stApp label, .stApp li, .stApp a, .stApp td, .stApp th,
  .viz text, #flint-story *, .stApp h1, .stApp h2, .stApp [class^="flint-"], .stApp [class^="askf-"], .stApp .trace-step, .stApp [data-baseweb="select"] *, [role="listbox"] * {
    font-family: var(--font) !important;
  }
  [data-testid="stIconMaterial"], .material-symbols-rounded, .material-icons {
    font-family: 'Material Symbols Rounded', 'Material Symbols Outlined', 'Material Icons' !important;
  }
  .stApp { color: var(--text); font-variant-numeric: tabular-nums; }
  .stApp [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }

  [data-testid="stHeader"] { display: none !important; }  /* page.js uses its sidebar button and theme menu. */
  /* Stage light behind everything: blue from the right, wine and pink from below */
  .stApp { background: var(--bg) !important; }
  .stApp::before {
    content: ""; position: fixed; inset: -15%; pointer-events: none; z-index: 0;
    background:
      radial-gradient(38% 42% at 72% 22%, light-dark(rgba(120, 170, 255, 0.36), rgba(52, 120, 246, 0.46)), transparent 70%),
      radial-gradient(30% 34% at 46% 40%, light-dark(rgba(255, 255, 255, 0.9), rgba(9, 33, 69, 0.95)), transparent 75%),
      radial-gradient(34% 36% at 60% 82%, light-dark(rgba(255, 160, 200, 0.26), rgba(235, 86, 153, 0.30)), transparent 70%),
      radial-gradient(52% 46% at 30% 96%, light-dark(rgba(255, 214, 196, 0.42), rgba(75, 11, 38, 0.95)), transparent 72%);
    filter: blur(30px);
    animation: drift 26s ease-in-out infinite alternate;
  }
  @keyframes drift { to { transform: translate3d(-4%, 3%, 0) scale(1.08); } }
  [data-testid="stAppViewContainer"] { background: transparent !important; position: relative; z-index: 1; }

  [data-testid="stMain"] { overflow-x: hidden; scrollbar-gutter: stable; }
  .block-container { max-width: 1240px; padding: 0 clamp(1rem, 3vw, 2.4rem) 1.5rem !important; }
  .stApp img, .stApp svg { max-width: 100%; }

  /* Changing page: page.js marks the time in between, when nothing under the top bar shows */
  .block-container > div > :not(:has(> .st-key-flint_bar)) { transition: opacity 0.5s var(--ease); }
  html[data-moving] .block-container > div > :not(:has(> .st-key-flint_bar)) { opacity: 0 !important; pointer-events: none; transition: opacity 0.16s ease-out; }
  html[data-moving] .block-container *, html[data-moving] .block-container *::before { animation-play-state: paused !important; }
  .stApp [data-stale="true"] { opacity: 1 !important; }
  [data-testid="stMain"]::after { content: ""; position: fixed; top: 42vh; left: var(--mid, 50%); width: 44px; height: 44px; margin-left: -22px; background: url("LOGO") center / contain no-repeat; opacity: 0; pointer-events: none; transition: opacity 0.3s ease; }
  html[data-slow] [data-testid="stMain"]::after { opacity: 0.9; animation: breathe 1.8s ease-in-out infinite !important; }

  /* Sidebar */
  [data-testid="stSidebar"] { background: light-dark(rgba(255, 255, 255, 0.72), rgba(9, 18, 40, 0.78)) !important; backdrop-filter: blur(24px); border-right: 1px solid var(--line); }
  [data-testid="stSidebarHeader"] { position: absolute; right: 0.6rem; top: 0.75rem; z-index: 2; height: auto !important; padding: 0 !important; margin: 0 !important; }
  [data-testid="stSidebarHeader"] > :not([data-testid="stSidebarCollapseButton"]) { display: none; }
  .stApp [data-testid="stSidebarCollapseButton"] { visibility: visible !important; display: block !important; }
  .stApp [data-testid="stSidebarCollapseButton"] button { color: var(--muted); }
  [data-testid="stSidebarContent"] { display: flex; flex-direction: column; overflow: hidden; }
  [data-testid="stSidebarUserContent"] { flex: 1; min-height: 0; padding: 0.7rem 0.75rem 0.8rem !important; display: flex; flex-direction: column; }
  [data-testid="stSidebarUserContent"] > div, [data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"] { flex: 1; min-height: 0; display: flex; flex-direction: column; gap: 0.7rem !important; }
  [data-testid="stSidebarUserContent"] [data-testid="stLayoutWrapper"]:has(> .st-key-flint_chats) { flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; margin: 0 -0.35rem; padding: 0 0.35rem; scrollbar-width: thin; }
  .st-key-flint_side_top { gap: 0.9rem !important; }
  .st-key-flint_chats { gap: 0.1rem !important; }
  .st-key-flint_side_end { gap: 0.1rem !important; padding-top: 0.6rem; border-top: 1px solid var(--line); }
  .flint-group { font-size: 0.82rem; color: var(--muted); padding: 0.8rem 0.6rem 0.3rem; }
  .stApp .st-key-flint_side_end button, .stApp [class*="st-key-chat_row_"] button { justify-content: flex-start; min-height: 2.3rem; padding: 0.3rem 0.6rem !important; border-radius: 11px; color: var(--text); }
  .stApp .st-key-flint_side_end button > div { justify-content: flex-start; }
  [class*="st-key-chat_row_"] { border-radius: 11px; flex-wrap: nowrap !important; }
  [class*="st-key-chat_row_"]:hover, .stApp .st-key-flint_side_end button:hover { background: var(--tint); }
  .stApp [class*="st-key-chat_row_on_"] { background: var(--tint-strong); }
  [class*="st-key-chat_row_"] > :first-child { flex: 1 1 0; min-width: 0; }
  [class*="st-key-chat_row_"] > :not(:first-child) { flex: 0 0 auto; width: auto; }
  .stApp [class*="st-key-chat_row_"] button > div, .stApp [class*="st-key-chat_row_"] button > div > span { justify-content: flex-start; min-width: 0; max-width: 100%; }
  .stApp [class*="st-key-chat_row_"] button [data-testid="stMarkdownContainer"] { min-width: 0; }
  .stApp [class*="st-key-chat_row_"] button p { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-align: left; font-weight: 400 !important; }
  .stApp :is([class*="st-key-rename_"], [class*="st-key-delete_"], [class*="st-key-name_"]) button[kind^="tertiary"] { padding: 0.3rem 0.35rem !important; color: var(--muted); min-height: 2.3rem; }
  .stApp :is([class*="st-key-rename_"], [class*="st-key-name_"], [class*="st-key-chat_row_"] [class*="st-key-delete_"]) button p { font-size: 0 !important; }
  .stApp :is([class*="st-key-rename_"], [class*="st-key-delete_"], [class*="st-key-name_"]) button:hover { color: var(--sky); }
  .stApp :is([class*="st-key-rename_"], [class*="st-key-delete_"], [class*="st-key-name_"]) [data-testid="stIconMaterial"] { font-size: 1.1rem; }
  @media (hover: hover) { .stApp [class*="st-key-chat_row_"]:not(:hover, :focus-within) :is([class*="st-key-rename_"], [class*="st-key-delete_"]) { position: absolute; right: 0; opacity: 0; } }
  [class*="st-key-chat_row_"] { position: relative; }
  .st-key-flint_rename, .st-key-flint_delete { border-radius: 11px; background: var(--tint); }  /* No entrance: a row being edited must never look empty. */
  .stApp .st-key-flint_rename [data-testid="stForm"] { padding: 0; border: 0; }
  .stApp .st-key-flint_rename [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; }
  .stApp .st-key-flint_rename [class*="st-key-new_name"] { flex: 1 1 0; min-width: 0; }
  .stApp .st-key-flint_rename [class*="st-key-name_"] { flex: 0 0 auto; width: auto; }
  .stApp .st-key-flint_rename :is([data-testid="stTextInputRootElement"], [data-testid="stTextInputRootElement"] > div) { background: transparent; border: 0; }
  .stApp .st-key-flint_rename input { padding: 0.3rem 0.6rem; font-size: 0.95rem; color: var(--text); }
  [data-testid="stForm"] [data-testid="InputInstructions"] { display: none; }
  .st-key-flint_delete { padding: 0.2rem 0.3rem 0.2rem 0.6rem; flex-wrap: nowrap !important; gap: 0.2rem !important; }
  .st-key-flint_delete > * { flex: 0 0 auto; width: auto; } .st-key-flint_delete > :first-child { flex: 1 1 0; }
  .stApp .st-key-flint_delete p { font-size: 0.92rem; }
  .stApp .st-key-flint_delete button { min-height: 1.9rem; padding: 0.1rem 0.7rem !important; } .stApp .st-key-delete_yes button { color: var(--worse); }
  .stApp [class*="st-key-chat_row_"] [data-testid="stIconMaterial"]:not([class*="st-key-rename_"] *, [class*="st-key-delete_"] *) { animation: spin 1.2s linear infinite; color: var(--sky); }
  @keyframes spin { to { transform: rotate(360deg); } }

  /* Flint's name is the way home */
  .stApp :is(.st-key-home, .st-key-home_bar) button { padding: 0 !important; min-height: 2.35rem; color: var(--text); }
  .stApp :is(.st-key-home, .st-key-home_bar) button p { display: flex; align-items: center; gap: 0.55rem; font-size: 1.4rem !important; font-weight: 600 !important; letter-spacing: -0.02em; }
  .stApp :is(.st-key-home, .st-key-home_bar) button p::before { content: ""; width: 30px; height: 30px; background: url("LOGO") center / contain no-repeat; }

  /* Top bar: three fixed places */
  .stApp [data-testid="stLayoutWrapper"]:has(> .st-key-flint_bar) { position: sticky; top: 0; z-index: 6; }
  .stApp [data-testid="stLayoutWrapper"]:has(> .st-key-flint_bar)::before { content: ""; position: fixed; inset: 0 0 auto; height: 5rem; z-index: -1; pointer-events: none; background: linear-gradient(var(--edge) 55%, transparent); }
  .stApp .st-key-flint_bar { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; min-height: 4rem !important; gap: 0.5rem !important; }
  .stApp .st-key-flint_bar > * { width: auto !important; min-width: 0; }
  .stApp .st-key-flint_bar_left { flex-wrap: nowrap; }
  .stApp .st-key-open_side button { padding: 0.3rem !important; color: var(--muted); }
  .stApp .st-key-open_side button p { font-size: 0 !important; }
  .stApp:has([data-testid="stSidebar"][data-collapsed="false"]) .st-key-flint_bar_left { visibility: hidden; }
  .st-key-flint_tabs { padding: 4px; border-radius: 999px; background: var(--glass); border: 1px solid var(--line); flex-wrap: nowrap !important; }
  .stApp .st-key-flint_tabs button { border-radius: 999px !important; padding: 0.2rem 1.15rem !important; min-height: 2.1rem !important; border: 0 !important; }
  .stApp .st-key-flint_tabs { position: relative; }
  .st-key-flint_tabs::before { content: ""; position: absolute; top: 4px; bottom: 4px; left: 0; width: var(--pill-w, 0); transform: translateX(var(--pill-x, 4px)); border-radius: 999px; background: var(--solid); transition: transform 0.5s var(--ease), width 0.5s var(--ease); }
  .stApp .st-key-flint_tabs button { position: relative; background: transparent !important; color: var(--sky) !important; box-shadow: none !important; }
  html[data-tab="chat"] .stApp .st-key-tab_chat button, html[data-tab="dashboard"] .stApp .st-key-tab_dashboard button { color: var(--on-solid) !important; }

  /* Light and dark: both choices are in the button, and the one in use is highlighted */
  .stApp .st-key-theme_switch button { padding: 3px !important; min-height: 2.35rem; border-radius: 999px; background: var(--glass); border: 1px solid var(--line); }
  .stApp .st-key-theme_switch button p { display: flex; gap: 2px; font-size: 0 !important; }
  .stApp .st-key-theme_switch button p > span { display: grid; place-items: center; width: 1.75rem; height: 1.75rem; border-radius: 50%; font-size: 1.1rem !important; transition: background 0.2s, color 0.2s; }
  .stApp .st-key-theme_switch button p > span:first-child { background: light-dark(var(--solid), transparent); color: light-dark(var(--on-solid), var(--muted)); }
  .stApp .st-key-theme_switch button p > span:last-child { background: light-dark(transparent, var(--solid)); color: light-dark(var(--muted), var(--on-solid)); }
  [data-testid="stMainMenuPopover"] { display: none !important; }  /* page.js uses its theme choice. */

  /* Suggestions while typing */
  #flint-suggest { position: fixed; z-index: 20; padding: 0.4rem; border-radius: 20px; background: light-dark(#FFFFFF, #10224A); border: 1px solid var(--line-strong); box-shadow: 0 18px 50px var(--shadow); font-family: var(--font); color: var(--text); }
  #flint-suggest [role="option"] { padding: 0.6rem 0.85rem; border-radius: 13px; font-size: 1rem; line-height: 1.35; cursor: pointer; white-space: pre-wrap; color: var(--muted); }
  #flint-suggest [role="option"][aria-selected="true"] { background: var(--tint-strong); }
  #flint-suggest b { font-weight: 600; color: var(--text); }
  #flint-suggest .hint { padding: 0.35rem 0.85rem 0.25rem; font-size: 0.85rem; color: var(--muted); }

  /* Buttons */
  .stApp button, .stApp button :is(p, span), [data-testid="stDialog"] button { transition: background-color var(--quick) ease, border-color var(--quick) ease, color var(--quick) ease, box-shadow var(--calm) var(--ease), transform var(--calm) var(--ease), opacity var(--quick) ease !important; }
  .stApp button:active { transform: scale(0.97); transition-duration: 0.12s !important; }
  .stApp [data-testid="stIconMaterial"] { transition: transform var(--calm) var(--ease) !important; }
  @media (hover: hover) {
    .stApp :is(.st-key-flint_asks, .st-key-askf_next, .st-key-play) button:hover { transform: translateY(-2px); box-shadow: 0 10px 28px var(--shadow); }
    .stApp [class*="st-key-ask_"] button:hover [data-testid="stIconMaterial"] { transform: translateX(5px); }
  }
  .stApp button p { font-size: 0.95rem !important; font-weight: 500 !important; }
  .stApp button[kind="secondary"], .stApp [data-testid="stPopoverButton"] { border: 1px solid var(--line); border-radius: 999px; background: var(--glass); color: var(--text); }
  .stApp button[kind="secondary"]:hover, .stApp [data-testid="stPopoverButton"]:hover { border-color: var(--sky); background: var(--tint-strong); color: var(--text); }
  .stApp button:focus-visible, .stApp .viz:focus-visible { outline: 2px solid var(--sky) !important; outline-offset: 2px; }
  .stApp button[kind="tertiary"] { color: var(--sky); }
  .stApp button[kind="tertiary"]:hover { color: var(--pearl); }
  .stApp .st-key-new_chat button { background: var(--solid); color: var(--on-solid); border: 0; min-height: 2.6rem; }
  .stApp .st-key-new_chat button:hover { background: var(--solid-hover); color: var(--on-solid); }

  /* Home */
  .st-key-flint_hero { max-width: 780px; margin: 0 auto; padding-top: clamp(0.6rem, 5vh, 3rem); gap: 1.1rem !important; text-align: center; }
  .flint-stone { width: 74px; margin: 0 auto 0.9rem; filter: drop-shadow(0 10px 26px light-dark(rgba(36, 99, 219, 0.3), rgba(52, 120, 246, 0.55))); }
  .viz .v-logo-1 { fill: #3478F6; } .viz .v-logo-2 { fill: #8DB8FF; } .viz .v-logo-3 { fill: #1F54C4; } .viz .v-logo-4 { fill: #EB5699; } .viz .v-logo-5 { fill: #B93A78; }
  .flint-stone path:nth-child(-n+3) { animation: part-left 4.5s ease-in-out infinite; }
  .flint-stone path:nth-child(n+4) { animation: part-right 4.5s ease-in-out infinite; }
  .flint-working svg path:nth-child(-n+3) { animation: part-left 0.9s ease-in-out infinite; }
  .flint-working svg path:nth-child(n+4) { animation: part-right 0.9s ease-in-out infinite; }
  @keyframes part-left { 0%, 100% { transform: translate(1.5px, 0); } 50% { transform: translate(-3px, 1px) rotate(-2deg); } }
  @keyframes part-right { 0%, 100% { transform: translate(-1.5px, 0); } 50% { transform: translate(4px, -2px) rotate(4deg); } }
  .stApp .flint-hello { font-size: clamp(2rem, 6vw, 3.6rem); font-weight: 500; line-height: 1.06; letter-spacing: -0.035em; margin: 0 0 0.8rem; padding: 0; text-wrap: balance; color: var(--text); }
  .flint-hello em { font-style: normal; background: linear-gradient(95deg, var(--sky), var(--pink)); -webkit-background-clip: text; background-clip: text; color: transparent; padding-right: 0.06em; }
  .stApp .flint-intro { font-size: 1.05rem; line-height: 1.5; color: var(--muted); max-width: 58ch; margin: 0 auto; text-wrap: balance; }
  .stApp .flint-small { font-size: 0.88rem; line-height: 1.45; color: var(--muted); text-align: center; margin: 0; }
  .flint-left { font-size: 0.92rem; line-height: 1.4; color: var(--muted); padding: 0.45rem 0.9rem 0; }
  .stApp .st-key-flint_asks button { min-height: 2.5rem; padding: 0.35rem 0.95rem; }
  .stApp .st-key-flint_asks button [data-testid="stIconMaterial"] { color: var(--sky); }
  .stApp button { max-width: 100%; }
  .stApp button:disabled { opacity: 0.45; cursor: not-allowed; }
  .stApp :is(.st-key-flint_asks, .st-key-askf_next) button [data-testid="stMarkdownContainer"] { text-align: left; }
  .stApp :is(.st-key-flint_asks, .st-key-askf_next, .st-key-flint_ideas) button p { white-space: normal !important; text-align: left !important; line-height: 1.3; }
  .stApp .st-key-flint_month_head { margin-top: clamp(1.4rem, 5vh, 3rem); }

  /* Message box. Its edge lights up while it is in use. */
  @property --turn { syntax: "\\3c angle>"; initial-value: 0deg; inherits: false; }
  .st-key-askf_composer {
    position: relative; gap: 0.3rem !important; width: 100%; padding: 0.45rem 0.6rem; border-radius: 26px; text-align: left;
    border: 1.5px solid transparent; backdrop-filter: blur(22px); box-shadow: 0 18px 50px var(--shadow);
    background: linear-gradient(var(--box), var(--box)) padding-box, linear-gradient(var(--card), var(--card)) padding-box, linear-gradient(var(--line-strong), var(--line-strong)) border-box;
  }
  .st-key-askf_composer:focus-within {
    background: linear-gradient(var(--box), var(--box)) padding-box, linear-gradient(var(--card), var(--card)) padding-box, conic-gradient(from var(--turn), var(--blue), var(--sky), var(--pink), var(--blue)) border-box;
    animation: turn 6s linear infinite;
  }
  @keyframes turn { to { --turn: 360deg; } }
  .st-key-askf_composer [data-testid="stChatInput"], .st-key-askf_composer [data-testid="stChatInput"] > div { padding-left: 0.2rem !important; background: transparent !important; border: 0 !important; box-shadow: none !important; }
  .st-key-askf_composer textarea { font-size: 1.1rem !important; color: var(--text) !important; background: transparent !important; }
  .st-key-askf_composer textarea::placeholder { color: var(--muted) !important; opacity: 1; }
  .st-key-askf_composer [data-testid="stChatInputSubmitButton"] { background: var(--solid) !important; color: var(--on-solid) !important; border-radius: 13px !important; width: 42px; height: 42px; }
  .st-key-askf_composer [data-testid="stChatInputSubmitButton"]:hover { background: var(--solid-hover) !important; }
  .stApp .st-key-askf_about button { min-height: 1.9rem; padding: 0.1rem 0.8rem; background: var(--tint); }
  .st-key-askf_composer > .st-key-stop { position: absolute; right: 0.95rem; bottom: 0.75rem; width: auto !important; }
  .stApp .st-key-stop button { background: var(--solid); color: var(--on-solid); border: 0; border-radius: 13px; min-height: 42px; }

  /* The message box stays in reach on long pages */
  .stApp .block-container > div > [data-testid="stLayoutWrapper"]:has(> .st-key-askf_composer) { position: sticky; bottom: 0; z-index: 5; padding: 1.4rem 0 1rem; }
  .stApp .block-container > div > [data-testid="stLayoutWrapper"]:has(> .st-key-askf_composer)::before { content: ""; position: fixed; inset: auto 0 0; height: 7.5rem; z-index: -1; pointer-events: none; background: linear-gradient(to top, var(--edge) 70%, transparent); }
  .block-container > div > [data-testid="stLayoutWrapper"] > .st-key-askf_composer { max-width: 860px; margin: 0 auto; }

  /* Cards: as many side by side as fit */
  .stApp :is(.st-key-flint_cards, .st-key-flint_charts, .st-key-flint_kpis, .st-key-flint_ideas, .st-key-flint_filter_grid) { display: grid; gap: 1rem !important; align-items: stretch; }
  .stApp :is(.st-key-flint_cards, .st-key-flint_charts, .st-key-flint_kpis, .st-key-flint_ideas, .st-key-flint_filter_grid) > * { width: auto !important; min-width: 0; height: auto; }
  .stApp :is(.st-key-flint_cards, .st-key-flint_kpis) { display: flex; flex-flow: row wrap; }  /* The last row stretches to fill. */
  .stApp .st-key-flint_cards > * { flex: 1 1 min(100%, 15.5rem); } .stApp .st-key-flint_kpis > * { flex: 1 1 min(42%, 10rem); }
  .stApp .st-key-flint_charts { grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr)); }
  .stApp .st-key-flint_ideas { grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr)); }
  .stApp .st-key-flint_filter_grid { grid-template-columns: repeat(auto-fit, minmax(min(100%, 13rem), 1fr)); }
  [class*="st-key-flint_news_"], [class*="st-key-flint_card_"]:not([class*="_head_"]), [class*="st-key-flint_kpi_"], [class*="st-key-askf_chart_"] {
    height: 100%; border: 1px solid var(--line); border-radius: 22px; padding: 1.1rem 1.2rem; background: var(--glass); backdrop-filter: blur(18px); min-width: 0;
  }
  [class*="st-key-flint_news_"] { gap: 0.5rem !important; justify-content: space-between; }
  [class*="st-key-flint_news_"], [class*="st-key-flint_kpi_"] { position: relative; transition: transform var(--calm) var(--ease), border-color var(--calm) ease, box-shadow var(--calm) var(--ease); }
  [class*="st-key-flint_news_"]::before, [class*="st-key-flint_kpi_"]::before { content: ""; position: absolute; inset: 0; border-radius: inherit; pointer-events: none; opacity: 0; transition: opacity var(--calm) ease; background: radial-gradient(16rem circle at var(--mx, 50%) var(--my, 0), var(--tint-strong), transparent 72%); }
  @media (hover: hover) {
    [class*="st-key-flint_news_"]:hover, [class*="st-key-flint_kpi_"]:hover { transform: translateY(-4px); border-color: var(--line-strong); box-shadow: 0 22px 48px -14px var(--shadow); }
    [class*="st-key-flint_news_"]:hover::before, [class*="st-key-flint_kpi_"]:hover::before { opacity: 1; }
  }
  .st-key-flint_news_lead { background: linear-gradient(150deg, var(--news-from), var(--news-to)); border-color: var(--news-line); }
  .flint-label { display: flex; align-items: center; gap: 0.5rem; font-size: 0.9rem; color: var(--muted); }
  .flint-label i { width: 8px; height: 8px; border-radius: 50%; background: var(--blue); }
  .tone-worse i { background: var(--worse); } .tone-better i { background: var(--better); }
  .flint-headline { font-size: 1.22rem; font-weight: 600; line-height: 1.24; letter-spacing: -0.015em; margin: 0.55rem 0 0.35rem; text-wrap: balance; }
  .flint-detail { font-size: 0.95rem; line-height: 1.45; color: var(--muted); }
  .st-key-flint_news_lead :is(.flint-detail, .flint-label, .flint-trend span) { color: var(--news-text); }
  .flint-trend { margin-top: 0.8rem; } .flint-trend .viz { max-height: 92px; } .flint-trend span { font-size: 0.82rem; color: var(--muted); }
  .stApp .st-key-flint_cards button[kind="tertiary"], .stApp [class*="st-key-ask_"] button[kind="tertiary"] { min-height: 2rem; padding: 0; }
  .worse { color: var(--worse); } .better { color: var(--better); }

  /* Drawings */
  .viz { width: 100%; height: auto; display: block; overflow: visible; }
  .flint-viz { max-width: 540px; margin: 0.4rem auto; } .flint-viz.poster { max-width: 460px; border-radius: 22px; overflow: hidden; border: 1px solid var(--line); }
  .v-ink { fill: var(--text); } .v-muted { fill: var(--muted); } .v-accent { fill: var(--sky); } .v-blue { fill: var(--blue); } .v-pink { fill: var(--pink); }
  .v-soft { fill: var(--soft); } .v-faint { fill: var(--tint); } .v-better { fill: var(--better); } .v-worse { fill: var(--worse); } .v-card { fill: var(--tint); } .v-page { fill: var(--bg); }
  .v-glow-a { stop-color: light-dark(#CFE0FF, #1B3F86); } .v-glow-b { stop-color: light-dark(#FFDCE9, #5A1435); }
  .v-line { fill: none; stroke-width: 2.5; stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: 1; animation: draw 1.8s var(--ease) backwards; }
  .v-blue-line { stroke: var(--blue); } .v-better-line { stroke: var(--better); } .v-worse-line { stroke: var(--worse); }
  .v-step0 { fill: light-dark(#A9C6F6, #7FAEF5); } .v-step1 { fill: light-dark(#6C9CEC, #5893F6); } .v-step2 { fill: var(--blue); } .v-step3 { fill: var(--pink); }
  .v-stage0 { fill: var(--soft); } .v-stage1 { fill: light-dark(#6C9CEC, #A8C9F3); } .v-stage2 { fill: var(--blue); } .v-stage3 { fill: var(--pink); }
  [data-rise], [data-grow], [data-pop] { transform-box: fill-box; }
  [data-rise] { transform-origin: bottom; animation: rise 1.1s calc(var(--i, 0) * 55ms) var(--ease) backwards; }
  [data-grow] { transform-origin: left; animation: grow 1.1s var(--ease) backwards; }
  [data-pop] { transform-origin: center; animation: pop 0.6s calc(var(--i, 0) * 34ms) var(--ease) backwards; }
  @keyframes rise { from { transform: scaleY(0); } } @keyframes grow { from { transform: scaleX(0); } } @keyframes pop { from { transform: scale(0); } } @keyframes draw { from { stroke-dashoffset: 1; } to { stroke-dashoffset: 0; } }

  /* The monthly story */
  #flint-story { position: relative; outline: none; display: grid; }
  #flint-story .bars { display: flex; gap: 6px; margin-bottom: 1.1rem; padding-right: 2.2rem; }
  #flint-story .bars i { flex: 1; height: 4px; border-radius: 4px; background: var(--tint-strong); overflow: hidden; } #flint-story .bars b { display: block; height: 100%; width: 0; background: var(--sky); }
  #flint-story .bars i.past b { width: 100%; } #flint-story .bars i.now b { animation: fill 7s linear forwards; } #flint-story.paused .bars i.now b { animation-play-state: paused; }
  @keyframes fill { to { width: 100%; } }
  #flint-story section { grid-area: 2 / 1; visibility: hidden; opacity: 0; transform: translateX(24px); transition: opacity 0.6s ease, transform 0.8s var(--ease); text-align: center; }
  #flint-story section.on { visibility: visible; opacity: 1; transform: none; } #flint-story section:not(.on) * { animation: none !important; }
  #flint-story .kicker { color: var(--sky); font-weight: 600; }
  #flint-story .h2 { font-size: clamp(1.5rem, 4.5vw, 2.5rem); font-weight: 600; line-height: 1.12; letter-spacing: -0.025em; margin: 0.4rem auto; padding: 0; max-width: 20ch; text-wrap: balance; }
  #flint-story p { color: var(--muted); margin: 0; } #flint-story .art { max-width: 540px; margin: 1.2rem auto 0; }
  .stApp .st-key-flint_story_nav, .st-key-flint_story_nav { flex-wrap: wrap; }
  .st-key-story_asks > * { display: none; } .st-key-story_asks > .on, .st-key-story_asks:not(:has(> .on)) > :first-child { display: block; }

  /* Conversation */
  .st-key-flint_thread { max-width: 860px; margin: 0 auto; padding-top: 0.6rem; gap: 0.9rem !important; min-height: calc(100dvh - 230px); }
  .askf-user { display: flex; flex-direction: column; align-items: flex-end; gap: 0.35rem; margin: 1.4rem 0 0.4rem; scroll-margin-top: 5rem; }
  .askf-user > div { max-width: 80%; padding: 0.75rem 1.15rem; border-radius: 22px 22px 6px 22px; background: var(--tint-strong); border: 1px solid var(--line-strong); font-size: 1.06rem; line-height: 1.45; }
  [class*="st-key-flint_asked_"] { flex-wrap: nowrap !important; }
  [class*="st-key-flint_asked_"] > :has(.askf-user) { flex: 0 1 auto; width: auto; max-width: 84%; }
  [class*="st-key-flint_asked_"] .askf-user > div { max-width: 100%; }
  .stApp [class*="st-key-edit_"] button[kind="tertiary"] { color: var(--muted); padding: 0.4rem !important; margin-top: 1rem; }
  .stApp [class*="st-key-edit_"] button[kind="tertiary"] p { font-size: 0 !important; }
  .stApp [class*="st-key-edit_"] button[kind="tertiary"]:hover { color: var(--sky); }
  @media (hover: hover) { [class*="st-key-flint_asked_"]:not(:hover, :focus-within) > [class*="st-key-edit_"] { opacity: 0; } }
  [class*="st-key-flint_asked_"] > [class*="st-key-edit_"] { flex: 0 0 auto; width: auto; transition: opacity var(--quick) ease; }
  .stApp [class*="st-key-flint_asked_"] [data-testid="stForm"] { padding: 0.8rem 0.9rem; margin-top: 1.4rem; border-radius: 22px; background: var(--box); border: 1.5px solid var(--sky); }
  .stApp [data-testid="stForm"] :is([data-testid="stTextAreaRootElement"], [data-testid="stTextAreaRootElement"] > div) { background: transparent; border: 0; }
  .stApp [data-testid="stForm"] textarea { font-size: 1.06rem; color: var(--text); background: transparent; }
  .stApp .st-key-flint_edit_end button { border-radius: 999px; }
  .flint-hint { font-size: 0.88rem; color: var(--muted); margin-right: auto; }
  .askf-user > span { font-size: 0.86rem; color: var(--muted); }
  .askf-bot-head { display: flex; align-items: center; gap: 0.6rem; font-weight: 600; font-size: 1rem; }
  .askf-text { font-size: 1.06rem; line-height: 1.62; color: var(--body); }
  .stApp .askf-text p, .stApp .askf-text li { font-size: 1.06rem; line-height: 1.62; }
  .askf-text strong { color: var(--text); font-weight: 600; }
  .askf-text p { margin: 0 0 0.7rem; }
  .stApp .askf-text .askf-lead { font-size: 1.5rem; line-height: 1.3; letter-spacing: -0.015em; margin-bottom: 0.9rem; text-wrap: pretty; }
  .askf-text ul { margin: 0.2rem 0 0.9rem 1.15rem; padding: 0; }
  .askf-text li { margin-bottom: 0.35rem; }
  .askf-text li::marker { color: var(--pink); }
  .askf-h { font-weight: 600; font-size: 1.06rem; margin: 1rem 0 0.35rem; color: var(--sky); }
  /* While an answer is worked out, Streamlit keeps what the last page had there. Nothing in a chat comes after the message box. */
  [data-testid="stLayoutWrapper"]:has(> .st-key-flint_thread) ~ [data-testid="stLayoutWrapper"]:has(> .st-key-askf_composer) ~ *,
  .st-key-flint_thread > [data-testid="stLayoutWrapper"]:not(:has(> :is([class*="st-key-askf_answer_"], [class*="st-key-flint_asked_"]))) { display: none !important; }
  .st-key-askf_composer:has(.st-key-stop) [data-testid="stChatInputSubmitButton"] { visibility: hidden; }
  .askf-bot-head svg { width: 26px; height: 26px; }
  .askf-note { font-size: 0.95rem; line-height: 1.45; color: var(--sky); padding-left: 0.9rem; border-left: 2px solid var(--blue); }
  .askf-user > div, .askf-text { overflow-wrap: anywhere; }
  .stApp [class*="st-key-askf_chart_"] { background: var(--card); padding: 1.1rem 1.2rem 0.8rem; height: auto; }
  .askf-art-title, .flint-card-title { font-weight: 600; font-size: 1.06rem; }
  .stApp .st-key-askf_dig button { background: var(--solid); color: var(--on-solid); border: 0; }
  .stApp .st-key-askf_dig button:hover { background: var(--solid-hover); color: var(--on-solid); }

  [data-testid="stExpander"] details { background: transparent; border: 1px solid var(--line) !important; border-radius: 16px !important; }
  [data-testid="stExpander"] summary p { font-size: 0.95rem !important; color: var(--muted) !important; }
  .trace-step { position: relative; font-size: 0.95rem; line-height: 1.5; padding: 0 0 0.7rem 1.5rem; color: var(--muted); animation: appear 0.5s var(--ease); }
  .trace-step::before { content: ""; position: absolute; left: 0.2rem; top: 0.45rem; width: 9px; height: 9px; border-radius: 50%; background: var(--sky); }
  .trace-step::after { content: ""; position: absolute; left: calc(0.2rem + 4px); top: 1.3rem; bottom: -0.2rem; width: 1px; background: var(--line-strong); }
  .stElementContainer:last-child .trace-step::after { display: none; }
  .trace-step strong { display: block; color: var(--text); font-weight: 600; }

  /* An answer arriving */
  @keyframes appear { from { opacity: 0; transform: translateY(6px); } }
  @keyframes unroll { from { clip-path: inset(0 100% 0 0); } to { clip-path: inset(0); } }
  [class*="st-key-askf_chart_"] { animation: appear 0.7s var(--ease); }
  [class*="st-key-askf_chart_"] .js-plotly-plot { animation: unroll 1.2s 0.15s var(--ease) backwards; }
  .flint-caret { display: inline-block; width: 0.5em; height: 1.05em; margin-left: 0.15em; vertical-align: -0.18em; border-radius: 2px; background: var(--sky); animation: blink 1s steps(2) infinite; }
  @keyframes fade { from { opacity: 0; } } @keyframes breathe { 50% { opacity: 0.35; } }
  @keyframes blink { 50% { opacity: 0.15; } }

  /* Dashboard */
  .stApp .flint-title { font-size: clamp(1.45rem, 3vw, 2rem); font-weight: 500; line-height: 1.2; letter-spacing: -0.03em; margin: 0; padding: 0; color: var(--text); }
  .st-key-flint_board_head { padding: 0.8rem 0 0.2rem; }
  .stApp :is(.st-key-flint_board_head, .st-key-flint_month_head) > * { width: auto; }
  .stApp .st-key-flint_controls { width: auto; justify-content: flex-end; } .stApp .st-key-flint_controls [data-testid="stPopoverButton"] { min-height: 2.5rem; }
  .st-key-flint_controls [data-testid="stSelectbox"] [role="group"] { border-radius: 999px !important; background: var(--glass) !important; border: 1px solid var(--line) !important; padding-left: 0.5rem; }
  .stApp .st-key-flint_chips button { min-height: 2rem; padding: 0.1rem 0.8rem; } .stApp .st-key-flint_chips button[kind="secondary"] { background: var(--tint-strong); }
  [class*="st-key-flint_kpi_"] { gap: 0.2rem !important; justify-content: space-between; }
  .flint-kpi > span, .flint-kpi strong { display: block; }
  .flint-kpi > span:first-child { font-size: 0.95rem; color: var(--muted); }
  .flint-kpi strong { font-size: 1.9rem; font-weight: 500; letter-spacing: -0.03em; line-height: 1.25; }
  .flint-kpi > span:nth-child(3) { font-size: 0.92rem; } .flint-kpi .no-change { color: var(--muted); }
  .flint-kpi .viz { margin-top: 0.4rem; max-height: 54px; }
  .stApp [class*="st-key-flint_card_"]:not([class*="_head_"]) { background: var(--card); gap: 0.5rem !important; }
  .flint-cant { color: var(--muted); padding: 1.5rem 0; }

  /* Windows */
  .stApp [data-testid="stDialog"] > div, [data-testid="stDialog"] > div { max-width: min(100vw - 1.5rem, 860px) !important; }
  [data-testid="stDialog"] [data-testid="stMarkdownContainer"]:has(table) { overflow-x: auto; }

  @media (max-width: 640px) {
    .stApp .st-key-flint_tabs button { padding: 0.2rem 0.75rem !important; }
    .stApp .st-key-home_bar button p { font-size: 0 !important; gap: 0; }
    .stApp .st-key-flint_bar, .stApp .st-key-flint_bar_left { gap: 0.25rem !important; }
    .st-key-askf_composer textarea { font-size: 1rem !important; letter-spacing: -0.01em; }
    .st-key-askf_composer { padding: 0.35rem 0.4rem; }
    .st-key-askf_composer textarea::placeholder { font-size: 0.93rem; white-space: nowrap; text-overflow: ellipsis; }
    .stApp .st-key-flint_controls, .stApp .st-key-flint_controls > * { width: 100% !important; }
    .stApp .st-key-flint_controls { display: grid; grid-template-columns: 1fr auto; }
    .stApp .st-key-flint_controls [data-testid="stSelectbox"] { width: 100% !important; }
    .askf-user > div { max-width: 92%; }
    [class*="st-key-flint_news_"], [class*="st-key-flint_card_"]:not([class*="_head_"]), [class*="st-key-flint_kpi_"], .stApp [class*="st-key-askf_chart_"] { padding: 0.95rem; }
  }
  @media (max-width: 350px) { .stApp .st-key-flint_tabs button { padding: 0.2rem 0.55rem !important; } .stApp .st-key-home_bar button p::before { width: 26px; } }
  @media (max-height: 560px) { .stApp [data-testid="stLayoutWrapper"]:has(> .st-key-flint_bar) { position: relative; } }
  /* For people who ask their computer for less motion: things still fade and change colour gently, but nothing travels or grows */
  @media (prefers-reduced-motion: reduce) {
    .stApp *, .stApp *::before, .stApp *::after, #flint-story .art * { animation: none !important; }
    .stApp :is(.trace-step, [class*="st-key-askf_chart_"]) { animation: fade 0.6s ease !important; }
    .stApp .flint-working svg { animation: breathe 1.8s ease-in-out infinite !important; }
    .stApp *, .stApp *::before, .stApp *::after, .stApp button, .stApp button :is(p, span), .stApp [data-testid="stIconMaterial"] { transition-property: opacity, color, background-color, border-color, box-shadow !important; }
    .stApp :is(button, [data-testid="stIconMaterial"], [class*="st-key-flint_news_"], [class*="st-key-flint_kpi_"]):is(:hover, :active, :hover *) { transform: none !important; }
    #flint-story section { transform: none; transition: opacity 0.6s ease; }
  }
</style>
"""

FLINT_CSS = _CSS.replace("LOGO", LOGO)
