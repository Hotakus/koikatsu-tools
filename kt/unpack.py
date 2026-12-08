"""Unpack zipmod, zip, rar, 7z and BetterRepack .pack archives."""

import os
import shutil
import subprocess
import zipfile

ZIP_LIKE = (".zip", ".zipmod", ".pack")


def detect(path):
    lowered = path.lower()
    if lowered.endswith(ZIP_LIKE):
        return "zip"
    if lowered.endswith(".rar"):
        return "rar"
    if lowered.endswith(".7z"):
        return "7z"
    return "unknown"


def _tar_extract(path, dest_dir):
    """Windows 10+ ships bsdtar, which reads rar and 7z archives."""
    tar = shutil.which("tar")
    if not tar:
        raise RuntimeError("tar not found; install 7-Zip or WinRAR")
    os.makedirs(dest_dir, exist_ok=True)
    result = subprocess.run(
        [tar, "-xf", path, "-C", dest_dir],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError("tar failed: %s" % (result.stderr.strip() or result.stdout.strip()))


def unpack(path, dest_dir):
    """Extract ``path`` into ``dest_dir`` and return the created file names."""
    kind = detect(path)
    os.makedirs(dest_dir, exist_ok=True)
    if kind == "zip":
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            archive.extractall(dest_dir)
            return names
    if kind in ("rar", "7z"):
        _tar_extract(path, dest_dir)
        return sorted(os.listdir(dest_dir))
    raise RuntimeError("unsupported archive type: %s" % path)
