# 雲端 Linux 主機部署指南（24 小時免開家裡電腦）

本指南適用 **Ubuntu 22.04 / 24.04**（包含 **Google Cloud `e2-micro`**、**Oracle Cloud Always Free** 或任何支援 Docker 的 Linux 主機），完成後可達成：
- 家裡電腦完全關機，iPhone 依然 24 小時免開 VPN 隨時連線
- 智慧露營 3.0 雲端穩定常駐，不中斷
- 所有資料（SQLite 紀錄、Audi Token、S-PIN、遠端密碼雜湊）保存在主機 `./data` 目錄

---

## 步驟一：建立免費 Ubuntu 雲端主機（二選一）

### 選項 A：Google Cloud（開機最快、不缺貨）
> ⚠️ **費用提醒**：`e2-micro`（`us-west1` / `us-central1` / `us-east1`）+ `30 GB Standard persistent disk` 屬永久免費額度，但 **外部 IPv4 位址在 90 天 US$300 新手試用期結束後會按時收費（約 US$3.6/月）**。90 天試用期滿不會自動扣款，可先放心體驗再決定是否續用。

1. 前往 [Google Cloud Compute Engine](https://console.cloud.google.com/compute/instances) 點 **Create Instance**。
2. 確認設定：
   - **Name**：`audi-cloud`
   - **Region**：`us-west1`（Oregon）、`us-central1`（Iowa）或 `us-east1`（South Carolina）
   - **Machine type**：Series 選 `E2` → **`e2-micro`**
   - **OS and storage**（點 Change）：選 **Ubuntu 24.04 LTS**，硬碟類型務必從 Balanced 改成 **`Standard persistent disk`**、容量 **30 GB**。
   - **Firewall**：不需勾選 HTTP / HTTPS（走 Tailscale Funnel 不需對外開埠）。
3. 建立後點主機右側的 **「SSH」** 按鈕開啟網頁終端機。

### 選項 B：Oracle Cloud Always Free（外部 IPv4 也永久免費，但熱門區域常缺貨）
1. 前往 [Oracle Cloud Free Tier](https://www.oracle.com/cloud/free/) 註冊帳號（建議選 Tokyo / Singapore）。
2. 建立 **Canonical Ubuntu 24.04**，Shape 選標示 `Always Free-eligible` 的 **`VM.Standard.A1.Flex`（ARM）** 或 **`VM.Standard.E2.1.Micro`（AMD）**。
3. 確認選用 **Public subnet** 並開啟 **Assign a public IPv4 address**，下載保存 `.key` SSH 私鑰，不需要額外開 8080/443 安全規則。

---

## 步驟二：一鍵安裝 Docker、Tailscale 與 AudiConnect

在雲端主機的終端機貼上執行：

```bash
sudo apt-get update && sudo apt-get install -y git curl python3
git clone https://github.com/h67587840/AudiConnectForQ6-Cloud.git
cd AudiConnectForQ6-Cloud
chmod +x deploy/oracle-cloud/setup.sh
./deploy/oracle-cloud/setup.sh
```

執行過程中會有 **3 個互動步驟**：
1. **登入 Tailscale**：畫面印出 `https://login.tailscale.com/a/...` 時，用瀏覽器點開登入你自己的免費 Tailscale 帳號（若完成授權後終端機沒繼續往下跑，按 `Ctrl+C` 再執行一次 `./deploy/oracle-cloud/setup.sh` 即可接續）。
2. **設定手機遠端密碼**：建置 Docker 映像檔（`e2-micro` 約需 3–10 分鐘）後，依提示輸入至少 8 碼的遠端存取密碼（輸入時不會顯示字元，輸入完按 Enter 再確認一次）。
3. **開啟 Funnel**：若你的 Tailscale 帳號尚未啟用過 Funnel，畫面會印出 `https://login.tailscale.com/f/funnel?...` 連結，點開按下 **Enable Funnel** 即可完成。

完成後畫面會印出你的專屬手機網址：`https://<你的主機名>.tailxxxxxx.ts.net/`。

---

## 步驟三：完成初次 Audi 官方登入與 S-PIN 設定（只需做一次）

因為 Audi 原廠 OAuth 登入回呼網址固定為 `http://localhost:8080/myaudi-callback`，請在**你的個人電腦**開啟一條暫時性 SSH 通道（若本機電腦也有跑 8080 服務請先暫停）：

> **條件**：個人電腦也需有安裝並登入同一個 Tailscale 帳號（用完即可關閉通道）。

```powershell
ssh -N -L 127.0.0.1:8080:127.0.0.1:8080 <雲端Linux帳號>@<雲端主機Tailscale名稱>
```
*(例如：`ssh -N -L 127.0.0.1:8080:127.0.0.1:8080 ubuntu@audi-cloud`，或改用雲端公網 IP 加上 `-i <私鑰>`)*

通道保持開啟期間，在**個人電腦瀏覽器**打開 **http://localhost:8080/**：
1. 輸入 17 碼 **VIN** → 按 **登入 Audi**，在 Audi 官方頁面完成授權
2. 設定 4 位數 **S-PIN** 並確認進入座艙看到車況
3. 完成後**關掉這個 SSH 通道視窗**即可！

---

## 步驟四：在 iPhone 上開啟與加入主畫面

1. 確認 iPhone 可以**關閉 Tailscale（完全不用開 VPN）**。
2. 用 iPhone **Safari** 開啟步驟二最後印出的網址：`https://<你的主機名>.tailxxxxxx.ts.net/`。
3. 輸入你設定的遠端存取密碼（建議存進 iPhone Face ID 鑰匙圈，驗證一次可保持 30 天免重登）。
4. 進入座艙後，點 Safari 下方 **「分享」→「加入主畫面」**，以後直接點桌面圖示即可 24 小時控車！

---

## 常用維護指令（在雲端主機內執行）

```bash
cd ~/AudiConnectForQ6-Cloud

# 查看運作紀錄
sudo docker compose logs -f --tail 50

# 修改 iPhone 遠端密碼（同時強制登出所有舊手機）
printf '%s\n' '你的新密碼' | sudo docker compose run --rm -T audiconnect --set-remote-password

# 暫時關閉外網 Funnel（改回僅 Tailnet 內網）
sudo tailscale funnel --https=443 off

# 更新程式碼並重建容器
git pull && sudo docker compose up -d --build
```
