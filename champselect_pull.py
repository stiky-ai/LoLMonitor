import sys

if __name__ == "__main__" and "--update-smoke-test" in sys.argv[1:]:
    raise SystemExit(0)

from threading import Timer
import webbrowser

from flask import Blueprint, Flask, jsonify, render_template_string, request, url_for

from champselect_pull_service import (
    add_pull_favorite_flags,
    load_pull_preferences,
    normalize_roles,
    save_pull_preferences,
)
from lol_mastery import CHAMP_IMAGES, CHAMP_NAMES, DD_VERSION
from mastery_service import get_champion_select_status, get_mastery_data
from update_service import render_update_widget, update_blueprint


champselect_pull_bp = Blueprint(
    "champselect_pull",
    __name__,
    static_folder="assets/role-icons",
    static_url_path="/role-icons",
)

CHAMPSELECT_PULL_HTML = """
<!doctype html>
<html lang="fr">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="theme-color" content="#07111f">
    <title>ChampSelectPull</title>
    <style>
        :root { color-scheme: dark; }
        * { box-sizing: border-box; }
        body { margin: 0; }
        #champselect-pull-root { min-height: 100%; padding: 18px clamp(10px,2vw,26px); background: radial-gradient(ellipse at top,#172b46 0,#07111f 55%); color: #e2e8f0; font-family: Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif; }
        #champselect-pull-root .shell { max-width: 1480px; margin: 0 auto; }
        #champselect-pull-root header { margin-bottom: 20px; }
        #champselect-pull-root .eyebrow { color: #7dd3fc; font-size: .75rem; font-weight: 800; letter-spacing: .16em; text-transform: uppercase; }
        #champselect-pull-root h1 { margin: 7px 0; color: #f8fafc; font-size: clamp(1.8rem,5vw,3rem); letter-spacing: -.05em; }
        #champselect-pull-root .intro { margin: 0; color: #94a3b8; line-height: 1.55; }
        #champselect-pull-root .section { margin: 16px 0; padding: clamp(12px,2vw,20px); border: 1px solid #26384e; border-radius: 14px; background: rgba(15,27,45,.76); }
        #champselect-pull-root h2 { margin: 0 0 12px; color: #bfdbfe; font-size: 1.08rem; }
        #champselect-pull-root .add-row { display: flex; align-items: flex-start; gap: 10px; }
        #champselect-pull-root input,#champselect-pull-root select,#champselect-pull-root button { min-height: 38px; border: 1px solid #334155; border-radius: 9px; font: inherit; }
        #champselect-pull-root input,#champselect-pull-root select { padding: 0 11px; background: #0f1b2d; color: #f8fafc; }
        #champselect-pull-root button { padding: 0 12px; background: #16263b; color: #e2e8f0; cursor: pointer; }
        #champselect-pull-root button:hover { border-color: #4b6584; background: #243a55; }
        #champselect-pull-root button:focus-visible,#champselect-pull-root input:focus-visible,#champselect-pull-root select:focus-visible { outline: 2px solid #38bdf8; outline-offset: 2px; }
        #champselect-pull-root .search-wrap { position: relative; flex: 1; min-width: 180px; }
        #champselect-pull-root #champion-search { width: 100%; }
        #champselect-pull-root .suggestions { position: absolute; z-index: 3; top: calc(100% + 5px); right: 0; left: 0; max-height: 300px; overflow-y: auto; border: 1px solid #334155; border-radius: 10px; background: #0b1524; box-shadow: 0 12px 28px rgba(0,0,0,.4); }
        #champselect-pull-root .suggestions[hidden] { display: none; }
        #champselect-pull-root .suggestion { display: flex; width: 100%; align-items: center; gap: 10px; padding: 7px 10px; border: 0; border-radius: 0; text-align: left; }
        #champselect-pull-root .suggestion.selected { background: #1e3a5b; }
        #champselect-pull-root .suggestion img { width: 34px; height: 34px; border-radius: 7px; object-fit: cover; }
        #champselect-pull-root .hint { margin: 8px 0 0; color: #94a3b8; font-size: .82rem; }
        #champselect-pull-root .status { min-height: 1.4em; margin: 8px 0; color: #a5f3fc; font-size: .88rem; }
        #champselect-pull-root .status.error { color: #fca5a5; }
        #champselect-pull-root .filters { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
        #champselect-pull-root .role-filter { display: grid; width: 42px; min-height: 42px; place-items: center; padding: 3px; border-radius: 10px; background: rgba(15,27,45,.8); cursor: pointer; }
        #champselect-pull-root .role-filter[data-role="ALL"] { width: auto; min-width: 48px; padding: 3px 8px; color: #e2e8f0; font-size: .75rem; font-weight: 800; }
        #champselect-pull-root .role-filter[data-filter-state="include"] { border-color: #0284c7; background: #075985; box-shadow: 0 0 0 2px rgba(14,165,233,.18); }
        #champselect-pull-root .role-filter[data-filter-state="exclude"] { border-color: #b91c1c; background: #450a0a; box-shadow: inset 0 0 0 1px rgba(248,113,113,.35); }
        #champselect-pull-root .role-filter[data-filter-state="ignored"] { opacity: .48; }
        #champselect-pull-root .role-icon { display: block; width: 30px; height: 30px; object-fit: contain; pointer-events: none; }
        #champselect-pull-root .role-filter[data-filter-state="exclude"] .role-icon { filter: grayscale(1); }
        #champselect-pull-root .filter-label { margin-right: 4px; color: #94a3b8; font-size: .84rem; }
        #champselect-pull-root .toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 16px 0 10px; }
        #champselect-pull-root #sort-order { min-width: 210px; }
        #champselect-pull-root #pool-count { margin-left: auto; color: #94a3b8; font-size: .84rem; }
        #champselect-pull-root #champion-list { display: grid; grid-template-columns: repeat(auto-fill,minmax(min(100%,290px),1fr)); gap: 12px; }
        #champselect-pull-root .champion-card { min-width: 0; padding: 12px; border: 1px solid #334155; border-radius: 12px; background: linear-gradient(145deg,rgba(23,39,61,.96),rgba(12,24,40,.96)); }
        #champselect-pull-root .champion-card.unavailable { filter: grayscale(1); opacity: .48; }
        #champselect-pull-root .champion-head { display: flex; align-items: center; gap: 10px; }
        #champselect-pull-root .champion-head img,#champselect-pull-root .fallback { width: 58px; height: 58px; flex: none; border: 1px solid #475569; border-radius: 9px; object-fit: cover; background: #0f172a; }
        #champselect-pull-root .fallback { display: grid; place-items: center; color: #94a3b8; font-size: 1.4rem; }
        #champselect-pull-root .champion-name { flex: 1; min-width: 0; color: #bfdbfe; font-weight: 800; overflow-wrap: anywhere; }
        #champselect-pull-root .availability { display: block; margin-top: 3px; color: #fca5a5; font-size: .75rem; font-weight: 700; }
        #champselect-pull-root .remove { min-height: 32px; padding: 0 9px; color: #fecaca; }
        #champselect-pull-root .role-settings { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 11px; padding-top: 10px; border-top: 1px solid #334155; }
        #champselect-pull-root .role-settings[hidden] { display: none; }
        #champselect-pull-root .role-settings-toggle { display: flex; align-items: center; justify-content: center; width: 28px; height: 28px; min-height: 28px; flex-shrink: 0; padding: 0; border: 1px solid #475569; border-radius: 7px; background: #0f172a; color: #cbd5e1; cursor: pointer; }
        #champselect-pull-root .role-settings-toggle:hover { background: #334155; color: white; }
        #champselect-pull-root .role-settings-toggle:focus-visible { outline: 2px solid #38bdf8; outline-offset: 2px; }
        #champselect-pull-root .role-settings-chevron { width: 11px; height: 11px; transition: transform .18s ease; }
        #champselect-pull-root .role-settings-toggle[aria-expanded="true"] .role-settings-chevron { transform: rotate(180deg); }
        #champselect-pull-root .role-setting { display: grid; width: 34px; min-height: 34px; place-items: center; padding: 2px; border-radius: 8px; color: #94a3b8; font-size: .7rem; font-weight: 800; }
        #champselect-pull-root .role-setting[data-role="ALL"] { width: auto; min-width: 42px; padding: 0 8px; }
        #champselect-pull-root .role-setting[aria-pressed="true"] { border-color: #0e7490; background: #164e63; color: #cffafe; }
        #champselect-pull-root .empty { grid-column: 1/-1; margin: 8px 0; padding: 18px; border: 1px dashed #475569; border-radius: 10px; color: #94a3b8; text-align: center; }
        @media (max-width: 560px) {
            #champselect-pull-root { padding:14px 10px; }
            #champselect-pull-root header { margin-bottom:14px; }
            #champselect-pull-root .add-row { flex-direction: column; }
            #champselect-pull-root .search-wrap,#champselect-pull-root #add-champion { width: 100%; }
            #champselect-pull-root #sort-order { flex: 1; min-width: 0; }
            #champselect-pull-root #pool-count { flex-basis: 100%; margin-left: 0; }
            #champselect-pull-root input,#champselect-pull-root select,#champselect-pull-root button { min-height:44px; }
            #champselect-pull-root .filters { gap:6px; }
            #champselect-pull-root .role-filter { width:44px; min-height:44px; }
            #champselect-pull-root .role-filter[data-role="ALL"] { min-width:48px; }
            #champselect-pull-root .role-settings-toggle { width:44px; height:44px; min-height:44px; }
            #champselect-pull-root .role-setting { width:42px; min-height:44px; }
            #champselect-pull-root .role-setting[data-role="ALL"] { min-width:46px; }
            #champselect-pull-root #champion-list { grid-template-columns:minmax(0,1fr); }
        }
    </style>
</head>
<body>
    <main id="champselect-pull-root" class="shell">
        <header>
            {{ update_widget|safe }}
            <div class="eyebrow">League of Legends</div>
            <h1>ChampSelectPull</h1>
            <p class="intro">Prépare ton pool de champions, associe-le à tes postes et repère les champions indisponibles en sélection.</p>
        </header>
        <section class="section" aria-labelledby="pool-settings-title">
            <h2 id="pool-settings-title">Configurer mon pool</h2>
            <div class="add-row">
                <div class="search-wrap">
                    <input id="champion-search" type="search" autocomplete="off" placeholder="Rechercher un champion…" aria-label="Rechercher un champion à ajouter" aria-autocomplete="list" aria-controls="champion-suggestions" aria-expanded="false">
                    <div class="suggestions" id="champion-suggestions" role="listbox" hidden></div>
                </div>
            </div>
            <p class="hint">Sélectionne une suggestion pour ajouter le champion. Les postes peuvent être combinés; ALL est le réglage par défaut et ARAM est activé.</p>
            <p class="status" id="settings-status" role="status" aria-live="polite"></p>
        </section>
        <section class="section" aria-labelledby="pool-view-title">
            <h2 id="pool-view-title">Mon pool</h2>
            <p class="status" id="select-status" role="status" aria-live="polite">Vérification de la sélection…</p>
            <div class="filters" aria-label="Filtres par poste; ALL réinitialise; clic gauche filtre un poste seul, clic molette ajoute en OU, clic droit exclut">
                <span class="filter-label">Postes :</span>
                <button class="role-filter" type="button" data-role="ALL" data-filter-state="neutral" aria-pressed="false" aria-label="ALL : afficher tout le pool">ALL</button>
                <button class="role-filter" type="button" data-role="TOP" data-filter-state="neutral" aria-pressed="false" aria-label="TOP : aucun filtre">
                    <img class="role-icon" src="{{ url_for('champselect_pull.static', filename='jungle.png') }}" alt="">
                </button>
                <button class="role-filter" type="button" data-role="JGL" data-filter-state="neutral" aria-pressed="false" aria-label="Jungle : aucun filtre">
                    <img class="role-icon" src="{{ url_for('champselect_pull.static', filename='top.png') }}" alt="">
                </button>
                <button class="role-filter" type="button" data-role="MID" data-filter-state="neutral" aria-pressed="false" aria-label="MID : aucun filtre">
                    <img class="role-icon" src="{{ url_for('champselect_pull.static', filename='middle.png') }}" alt="">
                </button>
                <button class="role-filter" type="button" data-role="ADC" data-filter-state="neutral" aria-pressed="false" aria-label="ADC : aucun filtre">
                    <img class="role-icon" src="{{ url_for('champselect_pull.static', filename='adc.png') }}" alt="">
                </button>
                <button class="role-filter" type="button" data-role="SUPP" data-filter-state="neutral" aria-pressed="false" aria-label="SUPP : aucun filtre">
                    <img class="role-icon" src="{{ url_for('champselect_pull.static', filename='support.png') }}" alt="">
                </button>
                <button class="role-filter" type="button" data-role="ARAM" data-filter-state="ignored" aria-pressed="false" aria-label="ARAM : ignoré dans les filtres">
                    <img class="role-icon" src="{{ url_for('champselect_pull.static', filename='aram.png') }}" alt="">
                </button>
            </div>
            <div class="toolbar">
                <select id="champselect-pull-sort-order" aria-label="Trier le pool">
                    <option value="alpha">Ordre alphabétique</option>
                    <option value="mastery">Maîtrise personnelle · niveau puis points</option>
                </select>
                <span id="pool-count"></span>
            </div>
            <p class="status" id="mastery-status" role="status" aria-live="polite"></p>
            <div id="champion-list" aria-live="polite"></div>
        </section>
    </main>
    <script>
        (() => {
        const API_URLS = {{ {
            "catalog": url_for("champselect_pull.catalog"),
            "pool": url_for("champselect_pull.pool"),
            "selectStatus": url_for("champselect_pull.select_status"),
            "masteries": url_for("champselect_pull.masteries")
        }|tojson }};
        const ROLE_NAMES = ["TOP", "MID", "JGL", "ADC", "SUPP"];
        const ARAM_ROLE = "ARAM";
        const POOL_ROLE_NAMES = [...ROLE_NAMES, ARAM_ROLE];
        const ROLE_ICON_URLS = {{ {
            "TOP": url_for("champselect_pull.static", filename="jungle.png"),
            "JGL": url_for("champselect_pull.static", filename="top.png"),
            "MID": url_for("champselect_pull.static", filename="middle.png"),
            "ADC": url_for("champselect_pull.static", filename="adc.png"),
            "SUPP": url_for("champselect_pull.static", filename="support.png"),
            "ARAM": url_for("champselect_pull.static", filename="aram.png")
        }|tojson }};
        const root = document.getElementById("champselect-pull-root");
        let catalog = [];
        let pool = [];
        let bannedIds = new Set();
        let lockedIds = new Set();
        const expandedCards = new Set();
        const filterStates = new Map([...ROLE_NAMES, ARAM_ROLE].map(role => [role, role === ARAM_ROLE ? "ignored" : "neutral"]));
        let masteryByChampion = new Map();
        let masteryLoaded = false;
        let masteryLoading = false;
        let masteryError = "";
        let statusPollInProgress = false;
        let suggestions = [];
        let suggestionIndex = -1;

        const searchInput = document.getElementById("champion-search");
        const suggestionsNode = document.getElementById("champion-suggestions");
        const settingsStatus = document.getElementById("settings-status");
        const selectStatus = document.getElementById("select-status");
        const masteryStatus = document.getElementById("mastery-status");
        const list = document.getElementById("champion-list");
        const normalizeSearch = value => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("fr");

        function setStatus(node, message, isError = false) {
            node.textContent = message;
            node.classList.toggle("error", isError);
        }

        async function apiRequest(url, options = {}) {
            const response = await fetch(url, {cache: "no-store", ...options});
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
            return data;
        }

        function updateSuggestions() {
            const query = normalizeSearch(searchInput.value.trim());
            const alreadyAdded = new Set(pool.map(champion => champion.championId));
            suggestions = query
                ? catalog.filter(champion => !alreadyAdded.has(champion.championId))
                    .map(champion => ({champion, name: normalizeSearch(champion.name)}))
                    .filter(item => item.name.includes(query))
                    .sort((left, right) => {
                        const leftPrefix = left.name.startsWith(query) ? 0 : 1;
                        const rightPrefix = right.name.startsWith(query) ? 0 : 1;
                        return leftPrefix - rightPrefix || left.champion.name.localeCompare(right.champion.name, "fr");
                    })
                    .slice(0, 8)
                    .map(item => item.champion)
                : [];
            suggestionIndex = -1;
            renderSuggestions();
        }

        function renderSuggestions() {
            suggestionsNode.replaceChildren();
            suggestions.forEach((champion, index) => {
                const button = document.createElement("button");
                button.type = "button";
                button.className = `suggestion${index === suggestionIndex ? " selected" : ""}`;
                button.setAttribute("role", "option");
                button.setAttribute("aria-selected", String(index === suggestionIndex));
                if (champion.image) {
                    const image = document.createElement("img");
                    image.src = champion.image;
                    image.alt = "";
                    image.loading = "lazy";
                    button.append(image);
                }
                const name = document.createElement("span");
                name.textContent = champion.name;
                button.append(name);
                button.addEventListener("mousedown", event => event.preventDefault());
                button.addEventListener("click", () => selectSuggestion(champion));
                suggestionsNode.append(button);
            });
            suggestionsNode.hidden = suggestions.length === 0;
            searchInput.setAttribute("aria-expanded", String(suggestions.length > 0));
        }

        function selectSuggestion(champion) {
            suggestionsNode.hidden = true;
            searchInput.setAttribute("aria-expanded", "false");
            addChampion(champion);
        }

        async function addChampion(chosenChampion = null) {
            const selectedId = Number(searchInput.dataset.championId);
            const nameQuery = normalizeSearch(searchInput.value.trim());
            const selected = chosenChampion
                || catalog.find(champion => champion.championId === selectedId)
                || catalog.find(champion => normalizeSearch(champion.name) === nameQuery);
            if (!selected) {
                setStatus(settingsStatus, "Choisis un champion dans les suggestions.", true);
                return;
            }
            try {
                await apiRequest(API_URLS.pool, {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({championId: selected.championId})
                });
                searchInput.value = "";
                delete searchInput.dataset.championId;
                setStatus(settingsStatus, `${selected.name} ajouté au pool.`);
                await loadPool();
            } catch (error) {
                setStatus(settingsStatus, `Impossible d’ajouter le champion : ${error.message}`, true);
            }
        }

        function sortChampions(champions) {
            const order = root.querySelector("#champselect-pull-sort-order").value;
            return [...champions].sort((left, right) => {
                if (order === "mastery") {
                    const leftMastery = masteryByChampion.get(left.championId) || {};
                    const rightMastery = masteryByChampion.get(right.championId) || {};
                    return (rightMastery.championLevel || 0) - (leftMastery.championLevel || 0)
                        || (rightMastery.championPoints || 0) - (leftMastery.championPoints || 0)
                        || left.name.localeCompare(right.name, "fr");
                }
                return left.name.localeCompare(right.name, "fr");
            });
        }

        function visibleForRoles(champion) {
            const includedRoles = [...filterStates]
                .filter(([, state]) => state === "include")
                .map(([role]) => role);
            const excludedRoles = [...filterStates]
                .filter(([, state]) => state === "exclude")
                .map(([role]) => role);
            const championRoles = new Set(champion.roles.includes("ALL")
                ? [...ROLE_NAMES, ...(champion.roles.includes(ARAM_ROLE) ? [ARAM_ROLE] : [])]
                : champion.roles);
            return (!includedRoles.length || includedRoles.some(role => championRoles.has(role)))
                && !excludedRoles.some(role => championRoles.has(role));
        }

        function toggleChampionRole(champion, role) {
            const roles = new Set(champion.roles);
            if (role === "ALL") {
                if (roles.has("ALL")) roles.delete("ALL");
                else {
                    ROLE_NAMES.forEach(lane => roles.delete(lane));
                    roles.add("ALL");
                }
            } else if (role === ARAM_ROLE) {
                if (roles.has(ARAM_ROLE)) roles.delete(ARAM_ROLE);
                else roles.add(ARAM_ROLE);
            } else {
                roles.delete("ALL");
                if (roles.has(role)) roles.delete(role);
                else roles.add(role);
            }
            if (!roles.size) roles.add("ALL");
            const nextRoles = roles.has("ALL")
                ? ["ALL", ...(roles.has(ARAM_ROLE) ? [ARAM_ROLE] : [])]
                : [...ROLE_NAMES.filter(value => roles.has(value)), ...(roles.has(ARAM_ROLE) ? [ARAM_ROLE] : [])];
            updateChampion(champion.championId, nextRoles);
        }

        async function updateChampion(championId, roles) {
            try {
                await apiRequest(`${API_URLS.pool}/${championId}`, {
                    method: "PATCH",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({roles})
                });
                setStatus(settingsStatus, "Postes du champion enregistrés.");
                await loadPool();
            } catch (error) {
                setStatus(settingsStatus, `Impossible d’enregistrer les postes : ${error.message}`, true);
                await loadPool();
            }
        }

        async function removeChampion(champion) {
            if (!window.confirm(`Retirer ${champion.name} du pool ?`)) return;
            try {
                await apiRequest(`${API_URLS.pool}/${champion.championId}`, {method: "DELETE"});
                setStatus(settingsStatus, `${champion.name} retiré du pool.`);
                await loadPool();
            } catch (error) {
                setStatus(settingsStatus, `Impossible de retirer le champion : ${error.message}`, true);
            }
        }

        function createRoleButton(champion, role) {
            const button = document.createElement("button");
            button.type = "button";
            button.className = "role-setting";
            button.dataset.role = role;
            const active = role === "ALL"
                ? champion.roles.includes("ALL")
                : role === ARAM_ROLE
                    ? champion.roles.includes(ARAM_ROLE)
                    : champion.roles.includes("ALL") || champion.roles.includes(role);
            if (role === "ALL") {
                button.textContent = role;
            } else {
                const image = document.createElement("img");
                image.className = "role-icon";
                image.src = ROLE_ICON_URLS[role];
                image.alt = "";
                button.append(image);
            }
            button.setAttribute("aria-pressed", String(active));
            button.setAttribute("aria-label", `${role} ${active ? "activé" : "désactivé"} pour ${champion.name}`);
            button.title = `${role} ${active ? "activé" : "désactivé"}`;
            button.addEventListener("click", () => toggleChampionRole(champion, role));
            return button;
        }

        function defaultFilterState(role) {
            return role === ARAM_ROLE ? "ignored" : "neutral";
        }

        function resetFilterStates() {
            filterStates.forEach((_, role) => filterStates.set(role, defaultFilterState(role)));
        }

        function setExclusiveRoleFilter(role) {
            const alreadyExclusive = filterStates.get(role) === "include"
                && [...filterStates].every(([otherRole, state]) =>
                    otherRole === role || (state !== "include" && state !== "exclude")
                );
            resetFilterStates();
            if (!alreadyExclusive) filterStates.set(role, "include");
        }

        function toggleOrRoleFilter(role) {
            filterStates.set(
                role,
                filterStates.get(role) === "include" ? defaultFilterState(role) : "include"
            );
        }

        function toggleExcludedRoleFilter(role) {
            filterStates.set(
                role,
                filterStates.get(role) === "exclude" ? defaultFilterState(role) : "exclude"
            );
        }

        function resetAllFilters() {
            resetFilterStates();
            updateFilterButtons();
            render();
        }

        function updateFilterButton(button) {
            const role = button.dataset.role;
            if (role === "ALL") {
                button.dataset.filterState = "neutral";
                button.setAttribute("aria-pressed", "false");
                button.setAttribute("aria-label", "ALL : afficher tout le pool et réinitialiser les filtres");
                button.title = "Afficher tout le pool";
                return;
            }
            const state = filterStates.get(role);
            const stateLabel = state === "include"
                ? "inclus"
                : state === "exclude" ? "exclus" : state === "ignored" ? "ignoré" : "sans filtre";
            button.dataset.filterState = state;
            button.setAttribute("aria-pressed", String(state === "include"));
            const actionLabel = "clic gauche filtre ce poste seul, clic molette ajoute ou retire en OU, clic droit exclut";
            button.setAttribute("aria-label", `${role} : ${stateLabel}; ${actionLabel}`);
            button.title = `${role} : ${stateLabel} · ${actionLabel}`;
        }

        function updateFilterButtons() {
            root.querySelectorAll(".role-filter").forEach(updateFilterButton);
        }

        function render() {
            const filtered = sortChampions(pool.filter(visibleForRoles));
            list.replaceChildren();
            document.getElementById("pool-count").textContent = `${filtered.length} / ${pool.length} champion(s)`;
            if (!filtered.length) {
                const empty = document.createElement("p");
                empty.className = "empty";
                empty.textContent = pool.length ? "Aucun champion ne correspond aux postes sélectionnés." : "Ton pool est vide. Ajoute des champions dans la configuration ci-dessus.";
                list.append(empty);
                return;
            }

            filtered.forEach(champion => {
                const blockedReason = bannedIds.has(champion.championId)
                    ? "Banni"
                    : lockedIds.has(champion.championId) ? "Déjà verrouillé" : "";
                const isExpanded = expandedCards.has(String(champion.championId));
                const card = document.createElement("article");
                card.className = `champion-card${blockedReason ? " unavailable" : ""}`;
                if (blockedReason) card.title = `${champion.name} : ${blockedReason.toLocaleLowerCase("fr")}`;
                const heading = document.createElement("div");
                heading.className = "champion-head";
                if (champion.image) {
                    const image = document.createElement("img");
                    image.src = champion.image;
                    image.alt = "";
                    image.loading = "lazy";
                    heading.append(image);
                } else {
                    const fallback = document.createElement("span");
                    fallback.className = "fallback";
                    fallback.textContent = "?";
                    heading.append(fallback);
                }
                const title = document.createElement("div");
                title.className = "champion-name";
                title.textContent = champion.name;
                if (blockedReason) {
                    const availability = document.createElement("span");
                    availability.className = "availability";
                    availability.textContent = blockedReason;
                    title.append(availability);
                }
                const remove = document.createElement("button");
                remove.type = "button";
                remove.className = "remove";
                remove.textContent = "Retirer";
                remove.setAttribute("aria-label", `Retirer ${champion.name} du pool`);
                remove.addEventListener("click", () => removeChampion(champion));
                heading.append(title, remove);

                const detailsId = `champselect-pull-roles-${champion.championId}`;
                const toggle = document.createElement("button");
                toggle.className = "role-settings-toggle";
                toggle.type = "button";
                toggle.setAttribute("aria-expanded", String(isExpanded));
                toggle.setAttribute("aria-controls", detailsId);
                toggle.setAttribute("aria-label", `${isExpanded ? "Réduire" : "Afficher"} les postes de ${champion.name}`);
                toggle.title = `${isExpanded ? "Réduire" : "Afficher"} les postes de ${champion.name}`;
                toggle.innerHTML = '<svg class="role-settings-chevron" viewBox="0 0 16 16" aria-hidden="true"><path d="m3.5 6 4.5 4 4.5-4" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"/></svg>';
                toggle.addEventListener("click", () => toggleRoleSettings(champion.championId));
                heading.append(toggle);

                const roleSettings = document.createElement("div");
                roleSettings.className = "role-settings";
                roleSettings.id = detailsId;
                roleSettings.hidden = !isExpanded;
                roleSettings.setAttribute("aria-label", `Postes de ${champion.name}`);
                roleSettings.append(createRoleButton(champion, "ALL"));
                POOL_ROLE_NAMES.forEach(role => roleSettings.append(createRoleButton(champion, role)));
                card.append(heading, roleSettings);
                list.append(card);
            });
        }

        function toggleRoleSettings(championId) {
            const key = String(championId);
            if (expandedCards.has(key)) expandedCards.delete(key);
            else expandedCards.add(key);
            render();
        }

        async function loadCatalog() {
            const data = await apiRequest(API_URLS.catalog);
            if (!Array.isArray(data.champions) || data.champions.length === 0) {
                throw new Error("Catalogue de champions indisponible; vérifie la connexion à Data Dragon.");
            }
            catalog = data.champions;
        }

        async function loadPool() {
            const data = await apiRequest(API_URLS.pool);
            if (!Array.isArray(data.champions)) throw new Error("Pool de champions invalide.");
            pool = data.champions;
            render();
        }

        async function pollSelectStatus() {
            if (statusPollInProgress) return;
            statusPollInProgress = true;
            try {
                const data = await apiRequest(API_URLS.selectStatus);
                if (typeof data.available !== "boolean"
                    || !Array.isArray(data.bannedChampionIds)
                    || !Array.isArray(data.lockedChampionIds)) {
                    throw new Error("Format de l’état de sélection invalide.");
                }
                bannedIds = new Set(data.available ? data.bannedChampionIds : []);
                lockedIds = new Set(data.available ? data.lockedChampionIds : []);
                setStatus(selectStatus, data.available
                    ? `Sélection en cours · ${bannedIds.size} banni(s), ${lockedIds.size} champion(s) verrouillé(s).`
                    : "Aucune sélection de champion en cours.");
                render();
            } catch (error) {
                bannedIds = new Set();
                lockedIds = new Set();
                setStatus(selectStatus, `État de sélection indisponible : ${error.message}`, true);
                render();
            } finally {
                statusPollInProgress = false;
            }
        }

        async function loadMasteries() {
            if (masteryLoaded || masteryLoading) return;
            masteryLoading = true;
            setStatus(masteryStatus, "Chargement des maîtrises du compte…");
            try {
                const data = await apiRequest(API_URLS.masteries);
                if (!Array.isArray(data.champions)) throw new Error("Format des maîtrises invalide.");
                masteryByChampion = new Map(data.champions.map(champion => [champion.championId, champion]));
                masteryLoaded = true;
                masteryError = "";
                setStatus(masteryStatus, `${data.champions.length} maîtrise(s) chargée(s).`);
                render();
            } catch (error) {
                masteryError = error.message;
                setStatus(masteryStatus, `Tri par maîtrise indisponible : ${error.message}`, true);
            } finally {
                masteryLoading = false;
            }
        }

        searchInput.addEventListener("input", () => {
            delete searchInput.dataset.championId;
            updateSuggestions();
        });
        searchInput.addEventListener("keydown", event => {
            if (event.key === "ArrowDown" && suggestions.length) {
                event.preventDefault();
                suggestionIndex = Math.min(suggestionIndex + 1, suggestions.length - 1);
                renderSuggestions();
            } else if (event.key === "ArrowUp" && suggestions.length) {
                event.preventDefault();
                suggestionIndex = Math.max(suggestionIndex - 1, 0);
                renderSuggestions();
            } else if (event.key === "Enter") {
                event.preventDefault();
                if (suggestionIndex >= 0) selectSuggestion(suggestions[suggestionIndex]);
                else addChampion();
            } else if (event.key === "Escape") {
                suggestionsNode.hidden = true;
                searchInput.setAttribute("aria-expanded", "false");
            }
        });
        document.addEventListener("click", event => {
            if (!event.target.closest(".search-wrap")) {
                suggestionsNode.hidden = true;
                searchInput.setAttribute("aria-expanded", "false");
            }
        });
        root.querySelectorAll(".role-filter").forEach(button => {
            updateFilterButton(button);
            button.addEventListener("mousedown", event => {
                if (event.button === 1) event.preventDefault();
            });
            button.addEventListener("click", event => {
                if (event.button !== 0) return;
                const role = button.dataset.role;
                if (role === "ALL") {
                    resetAllFilters();
                    return;
                }
                setExclusiveRoleFilter(role);
                updateFilterButtons();
                render();
            });
            button.addEventListener("auxclick", event => {
                if (event.button !== 1) return;
                event.preventDefault();
                const role = button.dataset.role;
                if (role === "ALL") return;
                toggleOrRoleFilter(role);
                updateFilterButtons();
                render();
            });
            button.addEventListener("contextmenu", event => {
                event.preventDefault();
                const role = button.dataset.role;
                if (role === "ALL") return;
                toggleExcludedRoleFilter(role);
                updateFilterButtons();
                render();
            });
        });
        root.querySelector("#champselect-pull-sort-order").addEventListener("change", async event => {
            if (event.target.value === "mastery") await loadMasteries();
            else setStatus(masteryStatus, masteryError ? `Tri par maîtrise indisponible : ${masteryError}` : "");
            render();
        });
        Promise.all([loadCatalog(), loadPool()])
            .then(() => updateSuggestions())
            .catch(error => setStatus(settingsStatus, `Impossible de charger ChampSelectPull : ${error.message}`, true));
        pollSelectStatus();
        window.setInterval(pollSelectStatus, 2000);
        })();
    </script>
</body>
</html>
"""


