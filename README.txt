PICK V16 — 圖片補齊／發布候選版（非全量完成）

題庫 1,591：已登錄固定外部網址 91 筆（實際 19 個不同網址，專輯封面可共用），原有食物插圖與旗幟 298 筆，缺原圖網址 1,202 筆。這次新增 72 筆對應，不代表全部已取得或核實。網頁工具成功回傳部分人物圖片；本機環境不能對外完整執行網路檢查，所有 91 筆仍需 CI HTTP 檢查。所有選項保留原有備用插圖。未完成的圖不會用其他人物或作品的圖冒充。

部署：解壓本 ZIP，一次上傳全部檔案（包括 .github、tools、icons）至原 GitHub repository main 分支根目錄，Settings > Pages > Source 選 GitHub Actions。Actions 選 PICK - 建立圖片索引及部署，再 Run workflow。預設只在全部需要原圖的項目具有網址且 HTTP 圖片檢查全過時部署，否則保留原站並在 Actions Artifacts > PICK-image-index 中提供 coverage.json、image-status.csv、missing-images.csv、unverified-images.csv。若要先部署測試版，手動 Run workflow 並勾 Allow preview deployment with missing or unverified images。無需 AI API 金鑰或自己下載圖片。Actions 工作流程需實際在 GitHub 上執行；本次未執行外部 CI。即使 HTTP 檢查通過，也不是人工確認圖像內容及使用授權，正式公開前仍需確認。

來源：Wikimedia Commons（人像及作者/授權）、MusicBrainz 和 Cover Art Archive（依藝人及專輯曲目）、Jikan/MyAnimeList（依作品 ID 及標題）。自動比對不做模糊配圖，缺件保留插圖。外部連結可能變更。檢查程式只讀取圖片開頭少量位元組，不儲存圖檔。遊戲仍保留 PWA 快取、音樂、API、AI 對話及本機題庫等 V15 既有功能；本版本只改圖片索引、建置與檢查規則。直接打開 HTML 預覽只會使用內建索引；預覽不代表 1,591 筆原圖已完成。

注意：GitHub Pages 為靜態網站，AI 代理需另外設定；直連僅個人測試且有金鑰暴露風險。圖片不需 AI 金鑰。第三方封面/海報未取得公開使用授權；免責聲明不能取代授權。若尚未取得授權請關閉相關圖片或排除項目。更新前請匯出個人題庫備份。


PICK V17 — 免費智慧生成（本機）
首頁、主題庫與新增主題表單支援智慧生成；既有主題編輯器可智慧換一組。40 個主題群組（30 個新群組、720 個新增選項、120 個題目模板），每次產生 16 個選項。探索模式避開最近三個主題群組，最多保留 40 次生成記錄；個人化模式依已完成對戰調整抽取權重。資料僅於瀏覽器本機保存，不呼叫 AI API 或 Cloudflare。新選項可能使用備援插圖，非全部具專屬原圖。AI 模式不變。
測試：node --test tools/test-smart-engine.mjs。Pages 打包包含 smart-engine.js；正式部署仍須通過原有圖片檢查門檻。圖片索引建置成功不等於部署成功，請確認 deploy job 結果。

手動預覽部署：Actions > PICK - 建立圖片索引及部署 > Run workflow；同時勾選 deploy_site 與 allow_preview_deployment 才會在圖片未完整時發布至現有 Pages 網址。兩項預設皆關閉；若只勾 deploy_site，維持原有完整圖片門檻。預覽仍會建立及檢查索引，不代表外部圖檔內容與授權已審核。此操作會更新公開網站，請僅於適合公開測試時使用。
