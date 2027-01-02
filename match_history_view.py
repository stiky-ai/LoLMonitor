HISTORY_HTML = r"""
<main id="match-history-root">
    <style>
        #match-history-root {
            --mh-bg: #07111f;
            --mh-panel: #0f1b2d;
            --mh-panel-2: #14243a;
            --mh-border: #26384e;
            --mh-text: #e2e8f0;
            --mh-muted: #94a3b8;
            --mh-cyan: #22d3ee;
            --mh-win: #4ade80;
            --mh-loss: #fb7185;
            zoom: 1.75;
            width: 100%;
            min-height: calc(100vh - 180px);
            padding: clamp(12px, 2vw, 24px);
            color: var(--mh-text);
            background: radial-gradient(ellipse at top, #172b46 0, var(--mh-bg) 58%);
            font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
            container-type: inline-size;
        }
        #match-history-root * { box-sizing: border-box; }
        #match-history-root .mh-header {
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 18px;
            margin: 0 auto 16px;
            max-width: 1500px;
        }
        #match-history-root .mh-header-actions { display: flex; flex-direction: column; gap: 8px; }
        #match-history-root .mh-eyebrow {
            color: #7dd3fc;
            font-size: .72rem;
            font-weight: 800;
            letter-spacing: .16em;
            text-transform: uppercase;
        }
        #match-history-root h2 {
            margin: 6px 0;
            color: #f8fafc;
            font-size: clamp(1.7rem, 4vw, 2.5rem);
            letter-spacing: -.05em;
        }
        #match-history-root .mh-intro { margin: 0; color: var(--mh-muted); line-height: 1.5; }
        #match-history-root button,
        #match-history-root select,
        #match-history-root input {
            min-height: 38px;
            border: 1px solid var(--mh-border);
            border-radius: 9px;
            background: var(--mh-panel);
            color: var(--mh-text);
            font: inherit;
        }
        #match-history-root button { padding: 8px 12px; cursor: pointer; }
        #match-history-root input { padding: 0 10px; }
        #match-history-root button:hover { border-color: #3b82f6; background: #16263b; }
        #match-history-root button:focus-visible,
        #match-history-root select:focus-visible,
        #match-history-root input:focus-visible,
        #match-history-root a:focus-visible { outline: 2px solid var(--mh-cyan); outline-offset: 2px; }
        #match-history-root .mh-tabs { display: flex; gap: 7px; margin: 0 auto 14px; max-width: 1500px; }
        #match-history-root .mh-tabs button { color: #b6c4d5; font-weight: 750; }
        #match-history-root .mh-tabs button[aria-selected="true"] {
            border-color: #0891b2;
            background: #0e3a52;
            color: #a5f3fc;
        }
        #match-history-root .mh-mode-legend {
            display: flex; flex-wrap: wrap; align-items: center; gap: 5px 12px;
            max-width: 1500px; margin: -4px auto 9px; color: var(--mh-muted); font-size: .68rem;
        }
        #match-history-root .mh-mode-legend-title { color: #cbd5e1; font-weight: 750; }
        #match-history-root .mh-mode-legend-item {
            display: inline-flex; align-items: center; gap: 5px; padding: 3px 5px;
            border: 1px solid transparent; border-radius: 6px; background: transparent;
            font: inherit; cursor: pointer;
        }
        #match-history-root .mh-mode-legend-item[aria-pressed="true"] {
            border-color: currentColor; background: rgba(15, 27, 45, .9);
        }
        #match-history-root .mh-mode-dot { width: 8px; height: 8px; border-radius: 50%; background: currentColor; }
        #match-history-root .mh-toolbar {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
            align-items: center;
            gap: 8px;
            margin: 0 auto 12px;
            max-width: 1500px;
        }
        #match-history-root .mh-toolbar select {
            width: 100%; min-width: 0; padding: 0 8px; font-size: .82rem;
        }
        #match-history-root .mh-toolbar input {
            width: 100%; min-width: 0; padding: 0 8px; font-size: .82rem;
        }
        #match-history-root .mh-filter-panel {
            max-width: 1500px; margin: 0 auto 9px; border: 1px solid var(--mh-border);
            border-radius: 9px; background: rgba(15, 27, 45, .8);
        }
        #match-history-root .mh-filter-panel > summary {
            padding: 9px 12px; color: #bae6fd; cursor: pointer; font-size: .82rem; font-weight: 750;
        }
        #match-history-root .mh-filter-panel[open] > summary { border-bottom: 1px solid var(--mh-border); }
        #match-history-root .mh-filter-panel .mh-toolbar { margin: 0; padding: 10px; }
        #match-history-root .mh-date-filter { display: flex; min-width: 0; align-items: center; gap: 6px; }
        #match-history-root .mh-date-filter label { flex: 0 0 auto; color: var(--mh-muted); font-size: .68rem; font-weight: 750; }
        #match-history-root .mh-date-filter input { flex: 1; }
        #match-history-root .mh-champion-filter {
            position: relative; z-index: 2; flex: 0 1 380px; width: min(100%, 380px); margin: 0;
        }
        #match-history-root .mh-history-filter-row {
            display: flex; align-items: flex-start; gap: 10px; max-width: 1500px; margin: 0 auto 12px;
        }
        #match-history-root .mh-filtered-record {
            display: flex; flex: 1 1 auto; min-width: 0; min-height: 38px; align-items: center;
            justify-content: center; flex-wrap: wrap; gap: 5px; padding: 7px 12px;
            border: 1px solid var(--mh-border); border-radius: 9px; background: rgba(8, 18, 32, .88);
            color: #f8fafc; font-size: .82rem; font-weight: 800; font-variant-numeric: tabular-nums;
        }
        #match-history-root .mh-filtered-record .mh-result-count { white-space: nowrap; }
        #match-history-root .mh-filtered-record.is-error { color: #fca5a5; }
        #match-history-root .mh-filtered-record .mh-win-rate { white-space: nowrap; }
        #match-history-root .mh-champion-filter input {
            width: 100%; min-width: 0; padding: 0 38px 0 10px;
        }
        #match-history-root .mh-champion-filter-clear {
            position: absolute; top: 4px; right: 5px; min-height: 30px !important;
            padding: 0 8px !important; border: 0 !important; background: transparent !important;
            color: var(--mh-muted) !important; font-size: 1.15rem !important; line-height: 1;
        }
        #match-history-root .mh-champion-filter-clear:hover { color: var(--mh-text) !important; }
        #match-history-root .mh-champion-suggestions {
            position: absolute; z-index: 3; top: calc(100% + 5px); right: 0; left: 0;
            max-height: 300px; overflow-y: auto; border: 1px solid #334155; border-radius: 10px;
            background: #0b1524; box-shadow: 0 12px 28px rgba(0,0,0,.4);
        }
        #match-history-root .mh-champion-suggestion {
            display: flex; width: 100%; align-items: center; gap: 10px; padding: 7px 10px;
            border: 0; border-radius: 0; text-align: left;
        }
        #match-history-root .mh-champion-suggestion[aria-selected="true"] { background: #1e3a5b; }
        #match-history-root .mh-champion-suggestion img,
        #match-history-root .mh-champion-suggestion .mh-item-fallback {
            width: 34px; height: 34px; flex: 0 0 34px; border-radius: 7px; object-fit: cover;
        }
        #match-history-root .mh-champion-filter-status { margin: 5px 2px 0; color: var(--mh-muted); font-size: .72rem; }
        #match-history-root .mh-champion-filter-status.is-error { color: #fda4af; }
        #match-history-root .mh-player-filter {
            grid-column: 1 / -1; border: 1px solid var(--mh-border); border-radius: 8px;
            background: rgba(8, 18, 32, .55);
        }
        #match-history-root .mh-player-filter > summary {
            padding: 8px 10px; color: #bae6fd; cursor: pointer; font-size: .78rem; font-weight: 750;
        }
        #match-history-root .mh-player-filter[open] > summary { border-bottom: 1px solid var(--mh-border); }
        #match-history-root .mh-player-filter-body { display: grid; gap: 8px; padding: 9px; }
        #match-history-root .mh-player-selected,
        #match-history-root .mh-player-frequent { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
        #match-history-root .mh-player-chip {
            display: inline-flex; align-items: center; gap: 5px; padding: 4px 7px;
            border: 1px solid #334155; border-radius: 999px; background: #14243a;
            color: #dbeafe; font-size: .72rem;
        }
        #match-history-root .mh-player-chip.is-active { border-color: #0e7490; color: #a5f3fc; }
        #match-history-root .mh-player-chip button {
            min-height: 18px; padding: 0 2px; border: 0; background: transparent; color: #94a3b8;
            font-size: 1rem; line-height: 1;
        }
        #match-history-root .mh-player-chip button:hover { background: transparent; color: #fff; }
        #match-history-root .mh-player-input-wrap { position: relative; width: min(100%, 520px); }
        #match-history-root .mh-player-input-wrap input { width: 100%; }
        #match-history-root .mh-player-suggestions {
            position: absolute; z-index: 4; top: calc(100% + 5px); right: 0; left: 0;
            max-height: 260px; overflow-y: auto; border: 1px solid #334155; border-radius: 9px;
            background: #0b1524; box-shadow: 0 12px 28px rgba(0,0,0,.4);
        }
        #match-history-root .mh-player-suggestion {
            display: flex; width: 100%; justify-content: space-between; gap: 10px; padding: 8px 10px;
            border: 0; border-radius: 0; text-align: left;
        }
        #match-history-root .mh-player-suggestion:hover { background: #1e3a5b; }
        #match-history-root .mh-player-frequent button { min-height: 28px; padding: 4px 8px; }
        #match-history-root .mh-player-suggestion-count,
        #match-history-root .mh-player-frequent-label { color: var(--mh-muted); font-size: .68rem; }
        #match-history-root .mh-player-filter-status { margin: 0; color: var(--mh-muted); font-size: .7rem; }
        #match-history-root .mh-player-filter-status.is-error { color: #fda4af; }
        #match-history-root .mh-rank-settings {
            max-width: 1500px; margin: 0 auto 12px; padding: 9px 12px;
            border: 1px solid var(--mh-border); border-radius: 9px; background: rgba(15, 27, 45, .8);
        }
        #match-history-root .mh-rank-settings > summary { color: #bae6fd; cursor: pointer; font-size: .82rem; font-weight: 750; }
        #match-history-root .mh-rank-settings-body { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; padding-top: 9px; }
        #match-history-root .mh-rank-settings input { flex: 1 1 240px; min-width: 180px; }
        #match-history-root .mh-rank-settings select { min-width: 100px; padding: 0 9px; }
        #match-history-root .mh-rank-settings small { flex: 1 1 100%; color: var(--mh-muted); font-size: .7rem; }
        #match-history-root .mh-rank-settings a { color: #7dd3fc; }
        #match-history-root .mh-rank-settings-status { flex: 1 1 100%; color: #a5f3fc; font-size: .72rem; }
        #match-history-root .mh-rank-settings-status.is-error { color: #fda4af; }
        #match-history-root .mh-layout {
            display: block;
            max-width: 1500px;
            margin: 0 auto;
        }
        #match-history-root .mh-stats-panel {
            min-width: 0;
            border: 1px solid var(--mh-border);
            border-radius: 12px;
            background: rgba(8, 18, 32, .88);
            box-shadow: 0 12px 30px rgba(0, 0, 0, .18);
        }
        #match-history-root .mh-list { display: grid; gap: 8px; min-width: 0; }
        #match-history-root .mh-game-card {
            min-width: 0;
            overflow: hidden;
            border: 1px solid #26384e;
            border-radius: 10px;
            background: #0b1828;
        }
        #match-history-root .mh-game {
            display: grid;
            grid-template-columns: 4px minmax(92px, .95fr) 40px minmax(64px, .7fr) minmax(90px, 1fr) minmax(66px, .65fr) minmax(128px, 1.2fr) 18px 14px;
            grid-template-areas: "stripe state avatar role kda opponent meta import expand";
            gap: 8px;
            align-items: center;
            width: 100%;
            margin: 0;
            padding: 8px 12px;
            border: 0;
            border-radius: 0;
            background: transparent;
            color: var(--mh-text);
            text-align: left;
        }
        #match-history-root .mh-game.is-win { background-color: rgba(8, 96, 150, .24); }
        #match-history-root .mh-game.is-loss { background-color: rgba(150, 34, 70, .2); }
        #match-history-root .mh-game:hover { filter: brightness(1.08); }
        #match-history-root .mh-game.is-win[aria-expanded="true"] { background-color: rgba(8, 115, 170, .26); }
        #match-history-root .mh-game.is-loss[aria-expanded="true"] { background-color: rgba(170, 35, 75, .23); }
        #match-history-root .mh-result-stripe { grid-area: stripe; width: 4px; height: 100%; min-height: 46px; border-radius: 6px; background: #64748b; }
        #match-history-root .mh-game.is-win .mh-result-stripe { background: var(--mh-win); }
        #match-history-root .mh-game.is-loss .mh-result-stripe { background: var(--mh-loss); }
        #match-history-root .mh-expand-indicator {
            grid-area: expand;
            width: 8px; height: 8px; border-right: 2px solid #94a3b8; border-bottom: 2px solid #94a3b8;
            transform: rotate(45deg); transition: transform .16s ease;
        }
        #match-history-root .mh-game[aria-expanded="true"] .mh-expand-indicator { transform: rotate(225deg); }
        #match-history-root .mh-champion-avatar {
            width: 44px; height: 44px; border: 1px solid #64748b; border-radius: 50%;
            object-fit: cover; background: #0f172a;
        }
        #match-history-root .mh-game-state { grid-area: state; display: flex; flex-direction: column; align-items: flex-start; gap: 2px; min-width: 0; }
        #match-history-root .mh-game-champion { grid-area: avatar; width: 40px; height: 40px; }
        #match-history-root .mh-game-role { grid-area: role; display: flex; align-items: center; gap: 5px; min-width: 0; }
        #match-history-root .mh-game-role-icons { display: inline-flex; align-items: center; gap: 3px; flex: 0 0 auto; }
        #match-history-root .mh-game-role .mh-role-icon { flex: 0 0 21px; }
        #match-history-root .mh-game-role .mh-role-icon-secondary { width: 15px; height: 15px; flex-basis: 15px; }
        #match-history-root .mh-game-role-name { overflow: hidden; color: #cbd5e1; font-size: .72rem; text-overflow: ellipsis; white-space: nowrap; }
        #match-history-root .mh-game-role-missing .mh-game-role-name { display: inline; color: var(--mh-muted); }
        #match-history-root .mh-result { font-size: .74rem; font-weight: 800; letter-spacing: .04em; }
        #match-history-root .is-win .mh-result { color: var(--mh-win); }
        #match-history-root .is-loss .mh-result { color: var(--mh-loss); }
        #match-history-root .mh-mode,
        #match-history-root .mh-muted { overflow: hidden; color: var(--mh-muted); font-size: .76rem; text-overflow: ellipsis; white-space: nowrap; }
        #match-history-root .mh-mode-ranked { color: #fbbf24; }
        #match-history-root .mh-mode-normal { color: #60a5fa; }
        #match-history-root .mh-mode-aram { color: #22d3ee; }
        #match-history-root .mh-mode-arena { color: #d8b4fe; }
        #match-history-root .mh-mode-other { color: #cbd5e1; }
        #match-history-root .mh-mode { font-size: .8rem; font-weight: 700; }
        #match-history-root .mh-game-kda { grid-area: kda; color: #f8fafc; font-size: .88rem; font-weight: 800; text-align: center; white-space: nowrap; }
        #match-history-root .mh-game-opponent { grid-area: opponent; display: flex; align-items: center; justify-content: center; gap: 7px; min-width: 66px; }
        #match-history-root .mh-game-vs { color: #aebed0; font-size: .76rem; font-weight: 750; }
        #match-history-root .mh-game-meta { grid-area: meta; display: flex; flex-direction: column; align-items: flex-end; gap: 4px; min-width: 0; color: var(--mh-muted); font-size: .8rem; text-align: right; }
        #match-history-root .mh-game-date-time { display: flex; align-items: center; justify-content: flex-end; gap: 4px; white-space: nowrap; }
        #match-history-root .mh-date-time-separator { color: #64748b; }
        #match-history-root .mh-role-icon {
            width: 21px; height: 21px; border: 1px solid #334155; border-radius: 6px; object-fit: cover;
            background: #0b1422;
        }
        #match-history-root .mh-opponent-icon { width: 40px; height: 40px; border: 1px solid #64748b; border-radius: 50%; object-fit: cover; background: #0b1422; }
        #match-history-root .mh-game-opponent-portrait { position: relative; display: block; width: 40px; height: 40px; flex: 0 0 40px; }
        #match-history-root .mh-opponent-role-icons {
            position: absolute; right: -3px; bottom: -3px; display: flex; align-items: flex-end; gap: 1px;
            padding: 1px; border: 1px solid #334155; border-radius: 5px; background: #0b1422;
        }
        #match-history-root .mh-opponent-role-icons .mh-role-icon { width: 14px; height: 14px; border: 0; border-radius: 3px; }
        #match-history-root .mh-opponent-role-icons .mh-role-icon-secondary { width: 11px; height: 11px; }
        #match-history-root .mh-import-info {
            grid-area: import; display: grid; width: 17px; height: 17px; place-items: center; align-self: center;
            border: 1px solid #64748b; border-radius: 50%; color: #cbd5e1; font-size: .65rem;
            font-weight: 800; line-height: 1; cursor: help;
        }
        #match-history-root .mh-kda-kill { color: #4ade80; }
        #match-history-root .mh-kda-death { color: #fb7185; }
        #match-history-root .mh-kda-assist { color: #fb923c; }
        #match-history-root .mh-kda-separator { color: #94a3b8; }
        #match-history-root .mh-team-summary { display: inline-flex; align-items: center; gap: 4px; }
        #match-history-root .mh-team-kda { white-space: nowrap; }
        #match-history-root .mh-detail { min-width: 0; padding: 8px 10px 10px; }
        #match-history-root .mh-inline-detail { border-top: 1px solid var(--mh-border); background: rgba(8, 18, 32, .62); }
        #match-history-root .mh-summary-strip { display: flex; flex-wrap: wrap; gap: 5px; padding: 2px 0 6px; }
        #match-history-root .mh-pill {
            padding: 3px 7px; border: 1px solid #26384e; border-radius: 7px;
            background: rgba(15, 27, 45, .8); color: #cbd5e1; font-size: .68rem;
        }
        #match-history-root .mh-repair-button {
            min-height:27px; padding:3px 8px; border:1px solid #475569; border-radius:7px;
            background:#16263b; color:#cbd5e1; font:inherit; font-size:.68rem; cursor:pointer;
        }
        #match-history-root .mh-repair-button:hover { border-color:#38bdf8; color:#e0f2fe; }
        #match-history-root .mh-repair-button:disabled { opacity:.6; cursor:wait; }
        #match-history-root .mh-gold-column { color:#eab308; }
        #match-history-root .mh-number.mh-gold-column strong { color:#facc15; }
        #match-history-root .mh-team-summary .mh-gold-total { color:#facc15; }
        #match-history-root .mh-team { margin-top: 10px; overflow: hidden; border: 1px solid #26384e; border-radius: 10px; }
        #match-history-root .mh-team-head {
            display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 4px 10px; padding: 7px 9px;
            background: #10233a; color: #cbd5e1; font-size: .76rem; font-weight: 800;
        }
        #match-history-root .mh-team.is-blue .mh-team-head { color: #93c5fd; }
        #match-history-root .mh-team.is-red .mh-team-head { color: #fda4af; }
        #match-history-root .mh-player {
            display: grid;
            grid-template-columns: minmax(0, 1.25fr) minmax(58px, .6fr) minmax(0, 1.5fr) minmax(64px, .65fr) minmax(56px, .55fr) minmax(100px, 1.25fr) 54px;
            gap: 5px; align-items: center; padding: 6px 8px; border-top: 1px solid rgba(38, 56, 78, .7);
        }
        #match-history-root .mh-player:first-of-type { border-top: 0; }
        #match-history-root .mh-player.is-local { background: rgba(148, 163, 184, .08); }
        #match-history-root .mh-team.is-blue .mh-player.is-local { background: rgba(59, 130, 246, .11); }
        #match-history-root .mh-team.is-red .mh-player.is-local { background: rgba(225, 29, 72, .10); }
        #match-history-root .mh-player-header {
            color: #94a3b8; font-size: .64rem; font-weight: 800; letter-spacing: .05em;
            text-transform: uppercase; background: rgba(15, 27, 45, .55);
        }
        #match-history-root .mh-player-header > span { min-width: 0; }
        #match-history-root .mh-player-person { display: flex; align-items: center; gap: 7px; min-width: 0; }
        #match-history-root .mh-player-portrait { position: relative; display: block; width: 38px; height: 38px; flex: 0 0 38px; }
        #match-history-root .mh-player-portrait > .mh-champion-avatar { position: absolute; top: 0; left: 0; width: 32px; height: 32px; }
        #match-history-root .mh-player-role-icons {
            position: absolute; right: 0; bottom: 0; display: flex; align-items: flex-end; gap: 1px;
            padding: 1px; border: 1px solid #334155; border-radius: 5px; background: #0b1422;
        }
        #match-history-root .mh-player-role-icons .mh-role-icon { width: 15px; height: 15px; border: 0; border-radius: 3px; }
        #match-history-root .mh-player-role-icons .mh-role-icon-secondary { width: 12px; height: 12px; }
        #match-history-root .mh-player-copy { min-width: 0; }
        #match-history-root .mh-player-copy strong {
            display: block; overflow: hidden; color: #f1f5f9; font-size: .77rem;
            text-overflow: ellipsis; white-space: nowrap;
        }
        #match-history-root .mh-player-copy span { color: var(--mh-muted); font-size: .7rem; }
        #match-history-root .mh-player-copy .mh-rank-badge {
            display: inline-flex; align-items: center; gap: 3px; margin-top: 1px;
            font-size: .74rem; font-weight: 800; line-height: 1.1; white-space: nowrap;
        }
        #match-history-root .mh-player-copy .mh-rank-missing {
            display: block; margin-top: 1px; color: var(--mh-muted); font-size: .65rem;
        }
        #match-history-root .mh-rank-badge { display: inline-flex; align-items: center; gap: 3px; min-width: 0; }
        /* Rank emblem assets have oversized transparent canvases; crop them inside this frame. */
        #match-history-root .mh-rank-emblem-frame {
            position: relative; display: block; width: 24px; height: 24px; flex: 0 0 24px; overflow: hidden;
        }
        #match-history-root .mh-rank-emblem {
            position: absolute; top: 50%; left: 50%; width: 500%; max-width: none; height: auto;
            transform: translate(-50%, -50%);
        }
        #match-history-root .mh-rank-label { overflow: hidden; font-size: .76rem; font-weight: 800; text-overflow: ellipsis; white-space: nowrap; }
        #match-history-root .mh-player-copy .mh-rank-emblem-frame { width: 20px; height: 20px; flex-basis: 20px; }
        #match-history-root .mh-player-copy .mh-rank-label { font-size: .74rem; }
        #match-history-root .mh-rank-average { gap: 3px; }
        #match-history-root .mh-rank-average .mh-rank-emblem-frame { width: 22px; height: 22px; flex-basis: 22px; }
        #match-history-root .mh-rank-average .mh-rank-label { font-size: .76rem; }
        #match-history-root .mh-rank-provenance { color: #94a3b8; font-size: .6rem; font-weight: 650; }
        #match-history-root .mh-game-duration-rank { display: flex; align-items: center; gap: 7px; }
        #match-history-root .mh-game-duration-rank .mh-duration { white-space: nowrap; }
        #match-history-root .mh-player-kda { color: #e2e8f0; font-size: .75rem; font-weight: 750; white-space: nowrap; }
        #match-history-root .mh-build { display: flex; flex-wrap: wrap; align-items: center; gap: 2px; min-width: 0; }
        #match-history-root .mh-build-separator { padding: 0 1px; color: #64748b; font-size: .68rem; line-height: 1; }
        #match-history-root .mh-item {
            width: 21px; height: 21px; border: 1px solid #475569; border-radius: 4px;
            object-fit: cover; background: #0f172a;
        }
        #match-history-root .mh-item-fallback {
            display: grid; width: 21px; height: 21px; place-items: center; border: 1px solid #475569;
            border-radius: 5px; background: #0f172a; color: #94a3b8; font-size: .6rem;
        }
        #match-history-root .mh-augment-tag {
            padding: 3px 5px; border: 1px solid #7e22ce; border-radius: 5px;
            background: rgba(88, 28, 135, .3); color: #e9d5ff; font-size: .62rem;
        }
        #match-history-root .mh-augment-icon {
            width: 21px; height: 21px; border: 1px solid #7e22ce; border-radius: 4px;
            object-fit: cover; background: #211134;
        }
        #match-history-root .mh-number { min-width: 0; color: #cbd5e1; font-size: .68rem; line-height: 1.35; }
        #match-history-root .mh-number strong { display: block; color: #f8fafc; font-variant-numeric: tabular-nums; }
        #match-history-root .mh-damage { min-width: 0; }
        #match-history-root .mh-damage-label { display: flex; align-items: baseline; justify-content: space-between; flex-wrap: wrap; gap: 1px 5px; color: #e2e8f0; font-size: .67rem; font-variant-numeric: tabular-nums; }
        #match-history-root .mh-damage-label > * { min-width: 0; }
        #match-history-root .mh-damage-label > span { color: #aebed0; font-size: .62rem; }
        #match-history-root .mh-damage-track { display: block; width: 100%; height: 7px; margin-top: 4px; overflow: hidden; border-radius: 999px; background: #243449; }
        #match-history-root .mh-damage-fill { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #1d4ed8, #60a5fa); }
        #match-history-root .mh-team.is-red .mh-damage-fill { background: linear-gradient(90deg, #be123c, #fb7185); }
        #match-history-root .mh-advanced { margin: 0; min-width: 0; }
        #match-history-root .mh-player > .mh-advanced { grid-column: 7; grid-row: 1; }
        #match-history-root .mh-player > .mh-advanced[open] { grid-column: 1 / -1; grid-row: 2; }
        #match-history-root .mh-advanced > summary { color: #7dd3fc; cursor: pointer; font-size: .68rem; font-weight: 750; white-space: nowrap; }
        #match-history-root .mh-inline-detail > .mh-advanced { margin-top: 7px; }
        #match-history-root .mh-advanced-body { padding: 6px 0 2px; }
        #match-history-root .mh-stat-group + .mh-stat-group { margin-top: 10px; }
        #match-history-root .mh-stat-group h4 { margin: 0 0 5px; color: #cbd5e1; font-size: .73rem; }
        #match-history-root .mh-advanced-player { margin: 8px 0; padding: 9px; border: 1px solid #26384e; border-radius: 8px; background: #0a1626; }
        #match-history-root .mh-advanced-player h4 { margin: 0 0 7px; color: #cbd5e1; font-size: .8rem; }
        #match-history-root .mh-stat-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 5px; }
        #match-history-root .mh-stat-entry { min-width: 0; padding: 5px 7px; border-radius: 5px; background: #111f31; }
        #match-history-root .mh-stat-entry span { display: block; overflow-wrap: anywhere; color: var(--mh-muted); font-size: .65rem; }
        #match-history-root .mh-stat-entry strong { display: block; overflow-wrap: anywhere; color: #e2e8f0; font-size: .72rem; font-weight: 650; }
        #match-history-root .mh-stats-panel { max-width: 1500px; margin: 0 auto; padding: clamp(12px, 2vw, 20px); }
        #match-history-root .mh-stat-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 9px; }
        #match-history-root .mh-rewind {
            display: flex; align-items: center; gap: 12px; margin-bottom: 12px; padding: 14px;
            border: 1px solid #155e75; border-radius: 10px;
            background: linear-gradient(110deg, rgba(8, 47, 73, .78), rgba(15, 27, 45, .92));
        }
        #match-history-root .mh-rewind .mh-champion-avatar { width: 52px; height: 52px; }
        #match-history-root .mh-rewind strong { display: block; color: #a5f3fc; font-size: 1rem; }
        #match-history-root .mh-rewind span { display: block; margin-top: 3px; color: #cbd5e1; font-size: .8rem; }
        #match-history-root .mh-rewind .mh-win-rate { display: inline; color: var(--mh-win-rate-color, #cbd5e1); margin-top: 0; }
        #match-history-root .mh-stat-card { padding: 13px; border: 1px solid #26384e; border-radius: 9px; background: #0d1a2b; }
        #match-history-root .mh-stat-card span { display: block; color: var(--mh-muted); font-size: .75rem; }
        #match-history-root .mh-stat-card strong { display: block; margin-top: 5px; color: #f8fafc; font-size: 1.35rem; font-variant-numeric: tabular-nums; }
        #match-history-root .mh-stat-card.is-win strong { color: var(--mh-win); }
        #match-history-root .mh-stat-card.is-loss strong { color: var(--mh-loss); }
        #match-history-root .mh-stat-columns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-top: 12px; }
        #match-history-root .mh-stat-section { padding: 12px; border: 1px solid #26384e; border-radius: 9px; background: #0d1a2b; }
        #match-history-root .mh-stat-section h3 { margin: 0 0 10px; color: #bae6fd; font-size: .95rem; }
        #match-history-root .mh-stat-row {
            display: grid; width: 100%; grid-template-columns: minmax(0, 180px) minmax(60px, 1fr) 108px;
            align-items: center; gap: 8px; margin: 8px 0; color: #cbd5e1; font-size: .78rem;
        }
        #match-history-root .mh-stat-row-label {
            display: flex; min-width: 0; align-items: center; gap: 8px; overflow: hidden;
            color: inherit; text-align: left; text-overflow: ellipsis; white-space: nowrap;
        }
        #match-history-root button.mh-stat-row-label {
            padding: 0; border: 0; background: transparent; font: inherit; cursor: pointer;
        }
        #match-history-root button.mh-stat-row-label:hover { background: transparent; color: #a5f3fc; }
        #match-history-root .mh-stat-row-label > span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        #match-history-root .mh-stat-row .mh-champion-avatar { width: 28px; height: 28px; }
        #match-history-root .mh-stat-row strong { color: #f8fafc; text-align: right; white-space: nowrap; }
        #match-history-root .mh-stat-meter { width: 100%; min-width: 0; height: 8px; overflow: hidden; border-radius: 99px; background: #243449; }
        #match-history-root .mh-stat-meter i { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #0891b2, #67e8f9); }
        #match-history-root .mh-stat-controls { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 12px; }
        #match-history-root .mh-stat-controls label { display: grid; min-width: min(100%, 210px); gap: 4px; color: var(--mh-muted); font-size: .7rem; font-weight: 750; }
        #match-history-root .mh-stat-controls select { width: 100%; }
        #match-history-root .mh-stat-controls input { width: 100%; }
        #match-history-root .mh-stat-controls .mh-stat-sort { flex: 1 1 220px; }
        #match-history-root .mh-stat-controls .mh-stat-search { flex: 2 1 260px; }
        #match-history-root .mh-augment-stat { margin: 8px 0; }
        #match-history-root .mh-augment-stat > summary { list-style: none; cursor: pointer; }
        #match-history-root .mh-augment-stat > summary::-webkit-details-marker { display: none; }
        #match-history-root .mh-augment-stat[open] > summary { color: #e0f2fe; }
        #match-history-root .mh-augment-icon-large {
            width: 28px; height: 28px; flex: 0 0 28px; border: 1px solid #475569; border-radius: 6px;
            object-fit: cover; background: #0f172a;
        }
        #match-history-root .mh-augment-detail-list { padding: 2px 0 2px 15px; border-left: 1px solid #334155; margin: 7px 0 0 12px; }
        #match-history-root .mh-stat-empty { padding: 18px 10px; color: var(--mh-muted); text-align: center; }
        #match-history-root .mh-account-record { max-width: 1500px; margin: 0 auto 12px; padding: 12px; }
        #match-history-root .mh-account-record > h3 { margin: 0 0 10px; color: #bae6fd; font-size: .95rem; }
        #match-history-root.mh-stats-active #mh-account-record { display: none; }
        #match-history-root.mh-stats-active #mh-result,
        #match-history-root.mh-stats-active #mh-player-filter { display: none; }
        #match-history-root.mh-aram-stats-active #mh-mode { display: none; }
        #match-history-root .mh-record-details { margin-top: 10px; border-top: 1px solid var(--mh-border); }
        #match-history-root .mh-record-details > summary { padding: 9px 2px 2px; color: #7dd3fc; cursor: pointer; font-size: .78rem; font-weight: 750; }
        #match-history-root .mh-record-details > summary:focus-visible { outline: 2px solid #38bdf8; outline-offset: 3px; }
        #match-history-root .mh-record-details-body > .mh-stat-section { margin-top: 10px; }
        #match-history-root .mh-record-modes { display: grid; gap: 8px; }
        #match-history-root .mh-record-mode {
            padding: 9px; border: 1px solid #26384e; border-radius: 8px; background: rgba(8, 18, 32, .55);
        }
        #match-history-root .mh-record-mode h4 { margin: 0 0 7px; color: #cbd5e1; font-size: .78rem; }
        #match-history-root .mh-record-mode-cards {
            display: grid; grid-template-columns: repeat(auto-fit, minmax(100px, 1fr)); gap: 6px;
        }
        #match-history-root .mh-record-mode-card {
            min-width: 0; padding: 7px 9px; border: 1px solid #26384e; border-radius: 7px; background: #0d1a2b;
        }
        #match-history-root .mh-record-mode-card span {
            display: block; color: var(--mh-muted); font-size: .64rem;
        }
        #match-history-root .mh-record-mode-card strong {
            display: block; margin-top: 3px; color: #f8fafc; font-size: .95rem; font-variant-numeric: tabular-nums;
        }
        #match-history-root .mh-record-mode-card.is-win strong { color: var(--mh-win); }
        #match-history-root .mh-record-mode-card.is-loss strong { color: var(--mh-loss); }
        #match-history-root .mh-record-mode-card .mh-win-rate { display: inline; font-size: inherit; }
        #match-history-root .mh-result-count.is-win { color: var(--mh-win); }
        #match-history-root .mh-result-count.is-loss { color: var(--mh-loss); }
        #match-history-root .mh-win-rate { display: inline; color: var(--mh-win-rate-color, inherit); font-variant-numeric: tabular-nums; white-space: nowrap; }
        #match-history-root .mh-stat-card .mh-win-rate { display: inline; color: var(--mh-win-rate-color, #f8fafc); font-size: inherit; }
        #match-history-root .mh-status { min-height: 22px; max-width: 1500px; margin: 0 auto 7px; color: #a5f3fc; font-size: .82rem; }
        #match-history-root .mh-status:empty { display: none; }
        #match-history-root .mh-status.is-error { color: #fca5a5; }
        #match-history-root .mh-empty { padding: 30px 16px; color: var(--mh-muted); text-align: center; line-height: 1.6; }
        #match-history-root .mh-load-more { display: block; margin: 10px auto 0; }
        #match-history-root .mh-hidden { display: none !important; }
        @container (max-width: 1050px) {
            #match-history-root .mh-player { grid-template-columns: minmax(0, 1.15fr) minmax(58px, .6fr) minmax(0, 1.4fr) minmax(62px, .65fr) minmax(54px, .55fr) minmax(85px, 1.1fr) 52px; gap: 4px; padding: 6px; }
            #match-history-root .mh-item,
            #match-history-root .mh-item-fallback,
            #match-history-root .mh-augment-icon { width: 20px; height: 20px; }
            #match-history-root .mh-player-portrait { width: 34px; height: 34px; flex-basis: 34px; }
            #match-history-root .mh-player-portrait > .mh-champion-avatar { width: 30px; height: 30px; }
        }
        @container (max-width: 700px) {
            #match-history-root .mh-toolbar { grid-template-columns: repeat(2, minmax(0, 1fr)); }
            #match-history-root .mh-history-filter-row { flex-direction: column; gap: 7px; }
            #match-history-root .mh-champion-filter { width: min(100%, 380px); flex-basis: auto; }
            #match-history-root .mh-filtered-record { width: 100%; }
            #match-history-root .mh-rank-emblem-frame { width: 22px; height: 22px; flex-basis: 22px; }
            #match-history-root .mh-player-copy .mh-rank-emblem-frame,
            #match-history-root .mh-rank-average .mh-rank-emblem-frame { width: 20px; height: 20px; flex-basis: 20px; }
            #match-history-root .mh-header { align-items: flex-start; flex-direction: column; }
            #match-history-root .mh-game {
                grid-template-columns: 4px minmax(0, 1fr) 34px minmax(0, 1fr) minmax(128px, 1.2fr) 18px 10px;
                grid-template-areas: "stripe state avatar role meta import expand" "stripe kda kda opponent meta import expand";
                gap: 5px 7px;
                padding: 7px 8px;
            }
            #match-history-root .mh-game-champion { width: 34px; height: 34px; }
            #match-history-root .mh-game-role-name { display: none; }
            #match-history-root .mh-opponent-icon { width: 34px; height: 34px; }
            #match-history-root .mh-game-opponent-portrait { width: 34px; height: 34px; flex-basis: 34px; }
            #match-history-root .mh-opponent-role-icons { right: -2px; bottom: -2px; }
            #match-history-root .mh-game-kda { justify-self: start; font-size: .8rem; text-align: left; }
            #match-history-root .mh-game-opponent { justify-content: flex-start; min-width: 58px; }
            #match-history-root .mh-game-meta { grid-row: 1 / span 2; align-self: center; font-size: .75rem; }
            #match-history-root .mh-player {
                grid-template-columns: minmax(0, 1fr) auto auto;
                grid-template-areas: "person kda more" "build build build" "gold cs damage";
                gap: 5px 8px;
                padding: 7px;
            }
            #match-history-root .mh-player-person { grid-area: person; }
            #match-history-root .mh-player-kda { grid-area: kda; }
            #match-history-root .mh-build { grid-area: build; }
            #match-history-root .mh-gold-column { grid-area: gold; }
            #match-history-root .mh-cs-column { grid-area: cs; }
            #match-history-root .mh-damage { grid-area: damage; }
            #match-history-root .mh-player > .mh-advanced { grid-area: more; }
            #match-history-root .mh-player > .mh-advanced[open] { grid-area: auto; grid-column: 1 / -1; grid-row: 4; }
            #match-history-root .mh-player-header { display: none; }
            #match-history-root .mh-team { overflow: visible; }
            #match-history-root .mh-team-head { border-radius: 8px 8px 0 0; }
            #match-history-root .mh-player-portrait { width: 32px; height: 32px; flex-basis: 32px; }
            #match-history-root .mh-player-portrait > .mh-champion-avatar { width: 28px; height: 28px; }
            #match-history-root .mh-item,
            #match-history-root .mh-item-fallback,
            #match-history-root .mh-augment-icon { width: 19px; height: 19px; }
            #match-history-root .mh-stat-columns { grid-template-columns: 1fr; }
        }
        @container (max-width: 430px) {
            #match-history-root .mh-toolbar select { font-size: .76rem; padding: 0 6px; }
            #match-history-root .mh-stat-row { grid-template-columns: minmax(0, 105px) minmax(32px, 1fr) 88px; gap: 6px; font-size: .7rem; }
            #match-history-root .mh-stat-row-label { gap: 5px; }
            #match-history-root .mh-stat-row .mh-champion-avatar,
            #match-history-root .mh-augment-icon-large { width: 24px; height: 24px; flex-basis: 24px; }
            #match-history-root .mh-rank-emblem-frame { width: 20px; height: 20px; flex-basis: 20px; }
            #match-history-root .mh-player-copy .mh-rank-emblem-frame,
            #match-history-root .mh-rank-average .mh-rank-emblem-frame { width: 18px; height: 18px; flex-basis: 18px; }
            #match-history-root .mh-game { gap: 4px 5px; padding: 7px 5px; }
            #match-history-root .mh-game-meta { font-size: .7rem; }
            #match-history-root .mh-player { gap: 5px 6px; padding: 6px; }
            #match-history-root .mh-player-person .mh-champion-avatar { width: 26px; height: 26px; flex-basis: 26px; }
            #match-history-root .mh-item,
            #match-history-root .mh-item-fallback,
            #match-history-root .mh-augment-icon { width: 18px; height: 18px; }
            #match-history-root .mh-number { font-size: .64rem; overflow-wrap: anywhere; }
            #match-history-root .mh-damage-label { justify-content: flex-start; gap: 1px 5px; }
            #match-history-root .mh-damage-label > span { font-size: .58rem; }
        }
        @media (max-width: 560px) {
            #match-history-root { zoom: 1; padding: 10px 8px; }
            #match-history-root .mh-tabs { flex-wrap: wrap; }
            #match-history-root .mh-tabs button { flex: 1 1 calc(50% - 4px); min-height: 44px; padding: 8px 7px; }
            #match-history-root .mh-toolbar select,
            #match-history-root .mh-toolbar input,
            #match-history-root .mh-header-actions button,
            #match-history-root .mh-load-more { min-height: 44px; }
        }
    </style>
    <header class="mh-header">
        <div>
            <div class="mh-eyebrow">League of Legends · compte local</div>
            <h2>Historique</h2>
            <p class="mh-intro">Tes parties enregistrées automatiquement après leur fin.</p>
        </div>
        <div class="mh-header-actions">
            <button id="mh-import-lcu" type="button">Importer les parties du client</button>
            <button id="mh-refresh" type="button">Actualiser</button>
        </div>
    </header>
    <div class="mh-tabs" role="tablist" aria-label="Vues de l’historique">
        <button id="mh-tab-history" type="button" role="tab" aria-selected="true">Parties</button>
        <button id="mh-tab-stats" type="button" role="tab" aria-selected="false">Statistiques</button>
    </div>
    <section id="mh-account-record" class="mh-stats-panel mh-account-record" aria-label="Bilan cumulé du compte"></section>
    <p id="mh-status" class="mh-status" role="status" aria-live="polite">Chargement de l’historique…</p>
    <p id="mh-collector-status" class="mh-status" role="status" aria-live="polite"></p>
    <details class="mh-rank-settings">
        <summary>Classements des joueurs · client et API Riot</summary>
        <div class="mh-rank-settings-body">
            <input id="mh-rank-api-key" type="password" autocomplete="off" spellcheck="false"
                   aria-label="Clé Riot Developer" placeholder="Clé Riot Developer">
            <select id="mh-rank-region" aria-label="Région Riot">
                <option value="euw1">EUW1</option>
                <option value="eun1">EUN1</option>
                <option value="na1">NA1</option>
                <option value="br1">BR1</option>
                <option value="jp1">JP1</option>
                <option value="kr">KR</option>
                <option value="la1">LA1</option>
                <option value="la2">LA2</option>
                <option value="oc1">OC1</option>
                <option value="tr1">TR1</option>
                <option value="ru">RU</option>
                <option value="ph2">PH2</option>
                <option value="sg2">SG2</option>
                <option value="th2">TH2</option>
                <option value="tw2">TW2</option>
                <option value="vn2">VN2</option>
            </select>
            <button id="mh-rank-save" type="button">Tester et enregistrer</button>
            <button id="mh-rank-clear" type="button">Effacer la clé</button>
            <button id="mh-rank-enrich" type="button">Compléter les anciennes parties · rang actuel</button>
            <small>
                Le client LoL est utilisé en priorité. La clé Riot est facultative et conservée localement.
                Les joueurs sans rang ou non classés sont exclus des moyennes. Les rangs des anciennes parties
                sont les rangs actuels.
                <a href="https://developer.riotgames.com/" target="_blank" rel="noopener noreferrer">Obtenir une clé Riot Developer</a>.
            </small>
            <span id="mh-rank-settings-status" class="mh-rank-settings-status" role="status" aria-live="polite"></span>
        </div>
    </details>
    <details class="mh-filter-panel">
        <summary>Filtres de l’historique et des statistiques</summary>
        <div class="mh-toolbar">
            <select id="mh-account" aria-label="Compte de l’historique"></select>
            <select id="mh-period" aria-label="Période">
                <option value="">Toutes les périodes</option>
                <option value="7">7 derniers jours</option>
                <option value="30">30 derniers jours</option>
                <option value="90">90 derniers jours</option>
            </select>
            <select id="mh-segment" aria-label="Segment classé">
                <option value="">Tous les segments</option>
            </select>
            <div class="mh-date-filter">
                <label for="mh-start-date">Début</label>
                <input id="mh-start-date" type="date" aria-label="Date de début">
            </div>
            <div class="mh-date-filter">
                <label for="mh-end-date">Fin</label>
                <input id="mh-end-date" type="date" aria-label="Date de fin">
            </div>
            <select id="mh-mode" aria-label="Mode de jeu">
                <option value="all">Tous les modes</option>
                <option value="ranked_solo">Classé · Solo/Duo</option>
                <option value="ranked_flex">Classé · Flex</option>
                <option value="normal_draft">Classique · Draft</option>
                <option value="normal_blind">Classique · Aveugle</option>
                <option value="aram">ARAM</option>
                <option value="aram_chaos">ARAM Mayhem</option>
                <option value="arena">Arena</option>
                <option value="practice_tool">Outil d’entraînement</option>
                <option value="other">Autres modes</option>
            </select>
            <select id="mh-result" aria-label="Résultat">
                <option value="all">Victoires et défaites</option>
                <option value="WIN">Victoires</option>
                <option value="LOSS">Défaites</option>
            </select>
            <details id="mh-player-filter" class="mh-player-filter">
                <summary id="mh-player-filter-summary">Joueurs de la partie</summary>
                <div class="mh-player-filter-body">
                    <div id="mh-player-selected" class="mh-player-selected" aria-label="Joueurs sélectionnés"></div>
                    <div class="mh-player-input-wrap">
                        <input id="mh-player-search" type="search" autocomplete="off"
                               placeholder="Ajouter un joueur…" aria-label="Ajouter un joueur au filtre"
                               aria-autocomplete="list" aria-controls="mh-player-suggestions" aria-expanded="false">
                        <div id="mh-player-suggestions" class="mh-player-suggestions" role="listbox" hidden></div>
                    </div>
                    <div id="mh-player-frequent" class="mh-player-frequent" aria-label="Partenaires les plus fréquents"></div>
                    <p id="mh-player-filter-status" class="mh-player-filter-status" role="status" aria-live="polite"></p>
                </div>
            </details>
        </div>
    </details>
    <section id="mh-history-screen">
        <div class="mh-history-filter-row">
            <div class="mh-champion-filter">
                <input id="mh-champion-search" type="search" autocomplete="off"
                       placeholder="Filtrer par champion joué…" aria-label="Filtrer par champion joué"
                       aria-autocomplete="list" aria-controls="mh-champion-suggestions" aria-expanded="false">
                <button id="mh-champion-clear" class="mh-champion-filter-clear" type="button"
                        aria-label="Effacer le filtre champion" title="Effacer le filtre champion" hidden>×</button>
                <div id="mh-champion-suggestions" class="mh-champion-suggestions" role="listbox" hidden></div>
                <p id="mh-champion-filter-status" class="mh-champion-filter-status" role="status" aria-live="polite" hidden></p>
            </div>
            <div id="mh-filtered-record" class="mh-filtered-record" role="status" aria-live="polite">
                Calcul du bilan filtré…
            </div>
        </div>
        <div class="mh-mode-legend" aria-label="Légende des modes de jeu">
            <span class="mh-mode-legend-title">Modes :</span>
            <button type="button" class="mh-mode-legend-item mh-mode-ranked" data-mode-group="ranked" aria-label="Filtrer les parties classées" aria-pressed="false"><i class="mh-mode-dot" aria-hidden="true"></i>Classé</button>
            <button type="button" class="mh-mode-legend-item mh-mode-normal" data-mode-group="normal" aria-label="Filtrer les parties classiques" aria-pressed="false"><i class="mh-mode-dot" aria-hidden="true"></i>Classique</button>
            <button type="button" class="mh-mode-legend-item mh-mode-aram" data-mode-group="aram" aria-label="Filtrer les parties ARAM" aria-pressed="false"><i class="mh-mode-dot" aria-hidden="true"></i>ARAM</button>
            <button type="button" class="mh-mode-legend-item mh-mode-arena" data-mode-group="arena" aria-label="Filtrer les parties Arena" aria-pressed="false"><i class="mh-mode-dot" aria-hidden="true"></i>Arena</button>
            <button type="button" class="mh-mode-legend-item mh-mode-other" data-mode-group="other" aria-label="Filtrer les autres parties" aria-pressed="false"><i class="mh-mode-dot" aria-hidden="true"></i>Autre</button>
        </div>
        <div class="mh-layout">
            <aside id="mh-games" class="mh-list" aria-label="Liste des parties"></aside>
        </div>
        <button id="mh-more" class="mh-load-more mh-hidden" type="button">Charger plus de parties</button>
    </section>
    <section id="mh-stats-screen" class="mh-stats-panel mh-hidden" aria-label="Statistiques du compte">
        <div id="mh-stats-nav" class="mh-tabs" role="tablist" aria-label="Types de statistiques">
            <button type="button" role="tab" data-stats-mode="rewind" aria-selected="true">Synthèse · Rewind</button>
            <button type="button" role="tab" data-stats-mode="champions" aria-selected="false">Champions</button>
            <button type="button" role="tab" data-stats-mode="augments" aria-selected="false">ARAM Mayhem</button>
        </div>
        <div id="mh-stats-content"></div>
    </section>
    <script>
        (() => {
            const root = document.getElementById("match-history-root");
            if (!root) return;
            const version = "__DD_VERSION__";
            const listNode = root.querySelector("#mh-games");
            const statsNode = root.querySelector("#mh-stats-screen");
            const statsContentNode = root.querySelector("#mh-stats-content");
            const statsNavButtons = [...root.querySelectorAll("#mh-stats-nav [data-stats-mode]")];
            const accountRecordNode = root.querySelector("#mh-account-record");
            const statusNode = root.querySelector("#mh-status");
            const collectorStatusNode = root.querySelector("#mh-collector-status");
            const importButton = root.querySelector("#mh-import-lcu");
            const rankSettingsStatusNode = root.querySelector("#mh-rank-settings-status");
            const accountSelect = root.querySelector("#mh-account");
            const periodSelect = root.querySelector("#mh-period");
            const segmentSelect = root.querySelector("#mh-segment");
            const startDateInput = root.querySelector("#mh-start-date");
            const endDateInput = root.querySelector("#mh-end-date");
            const modeSelect = root.querySelector("#mh-mode");
            const modeLegendButtons = [...root.querySelectorAll("[data-mode-group]")];
            const resultSelect = root.querySelector("#mh-result");
            const moreButton = root.querySelector("#mh-more");
            const championSearchInput = root.querySelector("#mh-champion-search");
            const championClearButton = root.querySelector("#mh-champion-clear");
            const championSuggestionsNode = root.querySelector("#mh-champion-suggestions");
            const championFilterStatusNode = root.querySelector("#mh-champion-filter-status");
            const filteredRecordNode = root.querySelector("#mh-filtered-record");
            const playerFilterSummary = root.querySelector("#mh-player-filter-summary");
            const playerSearchInput = root.querySelector("#mh-player-search");
            const playerSuggestionsNode = root.querySelector("#mh-player-suggestions");
            const selectedPlayersNode = root.querySelector("#mh-player-selected");
            const frequentPlayersNode = root.querySelector("#mh-player-frequent");
            const playerFilterStatusNode = root.querySelector("#mh-player-filter-status");
            const rankApiKeyInput = root.querySelector("#mh-rank-api-key");
            const rankRegionSelect = root.querySelector("#mh-rank-region");
            const rankSaveButton = root.querySelector("#mh-rank-save");
            const rankClearButton = root.querySelector("#mh-rank-clear");
            const rankEnrichButton = root.querySelector("#mh-rank-enrich");
            const pageSize = 20;
            let games = [];
            let championCatalog = [];
            let championSuggestions = [];
            let championSuggestionIndex = -1;
            let selectedChampionId = null;
            let selectedModeGroup = "";
            let playerCatalog = [];
            let frequentPlayers = [];
            let selectedPlayers = [];
            let playerSuggestions = [];
            let playerSuggestionIndex = -1;
            let playerCatalogAccount = null;
            let playerCatalogLoading = false;
            const expandedGameIds = new Set();
            let expandLatestGameAfterLoad = false;
            let gamesLoaded = false;
            let offset = 0;
            let total = 0;
            let activeView = "history";
            let activeStatsMode = "rewind";
            let championStatsSort = "games";
            let championStatsSearch = "";
            let augmentStatsSort = "games";
            let augmentSearch = "";
            let championStatsData = null;
            let augmentStatsData = null;
            let augmentStatsListNode = null;
            let statsRequestId = 0;
            let lastSavedAt = null;
            let collectorStatusInitialized = false;
            let augmentCatalog = null;
            let augmentCatalogPromise = null;
            let augmentCatalogError = null;
            let augmentDescriptions = null;
            let augmentDescriptionsPromise = null;
            let augmentDescriptionsError = null;
            let lastRankJobUpdatedAt = null;
            let summonerSpellCatalog = null;
            let summonerSpellCatalogPromise = null;
            let summonerSpellCatalogError = null;
            const existingHistoryState = window.history.state && typeof window.history.state === "object"
                ? window.history.state
                : {};
            window.history.replaceState({
                ...existingHistoryState,
                lolmonitorHistoryView: "history",
                lolmonitorHistoryStatsMode: "rewind",
            }, "", window.location.href);

            document.addEventListener("lolmonitor:expand-latest-history-game", () => {
                expandedGameIds.clear();
                expandLatestGameAfterLoad = true;
                periodSelect.value = "";
                segmentSelect.value = "";
                startDateInput.value = "";
                endDateInput.value = "";
                modeSelect.value = "all";
                selectedModeGroup = "";
                updateModeLegend();
                resultSelect.value = "all";
                if (gamesLoaded) root.querySelector("#mh-tab-history").click();
            });

            function updateModeLegend() {
                modeLegendButtons.forEach(button => {
                    button.setAttribute(
                        "aria-pressed",
                        String(button.dataset.modeGroup === selectedModeGroup)
                    );
                });
            }

            modeLegendButtons.forEach(button => {
                button.addEventListener("click", () => {
                    const modeGroup = button.dataset.modeGroup;
                    selectedModeGroup = selectedModeGroup === modeGroup ? "" : modeGroup;
                    updateModeLegend();
                    loadGames();
                });
            });

            function element(tag, className, text) {
                const node = document.createElement(tag);
                if (className) node.className = className;
                if (text !== undefined && text !== null) node.textContent = text;
                return node;
            }

            function resultCount(label, value, result) {
                return element("span", `mh-result-count is-${result}`, `${label} ${value}`);
            }

            function winRateColor(percentage) {
                if (percentage >= 50) return "var(--mh-win)";

                const red = [239, 68, 68];
                const orange = [249, 115, 22];
                const progress = percentage / 50;
                const channels = red.map((start, index) =>
                    Math.round(start + (orange[index] - start) * progress)
                );
                return `rgb(${channels.join(", ")})`;
            }

            function winRateNode(value) {
                const winRate = element("span", "mh-win-rate");
                if (value === null || !Number.isFinite(Number(value))) {
                    winRate.textContent = "—";
                    return winRate;
                }

                const percentage = Math.max(0, Math.min(100, Number(value)));
                winRate.textContent = `${Number(value).toLocaleString("fr-FR")}%`;
                winRate.style.setProperty("--mh-win-rate-color", winRateColor(percentage));
                return winRate;
            }

            function renderFilteredRecord(record, error = false) {
                filteredRecordNode.replaceChildren();
                filteredRecordNode.classList.toggle("is-error", error);
                if (!record) {
                    filteredRecordNode.textContent = error
                        ? "Bilan filtré indisponible."
                        : "Calcul du bilan filtré…";
                    return;
                }
                filteredRecordNode.append(document.createTextNode(`${formatNumber(record.games)} · `));
                filteredRecordNode.append(resultCount("V", formatNumber(record.wins), "win"));
                filteredRecordNode.append(document.createTextNode(" · "));
                filteredRecordNode.append(resultCount("D", formatNumber(record.losses), "loss"));
                filteredRecordNode.append(document.createTextNode(" · "));
                filteredRecordNode.append(winRateNode(record.winRate));
            }

            function normalizeChampionSearch(value) {
                return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("fr");
            }

            function setChampionFilterStatus(message, isError = false) {
                championFilterStatusNode.textContent = message;
                championFilterStatusNode.classList.toggle("is-error", isError);
                championFilterStatusNode.hidden = !message;
            }

            function hideChampionSuggestions() {
                championSuggestionsNode.hidden = true;
                championSearchInput.setAttribute("aria-expanded", "false");
                championSearchInput.removeAttribute("aria-activedescendant");
            }

            function selectChampionSuggestion(champion) {
                selectedChampionId = champion.championId;
                championSearchInput.value = champion.name;
                championClearButton.hidden = false;
                championSuggestions = [];
                championSuggestionIndex = -1;
                hideChampionSuggestions();
                setChampionFilterStatus("");
                loadGames();
            }

            function renderChampionSuggestions() {
                championSuggestionsNode.replaceChildren();
                championSuggestions.forEach((champion, index) => {
                    const button = element("button", "mh-champion-suggestion");
                    button.type = "button";
                    button.id = `mh-champion-option-${index}`;
                    button.setAttribute("role", "option");
                    button.setAttribute("aria-selected", String(index === championSuggestionIndex));
                    button.append(championImage(
                        champion.championId,
                        champion.name,
                        "mh-champion-suggestion-icon",
                        champion.image
                    ));
                    button.append(element("span", "", champion.name));
                    button.addEventListener("mousedown", event => event.preventDefault());
                    button.addEventListener("click", () => selectChampionSuggestion(champion));
                    championSuggestionsNode.append(button);
                });
                championSuggestionsNode.hidden = championSuggestions.length === 0;
                championSearchInput.setAttribute("aria-expanded", String(championSuggestions.length > 0));
                if (championSuggestionIndex >= 0) {
                    championSearchInput.setAttribute(
                        "aria-activedescendant",
                        `mh-champion-option-${championSuggestionIndex}`
                    );
                } else {
                    championSearchInput.removeAttribute("aria-activedescendant");
                }
            }

            function filteredStatsUrl(path, mode = null) {
                const params = new URLSearchParams();
                if (accountSelect.value) params.set("account", accountSelect.value);
                appendPeriodFilters(params);
                if (mode && mode !== "all") params.set("mode", mode);
                return `${path}?${params.toString()}`;
            }

            function updateChampionSuggestions() {
                const query = normalizeChampionSearch(championSearchInput.value.trim());
                if (selectedChampionId !== null) {
                    selectedChampionId = null;
                    loadGames();
                }
                championClearButton.hidden = !championSearchInput.value;
                championSuggestions = query
                    ? championCatalog
                        .map(champion => ({champion, normalizedName: normalizeChampionSearch(champion.name)}))
                        .filter(item => item.normalizedName.includes(query))
                        .sort((left, right) => {
                            const leftPrefix = left.normalizedName.startsWith(query) ? 0 : 1;
                            const rightPrefix = right.normalizedName.startsWith(query) ? 0 : 1;
                            return leftPrefix - rightPrefix
                                || left.champion.name.localeCompare(right.champion.name, "fr");
                        })
                        .slice(0, 8)
                        .map(item => item.champion)
                    : [];
                championSuggestionIndex = -1;
                setChampionFilterStatus(
                    query && !championSuggestions.length ? "Aucun champion correspondant." : ""
                );
                renderChampionSuggestions();
            }

            async function loadChampionCatalog() {
                championSearchInput.disabled = true;
                try {
                    const response = await fetch("/history/api/champions", {cache: "force-cache"});
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                    if (!Array.isArray(data.champions) || !data.champions.length) {
                        throw new Error("Le catalogue des champions est invalide.");
                    }
                    championCatalog = data.champions.filter(champion =>
                        Number.isInteger(champion.championId)
                        && champion.championId > 0
                        && typeof champion.name === "string"
                        && champion.name.trim()
                    );
                    if (!championCatalog.length) {
                        throw new Error("Le catalogue ne contient aucun champion exploitable.");
                    }
                    championSearchInput.disabled = false;
                    setChampionFilterStatus("");
                } catch (error) {
                    setChampionFilterStatus(`Autocomplétion indisponible : ${error.message}`, true);
                }
            }

            function normalizePlayerSearch(value) {
                return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("fr");
            }

            function playerName(player) {
                return player.riotId || player.name;
            }

            function setPlayerFilterStatus(message, isError = false) {
                playerFilterStatusNode.textContent = message;
                playerFilterStatusNode.classList.toggle("is-error", isError);
            }

            function hidePlayerSuggestions() {
                playerSuggestionsNode.hidden = true;
                playerSearchInput.setAttribute("aria-expanded", "false");
                playerSearchInput.removeAttribute("aria-activedescendant");
            }

            function renderPlayerSuggestions() {
                playerSuggestionsNode.replaceChildren();
                playerSuggestions.forEach((player, index) => {
                    const button = element("button", "mh-player-suggestion");
                    button.type = "button";
                    button.id = `mh-player-option-${index}`;
                    button.setAttribute("role", "option");
                    button.setAttribute("aria-selected", String(index === playerSuggestionIndex));
                    button.append(element("span", "", playerName(player)));
                    button.append(element("span", "mh-player-suggestion-count", `${player.gamesPlayed} partie(s)`));
                    button.addEventListener("mousedown", event => event.preventDefault());
                    button.addEventListener("click", () => addSelectedPlayer(player));
                    playerSuggestionsNode.append(button);
                });
                playerSuggestionsNode.hidden = playerSuggestions.length === 0;
                playerSearchInput.setAttribute("aria-expanded", String(playerSuggestions.length > 0));
                if (playerSuggestionIndex >= 0) {
                    playerSearchInput.setAttribute(
                        "aria-activedescendant",
                        `mh-player-option-${playerSuggestionIndex}`
                    );
                } else {
                    playerSearchInput.removeAttribute("aria-activedescendant");
                }
            }

            function renderSelectedPlayers() {
                selectedPlayersNode.replaceChildren();
                const activeOption = accountSelect.options[accountSelect.selectedIndex];
                const activeName = activeOption
                    ? activeOption.textContent.split(" · ")[0]
                    : "Compte actif";
                selectedPlayersNode.append(element(
                    "span",
                    "mh-player-chip is-active",
                    `${activeName} · compte actif`
                ));
                selectedPlayers.forEach(player => {
                    const chip = element("span", "mh-player-chip");
                    chip.append(element("span", "", playerName(player)));
                    const removeButton = element("button", "", "×");
                    removeButton.type = "button";
                    removeButton.setAttribute("aria-label", `Retirer ${playerName(player)}`);
                    removeButton.addEventListener("click", () => {
                        selectedPlayers = selectedPlayers.filter(item => item.playerKey !== player.playerKey);
                        renderPlayerSelection();
                        loadGames();
                    });
                    chip.append(removeButton);
                    selectedPlayersNode.append(chip);
                });

                frequentPlayersNode.replaceChildren();
                if (frequentPlayers.length) {
                    frequentPlayersNode.append(element("span", "mh-player-frequent-label", "Partenaires les plus fréquents :"));
                    frequentPlayers.forEach(player => {
                        if (selectedPlayers.some(item => item.playerKey === player.playerKey)) return;
                        const button = element(
                            "button",
                            "mh-player-chip",
                            `${playerName(player)} · ${player.gamesPlayed}`
                        );
                        button.type = "button";
                        button.disabled = selectedPlayers.length >= 4 || playerCatalogLoading;
                        button.title = `${player.gamesPlayed} partie(s) avec ce joueur`;
                        button.addEventListener("click", () => addSelectedPlayer(player));
                        frequentPlayersNode.append(button);
                    });
                }
                playerFilterSummary.textContent = selectedPlayers.length
                    ? `Joueurs de la partie · ${selectedPlayers.length}/4 ajouté(s)`
                    : "Joueurs de la partie";
                playerSearchInput.disabled = (
                    playerCatalogLoading
                    || !accountSelect.value
                    || !playerCatalog.length
                    || selectedPlayers.length >= 4
                );
            }

            function renderPlayerSelection() {
                renderSelectedPlayers();
                renderPlayerSuggestions();
            }

            function addSelectedPlayer(player) {
                if (
                    !player
                    || selectedPlayers.length >= 4
                    || selectedPlayers.some(item => item.playerKey === player.playerKey)
                ) return;
                selectedPlayers.push(player);
                playerSearchInput.value = "";
                playerSuggestions = [];
                playerSuggestionIndex = -1;
                setPlayerFilterStatus("La partie doit contenir le compte actif et tous les joueurs sélectionnés.");
                renderPlayerSelection();
                loadGames();
            }

            function updatePlayerSuggestions() {
                const query = normalizePlayerSearch(playerSearchInput.value.trim());
                playerSuggestions = query
                    ? playerCatalog
                        .filter(player => !selectedPlayers.some(item => item.playerKey === player.playerKey))
                        .map(player => ({player, normalizedName: normalizePlayerSearch(playerName(player))}))
                        .filter(item => item.normalizedName.includes(query))
                        .sort((left, right) => {
                            const leftPrefix = left.normalizedName.startsWith(query) ? 0 : 1;
                            const rightPrefix = right.normalizedName.startsWith(query) ? 0 : 1;
                            return leftPrefix - rightPrefix
                                || playerName(left.player).localeCompare(playerName(right.player), "fr");
                        })
                        .slice(0, 8)
                        .map(item => item.player)
                    : [];
                playerSuggestionIndex = -1;
                setPlayerFilterStatus(
                    query && !playerSuggestions.length
                        ? "Aucun joueur correspondant."
                        : "La partie doit contenir le compte actif et tous les joueurs sélectionnés."
                );
                renderPlayerSuggestions();
            }

            async function loadPlayerCatalog() {
                const accountKey = accountSelect.value;
                if (playerCatalogAccount !== accountKey) {
                    selectedPlayers = [];
                    playerSearchInput.value = "";
                    playerCatalogAccount = accountKey;
                }
                playerCatalog = [];
                frequentPlayers = [];
                if (!accountKey) {
                    playerSuggestions = [];
                    playerCatalogLoading = false;
                    setPlayerFilterStatus("Aucun compte sélectionné.");
                    renderPlayerSelection();
                    return true;
                }

                playerCatalogLoading = true;
                setPlayerFilterStatus("Chargement des joueurs de l’historique…");
                renderPlayerSelection();
                try {
                    const params = new URLSearchParams({account: accountKey});
                    const response = await fetch(`/history/api/players?${params.toString()}`, {cache: "no-store"});
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                    playerCatalog = (Array.isArray(data.players) ? data.players : []).filter(player =>
                        typeof player.playerKey === "string"
                        && typeof player.name === "string"
                        && player.name.trim()
                    );
                    frequentPlayers = (Array.isArray(data.topPlayers) ? data.topPlayers : [])
                        .filter(player => playerCatalog.some(item => item.playerKey === player.playerKey));
                    selectedPlayers = selectedPlayers.filter(player =>
                        playerCatalog.some(item => item.playerKey === player.playerKey)
                    );
                    playerCatalogLoading = false;
                    setPlayerFilterStatus(playerCatalog.length
                        ? "La partie doit contenir le compte actif et tous les joueurs sélectionnés."
                        : "Aucun autre joueur n’est disponible dans cet historique.");
                    renderPlayerSelection();
                    return true;
                } catch (error) {
                    playerCatalogLoading = false;
                    playerCatalog = [];
                    frequentPlayers = [];
                    setPlayerFilterStatus(`Autocomplétion des joueurs indisponible : ${error.message}`, true);
                    renderPlayerSelection();
                    return false;
                }
            }

            playerSearchInput.addEventListener("input", updatePlayerSuggestions);
            playerSearchInput.addEventListener("keydown", event => {
                if (!playerSuggestions.length) return;
                if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                    event.preventDefault();
                    const direction = event.key === "ArrowDown" ? 1 : -1;
                    playerSuggestionIndex = (
                        playerSuggestionIndex + direction + playerSuggestions.length
                    ) % playerSuggestions.length;
                    renderPlayerSuggestions();
                } else if (event.key === "Enter") {
                    event.preventDefault();
                    addSelectedPlayer(
                        playerSuggestions[playerSuggestionIndex] || playerSuggestions[0]
                    );
                } else if (event.key === "Escape") {
                    hidePlayerSuggestions();
                }
            });
            playerSearchInput.addEventListener("blur", () => {
                window.setTimeout(hidePlayerSuggestions, 100);
            });

            function apiUrl(path, includeFilters = false) {
                const params = new URLSearchParams();
                if (accountSelect.value) params.set("account", accountSelect.value);
                if (includeFilters) {
                    appendPeriodFilters(params);
                    if (modeSelect.value !== "all") params.set("mode", modeSelect.value);
                }
                return `${path}?${params.toString()}`;
            }

            function appendPeriodFilters(params) {
                if (segmentSelect.value) {
                    params.set("segment_id", segmentSelect.value);
                } else if (startDateInput.value || endDateInput.value) {
                    if (startDateInput.value) params.set("start_date", startDateInput.value);
                    if (endDateInput.value) params.set("end_date", endDateInput.value);
                } else if (periodSelect.value) {
                    params.set("days", periodSelect.value);
                }
            }

            function setStatus(message, isError = false) {
                statusNode.textContent = message;
                statusNode.classList.toggle("is-error", isError);
            }

            function setRankSettingsStatus(message, isError = false) {
                rankSettingsStatusNode.textContent = message;
                rankSettingsStatusNode.classList.toggle("is-error", isError);
            }

            function formatNumber(value) {
                return Number.isFinite(Number(value)) ? Number(value).toLocaleString("fr-FR") : "—";
            }

            function formatK(value) {
                const number = Number(value);
                if (!Number.isFinite(number)) return "—";
                return `${(number / 1000).toLocaleString("fr-FR", {minimumFractionDigits: 1, maximumFractionDigits: 1})}k`;
            }

            function formatDpm(value) {
                if (value === null || value === undefined || value === "") return "—";
                if (!Number.isFinite(Number(value))) return "—";
                return `${formatK(value)}/min`;
            }

            const RANK_COLORS = {
                IRON: "#a8a29e",
                BRONZE: "#d97736",
                SILVER: "#cbd5e1",
                GOLD: "#fbbf24",
                PLATINUM: "#67e8f9",
                EMERALD: "#34d399",
                DIAMOND: "#60a5fa",
                MASTER: "#c084fc",
                GRANDMASTER: "#fb7185",
                CHALLENGER: "#facc15"
            };
            const RANK_ABBREVIATIONS = {
                IRON: "IRON",
                BRONZE: "BRONZE",
                SILVER: "SILVER",
                GOLD: "GOLD",
                PLATINUM: "PLAT",
                EMERALD: "EM",
                DIAMOND: "DIAM",
                MASTER: "MASTER",
                GRANDMASTER: "GM",
                CHALLENGER: "CHALL"
            };
            function rankLabel(rank) {
                return rank ? `${rank.tier}${rank.division ? ` ${rank.division}` : ""}` : "Rang indisponible";
            }

            function rankBadgeLabel(rank) {
                if (!rank) return "Rang indisponible";
                const tier = String(rank.tier || "");
                const abbreviation = RANK_ABBREVIATIONS[tier.toUpperCase()] || tier.toUpperCase();
                return `${abbreviation}${rank.division ? ` ${rank.division}` : ""}`;
            }

            function rankDetails(rank) {
                return `${rank.queueLabel || (rank.queueType === "RANKED_SOLO_5x5" ? "Solo/Duo" : "Flex")} : ${rankLabel(rank)} · ${formatNumber(rank.leaguePoints)} LP`;
            }

            function rankProvenanceDescription(source) {
                if (source === "current") return "Rang actuel, pas historique.";
                if (source === "match_end") return "Rang capturé après la partie.";
                if (source === "mixed") return "Moyenne calculée avec des rangs d’origines différentes.";
                return "";
            }

            function rankTooltip(player, rank) {
                const ranks = Array.isArray(player.rank_entries) ? player.rank_entries : [];
                const lines = ranks.filter(entry => !entry.unavailable && !entry.unranked).map(rankDetails);
                if (!lines.length) lines.push("Aucun rang classé disponible.");
                if (ranks.some(entry => entry.unavailable)) lines.push("Une file de classement est indisponible.");
                const provenance = rankProvenanceDescription(player.rank_source);
                if (provenance) lines.push(provenance);
                if (player.rank_captured_at) lines.push(`Relevé : ${formatDate(player.rank_captured_at)}`);
                if (rank && !ranks.some(entry => entry.queueType === rank.queueType)) {
                    lines.push(`Rang affiché : ${rankLabel(rank)}`);
                }
                return lines.join("\n");
            }

            function rankNode(rank, className = "", title = "", source = null, showMixed = true) {
                if (!rank) return null;
                const badge = element("span", `mh-rank-badge ${className}`.trim());
                const label = rankBadgeLabel(rank);
                const emblemFrame = element("span", "mh-rank-emblem-frame");
                const emblem = element("img", "mh-rank-emblem");
                emblem.src = (
                    "https://raw.communitydragon.org/latest/plugins/rcp-fe-lol-static-assets/"
                    + `global/default/ranked-emblem/emblem-${rank.tier.toLowerCase()}.png`
                );
                emblem.alt = `${rank.tier} emblem`;
                emblem.loading = "lazy";
                emblem.onerror = () => emblemFrame.remove();
                const text = element("span", "mh-rank-label", label);
                text.style.color = RANK_COLORS[rank.tier] || "#cbd5e1";
                emblemFrame.append(emblem);
                badge.append(emblemFrame, text);
                const rankSource = source || rank.source;
                if (rankSource === "mixed" && showMixed) {
                    badge.append(element("span", "mh-rank-provenance", "mixte"));
                }
                const provenance = rankProvenanceDescription(rankSource);
                if (title || provenance) {
                    badge.title = [title, provenance && !title.includes(provenance) ? provenance : ""]
                        .filter(Boolean)
                        .join("\n");
                }
                return badge;
            }

            function playerRankNode(player) {
                const rank = player.display_rank;
                if (rank) return rankNode(rank, "", rankTooltip(player, rank), player.rank_source);
                const missing = element(
                    "span",
                    "mh-rank-missing",
                    player.rank_source && !(player.rank_entries || []).some(entry => entry.unavailable)
                        ? "Non classé" : "Rang indisponible"
                );
                missing.title = rankTooltip(player, null);
                return missing;
            }

            function loadAugmentCatalog() {
                if (augmentCatalog || augmentCatalogPromise || augmentCatalogError) return;
                augmentCatalogPromise = fetch("/history/api/augments", {cache: "force-cache"})
                    .then(async response => {
                        const data = await response.json();
                        if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                        if (!data.augments || typeof data.augments !== "object") {
                            throw new Error("Le catalogue d’augmentations est invalide.");
                        }
                        augmentCatalog = data.augments;
                        augmentCatalogPromise = null;
                        mergeAugmentDescriptions();
                        if (activeView === "history") renderList();
                        else if (
                            activeView === "stats"
                            && activeStatsMode === "augments"
                            && augmentStatsListNode
                            && augmentStatsData
                        ) {
                            renderAugmentRows(augmentStatsListNode, augmentStatsData);
                        }
                    })
                    .catch(error => {
                        augmentCatalogPromise = null;
                        augmentCatalogError = error;
                        if (activeView === "history") {
                            setStatus(`Icônes d’augmentations indisponibles : ${error.message}`, true);
                        } else if (activeView === "stats" && activeStatsMode === "augments") {
                            setStatus(`Icônes d’augmentations indisponibles : ${error.message}`, true);
                        }
                    });
            }

            function mergeAugmentDescriptions() {
                if (!augmentCatalog || !augmentDescriptions) return;
                Object.entries(augmentDescriptions).forEach(([augmentId, description]) => {
                    if (
                        augmentCatalog[augmentId]
                        && typeof description === "string"
                        && description.trim()
                    ) {
                        augmentCatalog[augmentId].description = description.trim();
                    }
                });
            }

            function loadAugmentDescriptions() {
                if (augmentDescriptions || augmentDescriptionsPromise || augmentDescriptionsError) return;
                augmentDescriptionsPromise = fetch("/history/api/augment-descriptions", {cache: "force-cache"})
                    .then(async response => {
                        const data = await response.json();
                        if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                        if (!data.descriptions || typeof data.descriptions !== "object") {
                            throw new Error("Les descriptions d’augmentations sont invalides.");
                        }
                        augmentDescriptions = data.descriptions;
                        augmentDescriptionsPromise = null;
                        mergeAugmentDescriptions();
                        if (typeof data.descriptionError === "string" && data.descriptionError) {
                            augmentDescriptionsError = new Error(data.descriptionError);
                            if (activeView === "stats" && activeStatsMode === "augments") {
                                setStatus(data.descriptionError, true);
                            }
                        }
                        if (
                            activeView === "stats"
                            && activeStatsMode === "augments"
                            && augmentStatsListNode
                            && augmentStatsData
                        ) {
                            renderAugmentRows(augmentStatsListNode, augmentStatsData);
                        }
                    })
                    .catch(error => {
                        augmentDescriptionsPromise = null;
                        augmentDescriptionsError = error;
                        if (activeView === "stats" && activeStatsMode === "augments") {
                            setStatus(`Descriptions d’effet indisponibles : ${error.message}`, true);
                        }
                    });
            }

            function loadSummonerSpellCatalog() {
                if (summonerSpellCatalog || summonerSpellCatalogPromise || summonerSpellCatalogError) return;
                summonerSpellCatalogPromise = fetch(
                    `https://ddragon.leagueoflegends.com/cdn/${encodeURIComponent(version)}/data/fr_FR/summoner.json`,
                    {cache: "force-cache"}
                )
                    .then(async response => {
                        const data = await response.json();
                        if (!response.ok) throw new Error(`HTTP ${response.status}`);
                        if (!data.data || typeof data.data !== "object") {
                            throw new Error("Le catalogue de sorts d’invocateur est invalide.");
                        }
                        const catalog = {};
                        Object.values(data.data).forEach(spell => {
                            const spellKey = Number(spell.key);
                            const image = spell.image && spell.image.full;
                            if (!Number.isFinite(spellKey) || !image || !spell.name) return;
                            catalog[spellKey] = {name: spell.name, image};
                        });
                        if (!Object.keys(catalog).length) {
                            throw new Error("Aucun sort d’invocateur exploitable.");
                        }
                        summonerSpellCatalog = catalog;
                        summonerSpellCatalogPromise = null;
                        if (activeView === "history") renderList();
                    })
                    .catch(error => {
                        summonerSpellCatalogPromise = null;
                        summonerSpellCatalogError = error;
                        if (activeView === "history") {
                            setStatus(`Icônes de sorts indisponibles : ${error.message}`, true);
                        }
                    });
            }

            function formatDuration(seconds) {
                const duration = Number(seconds);
                if (!Number.isFinite(duration) || duration < 0) return "Durée inconnue";
                return `${Math.floor(duration / 60)}:${String(Math.floor(duration % 60)).padStart(2, "0")}`;
            }

            function formatDate(value) {
                if (!value) return "Date inconnue";
                const date = new Date(value);
                if (Number.isNaN(date.getTime())) return "Date inconnue";
                return date.toLocaleString("fr-FR", {dateStyle: "medium", timeStyle: "short"});
            }

            function formatGameDateParts(value) {
                const date = new Date(value);
                if (!value || Number.isNaN(date.getTime())) return ["Date inconnue", "—"];
                return [
                    date.toLocaleDateString("fr-FR", {day: "numeric", month: "short", year: "numeric"}),
                    date.toLocaleTimeString("fr-FR", {hour: "2-digit", minute: "2-digit"})
                ];
            }

            function championUrl(championId, imageUrl) {
                return imageUrl || "";
            }

            function championImage(championId, name, className = "mh-champion-avatar", imageUrl = null) {
                if (!championId || !championUrl(championId, imageUrl)) return element("span", `${className} mh-item-fallback`, "?");
                const image = element("img", className);
                image.src = championUrl(championId, imageUrl);
                image.alt = name || `Champion ${championId}`;
                image.loading = "lazy";
                image.onerror = () => {
                    const fallback = element("span", `${className} mh-item-fallback`, "?");
                    image.replaceWith(fallback);
                };
                return image;
            }

            function displayRole(role) {
                const value = String(role || "").trim();
                return /^(NONE|UNKNOWN|UNDEFINED|NULL|INVALID|N\/A)$/i.test(value) ? "" : value;
            }

            function roleKey(role) {
                const value = displayRole(role).toUpperCase();
                if (value.includes("TOP")) return "top";
                if (value.includes("JUNGLE")) return "jungle";
                if (value.includes("MIDDLE") || value === "MID") return "middle";
                if (value.includes("BOTTOM") || value === "ADC" || value === "BOT") return "adc";
                if (value.includes("UTILITY") || value.includes("SUPPORT")) return "support";
                if (value.includes("ARAM")) return "aram";
                return "";
            }

            const ROLE_LABELS = {
                top: "Top",
                middle: "Mid",
                jungle: "Jungle",
                adc: "ADC",
                support: "Support"
            };

            function isAramMode(modeKey) {
                return String(modeKey || "").toLowerCase().startsWith("aram");
            }

            function hasSecondaryRole(modeKey) {
                const key = String(modeKey || "").toLowerCase();
                return key.startsWith("ranked") || key.startsWith("normal");
            }

            function secondaryRoleKey(role) {
                const key = roleKey(role);
                if (key === "top" || key === "middle") return "jungle";
                if (key === "jungle" || key === "adc") return "support";
                if (key === "support") return "adc";
                return "";
            }

            function modeClass(modeKey) {
                const key = String(modeKey || "").toLowerCase();
                if (key.startsWith("ranked")) return "mh-mode-ranked";
                if (key.startsWith("normal")) return "mh-mode-normal";
                if (key.startsWith("aram")) return "mh-mode-aram";
                if (key.startsWith("arena")) return "mh-mode-arena";
                return "mh-mode-other";
            }

            function roleIcon(role, className = "mh-role-icon") {
                const key = roleKey(role);
                if (!key) return null;
                const image = element("img", className);
                image.src = `/champselect-pull/role-icons/${key}.png`;
                image.alt = ROLE_LABELS[key] || String(role);
                image.title = ROLE_LABELS[key] || String(role);
                return image;
            }

            function roleIconPair(role, modeKey, className = "mh-game-role-icons") {
                if (isAramMode(modeKey)) return null;
                const primaryKey = roleKey(role);
                if (!primaryKey) return null;

                const pair = element("span", className);
                pair.append(roleIcon(primaryKey));
                const secondaryKey = hasSecondaryRole(modeKey) ? secondaryRoleKey(primaryKey) : "";
                if (secondaryKey) {
                    pair.append(roleIcon(secondaryKey, "mh-role-icon mh-role-icon-secondary"));
                    pair.title = `Poste joué : ${ROLE_LABELS[primaryKey]} · Second poste : ${ROLE_LABELS[secondaryKey]}`;
                } else {
                    pair.title = `Poste joué : ${ROLE_LABELS[primaryKey]}`;
                }
                return pair;
            }

            function opponentPortrait(player, game) {
                const portrait = element("span", "mh-game-opponent-portrait");
                portrait.append(championImage(
                    player.champion_id,
                    player.championName,
                    "mh-opponent-icon",
                    player.championImage
                ));
                const roles = roleIconPair(player.role, game.mode_key, "mh-opponent-role-icons");
                if (roles) portrait.append(roles);
                return portrait;
            }

            function kdaNode(kills, deaths, assists, className) {
                const node = element("span", className);
                node.append(element("span", "mh-kda-kill", formatNumber(kills)));
                node.append(element("span", "mh-kda-separator", " / "));
                node.append(element("span", "mh-kda-death", formatNumber(deaths)));
                node.append(element("span", "mh-kda-separator", " / "));
                node.append(element("span", "mh-kda-assist", formatNumber(assists)));
                return node;
            }

            function gameKdaNode(game, player, className) {
                return player
                    ? kdaNode(player.kills, player.deaths, player.assists, className)
                    : kdaNode(game.local_kills, game.local_deaths, game.local_assists, className);
            }

            function localPlayer(game) {
                const players = game.players || [];
                if (players.some(player => typeof player.is_local === "boolean")) {
                    return players.find(player => player.is_local === true);
                }
                return players.find(player =>
                    String(player.team_id) === String(game.local_team_id)
                    && Number(player.champion_id) === Number(game.local_champion_id)
                ) || players.find(player => Number(player.champion_id) === Number(game.local_champion_id));
            }

            function opposingRolePlayer(game) {
                const local = localPlayer(game);
                if (!local) return null;
                const opponents = game.players.filter(player =>
                    String(player.team_id) !== String(game.local_team_id)
                );
                if (!opponents.length) return null;
                if (isAramMode(game.mode_key)) {
                    const highestOpponent = opponents.reduce((highest, player) => {
                        const damage = player.total_damage === null || player.total_damage === undefined
                            ? NaN
                            : Number(player.total_damage);
                        if (!Number.isFinite(damage)) return highest;
                        if (!highest || damage > highest.damage) return {player, damage};
                        return highest;
                    }, null);
                    return highestOpponent ? highestOpponent.player : null;
                }
                const localRole = roleKey(displayRole(game.local_role) || local.role);
                return (localRole && opponents.find(player => roleKey(player.role) === localRole))
                    || opponents[0];
            }

            function gameSummary(game) {
                const local = localPlayer(game);
                const opponent = opposingRolePlayer(game);
                const gameId = String(game.id);
                const expanded = expandedGameIds.has(gameId);
                const detailId = `mh-detail-${gameId.replace(/[^a-zA-Z0-9_-]/g, "-")}`;
                const card = element("article", "mh-game-card");
                const buttonClass = [
                    "mh-game",
                    game.result === "WIN" ? "is-win" : game.result === "LOSS" ? "is-loss" : ""
                ].filter(Boolean).join(" ");
                const button = element("button", buttonClass);
                button.type = "button";
                button.setAttribute("aria-expanded", String(expanded));
                button.setAttribute("aria-controls", detailId);
                button.addEventListener("click", () => {
                    if (expandedGameIds.has(gameId)) {
                        expandedGameIds.delete(gameId);
                    } else {
                        expandedGameIds.add(gameId);
                    }
                    renderList();
                });
                button.append(element("span", "mh-result-stripe"));
                const state = element("span", "mh-game-state");
                state.append(element("strong", "mh-result", game.result === "WIN" ? "VICTOIRE" : game.result === "LOSS" ? "DÉFAITE" : "PARTIE"));
                state.append(element("span", `mh-mode ${modeClass(game.mode_key)}`, game.mode_label || "Mode inconnu"));
                state.title = game.mode_label || "Mode inconnu";
                button.append(state);
                button.append(championImage(game.local_champion_id, game.championName, "mh-champion-avatar mh-game-champion", game.championImage));
                const aramMode = isAramMode(game.mode_key);
                const roleText = aramMode
                    ? ""
                    : displayRole(game.local_role) || displayRole(local && local.role);
                if (roleText) {
                    const roleNode = element("span", "mh-game-role");
                    const roles = roleIconPair(roleText, game.mode_key);
                    if (roles) roleNode.append(roles);
                    roleNode.append(element("span", "mh-game-role-name", roleText));
                    roleNode.title = roleText;
                    button.append(roleNode);
                } else if (!aramMode) {
                    const roleNode = element("span", "mh-game-role mh-game-role-missing");
                    roleNode.append(element("span", "mh-game-role-name", "—"));
                    roleNode.title = "Poste indisponible";
                    button.append(roleNode);
                }
                button.append(gameKdaNode(game, local, "mh-game-kda"));
                if (opponent) {
                    const matchup = element("span", "mh-game-opponent");
                    matchup.append(element("span", "mh-game-vs", "vs"));
                    matchup.append(opponentPortrait(opponent, game));
                    const localRole = roleKey(displayRole(game.local_role) || (local && local.role));
                    matchup.title = isAramMode(game.mode_key)
                        ? "Adversaire avec le plus de dégâts"
                        : localRole && roleKey(opponent.role) === localRole
                        ? "Adversaire du même poste"
                        : "Adversaire · poste indisponible";
                    button.append(matchup);
                }
                const meta = element("span", "mh-game-meta");
                const dateParts = formatGameDateParts(game.played_at);
                const durationRank = element("span", "mh-game-duration-rank");
                const matchAverage = game.rank_average;
                const averageBadge = rankNode(
                    matchAverage,
                    "mh-rank-average",
                    matchAverage ? `Rang moyen de la partie · ${rankLabel(matchAverage)}` : "Rang moyen indisponible",
                    matchAverage && matchAverage.source,
                    false
                );
                if (averageBadge) durationRank.append(averageBadge);
                durationRank.append(element("span", "mh-duration", formatDuration(game.game_length_seconds)));
                meta.append(durationRank);
                const dateTime = element("span", "mh-game-date-time");
                dateTime.append(element("span", "", dateParts[0]));
                dateTime.append(element("span", "mh-date-time-separator", "·"));
                dateTime.append(element("span", "", dateParts[1]));
                meta.append(dateTime);
                meta.title = formatDate(game.played_at);
                button.append(meta);
                if (game.is_imported) {
                    const sources = String(game.source_key || "")
                        .split("+")
                        .filter(source => source)
                        .map(source => source === "lcu_history" ? "Client LoL" : source.toUpperCase());
                    const info = element("span", "mh-import-info", "i");
                    const sourceLabel = sources.join(" + ") || "source inconnue";
                    info.title = `Partie importée · ${sourceLabel}`;
                    info.setAttribute("role", "img");
                    info.setAttribute("aria-label", `Partie importée · ${sourceLabel}`);
                    button.append(info);
                }
                const indicator = element("span", "mh-expand-indicator");
                indicator.setAttribute("aria-hidden", "true");
                button.append(indicator);
                card.append(button);

                const detail = element("div", `mh-detail mh-inline-detail ${expanded ? "" : "mh-hidden"}`);
                detail.id = detailId;
                detail.setAttribute("aria-label", `Détails de la partie ${formatDate(game.played_at)}`);
                if (expanded) renderDetail(game, detail);
                card.append(detail);
                return card;
            }

            function renderList() {
                listNode.replaceChildren();
                if (!games.length) {
                    const empty = element("div", "mh-empty", "Aucune partie enregistrée pour ces filtres. Les nouvelles parties seront ajoutées automatiquement après leur fin.");
                    listNode.append(empty);
                } else {
                    games.forEach(game => listNode.append(gameSummary(game)));
                }
                moreButton.classList.toggle("mh-hidden", offset >= total);
            }

            championSearchInput.addEventListener("input", updateChampionSuggestions);
            championSearchInput.addEventListener("keydown", event => {
                if (!championSuggestions.length) {
                    if (event.key === "Escape") hideChampionSuggestions();
                    return;
                }
                if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                    event.preventDefault();
                    const direction = event.key === "ArrowDown" ? 1 : -1;
                    championSuggestionIndex = (
                        championSuggestionIndex + direction + championSuggestions.length
                    ) % championSuggestions.length;
                    renderChampionSuggestions();
                } else if (event.key === "Enter") {
                    event.preventDefault();
                    selectChampionSuggestion(
                        championSuggestions[championSuggestionIndex] || championSuggestions[0]
                    );
                } else if (event.key === "Escape") {
                    hideChampionSuggestions();
                }
            });
            championSearchInput.addEventListener("blur", () => {
                window.setTimeout(hideChampionSuggestions, 100);
            });
            championClearButton.addEventListener("click", () => {
                selectedChampionId = null;
                championSearchInput.value = "";
                championClearButton.hidden = true;
                championSuggestions = [];
                championSuggestionIndex = -1;
                hideChampionSuggestions();
                setChampionFilterStatus("");
                loadGames();
                championSearchInput.focus();
            });

            function appendItemBuild(parent, player) {
                const build = element("span", "mh-build");
                const spellNodes = [];
                const itemNodes = [];
                const augmentNodes = [];
                const items = Array.isArray(player.items) ? player.items : [];
                const spells = Array.isArray(player.spells) ? player.spells : [];
                if (spells.length && !summonerSpellCatalog && !summonerSpellCatalogError) {
                    loadSummonerSpellCatalog();
                }
                spells.forEach(spellId => {
                    const spell = summonerSpellCatalog && summonerSpellCatalog[String(Number(spellId))];
                    if (!spell) {
                        const fallback = element("span", "mh-item-fallback", `S${spellId}`);
                        fallback.title = `Sort d’invocateur · ID ${spellId}`;
                        spellNodes.push(fallback);
                        return;
                    }
                    const image = element("img", "mh-item mh-spell-icon");
                    image.src = `https://ddragon.leagueoflegends.com/cdn/${encodeURIComponent(version)}/img/spell/${encodeURIComponent(spell.image)}`;
                    image.alt = spell.name;
                    image.title = spell.name;
                    image.loading = "lazy";
                    image.onerror = () => {
                        const fallback = element("span", "mh-item-fallback", `S${spellId}`);
                        fallback.title = `${spell.name} · ID ${spellId}`;
                        image.replaceWith(fallback);
                    };
                    spellNodes.push(image);
                });
                items.slice(0, 7).forEach(itemId => {
                    if (!Number(itemId)) {
                        itemNodes.push(element("span", "mh-item-fallback", "·"));
                        return;
                    }
                    const image = element("img", "mh-item");
                    image.src = `https://ddragon.leagueoflegends.com/cdn/${version}/img/item/${encodeURIComponent(itemId)}.png`;
                    image.alt = `Objet ${itemId}`;
                    image.title = `Objet ${itemId}`;
                    image.loading = "lazy";
                    image.onerror = () => {
                        const fallback = element("span", "mh-item-fallback", String(itemId).slice(-2));
                        fallback.title = `Objet ${itemId}`;
                        image.replaceWith(fallback);
                    };
                    itemNodes.push(image);
                });
                const augments = Object.entries(player.stats || {})
                    .filter(([key, value]) => /^playerAugment[1-6]$/i.test(key)
                        && Number.isFinite(Number(value)) && Number(value) > 0)
                    .sort(([left], [right]) => left.localeCompare(right, undefined, {numeric: true}))
                    .slice(0, 6);
                if (augments.length && !augmentCatalog && !augmentCatalogError) loadAugmentCatalog();
                augments.forEach(([, value]) => {
                    const augmentId = String(Number(value));
                    const augment = augmentCatalog && augmentCatalog[augmentId];
                    const name = augment ? augment.name : `Augmentation ${augmentId}`;
                    if (augment && augment.image) {
                        const image = element("img", "mh-augment-icon");
                        image.src = augment.image;
                        image.alt = name;
                        image.title = name;
                        image.loading = "lazy";
                        image.onerror = () => {
                            const fallback = element("span", "mh-augment-tag", name);
                            fallback.title = `${name} (ID ${augmentId})`;
                            image.replaceWith(fallback);
                        };
                        augmentNodes.push(image);
                    } else {
                        const tag = element("span", "mh-augment-tag", name);
                        tag.title = `ID ${augmentId}`;
                        augmentNodes.push(tag);
                    }
                });

                const appendGroup = nodes => {
                    if (!nodes.length) return;
                    if (build.childElementCount) build.append(element("span", "mh-build-separator", "·"));
                    nodes.forEach(node => build.append(node));
                };
                appendGroup(spellNodes);
                appendGroup(itemNodes);
                appendGroup(augmentNodes);
                parent.append(build);
            }

            function playerLink(player, nameNode) {
                const riotId = player.riot_id;
                if (!riotId || !riotId.includes("#")) return nameNode;
                const href = `https://dpm.lol/${encodeURIComponent(riotId.replace("#", "-"))}`;
                const link = element("a");
                link.href = href;
                link.target = "_blank";
                link.rel = "noopener noreferrer";
                link.title = `Ouvrir le profil DPM de ${riotId}`;
                link.append(nameNode);
                return link;
            }

            function advancedStats(parent, stats, omit = []) {
                const hidden = new Set(omit.map(key => String(key).toLowerCase()));
                const entries = Object.entries(stats || {}).filter(([key]) => !hidden.has(key.toLowerCase()));
                if (!entries.length) {
                    parent.append(element("p", "mh-muted", "Aucune statistique avancée fournie pour ce joueur."));
                    return;
                }

                const categories = [
                    {title: "Combat et dégâts", pattern: /damage|dmg|kill|death|assist|kda|championlevel|heal|shield/},
                    {title: "Économie et farm", pattern: /gold|cs|minion|creep|farm|junglemonster|experience|accountxp/},
                    {title: "Objectifs et vision", pattern: /dragon|baron|herald|tower|turret|inhibitor|objective|ward|vision|scuttle|rift/},
                    {title: "Équipement, runes et augmentations", pattern: /item|rune|perk|augment|spell|build|summoner|purchase/},
                    {title: "Événements de partie", pattern: /firstblood|firsttower|multikill|doublekill|triplekill|quadrakill|pentakill|shutdown|bounty|steal|streak|ace/},
                    {title: "Autres", pattern: null}
                ];
                const classificationOrder = [categories[2], categories[1], categories[4], categories[3], categories[0]];
                const grouped = new Map(categories.map(category => [category.title, []]));

                entries.forEach(([key, value]) => {
                    const normalizedKey = key.toLowerCase().replace(/[^a-z0-9]/g, "");
                    const category = classificationOrder.find(candidate =>
                        candidate.pattern && candidate.pattern.test(normalizedKey)
                    ) || categories[categories.length - 1];
                    grouped.get(category.title).push([key, value]);
                });

                categories.forEach(category => {
                    const categoryEntries = grouped.get(category.title);
                    if (!categoryEntries.length) return;
                    const section = element("section", "mh-stat-group");
                    section.append(element("h4", "", category.title));
                    const grid = element("div", "mh-stat-grid");
                    categoryEntries.forEach(([key, value]) => {
                        const row = element("div", "mh-stat-entry");
                        row.append(element("span", "", key.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/_/g, " ")));
                        const display = value && typeof value === "object" ? JSON.stringify(value) : String(value);
                        row.append(element("strong", "", display));
                        grid.append(row);
                    });
                    section.append(grid);
                    parent.append(section);
                });
            }

            function playerRow(player, game, maxDamage, isLocal, isEnemy) {
                const row = element("div", `mh-player ${isLocal ? "is-local" : ""}`);
                row.append(playerIdentity(player, game, isLocal));
                row.append(kdaNode(player.kills, player.deaths, player.assists, "mh-player-kda"));
                appendItemBuild(row, player);

                const gold = element("span", "mh-number mh-gold-column");
                gold.append(element("strong", "", player.gold_earned === null ? "Or —" : `Or ${formatK(player.gold_earned)}`));
                gold.append(element("span", "", `Or/min ${formatDpm(player.gold_per_minute)}`));
                row.append(gold);

                const cs = element("span", "mh-number mh-cs-column");
                const minutes = Number(game.game_length_seconds) / 60;
                cs.append(element("strong", "", `CS ${formatNumber(player.cs)}`));
                cs.append(element("span", "", Number.isFinite(minutes) && minutes > 0 && Number.isFinite(Number(player.cs))
                    ? `${(Number(player.cs) / minutes).toLocaleString("fr-FR", {maximumFractionDigits: 1})}/min`
                    : "CS/min —"));
                row.append(cs);

                const damage = element("span", "mh-damage");
                const damageLabel = element("span", "mh-damage-label");
                damageLabel.append(element("strong", "", player.total_damage === null ? "—" : formatK(player.total_damage)));
                damageLabel.append(element("span", "", `DPM ${formatDpm(player.damage_per_minute)}`));
                damage.append(damageLabel);
                const track = element("span", "mh-damage-track");
                const fill = element("span", "mh-damage-fill");
                const numericDamage = Number(player.total_damage);
                const width = maxDamage > 0 && Number.isFinite(numericDamage)
                    ? Math.max(0, Math.min(100, numericDamage * 100 / maxDamage))
                    : 0;
                fill.style.width = `${width}%`;
                track.append(fill);
                damage.append(track);
                row.append(damage);

                const advanced = element("details", "mh-advanced");
                const summary = element("summary", "", "Détails");
                advanced.append(summary);
                const body = element("div", "mh-advanced-body");
                advancedStats(body, player.stats);
                advanced.append(body);
                row.append(advanced);
                return row;
            }

            function playerIdentity(player, game, isLocal) {
                const identity = element("span", "mh-player-person");
                const portrait = element("span", "mh-player-portrait");
                portrait.append(championImage(player.champion_id, player.championName, "mh-champion-avatar", player.championImage));
                const roles = roleIconPair(player.role, game.mode_key, "mh-player-role-icons");
                if (roles) portrait.append(roles);
                identity.append(portrait);
                const copy = element("span", "mh-player-copy");
                const riotName = String(player.riot_id || "").split("#")[0].trim();
                const accountName = String(game.account_name || "").split("#")[0].trim();
                const displayName = player.summoner_name || riotName || (isLocal && accountName) || "Invocateur inconnu";
                const name = element("strong", "", displayName);
                copy.append(playerLink(player, name));
                copy.append(playerRankNode(player));
                identity.append(copy);
                return identity;
            }

            function teamSide(teamId) {
                const value = String(teamId === null || teamId === undefined ? "" : teamId).trim().toUpperCase();
                if (value === "100" || value === "BLUE" || value === "BLUE_SIDE") return "blue";
                if (value === "200" || value === "RED" || value === "RED_SIDE") return "red";
                return "";
            }

            function teamSideOrder(teamId) {
                const side = teamSide(teamId);
                return side === "red" ? 0 : side === "blue" ? 1 : 2;
            }

            function teamNode(players, game, teamId, maxDamage, localTeam) {
                const side = teamSide(teamId);
                const teamClasses = ["mh-team", localTeam ? "is-local" : "is-enemy"];
                if (side) teamClasses.push(`is-${side}`);
                const team = element("section", teamClasses.join(" "));
                const teamPlayers = players.filter(player => String(player.team_id) === String(teamId));
                const kills = teamPlayers.reduce((sum, player) => sum + (Number(player.kills) || 0), 0);
                const deaths = teamPlayers.reduce((sum, player) => sum + (Number(player.deaths) || 0), 0);
                const assists = teamPlayers.reduce((sum, player) => sum + (Number(player.assists) || 0), 0);
                const totalGold = teamPlayers.reduce((sum, player) => sum + (Number(player.gold_earned) || 0), 0);
                const head = element("div", "mh-team-head");
                const sideLabel = side === "blue" ? "CÔTÉ BLEU" : side === "red" ? "CÔTÉ ROUGE" : "ÉQUIPE";
                head.append(element("span", "", sideLabel));
                const teamAverage = game.team_rank_averages
                    ? game.team_rank_averages[String(teamId)]
                    : null;
                const teamAverageBadge = rankNode(
                    teamAverage,
                    "mh-rank-average",
                    teamAverage ? `Rang moyen de l’équipe · ${rankLabel(teamAverage)}` : "Rang moyen indisponible",
                    teamAverage && teamAverage.source
                );
                if (teamAverageBadge) head.append(teamAverageBadge);
                const summary = element("span", "mh-team-summary");
                summary.append(kdaNode(kills, deaths, assists, "mh-team-kda"));
                summary.append(element("span", "mh-kda-separator", "·"));
                summary.append(element("span", "mh-gold-total", `${formatK(totalGold)} or`));
                head.append(summary);
                team.append(head);
                const labels = element("div", "mh-player mh-player-header");
                ["Joueur", "K / D / A", "Build / augments", "Or / min", "CS / min", "Dégâts / DPM", "Détails"].forEach(label =>
                    labels.append(element("span", "", label))
                );
                team.append(labels);
                teamPlayers.forEach(player => {
                    const hasLocalPlayerMarker = teamPlayers.some(
                        candidate => typeof candidate.is_local === "boolean"
                    );
                    team.append(playerRow(
                        player,
                        game,
                        maxDamage,
                        localTeam && (
                            hasLocalPlayerMarker
                                ? player.is_local === true
                                : Number(player.champion_id) === Number(game.local_champion_id)
                        ),
                        !localTeam
                    ));
                });
                return team;
            }

            function renderDetail(game, detailNode) {
                detailNode.replaceChildren();
                const summary = element("div", "mh-summary-strip");
                const hasLocalSnapshot = String(game.source_key || "")
                    .split("+")
                    .some(source => source === "lcu" || source === "lcu_history");
                if (hasLocalSnapshot) {
                    const repairButton = element("button", "mh-repair-button", "Recalculer cette partie");
                    repairButton.type = "button";
                    repairButton.addEventListener("click", async () => {
                        repairButton.disabled = true;
                        repairButton.textContent = "Recalcul en cours…";
                        try {
                            const response = await fetch(
                                apiUrl(`/history/api/games/${encodeURIComponent(game.id)}/repair`),
                                {method: "POST", cache: "no-store"}
                            );
                            const data = await response.json();
                            if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                            if (await loadGames()) setStatus(data.message || "Partie recalculée.");
                        } catch (error) {
                            setStatus(`Impossible de recalculer la partie : ${error.message}`, true);
                            repairButton.disabled = false;
                            repairButton.textContent = "Recalculer cette partie";
                        }
                    });
                    summary.append(repairButton);
                }
                if (game.is_imported) {
                    const sources = String(game.source_key || "")
                        .split("+")
                        .filter(source => source)
                        .map(source => source === "lcu_history" ? "Client LoL" : source.toUpperCase());
                    summary.append(element("span", "mh-pill", `Import · ${sources.join(" + ") || "source inconnue"}`));
                }
                if (game.lp_delta !== null && game.lp_delta !== undefined) {
                    summary.append(element("span", "mh-pill", `LP · ${game.lp_delta > 0 ? "+" : ""}${game.lp_delta}`));
                } else if (game.is_ranked) {
                    summary.append(element("span", "mh-pill", "LP · indisponibles"));
                }
                if (game.mastery_points_gained !== null && game.mastery_points_gained !== undefined) {
                    summary.append(element("span", "mh-pill", `Maîtrise · +${formatNumber(game.mastery_points_gained)} pts`));
                }
                if (game.account_xp_gained !== null && game.account_xp_gained !== undefined) {
                    summary.append(element("span", "mh-pill", `XP compte · +${formatNumber(game.account_xp_gained)}`));
                }
                if (summary.childElementCount) detailNode.append(summary);

                const players = game.players || [];
                const damageValues = players.map(player => Number(player.total_damage)).filter(Number.isFinite);
                const maxDamage = damageValues.length ? Math.max(...damageValues) : 0;
                const teamIds = [...new Set(players.map(player => String(player.team_id)))];
                teamIds.sort((left, right) => teamSideOrder(left) - teamSideOrder(right));
                teamIds.forEach(teamId => detailNode.append(teamNode(
                    players,
                    game,
                    teamId,
                    maxDamage,
                    String(teamId) === String(game.local_team_id)
                )));

                const rawTeams = Array.isArray(game.raw && game.raw.teams) ? game.raw.teams : [];
                rawTeams.forEach((rawTeam, index) => {
                    if (!rawTeam || !rawTeam.stats || !Object.keys(rawTeam.stats).length) return;
                    const teamStats = element("details", "mh-advanced");
                    teamStats.append(element("summary", "", `Détails équipe ${index + 1}`));
                    const body = element("div", "mh-advanced-body");
                    advancedStats(body, rawTeam.stats);
                    teamStats.append(body);
                    detailNode.append(teamStats);
                });

                const allStats = element("details", "mh-advanced");
                allStats.append(element("summary", "", "Autres détails de la partie"));
                const allStatsBody = element("div", "mh-advanced-body");
                advancedStats(allStatsBody, game.raw, ["teams", "localPlayer"]);
                allStats.append(allStatsBody);
                detailNode.append(allStats);
            }

            function renderListAfterRefresh(data) {
                const incoming = data.games || [];
                games = offset > 0 ? games.concat(incoming) : incoming;
                total = Number(data.total) || 0;
                renderFilteredRecord(data.record);
                const visibleIds = new Set(games.map(game => String(game.id)));
                expandedGameIds.forEach(gameId => {
                    if (!visibleIds.has(gameId)) expandedGameIds.delete(gameId);
                });
                if (expandLatestGameAfterLoad && games.length) {
                    expandedGameIds.add(String(games[0].id));
                    expandLatestGameAfterLoad = false;
                }
                renderList();
            }

            async function loadGames(reset = true) {
                if (reset) {
                    offset = 0;
                    games = [];
                    renderFilteredRecord(null);
                }
                setStatus("Chargement des parties…");
                try {
                    const params = new URLSearchParams();
                    params.set("limit", String(pageSize));
                    params.set("offset", String(offset));
                    if (accountSelect.value) params.set("account", accountSelect.value);
                    appendPeriodFilters(params);
                    if (modeSelect.value !== "all") params.set("mode", modeSelect.value);
                    if (selectedModeGroup) params.set("mode_group", selectedModeGroup);
                    if (resultSelect.value !== "all") params.set("result", resultSelect.value);
                    if (selectedChampionId !== null) {
                        params.set("champion_id", String(selectedChampionId));
                    }
                    selectedPlayers.forEach(player => params.append("player", player.playerKey));
                    const response = await fetch(`/history/api/games?${params.toString()}`, {cache: "no-store"});
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                    renderListAfterRefresh(data);
                    gamesLoaded = true;
                    setStatus("");
                    return true;
                } catch (error) {
                    if (reset) renderFilteredRecord(null, true);
                    setStatus(`Impossible de charger l’historique : ${error.message}`, true);
                    return false;
                }
            }

            function renderAccountRecord(record) {
                accountRecordNode.replaceChildren();
                accountRecordNode.append(element("h3", "", "Bilan cumulé du compte"));
                const rankedSegments = record.rankedSegments || [];
                const selectedSegment = segmentSelect.value;
                const allSegmentsOption = element("option", "", "Tous les segments");
                allSegmentsOption.value = "";
                segmentSelect.replaceChildren(allSegmentsOption);
                rankedSegments.forEach(segment => {
                    const option = document.createElement("option");
                    option.value = segment.id;
                    option.textContent = `${segment.mode} · segment ${segment.segment} · ${displayIsoDate(segment.startDate)} – ${displayIsoDate(segment.endDate)}`;
                    segmentSelect.append(option);
                });
                if (rankedSegments.some(segment => segment.id === selectedSegment)) {
                    segmentSelect.value = selectedSegment;
                }
                if (!record.available) {
                    accountRecordNode.append(element(
                        "p",
                        "mh-muted",
                        "Les compteurs W/L apparaîtront après une fin de partie enregistrée pour ce compte; chaque mode sera ajouté après une partie jouée dans ce mode."
                    ));
                } else {
                    const cards = element("div", "mh-stat-cards");
                    [
                        ["Parties", formatNumber(record.games), ""],
                        ["Victoires", formatNumber(record.wins), "is-win"],
                        ["Défaites", formatNumber(record.losses), "is-loss"],
                        ["Taux de victoire", record.winRate, "is-win-rate"],
                    ].forEach(([label, value, className]) => {
                        const card = element("div", `mh-stat-card ${className}`);
                        card.append(element("span", "", label));
                        const statistic = element("strong");
                        if (className === "is-win-rate") statistic.append(winRateNode(value));
                        else statistic.textContent = value;
                        card.append(statistic);
                        cards.append(card);
                    });
                    accountRecordNode.append(cards);
                }

                const details = element("details", "mh-record-details");
                details.append(element("summary", "", "Détails du bilan cumulé"));
                const detailsBody = element("div", "mh-record-details-body");
                if (record.available) {
                    const modesSection = element("section", "mh-stat-section");
                    modesSection.append(element("h3", "", "Par mode de jeu"));
                    const modes = record.modes || [];
                    if (!modes.length) {
                        modesSection.append(element("p", "mh-muted", "Aucun compteur de mode disponible."));
                    }
                    const modeCards = element("div", "mh-record-modes");
                    modes.forEach(mode => {
                        const modeCard = element("div", "mh-record-mode");
                        modeCard.append(element("h4", "", mode.mode));
                        const statistics = element("div", "mh-record-mode-cards");
                        [
                            ["Parties", formatNumber(mode.games), ""],
                            ["Victoires", formatNumber(mode.wins), "is-win"],
                            ["Défaites", formatNumber(mode.losses), "is-loss"],
                            ["Taux de victoire", mode.winRate, "is-win-rate"],
                        ].forEach(([label, value, className]) => {
                            const statisticCard = element("div", `mh-record-mode-card ${className}`);
                            statisticCard.append(element("span", "", label));
                            const statistic = element("strong");
                            if (className === "is-win-rate") statistic.append(winRateNode(value));
                            else statistic.textContent = value;
                            statisticCard.append(statistic);
                            statistics.append(statisticCard);
                        });
                        modeCard.append(statistics);
                        modeCards.append(modeCard);
                    });
                    modesSection.append(modeCards);
                    detailsBody.append(modesSection);
                    detailsBody.append(element(
                        "p",
                        "mh-muted",
                        "Compteurs W/L relevés dans les données de fin de partie du client; indépendants des filtres de l’historique."
                    ));
                }
                detailsBody.append(renderRankedSegments(rankedSegments));
                details.append(detailsBody);
                accountRecordNode.append(details);
            }

            function displayIsoDate(value) {
                return value ? value.split("-").reverse().join("/") : "—";
            }

            function renderRankedSegments(segments) {
                const section = element("section", "mh-stat-section");
                section.append(element("h3", "", "Rang final par segment classé"));
                if (!segments.length) {
                    section.append(element(
                        "p",
                        "mh-muted",
                        "Les segments apparaîtront après l’enregistrement de compteurs W/L en Solo/Duo ou Flex."
                    ));
                    return section;
                }
                segments.forEach(segment => {
                    const row = element("div", "mh-stat-row");
                    row.append(element(
                        "span",
                        "",
                        `${segment.mode} · segment ${segment.segment} · ${displayIsoDate(segment.startDate)} – ${displayIsoDate(segment.endDate)}`
                    ));
                    const rankDetails = element("span");
                    if (segment.finalRank) {
                        rankDetails.append(rankNode(
                            segment.finalRank,
                            "",
                            `Dernier rang connu dans ce segment : ${rankLabel(segment.finalRank)}`,
                            "match_end"
                        ));
                        rankDetails.append(element(
                            "small",
                            "mh-muted",
                            `Relevé : ${formatDate(segment.finalRankAt)}`
                        ));
                    } else {
                        rankDetails.append(element("span", "mh-muted", "Rang indisponible"));
                    }
                    row.append(rankDetails);
                    const record = element("strong");
                    record.append(resultCount("W", formatNumber(segment.wins), "win"));
                    record.append(document.createTextNode(" · "));
                    record.append(resultCount("D", formatNumber(segment.losses), "loss"));
                    record.append(document.createTextNode(` · ${formatNumber(segment.recordedGames)} partie(s) enregistrée(s)`));
                    row.append(record);
                    const filterButton = element("button", "", "Voir ce segment");
                    filterButton.type = "button";
                    filterButton.addEventListener("click", () => {
                        segmentSelect.value = segment.id;
                        periodSelect.value = "";
                        startDateInput.value = "";
                        endDateInput.value = "";
                        root.querySelector("#mh-tab-history").click();
                    });
                    row.append(filterButton);
                    section.append(row);
                });
                section.append(element(
                    "p",
                    "mh-muted",
                    "Les segments sont repérés par une baisse du total W/L du client. Le rang affiché est le dernier relevé disponible pendant le segment; les parties enregistrées peuvent être incomplètes."
                ));
                return section;
            }

            async function loadAccountRecord() {
                try {
                    const response = await fetch(apiUrl("/history/api/account-record"), {cache: "no-store"});
                    const record = await response.json();
                    if (!response.ok) throw new Error(record.error || `HTTP ${response.status}`);
                    renderAccountRecord(record);
                    return true;
                } catch (error) {
                    accountRecordNode.replaceChildren(
                        element("h3", "", "Bilan cumulé du compte"),
                        element("p", "mh-status is-error", `Impossible de charger le bilan : ${error.message}`)
                    );
                    return false;
                }
            }

            function statMeter(games, highest) {
                const meter = element("span", "mh-stat-meter");
                meter.setAttribute("aria-hidden", "true");
                const fill = element("i");
                fill.style.width = `${Math.max(3, Number(games) * 100 / Math.max(1, highest))}%`;
                meter.append(fill);
                return meter;
            }

            function championStatLink(champion, mode) {
                const name = champion.name || `Champion ${champion.championId || ""}`.trim();
                const button = element("button", "mh-stat-row-label");
                button.type = "button";
                button.disabled = !Number.isInteger(Number(champion.championId))
                    || Number(champion.championId) <= 0;
                button.title = `Afficher les parties de ${name}`;
                button.append(championImage(
                    champion.championId,
                    name,
                    "mh-champion-avatar",
                    champion.image,
                ));
                button.append(element("span", "", name));
                button.addEventListener("click", () => openChampionHistory(champion, mode));
                return button;
            }

            function openChampionHistory(champion, mode) {
                const championId = Number(champion.championId);
                if (!Number.isInteger(championId) || championId <= 0) return;
                selectedChampionId = championId;
                championSearchInput.value = champion.name || `Champion ${championId}`;
                championClearButton.hidden = false;
                championFilterStatusNode.hidden = true;
                modeSelect.value = mode && mode !== "all" ? mode : "all";
                resultSelect.value = "all";
                selectedPlayers = [];
                playerSearchInput.value = "";
                renderPlayerSelection();
                pushHistoryView("history");
                applyHistoryView("history");
            }

            function pushHistoryView(view, statsMode = activeStatsMode) {
                const currentState = window.history.state && typeof window.history.state === "object"
                    ? window.history.state
                    : {};
                const nextMode = view === "stats" ? statsMode : null;
                if (
                    currentState.lolmonitorHistoryView === view
                    && currentState.lolmonitorHistoryStatsMode === nextMode
                ) return;
                const state = {
                    ...currentState,
                    lolmonitorHistoryView: view,
                    lolmonitorHistoryStatsMode: nextMode,
                };
                const fragment = view === "stats" ? `#history-${nextMode}` : "#history-parties";
                window.history.pushState(
                    state,
                    "",
                    `${window.location.pathname}${window.location.search}${fragment}`,
                );
            }

            function applyHistoryView(view, statsMode = activeStatsMode) {
                const isStats = view === "stats";
                if (isStats && ["rewind", "champions", "augments"].includes(statsMode)) {
                    activeStatsMode = statsMode;
                }
                activeView = isStats ? "stats" : "history";
                root.classList.toggle("mh-stats-active", isStats);
                root.classList.toggle(
                    "mh-aram-stats-active",
                    isStats && activeStatsMode === "augments",
                );
                root.querySelector("#mh-tab-history").setAttribute("aria-selected", String(!isStats));
                root.querySelector("#mh-tab-stats").setAttribute("aria-selected", String(isStats));
                root.querySelector("#mh-history-screen").classList.toggle("mh-hidden", isStats);
                statsNode.classList.toggle("mh-hidden", !isStats);
                statsNavButtons.forEach(button => {
                    button.setAttribute(
                        "aria-selected",
                        String(button.dataset.statsMode === activeStatsMode),
                    );
                });
                if (isStats) loadStats();
                else loadGames();
            }

            function renderChampionStats(data) {
                championStatsData = data;
                statsContentNode.replaceChildren();
                const controls = element("div", "mh-stat-controls");
                const searchLabel = element("label", "mh-stat-search");
                searchLabel.append(element("span", "", "Filtrer par champion"));
                const searchInput = element("input");
                searchInput.type = "search";
                searchInput.placeholder = "Nom ou ID du champion";
                searchInput.autocomplete = "off";
                searchInput.setAttribute("aria-label", "Filtrer les statistiques par champion");
                searchInput.value = championStatsSearch;
                searchInput.addEventListener("input", () => {
                    championStatsSearch = searchInput.value;
                    renderChampionRows();
                });
                searchLabel.append(searchInput);
                controls.append(searchLabel);

                const sortLabel = element("label", "mh-stat-sort");
                sortLabel.append(element("span", "", "Trier par"));
                const sortSelect = element("select");
                sortSelect.setAttribute("aria-label", "Trier les champions");
                [
                    ["games", "Nombre de parties"],
                    ["win_asc", "Taux de victoire croissant"],
                    ["win_desc", "Taux de victoire décroissant"],
                ].forEach(([value, label]) => {
                    const option = element("option", "", label);
                    option.value = value;
                    sortSelect.append(option);
                });
                sortSelect.value = championStatsSort;
                sortSelect.addEventListener("change", () => {
                    championStatsSort = sortSelect.value;
                    renderChampionStats(championStatsData);
                });
                sortLabel.append(sortSelect);
                controls.append(sortLabel);
                statsContentNode.append(controls);

                const section = element("section", "mh-stat-section");
                const renderChampionRows = () => {
                    section.replaceChildren(element("h3", "", "Champions les plus joués"));
                    const query = normalizeChampionSearch(championStatsSearch.trim());
                    const champions = sortStatisticItems(
                        data.champions || [],
                        championStatsSort,
                        champion => champion.name || `Champion ${champion.championId || ""}`,
                    ).filter(champion => !query || normalizeChampionSearch(
                        `${champion.name || ""} ${champion.championId || ""}`,
                    ).includes(query));
                    const highest = Math.max(1, ...champions.map(champion => champion.games));
                    if (!champions.length) {
                        section.append(element(
                            "p",
                            "mh-stat-empty",
                            query
                                ? "Aucun champion ne correspond à cette recherche."
                                : "Aucune partie enregistrée pour ces filtres.",
                        ));
                    }
                    champions.forEach(champion => {
                        const row = element("div", "mh-stat-row");
                        row.append(championStatLink(champion, modeSelect.value));
                        row.append(statMeter(champion.games, highest));
                        const summary = element("strong");
                        summary.append(document.createTextNode(`${formatNumber(champion.games)} · `));
                        summary.append(winRateNode(champion.winRate));
                        row.append(summary);
                        section.append(row);
                    });
                };
                renderChampionRows();
                statsContentNode.append(section);
            }

            function sortStatisticItems(items, sort, getName) {
                return [...items].sort((left, right) => {
                    if (sort === "games") {
                        return right.games - left.games
                            || getName(left).localeCompare(getName(right), "fr");
                    }
                    const leftRate = left.winRate;
                    const rightRate = right.winRate;
                    const leftHasRate = leftRate !== null && leftRate !== undefined
                        && Number.isFinite(Number(leftRate));
                    const rightHasRate = rightRate !== null && rightRate !== undefined
                        && Number.isFinite(Number(rightRate));
                    if (leftHasRate !== rightHasRate) return leftHasRate ? -1 : 1;
                    if (leftHasRate && Number(leftRate) !== Number(rightRate)) {
                        const difference = Number(leftRate) - Number(rightRate);
                        return sort === "win_asc" ? difference : -difference;
                    }
                    return right.games - left.games
                        || getName(left).localeCompare(getName(right), "fr");
                });
            }

            function renderAugmentRows(listNode, data) {
                listNode.replaceChildren();
                const augments = data.augments || [];
                const filtered = augments.filter(augment => {
                    const catalogEntry = augmentCatalog && augmentCatalog[String(augment.augmentId)];
                    const name = catalogEntry ? catalogEntry.name : `Augmentation ${augment.augmentId}`;
                    const searchText = normalizeChampionSearch(`${name} ${augment.augmentId}`);
                    return !augmentSearch || searchText.includes(normalizeChampionSearch(augmentSearch));
                });
                const sorted = sortStatisticItems(
                    filtered,
                    augmentStatsSort,
                    augment => {
                        const catalogEntry = augmentCatalog && augmentCatalog[String(augment.augmentId)];
                        return catalogEntry ? catalogEntry.name : `Augmentation ${augment.augmentId}`;
                    },
                );
                const highest = Math.max(1, ...sorted.map(augment => augment.games));
                if (!sorted.length) {
                    listNode.append(element(
                        "p",
                        "mh-stat-empty",
                        augments.length
                            ? "Aucune augmentation ne correspond à cette recherche."
                            : "Aucune augmentation enregistrée pour ces filtres.",
                    ));
                }
                sorted.forEach(augment => {
                    const details = element("details", "mh-augment-stat");
                    const summary = element("summary", "mh-stat-row");
                    const catalogEntry = augmentCatalog && augmentCatalog[String(augment.augmentId)];
                    const name = catalogEntry ? catalogEntry.name : `Augmentation ${augment.augmentId}`;
                    const description = catalogEntry && typeof catalogEntry.description === "string"
                        ? catalogEntry.description.trim()
                        : "";
                    const tooltip = description || "Description de l’effet indisponible.";
                    const label = element("span", "mh-stat-row-label");
                    label.title = tooltip;
                    let image;
                    if (catalogEntry && catalogEntry.image) {
                        image = element("img", "mh-augment-icon-large");
                        image.src = catalogEntry.image;
                        image.alt = name;
                        image.loading = "lazy";
                        image.onerror = () => {
                            const fallback = element("span", "mh-item-fallback mh-augment-icon-large", String(augment.augmentId).slice(-2));
                            fallback.title = tooltip;
                            image.replaceWith(fallback);
                        };
                    } else {
                        image = element("span", "mh-item-fallback mh-augment-icon-large", String(augment.augmentId).slice(-2));
                    }
                    image.title = tooltip;
                    label.append(image);
                    const augmentName = element("span", "", name);
                    augmentName.title = tooltip;
                    label.append(augmentName);
                    summary.append(label);
                    summary.append(statMeter(augment.games, highest));
                    const augmentRecord = element("strong");
                    augmentRecord.append(document.createTextNode(`${formatNumber(augment.games)} · `));
                    augmentRecord.append(winRateNode(augment.winRate));
                    summary.append(augmentRecord);
                    details.append(summary);

                    const detailList = element("div", "mh-augment-detail-list");
                    const champions = augment.champions || [];
                    const championHighest = Math.max(1, ...champions.map(champion => champion.games));
                    if (!champions.length) {
                        detailList.append(element("p", "mh-stat-empty", "Aucun détail de champion disponible."));
                    }
                    champions.forEach(champion => {
                        const row = element("div", "mh-stat-row");
                        row.append(championStatLink(champion, "aram_chaos"));
                        row.append(statMeter(champion.games, championHighest));
                        const championRecord = element("strong");
                        championRecord.append(document.createTextNode(`${formatNumber(champion.games)} · `));
                        championRecord.append(winRateNode(champion.winRate));
                        row.append(championRecord);
                        detailList.append(row);
                    });
                    details.append(detailList);
                    listNode.append(details);
                });
            }

            function renderAugmentStats(data) {
                augmentStatsData = data;
                statsContentNode.replaceChildren();
                if (data.augments && data.augments.length && !augmentCatalog && !augmentCatalogError) {
                    loadAugmentCatalog();
                }
                if (data.augments && data.augments.length) loadAugmentDescriptions();
                const controls = element("div", "mh-stat-controls");
                const searchLabel = element("label");
                searchLabel.append(element("span", "", "Rechercher une augmentation"));
                const searchInput = element("input");
                searchInput.type = "search";
                searchInput.autocomplete = "off";
                searchInput.placeholder = "Nom ou identifiant…";
                searchInput.setAttribute("aria-label", "Rechercher une augmentation ARAM Mayhem");
                searchInput.value = augmentSearch;
                searchInput.addEventListener("input", () => {
                    augmentSearch = searchInput.value;
                    renderAugmentRows(listNode, data);
                });
                searchLabel.append(searchInput);
                controls.append(searchLabel);

                const sortLabel = element("label", "mh-stat-sort");
                sortLabel.append(element("span", "", "Trier par"));
                const sortSelect = element("select");
                sortSelect.setAttribute("aria-label", "Trier les augmentations");
                [
                    ["games", "Nombre de parties"],
                    ["win_asc", "Taux de victoire croissant"],
                    ["win_desc", "Taux de victoire décroissant"],
                ].forEach(([value, label]) => {
                    const option = element("option", "", label);
                    option.value = value;
                    sortSelect.append(option);
                });
                sortSelect.value = augmentStatsSort;
                sortSelect.addEventListener("change", () => {
                    augmentStatsSort = sortSelect.value;
                    renderAugmentRows(listNode, data);
                });
                sortLabel.append(sortSelect);
                controls.append(sortLabel);
                statsContentNode.append(controls);

                const section = element("section", "mh-stat-section");
                section.append(element("h3", "", "Augmentations ARAM Mayhem les plus jouées"));
                const listNode = element("div");
                augmentStatsListNode = listNode;
                renderAugmentRows(listNode, data);
                section.append(listNode);
                statsContentNode.append(section);
            }

            function renderStats(stats) {
                statsContentNode.replaceChildren();
                const featured = (stats.topChampions || [])[0];
                if (featured) {
                    const rewind = element("div", "mh-rewind");
                    rewind.append(championImage(featured.championId, featured.name, "mh-champion-avatar", featured.image));
                    const summary = element("div");
                    summary.append(element("strong", "", `Ton champion phare : ${featured.name || `Champion ${featured.championId}`}`));
                    const summaryLine = element("span");
                    summaryLine.append(document.createTextNode(`${featured.games} partie(s) · `));
                    summaryLine.append(winRateNode(featured.winRate));
                    summaryLine.append(document.createTextNode(" de victoires · sur la période choisie"));
                    summary.append(summaryLine);
                    rewind.append(summary);
                    statsContentNode.append(rewind);
                }
                const cards = element("div", "mh-stat-cards");
                [
                    ["Parties", formatNumber(stats.games), ""],
                    ["Victoires", formatNumber(stats.wins), "is-win"],
                    ["Défaites", formatNumber(stats.losses), "is-loss"],
                    ["Taux de victoire", stats.winRate, "is-win-rate"],
                    ["Temps en partie", `${Number(stats.totalHours || 0).toLocaleString("fr-FR")} h`, ""],
                    ["KDA global", stats.averageKda === null ? "—" : stats.averageKda.toLocaleString("fr-FR"), ""],
                    ["Dégâts moyens", stats.averageDamage === null ? "—" : formatK(stats.averageDamage), ""],
                    ["DPM moyen", stats.averageDpm === null ? "—" : formatDpm(stats.averageDpm), ""],
                    ["Or/min moyen", stats.averageGoldPerMinute === null ? "—" : formatDpm(stats.averageGoldPerMinute), ""],
                    ["CS total", formatNumber(stats.totalCs), ""],
                    ["CS/min moyen", stats.averageCsPerMinute === null ? "—" : stats.averageCsPerMinute.toLocaleString("fr-FR"), ""],
                    ["LP confirmés", stats.lpGames ? `${stats.lpNet > 0 ? "+" : ""}${formatNumber(stats.lpNet)}` : "—", ""],
                    ["Points de maîtrise", stats.masteryGames ? `+${formatNumber(stats.masteryPoints)}` : "—", ""],
                ].forEach(([label, value, className]) => {
                    const card = element("div", `mh-stat-card ${className}`);
                    card.append(element("span", "", label));
                    const statistic = element("strong");
                    if (className === "is-win-rate") statistic.append(winRateNode(value));
                    else statistic.textContent = value;
                    card.append(statistic);
                    cards.append(card);
                });
                statsContentNode.append(cards);

                const columns = element("div", "mh-stat-columns");
                const championsSection = element("section", "mh-stat-section");
                championsSection.append(element("h3", "", "Champions les plus joués"));
                const champions = stats.topChampions || [];
                const highestChampionCount = Math.max(1, ...champions.map(champion => champion.games));
                if (!champions.length) championsSection.append(element("p", "mh-muted", "Pas encore de données."));
                champions.forEach(champion => {
                    const row = element("div", "mh-stat-row");
                    row.append(championStatLink(
                        champion,
                        modeSelect.value,
                    ));
                    row.append(statMeter(champion.games, highestChampionCount));
                    const championStats = element("strong");
                    championStats.append(document.createTextNode(`${champion.games} · `));
                    championStats.append(winRateNode(champion.winRate));
                    row.append(championStats);
                    championsSection.append(row);
                });
                columns.append(championsSection);

                const modesSection = element("section", "mh-stat-section");
                modesSection.append(element("h3", "", "Répartition des modes"));
                const modes = stats.modes || [];
                const highestModeCount = Math.max(1, ...modes.map(mode => mode.games));
                if (!modes.length) modesSection.append(element("p", "mh-muted", "Pas encore de données."));
                modes.forEach(mode => {
                    const row = element("div", "mh-stat-row");
                    row.append(element("span", "mh-stat-row-label", mode.mode));
                    row.append(statMeter(mode.games, highestModeCount));
                    row.append(element("strong", "", `${mode.games}`));
                    modesSection.append(row);
                });
                columns.append(modesSection);
                statsContentNode.append(columns);
                statsContentNode.append(element("p", "mh-muted", "Synthèse calculée à partir des parties enregistrées sur cet appareil; les données commencent à la première partie collectée."));
            }

            async function loadStats() {
                const requestId = ++statsRequestId;
                const requestedMode = activeStatsMode;
                setStatus(requestedMode === "rewind"
                    ? "Calcul de la synthèse…"
                    : "Calcul des statistiques…");
                try {
                    const url = requestedMode === "rewind"
                        ? apiUrl("/history/api/stats", true)
                        : requestedMode === "champions"
                            ? filteredStatsUrl("/history/api/stats/champions", modeSelect.value)
                            : filteredStatsUrl("/history/api/stats/augments");
                    const response = await fetch(url, {cache: "no-store"});
                    const stats = await response.json();
                    if (!response.ok) throw new Error(stats.error || `HTTP ${response.status}`);
                    if (
                        requestId !== statsRequestId
                        || activeView !== "stats"
                        || requestedMode !== activeStatsMode
                    ) return false;
                    if (requestedMode === "rewind") {
                        renderStats(stats);
                        setStatus(`${stats.games} partie(s) prises en compte dans cette synthèse.`);
                    } else if (requestedMode === "champions") {
                        renderChampionStats(stats);
                        setStatus(`${stats.champions.length} champion(s) trouvé(s) pour ces filtres.`);
                    } else {
                        renderAugmentStats(stats);
                        setStatus(`${stats.augments.length} augmentation(s) trouvée(s) en ARAM Mayhem.`);
                    }
                    return true;
                } catch (error) {
                    if (
                        requestId !== statsRequestId
                        || activeView !== "stats"
                        || requestedMode !== activeStatsMode
                    ) return false;
                    setStatus(`Impossible de charger les statistiques : ${error.message}`, true);
                    return false;
                }
            }

            async function loadAccounts() {
                const response = await fetch("/history/api/accounts", {cache: "no-store"});
                const data = await response.json();
                if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                const previous = accountSelect.value;
                accountSelect.replaceChildren();
                (data.accounts || []).forEach(account => {
                    const option = document.createElement("option");
                    option.value = account.account_key;
                    option.textContent = `${account.account_name || `Compte ${account.account_key}`} · ${account.game_count} partie(s)`;
                    accountSelect.append(option);
                });
                if (previous && [...accountSelect.options].some(option => option.value === previous)) {
                    accountSelect.value = previous;
                }
            }

            async function loadCollectorStatus() {
                try {
                    const response = await fetch("/history/api/status", {cache: "no-store"});
                    const status = await response.json();
                    if (!response.ok) throw new Error(status.error || `HTTP ${response.status}`);
                    collectorStatusNode.textContent = status.message || "";
                    collectorStatusNode.classList.toggle("is-error", status.state === "error" || status.state === "unavailable");
                    if (!collectorStatusInitialized) {
                        collectorStatusInitialized = true;
                        lastSavedAt = status.lastSavedAt || null;
                    } else if (status.lastSavedAt && status.lastSavedAt !== lastSavedAt) {
                        lastSavedAt = status.lastSavedAt;
                        const newMatchSaved = status.state === "saved" && (
                            status.message === "Partie ajoutée à l’historique."
                            || status.message === "Cette partie est déjà présente dans l’historique."
                            || (
                                typeof status.message === "string"
                                && status.message.startsWith("Partie enregistrée;")
                            )
                        );
                        if (newMatchSaved) {
                            await loadAccounts();
                            await loadPlayerCatalog();
                            await loadAccountRecord();
                            if (activeView === "history") await loadGames();
                            else await loadStats();
                        }
                    }
                } catch (error) {
                    collectorStatusNode.textContent = `Collecte indisponible : ${error.message}`;
                    collectorStatusNode.classList.add("is-error");
                }
            }

            async function loadRankSettings() {
                try {
                    const response = await fetch("/history/api/rank-settings", {cache: "no-store"});
                    const settings = await response.json();
                    if (!response.ok) throw new Error(settings.error || `HTTP ${response.status}`);
                    rankRegionSelect.value = settings.region || "euw1";
                    rankApiKeyInput.placeholder = settings.configured
                        ? "Clé enregistrée · vide pour conserver"
                        : "Clé Riot Developer";
                    rankClearButton.disabled = !settings.configured;
                    rankEnrichButton.disabled = !settings.configured;
                    if (settings.configured && !rankSettingsStatusNode.textContent) {
                        setRankSettingsStatus("Clé Riot configurée; le rang des parties importées peut être complété.");
                    }
                } catch (error) {
                    setRankSettingsStatus(`Configuration Riot indisponible : ${error.message}`, true);
                }
            }

            async function loadRankJobStatus() {
                try {
                    const response = await fetch("/history/api/ranks/status", {cache: "no-store"});
                    const status = await response.json();
                    if (!response.ok) throw new Error(status.error || `HTTP ${response.status}`);
                    const active = status.state === "running" || status.state === "queued";
                    rankEnrichButton.disabled = active || rankClearButton.disabled;
                    const progress = status.total
                        ? ` · ${status.completed}/${status.total}`
                        : "";
                    if (status.message) {
                        setRankSettingsStatus(`${status.message}${progress}`, status.state === "error");
                        if (status.state === "error") {
                            setStatus(`Enrichissement Riot échoué : ${status.message}`, true);
                        }
                    }
                    const jobFinished = status.state === "completed" || status.state === "unavailable";
                    if (
                        jobFinished
                        && status.updatedAt !== lastRankJobUpdatedAt
                        && activeView === "history"
                    ) {
                        await loadGames();
                    }
                    lastRankJobUpdatedAt = status.updatedAt || lastRankJobUpdatedAt;
                } catch (error) {
                    setRankSettingsStatus(`État des rangs indisponible : ${error.message}`, true);
                }
            }

            async function refresh() {
                try {
                    await loadAccounts();
                    await loadPlayerCatalog();
                    await loadAccountRecord();
                    await loadRankSettings();
                    await loadCollectorStatus();
                    await loadRankJobStatus();
                    if (activeView === "history") await loadGames();
                    else await loadStats();
                } catch (error) {
                    setStatus(`Impossible de charger les comptes : ${error.message}`, true);
                }
            }

            async function importLcuHistory() {
                importButton.disabled = true;
                importButton.textContent = "Import en cours…";
                setStatus("Récupération de l’historique du client LoL…");
                try {
                    const response = await fetch("/history/api/import-lcu", {method: "POST"});
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);

                    const summary = (
                        `Import terminé : ${data.inserted} ajoutée(s), `
                        + `${data.enriched} enrichie(s), ${data.unchanged} déjà présente(s) `
                        + `(${data.fetched} récupérée(s)).`
                    );
                    let refreshSucceeded = false;
                    try {
                        await loadAccounts();
                        if ([...accountSelect.options].some(option => option.value === data.account_key)) {
                            accountSelect.value = data.account_key;
                        }
                        await loadPlayerCatalog();
                        await loadAccountRecord();
                        refreshSucceeded = activeView === "history"
                            ? await loadGames()
                            : await loadStats();
                    } catch (error) {
                        setStatus(
                            `${summary} Impossible de rafraîchir l’affichage : ${error.message}`,
                            true
                        );
                        return;
                    }
                    if (refreshSucceeded) setStatus(data.enrichment_error
                        ? `${summary} Enrichissement impossible : ${data.enrichment_error}`
                        : `${summary} Complétion des joueurs en arrière-plan.`);
                    else setStatus(`${summary} La vue n’a pas pu être rechargée.`, true);
                } catch (error) {
                    setStatus(`Impossible d’importer l’historique du client LoL : ${error.message}`, true);
                } finally {
                    importButton.disabled = false;
                    importButton.textContent = "Importer les parties du client";
                }
            }

            root.querySelector("#mh-tab-history").addEventListener("click", () => {
                pushHistoryView("history");
                applyHistoryView("history");
            });
            root.querySelector("#mh-tab-stats").addEventListener("click", () => {
                pushHistoryView("stats", activeStatsMode);
                applyHistoryView("stats", activeStatsMode);
            });
            statsNavButtons.forEach(button => {
                button.addEventListener("click", () => {
                    activeStatsMode = button.dataset.statsMode || "rewind";
                    pushHistoryView("stats", activeStatsMode);
                    applyHistoryView("stats", activeStatsMode);
                });
            });
            window.addEventListener("popstate", event => {
                const state = event.state || {};
                const view = state.lolmonitorHistoryView === "stats" ? "stats" : "history";
                applyHistoryView(view, state.lolmonitorHistoryStatsMode);
            });
            importButton.addEventListener("click", importLcuHistory);
            root.querySelector("#mh-refresh").addEventListener("click", refresh);
            rankSaveButton.addEventListener("click", async () => {
                rankSaveButton.disabled = true;
                setRankSettingsStatus("Vérification de la clé auprès de Riot…");
                try {
                    const response = await fetch("/history/api/rank-settings", {
                        method: "POST",
                        headers: {"Content-Type": "application/json"},
                        body: JSON.stringify({
                            api_key: rankApiKeyInput.value,
                            region: rankRegionSelect.value
                        })
                    });
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                    rankApiKeyInput.value = "";
                    setRankSettingsStatus("Clé vérifiée et enregistrée localement.");
                    await loadRankSettings();
                } catch (error) {
                    setRankSettingsStatus(`Impossible d’enregistrer la clé : ${error.message}`, true);
                } finally {
                    rankSaveButton.disabled = false;
                }
            });
            rankClearButton.addEventListener("click", async () => {
                try {
                    const response = await fetch("/history/api/rank-settings", {method: "DELETE"});
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                    rankApiKeyInput.value = "";
                    setRankSettingsStatus("Clé Riot effacée.");
                    await loadRankSettings();
                } catch (error) {
                    setRankSettingsStatus(`Impossible d’effacer la clé : ${error.message}`, true);
                }
            });
            rankEnrichButton.addEventListener("click", async () => {
                rankEnrichButton.disabled = true;
                setRankSettingsStatus("Mise en file de la récupération des rangs actuels…");
                try {
                    const response = await fetch("/history/api/ranks/enrich-current", {
                        method: "POST",
                        headers: {"Content-Type": "application/json"},
                        body: JSON.stringify({
                            region: rankRegionSelect.value,
                            account: accountSelect.value
                        })
                    });
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                    setRankSettingsStatus(data.message || "Récupération des rangs en attente…");
                    await loadRankJobStatus();
                } catch (error) {
                    setRankSettingsStatus(`Impossible de récupérer les rangs : ${error.message}`, true);
                    rankEnrichButton.disabled = false;
                }
            });
            accountSelect.addEventListener("change", async () => {
                segmentSelect.value = "";
                await loadPlayerCatalog();
                await loadAccountRecord();
                if (activeView === "history") await loadGames();
                else await loadStats();
            });
            periodSelect.addEventListener("change", () => {
                segmentSelect.value = "";
                startDateInput.value = "";
                endDateInput.value = "";
                activeView === "history" ? loadGames() : loadStats();
            });
            segmentSelect.addEventListener("change", () => {
                periodSelect.value = "";
                startDateInput.value = "";
                endDateInput.value = "";
                activeView === "history" ? loadGames() : loadStats();
            });
            [startDateInput, endDateInput].forEach(input =>
                input.addEventListener("change", () => {
                    segmentSelect.value = "";
                    periodSelect.value = "";
                    activeView === "history" ? loadGames() : loadStats();
                })
            );
            modeSelect.addEventListener("change", () => {
                if (activeView === "history") loadGames();
                else if (activeStatsMode !== "augments") loadStats();
            });
            resultSelect.addEventListener("change", () => {
                if (activeView === "history") loadGames();
            });
            moreButton.addEventListener("click", () => {
                offset += pageSize;
                loadGames(false);
            });

            loadChampionCatalog();
            refresh();
            window.setInterval(loadCollectorStatus, 5000);
            window.setInterval(loadRankJobStatus, 5000);
        })();
    </script>
</main>
"""
