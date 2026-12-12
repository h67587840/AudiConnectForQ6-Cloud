# AudiConnect V8.0 — Q6 e-tron 手機遠端與雲端部署版

台灣 Audi Q6 e-tron 車輛管理工具（ASP.NET Core 8 + SQLite + 原生 Web UI），在原版 `AudiConnect V8.0` 基礎上擴充：
- **iPhone 免開 VPN 安全存取**：整合 Tailscale Serve / Funnel 與內建 **PBKDF2 60 萬次密碼閘門**（`__Host-audi_gate` 加密 Cookie、支援 Face ID 鑰匙圈記憶、連續錯誤自動鎖定防暴力破解）。
- **Linux 雲端跨平台支援**：將 S-PIN 加密由 Windows-only DPAPI 擴充為同時支援 Linux `DataProtection`（`0600` 檔案權限），可完整部署至 Ubuntu Docker 24 小時常駐，**家裡電腦關機手機照樣能用**。
- **單車單帳號架構**：每位車主請**各自架設屬於自己的獨立實例**，切勿與他人共用同一網址。

> **安全與免責提醒**
> - 本程式為非官方工具，能讀取車況與發送空調／門鎖／尋車指令，請務必自行架設並妥善保管密碼與資料目錄。
> - 不要在未經密碼閘門或存取控制的環境直接將 8080 埠暴露於公網。
> - 智慧露營 3.0 依賴雲端或主機持續連線，不能作為人員或寵物留置車內的唯一安全保障；異常時請在車旁或原廠 App 確認實際狀態。

---

## 方案比較：你適合哪一種架設方式？

| 方案 | 電腦關機還能用？ | iPhone 要開 VPN 嗎？ | 適合對象 |
| :--- | :---: | :---: | :--- |
| **方案 A：雲端 Linux 主機（Docker + Tailscale Funnel）** ⭐ | ✅ 24 小時運作 | ❌ **不用**（Safari / 加入主畫面直開） | 想隨時用 iPhone 控車、家裡不想開電腦 |
| **方案 B：Windows 電腦本機執行 + Tailscale** | ❌ 電腦需開機 | 可選（Serve 要開 / Funnel 免開） | 只想在家裡桌機或筆電上順便給手機用 |

---

## 🚀 方案 A：雲端 Linux 主機一鍵架設步驟（推薦）

詳細步驟亦可參考 [deploy/oracle-cloud/README.md](deploy/oracle-cloud/README.md)。

