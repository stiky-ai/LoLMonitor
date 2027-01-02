from threading import Timer
import webbrowser

from flask import Blueprint, Flask, jsonify, render_template_string, request, url_for

from challenge_service import (
    get_challenge_data,
    load_tracked_challenge_ids,
    set_challenge_tracked,
)
from mastery_service import load_champion_catalog


challenge_blueprint = Blueprint("challenge_mode", __name__)
_CHAMPION_CATALOG = None

DEFIS_HTML = """
<!doctype html>
<html lang="fr">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="theme-color" content="#07111f">
    <title>LoL Défis</title>
    <style>
        :root { color-scheme:dark; }
        * { box-sizing:border-box; }
        body { margin:0; background:#07111f; color:#e2e8f0; font-family:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif; }
        #challenges-root { width:100%; min-height:100vh; padding:24px clamp(10px,2vw,28px); background:radial-gradient(ellipse at top,#172b46 0,#07111f 55%); }
        #challenges-root header { display:flex; align-items:end; justify-content:space-between; gap:20px; margin-bottom:22px; }
        #challenges-root .eyebrow { color:#7dd3fc; font-size:.75rem; font-weight:800; letter-spacing:.16em; text-transform:uppercase; }
        #challenges-root h1 { margin:8px 0; color:#f8fafc; font-size:clamp(2rem,7vw,3.8rem); letter-spacing:-.06em; line-height:1; }
        #challenges-root .intro { max-width:700px; margin:0; color:#94a3b8; line-height:1.6; }
        #challenges-root .toolbar { display:flex; flex-wrap:wrap; gap:8px; margin:0 0 12px; }
        #challenges-root input,#challenges-root select,#challenges-root button { min-height:38px; border:1px solid #334155; border-radius:9px; font:inherit; }
        #challenges-root input,#challenges-root select { padding:0 11px; background:#0f1b2d; color:#f8fafc; }
        #challenges-root input[type="search"] { flex:1 1 220px; }
        #challenges-root button { padding:0 12px; background:#16263b; color:#e2e8f0; cursor:pointer; }
        #challenges-root button:hover { border-color:#38bdf8; background:#1e3a5f; }
        #challenges-root button:disabled { opacity:.6; cursor:wait; }
        #challenges-root button:focus-visible,#challenges-root input:focus-visible,#challenges-root select:focus-visible { outline:2px solid #38bdf8; outline-offset:2px; }
        #challenge-status { min-height:22px; margin:0 0 18px; color:#a5f3fc; }
        #challenge-status.error { color:#fca5a5; }
        .progress-section { margin:0 0 22px; padding:16px; border:1px solid #263a53; border-radius:14px; background:rgba(12,24,40,.78); }
        .progress-section h2 { margin:0 0 12px; color:#e2e8f0; font-size:1.05rem; }
        .total-progress-section { padding:24px; }
        .total-progress-section h2 { font-size:1.25rem; }
        .total-progress-section .progress-section-note { margin-bottom:14px; }
        .total-progression-rank { display:inline-block; vertical-align:middle; }
        .progress-section p { margin:0 0 10px; color:#94a3b8; font-size:.86rem; }
        .total-progress-section { padding:24px; }
        .total-progress-section h2 { font-size:1.25rem; }
        .total-progress-section .progress-section-note { margin-bottom:14px; }
        .progress-section > summary { display:flex; align-items:center; gap:10px; cursor:pointer; list-style:none; }
        .progress-section > summary::-webkit-details-marker { display:none; }
        .progress-section > summary::before { content:"›"; color:#7dd3fc; font-size:1.35rem; transition:transform .15s ease; }
        .progress-section[open] > summary::before { transform:rotate(90deg); }
        .progress-section > summary h2 { margin:0; }
        .challenge-level { flex:none; padding:3px 7px; border:1px solid #475569; border-radius:999px; color:#cbd5e1; font-size:.68rem; font-weight:800; text-transform:uppercase; }
        .challenge-category { margin:18px 0 0; overflow:hidden; border:1px solid #31445b; border-radius:12px; background:rgba(10,20,34,.8); }
        .challenge-category > summary,.challenge-subcategory > summary { display:flex; align-items:center; gap:10px; padding:12px 14px; color:#e2e8f0; font-weight:800; cursor:pointer; list-style:none; }
        .challenge-category > summary::-webkit-details-marker,.challenge-subcategory > summary::-webkit-details-marker { display:none; }
        .challenge-category > summary::before,.challenge-subcategory > summary::before { content:"›"; color:#7dd3fc; font-size:1.35rem; transition:transform .15s ease; }
        .challenge-category[open] > summary::before,.challenge-subcategory[open] > summary::before { transform:rotate(90deg); }
        .challenge-category > summary { align-items:center; flex-wrap:wrap; justify-content:space-between; }
        .category-title { display:flex; min-width:190px; align-items:center; gap:10px; }
        .category-icon,.subcategory-icon { width:30px; height:30px; object-fit:contain; }
        .group-count { margin-left:auto; color:#94a3b8; font-size:.76rem; font-variant-numeric:tabular-nums; }
        .category-progress-panel,.total-progress-panel { display:grid; min-width:min(100%,240px); flex:1 1 260px; gap:3px; }
        .total-progress-panel { max-width:none; gap:7px; }
        .category-progress-top { display:flex; align-items:center; justify-content:space-between; gap:8px; }
        .category-points { color:#e2e8f0; font-size:.8rem; font-variant-numeric:tabular-nums; }
        .category-progress-panel .progress-track,.total-progress-panel .progress-track { height:6px; margin:2px 0; }
        .total-progress-panel .progress-track { height:12px; }
        .total-progress-panel .category-points { font-size:1.2rem; }
        .total-progress-panel .challenge-level { padding:5px 10px; font-size:.85rem; }
        .total-progress-panel .progress-range { font-size:.82rem; }
        .category-progress-panel .progress-fill,.total-progress-panel .progress-fill { background:var(--rank-color,#0ea5e9); }
        .category-progress-panel .progress-range,.total-progress-panel .progress-range { font-size:.66rem; }
        .challenge-category-content { padding:0 12px 12px; }
        .legacy-challenge-section { margin-top:28px; padding-top:18px; border-top:2px solid #31445b; }
        .challenge-subcategory { margin:9px 0 0; overflow:hidden; border:1px solid #253951; border-radius:10px; background:rgba(16,31,49,.68); }
        .challenge-subcategory > summary { padding:9px 11px; font-size:.9rem; }
        .challenge-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,270px),1fr)); gap:14px; padding-top:10px; }
        .challenge-card { position:relative; display:flex; min-width:0; min-height:300px; flex-direction:column; padding:38px 16px 16px; overflow:hidden; border:1px solid var(--rank-color,#334155); border-radius:4px; background:linear-gradient(155deg,rgba(23,39,61,.96),#0b111a 74%); box-shadow:0 10px 28px rgba(0,0,0,.2); text-align:center; }
        .challenge-card[data-level="NONE"],.category-progress-panel[data-level="NONE"],.total-progress-panel[data-level="NONE"],.total-progression-rank[data-level="NONE"] { --rank-color:#64748b; }
        .challenge-card[data-level="IRON"],.category-progress-panel[data-level="IRON"],.total-progress-panel[data-level="IRON"],.total-progression-rank[data-level="IRON"] { --rank-color:#778b91; }
        .challenge-card[data-level="BRONZE"],.category-progress-panel[data-level="BRONZE"],.total-progress-panel[data-level="BRONZE"],.total-progression-rank[data-level="BRONZE"] { --rank-color:#b8734c; }
        .challenge-card[data-level="SILVER"],.category-progress-panel[data-level="SILVER"],.total-progress-panel[data-level="SILVER"],.total-progression-rank[data-level="SILVER"] { --rank-color:#b9c5cc; }
        .challenge-card[data-level="GOLD"],.category-progress-panel[data-level="GOLD"],.total-progress-panel[data-level="GOLD"],.total-progression-rank[data-level="GOLD"] { --rank-color:#d6ad52; }
        .challenge-card[data-level="PLATINUM"],.category-progress-panel[data-level="PLATINUM"],.total-progress-panel[data-level="PLATINUM"],.total-progression-rank[data-level="PLATINUM"] { --rank-color:#60b9a6; }
        .challenge-card[data-level="DIAMOND"],.category-progress-panel[data-level="DIAMOND"],.total-progress-panel[data-level="DIAMOND"],.total-progression-rank[data-level="DIAMOND"] { --rank-color:#63a6db; }
        .challenge-card[data-level="MASTER"],.category-progress-panel[data-level="MASTER"],.total-progress-panel[data-level="MASTER"],.total-progression-rank[data-level="MASTER"] { --rank-color:#a577d1; }
        .challenge-card[data-level="GRANDMASTER"],.category-progress-panel[data-level="GRANDMASTER"],.total-progress-panel[data-level="GRANDMASTER"],.total-progression-rank[data-level="GRANDMASTER"] { --rank-color:#d75d64; }
        .challenge-card[data-level="CHALLENGER"],.category-progress-panel[data-level="CHALLENGER"],.total-progress-panel[data-level="CHALLENGER"],.total-progression-rank[data-level="CHALLENGER"] { --rank-color:#57c7d7; }
        .challenge-level { border-color:var(--rank-color,#475569); color:var(--rank-color,#cbd5e1); }
        .challenge-card.is-completed { border-color:var(--rank-color,#ffffff); }
        .challenge-rank-ribbon { position:absolute; top:0; left:0; min-width:67px; padding:6px 17px 7px 8px; background:var(--rank-color); color:#07111f; font-size:.77rem; font-weight:900; text-align:left; clip-path:polygon(0 0,100% 0,72% 100%,0 100%); }
        .challenge-rank-points { display:block; font-size:.62rem; opacity:.82; }
        .challenge-art { display:grid; width:112px; height:112px; margin:0 auto 9px; place-items:center; border:4px solid var(--rank-color); border-radius:50%; background:radial-gradient(circle,#213244,#101922 74%); box-shadow:0 0 14px rgba(87,199,215,.22); }
        .challenge-art img { width:94px; height:94px; object-fit:contain; }
        .challenge-card h3 { display:flex; min-height:2.6em; align-items:center; justify-content:center; margin:7px 0; color:#e6e2d5; font-size:1.05rem; line-height:1.28; }
        .challenge-complete { display:inline-block; margin:0 0 5px; padding:3px 7px; border:1px solid var(--rank-color,#334155); border-radius:999px; color:var(--rank-color,#cbd5e1); font-size:.68rem; font-weight:800; }
        .challenge-description { height:1.45em; min-height:0; flex:none; margin:7px 0 10px; overflow:hidden; color:#a5a29a; font-size:.86rem; line-height:1.45; text-overflow:ellipsis; white-space:nowrap; }
        .challenge-progress { display:flex; align-items:flex-start; justify-content:space-between; gap:8px; color:#cbd5e1; font-size:.8rem; font-variant-numeric:tabular-nums; }
        .challenge-progress > span { min-width:0; }
        .challenge-progress > span:last-child { text-align:right; }
        .progress-track { height:7px; overflow:hidden; margin:7px 0 10px; border-radius:999px; background:#0b1220; }
        .progress-fill { height:100%; border-radius:inherit; background:linear-gradient(90deg,#0ea5e9,#22d3ee); }
        .progress-range { display:flex; justify-content:space-between; gap:12px; color:#94a3b8; font-size:.72rem; font-variant-numeric:tabular-nums; }
        .challenge-actions { display:flex; align-items:center; justify-content:center; gap:8px; margin-top:10px; }
        .track-button.is-tracked { border-color:#ca8a04; background:#422006; color:#fde68a; }
        .track-unavailable { color:#64748b; font-size:.76rem; }
        .completed-list { margin-top:10px; padding-top:9px; border-top:1px solid #334155; text-align:left; }
        .completed-list summary { color:#bae6fd; font-size:.82rem; cursor:pointer; }
        .completion-list { display:grid; grid-template-columns:repeat(auto-fill,minmax(46px,1fr)); gap:7px; max-height:285px; overflow:auto; margin:10px 0 0; padding:0 2px 2px; list-style:none; }
        .completion-list li { position:relative; min-width:0; text-align:center; }
        .completion-list img,.completion-fallback { display:block; width:42px; height:42px; margin:0 auto 4px; border:1px solid #475569; border-radius:8px; object-fit:cover; background:#0f172a; }
        .completion-fallback { display:grid; place-items:center; color:#94a3b8; font-size:.7rem; }
        .completion-list span { display:block; overflow:hidden; color:#cbd5e1; font-size:.64rem; text-overflow:ellipsis; white-space:nowrap; }
        .completion-list li.is-completed img { filter:grayscale(1); opacity:.42; }
        .completion-list li.is-completed > span { color:#64748b; }
        .completion-list li.is-completed::after { position:absolute; top:-3px; right:0; display:grid; width:16px; height:16px; place-items:center; border:1px solid #07111f; border-radius:50%; background:#64748b; color:#f8fafc; content:"✓"; font-size:.65rem; font-weight:900; }
        @media (max-width:560px) {
            #challenges-root { padding:14px 10px; }
            #challenges-root header { align-items:flex-start; flex-direction:column; }
            #challenges-root header { gap:10px; margin-bottom:14px; }
            #challenges-root input[type="search"] { flex-basis:100%; }
            #challenges-root input,#challenges-root select,#challenges-root button { min-height:44px; }
            #challenges-root .toolbar { gap:6px; }
            .progress-section { margin-bottom:14px; padding:12px; }
            .total-progress-section { padding:14px; }
            .category-title { min-width:0; flex:1 1 100%; }
            .category-progress-panel,.total-progress-panel { min-width:0; flex-basis:100%; }
            .challenge-grid { grid-template-columns:minmax(0,1fr); gap:9px; }
            .challenge-card { min-height:0; padding:36px 12px 12px; }
            .challenge-art { width:96px; height:96px; }
            .challenge-art img { width:80px; height:80px; }
            .progress-section > summary,.challenge-category > summary,.challenge-subcategory > summary { min-height:44px; }
        }
    </style>
</head>
<body>
    <main id="challenges-root" data-challenge-api-url="{{ challenge_api_url }}">
        <header>
            <div>
                <div class="eyebrow">League of Legends</div>
                <h1>Défis</h1>
                <p class="intro">Explore les défis du compte connecté, leur progression et les listes de champions, d’objets ou de skins complétés lorsque le client les fournit. Suis un défi avec liste de champions pour ajouter des étoiles dans LoLMastery.</p>
            </div>
        </header>
        <section class="progress-section total-progress-section" aria-labelledby="total-progression-heading">
            <h2 id="total-progression-heading">Progression totale <span id="total-progression-rank" class="challenge-level total-progression-rank"></span></h2>
            <p class="progress-section-note">Les points Héritage sont affichés séparément et ne comptent pas dans le total.</p>
            <p id="total-progression-empty">Chargement…</p>
            <div id="total-progression"></div>
        </section>
        <section class="progress-section" aria-labelledby="tracked-challenges-heading">
            <h2 id="tracked-challenges-heading">Défis suivis</h2>
            <p id="tracked-challenges-empty">Chargement…</p>
            <div id="tracked-challenge-list" class="challenge-grid"></div>
        </section>
        <details id="near-completion-section" class="progress-section" aria-labelledby="near-challenges-heading" open>
            <summary><h2 id="near-challenges-heading">Défis presque atteints</h2></summary>
            <p id="near-challenges-empty">Chargement…</p>
            <div id="near-challenge-list" class="challenge-grid"></div>
        </details>
        <div class="toolbar" aria-label="Filtres des défis">
            <input id="challenge-search" type="search" placeholder="Rechercher un défi…" aria-label="Rechercher un défi">
            <select id="challenge-category" aria-label="Filtrer par catégorie">
                <option value="">Toutes les catégories</option>
            </select>
            <button id="challenge-refresh" type="button">Actualiser</button>
        </div>
        <p id="challenge-status" role="status" aria-live="polite">Chargement des défis…</p>
        <div id="challenge-list" aria-live="polite"></div>
        <div id="legacy-challenge-list" class="legacy-challenge-section" hidden></div>
    </main>
    <script>
        let challenges = [];
        let championCatalog = [];
        let challengeProgression = null;
        let trackedChallengeIds = new Set();
        const expandedCategories = new Set();
        const expandedSubcategories = new Set();
        const challengeApiUrl = document.getElementById("challenges-root").dataset.challengeApiUrl;
        const statusNode = document.getElementById("challenge-status");
        const listNode = document.getElementById("challenge-list");
        const trackedNode = document.getElementById("tracked-challenge-list");
        const trackedEmptyNode = document.getElementById("tracked-challenges-empty");
        const nearNode = document.getElementById("near-challenge-list");
        const nearEmptyNode = document.getElementById("near-challenges-empty");
        const totalProgressionNode = document.getElementById("total-progression");
        const totalProgressionEmptyNode = document.getElementById("total-progression-empty");
        const totalProgressionRankNode = document.getElementById("total-progression-rank");
        const legacyNode = document.getElementById("legacy-challenge-list");
        const levelNames = {
            NONE: "Non classé", IRON: "Fer", BRONZE: "Bronze", SILVER: "Argent",
            GOLD: "Or", PLATINUM: "Platine", DIAMOND: "Diamant",
            MASTER: "Maître", GRANDMASTER: "Grand maître", CHALLENGER: "Challenger"
        };

        function formatNumber(value) {
            return Number(value).toLocaleString("fr-FR", {maximumFractionDigits: 2});
        }

        function completionSummary(challenge) {
            const summary = document.createElement("summary");
            const isChampionList = challenge.idListType === "CHAMPION";
            summary.textContent = isChampionList
                ? `Voir les champions · ${challenge.completedIds.length} / ${championCatalog.length} validés`
                : challenge.availableIds.length
                    ? `Voir les complétions · ${challenge.completedIds.length} / ${challenge.availableIds.length}`
                    : `Voir les complétions · ${challenge.completedIds.length}`;
            return summary;
        }

        function renderCompletionList(challenge, details) {
            if (details.dataset.loaded === "true") return;
            const isChampionList = challenge.idListType === "CHAMPION";
            const completedIds = new Set(challenge.completedIds);
            const entries = isChampionList
                ? championCatalog.map(champion => ({
                    ...champion,
                    completed: completedIds.has(champion.id)
                }))
                : challenge.completedEntries;
            if (!entries.length) return;

            const list = document.createElement("ul");
            list.className = "completion-list";
            entries.forEach(entry => {
                const item = document.createElement("li");
                if (entry.completed) {
                    item.classList.add("is-completed");
                    item.setAttribute("aria-label", `${entry.name}, complété`);
                }
                if (entry.image) {
                    const image = document.createElement("img");
                    image.src = entry.image;
                    image.alt = "";
                    image.loading = "lazy";
                    image.title = entry.name;
                    image.addEventListener("error", () => {
                        const fallback = document.createElement("span");
                        fallback.className = "completion-fallback";
                        fallback.textContent = entry.fallback || "ID";
                        fallback.title = entry.name;
                        image.replaceWith(fallback);
                    }, {once: true});
                    item.append(image);
                } else {
                    const fallback = document.createElement("span");
                    fallback.className = "completion-fallback";
                    fallback.textContent = entry.fallback || (isChampionList ? "?" : "ID");
                    fallback.title = entry.name;
                    item.append(fallback);
                }
                const name = document.createElement("span");
                name.textContent = entry.name;
                item.append(name);
                list.append(item);
            });
            details.append(list);
            details.dataset.loaded = "true";
        }

        function renderChallenge(challenge) {
            const card = document.createElement("article");
            card.className = `challenge-card${challenge.isCompleted ? " is-completed" : ""}`;
            card.dataset.level = challenge.currentLevel;
            const rank = document.createElement("span");
            rank.className = "challenge-rank-ribbon";
            const rankName = levelNames[challenge.currentLevel] || challenge.currentLevel;
            rank.append(document.createTextNode(rankName));
            const points = document.createElement("span");
            points.className = "challenge-rank-points";
            points.textContent = `${formatNumber(challenge.pointsAwarded)} pts`;
            rank.append(points);
            rank.title = `${rankName} · ${formatNumber(challenge.pointsAwarded)} points`;
            rank.setAttribute("aria-label", rank.title);
            card.append(rank);
            if (challenge.icon) {
                const art = document.createElement("div");
                art.className = "challenge-art";
                const icon = document.createElement("img");
                icon.src = challenge.icon;
                icon.alt = "";
                icon.loading = "lazy";
                icon.addEventListener("error", () => art.remove(), {once: true});
                art.append(icon);
                card.append(art);
            }
            const title = document.createElement("h3");
            title.textContent = challenge.name;
            card.append(title);
            if (challenge.isCompleted) {
                const completed = document.createElement("span");
                completed.className = "challenge-complete";
                completed.textContent = "Défi accompli ✓";
                card.append(completed);
            }

            const description = document.createElement("p");
            description.className = "challenge-description";
            description.textContent = challenge.description;
            description.title = challenge.description;

            const progress = document.createElement("div");
            progress.className = "challenge-progress";
            const value = document.createElement("span");
            value.textContent = Number.isFinite(challenge.progressPercent)
                ? `Progression : ${formatNumber(challenge.currentValue)} · ${formatNumber(challenge.progressPercent)} %`
                : `Progression : ${formatNumber(challenge.currentValue)}`;
            const type = document.createElement("span");
            if (challenge.idListType === "CHAMPION") {
                type.textContent = `${challenge.completedIds.length} / ${championCatalog.length} champion(s)`;
            } else if (["ITEM", "CHAMPION_SKIN"].includes(challenge.idListType)) {
                type.textContent = challenge.availableIds.length
                    ? `${challenge.completedIds.length} / ${challenge.availableIds.length} complété(s)`
                    : `${challenge.completedIds.length} complété(s)`;
            }
            progress.append(value, type);

            card.append(description, progress);
            if (Number.isFinite(challenge.progressPercent)) {
                const track = document.createElement("div");
                track.className = "progress-track";
                track.setAttribute("aria-label", `Progression vers le prochain palier : ${formatNumber(challenge.progressPercent)} %`);
                const fill = document.createElement("div");
                fill.className = "progress-fill";
                fill.style.width = `${challenge.progressPercent}%`;
                track.append(fill);
                card.append(track);
                const lowerBound = challenge.isReverseDirection
                    ? challenge.nextThreshold
                    : Number.isFinite(challenge.currentThreshold)
                        ? challenge.currentThreshold
                        : 0;
                const upperBound = challenge.isReverseDirection
                    ? challenge.currentThreshold
                    : challenge.nextThreshold;
                const range = document.createElement("div");
                range.className = "progress-range";
                const minimum = document.createElement("span");
                minimum.textContent = `Min : ${formatNumber(Math.min(lowerBound, upperBound))}`;
                const maximum = document.createElement("span");
                maximum.textContent = `Max : ${formatNumber(Math.max(lowerBound, upperBound))}`;
                range.append(minimum, maximum);
                card.append(range);
            }

            if (challenge.idListType === "CHAMPION") {
                const actions = document.createElement("div");
                actions.className = "challenge-actions";
                const trackButton = document.createElement("button");
                const isTracked = trackedChallengeIds.has(challenge.id);
                trackButton.className = `track-button${isTracked ? " is-tracked" : ""}`;
                trackButton.type = "button";
                trackButton.setAttribute("aria-pressed", String(isTracked));
                trackButton.textContent = isTracked ? "★ Suivi" : "☆ Suivre";
                trackButton.addEventListener("click", () => toggleTracking(challenge, trackButton));
                actions.append(trackButton);
                card.append(actions);

            } else {
                if (challenge.idListType !== "NONE") {
                    const note = document.createElement("p");
                    note.className = "track-unavailable";
                    note.textContent = "Ce défi ne fournit pas de liste de champions à annoter dans Mastery.";
                    card.append(note);
                }
            }
            if (challenge.idListType !== "NONE") {
                const details = document.createElement("details");
                details.className = "completed-list";
                details.append(completionSummary(challenge));
                details.addEventListener("toggle", () => renderCompletionList(challenge, details));
                card.append(details);
            }
            return card;
        }

        function appendOptionalIcon(parent, src, className, alt = "") {
            if (!src) return;
            const image = document.createElement("img");
            image.className = className;
            image.src = src;
            image.alt = alt;
            image.loading = "lazy";
            image.addEventListener("error", () => image.remove(), {once: true});
            parent.append(image);
        }

        function renderProgressSections() {
            const tracked = challenges
                .filter(challenge => trackedChallengeIds.has(challenge.id))
                .sort((left, right) => left.name.localeCompare(right.name, "fr"));
            trackedNode.replaceChildren(...tracked.map(renderChallenge));
            trackedEmptyNode.hidden = tracked.length > 0;
            if (!tracked.length) {
                trackedEmptyNode.textContent = trackedChallengeIds.size
                    ? "Les défis suivis ne sont pas disponibles dans les données du client."
                    : "Aucun défi suivi pour le moment.";
            }

            const near = challenges
                .filter(challenge =>
                    !challenge.isCompleted
                    && Number.isFinite(challenge.progressPercent)
                    && challenge.progressPercent >= 80
                )
                .sort((left, right) => right.progressPercent - left.progressPercent);
            nearNode.replaceChildren(...near.map(renderChallenge));
            nearEmptyNode.hidden = near.length > 0;
            nearEmptyNode.textContent = "Aucun défi non terminé n’a atteint 80 % de son prochain palier mesurable.";
        }

        function renderProgressMeter(progression, className, showRank = true) {
            const panel = document.createElement("div");
            panel.className = className;
            if (progression.currentLevel) panel.dataset.level = progression.currentLevel;
            const heading = document.createElement("div");
            heading.className = "category-progress-top";
            const points = document.createElement("span");
            points.className = "category-points";
            points.textContent = `${formatNumber(progression.pointsAwarded)} pts`;
            heading.append(points);
            if (showRank && progression.isRanked && progression.currentLevel) {
                const rank = document.createElement("span");
                rank.className = "challenge-level";
                rank.dataset.level = progression.currentLevel;
                rank.textContent = levelNames[progression.currentLevel] || progression.currentLevel;
                heading.append(rank);
            }
            panel.append(heading);

            if (progression.isRanked
                && Number.isFinite(progression.progressPercent)
                && Number.isFinite(progression.nextThreshold)) {
                const track = document.createElement("div");
                track.className = "progress-track";
                track.setAttribute(
                    "aria-label",
                    `Progression ${formatNumber(progression.progressPercent)} % vers le prochain rang`
                );
                const fill = document.createElement("div");
                fill.className = "progress-fill";
                fill.style.width = `${progression.progressPercent}%`;
                track.append(fill);
                panel.append(track);

                const minimumValue = Number.isFinite(progression.currentThreshold)
                    ? progression.currentThreshold
                    : 0;
                const range = document.createElement("div");
                range.className = "progress-range";
                const minimum = document.createElement("span");
                minimum.textContent = `Min : ${formatNumber(Math.min(minimumValue, progression.nextThreshold))}`;
                const maximum = document.createElement("span");
                maximum.textContent = `Max : ${formatNumber(Math.max(minimumValue, progression.nextThreshold))}`;
                range.append(minimum, maximum);
                panel.append(range);
            }
            return panel;
        }

        function renderTotalProgression(progression) {
            const level = progression.total.currentLevel;
            totalProgressionRankNode.textContent = levelNames[level] || level;
            totalProgressionRankNode.dataset.level = level;
            totalProgressionNode.replaceChildren(
                renderProgressMeter(progression.total, "total-progress-panel", false)
            );
            totalProgressionEmptyNode.hidden = true;
        }

        function makeGroupSummary(details, name, icon, count, iconClass, progression = null) {
            const summary = document.createElement("summary");
            const identity = document.createElement("span");
            identity.className = "category-title";
            appendOptionalIcon(identity, icon, iconClass);
            const title = document.createElement("span");
            title.textContent = name;
            const total = document.createElement("span");
            total.className = "group-count";
            total.textContent = `${count} défi(s)`;
            identity.append(title, total);
            summary.append(identity);
            if (progression) {
                summary.append(renderProgressMeter(progression, "category-progress-panel"));
            }
            details.append(summary);
            return summary;
        }

        function renderCategory(categoryId, category, hasSearch) {
            const details = document.createElement("details");
            details.className = "challenge-category";
            details.open = hasSearch || expandedCategories.has(categoryId);
            const summary = makeGroupSummary(
                details,
                category.name,
                category.icon,
                category.challenges.length,
                "category-icon",
                category.progression
            );
            summary.addEventListener("click", () => {
                if (details.open) expandedCategories.delete(categoryId);
                else expandedCategories.add(categoryId);
            });

            const content = document.createElement("div");
            content.className = "challenge-category-content";
            const subcategories = new Map();
            const ungrouped = [];
            category.challenges.forEach(challenge => {
                if (!challenge.subcategoryId || !challenge.subcategoryName) {
                    ungrouped.push(challenge);
                    return;
                }
                const key = String(challenge.subcategoryId);
                if (!subcategories.has(key)) {
                    subcategories.set(key, {
                        id: key,
                        name: challenge.subcategoryName,
                        icon: challenge.subcategoryIcon,
                        challenges: []
                    });
                }
                subcategories.get(key).challenges.push(challenge);
            });

            if (ungrouped.length) {
                const grid = document.createElement("div");
                grid.className = "challenge-grid";
                ungrouped
                    .sort((left, right) => left.name.localeCompare(right.name, "fr"))
                    .forEach(challenge => grid.append(renderChallenge(challenge)));
                content.append(grid);
            }
            [...subcategories.values()]
                .sort((left, right) => left.name.localeCompare(right.name, "fr"))
                .forEach(subcategory => {
                    const group = document.createElement("details");
                    group.className = "challenge-subcategory";
                    group.open = hasSearch || expandedSubcategories.has(subcategory.id);
                    const summary = makeGroupSummary(
                        group,
                        subcategory.name,
                        subcategory.icon,
                        subcategory.challenges.length,
                        "subcategory-icon"
                    );
                    summary.addEventListener("click", () => {
                        if (group.open) expandedSubcategories.delete(subcategory.id);
                        else expandedSubcategories.add(subcategory.id);
                    });
                    const grid = document.createElement("div");
                    grid.className = "challenge-grid";
                    subcategory.challenges
                        .sort((left, right) => left.name.localeCompare(right.name, "fr"))
                        .forEach(challenge => grid.append(renderChallenge(challenge)));
                    group.append(grid);
                    content.append(group);
                });
            details.append(content);
            return details;
        }

        function render() {
            const query = document.getElementById("challenge-search").value.trim().toLocaleLowerCase("fr");
            const categoryFilter = document.getElementById("challenge-category").value;
            renderProgressSections();
            const categoryProgressions = new Map(
                challengeProgression.categories.map(category => [category.category, category])
            );
            const filtered = challenges.filter(challenge => {
                const searchable = [
                    challenge.name,
                    challenge.description,
                    challenge.categoryName,
                    challenge.subcategoryName || ""
                ].join(" ").toLocaleLowerCase("fr");
                return (!categoryFilter || challenge.category === categoryFilter)
                    && (!query || searchable.includes(query));
            });
            const categories = new Map();
            filtered.forEach(challenge => {
                if (!categories.has(challenge.category)) categories.set(challenge.category, {
                    name: challenge.categoryName,
                    icon: challenge.categoryIcon,
                    progression: categoryProgressions.get(challenge.category),
                    challenges: []
                });
                categories.get(challenge.category).challenges.push(challenge);
            });
            const legacyCategory = categories.get("LEGACY");
            categories.delete("LEGACY");

            listNode.replaceChildren();
            [...categories.entries()]
                .sort((left, right) => left[1].name.localeCompare(right[1].name, "fr"))
                .forEach(([categoryId, category]) => {
                    listNode.append(renderCategory(categoryId, category, Boolean(query)));
                });
            legacyNode.replaceChildren();
            legacyNode.hidden = !legacyCategory;
            if (legacyCategory) {
                legacyNode.append(renderCategory("LEGACY", legacyCategory, Boolean(query)));
            }
            statusNode.textContent = filtered.length
                ? `${filtered.length} défi(s) affiché(s) · ${trackedChallengeIds.size} suivi(s).`
                : "Aucun défi ne correspond à ces filtres.";
        }

        async function toggleTracking(challenge, button) {
            const tracked = !trackedChallengeIds.has(challenge.id);
            button.disabled = true;
            try {
                const response = await fetch(`${challengeApiUrl}/${challenge.id}/tracking`, {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({tracked})
                });
                const data = await response.json();
                if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                if (!Array.isArray(data.trackedChallengeIds)) throw new Error("Format des défis suivis invalide.");
                trackedChallengeIds = new Set(data.trackedChallengeIds);
                render();
            } catch (error) {
                statusNode.classList.add("error");
                statusNode.textContent = `Impossible de modifier le suivi : ${error.message}`;
            } finally {
                button.disabled = false;
            }
        }

        async function loadChallenges() {
            statusNode.classList.remove("error");
            statusNode.textContent = "Chargement des défis…";
            try {
                const response = await fetch(challengeApiUrl, {cache: "no-store"});
                const data = await response.json();
                if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                if (!Array.isArray(data.challenges)
                    || !Array.isArray(data.trackedChallengeIds)
                    || !Array.isArray(data.champions)
                    || !data.progression
                    || !data.progression.total
                    || !Array.isArray(data.progression.categories)) {
                    throw new Error("Format des défis invalide.");
                }
                challenges = data.challenges;
                championCatalog = data.champions;
                challengeProgression = data.progression;
                trackedChallengeIds = new Set(data.trackedChallengeIds);
                renderTotalProgression(challengeProgression);
                const categorySelect = document.getElementById("challenge-category");
                const selectedCategory = categorySelect.value;
                categorySelect.replaceChildren(new Option("Toutes les catégories", ""));
                const categories = new Map(challenges.map(challenge => [
                    challenge.category,
                    challenge.categoryName
                ]));
                [...categories.entries()]
                    .sort((left, right) => left[1].localeCompare(right[1], "fr"))
                    .forEach(([id, name]) => categorySelect.add(new Option(name, id)));
                if (categories.has(selectedCategory)) categorySelect.value = selectedCategory;
                render();
            } catch (error) {
                statusNode.classList.add("error");
                statusNode.textContent = `Chargement des défis impossible : ${error.message}`;
                listNode.replaceChildren();
                totalProgressionEmptyNode.hidden = false;
                totalProgressionEmptyNode.textContent = "Progression totale indisponible.";
                totalProgressionNode.replaceChildren();
                totalProgressionRankNode.textContent = "";
                delete totalProgressionRankNode.dataset.level;
                trackedEmptyNode.hidden = false;
                trackedEmptyNode.textContent = "Défis suivis indisponibles.";
                trackedNode.replaceChildren();
                nearEmptyNode.hidden = false;
                nearEmptyNode.textContent = "Défis presque atteints indisponibles.";
                nearNode.replaceChildren();
                legacyNode.replaceChildren();
                legacyNode.hidden = true;
            }
        }

        document.getElementById("challenge-search").addEventListener("input", render);
        document.getElementById("challenge-category").addEventListener("change", render);
        document.getElementById("challenge-refresh").addEventListener("click", loadChallenges);
        loadChallenges();
    </script>
</body>
</html>
"""