def _champion_image_url(champion_id):
    image_name = CHAMP_IMAGES.get(champion_id)
    if not image_name:
        return ""
    return f"https://ddragon.leagueoflegends.com/cdn/{DD_VERSION}/img/champion/{image_name}"


def _pool_payload():
    preferences = load_pull_preferences()
    champions = [
        {
            "championId": int(champion_id),
            "name": CHAMP_NAMES.get(int(champion_id), f"Champion {champion_id}"),
            "image": _champion_image_url(int(champion_id)),
            "roles": roles,
        }
        for champion_id, roles in preferences["champions"].items()
    ]
    champions.sort(key=lambda champion: champion["name"].casefold())
    return {"champions": champions}


@champselect_pull_bp.route("/")
def index():
    return render_template_string(
        CHAMPSELECT_PULL_HTML,
        update_widget=render_update_widget("ChampSelectPull"),
    )


@champselect_pull_bp.route("/api/catalog")
def catalog():
    champions = [
        {
            "championId": champion_id,
            "name": name,
            "image": _champion_image_url(champion_id),
        }
        for champion_id, name in CHAMP_NAMES.items()
    ]
    champions.sort(key=lambda champion: champion["name"].casefold())
    response = jsonify({"champions": champions, "version": DD_VERSION})
    response.headers["Cache-Control"] = "no-store"
    return response


