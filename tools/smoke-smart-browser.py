"""With a local HTTP server at repo root: python tools/smoke-smart-browser.py."""
import os
from playwright.sync_api import expect, sync_playwright

url = os.getenv("PICK_TEST_URL", "http://127.0.0.1:8715/")
with sync_playwright() as runner:
    options = {"executable_path": os.environ["CHROMIUM_PATH"]} if "CHROMIUM_PATH" in os.environ else {}
    engine = os.getenv("PICK_BROWSER", "chromium")
    browser = getattr(runner, engine).launch(**options)
    profile = dict(runner.devices["iPhone 13"])
    profile.pop("default_browser_type", None)
    context = browser.new_context(**profile, reduced_motion="reduce")
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept())
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_function("Boolean(navigator.serviceWorker.controller)", timeout=15000)
    offline_reload = os.getenv("PICK_BROWSER", "chromium") == "chromium"
    if offline_reload:
        context.set_offline(True)
        page.reload(wait_until="domcontentloaded")
    page.evaluate("""() => {
      openEditor('jay');
      edit.slots[0] = '發如雪';
      renderEditor();
    }""")
    expect(page.locator(".slot").first.locator('svg[data-pick-art="original-song"]')).to_have_count(1)
    expect(page.locator(".slot").first.get_by_text("原創插圖", exact=True)).to_have_count(1)
    page.locator(".brand").click()

    def generate():
        page.locator(".landingactions [data-smart]").click()
        modal = page.locator("#modalbody")
        expect(modal.locator("select")).to_have_count(2)
        expect(modal.get_by_label("類型", exact=True)).to_be_visible()
        expect(modal.get_by_label("主題", exact=True)).to_be_visible()
        expect(modal.locator("#smart-mode, #smart-draft")).to_have_count(0)
        before = page.evaluate("localStorage.getItem('pick-smart-engine-v1')")
        page.locator("#smart-category").select_option("旅行")
        expect(page.locator("#smart-group option[value=hotpot]")).to_have_count(0)
        page.locator("#smart-category").select_option("美食")
        assert page.evaluate("localStorage.getItem('pick-smart-engine-v1')") == before
        expect(page.locator("#smart-group")).to_have_value("")
        page.locator("#smart-group").select_option("hotpot")
        page.locator("#smart-apply").click()
        expect(page.locator("[data-slot]")).to_have_count(16)
        assert page.evaluate("edit.topic.id.startsWith('smart-hotpot-')")
        assert page.evaluate("localStorage.getItem('pick-smart-engine-v1')") != before

    generate()
    first_id = page.evaluate("edit.topic.id")
    assert page.evaluate("(id) => !get(id)", first_id), "Opening a draft must not save it"
    original = page.locator("[data-slot]").evaluate_all("(inputs) => inputs.map(x => x.value)")
    expect(page.get_by_role("button", name="智慧換一組")).to_be_visible()
    page.get_by_role("button", name="智慧換一組").click()
    changed = page.locator("[data-slot]").evaluate_all("(inputs) => inputs.map(x => x.value)")
    assert set(changed) != set(original)
    page.get_by_role("button", name="儲存題庫").click()
    assert page.evaluate("(id) => Boolean(get(id))", first_id)
    page.locator(".brand").click()

    generate()
    second_id = page.evaluate("edit.topic.id")
    assert first_id != second_id
    assert page.evaluate("(id) => get(id).active", first_id) == changed
    page.get_by_role("button", name="開始對戰").click()
    for _ in range(15):
        page.locator("#choice0").click()
    expect(page.locator(".resulthero h1")).not_to_be_empty()
    assert page.evaluate("state.history[0].topicId") == second_id

    page.locator(".brand").click()
    page.locator(".landingactions [onclick='newTopic()']").click()
    page.locator("[onclick=\"pickSmartOpen('create')\"]").click()
    page.locator("#smart-apply").click()
    assert page.locator("#newtitle").input_value()
    assert len(page.locator("#newopts").input_value().splitlines()) == 16
    assert not errors, errors
    network_mode = "offline reload" if offline_reload else "live localhost"
    print(f"{engine}: two-field picker, {network_mode}, editor refill, saved-draft isolation, full 15-match game and create-form flow passed.")
