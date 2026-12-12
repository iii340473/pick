# PICK AI：零製作者 API 成本 / BYOK

**取代之前的共用金鑰設計。禁止設定製作者的 OPENAI_API_KEY、GEMINI_API_KEY、PICK_ACCESS_TOKEN。** 即使舊 secrets 仍存在，程式也不讀取它們。使用者在 PICK 自行輸入自己的金鑰，請求以 HTTPS 送至官方設定的 Worker，再由 Worker 轉送至所選 AI API；沒有個人金鑰、額度耗盡、配額儲存失效皆拒絕請求，不重試或切換管理者金鑰。

## 只使用免費方案
1. Cloudflare Workers Free，不開通 Paid、不購買網域、不建立計費服務。若頁面要求升級或付款，停止部署並保留離線模式。Free plan 的 SQLite Durable Objects 用來計數，僅儲存全域用量，不儲存金鑰或對話。
2. Workers & Pages → Create application → Import a repository（GitHub），選 iii340473/pick、main，Worker 名稱 pick-ai，Root directory ai-worker，Build command 留空，Deploy command npx wrangler deploy。不要選 Pages。建議 build watch path ai-worker/**。
3. **不要設定任何 API Secrets 或存取碼。** 如曾部署舊版，刪除舊 secrets 並確認新版本 /health 回傳 {"ok":true,"service":"PICK AI","version":2,"mode":"byok"}。
4. 將公開 Worker 網址（https://pick-ai.xxx.workers.dev）提供給網站維護者，填入根目錄 ai-config.json 的 workerBase。不可填 API key。未設定網址時新版網站保留一般遊戲，AI 停用。正式網站完成部署後，玩家可選服務商、填自己的 API Key、讀取模型、測試連線。
5. 使用者需自行確認 API 帳戶額度及計費。讀取模型及測試連線同樣經代理；模型測試可能產生使用者費用。使用者金鑰僅存當次瀏覽器記憶體；關閉 AI、切換平台、重新載入皆清除。代理會接觸金鑰與提示詞，並轉送指定服務商，不寫入儲存或程式日誌；勿提供敏感提示詞。使用者應使用專案範圍受限的金鑰。
6. 每分鐘 8 次、每天 100 次（兩平台共用，含模型列表與失敗上游嘗試）。UTC 00:00（台灣 08:00）重置。固定時間窗交界可能較密集。CORS 限定 PICK origin，但不是登入驗證；全域額度可被耗盡，免費額度耗盡即暫停 AI。不保證服務可用性，不自動升級。
7. 請勿啟用 Cloudflare 付費方案或外部付費日誌。任何金額風險均以實際服務帳戶方案為準。GitHub Pages 及圖片建置另受各服務免費限制。未經確認不得公開使用無授權圖片。
8. node --test test/core.test.mjs 為模擬測試；真實 Cloudflare 及雙平台需各自驗證。健康端點不代表真實 AI 可用。

## API
POST /openai/generate 或 /gemini/generate，Authorization: Bearer <user key>，JSON {"prompt":"...","model":"..."} → {"items":["..."]}。
GET /openai/models 或 /gemini/models，同樣 Authorization，回傳 {"models":[...]}。
金鑰不得出現在 URL、GitHub、Cloudflare Secrets、localStorage、快取及匯出檔。
