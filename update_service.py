import base64
import copy
import hashlib
import hmac
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile
from datetime import datetime
from pathlib import Path

import requests
from flask import Blueprint, jsonify, request
from markupsafe import Markup, escape

from app_data import get_app_data_directory
from release_info import PRODUCT, VERSION


GITHUB_RELEASES_URL = (
    "https://api.github.com/repos/stiky-ai/LoLMonitor/releases?per_page=100"
)
PRODUCT_TAG_PREFIXES = {
    "LoLMonitor": "v",
    "LoLMastery": "LoLMastery-v",
    "ChampSelectPull": "ChampSelectPull-v",
}
MAX_ARCHIVE_SIZE = 500 * 1024 * 1024
MAX_EXECUTABLE_SIZE = 500 * 1024 * 1024
VERSION_PATTERN = re.compile(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?")
UPDATE_START_TOKEN_ENV = "LOLMONITOR_UPDATE_START_TOKEN"
UPDATE_START_TOKEN_HEADER = "X-LoLMonitor-Update-Token"
UPDATE_STARTUP_TIMEOUT_SECONDS = 90
PRODUCT_UPDATE_PORTS = {
    "LoLMonitor": 5000,
    "LoLMastery": 5001,
    "ChampSelectPull": 5002,
}

_STATUS_LOCK = threading.Lock()
_JOB_LOCK = threading.Lock()
_JOB_ACTIVE = False
_STATUS = {
    "state": "idle",
    "message": "",
    "current_version": VERSION,
    "target_version": None,
}
_LOGGER = logging.getLogger("LoLMonitor.update")

update_blueprint = Blueprint("app_update", __name__)


_UPDATE_WIDGET_TEMPLATE = """
<style>
.app-update-widget{position:fixed;top:14px;right:14px;z-index:1000;display:flex;align-items:center;gap:8px;max-width:min(420px,calc(100vw - 28px));}
.app-update-version{color:#cbd5e1;font:600 .78rem Inter,ui-sans-serif,system-ui,sans-serif;text-shadow:0 1px 3px #020617;white-space:nowrap;}
.app-update-widget button{min-height:38px;padding:0 12px;border:1px solid #334155;border-radius:9px;background:#16263b;color:#e2e8f0;font:700 .85rem Inter,ui-sans-serif,system-ui,sans-serif;cursor:pointer;white-space:nowrap;}
.app-update-widget button:hover{border-color:#4b6584;background:#243a55;}
.app-update-widget button:focus-visible{outline:2px solid #38bdf8;outline-offset:3px;}
.app-update-widget button:disabled{opacity:.6;cursor:wait;}
.app-update-widget [role=status]{max-width:260px;color:#a5f3fc;font:500 .8rem Inter,ui-sans-serif,system-ui,sans-serif;text-shadow:0 1px 3px #020617;}
.app-update-widget [role=status].error{color:#fca5a5;}
@media(max-width:560px){
    .app-update-widget{position:static;width:100%;max-width:100%;flex-wrap:wrap;justify-content:flex-start;gap:6px;margin:0 0 10px;}
    .app-update-version{flex:1 1 100%;}
    .app-update-widget button{min-height:44px;flex:1 1 auto;white-space:normal;}
    .app-update-widget [role=status]{flex:1 1 100%;max-width:100%;overflow-wrap:anywhere;}
}
</style>
<div class="app-update-widget">
    <span class="app-update-version">Version __APP_VERSION__</span>
    <button id="app-update-button" type="button">Vérifier les mises à jour</button>
    <span id="app-update-status" role="status" aria-live="polite"></span>
</div>
<script>
(() => {
    const button = document.getElementById("app-update-button");
    const status = document.getElementById("app-update-status");
    if (!button || !status) return;
    const api = "/api/update";
    const sleep = milliseconds => new Promise(resolve => window.setTimeout(resolve, milliseconds));

    function show(message, isError = false) {
        status.textContent = message;
        status.classList.toggle("error", isError);
    }

    function present(data) {
        if (data.state === "current") {
            show(data.message || `Version ${data.current_version} à jour.`);
            button.disabled = false;
        } else if (data.state === "error") {
            show(data.message || "La mise à jour a échoué.", true);
            button.disabled = false;
        } else if (data.state === "downloading") {
            show(data.message || `Téléchargement de la version ${data.target_version}…`);
            button.disabled = true;
        } else if (data.state === "installing") {
            show(data.message || "Mise à jour prête; fermeture et redémarrage…");
            button.disabled = true;
        } else if (data.state === "checking") {
            show("Vérification de la dernière version…");
            button.disabled = true;
        } else if (data.state === "updated") {
            show(data.message || `Version ${data.target_version} installée.`);
            button.disabled = false;
        }
    }

    async function readStatus() {
        const response = await fetch(`${api}/status`, {cache: "no-store"});
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
        return data;
    }

    button.addEventListener("click", async () => {
        button.disabled = true;
        show("Vérification de la dernière version…");
        try {
            const response = await fetch(`${api}/check`, {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: "{}",
                cache: "no-store"
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
            present(data);
            for (let attempt = 0; attempt < 120; attempt += 1) {
                await sleep(1000);
                const current = await readStatus();
                present(current);
                if (["current", "error", "updated"].includes(current.state)) break;
            }
        } catch (error) {
            show(`Impossible de vérifier la mise à jour : ${error.message}`, true);
            button.disabled = false;
        }
    });

    readStatus().then(present).catch(error => {
        show(`État de mise à jour indisponible : ${error.message}`, true);
    });
})();
</script>
"""


def is_update_supported(product=None):
    product = product or PRODUCT
    return (
        os.name == "nt"
        and getattr(sys, "frozen", False)
        and product in PRODUCT_TAG_PREFIXES
        and product == PRODUCT
        and bool(VERSION)
    )


def render_update_widget(product):
    if not is_update_supported(product):
        return Markup("")
    return Markup(
        _UPDATE_WIDGET_TEMPLATE.replace(
            "__APP_VERSION__",
            str(escape(VERSION)),
        )
    )


def _status_path():
    product = PRODUCT if PRODUCT in PRODUCT_TAG_PREFIXES else "LoLMonitor"
    return get_app_data_directory() / f"{product}_update_status.json"


def _save_status(status):
    path = _status_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    with temporary_path.open("w", encoding="utf-8") as status_file:
        json.dump(status, status_file, ensure_ascii=False)
    os.replace(temporary_path, path)


def _set_status(state, message="", target_version=None, persist=True):
    global _STATUS
    status = {
        "state": state,
        "message": message,
        "current_version": VERSION,
        "target_version": target_version,
    }
    with _STATUS_LOCK:
        _STATUS = status
    if persist:
        _save_status(status)
    return copy.deepcopy(status)


def get_update_status():
    with _STATUS_LOCK:
        if _STATUS["state"] != "idle":
            return copy.deepcopy(_STATUS)

    path = _status_path()
    try:
        with path.open("r", encoding="utf-8-sig") as status_file:
            status = json.load(status_file)
    except FileNotFoundError:
        return copy.deepcopy(_STATUS)
    except (OSError, ValueError) as error:
        _LOGGER.exception("Impossible de lire l'état de mise à jour.")
        return {
            "state": "error",
            "message": f"Impossible de lire l'état de mise à jour : {error}",
            "current_version": VERSION,
            "target_version": None,
        }

    if not isinstance(status, dict) or status.get("state") not in {
        "updated",
        "error",
    }:
        return copy.deepcopy(_STATUS)
    try:
        path.unlink()
    except OSError:
        _LOGGER.exception("Impossible d'effacer l'état de mise à jour affiché.")
    return status


def _release_time(release):
    timestamp = release.get("published_at") or release.get("created_at")
    if not isinstance(timestamp, str):
        return 0
    try:
        return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0


def _latest_product_release(product):
    if product not in PRODUCT_TAG_PREFIXES:
        raise ValueError(f"Produit non pris en charge : {product}")

    response = requests.get(
        GITHUB_RELEASES_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "LoLMonitor-Updater",
        },
        timeout=(5, 20),
    )
    response.raise_for_status()
    releases = response.json()
    if not isinstance(releases, list):
        raise ValueError("La réponse GitHub des releases est invalide.")

    prefix = PRODUCT_TAG_PREFIXES[product]
    product_releases = [
        release
        for release in releases
        if isinstance(release, dict)
        and not release.get("draft")
        and not release.get("prerelease")
        and isinstance(release.get("tag_name"), str)
        and release["tag_name"].startswith(prefix)
    ]
    if not product_releases:
        raise ValueError(f"Aucune release publiée trouvée pour {product}.")

    release = max(product_releases, key=_release_time)
    version = release["tag_name"][len(prefix):]
    if not VERSION_PATTERN.fullmatch(version):
        raise ValueError(
            f"La version de la release {release['tag_name']} n'est pas prise en charge."
        )

    expected_asset = f"{product}-windows-x64.zip"
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise ValueError(f"La release {release['tag_name']} n'a pas d'archive.")
    asset = next(
        (
            candidate
            for candidate in assets
            if isinstance(candidate, dict)
            and candidate.get("name") == expected_asset
        ),
        None,
    )
    if asset is None or not isinstance(asset.get("browser_download_url"), str):
        raise ValueError(
            f"L'archive {expected_asset} est absente de la release {release['tag_name']}."
        )
    if not asset["browser_download_url"].startswith("https://"):
        raise ValueError("L'URL de téléchargement GitHub n'est pas sécurisée.")
    return {
        "tag_name": release["tag_name"],
        "version": version,
        "asset": asset,
    }


