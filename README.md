# CSRF & SSRF Playground

以 DemoBank 教學銀行與 LuckyPop 領獎網站，練習辨識瀏覽器及伺服器發出請求的差別。Python Flask、SQLite、Waitress；支援 Windows PowerShell 及 Ubuntu，無需 Docker。

- **CSRF**：銀行轉帳與獨立領獎網站，比較 Token、Origin、SameSite。
- **受限本機 HTTP 實驗**：銀行的交易憑證匯入，真正向收據服務或模擬內部報表服務發送 HTTP，顯示接收端請求紀錄與防護結果。
- 支援帳號註冊／登入，每個新帳戶初始 NT$5,000 虛擬餘額。
- 管理員可管理帳戶、查看餘額、修改密碼與重置實驗資料。

本儲存庫可獨立執行，不依賴原整合版專案。全部帳號、帳款與報表皆供教學使用，不接真實金融服務。HTTP 實驗只連兩個登記的 loopback 服務，不是任意 URL 代理。

## 1. Windows：本機快速開始

需要 Python 3.10+；使用 clone 指令時另需 Git，也可從 GitHub 的 Code → Download ZIP 下載並解壓縮。

```powershell
git clone https://github.com/PonyWeng/CSRF-SSRF-Playground.git
cd CSRF-SSRF-Playground
.\Start-Lab.cmd
```

或在檔案總管雙擊 **Start-Lab.cmd**。第一次會自動建立 `.venv`、安裝 `requirements.txt`、產生 `.env` 與初始帳戶，再背景啟動四個服務並開啟銀行及領獎頁。第一次安裝需要網路；本機練習不需 cloudflared。

不需啟用 Conda，也不需手動啟用虛擬環境。腳本會尋找 PATH、Anaconda／Miniconda 及一般 Python 安裝路徑。

| 功能 | 本機入口 |
|---|---|
| CSRF 銀行 | http://bank.localhost:5000 |
| 領獎網站 | http://evil.bank.localhost:5001/playground |
| SSRF 憑證練習 | http://bank.localhost:5000/ssrf/ |
| 管理中心 | http://bank.localhost:5000/admin/ |

**需要對外分享時只開 Start-Public.cmd 即可，不需先開 Start-Lab.cmd。** 已開本機版時，再開對外版會沿用既有服務。

### PowerShell 指令

```powershell
# 本機啟動
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1

# 不自動開瀏覽器
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -NoBrowser

# 停止本 Lab 的 Tunnel 與服務
powershell -NoProfile -ExecutionPolicy Bypass -File .\stop.ps1
```

也可雙擊 **Stop-Lab.cmd** 停止。執行政策只對該次命令生效，不修改系統設定。

指定 Python 或單獨初始化：

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Python "C:\path\python.exe"
```

重跑 setup 不重置已有密碼、餘額或交易。若改用前景執行 `.\.venv\Scripts\python.exe run.py`，請保持終端開啟並用 Ctrl+C 停止。

## 2. 安裝 cloudflared

只做本機練習可跳過；需要讓其他電腦經 HTTPS 連進來時才安裝。

### Windows：WinGet

在 PowerShell 執行：

```powershell
winget install --id Cloudflare.cloudflared --exact
```

完成後關閉再重新開啟 PowerShell，驗證 PATH：

```powershell
cloudflared --version
```

套件識別可在 [Microsoft WinGet manifest](https://github.com/microsoft/winget-pkgs/tree/master/manifests/c/Cloudflare/cloudflared) 查看。若沒有 winget，可使用下面的官方執行檔方式。

### Windows：官方執行檔

64 位元 Windows 可在專案目錄下載官方版本：

```powershell
New-Item -ItemType Directory -Path .\tools -Force
Invoke-WebRequest -Uri "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile .\tools\cloudflared.exe
.\tools\cloudflared.exe --version
```

不加入 PATH 也能使用，先啟動本機服務，再指定執行檔：

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1 -NoBrowser
powershell -ExecutionPolicy Bypass -File .\cloudflared.ps1 -Action start -Cloudflared "$PWD\tools\cloudflared.exe"
```

其他架構及 MSI 安裝方式請見 [Cloudflare 官方下載頁](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/)。`tools/` 不納入 Git；不需把執行檔提交到儲存庫。

### Ubuntu／GCP VM：官方 .deb（amd64）

以下適用 x86-64／amd64 VM；先以 `uname -m` 確認架構。ARM 主機請從官方下載頁改選對應檔案。

```bash
sudo apt-get update
sudo apt-get install -y curl
curl -fL https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb -o /tmp/cloudflared-lab.deb
sudo apt-get install -y /tmp/cloudflared-lab.deb
cloudflared --version
```