def _get_champion_catalog():
    global _CHAMPION_CATALOG
    if _CHAMPION_CATALOG is None:
        _CHAMPION_CATALOG = load_champion_catalog()
    return _CHAMPION_CATALOG


def _json_response(payload, status):
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response, status


@challenge_blueprint.route("/")
def index():
    return render_template_string(
        DEFIS_HTML,
        challenge_api_url=url_for(".challenge_list"),
    )


@challenge_blueprint.route("/api/challenges")
def challenge_list():
    payload, status = get_challenge_data(include_metadata=True)
    if status != 200:
        return _json_response(payload, status)
    try:
        tracked_ids = load_tracked_challenge_ids()
    except (OSError, ValueError) as error:
        return _json_response({"error": f"Lecture des défis suivis impossible : {error}"}, 500)

    champion_names, champion_images, version = _get_champion_catalog()
    if any(
        challenge["idListType"] == "CHAMPION"
        for challenge in payload["challenges"]
    ) and not champion_names:
        return _json_response(
            {"error": "Catalogue des champions indisponible; impossible de remplir les listes."},
            502,
        )
    payload["champions"] = sorted(
        [{
            "id": champion_id,
            "name": name,
            "image": (
                f"https://ddragon.leagueoflegends.com/cdn/{version}/img/champion/"
                f"{champion_images[champion_id]}"
                if champion_id in champion_images
                else None
            ),
            "fallback": name[:1].upper() if name else "?",
        } for champion_id, name in champion_names.items()],
        key=lambda champion: champion["name"],
    )
    for challenge in payload["challenges"]:
        challenge["completedEntries"] = []
        if challenge["idListType"] == "CHAMPION":
            entries = []
            for champion_id in challenge["completedIds"]:
                entries.append({
                    "id": champion_id,
                    "name": champion_names.get(champion_id, f"Champion {champion_id}"),
                    "image": (
                        f"https://ddragon.leagueoflegends.com/cdn/{version}/img/champion/"
                        f"{champion_images[champion_id]}"
                        if champion_id in champion_images
                        else None
                    ),
                    "fallback": "?",
                })
            challenge["completedEntries"] = sorted(entries, key=lambda entry: entry["name"])
        elif challenge["idListType"] == "ITEM":
            challenge["completedEntries"] = [{
                "id": item_id,
                "name": f"Objet {item_id}",
                "image": f"https://ddragon.leagueoflegends.com/cdn/{version}/img/item/{item_id}.png",
                "fallback": "ID",
            } for item_id in challenge["completedIds"]]
        elif challenge["idListType"] == "CHAMPION_SKIN":
            challenge["completedEntries"] = [{
                "id": skin_id,
                "name": f"Skin {skin_id}",
                "image": None,
                "fallback": "ID",
            } for skin_id in challenge["completedIds"]]
    payload["trackedChallengeIds"] = tracked_ids
    return _json_response(payload, 200)


