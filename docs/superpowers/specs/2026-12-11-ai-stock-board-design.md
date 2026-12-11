# AI 股市看板 設計文件

日期：2026-12-11
狀態：已審閱並 commit；同日依資料驗證結果修訂（修訂處標「2026-12-11 修訂」，尚未再次 commit）

## 目標

把各家 AI 在第三方評測的分數，做成類似股市的折線圖。**不自己評測**，只使用公正第三方公開的結果。

## 已決定事項

| 項目 | 決定 |
|------|------|
| 形式 | 純靜態網頁，無後端、無 build，可雙擊 `index.html` 開啟，也可部署到 Cloudflare |
| 資料來源 | Arena（原 LMArena）官方 Hugging Face 資料集 `lmarena-ai/leaderboard-dataset` 的 `text_style_control` subset、`full` split、`category == "overall"`（2026-12-11 修訂：歷史從 2024-08-28 起，共約 200 個日期，與官方現行主榜一致；已決定不用 `text`，也不拼接） |
| 「股票」定義 | 每家公司一檔：取該公司當日最高分的模型當股價；折線上標示當時的模型名稱 |
| 畫圖 | ECharts，單一檔案放進 `lib/`，不依賴 CDN |
| 趣味元素 | 跑馬燈、紅漲綠跌（台股慣例）、時間區間按鈕、報價側欄含迷你圖、事件標記、十字線 |
| 不做 | K 線、成交量、模擬下單 |
| 發布 | GitHub 公開倉庫（帳號 poiu60177），之後可部署到 Cloudflare |

## 專案結構

```
ai-stock-board/
├── index.html
├── css/style.css
├── js/
│   ├── app.js        # 組裝：讀資料、初始化各元件
│   ├── chart.js      # ECharts 設定：折線、十字線、區間、標記
│   ├── ticker.js     # 頂端跑馬燈
│   └── board.js      # 右側報價列表與迷你圖
├── lib/echarts.min.js
├── data/data.js      # 由腳本產生，網頁讀這份
├── scripts/build_data.py
└── docs/superpowers/specs/
```

## 資料格式（`window.BOARD_DATA`）

```
{
  generatedAt, source, arena,
  events: [{ date, label }],
  companies: [{
    id, name, color,
    series: [{ date, score, model }]
  }]
}
```

- 用 `<script>` 載入 `data.js`，不用 `fetch` 讀 JSON，因為瀏覽器對 `file://` 會擋 `fetch`。
- 折線上只在 `model` 與前一個點不同時才標名稱，避免標籤塞滿。

## 資料腳本 `scripts/build_data.py`

1. 下載 `text_style_control` 的 `full` parquet（約 60 MB），快取在 `.cache/`（已 gitignore），加 `--refresh` 才重抓；只保留 `category == "overall"`。評分欄位是 `rating`（2026-12-11 修訂）。
2. 以 `leaderboard_publish_date` 分組，每家公司每天取 `rating` 最高的模型。
3. 以 `organization` 欄位歸屬公司，值為 `openai`、`anthropic`、`google`、`xai`、`meta`、`deepseek`、`alibaba`、`mistral`；空字串與其他公司忽略（2026-12-11 修訂，已驗證）。
4. 預設公司：OpenAI、Anthropic、Google、xAI、Meta、DeepSeek、Alibaba、Mistral。
5. 在全域日期軸上，公司某日沒有資料時沿用前一次的分數。
6. 下載或驗證失敗時報錯，**不覆蓋**既有 `data.js`；寫檔用暫存檔再取代。
7. 結束時印出各公司的資料點數與日期範圍，並檢查輸出檔大小。
8. 執行：`py -I -X utf8 scripts/build_data.py`。

### 已驗證事實（2026-12-11，讀官方說明卡並實際下載 parquet 檢查）

- subset `text_style_control` 存在；欄位 `model_name`、`organization`、`rating`、`rank`、`category`、`leaderboard_publish_date`（`YYYY-MM-DD` 字串）。
- `overall` 類別 54,947 列、200 個日期（2024-08-28 ~ 2026-11-22）；同日同模型無重複。
- 8 家公司從第一個日期起都有資料。`organization` 為空字串的是舊的小模型，忽略。
- 授權為 **CC-BY-4.0**，頁尾必須標示來源與連結，並說明本專案為非官方。
- 讀 parquet 需要 `pyarrow`（本機原本沒有），列入 `requirements.txt`。
- 未驗證：Cloudflare 的部署指令與免費額度（部署時再查）。

## 畫面

- 頂端跑馬燈：各家現價與漲跌（對比 7 天前）。
- 中央大圖：多條折線；十字線；tooltip 顯示當天各家分數與當時模型；下方縮放軸；上方 1M / 3M / 6M / 1Y / ALL。
- 事件標記：垂直虛線加文字，包含 2025-05-16 style control 成為預設並調整分數尺度、2025-07-23 頻率重新加權（2026-12-11 修訂）。2024-01-09 由 Elo 改 Bradley-Terry 早於資料起點，不畫在圖上。
- 右側報價列表：公司、現價、漲跌、迷你走勢圖；點擊可隱藏或顯示該條線。
- 紅漲綠跌。跨越方法論變更日期時，tooltip 加註「與變更前不可直接比較」。
- 頁尾標示資料來源 Arena 並附連結。

## 錯誤處理與驗證

- 網頁讀不到 `BOARD_DATA` 時顯示明確錯誤訊息，不顯示空白頁。
- 驗證：以瀏覽器實際打開，檢查折線、模型標籤、十字線、區間按鈕、事件標記、跑馬燈、側欄隱藏顯示。

## 發布與隱私

- GitHub 公開倉庫；**不得包含個資**：
  - commit 作者使用 GitHub noreply 信箱與公開顯示名稱，不使用公司 email、OS 帳號或本機路徑。
  - 倉庫內檔案不寫入本機使用者名稱、公司名稱、內部網址、token。
  - 腳本與文件中的路徑一律使用相對路徑。
  - push 前掃描整個工作區與 git log 有無上述字串。
- 部署到 Cloudflare：靜態資源託管，不需改程式；用 `_headers` 檔對 `/data/*` 設 `Cache-Control: no-cache`，避免快取舊資料（2026-12-11 修訂：原先寫版本參數，但 `index.html` 在載入 `data.js` 前無從得知產生時間；`_headers` 是否被採用要在部署時驗證）。實際指令與免費額度在部署時再查最新官方文件。
- 資料更新：第一版手動「跑腳本、再重新部署」；排程自動更新（例如 GitHub Actions）列為第二階段。
