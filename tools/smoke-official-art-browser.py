"""Prove the release-only shell renders exact reviewed stills on a phone profile."""
import base64
import json
import os
import shutil
import tempfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from review_image_release import apply_official_stills, load_reviewed_media, release_html
from validate_image_map import official_still

ROOT = Path(__file__).resolve().parents[1]
PIXEL = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")


def smoke():
    data = json.loads((ROOT / "image-map.json").read_text(encoding="utf-8"))
    entries = data["entries"]
    approved = {k: row for k, row in load_reviewed_media(entries, set()).items()
                if official_still(row["url"])}
    if not approved:
        return
    apply_official_stills(entries, approved)
    for key in approved:
        entries[key]["http_check"] = "image_response_ok"  # Fixture only; not the live URL audit.
    urls = {row["url"] for row in approved.values()}
    with tempfile.TemporaryDirectory() as folder:
        for name in ("index.html", "manifest.webmanifest", "ai-config.json", "smart-engine.js"):
            shutil.copyfile(ROOT / name, Path(folder) / name)
        shutil.copytree(ROOT / "icons", Path(folder) / "icons")
        release_html(Path(folder) / "index.html", entries)
        Path(folder, "image-map.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=folder)) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            origin = f"http://127.0.0.1:{server.server_port}"
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch(executable_path=os.environ["PICK_BROWSER_PATH"])
                    profile = dict(p.devices["iPhone 13"])
                    profile.pop("default_browser_type", None)
                    context = browser.new_context(**profile, service_workers="block")

                    def route(r):
                        if r.request.url.startswith(origin + "/"):
                            r.continue_()
                        elif r.request.url in urls:
                            r.fulfill(body=PIXEL, content_type="image/gif")
                        else:
                            r.abort()

                    context.route("**/*", route)
                    page = context.new_page()
                    page.goto(origin, wait_until="domcontentloaded")
                    page.evaluate("() => readRemoteIndex()")
                    for key, row in approved.items():
                        actual = page.evaluate("""key => {
                            const value=remoteIndex[key];
                            if (!value) return null;
                            document.querySelector('#still-probe')?.remove();
                            const test=document.createElement('div');
                            test.id='still-probe';
                            test.innerHTML=mediaImage(get('anime'),value.name,'fixture');
                            document.body.append(test);
                            enqueueRemote(test.querySelector('.mediaframe'),true);
                            return [remoteURL(value.url),sourceURL(value.source),sourceURL(value.license_url)];
                        }""", key)
                        assert actual == [row["url"], row["source"], row["license_url"]], (key, actual)
                        page.wait_for_function("document.querySelector('#still-probe img')?.naturalWidth > 0")
                        assert page.locator('#still-probe .mediaframe').get_attribute('data-credit') == row['credit']
                        assert not page.evaluate("url => remoteURL(url+'?changed=1')", row["url"])
                    browser.close()
            finally:
                server.shutdown()
    print(f"{len(approved)} reviewed studio stills displayed and credited (phone profile).")


if __name__ == "__main__":
    smoke()