def _download_asset(asset, directory):
    expected_size = asset.get("size")
    if isinstance(expected_size, int) and expected_size > MAX_ARCHIVE_SIZE:
        raise ValueError("L'archive de mise à jour dépasse la taille autorisée.")

    response = requests.get(
        asset["browser_download_url"],
        headers={"User-Agent": "LoLMonitor-Updater"},
        stream=True,
        timeout=(10, 60),
    )
    response.raise_for_status()
    directory.mkdir(parents=True, exist_ok=True)
    archive_path = directory / "release.download"
    digest = hashlib.sha256()
    downloaded = 0
    try:
        with archive_path.open("wb") as archive_file:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                downloaded += len(chunk)
                if downloaded > MAX_ARCHIVE_SIZE:
                    raise ValueError("L'archive de mise à jour dépasse la taille autorisée.")
                digest.update(chunk)
                archive_file.write(chunk)
        if isinstance(expected_size, int) and downloaded != expected_size:
            raise ValueError("La taille de l'archive téléchargée ne correspond pas.")
        expected_digest = asset.get("digest")
        if isinstance(expected_digest, str) and expected_digest.startswith("sha256:"):
            if digest.hexdigest().lower() != expected_digest[7:].lower():
                raise ValueError("La vérification SHA-256 de l'archive a échoué.")
        return archive_path
    except (OSError, ValueError, requests.RequestException):
        try:
            archive_path.unlink()
        except OSError:
            _LOGGER.exception("Impossible d'effacer une archive partielle.")
        raise


