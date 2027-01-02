# hud_monitor.py
# =========================================================
# 🎮 LoL/TFT HUD - Monitoring + LoL Skins + TFT Random
# =========================================================

from flask import Flask, jsonify, render_template_string, request
from app_data import get_app_data_directory, get_preference_file
import requests
import urllib3
import json
import os
import re
import sqlite3
import unicodedata
import webbrowser
from threading import Timer
from html import unescape

from lol_mastery import (
    CHAMP_IMAGES as MASTERY_CHAMP_IMAGES,
    CHAMP_NAMES as MASTERY_CHAMP_NAMES,
    DD_VERSION as MASTERY_DD_VERSION,
    MASTERY_HTML,
    get_champion_select_pool,
    get_gameflow_phase,
    get_mastery_data,
    get_post_game_mastery_update,
)
from champselect_pull import champselect_pull_bp
from champselect_pull_service import add_pull_favorite_flags
from challenge_service import get_tracked_challenges_for_mastery
from defis import challenge_blueprint
from mastery_service import (
    get_champion_select_navigation_state,
    get_lcu_current_summoner,
    get_lcu_match_history_page,
)
from match_history_service import (
    get_collector_status,
    get_history_augment_stats,
    get_history_account_record,
    get_history_champion_stats,
    get_history_stats,
    import_lcu_match_history,
    list_history_accounts,
    list_history_games,
    list_history_players,
    repair_history_game,
    start_history_collector,
)
from riot_rank_service import (
    RiotRankError,
    clear_rank_settings,
    get_rank_job_status,
    get_rank_settings,
    save_rank_settings,
    start_current_rank_enrichment,
    start_match_rank_capture,
)
from match_history_view import HISTORY_HTML
from scripts.import_augment_descriptions import (
    download_augment_descriptions,
    write_augment_description_cache,
)
from update_service import render_update_widget, update_blueprint

urllib3.disable_warnings()

app = Flask(__name__)
app.register_blueprint(champselect_pull_bp, url_prefix="/champselect-pull")
app.register_blueprint(challenge_blueprint, url_prefix="/defis")
app.register_blueprint(update_blueprint)

LOL_PREFS_FILE = get_preference_file("skin_prefs.json")
TFT_PREFS_FILE = get_preference_file("tft_prefs.json")

CHAMP_NAMES = {}
DD_VERSION = "latest"
_HISTORY_AUGMENT_CATALOG = None
_HISTORY_AUGMENT_DESCRIPTIONS = None
_HISTORY_AUGMENT_DESCRIPTION_ERROR = None
_HISTORY_AUGMENT_CATALOG_URL = (
    "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/"
    "global/fr_fr/v1/cherry-augments.json"
)
_HISTORY_AUGMENT_DESCRIPTIONS_PATH = get_app_data_directory() / "augment_effects_fr.json"


def _clean_history_augment_description(description):
    if not isinstance(description, str):
        return ""
    description = re.sub(r"<br\s*/?>", "\n", description, flags=re.IGNORECASE)
    description = re.sub(
        r"</(?:p|section|mainText)>",
        "\n",
        description,
        flags=re.IGNORECASE,
    )
    description = unescape(re.sub(r"<[^>]*>", "", description))
    lines = [" ".join(line.split()) for line in description.splitlines()]
    return "\n".join(line for line in lines if line)


def _load_history_augment_descriptions():
    try:
        with open(_HISTORY_AUGMENT_DESCRIPTIONS_PATH, "r", encoding="utf-8") as file:
            bundle = json.load(file)
    except FileNotFoundError:
        descriptions = download_augment_descriptions()
        write_augment_description_cache(
            descriptions,
            _HISTORY_AUGMENT_DESCRIPTIONS_PATH,
        )
        return descriptions
    effects = bundle.get("effects") if isinstance(bundle, dict) else None
    if not isinstance(effects, dict) or not effects:
        raise ValueError("Le fichier local des effets d’augmentations est invalide.")
    descriptions = {
        str(augment_id): description.strip()
        for augment_id, description in effects.items()
        if str(augment_id).isdigit()
        and isinstance(description, str)
        and description.strip()
    }
    if not descriptions:
        raise ValueError("Le fichier local des effets d’augmentations est vide.")
    return descriptions

def load_champ_names():
    global CHAMP_NAMES, DD_VERSION
    try:
        versions = requests.get("https://ddragon.leagueoflegends.com/api/versions.json").json()
        DD_VERSION = versions[0]
        data = requests.get(f"https://ddragon.leagueoflegends.com/cdn/{DD_VERSION}/data/fr_FR/champion.json").json()
        CHAMP_NAMES = {int(ch["key"]): ch["name"] for ch in data["data"].values()}
        print(f"✅ {len(CHAMP_NAMES)} noms de champions chargés ({DD_VERSION})")
    except Exception as e:
        print(f"⚠️ Erreur Data Dragon : {e}")

load_champ_names()

