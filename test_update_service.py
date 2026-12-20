import base64
import hashlib
import tempfile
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
                "1.0.8",
            )
        script = base64.b64decode(command[-1]).decode("utf-16le")

        self.assertIn("$parentProcess = Get-Process -Id $parentId", script)
        self.assertIn("$parentProcess.WaitForExit(180000)", script)
        self.assertNotIn("Wait-Process -Id $parentId", script)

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
            widget = str(update_service.render_update_widget("LoLMastery"))

        self.assertIn("Vérifier les mises à jour", widget)
        self.assertIn('const api = "/api/update";', widget)


if __name__ == "__main__":
    unittest.main()
