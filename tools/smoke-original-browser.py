"""Release regression for PICK's ten built-in brackets.

Run from the repository root with a local HTTP server. Remote image sources are
blocked for deterministic play testing; this does not replace the link/source audit.
"""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

URL = os.getenv("PICK_TEST_URL", "http://127.0.0.1:8716/")
ORIGIN = urlsplit(URL).netloc
TOPICS = ["male", "female", "msinger", "fsinger", "jay", "jolin", "alin", "anime", "food", "country"]
PLAN = json.loads((Path(__file__).with_name("image-plan.json")).read_text(encoding="utf-8"))


def main():
    with sync_playwright() as runner:
        browser_name = os.getenv("PICK_BROWSER", "chromium")
        profile = dict(runner.devices["iPhone 13"])
        profile.pop("default_browser_type", None)
        path = os.getenv("PICK_BROWSER_PATH")
        options = {"executable_path": path} if path else {}
        browser = getattr(runner, browser_name).launch(**options)
        context = browser.new_context(**profile, reduced_motion="reduce", service_workers="block")
        # Keep the test deterministic even when upstream image CDNs are slow or unavailable.
        context.route("**/*", lambda route: route.continue_() if urlsplit(route.request.url).netloc == ORIGIN else route.abort())
        page = context.new_page()
        page.set_default_timeout(10000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("dialog", lambda dialog: dialog.accept())
        page.goto(URL, wait_until="domcontentloaded")
        page.get_by_role("button", name="選擇主題").click()
        expect(page.locator("#topiclist .topicpick")).to_have_count(14)

        catalog = page.evaluate("""plan => {
          const seen = new Set(), ids = new Set(), counts = {}, failures = [];
          for (const row of plan) {
            const t = get(row.topic);
            if (!t?.builtin || !t.pool.some(x => norm(x) === norm(row.name)) ||
                seen.has(row.key) || ids.has(row.id) || isTextChoice(t, row.name)) {
              failures.push(row.id);
            }
            if (!illustration(t, row.name, false).trim()) failures.push(row.id + ': missing card art');
            counts[row.topic] = (counts[row.topic] || 0) + 1;
            seen.add(row.key); ids.add(row.id);
          }
          return {counts, failures};
        }""", PLAN)
        assert not catalog["failures"], catalog["failures"]
        assert set(catalog["counts"]) == set(TOPICS)
        assert sum(catalog["counts"].values()) == 1591

        def select_topic(topic):
            page.get_by_role("button", name="選擇主題").click()
            page.locator(f'#topiclist [data-id="{topic}"]').click()
            expect(page.locator("[data-slot]")).to_have_count(16)

        progress = page.get_by_role("progressbar", name="對戰進度")
        page.reload(wait_until="domcontentloaded")

        for topic in TOPICS:
            select_topic(topic)
            inputs = page.locator("[data-slot]")
            starter = inputs.evaluate_all("(rows) => rows.map(x => x.value)")
            assert len(set(starter)) == 16
            inputs.nth(0).fill(starter[1])
            inputs.nth(1).fill(starter[0])
            expected = [starter[1], starter[0], *starter[2:]]
            page.get_by_role("button", name="儲存題庫").click()
            page.reload(wait_until="domcontentloaded")
            select_topic(topic)
            assert inputs.evaluate_all("(rows) => rows.map(x => x.value)") == expected, topic

            page.get_by_role("button", name="開始對戰").click()
            expect(page.locator(".choice .optmark.art")).to_have_count(2)
            expect(page.locator(".choice.choice-text")).to_have_count(0)
            assert page.evaluate("""() => {
                const a = document.getElementById('choice0').getBoundingClientRect();
                const b = document.getElementById('choice1').getBoundingClientRect();
                return a.width >= 44 && b.width >= 44 &&
                    a.right <= innerWidth + 1 && b.right <= innerWidth + 1;
            }"""), f"{topic}: cards overflow the mobile viewport"

            for count in range(1, 9):
                page.locator("#choice0").click()
                expect(progress).to_have_attribute("aria-valuenow", str(count))
            page.get_by_role("button", name="上一步").click()
            expect(progress).to_have_attribute("aria-valuenow", "7")
            for count in range(8, 16):
                page.locator("#choice1").click()
                if count != 15:
                    expect(progress).to_have_attribute("aria-valuenow", str(count))
            expect(page.locator(".resulthero h1")).not_to_be_empty()
            assert page.evaluate("""id => {
              const r = state.history[0];
              return r.topicId === id && r.done === 15 &&
                r.champion !== r.runnerUp &&
                get(id).active.includes(r.champion) && get(id).active.includes(r.runnerUp);
            }""", topic), f"{topic}: invalid finished bracket"
            page.reload(wait_until="domcontentloaded")
            assert page.evaluate("id => state.history[0].topicId === id && state.history[0].done === 15", topic)
            print(f"{browser_name}: {topic} {catalog['counts'][topic]} options, save/reload, round-boundary undo and final result passed", flush=True)

        for topic in ['life-coworkers','life-powers','life-dating','life-workplace']:
            for size in (8,16):
                page.reload(wait_until="domcontentloaded")
                select_topic(topic)
                expect(page.locator("#app .art")).to_have_count(0)
                roster = page.locator("[data-slot]").evaluate_all("(rows) => rows.map(x => x.value)")
                assert len(set(roster)) == 16
                page.get_by_role("button", name=f"{size} 進 1", exact=False).click()
                expect(progress).to_have_attribute("aria-valuemax", str(size-1))
                expect(page.locator(".choice.choice-text")).to_have_count(2)
                expect(page.locator(".choice .art")).to_have_count(0)
                first = page.evaluate("game.rounds[0].flatMap(m => [m.a,m.b])")
                assert set(first) == set(roster[:size])
                for turn in range(1, size):
                    page.locator("#choice0").click()
                    if turn < size-1:
                        expect(progress).to_have_attribute("aria-valuenow", str(turn))
                    if turn == size//2:
                        page.get_by_role("button", name="上一步").click()
                        expect(progress).to_have_attribute("aria-valuenow", str(turn-1))
                        page.locator("#choice1").click()
                        expect(progress).to_have_attribute("aria-valuenow", str(turn))
                expect(page.locator(".resulthero h1")).not_to_be_empty()
                expect(page.locator(".resulthero .champart")).to_have_count(0)
                expect(page.get_by_role("img", name=f"從 {size} 強到冠軍的淘汰賽樹狀圖")).to_be_visible()
                page.reload(wait_until="domcontentloaded")
                assert page.evaluate("([id, size]) => state.history[0].topicId === id && state.history[0].done === size-1 && validResult(state.history[0])", [topic,size])
                print(f"{browser_name}: {topic} {size}-choice text bracket, round-boundary undo and history passed", flush=True)

        assert not errors, errors
        print(f"{browser_name}: ten original themes and 150 finalized match decisions passed in the iPhone 13 browser profile.")
        browser.close()




if __name__ == "__main__":
    main()
