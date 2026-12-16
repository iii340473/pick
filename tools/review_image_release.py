#!/usr/bin/env python3
"""Separate exact source review from link availability; fail closed on public release."""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

from build_image_map import PLAN, GOVERNMENT_REVIEWED_PHOTOS, load_curated, safe_url
from validate_image_map import BUNDLED_PORTRAITS, CHIZU_STILLS, bundled_portrait_check, official_still

APPROVAL_FIELDS = ("url", "source", "credit", "license", "license_url")
NATIVE = {"flag", "illustration"}
MEDIA = Path(__file__).with_name("reviewed-media.json")
SUPPORTED_IMAGE_HOSTS = {"upload.wikimedia.org", "thumb.wikimedia.org", "cdn.myanimelist.net", "coverartarchive.org"}
GHIBLI_WORKS = {
    "anime|千與千尋(神隱少女)": "chihiro", "anime|霍爾的移動城堡": "howl",
    "anime|崖上的波妞": "ponyo", "anime|借物少女艾莉緹": "karigurashi",
    "anime|風起": "kazetachinu", "anime|蒼鷺與少年": "kimitachi",
}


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
        rights_host = urlparse(row["reuse_evidence"]).hostname
        if not rights_host or not safe_url(row["reuse_evidence"], {rights_host}):
            raise ValueError("Missing public reuse evidence: " + key)
        if key in CHIZU_STILLS:
            if any(row[field] != CHIZU_STILLS[key][field] for field in fields):
                raise ValueError("Studio Chizu still must match the exact reviewed work and post: " + key)
        elif official_still(row["url"]):
            slug = GHIBLI_WORKS.get(key)
            work = f"https://www.ghibli.jp/works/{slug}/"
            if (not slug or not re.fullmatch(rf"/gallery/{slug}[0-9]{{3}}\.jpg", urlparse(row["url"]).path)
                    or any(row[field] != work for field in ("source", "license_url", "reuse_evidence"))):
                raise ValueError("Studio still and reuse evidence must match the exact work: " + key)
        elif not safe_url(row["url"], SUPPORTED_IMAGE_HOSTS):
            raise ValueError("Unsupported reviewed media image URL: " + key)
        output[key] = row
    return output


def apply_official_stills(entries, reviewed):
    """Substitute only approved work stills in the audit/release copy, never in the seed."""
    for key, row in reviewed.items():
        if official_still(row["url"]):
            entry = entries[key]
            if entry.get("kind") == "anime" and all(entry.get(field) == row[field] for field in APPROVAL_FIELDS):
                continue
            entries[key] = {field: entry[field] for field in ("id", "name", "topic")}
            entries[key].update({field: row[field] for field in APPROVAL_FIELDS},
                                kind="anime", status="官方劇照已核對；待檢查圖片連線", label="官方劇照")


def status(key, row, reviewed):
    if not row.get("url"):
        return "built_in" if row.get("kind") in NATIVE else "no_url"
    approved = reviewed.get(key)
    if approved and all(approved[field] == row.get(field) for field in APPROVAL_FIELDS):
        return "reviewed" if row.get("http_check") == "image_response_ok" else "reviewed_link_pending"
    if row.get("kind") in {"song", "anime"}:
        return "permission_not_documented"
    return "needs_exact_source_review"


def audit(entries, reviewed):
    def complete(row):
        return bool(row.get("url")) and row.get("http_check") == "image_response_ok" or (
            not row.get("url") and row.get("kind") in NATIVE)
    counts = Counter()
    rows = []
    for key, row in entries.items():
        state = status(key, row, reviewed)
        counts[state] += 1
        if state not in {"built_in", "reviewed"}:
            rows.append({
                "id": row.get("id", ""), "topic": row.get("topic", ""), "title": row.get("name", ""),
                "review_status": state, "http_check": row.get("http_check", ""),
                "source": row.get("source", ""), "image_url": row.get("url", ""),
                "reported_credit": row.get("credit", ""), "reported_license": row.get("license", "")
            })
    report = {
        "total": len(entries),
        "built_in": counts["built_in"],
        "reviewed_and_link_verified": counts["reviewed"],
        "reviewed_link_pending": counts["reviewed_link_pending"],
        "needs_exact_source_review": counts["needs_exact_source_review"],
        "permission_not_documented": counts["permission_not_documented"],
        "no_url": counts["no_url"],
        "links_complete": bool(entries) and all(complete(row) for row in entries.values()),
        "source_review_complete": bool(entries) and not rows
    }
    return report, rows


