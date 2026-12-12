# 移植對照及驗收狀態

| 原始程式 | C# 對應 | 注意事項 |
|---|---|---|
| market.py / auth0.py | AudiProtocol.cs / LoginFlow.cs | TW only, published client ID, PKCE S256, callback state/cookie, 不自動登入 |
| token_session.py / token_store.py | TokenVault / PrivateData | Data Protection 加密；單程序獨佔、pending marker、原子覆寫；跨程序、電源故障持久性未驗證 |
| backend.py / telemetry.py | LiveBackend / FieldRegistry | 四個 GET、部分資料、allowlist；不保存 raw；部分欄位顯示與原版不同 |
| vehicle_fields.py | vehicle-fields.json / FieldRegistry | 從原始 registry 擷取；自由文字刻意不顯示；未移植全部 evidence/quality metadata |
| vehicle.py / controller.py / service.py | VehicleCoordinator | 單一 worker、限時輪詢、取消、剩餘時間接續；沒有完整移植原版所有狀態及單次 STOP 前置讀取、持久化 timestamp watermark 的所有邊界條件 |
| operations.py | Ledger | SQLite request ID 去重、未完成操作不恢復；不完全等同原版多 principal／MCP scope |
| account_reset.py | VehicleCoordinator.Reset | 閒置時清除；未移植完整 crash-recovery marker |
| web.py / dashboard.html | Program.cs / wwwroot | Minimal API、原生 HTML/CSS/JS；限定 localhost |
| simulation.py | SimulatedBackend | 縮短週期便於人工測試；不是原版 FakeClock 全套重現 |
| test_*.py | Python 歷史備份 ZIP 中的 reference/python + AudiConnect.Tests | 原始測試作參考，C# 是部分重寫，不是全部 pytest 測試的等價移植 |
| mcp_*.py | 未移植 | 後續功能，不提供假的 /mcp 端點 |

## 上線前必要工作
- dotnet restore/build/run、C# 離線測試全數通過，確認 Windows、Linux 檔案權限與單程序鎖。
- 補齊原始回歸測試（舊/未來時間戳、同時間矛盾值、網路中斷、token 輪替故障、服務休眠、停止競態、短週期與取消、重啟 recovery）；C# 初版尚未宣稱通過。
- 以車主授權測試 Q6：官方瀏覽器登入、Token 更新、讀取、請車更新，逐項確認。後續短時間受監督的 START/STOP、跨週期、最終 OFF、低電量測試獨立記錄。
- 原始 Python 版本只確認台灣 A6 Avant e-tron，不能推論 Q6 相容。不要為了登入繞過原廠授權限制。

## Live v2
- 目標 net8.0、SQLite 8.0.34、預設 Live（唯讀起步）、淺色分組 UI，獨立模擬 launch profile。
- IIS 只提供 localhost 站台部署設定與文件，尚未實際部署。新增本輪剩餘時間、同 timestamp SOC 衝突失效、露營中的 recovery flag 保留；仍未證明全部原版邊界條件等價。
- .NET 8 自 2026-11-10 停止支援；依使用者指定維持版本，不宜公網正式使用。