def _stage_executable(archive_path, product, version, directory):
    expected_name = f"{product}.exe"
    temporary_path = directory / f"{product}-{version}.new.exe"
    staged_path = directory / f"{product}-{version}.exe"
    try:
        with zipfile.ZipFile(archive_path) as archive:
            if archive.testzip() is not None:
                raise ValueError("L'archive de mise à jour est endommagée.")
            executable = next(
                (
                    member
                    for member in archive.infolist()
                    if member.filename == expected_name and not member.is_dir()
                ),
                None,
            )
            if executable is None:
                raise ValueError(f"{expected_name} est absent de l'archive.")
            if executable.file_size <= 0 or executable.file_size > MAX_EXECUTABLE_SIZE:
                raise ValueError("L'exécutable de mise à jour a une taille invalide.")
            with archive.open(executable) as source, temporary_path.open("wb") as target:
                shutil.copyfileobj(source, target, length=1024 * 1024)
        os.replace(temporary_path, staged_path)
        return staged_path
    except (OSError, zipfile.BadZipFile):
        try:
            temporary_path.unlink()
        except OSError:
            _LOGGER.exception("Impossible d'effacer l'exécutable temporaire.")
        raise


def _powershell_literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def _build_update_command(
    parent_pid,
    staged_exe,
    archive_path,
    target_exe,
    product,
    version,
    runtime_parent_pid=None,
):
    powershell = shutil.which("powershell.exe")
    if not powershell:
        raise OSError("Windows PowerShell est introuvable.")
    if product not in PRODUCT_UPDATE_PORTS:
        raise ValueError(f"Produit non pris en charge pour le redémarrage : {product}")

    status_path = _status_path()
    restart_arguments = json.dumps(sys.argv[1:], ensure_ascii=True)
    ready_url = (
        f"http://127.0.0.1:{PRODUCT_UPDATE_PORTS[product]}/api/update/ready"
    )
    script = f"""
$ErrorActionPreference = 'Stop'
$parentId = {int(parent_pid)}
$runtimeParentId = {int(runtime_parent_pid or 0)}
$stagedExe = {_powershell_literal(staged_exe)}
$archivePath = {_powershell_literal(archive_path)}
$targetExe = {_powershell_literal(target_exe)}
$targetProduct = {_powershell_literal(product)}
$statusPath = {_powershell_literal(status_path)}
$targetVersion = {_powershell_literal(version)}
$readyUrl = {_powershell_literal(ready_url)}
$readyHeader = {_powershell_literal(UPDATE_START_TOKEN_HEADER)}
$readyTokenEnvironmentVariable = {_powershell_literal(UPDATE_START_TOKEN_ENV)}
$resetEnvironmentVariable = "PYINSTALLER_RESET_ENVIRONMENT"
$readinessTimeoutSeconds = {UPDATE_STARTUP_TIMEOUT_SECONDS}
$restartArgumentsJson = {_powershell_literal(restart_arguments)}
$backupExe = "$targetExe.update-backup"
$nextExe = "$targetExe.update-next"
$restartArguments = ConvertFrom-Json -InputObject $restartArgumentsJson
$workingDirectory = Split-Path -Parent $targetExe
$newProcess = $null

function Write-UpdateStatus($state, $message) {{
    $result = @{{ state = $state; message = $message; current_version = {_powershell_literal(VERSION)}; target_version = $targetVersion }}
    Set-Content -LiteralPath $statusPath -Value (ConvertTo-Json -InputObject $result -Compress) -Encoding UTF8
}}

function Stop-UpdateProcessTree($process, $startedAtUtc, $executablePath) {{
    $childProcesses = @(Get-CimInstance -ClassName Win32_Process -Filter "ParentProcessId = $($process.Id)" -ErrorAction Stop)
    foreach ($child in $childProcesses) {{
        if ($child.ExecutablePath -ieq $executablePath -and ([DateTime]$child.CreationDate).ToUniversalTime() -ge $startedAtUtc.AddSeconds(-2)) {{
            $childId = [int]$child.ProcessId
            if (Get-Process -Id $childId -ErrorAction SilentlyContinue) {{
                Stop-Process -Id $childId -Force -ErrorAction Stop
            }}
        }}
    }}
    if (-not $process.HasExited) {{
        $process.Kill()
    }}
    if (-not $process.WaitForExit(10000)) {{
        throw "Le nouveau processus ne s'est pas arrêté pour permettre le retour arrière."
    }}
}}

try {{
    $parentProcess = Get-Process -Id $parentId -ErrorAction SilentlyContinue
    if ($null -ne $parentProcess -and -not $parentProcess.WaitForExit(180000)) {{
        throw "L'application n'a pas terminé son arrêt dans le délai imparti."
    }}
    if ($runtimeParentId -gt 0 -and $runtimeParentId -ne $parentId) {{
        $runtimeParentProcess = Get-Process -Id $runtimeParentId -ErrorAction SilentlyContinue
        if ($null -ne $runtimeParentProcess) {{
            $runtimeParentInfo = Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $runtimeParentId" -ErrorAction Stop
            if ($null -eq $runtimeParentInfo -or -not $runtimeParentInfo.ExecutablePath) {{
                throw "Impossible de vérifier le processus de nettoyage de l'application."
            }}
            if ($runtimeParentInfo.ExecutablePath -ieq $targetExe -and -not $runtimeParentProcess.WaitForExit(180000)) {{
                throw "Le chargeur de l'application n'a pas terminé son nettoyage dans le délai imparti."
            }}
        }}
    }}
    Copy-Item -LiteralPath $stagedExe -Destination $nextExe -Force
    if (Test-Path -LiteralPath $backupExe) {{
        Remove-Item -LiteralPath $backupExe -Force
    }}
    Move-Item -LiteralPath $targetExe -Destination $backupExe -Force
    try {{
        Move-Item -LiteralPath $nextExe -Destination $targetExe -Force
    }} catch {{
        Move-Item -LiteralPath $backupExe -Destination $targetExe -Force
        throw
    }}
    $previousUpdateToken = [Environment]::GetEnvironmentVariable($readyTokenEnvironmentVariable, "Process")
    $previousResetEnvironment = [Environment]::GetEnvironmentVariable($resetEnvironmentVariable, "Process")
    $updateToken = [Guid]::NewGuid().ToString("N")
    $launchStartedAtUtc = [DateTime]::UtcNow
    [Environment]::SetEnvironmentVariable($readyTokenEnvironmentVariable, $updateToken, "Process")
    [Environment]::SetEnvironmentVariable($resetEnvironmentVariable, "1", "Process")
    try {{
        if ($null -eq $restartArguments -or $restartArguments.Count -eq 0) {{
            $newProcess = Start-Process -FilePath $targetExe -WorkingDirectory $workingDirectory -PassThru
        }} else {{
            $newProcess = Start-Process -FilePath $targetExe -WorkingDirectory $workingDirectory -ArgumentList $restartArguments -PassThru
        }}
    }} finally {{
        [Environment]::SetEnvironmentVariable($readyTokenEnvironmentVariable, $previousUpdateToken, "Process")
        [Environment]::SetEnvironmentVariable($resetEnvironmentVariable, $previousResetEnvironment, "Process")
    }}

    $ready = $false
    $lastReadinessError = "Le service local n'a pas encore répondu."
    $readinessDeadline = [DateTime]::UtcNow.AddSeconds($readinessTimeoutSeconds)
    while ([DateTime]::UtcNow -lt $readinessDeadline) {{
        if ($newProcess.HasExited) {{
            throw "La nouvelle version s'est arrêtée avant d'être prête (code $($newProcess.ExitCode))."
        }}

        $webResponse = $null
        $responseReader = $null
        try {{
            $webRequest = [System.Net.WebRequest]::Create($readyUrl)
            $webRequest.Method = "GET"
            $webRequest.Timeout = 2000
            $webRequest.Proxy = $null
            $webRequest.Headers.Add($readyHeader, $updateToken)
            $webResponse = $webRequest.GetResponse()
            $responseReader = New-Object System.IO.StreamReader($webResponse.GetResponseStream())
            $readiness = ConvertFrom-Json -InputObject $responseReader.ReadToEnd()
            if ($readiness.ready -eq $true -and $readiness.product -ceq $targetProduct -and $readiness.version -ceq $targetVersion) {{
                $ready = $true
                break
            }}
            $lastReadinessError = "Le service local a répondu avec un produit ou une version inattendus."
        }} catch [System.Net.WebException] {{
            $lastReadinessError = $_.Exception.Message
        }} finally {{
            if ($null -ne $responseReader) {{
                $responseReader.Dispose()
            }}
            if ($null -ne $webResponse) {{
                $webResponse.Dispose()
            }}
        }}
        Start-Sleep -Seconds 1
    }}
    if (-not $ready) {{
        throw "La nouvelle version n'a pas confirmé son démarrage après $readinessTimeoutSeconds secondes. Dernière erreur : $lastReadinessError"
    }}

    Write-UpdateStatus 'updated' "Version $targetVersion installée."
    Remove-Item -LiteralPath $backupExe -Force
}} catch {{
    $errorMessage = $_.Exception.Message
    try {{
        if ($null -ne $newProcess) {{
            Stop-UpdateProcessTree $newProcess $launchStartedAtUtc $targetExe
        }}
        if (Test-Path -LiteralPath $backupExe) {{
            if (Test-Path -LiteralPath $targetExe) {{
                Remove-Item -LiteralPath $targetExe -Force
            }}
            Move-Item -LiteralPath $backupExe -Destination $targetExe -Force
        }}

        $restartError = $null
        if (-not (Get-Process -Id $parentId -ErrorAction SilentlyContinue) -and (Test-Path -LiteralPath $targetExe)) {{
            try {{
                if ($null -eq $restartArguments -or $restartArguments.Count -eq 0) {{
                    Start-Process -FilePath $targetExe -WorkingDirectory $workingDirectory
                }} else {{
                    Start-Process -FilePath $targetExe -WorkingDirectory $workingDirectory -ArgumentList $restartArguments
                }}
            }} catch {{
                $restartError = $_.Exception.Message
            }}
        }}
        if ($null -ne $restartError) {{
            Write-UpdateStatus 'error' "La mise à jour a échoué : $errorMessage. L'ancienne version a été restaurée, mais son redémarrage a échoué : $restartError"
        }} else {{
            Write-UpdateStatus 'error' "La mise à jour a échoué : $errorMessage. L'ancienne version a été restaurée."
        }}
    }} catch {{
        $rollbackError = $_.Exception.Message
        Write-UpdateStatus 'error' "La mise à jour a échoué : $errorMessage. Le retour arrière a aussi échoué : $rollbackError"
    }}
}} finally {{
    Remove-Item -LiteralPath $nextExe -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $stagedExe -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $archivePath -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath (Split-Path -Parent $archivePath) -Recurse -Force -ErrorAction SilentlyContinue
}}
"""
    encoded_script = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    return [
        powershell,
        "-NoProfile",
        "-NonInteractive",
        "-WindowStyle",
        "Hidden",
        "-EncodedCommand",
        encoded_script,
    ]


