# PICK AI 安全代理（OpenAI + Gemini）

此後端與既有 PICK V16 的 API 代理介面相容，POST JSON {"prompt":"..."}，回傳 {"items":["..."]}。不須修改 GitHub Pages 網址，也不需要把 AI 金鑰放在 GitHub 或前端。

## 部署（Cloudflare Workers Builds）

1. 登入 https://dash.cloudflare.com/ ，Workers & Pages → Create application → Import a repository（GitHub）。選 iii340473/pick、main。
2. Worker 名稱 pick-ai；Root directory 填 ai-worker；Build command 留空；Deploy command 填 npx wrangler deploy。不要選 Pages。Wrangler 設定已包含 SQLite Durable Object 配置。
3. 初次部署後，在 Worker Settings → Variables and Secrets 以 Secret 類型新增 OPENAI_API_KEY、GEMINI_API_KEY、PICK_ACCESS_TOKEN。存取碼請用密碼管理器產生 32–64 字元隨機字串，與 API 金鑰不同。未設存取碼、金鑰或配額 binding 時拒絕付費請求。
4. API 金鑰在 https://platform.openai.com/api-keys 與 https://aistudio.google.com/apikey 建立。請勿把金鑰貼入聊天、GitHub、前端或普通變數。
5. 部署後開啟 Worker 的 /health，應收到 {"ok":true,"service":"PICK AI","version":1}。這只驗證 Worker 可達，不代表 AI 連線成功。
6. PICK 網站 → AI 設定 → 串接 AI → API 代理，代理網址填 Worker 的 /openai/generate 或 /gemini/generate，代理存取碼填 PICK_ACCESS_TOKEN，再按連線。切換平台時改網址後重新連線。不要在直接 OpenAI/Gemini 選項填金鑰。
7. 分別測試連線、創立主題、多輪對話、加入題庫。關掉 AI 後原遊戲仍可使用。

## 安全與費用

- 固定上游網址、伺服器選模型、強制存取碼；CORS 僅允許 https://iii340473.github.io（注意同源下其他路徑也屬此 origin，CORS 並非身份驗證）。
- 預設兩個平台共用每 UTC 分鐘 8 次、每天 100 次（台灣時間早上 8 點重置）。所有發往上游的嘗試均計入；固定時間窗可能在交界瞬間較密集。以 Durable Object 儲存全域計數，失效則拒絕請求。
- 請求 JSON 最大 64 KiB，prompt 最多 16,000 UTF-16 code units，上游輸出限制 4096 tokens、60 秒逾時，不自動重試或切換付費平台。
- OPENAI_MODEL / GEMINI_MODEL 可在 Wrangler 設定修改，預設 gpt-4.1-mini / gemini-2.5-flash；實際可用性以帳號為準。
- 此為私人/受邀測試用，共用存取碼不是公開會員登入。若公開使用，須先改為個別身份驗證、使用者配額及防濫用；不要公開存取碼。若外洩，立即輪替。
- 請在兩家 API 平台另設預算、用量警示、可用額度。請求限制不是金額保證。Cloudflare 亦有自身使用限制與可能費用。
- Worker 不記錄 prompt 或金鑰，關閉 Worker observability；上游服務仍依各自資料政策處理請求。不要提交敏感資料。
- 本地測試：node --test test/core.test.mjs。真實雲端部署、Durable Object 並發及真實金鑰仍須驗證。
