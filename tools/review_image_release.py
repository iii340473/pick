#!/usr/bin/env python3
"""Separate exact source review from link availability; fail closed on public release."""
import argparse
import csv
import json
import subprocess
from collections import Counter
from pathlib import Path

from build_image_map import PLAN, load_curated, safe_url

APPROVAL_FIELDS = ("url", "source", "credit", "license", "license_url")
NATIVE = {"flag", "illustration"}
MEDIA = Path(__file__).with_name("reviewed-media.json")
ORIGINAL_ASSETS = Path(__file__).with_name("reviewed-original-song-art.json")
ORIGINAL_VERIFIER = Path(__file__).with_name("verify-original-song-assets.mjs")
SUPPORTED_IMAGE_HOSTS = {"upload.wikimedia.org", "thumb.wikimedia.org", "cdn.myanimelist.net", "coverartarchive.org"}


def load_reviewed_media(entries, disabled, path=MEDIA):
    """Require explicit reuse evidence for exact song/anime artwork."""
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, dict):
        raise ValueError("Invalid reviewed media file.")
    output = {}
    eligible = {r["key"] for r in PLAN if r["type"] in {"anime", "song"}}
    for key, row in records.items():
        if key in disabled:
            continue
        if key not in entries or key not in eligible or not isinstance(row, dict):
            raise ValueError("Unknown reviewed media key: " + key)
        fields = (*APPROVAL_FIELDS, "reuse_evidence")
        if not all(isinstance(row.get(field), str) and row[field].strip() for field in fields):
            raise ValueError("Incomplete reviewed media: " + key)
        from urllib.parse import urlparse
        rights_host = urlparse(row["reuse_evidence"]).hostname
        if not rights_host or not safe_url(row["reuse_evidence"], {rights_host}):
            raise ValueError("Missing public reuse evidence: " + key)
        if not safe_url(row["url"], SUPPORTED_IMAGE_HOSTS):
            raise ValueError("Unsupported reviewed media image URL: " + key)
        output[key] = row
    return output


def verify_original_assets(map_path, site_dir, manifest=ORIGINAL_ASSETS):
    result = subprocess.run(
        ["node", str(ORIGINAL_VERIFIER), str(map_path), str(site_dir), str(manifest)],
        capture_output=True, check=True, timeout=12, text=True,
    )
    verified = json.loads(result.stdout)
    if not isinstance(verified, list) or not all(isinstance(k, str) for k in verified):
        raise ValueError("Invalid packaged-original-art verification result")
    return set(verified)


def status(key, row, reviewed, original=frozenset()):
    if not row.get("url"):
        if row.get("kind") in NATIVE:
            return "built_in"
        return "original_illustration" if key in original else "no_url"
    approved = reviewed.get(key)
    if approved and all(approved[field] == row.get(field) for field in APPROVAL_FIELDS):
        return "reviewed" if row.get("http_check") == "image_response_ok" else "reviewed_link_pending"
    if row.get("kind") in {"song", "anime"}:
        return "permission_not_documented"
    return "needs_exact_source_review"


def audit(entries, reviewed, original=frozenset()):
    def complete(key, row):
        return bool(row.get("url")) and row.get("http_check") == "image_response_ok" or (
            not row.get("url") and (row.get("kind") in NATIVE or key in original))
    counts = Counter()
    rows = []
    for key, row in entries.items():
        state = status(key, row, reviewed, original)
        counts[state] += 1
        if state not in {"built_in", "reviewed", "original_illustration"}:
            rows.append({
                "id": row.get("id", ""), "topic": row.get("topic", ""), "title": row.get("name", ""),
                "review_status": state, "http_check": row.get("http_check", ""),
                "source": row.get("source", ""), "image_url": row.get("url", ""),
                "reported_credit": row.get("credit", ""), "reported_license": row.get("license", "")
            })
    report = {
        "total": len(entries),
        "built_in": counts["built_in"],
        "dedicated_original_illustrations": counts["original_illustration"],
        "reviewed_and_link_verified": counts["reviewed"],
        "reviewed_link_pending": counts["reviewed_link_pending"],
        "needs_exact_source_review": counts["needs_exact_source_review"],
        "permission_not_documented": counts["permission_not_documented"],
        "no_url": counts["no_url"],
        "links_complete": bool(entries) and all(complete(key, row) for key, row in entries.items()),
        "source_review_complete": bool(entries) and not rows
    }
    return report, rows


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("image_map", type=Path)
    cli.add_argument("--require-release", action="store_true")
    cli.add_argument("--site-dir", type=Path, help="Verify dedicated original artwork in the exact package")
    args = cli.parse_args()
    entries = json.loads(args.image_map.read_text(encoding="utf-8"))["entries"]
    expected = {r["key"]: r["id"] for r in PLAN}
    if {key: row.get("id") for key, row in entries.items()} != expected:
        raise SystemExit("Catalog IDs do not match the approved release plan.")
    disabled = {r["key"] for r in PLAN if r.get("disabled")}
    reviewed = load_curated(entries, disabled) | load_reviewed_media(entries, disabled)
    if args.require_release and args.site_dir is None:
        cli.error("--require-release requires --site-dir for the package verification")
    try:
        original = verify_original_assets(args.image_map, args.site_dir) if args.site_dir is not None else set()
    except subprocess.CalledProcessError as error:
        raise SystemExit("Packaged original artwork verification failed: " + error.stderr.strip()) from error
    report, queue = audit(entries, reviewed, original)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.require_release:
        if not (report["links_complete"] and report["source_review_complete"]):
            raise SystemExit("Release blocked: complete checks and source review are required. See the PICK-image-index audit.")
        return
    folder = args.image_map.parent
    (folder / "rights-summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (folder / "rights-pending.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=("id", "topic", "title", "review_status", "http_check",
                                                    "source", "image_url", "reported_credit", "reported_license"))
        writer.writeheader()
        writer.writerows(queue)


if __name__ == "__main__":
    main()