def _exit_after_update():
    os._exit(0)


def _run_update_job():
    global _JOB_ACTIVE
    shutdown_scheduled = False
    archive_path = None
    staged_exe = None
    try:
        _set_status("checking", "Vérification de la dernière release…")
        release = _latest_product_release(PRODUCT)
        version = release["version"]
        if version == VERSION:
            _set_status(
                "current",
                f"Vous utilisez déjà la dernière version ({VERSION}).",
            )
            return

        _set_status(
            "downloading",
            f"Téléchargement de la version {version}…",
            target_version=version,
        )
        update_root = get_app_data_directory() / "updates"
        update_root.mkdir(parents=True, exist_ok=True)
        update_directory = Path(
            tempfile.mkdtemp(prefix=f"{PRODUCT}-", dir=update_root)
        )
        archive_path = _download_asset(release["asset"], update_directory)
        staged_exe = _stage_executable(
            archive_path,
            PRODUCT,
            version,
            update_directory,
        )

        _set_status(
            "installing",
            f"Version {version} téléchargée; fermeture et redémarrage…",
            target_version=version,
        )
        command = _build_update_command(
            os.getpid(),
            staged_exe,
            archive_path,
            sys.executable,
            PRODUCT,
            version,
            runtime_parent_pid=os.getppid(),
        )
        subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        timer = threading.Timer(2.0, _exit_after_update)
        timer.daemon = True
        timer.start()
        shutdown_scheduled = True
    except (
        OSError,
        ValueError,
        requests.RequestException,
        zipfile.BadZipFile,
        subprocess.SubprocessError,
    ) as error:
        _LOGGER.exception("La mise à jour de %s a échoué.", PRODUCT)
        for temporary_path in (archive_path, staged_exe):
            if temporary_path is not None:
                try:
                    temporary_path.unlink()
                except FileNotFoundError:
                    pass
                except OSError:
                    _LOGGER.exception("Impossible d'effacer un fichier temporaire.")
        try:
            _set_status(
                "error",
                f"La mise à jour a échoué : {error}",
                target_version=_STATUS.get("target_version"),
            )
        except OSError:
            _LOGGER.exception("Impossible d'enregistrer l'erreur de mise à jour.")
    finally:
        if not shutdown_scheduled:
            with _JOB_LOCK:
                _JOB_ACTIVE = False


