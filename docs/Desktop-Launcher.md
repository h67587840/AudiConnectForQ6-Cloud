# AudiConnect V7.1.1 Windows Launcher

## 開發與啟動（Visual Studio）

1. Windows 開發機安裝 .NET 8 SDK，Visual Studio 勾選「.NET 桌面開發」及「ASP.NET 與網頁程式開發」工作負載。
2. 解壓完整原始碼，開啟 `AudiConnect.sln`，將 `AudiConnect.Launcher` 設為啟始專案。
3. 建議首次選擇 `AudiConnect.Launcher.Simulation` profile，再按 F5；此模式不會聯絡 Audi，使用獨立資料目錄。一般 `AudiConnect.Launcher` profile 使用 Web 專案設定（預設 Live）。不要同時啟動 AudiConnect.Web。
4. Launcher 會啟動子程序 Web Server，等待該程序發出啟動確認後才開啟預設瀏覽器。開發模式會從方案中的 Web 專案取得靜態檔案，避免工作目錄不正確。若已占用 8080，先關閉舊服務後按「啟動服務」。

## 發行（Windows x64）

在方案根目錄的 PowerShell 執行：

```powershell
.\scripts\Publish-Desktop.ps1
```

可指定新輸出目錄與既有 OpenSSL curl 完整目錄：

```powershell
.\scripts\Publish-Desktop.ps1 -OutputDirectory C:\Publish\AudiConnect711 -CurlRoot C:\tools\curl
```

若下載檔案被 Windows 標示為來自網際網路而無法執行腳本，先確認來源與內容，解鎖該腳本（`Unblock-File .\scripts\Publish-Desktop.ps1`），並遵循組織的 PowerShell 執行政策。不要降低整台電腦的執行政策。

預設輸出 `publish-desktop\win-x64`。腳本拒絕覆寫已存在目錄；重發行請指定新路徑。兩個專案均採 Self-contained，不需使用者另外安裝 .NET Runtime 或 IIS。非單檔部署：請壓縮整個輸出資料夾，不可只傳送 exe。發行程式本身不會啟動或呼叫 Audi。

```
publish-desktop/win-x64/
  AudiConnect.exe             ← 使用者雙擊此檔
  （Launcher Runtime DLL 等）
  Web/
    AudiConnect.Web.exe
    appsettings.json
    wwwroot/
    Services/vehicle-fields.json
    tools/curl/               ← 如已提供完整 curl
    （Web Runtime DLL 等）
```

Windows 10 使用既有 Auto/OpenSSL curl 選擇邏輯，Windows 11 Auto 使用原生 HttpClient。腳本會搜尋 `AudiConnect.Web/tools/curl`、`tools/curl`、`C:\tools\curl`，或接受 `-CurlRoot`；找到時複製完整分發套件並驗證 SSL backend。若原設定是預設 `C:\tools\curl\bin\curl.exe` 或空白，發行版會改用相對路徑 `tools/curl/bin/curl.exe`，保留其他自訂設定。原始碼包沒有 curl.exe；使用者必須提供合法且相容的完整分發套件，不要只複製單一 exe。環境變數與自訂設定仍可覆寫。沒有 curl 時 Windows 10 的 Live API 不保證可用。

## 使用者操作

- 雙擊 `AudiConnect.exe`：啟動本機服務，自動開啟 `http://localhost:8080/`。
- 視窗右上角 × 或最小化：隱藏至系統匣，背景服務仍持續運作。關閉瀏覽器也不會停止服務。
- 系統匣雙擊或再次啟動 exe：顯示既有視窗（同 Windows session），不會另啟 Web Server。
- 「開啟運動座艙」：重新開啟預設瀏覽器。
- 「關閉服務並離開」：確認後透過私有 stdin 關閉通知，由 Web Host 正常執行停止流程；等待子程序退出才離開。若仍在停止，請勿強制終止。
- 模擬測試：先停止 Live，從發行目錄 PowerShell 執行 `.\AudiConnect.exe --simulation`。實車／模擬不共用資料，也不能同時占用同一埠。

## 安全與資料

- 維持 loopback-only、固定 8080、原 OAuth callback、CSP、CSRF，不開放網路遠端或新增 HTTP shutdown endpoint。
- 預設資料位置仍是 `%LOCALAPPDATA%\AudiConnect.LiveV2\live`，模擬為 `simulation`。更新前先停止舊服務。禁止把資料庫、登入 token、DPAPI keys 或 VIN 放進發行檔。Windows 使用同一帳號可沿用原資料。
- Launcher 不保存 Web 子程序原始輸出，避免額外儲存 OAuth 或車況診斷資訊；啟動失敗可用原 Web 專案單獨啟動查看診斷。
- 停止服務會停止背景智慧露營；即使程序正常退出，也不保證車端關閉空調。Windows 關機、斷電或強制終止可能中斷清理。請直接在車旁或原廠 App 確認，不依賴本工具作無人監控或照護用途。
- .NET 8 保留是為了與 V7.1.0 相容；原專案已有停止支援提醒，後續建議升級受支援的 .NET 版本並重新測試。

## 驗收（需在 Windows 上進行）

1. F5 模擬模式，確認 Launcher 狀態、瀏覽器自動開啟與頁尾 v7.1.1。
2. 發行後以不同工作目錄的桌面捷徑開啟，確認靜態檔及 API 正常載入。
3. 再雙擊 exe，確認僅原視窗被喚回；最小化、×、系統匣及重新開啟瀏覽器正常。
4. 停止服務並離開，確認 8080 已釋放；先以另一服務占用 8080，再啟動確認清楚提示而不打開其他網站。
5. 分別測試 Win10 可攜 curl 與 Win11 native，再在車旁進行實車操作測試。

本次交付為原始碼及發行腳本，不是已編譯的 Windows 執行檔。本環境無 .NET SDK 與 Windows，未執行 WinForms 或實車驗證。
