"""Download the pinned Openplay release and validate SHA-256 checksums."""
from pathlib import Path
import hashlib
import re
import requests

RELEASE = "data-v0.1.0"
BASE_URL = f"https://github.com/nlbair/openplay/releases/download/{RELEASE}"
FILES = ("player_match_stats.parquet", "players.parquet", "matches.parquet",
         "lineups.parquet", "coverage.csv", "known_gaps.csv", "data_issues.csv")
MANIFEST = "SHA256SUMS.txt"


def sha256(path: Path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(session, url, destination, expected=None):
    temp = destination.with_name(destination.name + ".part")
    try:
        with session.get(url, stream=True, timeout=(15, 120)) as response:
            response.raise_for_status()
            with temp.open("wb") as stream:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        stream.write(chunk)
        if expected is not None and sha256(temp) != expected:
            raise ValueError(f"Checksum mismatch: {destination.name}")
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)


def parse_manifest(path):
    checksums = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", line.strip())
        if match:
            digest, filename = match.groups()
            checksums[filename.removeprefix("./")] = digest.lower()
    missing = set(FILES) - checksums.keys()
    if missing:
        raise ValueError(f"Release checksum manifest missing entries: {sorted(missing)}")
    return checksums


def download_data(raw: Path):
    raw.mkdir(parents=True, exist_ok=True)
    with requests.Session() as session:
        manifest = raw / MANIFEST
        if not manifest.exists():
            fetch(session, f"{BASE_URL}/{MANIFEST}", manifest)
        checksums = parse_manifest(manifest)
        for name in FILES:
            target = raw / name
            if target.exists():
                if sha256(target) != checksums[name]:
                    raise ValueError(f"Existing file fails checksum: {target}. Preserve it separately and retry.")
                print(f"Verified cached file: {name}")
            else:
                print(f"Downloading: {name}")
                fetch(session, f"{BASE_URL}/{name}", target, checksums[name])
                print(f"Downloaded and verified: {name}")
    print("All required raw files passed release checksum verification.")
