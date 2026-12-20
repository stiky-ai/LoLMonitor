import base64
import hashlib
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from flask import Flask

import update_service


class FakeResponse:
    def __init__(self, payload=None, content=b""):
        self.payload = payload
        self.content = content

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload

    def iter_content(self, chunk_size):
        if chunk_size <= 0:
            raise ValueError("chunk size must be positive")
        yield self.content


class UpdateServiceTests(unittest.TestCase):
    def setUp(self):
        self.original_product = update_service.PRODUCT
        self.original_version = update_service.VERSION
        self.original_status = update_service._STATUS
        self.original_job_active = update_service._JOB_ACTIVE
        update_service.PRODUCT = "LoLMastery"
        update_service.VERSION = "1.0.0"
        update_service._STATUS = {
            "state": "idle",
            "message": "",
            "current_version": "1.0.0",
            "target_version": None,
        }
        update_service._JOB_ACTIVE = False
        self.status_writer = patch.object(update_service, "_save_status")
        self.status_writer.start()
        self.addCleanup(self.status_writer.stop)

    def tearDown(self):
        update_service.PRODUCT = self.original_product
        update_service.VERSION = self.original_version
        update_service._STATUS = self.original_status
        update_service._JOB_ACTIVE = self.original_job_active

    def test_latest_release_is_selected_for_the_current_product(self):
        releases = [
            {
                "tag_name": "v9.0.0",
                "published_at": "2026-12-19T10:00:00Z",
                "assets": [],
            },
            {
                "tag_name": "LoLMastery-v1.2.0",
                "published_at": "2026-12-18T10:00:00Z",
                "assets": [{
                    "name": "LoLMastery-windows-x64.zip",
                    "browser_download_url": "https://github.com/download/mastery-1.2.0.zip",
                }],
            },
            {
                "tag_name": "LoLMastery-v2.0.0",
                "published_at": "2026-12-19T12:00:00Z",
                "assets": [{
                    "name": "LoLMastery-windows-x64.zip",
                    "browser_download_url": "https://github.com/download/mastery-2.0.0.zip",
                }],
            },
            {
                "tag_name": "LoLMastery-v3.0.0",
                "published_at": "2026-12-20T12:00:00Z",
                "prerelease": True,
                "assets": [],
            },
        ]
        with patch.object(
            update_service.requests,
            "get",
            return_value=FakeResponse(payload=releases),
        ):
            release = update_service._latest_product_release("LoLMastery")

        self.assertEqual(release["tag_name"], "LoLMastery-v2.0.0")
        self.assertEqual(release["version"], "2.0.0")

    def test_latest_release_requires_the_expected_product_archive(self):
        releases = [{
            "tag_name": "ChampSelectPull-v2.0.0",
            "published_at": "2026-12-19T12:00:00Z",
            "assets": [],
        }]
        with patch.object(
            update_service.requests,
            "get",
            return_value=FakeResponse(payload=releases),
        ):
            with self.assertRaisesRegex(ValueError, "ChampSelectPull-windows-x64.zip"):
                update_service._latest_product_release("ChampSelectPull")

    def test_download_checks_size_and_sha256_before_storing_archive(self):
        payload = b"trusted release archive"
        asset = {
            "browser_download_url": "https://github.com/download/release.zip",
            "size": len(payload),
            "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
        }
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.object(
                update_service.requests,
                "get",
                return_value=FakeResponse(content=payload),
            ):
                archive_path = update_service._download_asset(
                    asset,
                    Path(temporary_directory),
                )
            self.assertEqual(archive_path.read_bytes(), payload)

    def test_download_rejects_a_mismatched_sha256(self):
        payload = b"changed archive"
        asset = {
            "browser_download_url": "https://github.com/download/release.zip",
            "size": len(payload),
            "digest": "sha256:" + ("0" * 64),
        }
        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.object(
                update_service.requests,
                "get",
                return_value=FakeResponse(content=payload),
            ):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    update_service._download_asset(
                        asset,
                        Path(temporary_directory),
                    )

    def test_stages_only_the_expected_executable_from_release_archive(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            archive_path = directory / "release.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("LoLMastery.exe", b"new executable")
                archive.writestr("README.md", "release notes")

            staged_path = update_service._stage_executable(
                archive_path,
                "LoLMastery",
                "2.0.0",
                directory,
            )

            self.assertEqual(staged_path.read_bytes(), b"new executable")

    def test_staging_rejects_archive_without_product_executable(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            archive_path = directory / "release.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("OtherProduct.exe", b"not this app")

            with self.assertRaisesRegex(ValueError, "LoLMastery.exe"):
                update_service._stage_executable(
                    archive_path,
                    "LoLMastery",
                    "2.0.0",
                    directory,
                )

    def test_update_job_reports_when_already_on_latest_release(self):
        with patch.object(
            update_service,
            "_latest_product_release",
            return_value={"version": "1.0.0", "tag_name": "LoLMastery-v1.0.0"},
        ):
            update_service._run_update_job()

        self.assertEqual(update_service._STATUS["state"], "current")
        self.assertIn("dernière version", update_service._STATUS["message"])

    def test_update_job_downloads_and_launches_deferred_install(self):
        timer = patch.object(update_service.threading, "Timer")
        timer_factory = timer.start()
        self.addCleanup(timer.stop)
        with patch.object(
            update_service,
            "_latest_product_release",
            return_value={
                "version": "2.0.0",
                "tag_name": "LoLMastery-v2.0.0",
                "asset": {"name": "LoLMastery-windows-x64.zip"},
            },
        ), patch.object(
            update_service,
            "_download_asset",
            return_value=Path("release.download"),
        ), patch.object(
            update_service,
            "_stage_executable",
            return_value=Path("LoLMastery-2.0.0.exe"),
        ), patch.object(
            update_service,
            "_build_update_command",
            return_value=["powershell.exe"],
        ), patch.object(update_service.subprocess, "Popen") as process:
            update_service._run_update_job()

        process.assert_called_once()
        timer_factory.assert_called_once()
        self.assertEqual(update_service._STATUS["state"], "installing")

    def test_generated_helper_waits_on_process_handle_without_pid_race(self):
        with patch.object(update_service.shutil, "which", return_value="powershell.exe"):
            command = update_service._build_update_command(
                123,
                Path(r"C:\temp\LoLMonitor-1.0.8.exe"),
                Path(r"C:\temp\release.download"),
                Path(r"C:\app\LoLMonitor.exe"),
                "LoLMastery",
                "1.0.8",
                runtime_parent_pid=456,
            )
        script = base64.b64decode(command[-1]).decode("utf-16le")

        self.assertIn("$parentProcess = Get-Process -Id $parentId", script)
        self.assertIn("$parentProcess.WaitForExit(180000)", script)
        self.assertIn("$runtimeParentId = 456", script)
        self.assertIn("$runtimeParentInfo.ExecutablePath -ieq $targetExe", script)
        self.assertIn("$runtimeParentProcess.WaitForExit(180000)", script)
        self.assertNotIn("Wait-Process -Id $parentId", script)
        self.assertIn("http://127.0.0.1:5001/api/update/ready", script)
        self.assertIn("$readyHeader = 'X-LoLMonitor-Update-Token'", script)
        self.assertIn(
            '$resetEnvironmentVariable = "PYINSTALLER_RESET_ENVIRONMENT"',
            script,
        )
        self.assertIn(
            '[Environment]::SetEnvironmentVariable($resetEnvironmentVariable, "1", "Process")',
            script,
        )
        self.assertIn(
            "$readiness.version -ceq $targetVersion",
            script,
        )
        self.assertIn("$webRequest.Proxy = $null", script)
        self.assertLess(
            script.index("$ready = $true"),
            script.index("Write-UpdateStatus 'updated'"),
        )
        self.assertIn("$process.Kill()", script)
        self.assertIn(
            "Move-Item -LiteralPath $backupExe -Destination $targetExe -Force",
            script,
        )

    def test_generated_helper_checks_the_correct_port_for_each_supported_product(self):
        expected_ports = {
            "LoLMonitor": 5000,
            "LoLMastery": 5001,
            "ChampSelectPull": 5002,
        }
        with patch.object(update_service.shutil, "which", return_value="powershell.exe"):
            for product, port in expected_ports.items():
                command = update_service._build_update_command(
                    123,
                    Path(r"C:\temp\product-new.exe"),
                    Path(r"C:\temp\release.download"),
                    Path(r"C:\app\product.exe"),
                    product,
                    "2.0.0",
                )
                script = base64.b64decode(command[-1]).decode("utf-16le")

                self.assertIn(f"$targetProduct = '{product}'", script)
                self.assertIn(
                    f"http://127.0.0.1:{port}/api/update/ready",
                    script,
                )

    def test_update_ready_route_requires_the_launch_token(self):
        app = Flask(__name__)
        app.register_blueprint(update_service.update_blueprint)
        client = app.test_client()

        with patch.dict(
            os.environ,
            {update_service.UPDATE_START_TOKEN_ENV: "expected-token"},
        ):
            missing_token = client.get("/api/update/ready")
            incorrect_token = client.get(
                "/api/update/ready",
                headers={update_service.UPDATE_START_TOKEN_HEADER: "wrong-token"},
            )
            ready = client.get(
                "/api/update/ready",
                headers={
                    update_service.UPDATE_START_TOKEN_HEADER: "expected-token",
                },
            )

        self.assertEqual(missing_token.status_code, 403)
        self.assertEqual(incorrect_token.status_code, 403)
        self.assertEqual(
            ready.get_json(),
            {"ready": True, "product": "LoLMastery", "version": "1.0.0"},
        )

    @unittest.skipUnless(
        os.name == "nt" and shutil.which("powershell.exe"),
        "Windows PowerShell is required for the updater rollback integration test.",
    )
    def test_generated_helper_restores_and_relaunches_old_executable_on_timeout(self):
        powershell = shutil.which("powershell.exe")
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            app_directory = root / "app"
            update_directory = root / "updates"
            app_directory.mkdir()
            update_directory.mkdir()
            target_exe = app_directory / "LoLMastery.exe"
            staged_exe = update_directory / "LoLMastery-2.0.0.exe"
            shutil.copy2(powershell, target_exe)
            shutil.copy2(powershell, staged_exe)
            original_executable = target_exe.read_bytes()
            status_path = root / "LoLMastery_update_status.json"
            relaunch_marker = root / "previous-version-relaunched.txt"
            missing_reset_marker = root / "missing-pyinstaller-reset.txt"
            child_script = (
                "if ([string]::IsNullOrEmpty($env:"
                + update_service.UPDATE_START_TOKEN_ENV
                + ")) { Set-Content -LiteralPath '"
                + str(relaunch_marker).replace("'", "''")
                + "' -Value 'restored' } else { "
                + "if ($env:PYINSTALLER_RESET_ENVIRONMENT -ne '1') { "
                + "Set-Content -LiteralPath '"
                + str(missing_reset_marker).replace("'", "''")
                + "' -Value 'missing' }; Start-Sleep -Seconds 30 }"
            )
            encoded_child_script = base64.b64encode(
                child_script.encode("utf-16le")
            ).decode("ascii")
            restart_arguments = [
                "-NoProfile",
                "-NonInteractive",
                "-EncodedCommand",
                encoded_child_script,
            ]

            with (
                patch.object(
                    update_service.shutil,
                    "which",
                    return_value=powershell,
                ),
                patch.object(
                    update_service,
                    "_status_path",
                    return_value=status_path,
                ),
                patch.object(
                    update_service,
                    "UPDATE_STARTUP_TIMEOUT_SECONDS",
                    1,
                ),
                patch.object(
                    update_service.sys,
                    "argv",
                    ["LoLMastery.exe", *restart_arguments],
                ),
                patch.dict(
                    os.environ,
                    {update_service.UPDATE_START_TOKEN_ENV: ""},
                ),
            ):
                command = update_service._build_update_command(
                    2147483647,
                    staged_exe,
                    update_directory / "release.download",
                    target_exe,
                    "LoLMastery",
                    "2.0.0",
                )
                result = subprocess.run(
                    command,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

            self.assertEqual(result.returncode, 0, result.stderr)
            deadline = time.monotonic() + 5
            while not relaunch_marker.exists() and time.monotonic() < deadline:
                time.sleep(0.1)

            self.assertTrue(relaunch_marker.exists())
            self.assertFalse(missing_reset_marker.exists())
            self.assertEqual(target_exe.read_bytes(), original_executable)
            self.assertFalse(
                target_exe.with_name(target_exe.name + ".update-backup").exists()
            )
            status = json.loads(status_path.read_text(encoding="utf-8-sig"))
            self.assertEqual(status["state"], "error")
            self.assertIn("ancienne version a été restaurée", status["message"])

    @unittest.skipUnless(
        os.name == "nt" and shutil.which("powershell.exe"),
        "Windows PowerShell is required for the updater readiness integration test.",
    )
    def test_generated_helper_keeps_new_executable_only_after_readiness(self):
        powershell = shutil.which("powershell.exe")
        with socket.socket() as port_reservation:
            port_reservation.bind(("127.0.0.1", 0))
            ready_port = port_reservation.getsockname()[1]

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            app_directory = root / "app"
            update_directory = root / "updates"
            app_directory.mkdir()
            update_directory.mkdir()
            target_exe = app_directory / "LoLMastery.exe"
            staged_exe = update_directory / "LoLMastery-2.0.0.exe"
            shutil.copy2(powershell, target_exe)
            shutil.copy2(powershell, staged_exe)
            status_path = root / "LoLMastery_update_status.json"
            process_id_path = root / "ready-process-id.txt"

            def stop_ready_process():
                if not process_id_path.exists():
                    return
                process_id = int(process_id_path.read_text(encoding="utf-8"))
                stop_script = (
                    f"$process = Get-Process -Id {process_id} "
                    "-ErrorAction SilentlyContinue; "
                    f"if ($null -ne $process) {{ "
                    f"Stop-Process -Id {process_id} -Force; "
                    "$process.WaitForExit(5000) | Out-Null }"
                )
                subprocess.run(
                    [
                        powershell,
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        stop_script,
                    ],
                    check=False,
                    capture_output=True,
                    timeout=10,
                )

            self.addCleanup(stop_ready_process)
            child_script = """
$listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, PORT)
$listener.Start()
Set-Content -LiteralPath 'PID_PATH' -Value $PID
$client = $listener.AcceptTcpClient()
$stream = $client.GetStream()
$reader = New-Object System.IO.StreamReader($stream)
$null = $reader.ReadLine()
while ($true) {
    $headerLine = $reader.ReadLine()
    if ([string]::IsNullOrEmpty($headerLine)) { break }
}
$body = '{"ready":true,"product":"LoLMastery","version":"2.0.0"}'
$bodyBytes = [System.Text.Encoding]::UTF8.GetBytes($body)
$header = "HTTP/1.1 200 OK`r`nContent-Type: application/json`r`nContent-Length: $($bodyBytes.Length)`r`nConnection: close`r`n`r`n"
$headerBytes = [System.Text.Encoding]::ASCII.GetBytes($header)
$stream.Write($headerBytes, 0, $headerBytes.Length)
$stream.Write($bodyBytes, 0, $bodyBytes.Length)
$stream.Flush()
$client.Close()
$listener.Stop()
Start-Sleep -Seconds 30
""".replace("PORT", str(ready_port)).replace(
                "PID_PATH",
                str(process_id_path).replace("'", "''"),
            )
            encoded_child_script = base64.b64encode(
                child_script.encode("utf-16le")
            ).decode("ascii")
            restart_arguments = [
                "-NoProfile",
                "-NonInteractive",
                "-EncodedCommand",
                encoded_child_script,
            ]

            with (
                patch.object(
                    update_service.shutil,
                    "which",
                    return_value=powershell,
                ),
                patch.object(
                    update_service,
                    "_status_path",
                    return_value=status_path,
                ),
                patch.object(
                    update_service,
                    "UPDATE_STARTUP_TIMEOUT_SECONDS",
                    10,
                ),
                patch.dict(
                    update_service.PRODUCT_UPDATE_PORTS,
                    {"LoLMastery": ready_port},
                ),
                patch.object(
                    update_service.sys,
                    "argv",
                    ["LoLMastery.exe", *restart_arguments],
                ),
                patch.dict(
                    os.environ,
                    {update_service.UPDATE_START_TOKEN_ENV: ""},
                ),
            ):
                command = update_service._build_update_command(
                    2147483647,
                    staged_exe,
                    update_directory / "release.download",
                    target_exe,
                    "LoLMastery",
                    "2.0.0",
                )
                result = subprocess.run(
                    command,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

            self.assertEqual(result.returncode, 0, result.stderr)
            status = json.loads(status_path.read_text(encoding="utf-8-sig"))
            self.assertEqual(status["state"], "updated")
            self.assertFalse(
                target_exe.with_name(target_exe.name + ".update-backup").exists()
            )
            self.assertTrue(target_exe.exists())
            stop_ready_process()

    def test_update_check_route_rejects_source_mode(self):
        app = Flask(__name__)
        app.register_blueprint(update_service.update_blueprint)
        with patch.object(update_service, "is_update_supported", return_value=False):
            response = app.test_client().post(
                "/api/update/check",
                json={},
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("réservée aux releases Windows", response.get_json()["error"])

    def test_update_widget_is_only_rendered_for_supported_release_builds(self):
        with patch.object(update_service, "is_update_supported", return_value=False):
            self.assertEqual(str(update_service.render_update_widget("LoLMastery")), "")

        with patch.object(update_service, "is_update_supported", return_value=True):
            for product in ("LoLMonitor", "LoLMastery", "ChampSelectPull"):
                with self.subTest(product=product):
                    widget = str(update_service.render_update_widget(product))
                    self.assertIn("Vérifier les mises à jour", widget)
                    self.assertIn("Version 1.0.0", widget)
                    self.assertLess(
                        widget.index("Version 1.0.0"),
                        widget.index('id="app-update-button"'),
                    )
                    self.assertIn('const api = "/api/update";', widget)


if __name__ == "__main__":
    unittest.main()
