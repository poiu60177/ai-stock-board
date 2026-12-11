# AI 股市看板

把各家 AI 在第三方評測的分數，做成像股市一樣的折線圖。**不自己評測**，只使用公正第三方公開的結果。

- 每家公司一檔「股票」，股價是該公司在 [Arena](https://arena.ai/) 文字排行榜（Style Control、overall）上**當天最高分的模型**。
- 折線上標示當時的模型名稱；換代時會看到標籤變化。
- 台股慣例：紅漲、綠跌。附跑馬燈、時間區間按鈕、報價列表與迷你圖、計分方法變更事件線。

## 直接看

純靜態網頁，雙擊 `index.html` 即可，不需要伺服器。

## 更新資料

```bash
py -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -I -X utf8 scripts/build_data.py --refresh
```

腳本會下載官方資料集（約 60 MB，快取在 `.cache/`），重新產生 `data/data.js`。下載或驗證失敗時不會覆蓋舊檔。

## 測試

```bash
.venv/Scripts/python.exe -I -X utf8 -m unittest discover -s tests -v
node --test tests/logic.test.js
```

選用的瀏覽器煙霧測試（需自行安裝 playwright）：`py -X utf8 tests/ui_smoke.py`

## 資料來源與授權

- 資料：[Arena Leaderboard Dataset](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset)，授權 **CC-BY-4.0**。本專案為非官方個人專案，與 Arena／LMArena 無關。
- 分數是人類偏好投票的相對結果，且官方計分方法曾調整（2025-05-16 Style Control 成為預設並調整尺度、2025-07-23 頻率重新加權），圖上以虛線標示，跨越這些日期的分數不可直接比較。僅供娛樂參考。
- 圖表庫：[Apache ECharts](https://echarts.apache.org/) 5.6.0（Apache-2.0，授權檔在 `lib/echarts.LICENSE.txt`）。

## 部署到 Cloudflare

整個資料夾就是靜態網站，不需要 build。實際指令請依 Cloudflare 當時的官方文件。更新資料後重新部署即可；`_headers` 讓 `/data/*` 不被快取。