def start_update_check():
    global _JOB_ACTIVE
    if not is_update_supported():
        raise ValueError("La mise à jour intégrée est réservée aux releases Windows.")
    with _JOB_LOCK:
        if _JOB_ACTIVE:
            return False
        _JOB_ACTIVE = True
    try:
        _set_status("checking", "Vérification de la dernière release…")
        worker = threading.Thread(target=_run_update_job, daemon=True)
        worker.start()
    except (OSError, RuntimeError) as error:
        with _JOB_LOCK:
            _JOB_ACTIVE = False
        _set_status(
            "error",
            f"Impossible de démarrer la vérification : {error}",
            persist=False,
        )
        raise
    return True


@update_blueprint.get("/api/update/status")
def update_status_route():
    status = get_update_status()
    status["supported"] = is_update_supported()
    return jsonify(status)


@update_blueprint.get("/api/update/ready")
def update_ready_route():
    expected_token = os.environ.get(UPDATE_START_TOKEN_ENV, "")
    supplied_token = request.headers.get(UPDATE_START_TOKEN_HEADER, "")
    if not expected_token or not supplied_token or not hmac.compare_digest(
        expected_token,
        supplied_token,
    ):
        return jsonify({"ready": False}), 403
    return jsonify({
        "ready": True,
        "product": PRODUCT,
        "version": VERSION,
    })


@update_blueprint.post("/api/update/check")
def update_check_route():
    if not request.is_json:
        return jsonify({"error": "La requête de mise à jour doit être au format JSON."}), 400
    origin = request.headers.get("Origin")
    if origin and origin.rstrip("/") != request.host_url.rstrip("/"):
        return jsonify({"error": "La requête de mise à jour ne provient pas de l'application locale."}), 403
    try:
        started = start_update_check()
    except (OSError, ValueError) as error:
        return jsonify({"error": str(error)}), 400
    if not started:
        return jsonify(get_update_status()), 202
    return jsonify(get_update_status()), 202