def production_entries(entries, reviewed, plan=PLAN):
    """Require exact photos/art for people and anime; package unreviewed songs without art."""
    output = {}
    counts = {}
    for item in plan:
        key, kind = item["key"], item["type"]
        row = entries[key]
        state = status(key, row, reviewed)
        counts.setdefault(kind, Counter())
        if kind in {"person", "anime"}:
            counts[kind]["ready" if state == "reviewed" and row.get("kind") == kind else "blocked"] += 1
        elif kind == "song":
            if state != "reviewed" or row.get("kind") != "song":
                output[key] = {field: row[field] for field in ("id", "name", "topic")}
                output[key].update(kind="fallback", status="本題可直接遊玩，封面非必備")
                counts[kind]["without_art"] += 1
                continue
            counts[kind]["ready"] += 1
        else:
            counts[kind]["ready" if state == "built_in" else "blocked"] += 1
        output[key] = row
    return output, counts


def release_html(path, entries=None):
    html = path.read_text(encoding="utf-8")
    for pack in ("ANIME_PACK", "FIXED_IMAGE_PACK"):
        if not re.search(rf"^const {pack} = \{{\}};", html, re.M):
            raise ValueError(f"{pack} must be empty in the production shell: use the reviewed index.")
    html, count = re.subn(r"^const FIXED_REMOTE_SEED = .*?;\s*$",
                          "const FIXED_REMOTE_SEED = {};", html, flags=re.M)
    if count != 1:
        raise ValueError("Expected exactly one embedded remote image seed.")
    entries = entries or {}
    stills = []
    local = set()
    works = set()
    for key, row in entries.items():
        if not official_still(row.get("url", "")):
            continue
        if row["url"] in {record["url"] for record in CHIZU_STILLS.values()}:
            approved = CHIZU_STILLS.get(key, {})
            if any(row.get(field) != approved.get(field) for field in APPROVAL_FIELDS):
                raise ValueError("Unlisted Studio Chizu work, image or source.")
            works.add(approved["source"])
        else:
            work = row["source"]
            if work not in {f"https://www.ghibli.jp/works/{slug}/" for slug in GHIBLI_WORKS.values()}:
                raise ValueError("Unlisted studio work source.")
            works.add(work)
        stills.append(row)
    # Link to the named government source and its terms only for the exact reviewed portrait.
    for key, approved in GOVERNMENT_REVIEWED_PHOTOS.items():
        person = entries.get(key, {})
        if all(person.get(field) == value for field, value in approved.items()):
            works.update(approved[field] for field in ("source", "license_url"))
            if approved["url"] in BUNDLED_PORTRAITS:
                local.add(approved["url"])
    replacements = {}
    if stills:
        art = sorted({row["url"] for row in stills})
        replacements["remoteHosts.has(u.hostname)"] = (
            f"(remoteHosts.has(u.hostname)||{json.dumps(art)}.includes(u.href))")
    if local:
        marker = "function remoteURL(s){try{let u=new URL(s);"
        replacements[marker] = (f"function remoteURL(s){{try{{if({json.dumps(sorted(local))}.includes(s))"
                                "return new URL(s,location.href).href;let u=new URL(s);")
    if works:
        src = "['commons.wikimedia.org','musicbrainz.org','myanimelist.net','coverartarchive.org','creativecommons.org'].includes(u.hostname)"
        replacements[src] = f"({src}||{json.dumps(sorted(works))}.includes(u.href))"
    for old, new in replacements.items():
        if html.count(old) != 1:
            raise ValueError("Expected exactly one image or source validator marker.")
        html = html.replace(old, new, 1)
    path.write_text(html, encoding="utf-8")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("image_map", type=Path)
    cli.add_argument("--require-release", action="store_true")
    cli.add_argument("--apply-official-stills", action="store_true")
    cli.add_argument("--prepare-production-html", type=Path)
    args = cli.parse_args()
    if args.prepare_production_html and not args.require_release:
        cli.error("--prepare-production-html requires --require-release")
    data = json.loads(args.image_map.read_text(encoding="utf-8"))
    entries = data["entries"]
    expected = {r["key"]: r["id"] for r in PLAN}
    if {key: row.get("id") for key, row in entries.items()} != expected:
        raise SystemExit("Catalog IDs do not match the approved release plan.")
    disabled = {r["key"] for r in PLAN if r.get("disabled")}
    reviewed = load_curated(entries, disabled) | load_reviewed_media(entries, disabled)
    if args.apply_official_stills:
        if args.require_release or args.prepare_production_html:
            cli.error("--apply-official-stills must run separately before link validation")
        apply_official_stills(entries, reviewed)
        args.image_map.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        return
    for row in entries.values():
        url = row.get("url", "")
        if url in BUNDLED_PORTRAITS:
            row["http_check"] = bundled_portrait_check(url, args.image_map.parent)
    report, queue = audit(entries, reviewed)
    output, counts = production_entries(entries, reviewed)
    report["production_scope"] = counts
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.require_release:
        if any(count["blocked"] for count in counts.values()):
            raise SystemExit("Release blocked: verified person/anime images and native icons are required. See the PICK-image-index audit.")
        if args.prepare_production_html:
            release_html(args.prepare_production_html, output)
            data["entries"] = output
            args.image_map.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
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