@champselect_pull_bp.route("/api/pool", methods=["GET", "POST"])
def pool():
    if request.method == "GET":
        try:
            response = jsonify(_pool_payload())
        except (OSError, ValueError, KeyError) as error:
            return jsonify({"error": f"Impossible de lire la configuration ChampSelectPull : {error}"}), 500
        response.headers["Cache-Control"] = "no-store"
        return response

    data = request.get_json(silent=True)
    champion_id = data.get("championId") if isinstance(data, dict) else None
    if not isinstance(champion_id, int) or isinstance(champion_id, bool) or champion_id not in CHAMP_NAMES:
        return jsonify({"error": "championId doit être un identifiant de champion valide."}), 400
    try:
        preferences = load_pull_preferences()
        champion_key = str(champion_id)
        if champion_key in preferences["champions"]:
            return jsonify({"error": "Ce champion est déjà dans le pool."}), 409
        preferences["champions"][champion_key] = ["ALL", "ARAM"]
        save_pull_preferences(preferences)
        return jsonify(_pool_payload()), 201
    except (OSError, ValueError, KeyError) as error:
        return jsonify({"error": f"Impossible de mettre à jour ChampSelectPull : {error}"}), 500


@champselect_pull_bp.route("/api/pool/<int:champion_id>", methods=["PATCH", "DELETE"])
def pool_champion(champion_id):
    if champion_id <= 0:
        return jsonify({"error": "Identifiant de champion inconnu."}), 404
    try:
        preferences = load_pull_preferences()
        champion_key = str(champion_id)
        if champion_key not in preferences["champions"]:
            return jsonify({"error": "Ce champion n’est pas dans le pool."}), 404

        if request.method == "DELETE":
            del preferences["champions"][champion_key]
        else:
            data = request.get_json(silent=True)
            roles = data.get("roles") if isinstance(data, dict) else None
            try:
                preferences["champions"][champion_key] = normalize_roles(roles)
            except ValueError as error:
                return jsonify({"error": str(error)}), 400
        save_pull_preferences(preferences)
        return jsonify(_pool_payload())
    except (OSError, ValueError, KeyError) as error:
        return jsonify({"error": f"Impossible de mettre à jour ChampSelectPull : {error}"}), 500