@challenge_blueprint.route("/api/challenges/<int:challenge_id>/tracking", methods=["POST"])
def challenge_tracking(challenge_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or not isinstance(body.get("tracked"), bool):
        return _json_response({"error": "L’état de suivi doit être un booléen."}, 400)
    tracked = body["tracked"]

    if tracked:
        payload, status = get_challenge_data()
        if status != 200:
            return _json_response(payload, status)
        challenge = next(
            (item for item in payload["challenges"] if item["id"] == challenge_id),
            None,
        )
        if challenge is None:
            return _json_response({"error": "Défi introuvable dans le client."}, 404)
        if challenge["idListType"] != "CHAMPION":
            return _json_response(
                {"error": "Ce défi ne fournit pas de liste de champions à suivre dans Mastery."},
                400,
            )

    try:
        tracked_ids = set_challenge_tracked(challenge_id, tracked)
    except (OSError, ValueError) as error:
        return _json_response({"error": f"Enregistrement du suivi impossible : {error}"}, 500)
    return _json_response({"trackedChallengeIds": tracked_ids}, 200)


app = Flask(__name__)
app.register_blueprint(challenge_blueprint)


def run_defis_app(open_browser=True):
    url = "http://127.0.0.1:5003"
    print(f"LoL Défis démarre : {url}")
    if open_browser:
        browser_timer = Timer(1.0, _open_app_page, args=(url,))
        browser_timer.daemon = True
        browser_timer.start()
    app.run(host="127.0.0.1", port=5003, debug=False, use_reloader=False)


def _open_app_page(url):
    try:
        opened = webbrowser.open(url, new=2)
    except (OSError, webbrowser.Error) as error:
        print(f"Impossible d'ouvrir le navigateur par défaut : {error}")
        return
    if not opened:
        print(f"Impossible d'ouvrir le navigateur par défaut. Ouvre {url} manuellement.")


if __name__ == "__main__":
    run_defis_app()
