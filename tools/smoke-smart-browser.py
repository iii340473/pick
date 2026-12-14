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
    page.evaluate("""() => {
      openEditor('jay');
      edit.slots[0] = '發如雪';
      renderEditor();
    }""")
    expect(page.locator(".slot").first.locator('svg[data-pick-art="original-song"]')).to_have_count(1)
    expect(page.locator(".slot").first.get_by_text("原創插圖", exact=True)).to_have_count(1)
    page.locator(".brand").click()

    page.locator(".landingactions [data-smart]").click()
    expect(page.locator("#smart-category")).to_have_value("生活有梗")
    expect(page.locator("#smart-group option")).to_have_count(5)
    page.locator("#smart-group").select_option("life-power-cost")
    page.get_by_role("button", name="生成題庫").click()
    expect(page.locator("[data-slot]")).to_have_count(16)
    assert page.evaluate("edit.topic.category") == "生活有梗"
    first_family = page.locator("[data-slot]").evaluate_all("(inputs) => inputs.map(x => x.value)")
    assert all("｜" in choice for choice in first_family), "Every power has a visible drawback"
    page.get_by_role("button", name="智慧換一組").click()
    refreshed = page.locator("[data-slot]").evaluate_all("(inputs) => inputs.map(x => x.value)")
    assert set(first_family) != set(refreshed)
    assert all("｜" in choice for choice in refreshed), "Refill stays in the ability-with-drawback topic"
    page.get_by_role("button", name="開始對戰").click()
    expect(page.locator(".choice.choice-text")).to_have_count(2)
    for _ in range(15):
        assert all("｜" in t for t in page.locator(".choice.choice-text strong").all_text_contents()), (page.locator(".choice.choice-text strong").all_text_contents(), page.evaluate("game?.rounds[game.round][game.index]"))
        page.locator("#choice0").click()
    expect(page.locator(".resulthero h1")).not_to_be_empty()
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

    # Use the real settings, fetch and error handlers, but intercept the configured test proxy.
    settings_context = browser.new_context(**profile, service_workers="block")
    settings = settings_context.new_page()
    settings.on("dialog", lambda dialog: dialog.accept())
    proxy = "https://pick-ai.example.workers.dev"
    calls = []
    responses = [(429, {"error": "UPSTREAM_429"}), (429, {"error": "PICK_LIMIT"}), (200, {"items": ["測試成功"]})]
    fake_key = "mock-personal-key-not-real"

    def mock_proxy(route):
        request = route.request
        headers = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type,authorization",
                   "Access-Control-Allow-Methods": "GET,POST,OPTIONS"}
        if request.method == "OPTIONS":
            return route.fulfill(status=204, headers=headers)
        if request.url == proxy + "/health":
            return route.fulfill(json={"mode": "byok", "version": 2, "ok": True}, headers=headers)
        calls.append((request.url, request.post_data_json["model"], request.headers.get("authorization")))
        status, body = responses[len(calls)-1]
        route.fulfill(status=status, json=body, headers=headers)

    settings_context.route("**/ai-config.json", lambda route: route.fulfill(json={"version": 2, "workerBase": proxy}))
    settings_context.route(proxy + "/**", mock_proxy)
    settings.goto(url, wait_until="domcontentloaded")
    settings.locator("#ai-settings").click()
    settings.get_by_role("button", name="串接 AI").click()
    expect(settings.locator("#ai-provider")).to_have_value("gemini")
    expect(settings.locator("#ai-model")).to_have_value("gemini-3.5-flash-lite")
    expect(settings.locator("#ai-key")).to_be_enabled()
    settings.locator("#ai-test").click()
    expect(settings.locator("#ai-notice")).to_contain_text("請填寫有效")
    assert not calls
    settings.locator("#ai-key").fill(fake_key)
    settings.locator("#ai-test").click()
    expect(settings.locator("#ai-notice")).to_contain_text("所選服務商的 API 額度或速率")
    assert len(calls) == 1 and not settings.evaluate("aiConfig.enabled")
    settings.locator("#ai-test").click()
    expect(settings.locator("#ai-notice")).to_contain_text("PICK 免費代理已達用量上限")
    assert len(calls) == 2
    settings.locator("#ai-provider").select_option("openai")
    expect(settings.locator("#ai-key")).to_have_value("")
    expect(settings.locator("#ai-model")).to_have_value("gpt-4.1-mini")
    settings.locator("#ai-key").fill(fake_key)
    settings.locator("#ai-test").click()
    expect(settings.locator("#ai-notice")).to_contain_text("已連線")
    assert calls == [(proxy + "/gemini/generate", "gemini-3.5-flash-lite", "Bearer " + fake_key)] * 2 + [
        (proxy + "/openai/generate", "gpt-4.1-mini", "Bearer " + fake_key)]
    assert not settings.evaluate("(key) => JSON.stringify(localStorage).includes(key) || JSON.stringify(sessionStorage).includes(key)", fake_key)
    settings.get_by_role("button", name="清除金鑰並關閉 AI").click()
    assert settings.evaluate("!aiConfig.enabled && !aiConfig.key")
    settings.get_by_role("button", name="串接 AI").click()
    expect(settings.locator("#ai-provider")).to_have_value("openai")
    settings_context.close()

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
