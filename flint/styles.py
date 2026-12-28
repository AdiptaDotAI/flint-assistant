"""Page styles. Change the colours at the top to rebrand Flint, and the chart colours in theme.py."""

FLINT_CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Urbanist:wght@400;500;600;700&display=swap');

  :root {
    --pearl: #F8F0E9;
    --sky: #A8C9F3;
    --blue: #3478F6;
    --navy: #092145;
    --pink: #EB5699;
    --wine: #4B0B26;

    --bg: #060E20;
    --card: #0C1C3A;
    --text: var(--pearl);
    --muted: #A9B7D0;
    --line: rgba(168, 201, 243, 0.16);
    --glass: rgba(20, 40, 80, 0.42);
    --worse: #FF8DBB;
    --better: #7FDCB4;
    --font: 'Urbanist', system-ui, -apple-system, sans-serif;
  }

  /* Set the font without overriding Material Symbols icon spans */
  html, body, .stApp, [data-testid="stPopoverBody"] p, [data-testid="stPopoverBody"] button, [data-testid="stPopoverBody"] li,
  .stApp p, .stApp button, .stApp input, .stApp textarea, .stApp label, .stApp li, .stApp a, .stApp td, .stApp th,
  .stApp [class^="flint-"], .stApp [class^="askf-"], .stApp .trace-step, .stApp [data-baseweb="select"] *, [role="listbox"] * {
    font-family: var(--font) !important;
  }
  [data-testid="stIconMaterial"], .material-symbols-rounded, .material-icons {
    font-family: 'Material Symbols Rounded', 'Material Symbols Outlined', 'Material Icons' !important;
  }
  .stApp { color: var(--text); font-variant-numeric: tabular-nums; }
  .stApp [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }

  [data-testid="stHeader"], [data-testid="stSidebar"], [data-testid="collapsedControl"], [data-testid="stSidebarCollapsedControl"] { display: none !important; }

  /* Stage light behind everything: blue from the right, wine and pink from below */
  .stApp { background: var(--bg) !important; }
  .stApp::before {
    content: ""; position: fixed; inset: -15%; pointer-events: none; z-index: 0;
    background:
      radial-gradient(38% 42% at 72% 22%, rgba(52, 120, 246, 0.46), transparent 70%),
      radial-gradient(30% 34% at 46% 40%, rgba(9, 33, 69, 0.95), transparent 75%),
      radial-gradient(34% 36% at 60% 82%, rgba(235, 86, 153, 0.30), transparent 70%),
      radial-gradient(52% 46% at 30% 96%, rgba(75, 11, 38, 0.95), transparent 72%);
    filter: blur(30px);
    animation: drift 26s ease-in-out infinite alternate;
  }
  @keyframes drift { to { transform: translate3d(-4%, 3%, 0) scale(1.08); } }
  [data-testid="stAppViewContainer"] { background: transparent !important; position: relative; z-index: 1; }

  .block-container { max-width: 1320px; padding: 0.3rem 2.4rem 1.5rem !important; }

  /* Top bar */
  .flint-brand { display: flex; align-items: center; gap: 0.6rem; font-size: 1.3rem; font-weight: 600; letter-spacing: -0.02em; }
  .stApp [data-testid="stLayoutWrapper"]:has(> .st-key-flint_bar) { position: sticky; top: 0; z-index: 6; padding: 0.8rem 0 0.7rem; }
  .stApp [data-testid="stLayoutWrapper"]:has(> .st-key-flint_bar)::before { content: ""; position: fixed; inset: 0 0 auto; height: 5.4rem; z-index: -1; pointer-events: none; background: linear-gradient(#080D1F 62%, transparent); }
  /* The product's logo is an equaliser. The spark is Flint. */
  .flint-logo { display: flex; align-items: center; gap: 3px; height: 24px; }
  .flint-logo i { width: 4px; border-radius: 4px; background: var(--pearl); }
  .flint-logo i:nth-child(1) { height: 42%; } .flint-logo i:nth-child(2) { height: 100%; background: var(--blue); }
  .flint-logo i:nth-child(3) { height: 66%; background: var(--pink); } .flint-logo i:nth-child(4) { height: 34%; }
  .flint-spark { position: relative; width: 28px; height: 28px; border-radius: 9px; background: var(--pearl); flex-shrink: 0; }
  .flint-spark::after {
    content: ""; position: absolute; inset: 17%; background: linear-gradient(135deg, var(--blue), var(--pink));
    clip-path: polygon(50% 0, 61% 39%, 100% 50%, 61% 61%, 50% 100%, 39% 61%, 0 50%, 39% 39%);
  }
  .flint-pill .flint-spark { width: 20px; height: 20px; border-radius: 6px; margin-left: -0.3rem; }
  .st-key-flint_tabs { padding: 4px; border-radius: 999px; background: var(--glass); border: 1px solid var(--line); }
  .stApp .st-key-flint_tabs button { border-radius: 999px !important; padding: 0.2rem 1.15rem !important; min-height: 2.1rem !important; border: 0 !important; }
  .stApp .st-key-flint_tabs button[kind="primary"] { background: var(--pearl) !important; color: var(--navy) !important; }

  /* Buttons */
  .stApp button p { font-size: 0.95rem !important; font-weight: 500 !important; }
  .stApp button[kind="secondary"], .stApp [data-testid="stPopoverButton"] { border: 1px solid var(--line); border-radius: 999px; background: var(--glass); color: var(--text); }
  .stApp button[kind="secondary"]:hover, .stApp [data-testid="stPopoverButton"]:hover { border-color: var(--sky); background: rgba(52, 120, 246, 0.26); color: var(--text); }
  .stApp .st-key-flint_tools [data-testid="stPopoverButton"] { border-color: transparent; background: transparent; }
  .stApp button:focus-visible { outline: 2px solid var(--sky) !important; outline-offset: 2px; }
  .stApp button[kind="tertiary"] { color: var(--sky); }
  .stApp button[kind="tertiary"]:hover { color: var(--pearl); }

  /* First screen */
  .st-key-flint_hero { padding-top: clamp(1rem, 5vh, 3.4rem); gap: 1.05rem !important; }
  .flint-pill, .flint-label { display: inline-flex; align-items: center; gap: 0.5rem; font-size: 0.9rem; color: var(--muted); }
  .flint-pill { padding: 0.32rem 0.85rem; border-radius: 999px; background: var(--glass); border: 1px solid var(--line); color: var(--text); }
  .flint-label i { width: 7px; height: 7px; border-radius: 50%; background: var(--pink); }
  .flint-hello { font-size: clamp(2.3rem, 4.5vw, 3.9rem); font-weight: 500; line-height: 1.06; letter-spacing: -0.035em; margin: 1.1rem 0 0.9rem; text-wrap: balance; }
  .flint-hello em { font-style: normal; color: var(--sky); }
  .stApp .flint-intro { font-size: 1.08rem; line-height: 1.55; color: var(--muted); max-width: 60ch; margin: 0; }

  /* Message box, with the filters inside it */
  .st-key-askf_composer {
    gap: 0.5rem !important; padding: 0.7rem 0.8rem 0.8rem; border-radius: 26px;
    background: rgba(17, 34, 70, 0.72); border: 1px solid rgba(168, 201, 243, 0.26);
    backdrop-filter: blur(22px); box-shadow: 0 24px 60px rgba(2, 6, 18, 0.45), inset 0 1px 0 rgba(248, 240, 233, 0.08);
    transition: border-color 0.2s;
  }
  .st-key-askf_composer:focus-within { border-color: var(--sky); }
  .st-key-askf_composer [data-testid="stChatInput"], .st-key-askf_composer [data-testid="stChatInput"] > div { padding-left: 0.2rem !important; background: transparent !important; border: 0 !important; box-shadow: none !important; }
  .st-key-askf_composer textarea { font-size: 1.12rem !important; color: var(--text) !important; background: transparent !important; }
  .st-key-askf_composer textarea::placeholder { color: var(--muted) !important; opacity: 1; }
  .st-key-flint_hero .st-key-askf_composer textarea { min-height: 3.6rem; }
  .stApp .block-container > div > [data-testid="stLayoutWrapper"] > .st-key-askf_composer { gap: 0.2rem !important; padding: 0.35rem 0.6rem 0.6rem; }
  .stApp .block-container > div > [data-testid="stLayoutWrapper"] > .st-key-askf_composer [data-testid="stChatInput"] > div { padding-top: 0.2rem; padding-bottom: 0.2rem; }
  .st-key-askf_composer [data-testid="stChatInputSubmitButton"] { background: var(--pearl) !important; color: var(--navy) !important; border-radius: 13px !important; width: 42px; height: 42px; }
  .st-key-askf_composer [data-testid="stChatInputSubmitButton"]:hover { background: #FFFFFF !important; }

  /* Filters as chips */
  .st-key-flint_filters [data-baseweb="select"] > div { min-height: 2.15rem !important; border-radius: 12px !important; background: rgba(168, 201, 243, 0.09) !important; border: 1px solid var(--line) !important; }
  .st-key-flint_filters [data-baseweb="select"] * { font-size: 0.92rem !important; }
  .stApp .st-key-flint_board_head > [data-testid="stLayoutWrapper"]:has(.st-key-flint_filters) { width: auto; flex: 0 1 auto; margin-left: auto; }

  /* Suggested questions */
  .stApp [class*="st-key-card_"] button {
    justify-content: flex-start; text-align: left; border-radius: 18px; padding: 0.8rem 1rem !important; min-height: 4.6rem; height: 100%;
    background: var(--glass); border: 1px solid var(--line); backdrop-filter: blur(14px);
  }
  .stApp [class*="st-key-card_"] button > div, .stApp [class*="st-key-card_"] button > div > span { display: flex; align-items: center; justify-content: flex-start; text-align: left; gap: 0.9rem; width: 100%; }
  .stApp [class*="st-key-card_"] button [data-testid="stIconMaterial"] { width: 38px; height: 38px; display: grid; place-items: center; border-radius: 11px; background: rgba(168, 201, 243, 0.13); color: var(--sky); font-size: 1.25rem; flex-shrink: 0; }
  .stApp [class*="st-key-card_"] button > div > span > span:first-child { width: 38px; height: 38px; margin: 0; flex-shrink: 0; }
  .stApp [class*="st-key-card_"] button p { font-size: 0.95rem !important; line-height: 1.35 !important; color: var(--muted); white-space: normal !important; }
  .stApp [class*="st-key-card_"] button strong { display: block; font-size: 1.05rem; font-weight: 600; color: var(--text); }

  /* Side panel */
  [class*="st-key-flint_headline_"], .st-key-flint_glance, .st-key-flint_kpis, [class*="st-key-flint_card_"], [class*="st-key-askf_chart_"] {
    border: 1px solid var(--line); border-radius: 22px; padding: 1.15rem 1.25rem;
  }
  .st-key-flint_headline_side { margin-top: clamp(1rem, 5vh, 3.4rem); }
  [class*="st-key-flint_headline_"] { background: linear-gradient(150deg, rgba(120, 22, 66, 0.78), rgba(75, 11, 38, 0.72)); border-color: rgba(235, 86, 153, 0.32); gap: 0.8rem !important; backdrop-filter: blur(18px); }
  [class*="st-key-flint_headline_"] .flint-label { color: #F3C6D9; }
  .flint-headline { font-size: 1.35rem; font-weight: 600; line-height: 1.22; letter-spacing: -0.015em; margin: 0.55rem 0 0.4rem; text-wrap: balance; }
  .flint-detail { font-size: 0.97rem; line-height: 1.5; color: #EFD9DF; }
  .stApp .st-key-ask_headline button { background: var(--pearl); color: var(--navy); border: 0; padding: 0.3rem 1rem; }
  .stApp .st-key-ask_headline button:hover { background: #FFFFFF; color: var(--navy); }
  .stApp .st-key-flint_headline_wide { flex-flow: row wrap; align-items: center; justify-content: space-between; }
  .stApp .st-key-flint_headline_wide > :first-child { flex: 1 1 24rem; width: auto; }
  .stApp .st-key-flint_headline_wide > :last-child { flex: 0 0 auto; width: auto; }
  .st-key-flint_glance { background: var(--glass); backdrop-filter: blur(18px); gap: 0.9rem !important; }
  .flint-levels { display: flex; align-items: flex-end; gap: 5px; height: 60px; margin: 0.6rem 0 0.7rem; }
  .flint-levels i { flex: 1; border-radius: 5px; background: rgba(168, 201, 243, 0.26); transform-origin: bottom; animation: rise 0.7s cubic-bezier(0.2, 0.8, 0.2, 1) backwards; }
  .flint-levels i:last-child { background: var(--blue); }
  @keyframes rise { from { transform: scaleY(0.1); } }
  .flint-row { display: grid; grid-template-columns: 1fr auto 7rem; column-gap: 0.5rem; align-items: baseline; padding: 0.42rem 0; border-top: 1px solid var(--line); font-size: 0.95rem; }
  .flint-row > span:first-child { color: var(--muted); }
  .flint-row strong { font-size: 1.1rem; font-weight: 600; }
  .flint-row > span:last-child { text-align: right; font-size: 0.86rem; white-space: nowrap; }
  .worse { color: var(--worse); } .better { color: var(--better); }

  /* Conversation */
  .st-key-flint_thread { max-width: 860px; margin: 0 auto; padding-top: 0.6rem; gap: 0.9rem !important; min-height: calc(100vh - 270px); }
  .askf-user { display: flex; flex-direction: column; align-items: flex-end; gap: 0.35rem; margin: 1.4rem 0 0.4rem; scroll-margin-top: 5.6rem; }
  .askf-user > div { max-width: 80%; padding: 0.75rem 1.15rem; border-radius: 22px 22px 6px 22px; background: rgba(52, 120, 246, 0.34); border: 1px solid rgba(168, 201, 243, 0.32); font-size: 1.06rem; line-height: 1.45; }
  .askf-user > span { font-size: 0.86rem; color: var(--muted); }
  .askf-bot-head { display: flex; align-items: center; gap: 0.6rem; font-weight: 600; font-size: 1rem; }
  .askf-text { font-size: 1.06rem; line-height: 1.62; color: #E4E3E8; }
  .stApp .askf-text p, .stApp .askf-text li { font-size: 1.06rem; line-height: 1.62; }
  .askf-text strong { color: var(--text); font-weight: 600; }
  .askf-text p { margin: 0 0 0.7rem; }
  .stApp .askf-text .askf-lead { font-size: 1.5rem; line-height: 1.3; letter-spacing: -0.015em; margin-bottom: 0.9rem; text-wrap: pretty; }
  .askf-text ul { margin: 0.2rem 0 0.9rem 1.15rem; padding: 0; }
  .askf-text li { margin-bottom: 0.35rem; }
  .askf-text li::marker { color: var(--pink); }
  .askf-h { font-weight: 600; font-size: 1.06rem; margin: 1rem 0 0.35rem; color: var(--sky); }
  .askf-note { font-size: 0.95rem; line-height: 1.45; color: var(--sky); padding-left: 0.9rem; border-left: 2px solid var(--blue); }
  .stApp .st-key-askf_changed { padding: 0.4rem 0.4rem 0.4rem 0.9rem; margin-bottom: 0.2rem; border-radius: 18px; background: rgba(52, 120, 246, 0.16); border: 1px solid var(--line); }
  .st-key-askf_changed > * { width: auto !important; }
  .st-key-askf_live { min-height: calc(100vh - 340px); }
  [class*="st-key-askf_chart_"] { background: var(--card); padding: 1.1rem 1.2rem 0.7rem; }
  .askf-art-title, .flint-card-title { font-weight: 600; font-size: 1.06rem; }
  .stApp .st-key-askf_next { margin-top: 0.3rem; }
  .stApp [class*="st-key-askf_dig"] button { background: var(--pearl); color: var(--navy); border: 0; }
  .stApp [class*="st-key-askf_dig"] button:hover { background: #FFFFFF; color: var(--navy); }
  [class*="st-key-pick_"] button, [class*="st-key-pick_"] button * { white-space: normal !important; text-overflow: clip !important; }
  [data-testid="stPopoverBody"] [class*="st-key-pick_"] button { border-radius: 14px; }

  /* The message box stays in reach on long pages */
  .stApp [data-testid="stLayoutWrapper"]:has(> .st-key-askf_composer) { position: sticky; bottom: 0; z-index: 5; padding: 1.6rem 0 1rem; }
  .stApp [data-testid="stLayoutWrapper"]:has(> .st-key-askf_composer)::before { content: ""; position: absolute; inset: 0 calc(50% - 50vw); z-index: -1; pointer-events: none; background: linear-gradient(to top, #080D1F 78%, transparent); }
  .stApp .st-key-flint_hero [data-testid="stLayoutWrapper"]:has(> .st-key-askf_composer)::before { display: none; }
  [data-testid="stMain"] { overflow-x: hidden; }
  .stApp .st-key-flint_hero [data-testid="stLayoutWrapper"]:has(> .st-key-askf_composer) { position: static; padding: 0; }
  .st-key-askf_composer { width: 100%; }
  .block-container > div > [data-testid="stLayoutWrapper"] > .st-key-askf_composer { max-width: 860px; margin: 0 auto; background: rgba(13, 27, 57, 0.93); }

  [data-testid="stExpander"] details { background: transparent; border: 1px solid var(--line) !important; border-radius: 16px !important; }
  [data-testid="stExpander"] summary p { font-size: 0.95rem !important; color: var(--muted) !important; }
  .trace-step { font-size: 0.92rem; line-height: 1.5; padding: 0.4rem 0; color: var(--muted); }
  .trace-step strong { color: var(--text); font-weight: 600; }

  /* Dashboard */
  .flint-title { font-size: 2.1rem; font-weight: 500; letter-spacing: -0.03em; }
  .st-key-flint_board_head { padding: 1rem 0 0.2rem; }
  .st-key-flint_kpis { background: var(--glass); backdrop-filter: blur(18px); }
  [class*="st-key-flint_kpi_"] { gap: 0.1rem !important; }
  .flint-kpi span, .flint-kpi strong { display: block; }
  .flint-kpi > span:first-child { font-size: 0.95rem; color: var(--muted); }
  .flint-kpi strong { font-size: 2rem; font-weight: 500; letter-spacing: -0.03em; line-height: 1.25; }
  .flint-kpi > span:last-child { font-size: 0.92rem; }
  .stApp [class*="st-key-ask_"] button[kind="tertiary"] { min-height: 2rem; padding: 0; }
  [class*="st-key-flint_card_"] { background: var(--card); gap: 0.5rem !important; }

  @media (max-width: 1000px) {
    .stApp [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] .st-key-flint_hero) { flex-direction: column; }
    .stApp [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] .st-key-flint_hero) > [data-testid="stColumn"] { width: 100% !important; flex: 1 1 auto !important; }
    .st-key-flint_headline_side { margin-top: 0; }
  }
  @media (max-width: 640px) {
    .block-container { padding: 0.8rem 1rem 1rem !important; }
    .stApp [data-testid="stLayoutWrapper"]:has(> .st-key-flint_bar) { position: static; padding: 0; }
    .stApp [data-testid="stLayoutWrapper"]:has(> .st-key-flint_bar)::before { display: none; }
    .askf-user { scroll-margin-top: 1rem; }
    .stApp .st-key-flint_kpis [data-testid="stHorizontalBlock"]:has([class*="st-key-flint_kpi_"]) { display: grid !important; grid-template-columns: 1fr 1fr; gap: 1rem !important; }
    .stApp .st-key-flint_kpis [data-testid="stColumn"] { min-width: 0 !important; width: auto !important; }
    .stApp .st-key-flint_filters { display: grid !important; grid-template-columns: 1fr 1fr; }
    .stApp .st-key-flint_filters > *, .stApp .st-key-flint_filters [data-testid="stSelectbox"] { width: 100% !important; }
    /* In a conversation the space goes to the answer. Filters are on the dashboard. */
    .stApp [data-testid="stLayoutWrapper"]:has(> .st-key-flint_thread) ~ [data-testid="stLayoutWrapper"] .st-key-flint_filters { display: none !important; }
    .stApp .st-key-flint_thread { min-height: calc(100vh - 230px); }
  }
  @media (prefers-reduced-motion: reduce) { .stApp::before, .flint-levels i { animation: none; } }
</style>
"""
