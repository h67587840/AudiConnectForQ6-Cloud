# Windows IIS 本機部署（Live v2）

僅在自己控制的 Windows 電腦，以 localhost:8080 操作。因 OAuth redirect 固定為 `http://localhost:8080/myaudi-callback`，瀏覽器需位於同一主機。不要將 IIS 站台直接開放至公網或以反向代理繞過 loopback 限制。若未來需跨裝置，需另設計驗證、HTTPS、網路存取控制及 OAuth 回呼流程。

.NET 8 已於 2026-11-10 終止支援。本版依指定保留 net8.0，建議升級後再作正式長期使用。Microsoft 文件：
- https://learn.microsoft.com/zh-tw/aspnet/core/host-and-deploy/iis/?view=aspnetcore-8.0
- https://dotnet.microsoft.com/zh-tw/platform/support/policy/dotnet-core

## 發布與建置

1. 安裝 IIS、ASP.NET Core 8 Hosting Bundle（應先安裝 IIS；若順序相反，修復 Hosting Bundle）。安裝後依微軟指引重啟 IIS/WAS。使用最新版的 .NET 8 最終修補版，仍屬停止支援版本。
2. Visual Studio 選 AudiConnect.Web → 發行 → `IIS-Folder`，或在根目錄執行 `powershell -File .\scripts\Publish-IIS.ps1`。腳本先 restore、build、run 離線測試，成功才 publish，不會更改 IIS 或啟用實車指令。
3. 將發布檔案放到例如 `C:\inetpub\AudiConnect`，確認包含 `web.config`、DLL、`Services\vehicle-fields.json`、`wwwroot`。不要把整份開發原始碼或私密資料當作站台根目錄。
4. 新建專用集區 `AudiConnect`：No Managed Code、Integrated、ApplicationPoolIdentity、Enable 32-bit Applications=False、Maximum Worker Processes=1、Load User Profile=True。部署使用 in-process hosting。
5. 新增獨立網站 `AudiConnect`，實體目錄指向發布位置。Binding：HTTP、IP `127.0.0.1`、Port `8080`、Host name `localhost`。若需 127.0.0.1 網址可另建對應本機 binding；OAuth 登入一律使用 localhost。不要使用 All Unassigned。停止同埠 Visual Studio/Kestrel。IIS 僅需 Anonymous Authentication；不得開放給不受信任的本機使用者。
6. 私密資料建立於站台外，例如 `C:\ProgramData\AudiConnect.LiveV2`。僅 Administrator、SYSTEM、專用集區身分具必要權限，避免 Users/Everyone 存取。確認目錄與父層無不受信任使用者可寫入、無 junction/reparse point。以管理員建立後依實際 ACL 檢查及授權，例如：

```powershell
New-Item -ItemType Directory -Force C:\ProgramData\AudiConnect.LiveV2
icacls C:\ProgramData\AudiConnect.LiveV2 /inheritance:r
icacls C:\ProgramData\AudiConnect.LiveV2 /grant:r 'SYSTEM:(OI)(CI)F' 'BUILTIN\Administrators:(OI)(CI)F' 'IIS AppPool\AudiConnect:(OI)(CI)M'
```

非英文 Windows 若群組名稱不同，請以本機管理工具或 SID 設定並檢查 ACL。站台發布目錄只需讀取/執行權限，不要授予集區任意寫入權限。修改發布目錄的 `appsettings.json`，設 `Audi:DataDirectory` 為 `C:\\ProgramData\\AudiConnect.LiveV2`（JSON 反斜線需跳脫），`Mode=Live`；若先做唯讀測試，可暫設 `EnableLiveControls=false`（V6.3 發布檔預設 true）。設定後重啟；資料檔位於 `live`。不同 Windows 身分的 DPAPI 金鑰不能直接搬用，IIS 上請重新登入。不要共享 Visual Studio 的 token 或舊 Python volume。
7. IIS 網站 Logging：建議關閉該站台日誌，或移除 URI Query、Cookie 等可能含秘密欄位；停用 Failed Request Tracing、stdout logging、任何記錄 request header/body/query 的代理與診斷工具。特別是 OAuth callback 可能帶 authorization code。不可在日誌中收集回呼、VIN 或 token。
8. 從同一主機瀏覽 `http://localhost:8080/health` 應為 `{ok:true, mode:"Live"}`（JSON 實際大小寫見執行結果）。再開首頁設定 VIN，登入 Audi，先測唯讀資料。

## 背景服務運作

IIS 站台依需求調整 Application Pool：Start Mode AlwaysRunning、Idle Time-out 0、Regular Time Interval 0、Disable Overlapped Recycle=True、Maximum Worker Processes=1。若啟用 Application Initialization，可設定網站 Preload Enabled=True。建議集區 Shutdown Time Limit 00:03:30，應與 ASP.NET Core 的 180 秒停止設定配合；任何 OS、IIS、ANCM 強制終止仍可能截斷停止確認。不得承諾持續空調或最後 OFF。

更新、回收、關站或備份前，先停止露營、直接確認車端 OFF，等待服務閒置；停止站台與集區後再更新。切勿同時啟動第二個使用相同資料目錄的服務。重新啟動不恢復會話。

V6.3 預設 `EnableLiveControls=true`，如先前設定唯讀，完成編譯、離線與車況讀取測試後，可改為 true 並重啟。第一次請在車旁進行短時間實車測試；不應依賴此未驗證版本無人使用。操作失敗或逾時，直接透過原廠 App 或車內確認，不自行重送。

## 驗證限制

本次無 Windows/IIS 或 .NET SDK，未執行此部署步驟。若出現 500.30，先確認 Hosting Bundle、位元數、資料目錄 ACL、Load User Profile、Runtime 版本及 8080 binding；查錯時不要記錄回呼 URL、token 或原始 Audi 回應。Live 模式不會自動回退至 Simulation。
