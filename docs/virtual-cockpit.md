# Virtual Cockpit 數位座艙主題

本次 UI 更新不變更 C#、API 路徑、OAuth、資料庫、控制權限或空調／露營控制流程。

- `wwwroot/index.html`：新增座艙總覽與主題選項。
- `wwwroot/cockpit.css`：獨立座艙樣式與響應式排版。
- `wwwroot/cockpit.js`：唯讀渲染既有車況，無新增網路請求。
- `wwwroot/site.css`：沿用暗色基礎變數。
- `wwwroot/theme.js`：新增 cockpit，初次使用預設為 cockpit；保留舊有本機主題偏好。
- `wwwroot/app.js`：在既有 render 中呼叫座艙渲染函式。

使用方式：解壓縮後以 Visual Studio 開啟 AudiConnect.sln，使用原本的設定啟動 AudiConnect.Web。舊使用者可在右上角帳號選單切換「數位座艙」。如需更新既有專案，備份後將以上六個檔案覆蓋至原本的 AudiConnect.Web/wwwroot，並重新整理瀏覽器（必要時 Ctrl+F5）。保留使用者原本的 appsettings、私有資料目錄和授權資料。

測試：Node 原有 test-ui.mjs 通過。Chromium 離線展示測試 1440、1024、768、390、320px 寬度、頁籤連動、舊資料標示及控制停用；未在本環境建置 .NET 8 或連線 Audi 實車。
