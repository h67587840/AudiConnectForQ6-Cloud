# Audi Smart Vehicle Center V3.0 — 初版整合
以 RS Sport 專案為基礎。新增智慧中心頁籤，保留既有車況、空調、露營、SQLite 行駛與充電分析、五種主題。

## 使用方式
備份既有專案及私有資料目錄。完整 ZIP 解壓後使用 .NET 8 SDK 執行 `dotnet build AudiConnect.Web/AudiConnect.Web.csproj`，先以 `dotnet run --project AudiConnect.Web -- --Audi:Mode=Simulation` 測試 localhost:8080。更新包須覆蓋原 RS Sport 專案相同相對路徑，再重新建置。不要公開反向代理：原專案僅限 loopback，無獨立網頁使用者驗證。PWA 安裝需瀏覽器支援，且不提供離線車況或控制。

## 功能範圍
- 車況總覽、充電成本、家用設備回收期、露營耗電估算、低亮度、全螢幕。
- 既有露營控制不變；功率、電價、容量須自行輸入，估算不保證持續運行。
- 瀏覽器通知與電子圍籬只在頁面開啟且有新鮮車況時運作，無額外 Audi 請求，圍籬中心不落地。門窗/定位警示非防盜系統。
- SQLite 新增 SmartHistory 精簡表，最多 5000 筆，從新版開始累積；重設車輛會一併清除。舊歷史未回填。原有 16 筆完整快照與行駛充電表不變。
- 本地規則式車況分析不是生成式 AI，也不是 SOH 診斷。真實充電排程、外部推播、Home Assistant、家庭情境、多車輛、賽道座艙、電子保養手冊、長期 SOH、SignalR 尚未完成；需要 API 權限或後續開發。現有里程與充電歷史可由原頁籤查看。

## 驗證
Node 語法檢查與原有 test-ui、test-carousel、test-charge-insights、test-trips、test-long-map 通過。test-read-progress 原版及新版均因 mock 缺少 removeAttribute 失敗。瀏覽器導航受環境限制（ERR_BLOCKED_BY_ADMINISTRATOR），未完成端對端測試；本環境未安裝 dotnet SDK，未驗證 C# 編譯或實車。請先以 Simulation 驗證。