### 第 1 步：準備一台免費 Ubuntu 雲端主機與免費 Tailscale 帳號
1. 先註冊一個免費的 [Tailscale 帳號](https://tailscale.com/)。
2. 開一台 **Ubuntu 22.04 / 24.04** 雲端主機（**不需要開 8080 / 443 防火牆埠**）：
   - **Google Cloud Always Free（開機最快）**：選 `us-west1` / `us-central1` / `us-east1`、規格 `e2-micro`、作業系統 `Ubuntu 24.04 LTS`、硬碟類型務必改成 **`Standard persistent disk`（30 GB）**。
     *(註：Google Cloud 免費帳號前 90 天試用金為 NT$0 且到期不自動扣款，但 90 天後若升級續用，外部 IPv4 位址約 NT$115/月。)*
   - **Oracle Cloud Always Free（外部 IPv4 也永久免費）**：選 `Canonical Ubuntu 24.04`，規格選標有 `Always Free-eligible` 的 `VM.Standard.A1.Flex` 或 `VM.Standard.E2.1.Micro`（熱門機房可能暫時缺貨）。

### 第 2 步：在雲端主機一鍵安裝與啟動
連進雲端主機的 SSH 終端機，依序貼上以下指令：

```bash
sudo apt-get update && sudo apt-get install -y git curl python3
git clone https://github.com/h67587840/AudiConnectForQ6-Cloud.git
cd AudiConnectForQ6-Cloud
chmod +x deploy/oracle-cloud/setup.sh
./deploy/oracle-cloud/setup.sh
```

腳本會自動完成建立 2 GB swap、安裝 Docker 與 Tailscale、建置映像檔並啟動服務。執行中只需配合 3 個提示：
1. **登入 Tailscale**：點開終端機印出的 `https://login.tailscale.com/a/...` 連結登入（若登入完畫面停住沒往下跑，按 `Ctrl+C` 再重新執行 `./deploy/oracle-cloud/setup.sh` 就會接續）。
2. **設定 iPhone 遠端存取密碼**：輸入至少 8 碼的自訂密碼並再次確認（輸入時不會顯示字元）。
3. **啟用 Funnel**：若出現 `https://login.tailscale.com/f/funnel?...` 連結，點開按下 **Enable Funnel** 即可。

完成後畫面會印出你的專屬網址：`https://<你的主機名>.tailxxxxxx.ts.net/`。

### 第 3 步：完成唯一一次 Audi 官方登入與 S-PIN 設定
因為 Audi 原廠 OAuth 登入回呼固定是 `http://localhost:8080/myaudi-callback`，請在**你自己的電腦**開一條暫時性 SSH 通道連進雲端主機（電腦端先安裝並登入同一個 Tailscale 帳號）：

```powershell
ssh -N -L 127.0.0.1:8080:127.0.0.1:8080 <雲端使用者名稱>@<雲端主機Tailscale名稱>
```
*(若使用一般 SSH 金鑰則執行：`ssh -i <私鑰路徑> -L 8080:127.0.0.1:8080 <雲端使用者>@<雲端IP>`)*

保持終端機開啟，在**個人電腦瀏覽器**打開 **http://localhost:8080/**：
1. 輸入 17 碼 **VIN** → 點 **登入 Audi** 完成官方授權
2. 設定 4 位數 **S-PIN** 並確認進入座艙看到車況
3. 完成後**關掉 SSH 通道視窗**即可！

### 第 4 步：在 iPhone 上加入主畫面（完成！）
1. iPhone **不用開 Tailscale VPN**，直接用 Safari 開啟 `https://<你的主機名>.tailxxxxxx.ts.net/`。
2. 輸入你在第 2 步設定的密碼，並讓 iPhone **鑰匙圈 / Face ID 記住密碼**（一次登入可維持 30 天免重登）。
3. 點 Safari 下方 **「分享」→「加入主畫面」**，之後就像獨立 App 一樣隨時一鍵控車！

---

## 💻 方案 B：Windows 本機執行（僅供本機或同 Tailscale 帳號使用）

1. 安裝 [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0)。
2. 下載並啟動：
   ```powershell
   git clone https://github.com/h67587840/AudiConnectForQ6-Cloud.git
   cd AudiConnectForQ6-Cloud
   dotnet restore AudiConnect.sln
   dotnet build AudiConnect.sln -c Release
   dotnet run --project AudiConnect.Web --launch-profile AudiConnect.Live
   ```
3. 在電腦瀏覽器開啟 `http://localhost:8080/` 完成 VIN 與 Audi 登入。
4. 若要讓自己的 iPhone 透過 Tailscale Serve / Funnel 連入這台 Windows 電腦：
   - 修改 `AudiConnect.Web/appsettings.json`：
     - `Audi.Tailscale.AllowedHost`：填入你的電腦 `.ts.net` 網域（可用 `tailscale status` 查看）
     - `Audi.Tailscale.AllowedUserLogin`：填入你的 Tailscale 登入 Email
     - `Audi.Tailscale.EnableFunnelAuth`：若要免開 VPN 走 Funnel 設為 `true`（僅用 Tailscale 內網 Serve 可維持 `false`）
     - `AllowedHosts`：加上你的 `.ts.net` 網域（以 `;` 分隔）
   - 若啟用 Funnel，執行以下指令設定遠端密碼並開啟 Funnel：
     ```powershell
     echo "你的8碼以上密碼" | dotnet run --project AudiConnect.Web -c Release -- --set-remote-password
     tailscale funnel --bg http://127.0.0.1:8080
     ```

---

## 🔧 雲端主機常用維護指令

```bash
cd ~/AudiConnectForQ6-Cloud

# 查看服務紀錄
sudo docker compose logs -f --tail 50

# 重設 iPhone 遠端存取密碼（更改後會立即登出所有已登入的手機）
printf '%s\n' '你的新密碼' | sudo docker compose run --rm -T audiconnect --set-remote-password

# 暫時停用外網存取（改回僅 Tailscale 內網）
sudo tailscale funnel --https=443 off

# 更新程式並重新部署
git pull && sudo docker compose up -d --build
```

---

## 專案授權與資料目錄說明

- 原有使用者資料保存於專案外的 `AudiConnect.LiveV2`（Windows `AppData\Local`）或雲端的 `./data`（容器內 `/data`），包含加密後的 VIN、OAuth Token、S-PIN、SQLite 車況資料庫與 `remote-auth.json` 密碼雜湊；**切勿分享這些資料夾**。
- 原專案授權與第三方授權聲明保留於 [LICENSE](LICENSE)、[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 與 [LICENSES/](LICENSES/)。
- 本專案為從本機開發環境整理之原始碼與部署範本，不含預編譯安裝檔；如需建置 Windows 安裝檔請參閱 [docs/Release-Packaging.md](docs/Release-Packaging.md)。
