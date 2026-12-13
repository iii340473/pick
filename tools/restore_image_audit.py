#!/usr/bin/env python3
"""Initialize the audit cache from a checked-in, metadata-only Actions snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

SNAPSHOT = Path(__file__).resolve().parent / "audit"
ENTRY_LIMIT = 4 * 1024 * 1024


def counts(raw, total):
    entries = json.loads(raw)["entries"]
    if not isinstance(entries, dict) or len(entries) != total:
        raise ValueError("Unexpected audit catalog size")
    native = sum(x.get("kind") in ("flag", "illustration") for x in entries.values())
    mapped = sum(bool(x.get("url")) for x in entries.values())
    checked = sum(bool(x.get("url")) and x.get("http_check") == "image_response_ok"
                  for x in entries.values())
    return mapped, checked, native


def restore(path, snapshot=SNAPSHOT):
    info = json.loads((snapshot / "summary.json").read_text(encoding="utf-8"))
    archive = snapshot / "image-index.zip"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != info["archive_sha256"]:
        raise ValueError("Image-audit archive digest mismatch")
    with ZipFile(archive) as zip_file:
        maps = [entry for entry in zip_file.infolist()
                if not entry.is_dir() and entry.filename.rsplit("/", 1)[-1] == "image-map.json"]
        if len(maps) != 1:
            raise ValueError("Expected exactly one image map inside the audit snapshot")
        entry = maps[0]
        if entry.file_size > ENTRY_LIMIT:
            raise ValueError("Image-audit map is oversized")
        raw = zip_file.read(entry)
    baseline = counts(raw, info["total"])
    if baseline != (info["remote_url_count"], info["http_image_ok_count"], info["native_art_count"]):
        raise ValueError("Image-audit summary does not match its map")
    try:
        if path.stat().st_size <= ENTRY_LIMIT:
            prior = counts(path.read_bytes(), info["total"])
            if prior[0] >= baseline[0] and prior[1] >= baseline[1] and prior[2] >= baseline[2]:
                return "Kept a cache at least as complete as the audit snapshot."
    except (OSError, KeyError, ValueError, TypeError, AttributeError):
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return f"Restored image-audit baseline from workflow {info['source_workflow_run']}."


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("cache", type=Path)
    print(restore(cli.parse_args().cache))