def load_prefs(file_path):
    if os.path.exists(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                data.setdefault("favorites", {})
                data.setdefault("library", {})
                data.setdefault("automation_enabled", True)
                icon_prefs = data.setdefault("summoner_icon", {})
                icon_prefs.setdefault("default", None)
                icon_prefs.setdefault("champion_overrides", {})
                icon_prefs.setdefault("inventory", [])
                return data
        except Exception as e:
            print(f"Erreur lecture {file_path} : {e}")
            return {"favorites": {}, "library": {}, "automation_enabled": True, "summoner_icon": {"default": None, "champion_overrides": {}, "inventory": []}}
    print(f"Fichier {file_path} introuvable, template vide retourné")
    return {"favorites": {}, "library": {}, "automation_enabled": True, "summoner_icon": {"default": None, "champion_overrides": {}, "inventory": []}}

def save_prefs(data, file_path):
    try:
        data.setdefault("automation_enabled", True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        print(f"{file_path} sauvegardé")
        return True
    except Exception as e:
        print(f"Erreur sauvegarde {file_path} : {e}")
        return False

MAIN_HTML = """
<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#020617">
<title>LoL/TFT HUD</title>
<style>
body {background:#020617;color:white;font-family:Arial,sans-serif;margin:0;}
.header {text-align:center;padding:15px;}
h1 {margin:10px 0;font-size:2.4rem;}
.diff {font-size:28px;font-weight:bold;color:#facc15;margin:15px 0;}
.nav-buttons {margin:20px 0;}
.nav-btn {padding:12px 24px;margin:0 10px;font-size:1.2rem;border:none;border-radius:10px;cursor:pointer;background:#334155;color:white;}
.nav-btn.active {background:#1e40af;}
.nav-btn:hover {background:#475569;}
.automation-controls {display:flex;justify-content:center;flex-wrap:wrap;gap:12px;margin:12px 0;}
.automation-control {display:flex;align-items:center;gap:10px;padding:8px 14px;border:1px solid #334155;border-radius:10px;background:#0f172a;color:#cbd5e1;}
.automation-control input {width:18px;height:18px;margin:0;accent-color:#22c55e;}
.automation-control .automation-state {min-width:34px;color:#22c55e;font-weight:700;}
.automation-control .automation-state.off {color:#f87171;}
#automation-error {min-height:1.2em;color:#fca5a5;}
.container {display:flex;justify-content:space-between;padding:0 20px;gap:30px;width:100%;box-sizing:border-box;}
.team {width:48%;background:#0f172a;padding:18px;border-radius:14px;box-shadow:0 4px 15px rgba(0,0,0,0.5);}
.player {background:#1e293b;margin:12px 0;padding:14px;border-radius:10px;}
#monitoring .player-heading {display:flex;align-items:center;gap:10px;min-width:0;color:#e2e8f0;font-size:1rem;font-weight:750;}
#monitoring .player-heading > span:last-child {min-width:0;overflow-wrap:anywhere;}
#monitoring .champion-icon-frame {position:relative;display:block;width:42px;height:42px;flex:0 0 42px;overflow:hidden;border:1px solid rgba(148,163,184,.28);border-radius:11px;background:#0b1422;}
#monitoring .champion-icon-frame img {display:block;width:100%;height:100%;object-fit:cover;}
#monitoring .champion-icon-placeholder {display:grid;place-items:center;color:#94a3b8;font-size:.82rem;font-weight:800;}
#monitoring .champion-icon-placeholder[hidden] {display:none;}
.gold {color:#facc15;font-weight:bold;font-size:1.15rem;}
.timer {color:#22c55e;font-weight:bold;}
.team-header {
    margin: 0 0 15px 0;
    font-size: 1.8rem;
    font-weight: bold;
    padding: 8px 0;
}
.align-right {text-align: right !important;}
.align-left {text-align: left !important;}
.gold-green {color: #22c55e !important;}
.gold-red {color: #ef4444 !important;}
#lol-settings, #tft-settings {display:none;padding:30px;background:#0f172a;border-radius:14px;margin:25px;}
#mastery-settings {display:none;width:100%;max-width:none;margin:0;padding:0;border:0;border-radius:0;background:transparent;box-shadow:none;}
#champselect-pull-settings {display:none;width:100%;max-width:none;margin:0;padding:0;border:0;border-radius:0;background:transparent;box-shadow:none;}
.search {width:100%;padding:16px;margin-bottom:25px;background:#1e293b;border:none;border-radius:12px;color:white;font-size:1.15rem;box-sizing:border-box;}
#lol-prefs-list, #tft-prefs-list {display:grid;grid-template-columns:repeat(auto-fill, minmax(380px, 1fr));gap:20px;}
.champ-card, .tft-card {background:#1e293b;border-radius:12px;overflow:hidden;box-shadow:0 4px 15px rgba(0,0,0,0.5);}
.card-header {background:#0f172a;padding:16px 20px;font-size:1.35rem;font-weight:bold;color:#60a5fa;border-bottom:1px solid #334155;}
.grid-container {padding:12px;display:grid;grid-template-columns:repeat(auto-fit, minmax(160px, 1fr));gap:12px;}
.item, .skin-item {display:flex;justify-content:space-between;align-items:center;background:#0f172a;padding:10px 14px;border-radius:8px;font-size:1.05rem;}
.item-name, .skin-name {flex:1;}
.lol-controls {display:flex;gap:12px;align-items:center;margin-bottom:16px;}
.lol-controls .search {flex:1;margin:0;}
.lol-controls select {min-height:48px;padding:0 14px;border:1px solid #334155;border-radius:12px;background:#1e293b;color:#fff;font-size:1rem;}
#lol-sort-status {min-height:22px;margin:0 0 12px;color:#a5f3fc;font-size:.9rem;}
#lol-sort-status.error {color:#fca5a5;}
#lol-catalog-status {margin:0 0 12px;color:#94a3b8;font-size:.86rem;}
#lol-prefs-list {grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));align-items:start;}
.lol-champ-card {min-width:0;overflow:hidden;border:1px solid #334155;border-radius:12px;background:linear-gradient(145deg,#17273d,#0c1828);box-shadow:0 10px 28px rgba(0,0,0,.18);}
.lol-champ-toggle {display:flex;width:100%;min-height:82px;align-items:center;gap:12px;padding:12px 14px;border:0;background:#0f172a;color:#e2e8f0;font:inherit;text-align:left;cursor:pointer;}
.lol-champ-toggle:hover {background:#172b46;}
.lol-champ-toggle img,.lol-champ-fallback {width:54px;height:54px;flex:none;border:1px solid #475569;border-radius:10px;object-fit:cover;background:#0f172a;}
.lol-champ-fallback {display:grid;place-items:center;color:#94a3b8;font-size:1.4rem;}
.lol-champ-name {flex:1;min-width:0;color:#93c5fd;font-size:1.05rem;font-weight:750;overflow-wrap:anywhere;}
.lol-skin-count {flex:none;color:#94a3b8;font-size:.82rem;}
.lol-champ-chevron {width:12px;height:12px;flex:none;transition:transform .18s ease;}
.lol-champ-toggle[aria-expanded="true"] .lol-champ-chevron {transform:rotate(180deg);}
.lol-skins-list {display:grid;gap:8px;padding:12px;border-top:1px solid #334155;}
.lol-skins-list[hidden] {display:none;}
.lol-skin-row {display:flex;min-width:0;align-items:center;gap:8px;padding:8px 10px;border-radius:8px;background:#0f172a;}
.lol-skin-row .skin-name {min-width:0;padding:0;border:0;background:transparent;color:#e2e8f0;font:inherit;text-align:left;cursor:help;overflow-wrap:anywhere;}
.lol-skin-row .skin-name:hover,.lol-skin-row .skin-name:focus-visible {color:#7dd3fc;}
.lol-skin-preview {position:fixed;z-index:10000;top:8px;left:8px;width:min(360px,calc(100vw - 24px));padding:10px;border:1px solid #475569;border-radius:12px;background:#0f172a;box-shadow:0 12px 36px rgba(0,0,0,.65);pointer-events:none;}
.lol-skin-preview[hidden] {display:none;}
.lol-skin-preview img {display:block;width:100%;border-radius:8px;}
.lol-skin-preview img[hidden] {display:none;}
.lol-skin-preview-caption {margin-top:7px;color:#e2e8f0;font-size:.88rem;}
.lol-skin-preview-error {color:#fca5a5;}
.heart {font-size:1.9rem;cursor:pointer;transition:all 0.2s;padding:4px 10px;}
.heart.red {color:#ef4444;}
.heart.gray {color:#64748b;}
.heart:hover {transform:scale(1.35);}
.icon-grid {display:grid;grid-template-columns:repeat(auto-fit, minmax(180px, 1fr));gap:18px;}
.icon-card {background:#1e293b;border-radius:14px;overflow:hidden;box-shadow:0 4px 18px rgba(0,0,0,0.5);padding:16px;display:flex;flex-direction:column;align-items:center;gap:10px;}
.icon-card img {width:80px;height:80px;border-radius:18px;object-fit:cover;border:1px solid #334155;background:#0f172a;}
.icon-card .item-name {font-size:1rem;font-weight:700;text-align:center;}
.icon-card .icon-actions {display:flex;flex-wrap:wrap;gap:10px;justify-content:center;width:100%;}
.icon-card button {padding:8px 12px;border:none;border-radius:10px;background:#2563eb;color:white;cursor:pointer;}
.icon-card button.secondary {background:#475569;}
.icon-card.selected {border:2px solid #38bdf8;box-shadow:0 0 0 2px rgba(56,213,248,0.2);}
.icon-card.selected img {border-color:#38bdf8;}
.selection-toolbar {display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:flex-start;margin-top:12px;}
.selection-toolbar .count {color:#a5f3fc;font-weight:700;}
.icon-override-form {display:flex;flex-wrap:wrap;gap:12px;margin-bottom:18px;}
.icon-override-form input, .icon-override-form select {padding:12px;border-radius:12px;border:1px solid #334155;background:#020617;color:white;flex:1;min-width:180px;}
.icon-override-form button {padding:12px 18px;border:none;border-radius:12px;background:#16a34a;color:white;cursor:pointer;}
.champ-suggestions {border:1px solid #334155;background:#0f172a;border-radius:12px;max-height:260px;overflow-y:auto;margin-top:8px;}
.champ-suggestion {padding:10px 12px;cursor:pointer;border-bottom:1px solid #334155;color:#e2e8f0;}
.champ-suggestion:hover, .champ-suggestion.selected {background:#1e293b;color:#ffffff;}
.selected-champ-box {padding:16px;border-radius:14px;background:#0f172a;min-height:180px;display:flex;flex-direction:column;justify-content:space-between;}
.selected-champ-box .meta {color:#cbd5e1;line-height:1.6;}
* {box-sizing:border-box;}
body {min-width:320px;background:radial-gradient(ellipse at top,#172b46 0,#020617 55%);font-family:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;}
.header {position:relative;padding:24px clamp(14px,4vw,48px) 18px;background:linear-gradient(180deg,rgba(15,23,42,.96),rgba(2,6,23,.82));border-bottom:1px solid #1e293b;}
.header.is-collapsed {padding-top:8px;padding-bottom:8px;}
.header.is-collapsed #header-details {display:none;}
.header-navigation {position:relative;max-width:1200px;margin:0 auto;}
h1 {margin:0 0 16px;font-size:clamp(1.7rem,4vw,2.4rem);letter-spacing:-.04em;}
.automation-controls {gap:10px;margin:0 auto 12px;max-width:900px;}
.automation-control {flex:1 1 260px;min-width:0;justify-content:center;gap:12px;padding:10px 14px;background:rgba(15,23,42,.9);transition:border-color .18s,background .18s;}
.automation-control:has(input:checked) {border-color:#166534;background:rgba(6,78,59,.28);}
.automation-control input {appearance:none;position:relative;flex:none;width:38px;height:22px;border:1px solid #475569;border-radius:999px;background:#334155;cursor:pointer;transition:background .18s,border-color .18s;}
.automation-control input::after {position:absolute;top:2px;left:2px;width:16px;height:16px;border-radius:50%;background:#cbd5e1;content:"";transition:transform .18s,background .18s;}
.automation-control input:checked {border-color:#10b981;background:#047857;}
.automation-control input:checked::after {transform:translateX(16px);background:#fff;}
.automation-control input:disabled {cursor:wait;opacity:.65;}
.automation-control input:focus-visible {outline:2px solid #38bdf8;outline-offset:3px;}
.automation-control .automation-state {min-width:44px;text-align:center;}
#automation-error {max-width:900px;margin:0 auto;color:#fca5a5;font-size:.84rem;}
.nav-buttons {display:flex;justify-content:center;flex-wrap:wrap;gap:8px;margin:14px auto 0;padding:0 48px;}
.header-toggle {position:absolute;top:50%;right:0;display:grid;place-items:center;width:44px;height:44px;padding:0;border:1px solid #334155;border-radius:10px;background:#334155;color:white;font-size:1.2rem;cursor:pointer;transform:translateY(-50%);}
.header-toggle:hover {background:#475569;}
.nav-btn {margin:0;padding:10px 16px;border:1px solid #334155;font-size:.96rem;font-weight:700;transition:background .18s,border-color .18s,transform .18s;}
.nav-btn:hover {transform:translateY(-1px);border-color:#475569;}
.nav-btn.active {border-color:#3b82f6;background:#1d4ed8;}
button:focus-visible,input:focus-visible,select:focus-visible {outline:2px solid #38bdf8;outline-offset:3px;}
#monitoring {justify-content:center;align-items:flex-start;max-width:1480px;margin:0 auto;padding:24px clamp(12px,3vw,32px);gap:18px;}
.team {width:auto;min-width:0;flex:1 1 0;border:1px solid #1e293b;box-shadow:0 16px 40px rgba(0,0,0,.24);}
#lol-settings,#tft-settings,#icon-settings {width:calc(100% - 32px);max-width:1480px;margin:20px auto;padding:clamp(16px,3vw,30px);border:1px solid #1e293b;box-shadow:0 16px 40px rgba(0,0,0,.2);}
#lol-prefs-list,#tft-prefs-list {grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:16px;}
.champ-card,.tft-card,.icon-card {min-width:0;border:1px solid #334155;box-shadow:0 10px 28px rgba(0,0,0,.18);}
.card-header {padding:14px 16px;font-size:1.08rem;overflow-wrap:anywhere;}
.grid-container {grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr));}
.item,.skin-item {min-width:0;gap:8px;padding:10px 12px;font-size:.96rem;}
.item-name,.skin-name {min-width:0;overflow-wrap:anywhere;}
.heart {flex:none;padding:4px 8px;}
.selection-toolbar {gap:8px;}
.icon-override-form > div {min-width:min(100%,260px)!important;}
.search {margin-bottom:18px;font-size:1rem;}
.lol-controls {align-items:stretch;}
.lol-controls select {min-height:44px;font-size:.92rem;}
@media (max-width: 760px) {
    .header {padding:20px 14px 16px;}
    .automation-controls {gap:8px;margin-bottom:10px;}
    .automation-control {flex-basis:100%;justify-content:flex-start;padding:10px 12px;}
    .nav-buttons {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;}
    .nav-btn {width:100%;padding:11px 8px;font-size:.9rem;}
    #monitoring {flex-direction:column;padding:14px 10px;gap:12px;}
    .lol-controls {flex-direction:column;}
    .lol-controls select {width:100%;}
    .team {width:100%;flex:none;padding:14px;}
    #lol-settings,#tft-settings,#icon-settings {width:calc(100% - 20px);margin:10px;padding:16px;}
    #lol-prefs-list,#tft-prefs-list {grid-template-columns:repeat(auto-fill,minmax(min(100%,260px),1fr));gap:12px;}
    .selection-toolbar {align-items:stretch;}
    .selection-toolbar .nav-btn {width:auto;flex:1 1 150px;}
    .icon-override-form {flex-direction:column;}
    .icon-override-form > div {width:100%;min-width:0!important;}
}
@media (max-width: 420px) {
    .nav-btn {padding:10px 6px;font-size:.84rem;}
    #monitoring {padding:10px 8px;}
    .team {padding:11px;}
    .team-header {font-size:1.35rem;}
    .player {margin:9px 0;padding:11px;}
    #lol-settings,#tft-settings,#icon-settings {width:calc(100% - 16px);padding:12px;}
    .grid-container {grid-template-columns:1fr;padding:9px;gap:8px;}
    .card-header {padding:12px;}
    .icon-card {padding:12px;}
    .icon-card .icon-actions button {max-width:100%;font-size:.85rem;}
}
@media (max-width: 560px) {
    .automation-control {min-height:44px;}
    .nav-btn {min-height:44px;min-width:0;overflow-wrap:anywhere;line-height:1.2;}
    #monitoring.has-matchups {grid-template-columns:minmax(0,1fr);gap:10px;}
    #monitoring.has-matchups .team {display:flex;width:100%;flex-direction:column;padding:12px;}
    #monitoring.has-matchups #role-diffs {display:grid;grid-column:1;grid-template-columns:repeat(5,minmax(0,1fr));gap:3px;padding:6px 0;}
    #monitoring.has-matchups .role-diff-heading {grid-column:1/-1 !important;grid-row:auto !important;margin:0;padding:4px;font-size:.7rem;}
    #monitoring.has-matchups .role-gold-diff {grid-column:auto !important;grid-row:auto !important;gap:3px;margin:3px 0;}
    #monitoring.has-matchups .role-gold-diff strong {font-size:.72rem;}
    #monitoring.has-matchups .role-gold-diff .role-name {font-size:.6rem;}
    #monitoring.has-matchups .spell-row button {min-height:44px;}
    #lol-settings,#tft-settings,#icon-settings {width:calc(100% - 16px);margin:8px auto;padding:12px;}
}
#monitoring-view {width:100%;min-height:calc(100vh - 220px);padding:4px 0 28px;}
#monitoring-view .diff {display:table;width:fit-content;max-width:calc(100% - 24px);margin:22px auto;padding:12px 24px;border:1px solid rgba(148,163,184,.24);border-radius:999px;background:linear-gradient(135deg,rgba(30,41,59,.94),rgba(15,23,42,.96));box-shadow:0 12px 36px rgba(0,0,0,.28),inset 0 1px rgba(255,255,255,.05);font-size:clamp(1.15rem,3vw,1.8rem);letter-spacing:.025em;text-align:center;}
#monitoring {align-items:stretch;max-width:1540px;gap:clamp(12px,2vw,24px);}
#monitoring .team {position:relative;overflow:hidden;flex:1 1 0;padding:clamp(14px,2vw,24px);border:1px solid rgba(148,163,184,.18);border-radius:18px;background:linear-gradient(155deg,rgba(15,23,42,.98),rgba(9,18,33,.98));box-shadow:0 18px 44px rgba(0,0,0,.3);}
#monitoring #blue {border-top:3px solid #38bdf8;}
#monitoring #red {border-top:3px solid #fb7185;}
#monitoring .team-header {margin:0 0 16px;padding:4px 2px 12px;border-bottom:1px solid rgba(148,163,184,.18);font-size:clamp(1.3rem,2.4vw,1.8rem);letter-spacing:.035em;}
#monitoring #blue .team-header {color:#38bdf8;}
#monitoring #red .team-header {color:#fb7185;}
#monitoring .team-total {color:#facc15;}
#monitoring .player {display:flex;flex-direction:column;gap:7px;margin:10px 0;padding:14px 15px;border:1px solid rgba(148,163,184,.12);border-radius:13px;background:linear-gradient(115deg,rgba(30,41,59,.92),rgba(21,32,49,.9));box-shadow:0 7px 18px rgba(0,0,0,.14);transition:border-color .18s,transform .18s,background .18s;}
#monitoring .player:hover {transform:translateY(-1px);border-color:rgba(125,211,252,.3);background:linear-gradient(115deg,rgba(37,54,76,.96),rgba(21,32,49,.94));}
#monitoring .player .gold {font-size:1.04rem;font-variant-numeric:tabular-nums;}
#monitoring .spell-list {display:flex;flex-wrap:wrap;gap:6px;}
#monitoring .spell-row {display:inline-flex;align-items:center;gap:6px;min-height:30px;padding:3px 5px;border:1px solid rgba(148,163,184,.12);border-radius:9px;color:#cbd5e1;font-size:.82rem;}
#monitoring .spell-icon {display:block;width:24px;height:24px;border-radius:5px;object-fit:cover;}
#monitoring .spell-row .timer {min-width:32px;color:#6ee7b7;font-variant-numeric:tabular-nums;font-weight:750;}
#monitoring .spell-row button {padding:4px 7px;border:1px solid rgba(56,189,248,.26);border-radius:7px;background:rgba(8,145,178,.15);color:#bae6fd;font:inherit;font-size:.75rem;font-weight:700;cursor:pointer;transition:background .18s,border-color .18s;}
#monitoring .spell-row button:hover {border-color:#38bdf8;background:rgba(8,145,178,.3);}
#monitoring #role-diffs {display:none;}
#monitoring.has-matchups {display:grid;grid-template-columns:minmax(0,1fr) minmax(84px,104px) minmax(0,1fr);align-items:stretch;}
#monitoring.has-matchups .team {display:contents;}
#monitoring.has-matchups #role-diffs {display:contents;}
#monitoring .role-diff-heading {margin:0 0 16px;padding:4px 0 12px;border-bottom:1px solid rgba(148,163,184,.18);color:#94a3b8;font-size:.8rem;font-weight:700;text-align:center;text-transform:uppercase;}
#monitoring .role-gold-diff {display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;min-width:0;margin:10px 0;color:#94a3b8;text-align:center;}
#monitoring .role-gold-diff strong {color:#facc15;font-size:clamp(.78rem,1.3vw,1rem);font-variant-numeric:tabular-nums;}
#monitoring .role-gold-diff .role-name {font-size:.68rem;font-weight:750;letter-spacing:.04em;}
#monitoring .role-gold-diff.ahead strong {color:#22c55e;}
#monitoring .role-gold-diff.behind strong {color:#ef4444;}
#game-navigation-status {min-height:1.2em;margin:0 auto;color:#a5f3fc;font-size:.84rem;text-align:center;}
#game-navigation-status.is-error {color:#fca5a5;}
@media (max-width: 760px) {
    #monitoring {align-items:stretch;gap:12px;}
    #monitoring .team {width:100%;flex:0 0 auto;padding:14px;}
    #monitoring.has-matchups {grid-template-columns:minmax(0,1fr) 68px minmax(0,1fr);gap:7px;}
    #monitoring.has-matchups .team {width:auto;flex:none;padding:0;}
    #monitoring.has-matchups .player {padding:9px 7px;}
    #monitoring.has-matchups .player-heading {gap:6px;font-size:.82rem;}
    #monitoring.has-matchups .champion-icon-frame {width:30px;height:30px;flex-basis:30px;}
    #monitoring.has-matchups .spell-row {gap:3px;padding:2px;}
    #monitoring.has-matchups .spell-icon {width:19px;height:19px;}
    #monitoring.has-matchups .spell-row .timer {min-width:24px;font-size:.72rem;}
    #monitoring.has-matchups .spell-row button {padding:3px 4px;font-size:.68rem;}
}
@media (max-width: 420px) {
    #monitoring .team {padding:11px;}
    #monitoring .player {padding:12px;}
    #monitoring-view .diff {margin:16px auto;padding:10px 18px;}
}
</style>
</head>
<body>
<div class="header is-collapsed">
    <div id="header-details">
    {{ update_widget|safe }}
    <h1>LoL/TFT HUD</h1>
    <div class="automation-controls" aria-label="Automatismes">
        <label class="automation-control" for="lol-automation">
            <input id="lol-automation" type="checkbox" checked disabled onchange="setAutomation('lol', this.checked)">
            <span>Automatisme LoL</span>
            <span id="lol-automation-state" class="automation-state">ON</span>
        </label>
        <label class="automation-control" for="tft-automation">
            <input id="tft-automation" type="checkbox" checked disabled onchange="setAutomation('tft', this.checked)">
            <span>Automatisme TFT</span>
            <span id="tft-automation-state" class="automation-state">ON</span>
        </label>
        <label class="automation-control" for="aram-base-companion">
            <input id="aram-base-companion" type="checkbox" checked disabled onchange="setAramBaseCompanionEnabled(this.checked)">
            <span>Farfadet de base en ARAM</span>
            <span id="aram-base-companion-state" class="automation-state">PORO</span>
        </label>
    </div>
    <div id="automation-error" role="status" aria-live="polite"></div>
    <div id="game-navigation-status" role="status" aria-live="polite"></div>
    </div>
    <div class="header-navigation">
        <div class="nav-buttons">
            <button id="monitoring-nav" class="nav-btn active" onclick="showSection('monitoring', this)">Monitoring Game</button>
            <button id="history-nav" class="nav-btn" onclick="showSection('history-settings', this)">Historique</button>
            <button class="nav-btn" onclick="showSection('lol-settings', this)">LoL Skins</button>
            <button id="mastery-nav" class="nav-btn" onclick="showSection('mastery-settings', this)">Maîtrise</button>
            <button id="defis-nav" class="nav-btn" onclick="showSection('defis-settings', this)">Défis</button>
            <button id="champselect-pull-nav" class="nav-btn" onclick="showSection('champselect-pull-settings', this)">ChampSelectPull</button>
            <button class="nav-btn" onclick="showSection('tft-settings', this)">TFT Random</button>
        </div>
        <button id="header-toggle" class="header-toggle" type="button" aria-label="Afficher le bandeau complet" aria-controls="header-details" aria-expanded="false" onclick="toggleHeader()">⌄</button>
    </div>
</div>

<div id="monitoring-view">
    <div class="diff" id="diff"></div>
    <div id="monitoring" class="container">
        <div id="blue" class="team"></div>
        <div id="role-diffs" aria-label="Écart d’or par rôle"></div>
        <div id="red" class="team"></div>
    </div>
</div>

<div id="history-settings" style="display:none;width:100%;margin:0;padding:0;">
    <div id="history-content" role="region" aria-label="Historique des parties">Chargement de l’historique…</div>
</div>

<div id="lol-settings">
    <h2>⚙️ LoL Skin Random Preferences</h2>
    <div class="lol-controls">
        <input type="search" id="lol-search" class="search" placeholder="🔎 Filtrer par champion..." oninput="filterLoL()" aria-label="Filtrer par nom de champion">
        <select id="lol-sort" onchange="sortLoL()" aria-label="Trier les champions">
            <option value="name">Alphabétique (A → Z)</option>
            <option value="mastery">Maîtrise · niveau puis points</option>
            <option value="skins">Skins possédés · décroissant</option>
        </select>
    </div>
    <p id="lol-sort-status" role="status" aria-live="polite"></p>
    <p id="lol-catalog-status" role="status" aria-live="polite"></p>
    <div id="lol-prefs-list"></div>
    <div id="lol-skin-preview" class="lol-skin-preview" role="tooltip" hidden>
        <img alt="">
        <div class="lol-skin-preview-caption"></div>
    </div>
</div>

<div id="tft-settings">
    <h2>⚙️ TFT Random Preferences</h2>
    <input type="text" id="tft-search" class="search" placeholder="🔎 Filtrer par catégorie..." onkeyup="filterTFT()">
    <div id="tft-prefs-list"></div>
</div>

<div id="mastery-settings">
    <div id="mastery-content" role="region" aria-label="Maîtrises LoL">Chargement des maîtrises…</div>
</div>

<div id="defis-settings" style="display:none;width:100%;margin:0;padding:0;">
    <iframe
        id="defis-content"
        title="Défis League of Legends"
        src="/defis/"
        loading="lazy"
        style="width:100%;height:calc(100vh - 210px);min-height:600px;border:0;border-radius:12px;background:#07111f;"
    ></iframe>
</div>

<div id="champselect-pull-settings">
    <div id="champselect-pull-content" role="region" aria-label="Pool de champions ChampSelectPull">Chargement de ChampSelectPull…</div>
</div>

<div id="icon-settings" style="display:none;padding:30px;background:#0f172a;border-radius:14px;margin:25px;">
    <h2>⚙️ Préférences d'icônes Invocateur</h2>
    <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;align-items:center;">
        <input type="text" id="icon-search" class="search" placeholder="🔎 Filtrer par icône..." onkeyup="filterIcons()" style="flex:1;min-width:240px;" />
        <button class="nav-btn" style="margin:0;" onclick="loadIconPrefs()">🔄 Rafraîchir la liste</button>
        <button id="toggle-hidden-btn" class="nav-btn" style="margin:0;" onclick="toggleShowHiddenIcons()">Afficher les cachées</button>
    </div>
    <div class="selection-toolbar">
        <span class="count" id="selected-icon-count">0 sélectionnée</span>
        <button class="nav-btn" style="margin:0;" onclick="hideSelectedIcons()">Masquer la sélection</button>
        <button class="nav-btn" style="margin:0;" onclick="clearIconSelection()">Effacer la sélection</button>
    </div>
    <div class="icon-override-form">
        <div style="flex:1;min-width:260px;">
            <input type="text" id="champ-search" class="search" placeholder="🔎 Rechercher un champion..." oninput="updateChampionSuggestions()" autocomplete="off" />
            <div id="champ-suggestions" class="champ-suggestions"></div>
        </div>
        <div style="flex:1;min-width:260px;">
            <div id="selected-champ-card" class="selected-champ-box">
                <div style="font-weight:700;color:#60a5fa;">Aucun champion sélectionné</div>
                <div class="meta">Recherchez un champion ci-dessus pour l'associer à une icône. Cliquez ensuite sur une icône dans la liste.</div>
            </div>
        </div>
    </div>
    <div id="icon-prefs-list"></div>
    <div id="icon-overrides-list" style="margin-top:24px;"></div>
</div>

<script>
// Navigation
let masteryViewLoaded = false;
let masteryViewLoading = false;
let champSelectPullViewLoaded = false;
let champSelectPullViewLoading = false;
let historyViewLoaded = false;
let historyViewLoadPromise = null;

async function loadMasteryView() {
    if (masteryViewLoaded || masteryViewLoading) return;
    masteryViewLoading = true;
    const container = document.getElementById("mastery-content");
    container.textContent = "Chargement des maîtrises…";
    try {
        const response = await fetch("/mastery-panel", {cache: "no-store"});
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        const style = page.querySelector("style");
        const root = page.getElementById("mastery-root");
        const script = page.querySelector("script");
        if (!style || !root || !script) throw new Error("La vue Maîtrise est incomplète.");

        root.querySelector("header")?.remove();
        const scopedStyles = document.createElement("style");
        scopedStyles.textContent = style.textContent;
        document.head.append(scopedStyles);
        container.replaceChildren(root);
        const activeScript = document.createElement("script");
        activeScript.textContent = script.textContent;
        document.body.append(activeScript);
        masteryViewLoaded = true;
    } catch (error) {
        container.textContent = `Impossible de charger les maîtrises : ${error.message}`;
        console.error("Erreur chargement de la vue Maîtrise :", error);
    } finally {
        masteryViewLoading = false;
    }
}

async function loadChampSelectPullView() {
    if (champSelectPullViewLoaded || champSelectPullViewLoading) return;
    champSelectPullViewLoading = true;
    const container = document.getElementById("champselect-pull-content");
    container.textContent = "Chargement de ChampSelectPull…";
    try {
        const response = await fetch("/champselect-pull/", {cache: "no-store"});
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        const style = page.querySelector("style");
        const root = page.getElementById("champselect-pull-root");
        const script = page.querySelector("script");
        if (!style || !root || !script) throw new Error("La vue ChampSelectPull est incomplète.");

        const scopedStyles = document.createElement("style");
        scopedStyles.textContent = style.textContent;
        document.head.append(scopedStyles);
        container.replaceChildren(root);
        const activeScript = document.createElement("script");
        activeScript.textContent = script.textContent;
        document.body.append(activeScript);
        champSelectPullViewLoaded = true;
    } catch (error) {
        container.textContent = `Impossible de charger ChampSelectPull : ${error.message}`;
        console.error("Erreur chargement de ChampSelectPull :", error);
    } finally {
        champSelectPullViewLoading = false;
    }
}

async function loadHistoryView() {
    if (historyViewLoaded) return true;
    if (historyViewLoadPromise) return historyViewLoadPromise;
    historyViewLoadPromise = (async () => {
        const container = document.getElementById("history-content");
        container.textContent = "Chargement de l’historique…";
        try {
            const response = await fetch("/history-panel", {cache: "no-store"});
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const page = new DOMParser().parseFromString(await response.text(), "text/html");
            const root = page.getElementById("match-history-root");
            const script = page.querySelector("script");
            if (!root || !script) throw new Error("La vue Historique est incomplète.");
            container.replaceChildren(root);
            const activeScript = document.createElement("script");
            activeScript.textContent = script.textContent;
            document.body.append(activeScript);
            historyViewLoaded = true;
            return true;
        } catch (error) {
            container.textContent = `Impossible de charger l’historique : ${error.message}`;
            console.error("Erreur chargement de l’historique :", error);
            return false;
        }
    })();
    try {
        return await historyViewLoadPromise;
    } finally {
        historyViewLoadPromise = null;
    }
}

function showSection(sectionId, button) {
    document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.remove('active'));
    button.classList.add('active');

    document.getElementById('monitoring-view').style.display = sectionId === 'monitoring' ? 'block' : 'none';
    document.getElementById('history-settings').style.display = sectionId === 'history-settings' ? 'block' : 'none';
    document.getElementById('lol-settings').style.display = sectionId === 'lol-settings' ? 'block' : 'none';
    document.getElementById('tft-settings').style.display = sectionId === 'tft-settings' ? 'block' : 'none';
    document.getElementById('mastery-settings').style.display = sectionId === 'mastery-settings' ? 'block' : 'none';
    document.getElementById('defis-settings').style.display = sectionId === 'defis-settings' ? 'block' : 'none';
    document.getElementById('champselect-pull-settings').style.display = sectionId === 'champselect-pull-settings' ? 'block' : 'none';
    document.getElementById('icon-settings').style.display = sectionId === 'icon-settings' ? 'block' : 'none';

    if (sectionId === 'lol-settings') loadLoLPrefs();
    if (sectionId === 'tft-settings') loadTFTPrefs();
    if (sectionId === 'mastery-settings') loadMasteryView();
    if (sectionId === 'champselect-pull-settings') loadChampSelectPullView();
    if (sectionId === 'history-settings') return loadHistoryView();
    if (sectionId === 'icon-settings') loadIconPrefs();
}

function toggleHeader() {
    const header = document.querySelector(".header");
    const isCollapsed = header.classList.toggle("is-collapsed");
    const button = document.getElementById("header-toggle");
    button.setAttribute("aria-expanded", String(!isCollapsed));
    button.setAttribute(
        "aria-label",
        isCollapsed ? "Afficher le bandeau complet" : "Réduire le bandeau",
    );
    button.textContent = isCollapsed ? "⌄" : "⌃";
}

function setGameNavigationStatus(message, isError = false) {
    const status = document.getElementById("game-navigation-status");
    status.textContent = message;
    status.classList.toggle("is-error", isError);
}

async function fetchGameflowPhase() {
    const response = await fetch("/gameflow-phase", {cache: "no-store"});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
    if (typeof data.phase !== "string") throw new Error("État de partie LoL invalide.");
    return data.phase;
}

async function fetchChampionSelectNavigationState() {
    const response = await fetch("/champion-select-navigation", {cache: "no-store"});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
    if (typeof data.available !== "boolean"
        || typeof data.isAram !== "boolean"
        || typeof data.isDraftQueue !== "boolean") {
        throw new Error("État de sélection de champions LoL invalide.");
    }
    return data;
}

let championSelectNavigationPollInProgress = false;
let championSelectNavigationTarget = null;
let lastChampionSelectNavigationError = "";

async function pollChampionSelectNavigation() {
    if (championSelectNavigationPollInProgress) return;
    championSelectNavigationPollInProgress = true;
    try {
        const selection = await fetchChampionSelectNavigationState();
        if (!selection.available) {
            championSelectNavigationTarget = null;
            if (document.getElementById("game-navigation-status").textContent === lastChampionSelectNavigationError) {
                setGameNavigationStatus("");
            }
            lastChampionSelectNavigationError = "";
            return;
        }

        const nextNavigationTarget = selection.isAram
            ? "mastery"
            : selection.isDraftQueue
            ? "champselect-pull"
            : null;
        const shouldNavigate = nextNavigationTarget !== null
            && nextNavigationTarget !== championSelectNavigationTarget;
        championSelectNavigationTarget = nextNavigationTarget;

        if (shouldNavigate && nextNavigationTarget === "mastery") {
            showSection("mastery-settings", document.getElementById("mastery-nav"));
        } else if (shouldNavigate && nextNavigationTarget === "champselect-pull") {
            showSection("champselect-pull-settings", document.getElementById("champselect-pull-nav"));
        }
        if (document.getElementById("game-navigation-status").textContent === lastChampionSelectNavigationError) {
            setGameNavigationStatus("");
        }
        lastChampionSelectNavigationError = "";
    } catch (error) {
        const message = `Détection automatique de la sélection indisponible : ${error.message}`;
        setGameNavigationStatus(message, true);
        if (lastChampionSelectNavigationError !== message) {
            console.error("Erreur de navigation automatique de sélection :", error);
            lastChampionSelectNavigationError = message;
        }
    } finally {
        championSelectNavigationPollInProgress = false;
    }
}

async function fetchHistoryCollectorStatus() {
    const response = await fetch("/history/api/status", {cache: "no-store"});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
    return data;
}

async function showHistoryAfterGame() {
    const loaded = await showSection("history-settings", document.getElementById("history-nav"));
    if (!loaded) {
        setGameNavigationStatus("Partie terminée, mais l’historique n’a pas pu être chargé.", true);
        return false;
    }
    document.dispatchEvent(new CustomEvent("lolmonitor:expand-latest-history-game"));
    return true;
}

let gameNavigationPollInProgress = false;
let gameWasInProgress = false;
let collectorObservedGame = false;
let gameSavedAtAtStart = null;
let waitingForGameSave = false;
let lastGameNavigationError = "";

async function pollGameNavigation() {
    if (gameNavigationPollInProgress) return;
    gameNavigationPollInProgress = true;
    try {
        const phase = await fetchGameflowPhase();
        if (phase === "InProgress") {
            setGameNavigationStatus("");
            lastGameNavigationError = "";
            if (!gameWasInProgress) {
                gameWasInProgress = true;
                collectorObservedGame = false;
                gameSavedAtAtStart = null;
                waitingForGameSave = false;
                showSection("monitoring", document.getElementById("monitoring-nav"));
            }
            const collectorStatus = await fetchHistoryCollectorStatus();
            if (gameSavedAtAtStart === null && collectorStatus.lastSavedAt) {
                gameSavedAtAtStart = collectorStatus.lastSavedAt;
            }
            if (collectorStatus.state === "in_game") {
                collectorObservedGame = true;
            }
            return;
        }

        if (gameWasInProgress) {
            gameWasInProgress = false;
            waitingForGameSave = true;
        }
        if (!waitingForGameSave) {
            setGameNavigationStatus("");
            lastGameNavigationError = "";
            return;
        }

        setGameNavigationStatus("Fin de partie détectée — attente de son enregistrement…");
        const collectorStatus = await fetchHistoryCollectorStatus();
        if (collectorStatus.state === "in_game" || collectorStatus.state === "reading") {
            collectorObservedGame = true;
        }
        const savedCurrentGame = collectorStatus.state === "saved" && (
            collectorObservedGame || (collectorStatus.lastSavedAt || null) !== gameSavedAtAtStart
        );
        if (savedCurrentGame) {
            waitingForGameSave = false;
            if (await showHistoryAfterGame()) {
                setGameNavigationStatus("Partie enregistrée — ouverte dans l’historique.");
            }
        } else if (collectorStatus.state === "error" && collectorObservedGame) {
            waitingForGameSave = false;
            const loaded = await showSection("history-settings", document.getElementById("history-nav"));
            const message = collectorStatus.message || "Partie terminée, mais son enregistrement a échoué.";
            setGameNavigationStatus(
                loaded ? message : `${message} Impossible de charger l’historique.`,
                true
            );
        }
        lastGameNavigationError = "";
    } catch (error) {
        const message = `Détection automatique indisponible : ${error.message}`;
        setGameNavigationStatus(message, true);
        if (lastGameNavigationError !== message) {
            console.error("Erreur de navigation automatique du HUD :", error);
            lastGameNavigationError = message;
        }
    } finally {
        gameNavigationPollInProgress = false;
    }
}

function updateAutomationControl(game, enabled) {
    const input = document.getElementById(`${game}-automation`);
    const state = document.getElementById(`${game}-automation-state`);
    input.checked = enabled;
    state.textContent = enabled ? "ON" : "OFF";
    state.classList.toggle("off", !enabled);
}

async function loadAutomationStates() {
    const error = document.getElementById("automation-error");
    try {
        const response = await fetch("/automation-settings");
        const states = await response.json();
        if (!response.ok) throw new Error(states.error || `HTTP ${response.status}`);
        updateAutomationControl("lol", states.lol);
        updateAutomationControl("tft", states.tft);
        updateAramBaseCompanionControl(states.aram_base_companion_enabled);
        document.getElementById("lol-automation").disabled = false;
        document.getElementById("tft-automation").disabled = false;
        document.getElementById("aram-base-companion").disabled = false;
        error.textContent = "";
    } catch (e) {
        error.textContent = `Impossible de lire les automatismes : ${e.message}`;
        console.error("Erreur lecture automatismes :", e);
    }
}

function updateAramBaseCompanionControl(enabled) {
    const input = document.getElementById("aram-base-companion");
    const state = document.getElementById("aram-base-companion-state");
    input.checked = enabled;
    state.textContent = enabled ? "PORO" : "RIBAMBOULE";
    state.classList.toggle("off", !enabled);
}

async function setAutomation(game, enabled) {
    const input = document.getElementById(`${game}-automation`);
    const error = document.getElementById("automation-error");
    input.disabled = true;
    try {
        const response = await fetch("/set_automation", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({game, enabled})
        });
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || `HTTP ${response.status}`);
        updateAutomationControl(game, result.enabled);
        error.textContent = "";
    } catch (e) {
        updateAutomationControl(game, !enabled);
        error.textContent = `Impossible de sauvegarder l'automatisme : ${e.message}`;
        console.error("Erreur sauvegarde automatisme :", e);
    } finally {
        input.disabled = false;
    }
}

async function setAramBaseCompanionEnabled(enabled) {
    const input = document.getElementById("aram-base-companion");
    const error = document.getElementById("automation-error");
    input.disabled = true;
    try {
        const response = await fetch("/set_aram_companion", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
        body: JSON.stringify({enabled})
        });
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || `HTTP ${response.status}`);
    updateAramBaseCompanionControl(result.enabled);
        error.textContent = "";
    } catch (e) {
    updateAramBaseCompanionControl(!enabled);
        error.textContent = `Impossible de sauvegarder le réglage ARAM : ${e.message}`;
    console.error("Erreur sauvegarde réglage farfadet ARAM :", e);
    } finally {
        input.disabled = false;
    }
}

let timers = {};
let monitoringSummonerSpellCatalog = null;
let monitoringSummonerSpellCatalogPromise = null;
let monitoringSummonerSpellCatalogError = null;
const SPELL_COOLDOWNS = {
    "Flash":300,"Saut éclair":300,"Ignite":180,"Embrasement":180,
    "Teleport":360,"Téléportation":360,"Heal":240,"Soins":240,
    "Ghost":210,"Fantôme":210,"Smite":90,"Châtiment":90
};

function startTimer(player, spell){
    const key = player + "_" + spell;
    const cd = SPELL_COOLDOWNS[spell] || 180;
    timers[key] = Date.now() + cd * 1000;
}

function getRemaining(player, spell){
    const key = player + "_" + spell;
    if (!timers[key]) return "";
    let rem = Math.floor((timers[key] - Date.now()) / 1000);
    if (rem <= 0) { delete timers[key]; return "READY"; }
    return rem + "s";
}

function normalizeMonitoringSpellName(value){
    return String(value || "").normalize("NFKD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
}

function loadMonitoringSummonerSpellCatalog(version){
    if (monitoringSummonerSpellCatalog || monitoringSummonerSpellCatalogPromise || monitoringSummonerSpellCatalogError) return;
    monitoringSummonerSpellCatalogPromise = fetch(
        `https://ddragon.leagueoflegends.com/cdn/${encodeURIComponent(version)}/data/fr_FR/summoner.json`,
        {cache: "force-cache"}
    )
        .then(async response => {
            const data = await response.json();
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            if (!data.data || typeof data.data !== "object") {
                throw new Error("Le catalogue de sorts d’invocateur est invalide.");
            }
            const byId = {};
            const byName = {};
            Object.values(data.data).forEach(spell => {
                const spellId = Number(spell.key);
                const image = spell.image && spell.image.full;
                if (!Number.isFinite(spellId) || !image || !spell.name) return;
                byId[spellId] = image;
                byName[normalizeMonitoringSpellName(spell.name)] = image;
            });
            if (!Object.keys(byId).length) {
                throw new Error("Aucun sort d’invocateur exploitable.");
            }
            monitoringSummonerSpellCatalog = {byId, byName};
            monitoringSummonerSpellCatalogPromise = null;
        })
        .catch(error => {
            monitoringSummonerSpellCatalogPromise = null;
            monitoringSummonerSpellCatalogError = error;
            console.error("Erreur de chargement des icônes de sorts :", error);
        });
}

async function updateHUD(){
    try {
        const res = await fetch('/data');
        const data = await res.json();
        if (!monitoringSummonerSpellCatalog && !monitoringSummonerSpellCatalogPromise && !monitoringSummonerSpellCatalogError) {
            loadMonitoringSummonerSpellCatalog(data.spell_version);
        }
        document.getElementById("diff").innerText = `Gold Diff: ${formatGoldDiff(data.diff)}`;
        document.getElementById("diff").style.color = data.diff > 0 ? "#22c55e" : data.diff < 0 ? "#ef4444" : "#ffffff";

        function formatGold(value){
            const amount = Number(value) || 0;
            if (Math.abs(amount) < 1000) return String(amount);
            return `${(amount / 1000).toFixed(1).replace(/\\.0$/, "")}k`;
        }

        function formatGoldDiff(value){
            const amount = Number(value) || 0;
            return `${amount > 0 ? '+' : amount < 0 ? '-' : ''}${formatGold(Math.abs(amount))}`;
        }

        function renderPlayer(p){
            const championIconHtml = p.champion_icon
                ? `<span class="champion-icon-frame"><img src="${p.champion_icon}" alt="" onerror="this.hidden=true;this.nextElementSibling.hidden=false"><span class="champion-icon-placeholder" role="img" aria-label="Icône du champion indisponible" hidden>?</span></span>`
                : `<span class="champion-icon-frame champion-icon-placeholder" role="img" aria-label="Icône du champion indisponible">?</span>`;
            const spellsHtml = p.spells.map(sp => {
                const rem = getRemaining(p.name, sp.name);
                const catalogImage = monitoringSummonerSpellCatalog
                    && (monitoringSummonerSpellCatalog.byId[sp.id]
                        || monitoringSummonerSpellCatalog.byName[normalizeMonitoringSpellName(sp.name)]);
                const spellIconUrl = catalogImage
                    ? `https://ddragon.leagueoflegends.com/cdn/${encodeURIComponent(data.spell_version)}/img/spell/${encodeURIComponent(catalogImage)}`
                    : sp.icon;
                const spellIcon = spellIconUrl
                    ? `<img class="spell-icon" src="${spellIconUrl}" alt="${sp.name}" title="${sp.name}" onerror="this.hidden=true;this.nextElementSibling.hidden=false"><span class="spell-icon-fallback" hidden>${sp.name}</span>`
                    : `<span>${sp.name}</span>`;
                return `<div class="spell-row">${spellIcon}<span class="timer">${rem}</span><button onclick="startTimer('${p.name}','${sp.name}')">Start</button></div>`;
            }).join('');
            return `
                <div class="player">
                    <div class="player-heading">${championIconHtml}<span>${p.name}</span></div>
                    <div class="gold">${formatGold(p.gold)} gold</div>
                    <div class="spell-list">${spellsHtml}</div>
                </div>`;
        }

        function render(id, team, total){
            let alignClass = id === "blue" ? "align-right" : "align-left";
            let html = `<h2 class="team-header ${alignClass}" style="grid-column:${id === "blue" ? 1 : 3};grid-row:1">${id.toUpperCase()} <span class="team-total">(${formatGold(total)} gold)</span></h2>`;
            team.forEach((p, index) => {
                html += renderPlayer(p).replace(
                    '<div class="player">',
                    `<div class="player" style="grid-column:${id === "blue" ? 1 : 3};grid-row:${index + 2}">`
                );
            });
            document.getElementById(id).innerHTML = html;
        }
        const monitoring = document.getElementById("monitoring");
        const roleDiffs = document.getElementById("role-diffs");
        monitoring.classList.toggle("has-matchups", data.roles_mirrored);
        roleDiffs.innerHTML = data.roles_mirrored
            ? `<div class="role-diff-heading" style="grid-column:2;grid-row:1">Diff</div>${data.role_diffs.map((entry, index) => {
                const state = entry.diff > 0 ? "ahead" : entry.diff < 0 ? "behind" : "";
                return `<div class="role-gold-diff ${state}" style="grid-column:2;grid-row:${index + 2}"><span class="role-name">${entry.role.toUpperCase()}</span><strong>${formatGoldDiff(entry.diff)}</strong></div>`;
            }).join('')}`
            : "";
        render("blue", data.blue, data.blue_total);
        render("red", data.red, data.red_total);
    } catch(e) {}
}

setInterval(updateHUD, 1500);
updateHUD();
setInterval(pollGameNavigation, 3000);
pollGameNavigation();
setInterval(pollChampionSelectNavigation, 2000);
pollChampionSelectNavigation();
loadAutomationStates();

// LoL Skins
let lolChampions = [];
let lolMasteryData = null;
let lolMasteryLoading = null;
let lolDataDragonVersion = "latest";
let lolSkinPreviewRequest = 0;
const lolExpandedChampions = new Set();

function escapeLoLHtml(value) {
    return String(value).replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[character]);
}

async function loadLoLPrefs(){
    document.getElementById("lol-prefs-list").innerHTML = "<p>Chargement LoL...</p>";
    document.getElementById("lol-catalog-status").textContent = "";
    try {
        const res = await fetch('/prefs?type=lol');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();

        const prefs = data.prefs || {};
        const champNames = data.champ_names || {};
        const champImages = data.champ_images || {};
        lolDataDragonVersion = data.dd_version || "latest";
        const catalogAvailable = Object.keys(champNames).length > 0;
        let ignoredChampions = 0;

        lolChampions = [];
        const library = prefs.library || {};
        const favorites = prefs.favorites || {};

        for (const [champIdStr, skins] of Object.entries(library)) {
            const champIdNum = parseInt(champIdStr);
            if (catalogAvailable && !Object.prototype.hasOwnProperty.call(champNames, String(champIdNum))) {
                ignoredChampions += 1;
                continue;
            }
            const champName = champNames[champIdNum] || `Champion inconnu`;
            const imageFile = champImages[champIdNum];

            const ownedSkins = skins.filter(s => s.owned === true);
            const favList = (favorites[champIdStr] || []).map(Number);

            lolChampions.push({
                id: champIdStr,
                name: champName,
                image: imageFile
                    ? `https://ddragon.leagueoflegends.com/cdn/${encodeURIComponent(lolDataDragonVersion)}/img/champion/${encodeURIComponent(imageFile)}`
                    : null,
                imageKey: imageFile ? imageFile.slice(0, -4) : null,
                skins: ownedSkins,
                favs: new Set(favList)
            });
        }

        const catalogStatus = document.getElementById("lol-catalog-status");
        if (ignoredChampions) {
            catalogStatus.textContent = ignoredChampions === 1
                ? "1 entrée masquée car absente du catalogue actuel de champions."
                : `${ignoredChampions} entrées masquées car absentes du catalogue actuel de champions.`;
        } else if (!catalogAvailable) {
            catalogStatus.textContent = "Catalogue Data Dragon indisponible : les entrées inconnues sont conservées.";
        }

        renderLoL();
    } catch (e) {
        console.error("Erreur load LoL :", e);
        document.getElementById("lol-catalog-status").textContent = "";
        document.getElementById("lol-prefs-list").innerHTML = `<p style="color:#ef4444;">Erreur LoL : ${e.message}</p>`;
    }
}

function sortLoL(){
    lolExpandedChampions.clear();
    const sort = document.getElementById("lol-sort").value;
    const status = document.getElementById("lol-sort-status");
    status.textContent = "";
    status.classList.remove("error");

    if (sort === "mastery" && !lolMasteryData) {
        status.textContent = "Chargement des maîtrises…";
        loadLolMastery()
            .then(() => {
                status.textContent = "";
                renderLoL();
            })
            .catch(error => {
                status.textContent = `Tri par maîtrise indisponible : ${error.message} Affichage alphabétique.`;
                status.classList.add("error");
                renderLoL();
            });
        return;
    }

    renderLoL();
}

async function loadLolMastery(){
    if (lolMasteryData) return;
    if (!lolMasteryLoading) {
        lolMasteryLoading = (async () => {
            try {
                const response = await fetch("/mastery", {cache: "no-store"});
                const data = await response.json();
                if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
                if (!Array.isArray(data.champions)) throw new Error("Format des maîtrises invalide.");
                lolMasteryData = new Map(data.champions.map(champion => [
                    Number(champion.championId),
                    {
                        level: Number(champion.championLevel),
                        points: Number(champion.championPoints)
                    }
                ]));
            } finally {
                lolMasteryLoading = null;
            }
        })();
    }
    return lolMasteryLoading;
}

function renderLoL(){
    let html = "";
    const term = document.getElementById("lol-search").value.toLowerCase().trim();
    const sort = document.getElementById("lol-sort").value;
    const list = lolChampions.filter(champ => champ.name.toLowerCase().includes(term));

    list.sort((a, b) => {
        if (sort === "skins") {
            const byCount = b.skins.length - a.skins.length;
            if (byCount) return byCount;
        } else if (sort === "mastery" && lolMasteryData) {
            const aMastery = lolMasteryData.get(Number(a.id));
            const bMastery = lolMasteryData.get(Number(b.id));
            if (aMastery && !bMastery) return -1;
            if (!aMastery && bMastery) return 1;
            if (aMastery && bMastery) {
                const byLevel = bMastery.level - aMastery.level;
                if (byLevel) return byLevel;
                const byPoints = bMastery.points - aMastery.points;
                if (byPoints) return byPoints;
            }
        }
        return a.name.localeCompare(b.name, "fr", {sensitivity: "base"});
    });

    if (list.length === 0) {
        html = "<p>Aucun champion possédé.</p>";
    } else {
        list.forEach(champ => {
            let skinsHtml = "";
            champ.skins.forEach(skin => {
                const skinId = Number(skin.id);
                const isFav = champ.favs.has(skinId);
                const skinIndex = skinId === 0 ? 0 : skinId % 1000;
                const splashUrl = champ.imageKey
                    ? `https://ddragon.leagueoflegends.com/cdn/img/champion/splash/${encodeURIComponent(champ.imageKey)}_${skinIndex}.jpg`
                    : "";
                skinsHtml += `
                <div class="lol-skin-row">
                    <button type="button" class="skin-name"${splashUrl ? ` data-splash-url="${escapeLoLHtml(splashUrl)}"` : ""}>${escapeLoLHtml(skin.name)}</button>
                    <span class="heart ${isFav ? 'red' : 'gray'}" role="button" tabindex="0" aria-label="${isFav ? "Retirer des favoris" : "Ajouter aux favoris"} : ${escapeLoLHtml(skin.name)}" onclick="toggleLoLFavorite('${champ.id}', ${skinId}, this)" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();this.click();}">
                        ${isFav ? '❤️' : '♡'}
                    </span>
                </div>`;
            });

            html += `
            <article class="lol-champ-card">
                <button type="button" class="lol-champ-toggle" aria-expanded="${lolExpandedChampions.has(champ.id)}" aria-controls="lol-skins-${champ.id}" onclick="toggleLoLChampion('${champ.id}', this)">
                    ${champ.image
                        ? `<img src="${escapeLoLHtml(champ.image)}" alt="" loading="lazy">`
                        : `<span class="lol-champ-fallback" aria-hidden="true">?</span>`}
                    <span class="lol-champ-name">${escapeLoLHtml(champ.name)}</span>
                    <span class="lol-skin-count">(${champ.skins.length})</span>
                    <svg class="lol-champ-chevron" viewBox="0 0 12 12" fill="none" aria-hidden="true"><path d="m2 4 4 4 4-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
                </button>
                <div class="lol-skins-list" id="lol-skins-${champ.id}"${lolExpandedChampions.has(champ.id) ? "" : " hidden"}>
                    ${skinsHtml || '<div style="padding:12px;text-align:center;color:#64748b;">Aucun skin possédé</div>'}
                </div>
            </article>`;
        });
    }

    document.getElementById("lol-prefs-list").innerHTML = html;
}

function filterLoL(){
    lolExpandedChampions.clear();
    renderLoL();
}

function toggleLoLChampion(champId, button){
    const expanded = !lolExpandedChampions.has(champId);
    if (expanded) lolExpandedChampions.add(champId);
    else lolExpandedChampions.delete(champId);
    button.setAttribute("aria-expanded", String(expanded));
    document.getElementById(`lol-skins-${champId}`).hidden = !expanded;
}

function positionLolSkinPreview(trigger){
    if (!trigger.isConnected) return;
    const preview = document.getElementById("lol-skin-preview");
    const triggerRect = trigger.getBoundingClientRect();
    const previewRect = preview.getBoundingClientRect();
    const gap = 12;
    const preferLeft = triggerRect.left + triggerRect.width / 2 > window.innerWidth / 2;
    let left = preferLeft
        ? triggerRect.left - previewRect.width - gap
        : triggerRect.right + gap;

    if (left < 8) left = triggerRect.right + gap;
    else if (left + previewRect.width > window.innerWidth - 8) {
        left = triggerRect.left - previewRect.width - gap;
    }
    left = Math.max(8, Math.min(left, window.innerWidth - previewRect.width - 8));

    const top = Math.max(
        8,
        Math.min(
            triggerRect.top + (triggerRect.height - previewRect.height) / 2,
            window.innerHeight - previewRect.height - 8
        )
    );
    preview.style.left = `${left}px`;
    preview.style.top = `${top}px`;
}

function showLolSkinPreview(trigger){
    const preview = document.getElementById("lol-skin-preview");
    const image = preview.querySelector("img");
    const caption = preview.querySelector(".lol-skin-preview-caption");
    const requestId = ++lolSkinPreviewRequest;
    const imageUrl = trigger.dataset.splashUrl;

    image.onload = null;
    image.onerror = null;
    image.hidden = true;
    image.removeAttribute("src");
    caption.textContent = trigger.textContent;
    caption.classList.remove("lol-skin-preview-error");
    image.alt = `Splashart : ${trigger.textContent}`;
    image.onload = () => {
        if (requestId !== lolSkinPreviewRequest || image.src !== imageUrl) return;
        image.hidden = false;
        positionLolSkinPreview(trigger);
    };
    image.onerror = () => {
        if (requestId !== lolSkinPreviewRequest || image.src !== imageUrl) return;
        image.hidden = true;
        caption.textContent = `Splashart indisponible : ${trigger.textContent}`;
        caption.classList.add("lol-skin-preview-error");
        positionLolSkinPreview(trigger);
    };
    preview.hidden = false;
    image.src = imageUrl;
    positionLolSkinPreview(trigger);
}

function hideLolSkinPreview(){
    const preview = document.getElementById("lol-skin-preview");
    const image = preview.querySelector("img");
    lolSkinPreviewRequest += 1;
    image.onload = null;
    image.onerror = null;
    image.hidden = true;
    image.removeAttribute("src");
    preview.hidden = true;
}

document.getElementById("lol-prefs-list").addEventListener("pointerover", event => {
    const trigger = event.target.closest(".skin-name[data-splash-url]");
    if (trigger && !trigger.contains(event.relatedTarget)) showLolSkinPreview(trigger);
});
document.getElementById("lol-prefs-list").addEventListener("pointerout", event => {
    const trigger = event.target.closest(".skin-name[data-splash-url]");
    if (trigger && !trigger.contains(event.relatedTarget)) hideLolSkinPreview();
});
document.getElementById("lol-prefs-list").addEventListener("focusin", event => {
    const trigger = event.target.closest(".skin-name[data-splash-url]");
    if (trigger) showLolSkinPreview(trigger);
});
document.getElementById("lol-prefs-list").addEventListener("focusout", event => {
    const trigger = event.target.closest(".skin-name[data-splash-url]");
    if (trigger) hideLolSkinPreview();
});

async function toggleLoLFavorite(champId, skinId, heart){
    const isFav = heart.classList.contains("red");
    try {
        const res = await fetch('/toggle_favorite', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({champId, skinId, add: !isFav})
        });
        if (!res.ok) throw new Error(await res.text());
        heart.classList.toggle("red", !isFav);
        heart.classList.toggle("gray", isFav);
        heart.textContent = !isFav ? '❤️' : '♡';
        heart.setAttribute("aria-label", `${!isFav ? "Retirer des favoris" : "Ajouter aux favoris"} : ${heart.parentElement.querySelector(".skin-name").textContent}`);
    } catch (e) {
        console.error("Erreur toggle LoL :", e);
        alert("Erreur sauvegarde LoL");
    }
}

// TFT Random (inchangé)
let tftCategories = [];
async function loadTFTPrefs(){
    document.getElementById("tft-prefs-list").innerHTML = "<p>Chargement TFT...</p>";
    try {
        const res = await fetch('/prefs?type=tft');
        console.log("Réponse HTTP TFT :", res.status);
        if (!res.ok) {
            const errText = await res.text();
            throw new Error(`HTTP ${res.status} - ${errText}`);
        }

        const data = await res.json();
        console.log("Données TFT reçues :", data);

        const prefs = data.prefs || {};
        const library = prefs.library || {};
        const favorites = prefs.favorites || {};

        tftCategories = [];
        const categories = [
            {key: "companions", name: "Companions (Tacticiens)"},
            {key: "map_skins", name: "Map Skins (Arènes)"},
            {key: "damage_skins", name: "Damage Skins"},
            {key: "zoom_skins", name: "Zoom Skins"}
        ];

        categories.forEach(c => {
            const items = (library[c.key] || []).filter(i => i.owned === true);
            const favList = favorites[c.key] || [];

            tftCategories.push({
                category: c.key,
                displayName: c.name,
                items: items,
                favs: new Set(favList)
            });
        });

        renderTFT();
    } catch (e) {
        console.error("Erreur load TFT :", e);
        document.getElementById("tft-prefs-list").innerHTML = `
            <p style="color:#ef4444;">Erreur chargement TFT : ${e.message}</p>
            <p>Vérifie que tft_randomizer.py a bien généré tft_prefs.json</p>
        `;
    }
}

function renderTFT(filtered = null){
    let html = "";
    const list = filtered || tftCategories;

    if (list.length === 0) {
        html = "<p>Aucune catégorie TFT détectée.</p>";
    } else {
        list.forEach(cat => {
            let itemsHtml = "";
            cat.items.forEach(item => {
                const isFav = cat.favs.has(item.id);
                itemsHtml += `
                <div class="item">
                    <span class="item-name">${item.name}</span>
                    <span class="heart ${isFav ? 'red' : 'gray'}" onclick="toggleTFTFavorite('${cat.category}', '${item.id}', this)">
                        ${isFav ? '❤️' : '♡'}
                    </span>
                </div>`;
            });

            html += `
            <div class="tft-card">
                <div class="card-header">${cat.displayName}</div>
                <div class="grid-container">
                    ${itemsHtml || '<div style="padding:20px;text-align:center;color:#64748b;">Aucun possédé</div>'}
                </div>
            </div>`;
        });
    }

    document.getElementById("tft-prefs-list").innerHTML = html;
}

function filterTFT(){
    const term = document.getElementById("tft-search").value.toLowerCase().trim();
    if (!term) return renderTFT();
    const filtered = tftCategories.filter(c => c.displayName.toLowerCase().includes(term));
    renderTFT(filtered);
}

let iconInventory = [];
let iconOverrides = {};
let iconDefaultId = null;
let ownedChampions = [];
let selectedChampionId = null;
let iconChampNames = {};
let DD_VERSION = null;
let showHiddenIcons = false;
let currentIconList = [];
let selectedIconIds = [];
let lastSelectedIconIndex = null;

async function loadIconPrefs(){
    document.getElementById("icon-prefs-list").innerHTML = "<p>Chargement Icônes...</p>";
    try {
        const res = await fetch('/prefs?type=icon');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        const prefs = data.prefs || {};
        const iconPrefs = prefs.summoner_icon || {};

        iconInventory = iconPrefs.inventory || [];
        iconOverrides = iconPrefs.champion_overrides || {};
        iconDefaultId = iconPrefs.default || null;
        iconChampNames = data.champ_names || {};
        DD_VERSION = data.dd_version || DD_VERSION;

        ownedChampions = Object.keys(prefs.library || {}).map(champId => {
            return {
                id: champId,
                name: iconChampNames[champId] || `Champion ${champId}`
            };
        }).sort((a, b) => a.name.localeCompare(b.name, 'fr'));

        if (selectedChampionId && !ownedChampions.some(ch => ch.id === selectedChampionId)) {
            selectedChampionId = null;
        }

        const toggleButton = document.getElementById("toggle-hidden-btn");
        if (toggleButton) {
            toggleButton.textContent = showHiddenIcons ? "Masquer les cachées" : "Afficher les cachées";
        }

        renderSelectedChampion();
        renderIcons();
        updateSelectedCount();
        renderIconOverrides();
    } catch (e) {
        console.error("Erreur chargement Icônes :", e);
        document.getElementById("icon-prefs-list").innerHTML = `<p style="color:#ef4444;">Erreur chargement Icônes : ${e.message}</p>`;
    }
}

function renderSelectedChampion(){
    const card = document.getElementById("selected-champ-card");
    if (!selectedChampionId) {
        card.innerHTML = `
            <div style="font-weight:700;color:#60a5fa;">Aucun champion sélectionné</div>
            <div class="meta">Recherchez un champion ci-dessus pour l'associer à une icône dans la liste.</div>`;
        return;
    }

    const champ = ownedChampions.find(c => c.id === selectedChampionId) || {id:selectedChampionId, name:`Champion ${selectedChampionId}`};
    const overrideId = iconOverrides[selectedChampionId];
    const overrideIcon = overrideId ? iconInventory.find(i => i.id === overrideId) : null;
    const overrideLabel = overrideId ? `Icone dédiée : IC${overrideId}` : 'Pas d’icône dédiée définie';
    const defaultLabel = iconDefaultId ? `Valeur par défaut : IC${iconDefaultId}` : 'Aucune icône par défaut définie';
    const overrideImage = overrideIcon ? `<img src="${overrideIcon.image || `https://ddragon.leagueoflegends.com/cdn/${DD_VERSION}/img/profileicon/${overrideId}.png`}" alt="IC${overrideId}" style="width:64px;height:64px;border-radius:14px;border:1px solid #334155;margin-top:10px;" />` : '';

    card.innerHTML = `
        <div style="font-weight:700;color:#60a5fa;">${champ.name}</div>
        <div class="meta">ID ${champ.id}</div>
        <div class="meta">${overrideLabel}</div>
        ${overrideImage}
        <div class="meta">${defaultLabel}</div>
        <div class="meta" style="margin-top:10px;">Cliquez sur une icône pour l’affecter à ce champion. Le bouton « Définir par défaut » reste disponible pour l’ensemble du compte.</div>
        <button onclick="clearChampionSelection()" class="secondary" style="margin-top:12px;">Effacer la sélection</button>`;
}

function updateChampionSuggestions(){
    const query = document.getElementById("champ-search").value.toLowerCase().trim();
    const suggestions = ownedChampions.filter(champ => {
        return champ.name.toLowerCase().includes(query) || champ.id.includes(query);
    }).slice(0, 30);

    const html = suggestions.length ? suggestions.map(champ => {
        return `<div class="champ-suggestion" onclick="selectChampion('${champ.id}')">${champ.name} (ID ${champ.id})</div>`;
    }).join('') : `<div class="champ-suggestion">Aucun champion trouvé</div>`;

    document.getElementById("champ-suggestions").innerHTML = html;
}

function selectChampion(champId){
    selectedChampionId = champId;
    const champ = ownedChampions.find(c => c.id === champId);
    document.getElementById("champ-search").value = champ ? champ.name : champId;
    document.getElementById("champ-suggestions").innerHTML = "";
    renderSelectedChampion();
}

function clearChampionSelection(){
    selectedChampionId = null;
    document.getElementById("champ-search").value = "";
    document.getElementById("champ-suggestions").innerHTML = "";
    renderSelectedChampion();
}

function renderIcons(filtered = null){
    const list = (filtered || iconInventory).filter(icon => showHiddenIcons || icon.owned);
    let html = "";

    if (list.length === 0) {
        html = "<p>Aucune icône détectée.</p>";
    } else {
        currentIconList = list;
        html = `<div class="icon-grid">`;
        list.forEach((icon, index) => {
            const isDefault = String(icon.id) === String(iconDefaultId);
            const isSelectedOverride = selectedChampionId && String(iconOverrides[selectedChampionId]) === String(icon.id);
            const isSelected = selectedIconIds.includes(icon.id) || isSelectedOverride;
            const imageUrl = icon.image || `https://ddragon.leagueoflegends.com/cdn/${DD_VERSION}/img/profileicon/${icon.id}.png`;
            const hiddenLabel = icon.owned ? "" : `<div style="color:#f97316;font-weight:700;margin-top:8px;">Cachée</div>`;
            html += `
                <div class="icon-card${isSelected ? ' selected' : ''}" onclick="toggleIconSelection(event, ${icon.id}, ${index})">
                    <img src="${imageUrl}" alt="Icon ${icon.id}" />
                    <div class="item-name">IC${icon.id}</div>
                    ${hiddenLabel}
                    <div class="icon-actions">
                        <button onclick="event.stopPropagation(); setDefaultIcon(${icon.id})" class="${isDefault ? 'secondary' : ''}">${isDefault ? 'Défaut actif' : 'Définir par défaut'}</button>
                        <button onclick="event.stopPropagation(); assignIconToSelectedChampion(${icon.id})" class="${isSelectedOverride ? 'secondary' : ''}">${isSelectedOverride ? 'Affecté au champion' : 'Associer'}</button>
                        <button onclick="event.stopPropagation(); setIconOwned(${icon.id}, ${icon.owned ? 'false' : 'true'})" class="secondary">${icon.owned ? '🗑️ Masquer' : '↩️ Restaurer'}</button>
                    </div>
                </div>`;
        });
        html += `</div>`;
    }

    document.getElementById("icon-prefs-list").innerHTML = html;
}

function toggleIconSelection(event, iconId, index){
    const isButton = event.target.closest('button');
    if (isButton) return;

    if (event.shiftKey && lastSelectedIconIndex !== null) {
        applySelectionRange(lastSelectedIconIndex, index);
    } else if (event.ctrlKey || event.metaKey) {
        if (selectedIconIds.includes(iconId)) {
            selectedIconIds = selectedIconIds.filter(id => id !== iconId);
        } else {
            selectedIconIds.push(iconId);
            lastSelectedIconIndex = index;
        }
    } else {
        if (selectedIconIds.length === 1 && selectedIconIds[0] === iconId) {
            selectedIconIds = [];
            lastSelectedIconIndex = null;
        } else {
            selectedIconIds = [iconId];
            lastSelectedIconIndex = index;
        }
    }
    renderIcons(currentIconList);
    updateSelectedCount();
}

function applySelectionRange(fromIndex, toIndex){
    const start = Math.min(fromIndex, toIndex);
    const end = Math.max(fromIndex, toIndex);
    const rangeIds = currentIconList.slice(start, end + 1).map(icon => icon.id);
    const uniqueIds = new Set([...selectedIconIds, ...rangeIds]);
    selectedIconIds = Array.from(uniqueIds);
    lastSelectedIconIndex = toIndex;
}

function updateSelectedCount(){
    const count = selectedIconIds.length;
    const label = document.getElementById('selected-icon-count');
    if (label) {
        label.textContent = `${count} icône${count > 1 ? 's' : ''} sélectionnée${count > 1 ? 's' : ''}`;
    }
}

function clearIconSelection(){
    selectedIconIds = [];
    lastSelectedIconIndex = null;
    renderIcons(currentIconList);
    updateSelectedCount();
}

async function hideSelectedIcons(){
    if (!selectedIconIds.length) {
        return alert('Aucune icône sélectionnée.');
    }
    if (!confirm(`Masquer ${selectedIconIds.length} icône${selectedIconIds.length > 1 ? 's' : ''} ?`)) {
        return;
    }
    try {
        const res = await fetch('/set_icon_owned_bulk', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({iconIds: selectedIconIds, owned: false})
        });
        if (!res.ok) throw new Error('Échec mise à jour icônes');
        await res.json();
        clearIconSelection();
        await loadIconPrefs();
    } catch (e) {
        console.error('Erreur masquage icônes sélectionnées :', e);
        alert('Impossible de masquer les icônes sélectionnées');
    }
}

function filterIcons(){
    const term = document.getElementById("icon-search").value.toLowerCase().trim();
    if (!term) return renderIcons();
    const filtered = iconInventory.filter(icon => (icon.name.toLowerCase().includes(term) || String(icon.id).includes(term)) && (showHiddenIcons || icon.owned));
    renderIcons(filtered);
}

function toggleShowHiddenIcons(){
    showHiddenIcons = !showHiddenIcons;
    const toggleButton = document.getElementById("toggle-hidden-btn");
    if (toggleButton) {
        toggleButton.textContent = showHiddenIcons ? "Masquer les cachées" : "Afficher les cachées";
    }
    renderIcons();
}

function setIconOwned(iconId, owned){
    fetch('/set_icon_owned', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({iconId, owned})
    }).then(res => {
        if (!res.ok) throw new Error('Erreur mise à jour icône');
        return res.json();
    }).then(() => loadIconPrefs()).catch(e => {
        console.error('Erreur mise à jour ownership icône :', e);
        alert('Impossible de mettre à jour l’icône');
    });
}

function assignIconToSelectedChampion(iconId){
    if (!selectedChampionId) {
        return alert('Veuillez sélectionner d’abord un champion pour associer cette icône.');
    }
    saveIconOverride(selectedChampionId, iconId);
}

async function saveIconOverride(champId, iconId){
    try {
        const res = await fetch('/set_icon_override', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({champId, iconId})
        });
        if (!res.ok) throw new Error(await res.text());
        await loadIconPrefs();
    } catch (e) {
        console.error("Erreur sauvegarde override :", e);
        alert("Erreur sauvegarde override : " + e.message);
    }
}

async function setDefaultIcon(iconId){
    try {
        const res = await fetch('/set_icon_default', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({iconId})
        });
        if (!res.ok) throw new Error(await res.text());
        await loadIconPrefs();
    } catch (e) {
        console.error("Erreur définition icône par défaut :", e);
        alert("Erreur définition icône par défaut : " + e.message);
    }
}

async function removeIconOverride(champId){
    try {
        const res = await fetch('/remove_icon_override', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({champId})
        });
        if (!res.ok) throw new Error(await res.text());
        await loadIconPrefs();
    } catch (e) {
        console.error("Erreur suppression override :", e);
        alert("Erreur suppression override : " + e.message);
    }
}

function renderIconOverrides(){
    let html = `<div class="card-header">Affectations d'icônes par champion</div>`;
    const entries = Object.entries(iconOverrides || {});

    if (entries.length === 0) {
        html += '<div style="padding:18px;color:#94a3b8;">Aucune affectation de champion définie.</div>';
    } else {
        html += '<div class="grid-container">';
        entries.forEach(([champId, iconId]) => {
            const champName = iconChampNames[champId] || `Champion ${champId}`;
            const icon = iconInventory.find(i => i.id === iconId) || {};
            const imageUrl = icon.image || `https://ddragon.leagueoflegends.com/cdn/${DD_VERSION}/img/profileicon/${iconId}.png`;
            html += `
                <div class="item" style="align-items:center;gap:12px;">
                    <img src="${imageUrl}" alt="Icon ${iconId}" style="width:48px;height:48px;border-radius:12px;object-fit:cover;border:1px solid #334155;background:#0f172a;" />
                    <div class="item-name">${champName} → IC${iconId}</div>
                    <span class="heart secondary" onclick="removeIconOverride('${champId}')">❌</span>
                </div>`;
        });
        html += '</div>';
    }

    document.getElementById("icon-overrides-list").innerHTML = html;
}

async function toggleTFTFavorite(category, itemId, heart){
    const isFav = heart.classList.contains("red");
    try {
        const res = await fetch('/toggle_tft_favorite', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({category, itemId, add: !isFav})
        });
        if (!res.ok) {
            const err = await res.text();
            throw new Error(err);
        }
        heart.classList.toggle("red", !isFav);
        heart.classList.toggle("gray", isFav);
        heart.textContent = !isFav ? '❤️' : '♡';
    } catch (e) {
        console.error("Erreur toggle TFT :", e);
        alert("Erreur sauvegarde TFT : " + e.message);
    }
}
</script>
</body>
</html>
"""

# =========================================================
# ROUTES
# =========================================================
MONITORING_ROLE_ORDER = ("top", "jungle", "mid", "adc", "support")
_MONITORING_SPELL_IMAGES = {
    1: "SummonerBoost.png",
    3: "SummonerExhaust.png",
    4: "SummonerFlash.png",
    6: "SummonerHaste.png",
    7: "SummonerHeal.png",
    11: "SummonerSmite.png",
    12: "SummonerTeleport.png",
    13: "SummonerMana.png",
    14: "SummonerDot.png",
    21: "SummonerBarrier.png",
    32: "SummonerSnowball.png",
}
_MONITORING_SPELL_IDS_BY_NAME = {
    "barriere": 21,
    "barrier": 21,
    "chatiment": 11,
    "clarte": 13,
    "clarity": 13,
    "cleanse": 1,
    "dot": 14,
    "epuisement": 3,
    "exhaust": 3,
    "fatigue": 3,
    "fantome": 6,
    "flash": 4,
    "ghost": 6,
    "heal": 7,
    "haste": 6,
    "ignite": 14,
    "mark": 32,
    "mana": 13,
    "marque": 32,
    "boost": 1,
    "purification": 1,
    "sauteclair": 4,
    "soins": 7,
    "snowball": 32,
    "smite": 11,
    "teleport": 12,
    "teleportation": 12,
    "embrasement": 14,
}


def _normalize_monitoring_role(role):
    value = "".join(character for character in str(role or "").casefold() if character.isalnum())
    if "top" in value:
        return "top"
    if "jungle" in value:
        return "jungle"
    if "middle" in value or value == "mid":
        return "mid"
    if "bottom" in value or value in ("bot", "adc"):
        return "adc"
    if "utility" in value or "support" in value:
        return "support"
    return None


def _normalize_champion_lookup_name(value):
    return "".join(character for character in str(value or "").casefold() if character.isalnum())


def _monitoring_champion_icon(player):
    if not isinstance(player, dict) or not MASTERY_CHAMP_IMAGES:
        return None

    lookup_names = set()
    for field in ("championName", "rawChampionName"):
        value = player.get(field)
        if not value:
            continue
        lookup_names.add(_normalize_champion_lookup_name(value))
        lookup_names.add(_normalize_champion_lookup_name(str(value).rsplit("_", 1)[-1]))

    for champion_id, image in MASTERY_CHAMP_IMAGES.items():
        names = {
            _normalize_champion_lookup_name(os.path.splitext(image)[0]),
            _normalize_champion_lookup_name(MASTERY_CHAMP_NAMES.get(champion_id)),
        }
        if lookup_names.intersection(names):
            return (
                f"https://ddragon.leagueoflegends.com/cdn/{MASTERY_DD_VERSION}"
                f"/img/champion/{image}"
            )
    return None


def _monitoring_spell_id(spell):
    spell_id = spell.get("id")
    try:
        numeric_id = int(spell_id)
    except (TypeError, ValueError):
        numeric_id = None
    if numeric_id in _MONITORING_SPELL_IMAGES:
        return numeric_id

    for field in ("displayName", "rawDisplayName"):
        normalized_name = "".join(
            character
            for character in unicodedata.normalize(
                "NFKD",
                str(spell.get(field) or "").casefold(),
            )
            if character.isalnum()
        )
        spell_id = _MONITORING_SPELL_IDS_BY_NAME.get(normalized_name)
        if spell_id is None:
            spell_id = next(
                (
                    candidate_id
                    for alias, candidate_id in _MONITORING_SPELL_IDS_BY_NAME.items()
                    if alias in normalized_name
                ),
                None,
            )
        if spell_id is not None:
            return spell_id
    return None


def _monitoring_spell_icon(spell):
    image = _MONITORING_SPELL_IMAGES.get(_monitoring_spell_id(spell))
    if image is None:
        return None

    return (
        f"https://ddragon.leagueoflegends.com/cdn/{MASTERY_DD_VERSION}"
        f"/img/spell/{image}"
    )


def _order_monitoring_teams(blue, red):
    expected_roles = set(MONITORING_ROLE_ORDER)
    if any(
        len(team) != 5
        or {player["role"] for player in team} != expected_roles
        for team in (blue, red)
    ):
        return False

    role_order = {role: index for index, role in enumerate(MONITORING_ROLE_ORDER)}
    blue.sort(key=lambda player: role_order[player["role"]])
    red.sort(key=lambda player: role_order[player["role"]])
    return True


def get_game_data():
    try:
        r = requests.get("https://127.0.0.1:2999/liveclientdata/allgamedata", verify=False, timeout=3)
        data = r.json()

        active_name = data["activePlayer"]["summonerName"]

        blue = []; red = []; bt = rt = 0
        active_team = None

        for p in data["allPlayers"]:
            name = p["summonerName"]
            items_value = sum(it["price"] * it["count"] for it in p["items"])
            gold = items_value

            spells = []
            ss = p.get("summonerSpells", {})
            for k in ["summonerSpellOne", "summonerSpellTwo"]:
                if k in ss:
                    spell = ss[k]
                    spells.append({
                        "name": spell.get("displayName", "?"),
                        "id": _monitoring_spell_id(spell),
                        "icon": _monitoring_spell_icon(spell),
                    })

            role = _normalize_monitoring_role(p.get("position") or p.get("role"))
            player = {
                "name": name,
                "gold": int(gold),
                "spells": spells,
                "role": role,
                "champion_icon": _monitoring_champion_icon(p),
            }

            if p["team"] == "ORDER":
                blue.append(player); bt += gold
                if name == active_name:
                    active_team = "blue"
            else:
                red.append(player); rt += gold
                if name == active_name:
                    active_team = "red"

        roles_mirrored = _order_monitoring_teams(blue, red)
        if active_team is None:
            raise ValueError("Joueur actif introuvable dans les équipes")

        role_diffs = []
        if roles_mirrored:
            for blue_player, red_player in zip(blue, red):
                blue_diff = blue_player["gold"] - red_player["gold"]
                role_diffs.append({
                    "role": blue_player["role"],
                    "diff": int(blue_diff if active_team == "blue" else -blue_diff),
                })

        return {
            "blue": blue, "red": red,
            "blue_total": int(bt), "red_total": int(rt),
            "active_team": active_team,
            "diff": int(bt - rt if active_team == "blue" else rt - bt),
            "spell_version": MASTERY_DD_VERSION,
            "roles_mirrored": roles_mirrored,
            "role_diffs": role_diffs,
        }
    except:
        return {
            "blue": [], "red": [], "blue_total": 0, "red_total": 0,
            "active_team": None, "diff": 0,
            "spell_version": MASTERY_DD_VERSION,
            "roles_mirrored": False, "role_diffs": [],
        }

@app.route("/")
def index():
    return render_template_string(
        MAIN_HTML,
        update_widget=render_update_widget("LoLMonitor"),
    )

@app.route("/data")
def data():
    return jsonify(get_game_data())

@app.route("/mastery-panel")
def mastery_panel():
    return render_template_string(
        MASTERY_HTML,
        update_widget=render_update_widget("LoLMastery"),
    )

@app.route("/mastery")
def mastery_data():
    payload, status = get_mastery_data(
        MASTERY_CHAMP_NAMES, MASTERY_CHAMP_IMAGES, MASTERY_DD_VERSION
    )
    if status == 200:
        payload = add_pull_favorite_flags(payload)
        tracked_challenges, tracked_challenges_error = get_tracked_challenges_for_mastery()
        payload["trackedChallenges"] = tracked_challenges
        if tracked_challenges_error:
            payload["trackedChallengesError"] = tracked_challenges_error
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response, status

@app.route("/post-game-mastery-update")
def mastery_post_game_update():
    payload, status = get_post_game_mastery_update()
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response, status

@app.route("/history-panel")
def history_panel():
    return HISTORY_HTML.replace("__DD_VERSION__", MASTERY_DD_VERSION or "latest")

@app.route("/history/api/augments")
def history_augment_catalog():
    global _HISTORY_AUGMENT_CATALOG
    if _HISTORY_AUGMENT_CATALOG is None:
        try:
            response = requests.get(_HISTORY_AUGMENT_CATALOG_URL, timeout=10)
            response.raise_for_status()
            entries = response.json()
        except (requests.RequestException, ValueError, TypeError) as error:
            return jsonify({
                "error": f"Impossible de charger les icônes d’augmentations : {error}"
            }), 502
        if not isinstance(entries, list):
            return jsonify({"error": "Le catalogue d’augmentations renvoyé est invalide."}), 502

        catalog = {}
        asset_prefix = "/lol-game-data/assets/"
        for augment in entries:
            if not isinstance(augment, dict):
                continue
            augment_id = augment.get("id")
            asset_path = augment.get("augmentSmallIconPath")
            if (
                isinstance(augment_id, bool)
                or not str(augment_id).isdigit()
                or not isinstance(asset_path, str)
                or not asset_path.startswith(asset_prefix)
            ):
                continue
            asset_path = asset_path[len(asset_prefix):].lower()
            if ".." in asset_path.split("/"):
                continue
            name = augment.get("nameTRA") or augment.get("name")
            direct_description = (
                augment.get("descriptionTRA")
                or augment.get("descTRA")
                or augment.get("description")
                or augment.get("desc")
            )
            description = _clean_history_augment_description(direct_description)
            catalog[str(augment_id)] = {
                "name": name if isinstance(name, str) and name.strip() else f"Augmentation {augment_id}",
                "description": description,
                "image": (
                    "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/"
                    f"global/default/{asset_path}"
                ),
            }
        if not catalog:
            return jsonify({"error": "Le catalogue d’augmentations ne contient aucune icône utilisable."}), 502
        _HISTORY_AUGMENT_CATALOG = catalog

    response = jsonify({"augments": _HISTORY_AUGMENT_CATALOG})
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@app.route("/history/api/augment-descriptions")
def history_augment_descriptions():
    global _HISTORY_AUGMENT_DESCRIPTIONS, _HISTORY_AUGMENT_DESCRIPTION_ERROR
    if _HISTORY_AUGMENT_DESCRIPTIONS is None:
        try:
            _HISTORY_AUGMENT_DESCRIPTIONS = _load_history_augment_descriptions()
        except (OSError, requests.RequestException, ValueError, TypeError) as error:
            _HISTORY_AUGMENT_DESCRIPTION_ERROR = (
                f"Impossible d’importer les effets des augmentations dans le cache local : {error}"
            )
        else:
            _HISTORY_AUGMENT_DESCRIPTION_ERROR = None

    response = jsonify({
        "descriptions": _HISTORY_AUGMENT_DESCRIPTIONS or {},
        "descriptionError": _HISTORY_AUGMENT_DESCRIPTION_ERROR,
    })
    response.headers["Cache-Control"] = (
        "no-store"
        if _HISTORY_AUGMENT_DESCRIPTION_ERROR
        else "public, max-age=86400"
    )
    return response


@app.route("/history/api/champions")
def history_champion_catalog():
    if not MASTERY_CHAMP_NAMES:
        return jsonify({"error": "Catalogue des champions indisponible."}), 502
    champions = [
        {
            "championId": champion_id,
            "name": name,
            "image": (
                f"https://ddragon.leagueoflegends.com/cdn/{MASTERY_DD_VERSION}/img/champion/{MASTERY_CHAMP_IMAGES[champion_id]}"
                if champion_id in MASTERY_CHAMP_IMAGES
                else None
            ),
        }
        for champion_id, name in MASTERY_CHAMP_NAMES.items()
    ]
    champions.sort(key=lambda champion: champion["name"].casefold())
    response = jsonify({"champions": champions})
    response.headers["Cache-Control"] = "no-store"
    return response


def _usable_history_champion_name(name):
    if not isinstance(name, str):
        return None
    name = name.strip()
    return name if name and name.casefold() != "invalid" else None


def _history_champion_name(name, champion_id):
    return _usable_history_champion_name(name) or MASTERY_CHAMP_NAMES.get(
        champion_id,
        f"Champion {champion_id}" if champion_id else "Champion inconnu",
    )


def _add_history_champion_names(games):
    for game in games:
        local_id = game["local_champion_id"]
        game["championName"] = _history_champion_name(
            game.get("local_champion_name"),
            local_id,
        )
        local_image = MASTERY_CHAMP_IMAGES.get(local_id)
        game["championImage"] = (
            f"https://ddragon.leagueoflegends.com/cdn/{MASTERY_DD_VERSION}/img/champion/{local_image}"
            if local_image
            else None
        )
        for player in game["players"]:
            champion_id = player["champion_id"]
            player["championName"] = _history_champion_name(
                player.get("champion_name"),
                champion_id,
            )
            image = MASTERY_CHAMP_IMAGES.get(champion_id)
            player["championImage"] = (
                f"https://ddragon.leagueoflegends.com/cdn/{MASTERY_DD_VERSION}/img/champion/{image}"
                if image
                else None
            )

@app.route("/history/api/accounts")
def history_accounts():
    try:
        accounts = list_history_accounts()
    except (OSError, sqlite3.Error) as error:
        return jsonify({"error": f"Impossible de lire les comptes de l’historique : {error}"}), 500
    response = jsonify({"accounts": accounts})
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/history/api/players")
def history_players():
    try:
        payload = list_history_players(request.args.get("account"))
    except (OSError, sqlite3.Error, TypeError) as error:
        return jsonify({"error": f"Impossible de lire les joueurs de l’historique : {error}"}), 500
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/history/api/games")
def history_games():
    try:
        payload = list_history_games(
            account_key=request.args.get("account"),
            limit=request.args.get("limit", 20),
            offset=request.args.get("offset", 0),
            mode=request.args.get("mode"),
            result=request.args.get("result"),
            days=request.args.get("days"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
            segment_id=request.args.get("segment_id"),
            champion_id=request.args.get("champion_id"),
            player_keys=request.args.getlist("player"),
            mode_group=request.args.get("mode_group"),
        )
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except (OSError, sqlite3.Error, TypeError) as error:
        return jsonify({"error": f"Impossible de lire l’historique des parties : {error}"}), 500
    _add_history_champion_names(payload["games"])
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response

@app.route("/history/api/games/<int:history_id>/repair", methods=["POST"])
def history_repair_game(history_id):
    try:
        repair_result = repair_history_game(
            history_id,
            account_key=request.args.get("account"),
        )
    except LookupError as error:
        return jsonify({"error": str(error)}), 404
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except (OSError, sqlite3.Error, TypeError) as error:
        return jsonify({"error": f"Impossible de recalculer cette partie : {error}"}), 500
    message = "Partie recalculée à partir de sa copie locale."
    if not repair_result["mastery_points_available"]:
        message += " Gain de maîtrise indisponible dans la copie locale."
    if not repair_result["account_xp_available"]:
        message += " XP du compte indisponible dans la copie locale."
    rank_enrichment_queued = False
    try:
        start_match_rank_capture(
            request.args.get("account"),
            repair_result["game_id"],
            rank_source="current",
        )
    except RiotRankError as error:
        message += f" Enrichissement des identifiants et rangs impossible : {error}"
    else:
        rank_enrichment_queued = True
        message += " Enrichissement des liens DPM et des rangs planifié."
    response = jsonify({
        **repair_result,
        "rank_enrichment_queued": rank_enrichment_queued,
        "message": message,
    })
    response.headers["Cache-Control"] = "no-store"
    return response

@app.route("/history/api/stats")
def history_stats():
    try:
        payload = get_history_stats(
            account_key=request.args.get("account"),
            days=request.args.get("days"),
            mode=request.args.get("mode"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
            segment_id=request.args.get("segment_id"),
        )
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except (OSError, sqlite3.Error, TypeError) as error:
        return jsonify({"error": f"Impossible de calculer les statistiques : {error}"}), 500
    for champion in payload["topChampions"]:
        champion_id = champion["championId"]
        champion["name"] = _history_champion_name(
            champion.get("championName"),
            champion_id,
        )
        image = MASTERY_CHAMP_IMAGES.get(champion_id)
        champion["image"] = (
            f"https://ddragon.leagueoflegends.com/cdn/{MASTERY_DD_VERSION}/img/champion/{image}"
            if image
            else None
        )
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/history/api/stats/champions")
def history_champion_stats():
    try:
        payload = get_history_champion_stats(
            account_key=request.args.get("account"),
            mode=request.args.get("mode"),
            days=request.args.get("days"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
            segment_id=request.args.get("segment_id"),
        )
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except (OSError, sqlite3.Error, TypeError) as error:
        return jsonify({"error": f"Impossible de calculer les statistiques des champions : {error}"}), 500
    for champion in payload["champions"]:
        champion_id = champion["championId"]
        champion["name"] = _history_champion_name(
            champion.get("championName"),
            champion_id,
        )
        image = MASTERY_CHAMP_IMAGES.get(champion_id)
        champion["image"] = (
            f"https://ddragon.leagueoflegends.com/cdn/{MASTERY_DD_VERSION}/img/champion/{image}"
            if image
            else None
        )
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/history/api/stats/augments")
def history_augment_stats():
    try:
        payload = get_history_augment_stats(
            account_key=request.args.get("account"),
            days=request.args.get("days"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
            segment_id=request.args.get("segment_id"),
        )
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except (OSError, sqlite3.Error, TypeError) as error:
        return jsonify({"error": f"Impossible de calculer les statistiques des augmentations : {error}"}), 500
    for augment in payload["augments"]:
        for champion in augment["champions"]:
            champion_id = champion["championId"]
            champion["name"] = _history_champion_name(
                champion.get("championName"),
                champion_id,
            )
            image = MASTERY_CHAMP_IMAGES.get(champion_id)
            champion["image"] = (
                f"https://ddragon.leagueoflegends.com/cdn/{MASTERY_DD_VERSION}/img/champion/{image}"
                if image
                else None
            )
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response

@app.route("/history/api/account-record")
def history_account_record():
    try:
        payload = get_history_account_record(
            account_key=request.args.get("account"),
        )
    except (OSError, sqlite3.Error, ValueError, TypeError) as error:
        return jsonify({"error": f"Impossible de calculer le bilan du compte : {error}"}), 500
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response

@app.route("/history/api/status")
def history_status():
    response = jsonify(get_collector_status())
    response.headers["Cache-Control"] = "no-store"
    return response

@app.route("/history/api/import-lcu", methods=["POST"])
def history_import_lcu():
    summoner_payload, status = get_lcu_current_summoner()
    if status != 200:
        return jsonify(summoner_payload), status

    account = summoner_payload["account"]
    page_size = 20
    records = []
    start = 0
    total_count = None
    while total_count is None or start < total_count:
        page, status = get_lcu_match_history_page(
            account["puuid"],
            start,
            start + page_size,
        )
        if status != 200:
            return jsonify(page), status

        games = page["games"]
        total_count = page["gameCount"]
        if not games:
            break
        records.extend(games)
        start += len(games)
        if total_count is None and len(games) < page_size:
            break

    try:
        imported = import_lcu_match_history(records, account)
    except (OSError, sqlite3.Error, ValueError, TypeError) as error:
        return jsonify({"error": f"Impossible d’importer l’historique du client LoL : {error}"}), 500
    enrichment_error = None
    if records:
        try:
            start_current_rank_enrichment(
                account_key=str(account["summonerId"]),
                game_ids=[record["gameId"] for record in records if record.get("gameId")],
            )
        except RiotRankError as error:
            enrichment_error = str(error)
    response = jsonify({
        "account_key": str(account["summonerId"]),
        "fetched": len(records),
        "enrichment_error": enrichment_error,
        **imported,
    })
    response.headers["Cache-Control"] = "no-store"
    return response

@app.route("/history/api/rank-settings", methods=["GET", "POST", "DELETE"])
def history_rank_settings():
    try:
        if request.method == "GET":
            payload = get_rank_settings()
            return jsonify(payload)
        if request.method == "DELETE":
            return jsonify(clear_rank_settings())

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Le formulaire de configuration Riot est invalide."}), 400
        current = get_rank_settings()
        region = data.get("region", current["region"])
        api_key = data.get("api_key")
        if api_key is not None and not isinstance(api_key, str):
            return jsonify({"error": "La clé Riot doit être du texte."}), 400
        return jsonify(save_rank_settings(api_key, region))
    except RiotRankError as error:
        status_code = {
            401: 400,
            403: 400,
            429: 429,
        }.get(error.status_code, 502)
        return jsonify({"error": str(error)}), status_code

@app.route("/history/api/ranks/enrich-current", methods=["POST"])
def history_enrich_current_ranks():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"error": "Les paramètres de récupération des rangs sont invalides."}), 400
    try:
        status = start_current_rank_enrichment(
            data.get("region"),
            data.get("account"),
        )
    except RiotRankError as error:
        return jsonify({"error": str(error)}), 400
    response = jsonify(status)
    response.headers["Cache-Control"] = "no-store"
    return response, 202

@app.route("/history/api/ranks/status")
def history_rank_status():
    response = jsonify(get_rank_job_status())
    response.headers["Cache-Control"] = "no-store"
    return response

@app.route("/gameflow-phase")
def mastery_gameflow_phase():
    payload, status = get_gameflow_phase()
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response, status

@app.route("/champion-select-pool")
def mastery_champion_select_pool():
    payload, status = get_champion_select_pool()
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response, status

@app.route("/champion-select-navigation")
def mastery_champion_select_navigation():
    payload, status = get_champion_select_navigation_state()
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response, status

@app.route("/prefs")
def prefs():
    prefs_type = request.args.get('type', 'lol')

    try:
        if prefs_type == 'tft':
            prefs_data = load_prefs(TFT_PREFS_FILE)
            return jsonify({"prefs": prefs_data})
        elif prefs_type == 'icon':
            prefs_data = load_prefs(LOL_PREFS_FILE)
            return jsonify({
                "prefs": prefs_data,
                "champ_names": CHAMP_NAMES,
                "dd_version": DD_VERSION
            })
        else:
            prefs_data = load_prefs(LOL_PREFS_FILE)
            return jsonify({
                "prefs": prefs_data,
                "champ_names": MASTERY_CHAMP_NAMES or CHAMP_NAMES,
                "champ_images": MASTERY_CHAMP_IMAGES,
                "dd_version": MASTERY_DD_VERSION
            })
    except Exception as e:
        print(f"Erreur route /prefs ({prefs_type}): {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/set_automation", methods=["POST"])
def set_automation():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Corps JSON invalide"}), 400

    game = data.get("game")
    enabled = data.get("enabled")
    if game not in ("lol", "tft") or not isinstance(enabled, bool):
        return jsonify({"error": "game doit être lol ou tft et enabled doit être booléen"}), 400

    file_path = LOL_PREFS_FILE if game == "lol" else TFT_PREFS_FILE
    try:
        prefs_data = load_automation_prefs(file_path)
        prefs_data["automation_enabled"] = enabled
        if not save_prefs(prefs_data, file_path):
            return jsonify({"error": f"Impossible de sauvegarder {file_path}"}), 500
    except (OSError, ValueError) as e:
        print(f"Erreur mise à jour des automatismes ({game}) : {e}")
        return jsonify({"error": f"Impossible de lire ou mettre à jour {file_path}"}), 500
    return jsonify({"game": game, "enabled": enabled})

@app.route("/automation-settings")
def automation_settings():
    try:
        lol_prefs = load_automation_prefs(LOL_PREFS_FILE)
        tft_prefs = load_automation_prefs(TFT_PREFS_FILE)
        return jsonify({
            "lol": lol_prefs.get("automation_enabled", True),
            "tft": tft_prefs.get("automation_enabled", True),
            "aram_base_companion_enabled": tft_prefs.get("aram_companion_id") in (None, 66001),
        })
    except (OSError, ValueError) as e:
        print(f"Erreur lecture des automatismes : {e}")
        return jsonify({"error": "Impossible de lire les préférences d’automatisation."}), 500

@app.route("/set_aram_companion", methods=["POST"])
def set_aram_companion():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("enabled"), bool):
        return jsonify({"error": "enabled doit être booléen"}), 400

    try:
        prefs_data = load_automation_prefs(TFT_PREFS_FILE)
        prefs_data["aram_companion_id"] = 66001 if data["enabled"] else 67001
        if not save_prefs(prefs_data, TFT_PREFS_FILE):
            return jsonify({"error": f"Impossible de sauvegarder {TFT_PREFS_FILE}"}), 500
    except (OSError, ValueError) as e:
        print(f"Erreur mise à jour de la mascotte ARAM : {e}")
        return jsonify({"error": f"Impossible de lire ou mettre à jour {TFT_PREFS_FILE}"}), 500
    return jsonify({"enabled": data["enabled"]})

def load_automation_prefs(file_path):
    if not os.path.exists(file_path):
        return {
            "favorites": {},
            "library": {},
            "automation_enabled": True,
            "summoner_icon": {"default": None, "champion_overrides": {}, "inventory": []},
        }

    with open(file_path, "r", encoding="utf-8") as prefs_file:
        prefs_data = json.load(prefs_file)
    if not isinstance(prefs_data, dict):
        raise ValueError(f"Format de préférences invalide : {file_path}")
    if not isinstance(prefs_data.get("automation_enabled", True), bool):
        raise ValueError(f"État d’automatisation invalide : {file_path}")
    return prefs_data

@app.route("/set_icon_default", methods=["POST"])
def set_icon_default():
    data = request.get_json()
    icon_id = int(data.get("iconId", 0))
    prefs = load_prefs(LOL_PREFS_FILE)
    icon_prefs = prefs.setdefault("summoner_icon", {})
    icon_prefs.setdefault("champion_overrides", {})
    icon_prefs.setdefault("inventory", [])
    icon_prefs["default"] = icon_id
    save_prefs(prefs, LOL_PREFS_FILE)
    return jsonify({"status": "ok"})

@app.route("/set_icon_override", methods=["POST"])
def set_icon_override():
    data = request.get_json()
    champ_id = str(data.get("champId", ""))
    icon_id = int(data.get("iconId", 0))
    prefs = load_prefs(LOL_PREFS_FILE)
    icon_prefs = prefs.setdefault("summoner_icon", {})
    overrides = icon_prefs.setdefault("champion_overrides", {})
    overrides[champ_id] = icon_id
    save_prefs(prefs, LOL_PREFS_FILE)
    return jsonify({"status": "ok"})

@app.route("/set_icon_owned", methods=["POST"])
def set_icon_owned():
    data = request.get_json()
    icon_id = int(data.get("iconId", 0))
    owned = bool(data.get("owned", True))
    prefs = load_prefs(LOL_PREFS_FILE)
    icon_prefs = prefs.setdefault("summoner_icon", {})
    inventory = icon_prefs.setdefault("inventory", [])
    found = False
    for icon in inventory:
        if icon.get("id") == icon_id:
            icon["owned"] = owned
            found = True
            break
    if not found:
        icon_prefs["inventory"].append({
            "id": icon_id,
            "name": f"Icône {icon_id}",
            "owned": owned,
            "image": f"https://ddragon.leagueoflegends.com/cdn/{DD_VERSION}/img/profileicon/{icon_id}.png"
        })
    save_prefs(prefs, LOL_PREFS_FILE)
    return jsonify({"status": "ok"})

@app.route("/set_icon_owned_bulk", methods=["POST"])
def set_icon_owned_bulk():
    data = request.get_json()
    icon_ids = data.get("iconIds", [])
    owned = bool(data.get("owned", True))

    if not isinstance(icon_ids, list):
        return jsonify({"error": "iconIds must be a list"}), 400

    prefs = load_prefs(LOL_PREFS_FILE)
    icon_prefs = prefs.setdefault("summoner_icon", {})
    inventory = icon_prefs.setdefault("inventory", [])

    for raw_id in icon_ids:
        try:
            icon_id = int(raw_id)
        except Exception:
            continue

        found = False
        for icon in inventory:
            if icon.get("id") == icon_id:
                icon["owned"] = owned
                found = True
                break
        if not found:
            inventory.append({
                "id": icon_id,
                "name": f"Icône {icon_id}",
                "owned": owned,
                "image": f"https://ddragon.leagueoflegends.com/cdn/{DD_VERSION}/img/profileicon/{icon_id}.png"
            })

    save_prefs(prefs, LOL_PREFS_FILE)
    return jsonify({"status": "ok"})

@app.route("/remove_icon_override", methods=["POST"])
def remove_icon_override():
    data = request.get_json()
    champ_id = str(data.get("champId", ""))
    prefs = load_prefs(LOL_PREFS_FILE)
    icon_prefs = prefs.setdefault("summoner_icon", {})
    overrides = icon_prefs.setdefault("champion_overrides", {})
    if champ_id in overrides:
        del overrides[champ_id]
        save_prefs(prefs, LOL_PREFS_FILE)
    return jsonify({"status": "ok"})

@app.route("/toggle_favorite", methods=["POST"])
def toggle_favorite():
    data = request.get_json()
    champ_id = str(data["champId"])
    skin_id = int(data["skinId"])
    add = data["add"]

    prefs = load_prefs(LOL_PREFS_FILE)
    favs = prefs.setdefault("favorites", {}).setdefault(champ_id, [])

    if add:
        if skin_id not in favs:
            favs.append(skin_id)
    else:
        if skin_id in favs:
            favs.remove(skin_id)

    save_prefs(prefs, LOL_PREFS_FILE)
    return jsonify({"status": "ok"})

@app.route("/toggle_tft_favorite", methods=["POST"])
def toggle_tft_favorite():
    data = request.get_json()
    category = data["category"]
    item_id = data["itemId"]
    add = data["add"]

    try:
        item_id_int = int(item_id)
    except (ValueError, TypeError):
        return jsonify({"error": "itemId doit être un nombre entier"}), 400

    prefs = load_prefs(TFT_PREFS_FILE)
    favs = prefs.setdefault("favorites", {}).setdefault(category, [])

    if add:
        if item_id_int not in favs:
            favs.append(item_id_int)
    else:
        if item_id_int in favs:
            favs.remove(item_id_int)

    save_prefs(prefs, TFT_PREFS_FILE)
    return jsonify({"status": "ok"})

def run_hud(open_browser=True):
    print("→ HUD démarré → http://127.0.0.1:5000")
    start_history_collector()
    if open_browser:
        browser_timer = Timer(1.0, _open_app_page, args=("http://127.0.0.1:5000",))
        browser_timer.daemon = True
        browser_timer.start()
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)

def _open_app_page(url):
    try:
        opened = webbrowser.open(url, new=2)
    except (OSError, webbrowser.Error) as error:
        print(f"Impossible d'ouvrir le navigateur par défaut : {error}")
        return
    if not opened:
        print(f"Impossible d'ouvrir le navigateur par défaut. Ouvre {url} manuellement.")

if __name__ == "__main__":
    run_hud()