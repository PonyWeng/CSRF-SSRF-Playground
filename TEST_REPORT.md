# 獨立 CSRF Lab 驗收

## 獨立儲存庫驗收

在 CSRF-SSRF-Playground 儲存庫根目錄執行完整測試：41 passed（54.79 秒）。不依賴原整合版目錄。README 包含功能、安裝、設定與操作說明；cloudflared 安裝方式附官方來源連結。

實際資料庫、帳密檔、Secret Key、虛擬環境與日誌未納入 Git。

## 2026-12-12：真實本機 HTTP 服務

- 新增兩個獨立 Flask／Waitress HTTP 應用：收據 127.0.0.1:5202、模擬內部報表 127.0.0.1:5203，與銀行／領獎站由同一啟動程序管理。後端 port 不建立公開 Tunnel。
- 銀行使用真正 HTTP GET 取得登記資源，服務每次查詢 local-services.sqlite，回傳即時 generated_at 與請求編號。更新資料表後的下一次回應確實改變，不再從銀行的固定字典回應。
- 接收服務寫入 HTTP 請求紀錄；銀行顯示目前登入者的紀錄，其他學生及不同重置世代無法讀取。
- Protected 在連線前拒絕報表資源，驗證接收端紀錄沒有增加。兩種模式都拒絕所有未登記目的地；此版是受限實驗，不是任意 URL 代理或不設限制的 SSRF 漏洞服務。
- 服務認證、無 Cookie 轉送、不跟隨重新導向、逾時與大小限制，皆保留。後端未帶服務認證直接讀取資料時回傳 401。
- 完整測試 41 passed（60.02 秒），包含實際 socket HTTP 服務、動態資料、紀錄對應、模式隔離、交易授權、桌面／手機版面及原 CSRF 功能。
- 在桌面部署目錄實際啟動四個監聽端口，兩個後端 health 均正常；另外透過實際銀行登入完成收據 200、報表 200、Protected 403，確認最後一步沒有新增後端請求。

以下為前版歷史驗收，原先「僅內建回應、無 HTTP」描述已由本節取代。

## 2026-12-12：銀行憑證情境與 PowerShell Cloudflare

- SSRF 改為交易憑證匯入：正常公開收據顯示付款資訊；未限制目的地時可顯示虛構分行日結報表；Protected 拒絕內部目的地。仍完全使用內建模擬資料，不發送 SSRF 網路請求。
- 銀行交易明細加入「匯入憑證」，GET 與 POST 都驗證交易屬於目前帳戶。預覽不改變餘額或交易。
- 模式、請求資訊及原始 JSON 放在收合區，實測桌面及 390px 手機版面。
- 完整驗收 38 passed（50.02 秒）。
- Windows PowerShell 通過語法解析，使用不連線的程序測試替身實際驗證 Tunnel start／apply／urls／stop、三個入口輸出及端點還原；包含 Windows PowerShell 5.1 JSON 陣列處理。
- 實際 cloudflared 建立 Quick Tunnel 時回傳 HTTP 429；未取得真實公開網址。腳本正確報告外部限流、清理本次記錄並保留本機服務；本機銀行登入頁確認 HTTP 200。
- 對外為兩條 Tunnel、三個入口：銀行、活動頁與銀行的 /ssrf/。不宣稱 SSRF 是第三個獨立伺服器或 Origin。

## Windows 啟動包

2026-12-10 新增 setup.ps1、start.ps1、stop.ps1，及 Start-Lab.cmd／Stop-Lab.cmd。

- 在本機獨立目錄實際建立 .venv、安裝必要套件、產生獨立 .env 與初始資料庫。
- Windows PowerShell 實際背景啟動銀行及活動站，銀行登入頁 HTTP 200。
- 重複執行 start 不產生重複服務；stop 根據記錄的 PID 與啟動時間停止本 Lab 程序樹，驗證兩個 port 均已釋放。
- 模擬其他程式占用 5000，啟動腳本拒絕啟動並保留原程式。
- PowerShell 腳本通過語法解析；本機測試未自動開啟瀏覽器（使用 -NoBrowser）。
- ZIP 不包含 .venv、.env、instance、帳密、資料庫及測試輸出；解壓縮後首次啟動會自行初始化。

## SSRF 模擬分頁

2026-12-10 新增 `/ssrf/`，沿用銀行登入與樣式；導覽列使用另開分頁。

- 新增 8 項測試：公開／內部模擬服務、目的地主機允許清單、URL 格式、登入與 Token、Session 模式隔離、桌面／390px 手機頁面。
- 測試禁止 DNS／建立網路連線，確認僅使用內建服務資料；未對真實內部或外部服務執行 SSRF。
- Edge 驗證從銀行另開分頁後仍保持登入，公開服務 200、內部模擬服務於 Vulnerable 為 200、Protected 為 403，頁面無 JavaScript 例外或手機水平溢出。
- 此新增功能不需要資料庫遷移、第三個 port 或額外 Tunnel。
- 加入後完整驗收：35 passed，51.30 秒。

## 原獨立版

驗收日期：2026-12-10（Asia/Taipei）。

- 完整測試：27 passed，48.23 秒；Windows / Python / Edge。
- 帳務：新帳戶餘額、轉帳、自己的交易紀錄、金額驗證、並行轉帳餘額檢查、資料庫錯誤回滾。
- 原有 CSRF 流程：四組瀏覽器 SameSite／Secure／Site 組合，Protected 拒絕缺少 Token 的轉帳，領獎未登入提示及登入後返回流程。
- 分離：登入直接到 /bank；不提供課程代碼 /access；不存在其他 Lab 入口或 portal_sessions 表；教師密碼不依賴其他模組。
- 連線資源：連續 200 次銀行頁、200 次安全設定頁，逐次檢查沒有遺留開啟的 SQLite 連線。
- 端點：只設定 5000／5001，不需要 Attacks 資料庫。
- 初始化：實際連續執行兩次 bootstrap，保留既有設定與帳戶。
- 實際啟動：Waitress 同時提供銀行與活動頁，從其他工作目錄執行仍正常；測試使用 5530／5531。
- 部署腳本：setup.sh、start_service.sh、stop_service.sh、cloudflared.sh 均通過 bash -n。

此輪未在 GCP／Ubuntu 執行服務管理，也未建立真實 Cloudflare Tunnel；以上兩項需在 VM 部署時驗證。原整合版程式未修改，僅新增根 README 的獨立版連結。
