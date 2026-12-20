import os
import shutil
import sys
from pathlib import Path


APP_NAME = "LoLMonitor"


def get_app_data_directory():
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        local_app_data = os.path.join(
            os.path.expanduser("~"),
            "AppData",
            "Local",
        )
    return Path(local_app_data) / APP_NAME


def _copy_file_if_missing(source, destination):
    try:
        destination_file = destination.open("xb")
    except FileExistsError:
        return False

    try:
        with destination_file:
            with source.open("rb") as source_file:
                shutil.copyfileobj(source_file, destination_file)
    except BaseException:
        try:
            destination.unlink()
        except OSError:
            pass
        raise
    return True


def get_preference_file(filename):
    if not getattr(sys, "frozen", False):
        return filename

    data_directory = get_app_data_directory()
    data_directory.mkdir(parents=True, exist_ok=True)
    destination = data_directory / filename
    if destination.exists():
        return str(destination)

    legacy_directories = (
        Path.cwd(),
        Path(sys.executable).resolve().parent,
    )
    for directory in legacy_directories:
        source = directory / filename
        if source.resolve() == destination.resolve() or not source.is_file():
            continue
        if _copy_file_if_missing(source, destination):
            break

    return str(destination)