@champselect_pull_bp.route("/api/select-status")
def select_status():
    payload, status = get_champion_select_status()
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response, status


@champselect_pull_bp.route("/api/masteries")
def masteries():
    payload, status = get_mastery_data(CHAMP_NAMES, CHAMP_IMAGES, DD_VERSION)
    if status == 200:
        payload = add_pull_favorite_flags(payload)
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response, status


def create_standalone_app():
    standalone_app = Flask("champselect_pull_standalone")
    standalone_app.register_blueprint(champselect_pull_bp)
    standalone_app.register_blueprint(update_blueprint)
    return standalone_app


app = create_standalone_app()


def run_champselect_pull_app(open_browser=True):
    print("ChampSelectPull demarre : http://127.0.0.1:5002")
    if open_browser:
        browser_timer = Timer(1.0, _open_app_page, args=("http://127.0.0.1:5002",))
        browser_timer.daemon = True
        browser_timer.start()
    app.run(host="127.0.0.1", port=5002, debug=False, use_reloader=False)


def _open_app_page(url):
    try:
        opened = webbrowser.open(url, new=2)
    except (OSError, webbrowser.Error) as error:
        print(f"Impossible d'ouvrir le navigateur par défaut : {error}")
        return
    if not opened:
        print(f"Impossible d'ouvrir le navigateur par défaut. Ouvre {url} manuellement.")


if __name__ == "__main__":
    run_champselect_pull_app()
