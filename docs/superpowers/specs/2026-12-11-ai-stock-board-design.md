# AI 股市看板 設計文件

日期：2026-12-11
狀態：待使用者審閱（尚未 commit）

## 目標

把各家 AI 在第三方評測的分數，做成類似股市的折線圖。**不自己評測**，只使用公正第三方公開的結果。

## 已決定事項

| 項目 | 決定 |
|------|------|
| 形式 | 純靜態網頁，無後端、無 build，可雙擊 `index.html` 開啟，也可部署到 Cloudflare |
| 資料來源 | Arena（原 LMArena）官方 Hugging Face 資料集 `lmarena-ai/leaderboard-dataset` 的 `full` split |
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

1. 下載官方資料集 `full` split，過濾 text 排行（優先 style control 版本，沒有就退回 text 總榜）。
2. 以發布日期分組，每家公司每天取最高分的模型。
3. 以 `organization` 欄位歸屬公司，建對照表統一名稱。
4. 預設公司：OpenAI、Anthropic、Google、xAI、Meta、DeepSeek、Alibaba、Mistral。
5. 公司某日沒有資料時沿用前一次的分數。
6. 抓取失敗時報錯，**不覆蓋**既有 `data.js`。
7. 結束時印出各公司的資料點數與日期範圍，並檢查輸出檔大小。
8. 執行：`py -I -X utf8 scripts/build_data.py`。

### 待實作前驗證的假設

- 資料集的 subset 名稱與欄位（`rating`、`organization`、發布日期欄）是否如搜尋結果所述。
- style control 版本是否存在。
- 資料集的 license 與使用條件（公開網站前需確認）。

## 畫面

- 頂端跑馬燈：各家現價與漲跌（對比 7 天前）。
- 中央大圖：多條折線；十字線；tooltip 顯示當天各家分數與當時模型；下方縮放軸；上方 1M / 3M / 6M / 1Y / ALL。
- 事件標記：垂直虛線加文字，包含 2024-01-09 計分由 Elo 改為 Bradley-Terry、2025-07-23 頻率重新加權。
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
- 部署到 Cloudflare：靜態資源託管，不需改程式；`index.html` 載入 `data.js` 時加版本參數避免快取舊資料。實際指令與免費額度在部署時再查最新官方文件。
- 資料更新：第一版手動「跑腳本、再重新部署」；排程自動更新（例如 GitHub Actions）列為第二階段。
