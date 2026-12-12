# V8.0 壓縮與發行說明

沿用 V7.8.3 Full／Lite 高壓縮建置方式；V7.8.4 首頁露營狀態顯示保留；V8.0 僅統一發行版號。

| 模式 | .NET 發行方式 | 暫存目錄 | 安裝檔 |
|---|---|---|---|
| Full（預設） | Self-contained | installer/stage-full | AudiConnect_V8.0_Full_Setup.exe |
| Lite | Framework-dependent | installer/stage-lite | AudiConnect_V8.0_Lite_Setup.exe |

```cmd
Build-Setup.cmd "C:\tools\curl" Full
Build-Setup.cmd "C:\tools\curl" Lite
```

兩種模式都整合完整 portable curl 與授權文件。未採用 trimming、UPX、單一檔案或刪減 Runtime DLL。LZMA2 ultra64、固實壓縮、單一區塊執行緒與獨立壓縮程序有助壓縮，建置時間及記憶體需求可能增加。原先的 Full 為約 87 MB，新包大小需實測，不承諾特定壓縮率。

已建置暫存目錄可單獨重新打包（先移走同名輸出）：

```cmd
"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" "installer\AudiConnect.iss"
"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" /DLiteBuild=1 "installer\AudiConnect.iss"
```

Lite 安裝時檢查已登錄的 x64 .NET 路徑及預設 Program Files\dotnet 目錄，尋找穩定的 8.0.x `Microsoft.NETCore.App`、`Microsoft.WindowsDesktop.App`、`Microsoft.AspNetCore.App` 檔案。若缺少便停止安裝並可開啟 Microsoft 官方下載頁面（不自動下載或提升權限）。自訂未登錄的 runtime 路徑不保證通過檢查；請使用標準安裝或 Full。

可在 CMD 執行 `dotnet --list-runtimes` 核對 x64 Runtime。請參考 https://dotnet.microsoft.com/download/dotnet/8.0 。.NET 8 已終止支援，建議另行升級。

Full 保持原 AppId `AudiConnect.Desktop` 與原預設安裝目錄，Lite 使用獨立 AppId、目錄及捷徑，避免 Full 與 Lite 交叉覆蓋留下 DLL。兩者使用原有相同資料位置與同一埠／mutex，不能同時運行；切換前應停止程式、備份資料及設定，確認新版本可運作後再移除不需要的版本。兩者各自保留安裝目錄的 appsettings.json。

驗證建議：在 Windows 建置兩種模式；在無 Runtime 的乾淨 Windows 10/11 x64 測 Full；測 Lite 缺 Runtime 時停止、安裝所需 Runtime 後成功；用 `AudiConnect.exe --simulation` 測網頁、資料存取與 Launcher；檢查 curl 版本、安裝檔版本與升級。此包僅完成靜態驗證，未執行 Windows 安裝器或實車控制。

參考： https://jrsoftware.org/ishelp/topic_setup_compression.htm 、https://jrsoftware.org/ishelp/topic_setup_lzmanumblockthreads.htm 、https://learn.microsoft.com/dotnet/core/install/how-to-detect-installed-versions 。
