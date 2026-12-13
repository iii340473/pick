"""With a local HTTP server at repo root: python tools/smoke-smart-browser.py."""
import os
from playwright.sync_api import expect, sync_playwright

url = os.getenv("PICK_TEST_URL", "http://127.0.0.1:8715/")
with sync_playwright() as runner:
    options = {"executable_path": os.environ["CHROMIUM_PATH"]} if "CHROMIUM_PATH" in os.environ else {}
    browser = runner.chromium.launch(**options)
    profile = dict(runner.devices["iPhone 13"])
    profile.pop("default_browser_type", None)
    context = browser.new_context(**profile, reduced_motion="reduce")
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept())
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_function("Boolean(navigator.serviceWorker.controller)", timeout=15000)
    context.set_offline(True)
    page.reload(wait_until="domcontentloaded")
    for topic, title in [
        ("jay", "發如雪"), ("jay", "軌跡"), ("jay", "我落淚 情緒零碎"),
        ("jolin", "Stars Align"), ("alin", "海洋之心"),
    ]:
        page.evaluate("""([topic,title]) => {
          openEditor(topic);
          edit.slots[0] = title;
          renderEditor();
        }""", [topic, title])
        art = page.locator(".slot").first.locator('svg[data-pick-art="original-song"]')
        expect(art).to_be_visible()
        expect(art).to_have_attribute("aria-label", f"原創插圖，非官方封面：{title}")
        expect(art.get_by_text("原創插圖", exact=True)).to_have_count(1)
        assert art.evaluate("el => el.getBBox().width") > 0
    page.locator(".brand").click()

    def generate():
        before = page.evaluate("localStorage.getItem('pick-smart-engine-v1')")
        page.locator(".landingactions [data-smart]").click()
        expect(page.locator("#modalbody select")).to_have_count(2)
        expect(page.get_by_label("類型", exact=True)).to_be_visible()
        expect(page.get_by_label("主題", exact=True)).to_be_visible()
        expect(page.locator("#smart-draft, #smart-mode")).to_have_count(0)
        expect(page.locator("#modalbody .actions button")).to_have_count(1)
        page.locator("#smart-category").select_option("美食")
        page.locator("#smart-group").select_option("hotpot")
        assert page.evaluate("localStorage.getItem('pick-smart-engine-v1')") == before
        page.get_by_role("button", name="生成題庫").click()
        expect(page.locator("[data-slot]")).to_have_count(16)
        assert page.evaluate("edit.topic.category") == "美食"
        assert page.evaluate("edit.topic.id").startswith("smart-hotpot-")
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
    expect(page.locator(".slotart:visible")).to_have_count(0)
    page.get_by_role("button", name="開始對戰").click()
    expect(page.locator(".choice.choice-text")).to_have_count(2)
    expect(page.locator(".choice img, .choice svg, .choice .optmark")).to_have_count(0)
    for _ in range(15):
        page.locator("#choice0").click()
    expect(page.locator(".resulthero h1")).not_to_be_empty()
    assert page.evaluate("state.history[0].topicId") == second_id
    expect(page.locator(".champart")).to_have_count(0)
    page.reload(wait_until="domcontentloaded")
    assert page.evaluate("(id) => get(id).presentation", second_id) == "text"

    page.locator(".brand").click()
    page.locator(".landingactions [onclick='newTopic()']").click()
    page.locator("[onclick=\"pickSmartOpen('create')\"]").click()
    expect(page.locator("#modalbody select")).to_have_count(2)
    page.get_by_role("button", name="生成題庫").click()
    assert page.locator("#newtitle").input_value()
    assert len(page.locator("#newopts").input_value().splitlines()) == 16
    assert page.evaluate("document.getElementById('newopts').dataset.presentation") == "text"
    page.get_by_role("button", name="建立主題").click()
    assert page.evaluate("edit.topic.presentation") == "text"

    # Test the optional providers without keys, external calls, or charged requests.
    context.set_offline(False)
    page.locator(".brand").click()
    page.evaluate("""() => {
      aiConfig.enabled=true;
      window.pickMockAIOptions=Array.from({length:16},(_,i)=>'文字選項 '+(i+1));
      callAI=async ()=>window.pickMockAIOptions;
    }""")
    page.locator(".landingactions [onclick='newTopic()']").click()
    page.locator("#newtitle").fill("API 文字卡驗收")
    page.locator("#aicreate").click()
    expect(page.locator("#newopts")).to_have_value("\n".join(f"文字選項 {i}" for i in range(1,17)))
    page.get_by_role("button", name="建立主題").click()
    assert page.evaluate("edit.topic.presentation") == "text"
    expect(page.locator(".slotart:visible")).to_have_count(0)
    page.get_by_role("button", name="開始對戰").click()
    expect(page.locator(".choice.choice-text")).to_have_count(2)
    expect(page.locator(".choice .optmark")).to_have_count(0)
    page.locator(".brand").click()
    page.locator(".landingactions [onclick='newTopic()']").click()
    page.evaluate("""() => {callAI=async ()=>['R:這是測試。','T:AI 對話驗收',...window.pickMockAIOptions.map(v=>'O:'+v)];}""")
    page.get_by_role("button", name="AI 對話").click()
    page.locator("#chatinput").fill("請給我一組選項")
    page.locator("#chatsend").click()
    page.get_by_role("button", name="套用主題與選項").click()
    page.get_by_role("button", name="建立主題").click()
    assert page.evaluate("edit.topic.presentation") == "text"
    page.evaluate("openEditor('jay')")
    assert page.evaluate("edit.topic.presentation") == "image"
    page.evaluate("""() => {callAI=async ()=>['驗收新增文字項目'];}""")
    page.locator("#airecommend").click()
    expect(page.locator("#pool button").filter(has_text="驗收新增文字項目")).to_be_visible()
    assert page.evaluate("get('jay').presentation") == "image"
    assert page.evaluate("isTextChoice(get('jay'),'驗收新增文字項目')")
    assert not page.evaluate("isTextChoice(get('jay'),'發如雪')")
    assert not errors, errors
    print("Mobile viewport, offline reload, editor refill, saved-draft isolation, full 15-match game and create-form flow passed.")