也可依 [Cloudflare 官方套件庫](https://pkg.cloudflare.com/index.html) 設定 APT repository，以套件管理方式維護更新。

## 3. Windows：一鍵對外分享

已安裝 cloudflared 並確認 `cloudflared --version` 正常後：

```powershell
cd CSRF-SSRF-Playground
.\Start-Public.cmd
```

若已在專案目錄，直接執行 `.\Start-Public.cmd`，或雙擊同名檔案即可。它會啟動平台及兩條 Cloudflare Quick Tunnel，自動將端點套用到銀行與領獎網站。

等價的 PowerShell 指令：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Public
```

成功後輸出三個入口，實際主機名稱以終端結果為準：

```text
CSRF bank:   https://<bank>.trycloudflare.com
Reward:      https://<reward>.trycloudflare.com/playground
SSRF server: https://<bank>.trycloudflare.com/ssrf/
```

SSRF 分頁與銀行共用伺服器、登入及 Tunnel，因此是 **三個入口、兩條 Tunnel**。收據與內部報表服務不公開。

將公開銀行網址交給一起練習的人註冊／登入；做 CSRF 時再使用 Reward 網址。本機登入 Cookie 不會變成公開網址的 Cookie，請在公開銀行重新登入。

### 查看、重新套用、停止

```powershell
# 列出目前三個入口
powershell -ExecutionPolicy Bypass -File .\cloudflared.ps1 -Action urls

# Tunnel 已在跑，但網址尚未套用時
powershell -ExecutionPolicy Bypass -File .\cloudflared.ps1 -Action apply

# 只停止 Tunnel，保留本機銀行
powershell -ExecutionPolicy Bypass -File .\cloudflared.ps1 -Action stop

# 停止本 Lab 的 Tunnel 與所有服務
powershell -ExecutionPolicy Bypass -File .\stop.ps1
```

網址另存 `instance/windows/public-urls.txt`。停止 Windows Tunnel 時會還原啟動前端點；若期間自行更改設定，會保留該變更。腳本以 PID 與啟動時間識別自己的程序，不會關掉其他專案的 cloudflared。

Quick Tunnel 不需 Cloudflare 帳號或網域，但網址是暫時的，停止後失效、重新建立可能變更，且沒有可用性保證。參見 [Cloudflare Quick Tunnels 文件](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)。

## 4. Ubuntu／GCP VM 啟動

使用一般 VM 帳號，**不要以 root 啟動平台**，以免 SQLite 與程序狀態檔權限混用。

```bash
sudo apt-get update
sudo apt-get install -y git python3 python3-venv
git clone https://github.com/PonyWeng/CSRF-SSRF-Playground.git
cd CSRF-SSRF-Playground
bash setup.sh
bash start_service.sh
bash cloudflared.sh start
bash cloudflared.sh urls
```

停止：

```bash
bash cloudflared.sh stop
bash stop_service.sh
```

查看程序狀態：`.venv/bin/python scripts/services.py status`。Linux Tunnel 停止後如要改回本機端點，可從管理介面設定；自動還原端點是 Windows 腳本提供的功能。

使用 Tunnel 不需開放 VM 的 5000／5001／5202／5203 公網入站。四個服務預設只監聽 loopback。

## 5. 初始帳號與設定

| 帳號 | 初始密碼 | 身分 |
|---|---|---|
| pony | ponypony | 本機管理員 |
| demo_hacker | hacker001 | 領獎示範收款帳戶 |
| alice | alice001 | 一般使用者 |
| bob | bob00100 | 一般使用者 |

也可以自行註冊一般使用者。本機執行時，可用 pony 管理帳戶、修改密碼及重置資料。重置需輸入 `RESET`，會清除一般使用者和交易，保留管理員及示範收款帳戶並恢復餘額。若使用他人部署的實例，請依管理員提供的帳號及操作規範使用。

首次初始化會產生隨機 Secret Key 與 `.env`。`instance/setup-credentials.json` 記錄初始帳密；之後修改密碼，以新密碼為準。`.env`、資料庫、請求紀錄、虛擬環境與實際帳密不提交 Git。

對外開放前請修改管理員預設密碼，需要人員限制時可另外設定存取控制。此專案為實驗環境，請使用虛構資料，並僅在自己擁有或取得授權的環境操作。

## 6. 練習方式

以下操作用來觀察請求、回應與防護前後的差別。

### CSRF：領獎卻被扣款

1. 在銀行登入，確認初始餘額。
2. 在「更改安全設定」選 Vulnerable，Origin 檢查關閉。
3. 開啟領獎網站，按「領取活動獎勵」，回銀行查看交易與餘額。
4. 改為 Protected，再做同一動作，比較 403。
5. 使用 DevTools 比較 Cookie、Origin、Sec-Fetch-Site 與回應。SameSite／瀏覽器隱私規則可能影響 Cookie 是否隨請求送出。

### SSRF 資料流：銀行代為匯入憑證

登入銀行後，開「SSRF 練習」，或從交易明細選「匯入憑證」。

正常收據網址，貼在頁面的憑證欄位：

```text
http://127.0.0.1:5202/api/receipts/RCPT-DEMO-001
```

展開下方教學設定，切換實驗模式，再比較模擬內部報表：

```text
http://127.0.0.1:5203/api/reports/daily
```

| 模式／資源 | 結果 | 接收端紀錄 |
|---|---|---|
| Protected＋收據 | 真正 HTTP 200，顯示憑證 | 新增 receipt 紀錄 |
| Vulnerable＋報表 | 真正 HTTP 200，顯示虛構營運摘要 | 新增 report 紀錄 |
| Protected＋報表 | 銀行先拒絕，回傳 403 | **不增加紀錄** |

`127.0.0.1` 在這裡指銀行伺服器本身，因為 HTTP 由銀行後端送出。若直接貼到瀏覽器網址列，連線者則是瀏覽器所在的電腦；服務資料端點另有認證，請透過銀行表單操作。

回應與接收端紀錄有相同 `request_id`。頁面下方可查看自己最近 20 筆紀錄，`/ssrf/requests` 提供 JSON。資料由 SQLite 查詢，每次有新的生成時間；報表由虛構交易加總，不是銀行頁面預先寫好的回應。

此功能在兩種模式都只接受上述登記資源，不是任意 URL 代理。銀行不轉送 Cookie、不跟隨重新導向；連線有逾時及大小限制。實驗模式只改變是否允許取得模擬報表，與 CSRF 模式獨立。

## 7. 本機服務與資料

| Port | 服務 | 是否建立 Tunnel |
|---|---|---|
| 5000 | 銀行、管理、憑證分頁 | 是 |
| 5001 | LuckyPop 領獎頁 | 是 |
| 5202 | 收據 HTTP 服務 | 否 |
| 5203 | 模擬內部報表 HTTP 服務 | 否 |

四個 HTTP 應用由 `run.py` 同一程序管理，各自監聽不同 port。資料目錄：

```text
instance/
  demobank.sqlite          銀行帳戶、餘額與交易
  local-services.sqlite    收據、虛構帳務、後端 HTTP 紀錄
  setup-credentials.json   私有初始帳密
  windows/                 Windows 程序記錄、日誌與公開網址
  services/                Linux 程序記錄與日誌
```

SQLite 連線在離開交易區塊後確實關閉，避免長時間運行耗盡檔案描述符。資料庫路徑以本專案目錄解析；不要在服務執行時搬動或刪除資料庫。

## 8. 常見問題

| 問題 | 處理方式 |
|---|---|
| 找不到 Python | 安裝 Python 3.10+，或用 setup.ps1 的 `-Python` 指定 |
| 找不到 cloudflared | 安裝後重開終端，或用 `-Cloudflared` 指定完整路徑 |
| port 被占用 | 先停止使用該 port 的原服務；腳本不會強制終止其他程式 |
| Cloudflare 建立 Tunnel 回 429 | 外部限流；本機服務保留，稍後重試，不要不斷重開 |
| 公開頁 502 | 先確認本機銀行與活動服務是否正常，再看 Tunnel 日誌 |
| 新網址無法登入／活動失敗 | 在公開銀行重新登入、重新整理活動頁；檢查端點與 Cookie 設定 |
| 憑證匯入 502 | 確認 5202／5203 兩個 HTTP 服務已啟動，不要只單獨啟動 Flask 銀行 |
| 內部報表 403 | Protected 的預期結果，或輸入了未登記網址 |
| 直接開收據服務回 401 | 預期行為；請從銀行憑證匯入，後端需要服務認證 |

Windows 日誌：`instance/windows/stdout.log`、`stderr.log`、`tunnel-5000.log`、`tunnel-5001.log`。Linux 日誌：`instance/services/`。

## 9. 測試

```powershell
python -m pip install -r requirements-dev.txt
$env:BROWSER_CHANNEL = "msedge"
python -m pytest -q
```

沒有 Edge 時，可安裝 Playwright Chromium，並移除 `BROWSER_CHANNEL` 設定。測試使用暫存資料庫與本機 HTTP 服務，不使用真實金融資料。

涵蓋帳務、並行轉帳、防護比較、權限、HTTP 動態資料與紀錄、連線釋放及手機版面；詳細驗收與部署限制見 [TEST_REPORT.md](TEST_REPORT.md)。Quick Tunnel 是外部服務，實測曾遇到 429；自動測試通過不代表公開 Tunnel 一定可建立。
