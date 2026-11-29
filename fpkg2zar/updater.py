"""GitHub Releases lookup and SHA-256 checked portable updates."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request

OWNER = "snuffy420"
REPO = "fpkg2zar"
API = f"https://api.github.com/repos/{OWNER}/{REPO}/releases/latest"
USER_AGENT = "fPKG2Zar-update-checker"
MAX_UPDATE_BYTES = 1024 * 1024 * 1024


def _get(url: str, limit: int = MAX_UPDATE_BYTES) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=20) as response:
        final = urllib.parse.urlparse(response.geturl())
        if final.scheme != "https" or final.hostname not in {"api.github.com", "github.com", "objects.githubusercontent.com"}:
            raise ValueError("The download redirected to an unexpected host.")
        length = response.headers.get("Content-Length")
        if length and int(length) > limit:
            raise ValueError("The requested update is larger than the allowed size.")
        data = bytearray()
        while True:
            block = response.read(1024 * 1024)
            if not block:
                break
            data.extend(block)
            if len(data) > limit:
                raise ValueError("The response exceeded the allowed size.")
        return bytes(data)


def version_tuple(value: str) -> tuple[int, ...]:
    match = re.search(r"\d+(?:\.\d+)+", str(value))
    if not match:
        raise ValueError(f"Unrecognized release version: {value}")
    return tuple(int(n) for n in match.group(0).split("."))


def latest_release(current_version: str) -> dict | None:
    data = json.loads(_get(API, 4 * 1024 * 1024).decode("utf-8"))
    if data.get("draft") or data.get("prerelease"):
        return None
    tag = str(data.get("tag_name", ""))
    if version_tuple(tag) <= version_tuple(current_version):
        return None
    assets = data.get("assets", [])
    exe = next((a for a in assets if re.fullmatch(r"fPKG2Zar-.+-windows\.exe", a.get("name", ""), re.I)), None)
    if not exe:
        raise ValueError("A newer release exists, but it has no Windows portable executable asset.")
    expected = ""
    digest = exe.get("digest") or ""
    if isinstance(digest, str) and digest.lower().startswith("sha256:"):
        expected = digest.split(":", 1)[1].strip().lower()
    checksum_asset = next((a for a in assets if a.get("name", "").lower() == (exe["name"] + ".sha256").lower()), None)
    if not expected and not checksum_asset:
        raise ValueError("The release does not publish a SHA-256 checksum; refusing to offer an unverified update.")
    return {
        "tag": tag,
        "name": data.get("name") or tag,
        "body": data.get("body") or "No release notes were provided.",
        "html_url": data.get("html_url", f"https://github.com/{OWNER}/{REPO}/releases/latest"),
        "asset": exe,
        "expected_sha256": expected,
        "checksum_asset": checksum_asset,
    }


def _checksum_from_asset(asset: dict, filename: str) -> str:
    raw = _get(asset["browser_download_url"], 64 * 1024).decode("ascii", "replace")
    for line in raw.splitlines():
        match = re.match(r"\s*([0-9a-fA-F]{64})\s+\*?(.+?)\s*$", line)
        if match and match.group(2).strip() == filename:
            return match.group(1).lower()
    raise ValueError("The release checksum file does not contain a SHA-256 entry for its executable.")


def download_verified(release: dict) -> tuple[str, str]:
    asset = release["asset"]
    url = asset.get("browser_download_url", "")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "github.com" or not parsed.path.startswith(f"/{OWNER}/{REPO}/releases/download/"):
        raise ValueError("The release executable URL is not from this project's GitHub Releases page.")
    expected = release.get("expected_sha256") or _checksum_from_asset(release["checksum_asset"], asset["name"])
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("The release does not provide a valid SHA-256 checksum.")
    content = _get(url, MAX_UPDATE_BYTES)
    if asset.get("size") is not None and len(content) != int(asset["size"]):
        raise ValueError("The downloaded update size does not match the GitHub release record.")
    digest = hashlib.sha256(content).hexdigest()
    if digest != expected:
        raise ValueError("SHA-256 verification failed. The downloaded update will not be installed.")
    fd, path = tempfile.mkstemp(prefix="fpkg2zar-update-", suffix=".exe")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
    except BaseException:
        try:
            os.remove(path)
        except OSError:
            pass
        raise
    return path, digest
