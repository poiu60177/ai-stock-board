# AI 股市看板 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 Arena 官方資料集（text_style_control / overall）整理成「各 AI 公司一檔股票」的折線看板，純靜態網頁，可部署到 Cloudflare。

**Architecture:** Python 腳本下載官方 parquet、挑出每家公司每天最高分的模型，輸出 `data/data.js`（`window.BOARD_DATA`）。網頁用 ECharts 畫圖，純邏輯（區間、漲跌、標籤點、迷你圖座標）放在 `js/logic.js` 並用 Node 單元測試；Python 的整理邏輯放在 `scripts/board_data.py` 並用 unittest 測試。

**Tech Stack:** Python 3 + pyarrow + truststore（資料腳本）、unittest、原生 JS + ECharts 5（單檔，放 `lib/`）、Node 20 `node --test`、Playwright（選用，只做煙霧測試）。

設計文件：`docs/superpowers/specs/2026-12-11-ai-stock-board-design.md`

---

## 共通約定（每個 Task 都適用）

- **一律在專案根目錄執行指令**，用相對路徑。**計畫與程式碼內不得出現本機絕對路徑、使用者名稱、公司名稱或信箱**（這個倉庫會公開）。
- Python 指令：`PY=.venv/Scripts/python.exe`，執行時加 `-I -X utf8`。
- commit message 含中文：先用 Write 工具寫成 UTF-8 暫存檔（放在專案外的暫存目錄），再 `git commit -F <檔案>`，不要用 inline 參數或 heredoc。訊息結尾固定加一行：
  `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`
- git 身分已在本專案設定為 GitHub noreply，不要改全域設定，也不要用 `--author` 蓋掉。
- 程式碼註解一律繁體中文。
- 改檔用 Edit／Write 工具，不用 `sed -i`；檔案一律 LF 行尾。
- 先寫失敗的測試、確認它失敗、再寫實作。

## 檔案結構

| 檔案 | 職責 |
|---|---|
| `scripts/board_data.py` | 純函式：選每日最高分、補前值、組 payload、渲染 `data.js`、原子寫檔。只用標準函式庫 |
| `scripts/build_data.py` | I/O：列出並下載 parquet、快取、讀取過濾、呼叫 `board_data`、寫檔、回讀驗證 |
| `requirements.txt` | `pyarrow`、`truststore` |
| `tests/test_board_data.py` | `board_data` 單元測試 |
| `tests/test_data_contract.py` | 驗證實際產生的 `data/data.js` 符合資料格式 |
| `js/logic.js` | 純函式：區間起點、漲跌、簡稱、標籤點、事件、迷你圖座標、跳脫、格式化 |
| `tests/logic.test.js` | `logic.js` 單元測試（`node --test`） |
| `js/ticker.js` | 渲染頂端跑馬燈 |
| `js/board.js` | 渲染右側報價列表與迷你圖，處理顯示／隱藏 |
| `js/chart.js` | 建立 ECharts 圖：折線、模型標籤、十字線、tooltip、事件線、區間 |
| `js/app.js` | 組裝：檢查資料、渲染各元件、區間按鈕、頁尾 |
| `index.html`、`css/style.css` | 頁面骨架與看盤風格 |
| `lib/echarts.min.js` | 第三方圖表庫（單檔，附授權檔） |
| `data/data.js` | 腳本產生，**要 commit**（網站直接讀它） |
| `tests/ui_smoke.py` | 選用的瀏覽器煙霧測試與截圖 |
| `_headers` | Cloudflare 靜態資源標頭（`/data/*` 不快取） |
| `README.md` | 使用說明、資料來源與授權 |

---

### Task 1: 專案骨架與環境

**Files:**
- Create: `.gitignore`、`.gitattributes`、`requirements.txt`

- [ ] **Step 1: 建立 `.gitignore`**

```
.cache/
.venv/
__pycache__/
*.pyc
*.part
*.tmp
node_modules/
```

- [ ] **Step 2: 建立 `.gitattributes`**

```
* text=auto eol=lf
```

- [ ] **Step 3: 建立 `requirements.txt`**

```
pyarrow>=15
truststore>=0.9
```

- [ ] **Step 4: 建立虛擬環境並安裝**

```bash
py -m venv .venv
.venv/Scripts/python.exe -m pip install -q -r requirements.txt
.venv/Scripts/python.exe -I -X utf8 -c "import pyarrow, truststore; print('ok', pyarrow.__version__)"
```
Expected: 印出 `ok` 與版本號。若出現 SSL 憑證錯誤，改在 `pip` 前設定本機信任的憑證來源後重試，**不要**用 `--trusted-host` 之外的方式關閉驗證。

- [ ] **Step 5: Commit**

```bash
git add .gitignore .gitattributes requirements.txt
git commit -F <訊息檔>
```
訊息：`新增專案骨架與相依套件設定`

---

### Task 2: `board_data.py` 純邏輯（TDD）

**Files:**
- Create: `scripts/board_data.py`
- Test: `tests/test_board_data.py`

- [ ] **Step 1: 寫失敗的測試 `tests/test_board_data.py`**

```python
"""board_data 的單元測試（只用標準函式庫）。"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import board_data as bd  # noqa: E402

COMPANY_IDS = [c["id"] for c in bd.COMPANIES]


def row(org, model, rating, date):
    return {
        "organization": org,
        "model_name": model,
        "rating": rating,
        "leaderboard_publish_date": date,
    }


def full_day(date, rating=1400.0):
    """每家公司各一列，用來湊出合法的完整資料。"""
    return [row(cid, f"{cid}-model", rating, date) for cid in COMPANY_IDS]


class TopByCompanyDate(unittest.TestCase):
    def test_picks_highest_rating_per_company_per_day(self):
        rows = [
            row("openai", "a", 1400, "2025-01-01"),
            row("openai", "b", 1450, "2025-01-01"),
            row("openai", "c", 1300, "2025-01-01"),
        ]
        best = bd.top_by_company_date(rows)
        self.assertEqual(best["openai"]["2025-01-01"], (1450, "b"))

    def test_ignores_unknown_and_empty_org(self):
        rows = [
            row("", "x", 1500, "2025-01-01"),
            row("someone", "y", 1600, "2025-01-01"),
        ]
        best = bd.top_by_company_date(rows)
        self.assertTrue(all(not v for v in best.values()))

    def test_ignores_none_rating(self):
        rows = [row("openai", "a", None, "2025-01-01")]
        best = bd.top_by_company_date(rows)
        self.assertEqual(best["openai"], {})


class BuildSeries(unittest.TestCase):
    def test_carries_forward_when_company_missing_on_a_date(self):
        best = {"openai": {"2025-01-01": (1400, "a"), "2025-01-15": (1410, "b")}}
        dates = ["2025-01-01", "2025-01-08", "2025-01-15"]
        series = bd.build_series(best, dates)["openai"]
        self.assertEqual([p["score"] for p in series], [1400, 1400, 1410])
        self.assertEqual([p["model"] for p in series], ["a", "a", "b"])

    def test_no_points_before_first_appearance(self):
        best = {"xai": {"2025-01-08": (1300, "g")}}
        dates = ["2025-01-01", "2025-01-08", "2025-01-15"]
        series = bd.build_series(best, dates)["xai"]
        self.assertEqual([p["date"] for p in series], ["2025-01-08", "2025-01-15"])


class BuildPayload(unittest.TestCase):
    def test_raises_on_empty_rows(self):
        with self.assertRaises(ValueError):
            bd.build_payload([], "2026-01-01T00:00:00Z")

    def test_raises_when_company_has_no_data(self):
        rows = [row("openai", "a", 1400, "2025-01-01")]
        with self.assertRaisesRegex(ValueError, "anthropic"):
            bd.build_payload(rows, "2026-01-01T00:00:00Z")

    def test_events_limited_to_date_range(self):
        rows = full_day("2025-05-01") + full_day("2025-06-01")
        payload = bd.build_payload(rows, "2026-01-01T00:00:00Z")
        self.assertEqual([e["date"] for e in payload["events"]], ["2025-05-16"])

    def test_scores_rounded_to_one_decimal(self):
        rows = full_day("2025-01-01")
        rows[0] = row("openai", "m", 1400.06, "2025-01-01")
        payload = bd.build_payload(rows, "2026-01-01T00:00:00Z")
        openai = next(c for c in payload["companies"] if c["id"] == "openai")
        self.assertEqual(openai["series"][0]["score"], 1400.1)

    def test_shape_and_company_order(self):
        payload = bd.build_payload(full_day("2025-01-01"), "2026-01-01T00:00:00Z")
        self.assertEqual([c["id"] for c in payload["companies"]], COMPANY_IDS)
        self.assertEqual(payload["generatedAt"], "2026-01-01T00:00:00Z")
        self.assertEqual(payload["source"]["license"], "CC-BY-4.0")

    def test_company_colors_are_unique(self):
        colors = [c["color"] for c in bd.COMPANIES]
        self.assertEqual(len(set(colors)), len(colors))


class RenderDataJs(unittest.TestCase):
    def test_prefix_suffix_and_roundtrip(self):
        payload = {"x": "頻率", "n": [1, 2]}
        text = bd.render_data_js(payload)
        prefix = "window.BOARD_DATA = "
        self.assertTrue(text.startswith(prefix))
        self.assertTrue(text.endswith(";\n"))
        self.assertIn("頻率", text)  # 不可被 \u 跳脫
        self.assertEqual(json.loads(text[len(prefix):-2]), payload)


class WriteAtomic(unittest.TestCase):
    def test_writes_replaces_and_leaves_no_temp_files(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "sub" / "data.js"
            bd.write_atomic(target, "第一版\n")
            bd.write_atomic(target, "第二版\n")
            self.assertEqual(target.read_text(encoding="utf-8"), "第二版\n")
            self.assertEqual(list(target.parent.iterdir()), [target])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 執行測試，確認失敗**

Run: `.venv/Scripts/python.exe -I -X utf8 -m unittest discover -s tests -p "test_board_data.py"`
Expected: FAIL，`ModuleNotFoundError: No module named 'board_data'`

- [ ] **Step 3: 實作 `scripts/board_data.py`**

```python
"""把 Arena 排行榜列整理成看板資料（純函式，不碰網路）。"""
import json
import os
import tempfile
from pathlib import Path

# 公司清單（順序即畫面順序）。線條顏色刻意避開紅／綠，
# 因為畫面上紅色代表上漲、綠色代表下跌，避免混淆。
COMPANIES = [
    {"id": "openai", "name": "OpenAI", "color": "#7aa2ff"},
    {"id": "anthropic", "name": "Anthropic", "color": "#ff9f43"},
    {"id": "google", "name": "Google", "color": "#ffd54a"},
    {"id": "xai", "name": "xAI", "color": "#e6e9ef"},
    {"id": "meta", "name": "Meta", "color": "#b388ff"},
    {"id": "deepseek", "name": "DeepSeek", "color": "#4dd0e1"},
    {"id": "alibaba", "name": "Alibaba", "color": "#f783c5"},
    {"id": "mistral", "name": "Mistral", "color": "#9fb4c7"},
]

# 計分方法有變動的日期。breaking=True 代表前後分數不可直接比較。
EVENTS = [
    {"date": "2025-05-16", "label": "Style Control 成為預設，分數尺度調整", "breaking": True},
    {"date": "2025-07-23", "label": "改用頻率重新加權", "breaking": True},
]

SOURCE = {
    "name": "Arena Leaderboard Dataset",
    "url": "https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset",
    "license": "CC-BY-4.0",
}


def top_by_company_date(rows):
    """回傳 {公司id: {日期: (rating, 模型名)}}，每家公司每天只留最高分。

    只收 COMPANIES 內的公司；空字串、其他公司、rating 為 None 的列都忽略。
    """
    ids = {c["id"] for c in COMPANIES}
    best = {cid: {} for cid in ids}
    for r in rows:
        org = r["organization"]
        if org not in ids or r["rating"] is None:
            continue
        d = r["leaderboard_publish_date"]
        cur = best[org].get(d)
        if cur is None or r["rating"] > cur[0]:
            best[org][d] = (r["rating"], r["model_name"])
    return best


def build_series(best, all_dates):
    """在全域日期軸上產生每家公司的序列。

    公司某日沒有資料就沿用前一次（分數與模型都沿用）；
    第一次出現之前不產生點。
    """
    result = {}
    for cid, by_date in best.items():
        series, last = [], None
        for d in all_dates:
            if d in by_date:
                last = by_date[d]
            if last is None:
                continue
            series.append({"date": d, "score": round(last[0], 1), "model": last[1]})
        result[cid] = series
    return result


def build_payload(rows, generated_at):
    """組出 window.BOARD_DATA 的內容。任何一家公司沒有資料就丟出 ValueError。"""
    rows = list(rows)
    if not rows:
        raise ValueError("沒有任何資料列")
    all_dates = sorted({r["leaderboard_publish_date"] for r in rows})
    series = build_series(top_by_company_date(rows), all_dates)
    missing = [cid for cid, s in series.items() if not s]
    if missing:
        raise ValueError(f"以下公司沒有任何資料：{sorted(missing)}")
    first, last = all_dates[0], all_dates[-1]
    return {
        "generatedAt": generated_at,
        "source": SOURCE,
        "arena": "text_style_control/overall",
        "events": [e for e in EVENTS if first <= e["date"] <= last],
        "companies": [{**c, "series": series[c["id"]]} for c in COMPANIES],
    }


def render_data_js(payload):
    """轉成 data.js 的文字；不跳脫中文，結尾補換行。"""
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return "window.BOARD_DATA = " + body + ";\n"


def write_atomic(path, text):
    """先寫暫存檔再取代，寫到一半失敗時不會破壞既有檔案。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
```

- [ ] **Step 4: 執行測試，確認通過**

Run: `.venv/Scripts/python.exe -I -X utf8 -m unittest discover -s tests -p "test_board_data.py" -v`
Expected: 全部 `ok`，結尾 `OK`。

- [ ] **Step 5: Commit**

```bash
git add scripts/board_data.py tests/test_board_data.py
git commit -F <訊息檔>
```
訊息：`新增看板資料整理邏輯與單元測試`

---

### Task 3: `build_data.py` 下載、快取、輸出

**Files:**
- Create: `scripts/build_data.py`、`tests/test_data_contract.py`
- Output: `data/data.js`

- [ ] **Step 1: 寫資料契約測試 `tests/test_data_contract.py`**

```python
"""驗證實際產生的 data/data.js 符合資料格式。需先執行 scripts/build_data.py。"""
import json
import unittest
from pathlib import Path

DATA_JS = Path(__file__).resolve().parents[1] / "data" / "data.js"
PREFIX = "window.BOARD_DATA = "


class DataContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = DATA_JS.read_text(encoding="utf-8")
        assert text.startswith(PREFIX), "data.js 開頭不是 window.BOARD_DATA = "
        cls.data = json.loads(text[len(PREFIX):].rstrip().rstrip(";"))

    def test_eight_companies_with_unique_ids(self):
        ids = [c["id"] for c in self.data["companies"]]
        self.assertEqual(len(ids), 8)
        self.assertEqual(len(set(ids)), 8)

    def test_series_dates_strictly_ascending_and_long_enough(self):
        for c in self.data["companies"]:
            dates = [p["date"] for p in c["series"]]
            self.assertGreaterEqual(len(dates), 100, c["id"])
            self.assertEqual(dates, sorted(set(dates)), c["id"])

    def test_all_series_end_on_same_date(self):
        ends = {c["series"][-1]["date"] for c in self.data["companies"]}
        self.assertEqual(len(ends), 1)

    def test_scores_and_models_are_sane(self):
        for c in self.data["companies"]:
            for p in c["series"]:
                self.assertIsInstance(p["score"], float)
                self.assertTrue(800 <= p["score"] <= 2500, (c["id"], p))
                self.assertTrue(p["model"].strip(), (c["id"], p))

    def test_events_inside_range(self):
        first = min(c["series"][0]["date"] for c in self.data["companies"])
        last = self.data["companies"][0]["series"][-1]["date"]
        for e in self.data["events"]:
            self.assertTrue(first <= e["date"] <= last, e)

    def test_source_attribution_present(self):
        self.assertEqual(self.data["source"]["license"], "CC-BY-4.0")
        self.assertTrue(self.data["source"]["url"].startswith("https://"))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 執行契約測試，確認失敗（資料檔還不存在）**

Run: `.venv/Scripts/python.exe -I -X utf8 -m unittest discover -s tests -p "test_data_contract.py"`
Expected: FAIL，`FileNotFoundError`（找不到 `data/data.js`）

- [ ] **Step 3: 實作 `scripts/build_data.py`**

```python
"""下載 Arena 官方資料集並產生 data/data.js。

用法（在專案根目錄）：
    .venv/Scripts/python.exe -I -X utf8 scripts/build_data.py [--refresh]

- 預設使用 .cache/ 內已下載的 parquet；加 --refresh 才重新下載（約 60 MB）。
- 下載或驗證失敗時不會覆蓋既有的 data/data.js。
"""
import argparse
import datetime
import json
import sys
import urllib.request
from pathlib import Path

# -I 隔離模式不會把腳本目錄放進 sys.path，要自己加
sys.path.insert(0, str(Path(__file__).resolve().parent))

import truststore  # noqa: E402

truststore.inject_into_ssl()  # 走系統憑證庫，避免本機防毒／公司網路攔截造成驗證失敗

import pyarrow.compute as pc  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

import board_data  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / ".cache"
OUT_PATH = ROOT / "data" / "data.js"
LIST_URL = (
    "https://huggingface.co/api/datasets/lmarena-ai/leaderboard-dataset"
    "/parquet/text_style_control/full"
)
COLUMNS = ["model_name", "organization", "rating", "category", "leaderboard_publish_date"]
MIN_BYTES = 1_000_000  # 完整檔約 60 MB，小於 1 MB 一定是錯誤頁
MIN_DATES = 100


def list_shards():
    """向官方 API 取得 parquet 分片網址清單。"""
    with urllib.request.urlopen(LIST_URL, timeout=60) as resp:
        urls = json.load(resp)
    if not urls or not all(isinstance(u, str) for u in urls):
        raise RuntimeError(f"分片清單格式不符預期：{urls!r}")
    return urls


def download(url, dest):
    """下載到暫存檔，驗證大小與 parquet 魔術位元組後才取代正式檔。"""
    part = dest.with_name(dest.name + ".part")
    with urllib.request.urlopen(url, timeout=300) as resp, open(part, "wb") as f:
        while chunk := resp.read(1 << 20):
            f.write(chunk)
    with open(part, "rb") as f:
        magic = f.read(4)
    size = part.stat().st_size
    if size < MIN_BYTES or magic != b"PAR1":
        part.unlink()
        raise RuntimeError(f"下載內容不是有效的 parquet（{size} bytes，開頭 {magic!r}）")
    part.replace(dest)


def fetch_shards(refresh):
    CACHE_DIR.mkdir(exist_ok=True)
    paths = []
    for i, url in enumerate(list_shards()):
        dest = CACHE_DIR / f"text_style_control_full_{i}.parquet"
        if refresh or not dest.exists():
            print(f"下載分片 {i} …")
            download(url, dest)
        paths.append(dest)
    return paths


def load_rows(paths):
    """讀 parquet，只留 overall 類別，轉成 dict 列。"""
    rows = []
    for p in paths:
        table = pq.read_table(p, columns=COLUMNS)
        table = table.filter(pc.equal(table["category"], "overall"))
        rows.extend(table.to_pylist())
    return rows


def summarize(payload):
    print("各公司資料點與日期範圍：")
    for c in payload["companies"]:
        s = c["series"]
        print(f"  {c['name']:10s} {len(s):4d} 點  {s[0]['date']} ~ {s[-1]['date']}  最新 {s[-1]['model']} {s[-1]['score']}")
    print(f"事件：{[e['date'] for e in payload['events']]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true", help="重新下載 parquet")
    args = ap.parse_args()

    rows = load_rows(fetch_shards(args.refresh))
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = board_data.build_payload(rows, now)

    n_dates = min(len(c["series"]) for c in payload["companies"])
    if n_dates < MIN_DATES:
        raise SystemExit(f"日期數只有 {n_dates}（< {MIN_DATES}），資料可能不完整，未寫入。")

    text = board_data.render_data_js(payload)
    board_data.write_atomic(OUT_PATH, text)

    # 回讀驗證：寫進去的就是我們要的
    back = OUT_PATH.read_text(encoding="utf-8")
    if back != text:
        raise SystemExit("回讀內容與預期不符。")
    print(f"已寫入 {OUT_PATH.relative_to(ROOT)}（{OUT_PATH.stat().st_size:,} bytes）")
    summarize(payload)


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 執行腳本產生資料**

Run: `.venv/Scripts/python.exe -I -X utf8 scripts/build_data.py --refresh`
Expected: 印出「已寫入 data/data.js（… bytes）」，8 家公司各約 200 點、日期 `2024-08-28 ~ 2026-11-22` 左右，事件 `['2025-05-16', '2025-07-23']`。

- [ ] **Step 5: 人工核對一個數字**

Run: `.venv/Scripts/python.exe -I -X utf8 -c "import re,json;t=open('data/data.js',encoding='utf-8').read();d=json.loads(t[len('window.BOARD_DATA = '):].rstrip().rstrip(';'));c=[x for x in d['companies'] if x['id']=='anthropic'][0];print(c['series'][-1])"`
Expected: 最後一點的分數與模型名稱，和說明卡探查時看到的 Anthropic 最新旗艦同一等級（約 1500 上下）。若差很多，停下來查原因，不要往下做。

- [ ] **Step 6: 執行契約測試與全部 Python 測試**

Run: `.venv/Scripts/python.exe -I -X utf8 -m unittest discover -s tests -v`
Expected: 全部 `ok`。

- [ ] **Step 7: Commit（包含 `data/data.js`）**

```bash
git add scripts/build_data.py tests/test_data_contract.py data/data.js
git commit -F <訊息檔>
```
訊息：`新增資料下載腳本並產生初版 data.js`

---

### Task 4: `logic.js` 純邏輯（TDD，Node 測試）

**Files:**
- Create: `js/logic.js`
- Test: `tests/logic.test.js`

- [ ] **Step 1: 寫失敗的測試 `tests/logic.test.js`**

```js
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../js/logic.js');

test('rangeStart：各區間往回推的天數', () => {
  assert.equal(L.rangeStart('2026-11-22', '1M'), '2026-10-23');
  assert.equal(L.rangeStart('2026-11-22', '3M'), '2026-08-23');
  assert.equal(L.rangeStart('2026-11-22', '1Y'), '2025-11-22');
  assert.equal(L.rangeStart('2026-11-22', 'ALL'), null);
  assert.throws(() => L.rangeStart('2026-11-22', '5Y'), /未知的區間/);
});

const series = [
  { date: '2026-11-01', score: 1400, model: 'm1' },
  { date: '2026-11-10', score: 1410, model: 'm1' },
  { date: '2026-11-22', score: 1425, model: 'm2' },
];

test('changeOver：對比 N 天前（含）以前最近的一點', () => {
  assert.deepEqual(L.changeOver(series, 7), { price: 1425, delta: 15, pct: 1.06 });
});

test('changeOver：沒有更早的點就用第一點', () => {
  assert.deepEqual(L.changeOver(series, 30), { price: 1425, delta: 25, pct: 1.79 });
});

test('changeOver：只有一個點時漲跌為 0', () => {
  assert.deepEqual(L.changeOver([series[0]], 7), { price: 1400, delta: 0, pct: 0 });
});

test('shortModel：去掉括號後綴與日期後綴', () => {
  assert.equal(L.shortModel('GPT-5.6 Sol (xHigh)'), 'GPT-5.6 Sol');
  assert.equal(L.shortModel('DeepSeek-V4.1-Flash-20260910 (Max)'), 'DeepSeek-V4.1-Flash');
  assert.equal(L.shortModel('Grok 4.20 Beta (Reasoning, 0309)'), 'Grok 4.20 Beta');
  assert.equal(L.shortModel('gpt-4o-2024-05-13'), 'gpt-4o-2024-05-13');
});

test('labelPoints：第一點與簡稱改變的點', () => {
  const s = [
    { date: '2026-01-01', score: 1, model: 'A (High)' },
    { date: '2026-01-02', score: 2, model: 'A (Low)' },
    { date: '2026-01-03', score: 3, model: 'B' },
    { date: '2026-01-04', score: 4, model: 'B' },
    { date: '2026-01-05', score: 5, model: 'A' },
  ];
  assert.deepEqual(
    L.labelPoints(s).map((p) => [p.index, p.label]),
    [[0, 'A'], [2, 'B'], [4, 'A']],
  );
});

test('breakingEventsBetween：區間為 (from, to]，只取 breaking', () => {
  const events = [
    { date: '2025-05-16', label: 'x', breaking: true },
    { date: '2025-07-23', label: 'y', breaking: false },
  ];
  assert.equal(L.breakingEventsBetween(events, '2025-05-10', '2025-05-16').length, 1);
  assert.equal(L.breakingEventsBetween(events, '2025-05-16', '2025-05-20').length, 0);
  assert.equal(L.breakingEventsBetween(events, '2025-07-01', '2025-08-01').length, 0);
});

test('formatDelta 與 deltaClass', () => {
  assert.equal(L.formatDelta({ delta: 12, pct: 0.8 }), '▲ +12.0 (+0.80%)');
  assert.equal(L.formatDelta({ delta: -3, pct: -0.2 }), '▼ -3.0 (-0.20%)');
  assert.equal(L.formatDelta({ delta: 0, pct: 0 }), '— 0.0 (0.00%)');
  assert.equal(L.deltaClass(1), 'up');
  assert.equal(L.deltaClass(-1), 'down');
  assert.equal(L.deltaClass(0), 'flat');
});

test('sparklinePoints：座標縮放到 w x h，最小值在底、最大值在頂', () => {
  assert.equal(L.sparklinePoints([1, 2, 3], 100, 20), '0,20 50,10 100,0');
  assert.equal(L.sparklinePoints([5, 5], 100, 20), '0,10 100,10');
  assert.equal(L.sparklinePoints([], 100, 20), '');
});

test('escapeHtml：跳脫五個特殊字元', () => {
  assert.equal(L.escapeHtml('<a href="x">&\'</a>'), '&lt;a href=&quot;x&quot;&gt;&amp;&#39;&lt;/a&gt;');
});
```

- [ ] **Step 2: 執行測試，確認失敗**

Run: `node --test tests/logic.test.js`
Expected: FAIL，`Cannot find module '../js/logic.js'`

- [ ] **Step 3: 實作 `js/logic.js`**

```js
/* 看板的純邏輯：不碰 DOM，瀏覽器掛在 window.BoardLogic，Node 用 require 載入以便測試。 */
(function (root) {
  'use strict';

  var DAY_MS = 24 * 60 * 60 * 1000;
  var RANGE_DAYS = { '1M': 30, '3M': 91, '6M': 182, '1Y': 365 };

  function round1(x) { return Math.round(x * 10) / 10; }
  function round2(x) { return Math.round(x * 100) / 100; }

  // 'YYYY-MM-DD' 轉成 UTC 毫秒
  function toTime(dateStr) {
    var p = dateStr.split('-');
    return Date.UTC(+p[0], +p[1] - 1, +p[2]);
  }
  function toDateStr(ms) { return new Date(ms).toISOString().slice(0, 10); }

  // 區間按鈕對應的起始日期；ALL 回傳 null（表示從頭開始）
  function rangeStart(endDate, key) {
    if (key === 'ALL') return null;
    var days = RANGE_DAYS[key];
    if (!days) throw new Error('未知的區間：' + key);
    return toDateStr(toTime(endDate) - days * DAY_MS);
  }

  // 最後一點對比「days 天前（含）以前最近一點」的漲跌；找不到更早的點就用第一點
  function changeOver(series, days) {
    var last = series[series.length - 1];
    var cutoff = toTime(last.date) - days * DAY_MS;
    var base = series[0];
    for (var i = series.length - 1; i >= 0; i--) {
      if (toTime(series[i].date) <= cutoff) { base = series[i]; break; }
    }
    var delta = last.score - base.score;
    return {
      price: last.score,
      delta: round1(delta),
      pct: base.score ? round2(delta / base.score * 100) : 0,
    };
  }

  // 圖上標籤用的簡稱：去掉結尾括號與 8 位數日期
  function shortModel(name) {
    return name.replace(/\s*\([^)]*\)\s*$/, '').replace(/-\d{8}$/, '').trim();
  }

  // 需要標示模型名稱的點：第一點，以及簡稱與前一點不同的點
  function labelPoints(series) {
    var out = [];
    var prev = null;
    series.forEach(function (p, i) {
      var s = shortModel(p.model);
      if (s !== prev) out.push({ index: i, date: p.date, score: p.score, label: s });
      prev = s;
    });
    return out;
  }

  // 落在 (from, to] 的「計分方法變更」事件
  function breakingEventsBetween(events, from, to) {
    return events.filter(function (e) { return e.breaking && e.date > from && e.date <= to; });
  }

  function deltaClass(delta) { return delta > 0 ? 'up' : (delta < 0 ? 'down' : 'flat'); }

  function formatDelta(c) {
    var arrow = c.delta > 0 ? '▲' : (c.delta < 0 ? '▼' : '—');
    var sign = c.delta > 0 ? '+' : '';
    return arrow + ' ' + sign + c.delta.toFixed(1) + ' (' + sign + c.pct.toFixed(2) + '%)';
  }

  // 迷你走勢圖的 polyline points 字串
  function sparklinePoints(values, w, h) {
    if (!values.length) return '';
    var min = Math.min.apply(null, values);
    var max = Math.max.apply(null, values);
    var n = values.length;
    return values.map(function (v, i) {
      var x = n === 1 ? 0 : i / (n - 1) * w;
      var y = max === min ? h / 2 : h - (v - min) / (max - min) * h;
      return round2(x) + ',' + round2(y);
    }).join(' ');
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }

  var api = {
    rangeStart: rangeStart, changeOver: changeOver, shortModel: shortModel,
    labelPoints: labelPoints, breakingEventsBetween: breakingEventsBetween,
    deltaClass: deltaClass, formatDelta: formatDelta,
    sparklinePoints: sparklinePoints, escapeHtml: escapeHtml,
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.BoardLogic = api;
})(typeof window !== 'undefined' ? window : globalThis);
```

- [ ] **Step 4: 執行測試，確認通過**

Run: `node --test tests/logic.test.js`
Expected: 全部 pass，`# fail 0`。

- [ ] **Step 5: Commit**

```bash
git add js/logic.js tests/logic.test.js
git commit -F <訊息檔>
```
訊息：`新增前端純邏輯與單元測試`

---

### Task 5: 頁面骨架、樣式、第三方圖表庫

**Files:**
- Create: `index.html`、`css/style.css`、`lib/echarts.min.js`、`lib/echarts.LICENSE.txt`

- [ ] **Step 1: 下載 ECharts（固定版本）並驗證**

```bash
mkdir -p lib
CURL_SSL_BACKEND=schannel curl -sS --ssl-no-revoke -L -o lib/echarts.min.js -w "%{http_code} %{size_download}\n" "https://cdn.jsdelivr.net/npm/echarts@5.6.0/dist/echarts.min.js"
CURL_SSL_BACKEND=schannel curl -sS --ssl-no-revoke -L -o lib/echarts.LICENSE.txt -w "%{http_code} %{size_download}\n" "https://cdn.jsdelivr.net/npm/echarts@5.6.0/LICENSE"
head -c 300 lib/echarts.min.js; echo
head -n 3 lib/echarts.LICENSE.txt
```
Expected: 兩個都是 `200`；`echarts.min.js` 大於 500 KB，開頭是 JS 註解或 `!function`；授權檔開頭含 `Apache License`。若回傳 404 或內容是 HTML，改查 npm 上 5.x 的最新版本號再下載，並把版本號寫進 `README.md`。

- [ ] **Step 2: 建立 `index.html`**

```html
<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AI 股市看板｜Arena 分數走勢</title>
  <link rel="stylesheet" href="css/style.css">
</head>
<body>
  <div id="error" class="error" role="alert" hidden></div>
  <header class="topbar">
    <h1>AI 股市看板</h1>
    <span class="sub">以 Arena 文字排行榜（Style Control）分數當「股價」，每家公司取最高分模型</span>
  </header>
  <div id="ticker" class="ticker" aria-label="最新行情"></div>
  <main class="layout">
    <section class="chart-panel">
      <div class="toolbar" id="ranges" role="group" aria-label="時間區間"></div>
      <div id="chart" class="chart" role="img" aria-label="各家 AI 公司 Arena 分數走勢折線圖"></div>
    </section>
    <aside class="quotes" id="quotes" aria-label="報價列表"></aside>
  </main>
  <footer class="footer" id="footer"></footer>

  <script src="lib/echarts.min.js"></script>
  <script src="data/data.js"></script>
  <script src="js/logic.js"></script>
  <script src="js/ticker.js"></script>
  <script src="js/board.js"></script>
  <script src="js/chart.js"></script>
  <script src="js/app.js"></script>
</body>
</html>
```

- [ ] **Step 3: 建立 `css/style.css`**

```css
:root {
  --bg: #0d1117;
  --panel: #161b22;
  --line: #2a313c;
  --text: #e6edf3;
  --muted: #8b949e;
  --up: #ff4d4f;    /* 台股慣例：紅漲 */
  --down: #22c55e;  /* 綠跌 */
  --flat: #8b949e;
}
* { box-sizing: border-box; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font: 14px/1.5 "Segoe UI", "Microsoft JhengHei", "PingFang TC", system-ui, sans-serif;
}
.error { background: #5b1d1d; color: #ffd7d7; padding: 12px 16px; }
.topbar { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 12px; padding: 12px 16px; }
.topbar h1 { margin: 0; font-size: 20px; }
.sub { color: var(--muted); font-size: 13px; }

/* 跑馬燈：內容複製兩份，捲動到 -50% 時無縫接回起點 */
.ticker { overflow: hidden; white-space: nowrap; background: var(--panel); border-block: 1px solid var(--line); }
.ticker-track { display: inline-block; padding: 6px 0; animation: scroll 45s linear infinite; }
.ticker:hover .ticker-track { animation-play-state: paused; }
.ticker-item { display: inline-block; margin: 0 24px; font-variant-numeric: tabular-nums; }
.ticker-item .name { font-weight: 600; }
.dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }
@keyframes scroll { from { transform: translateX(0); } to { transform: translateX(-50%); } }
@media (prefers-reduced-motion: reduce) {
  .ticker-track { animation: none; }
  .ticker { overflow-x: auto; }
}

.up { color: var(--up); }
.down { color: var(--down); }
.flat { color: var(--flat); }

.layout { display: grid; grid-template-columns: minmax(0, 1fr) 340px; gap: 12px; padding: 12px 16px; }
@media (max-width: 900px) { .layout { grid-template-columns: minmax(0, 1fr); } }

.chart-panel { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 8px; }
.toolbar { display: flex; gap: 6px; padding: 4px 4px 8px; }
.toolbar button {
  background: transparent; color: var(--muted); border: 1px solid var(--line);
  border-radius: 6px; padding: 4px 12px; cursor: pointer; font: inherit;
}
.toolbar button[aria-pressed="true"] { color: var(--text); background: #263040; border-color: #3b4a60; }
.chart { height: 560px; }

.quotes { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 4px; align-self: start; }
.quote-row {
  display: grid; grid-template-columns: 1fr auto; grid-template-areas: "name price" "model delta" "spark spark";
  gap: 0 8px; width: 100%; text-align: left; background: transparent; color: inherit;
  border: 0; border-bottom: 1px solid var(--line); padding: 8px; cursor: pointer; font: inherit;
}
.quote-row:last-child { border-bottom: 0; }
.quote-row:hover { background: #1c232d; }
.quote-row.off { opacity: 0.4; }
.quote-row .q-name { grid-area: name; font-weight: 600; }
.quote-row .q-price { grid-area: price; text-align: right; font-variant-numeric: tabular-nums; font-weight: 600; }
.quote-row .q-model { grid-area: model; color: var(--muted); font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.quote-row .q-delta { grid-area: delta; text-align: right; font-size: 12px; font-variant-numeric: tabular-nums; }
.quote-row svg { grid-area: spark; width: 100%; height: 24px; margin-top: 4px; }

.footer { color: var(--muted); font-size: 12px; padding: 8px 16px 24px; }
.footer a { color: #79c0ff; }

/* ECharts tooltip 內容 */
.tt-date { font-weight: 600; margin-bottom: 4px; }
.tt-row { white-space: nowrap; }
.tt-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }
.tt-model { color: var(--muted); margin-left: 4px; }
.tt-note { margin-top: 6px; color: #ffd54a; white-space: normal; max-width: 280px; }
```

- [ ] **Step 4: 確認檔案存在、行尾為 LF**

```bash
git add index.html css/style.css lib/
git ls-files --eol index.html css/style.css lib/echarts.min.js
ls -la lib/
```
Expected: `w/` 欄顯示 `lf`（或 `w/-text` 之類不是 `crlf` 的值）；`lib/echarts.min.js` 大於 500 KB。

- [ ] **Step 5: Commit**

```bash
git add index.html css/style.css lib/
git commit -F <訊息檔>
```
訊息：`新增頁面骨架、樣式與 ECharts 圖表庫`

---

### Task 6: 前端元件與組裝

**Files:**
- Create: `js/ticker.js`、`js/board.js`、`js/chart.js`、`js/app.js`

> 開始前先呼叫 `dataviz` skill（若可用），對照其配色、標籤與互動規範檢查本 Task 的圖表設定；有衝突時以該 skill 與設計文件的決定為準，並把調整記在 commit 訊息。

- [ ] **Step 1: 建立 `js/ticker.js`**

```js
/* 頂端跑馬燈。文字一律用 textContent，不拼接 HTML。 */
(function (root) {
  'use strict';
  var L = root.BoardLogic;

  function item(company, hidden) {
    var c = L.changeOver(company.series, 7);
    var el = document.createElement('span');
    el.className = 'ticker-item';
    if (hidden) el.setAttribute('aria-hidden', 'true');

    var dot = document.createElement('span');
    dot.className = 'dot';
    dot.style.background = company.color;

    var name = document.createElement('span');
    name.className = 'name';
    name.textContent = company.name;

    var price = document.createElement('span');
    price.textContent = ' ' + c.price.toFixed(1) + ' ';

    var delta = document.createElement('span');
    delta.className = L.deltaClass(c.delta);
    delta.textContent = L.formatDelta(c);

    el.append(dot, name, price, delta);
    return el;
  }

  function render(container, companies) {
    container.textContent = '';
    var track = document.createElement('div');
    track.className = 'ticker-track';
    // 同一組內容放兩份，CSS 捲動 -50% 即可無縫循環
    [false, true].forEach(function (hidden) {
      companies.forEach(function (c) { track.appendChild(item(c, hidden)); });
    });
    container.appendChild(track);
  }

  root.BoardTicker = { render: render };
})(window);
```

- [ ] **Step 2: 建立 `js/board.js`**

```js
/* 右側報價列表：現價、漲跌（對比 7 天前）、迷你走勢圖；點擊切換該公司線條顯示。 */
(function (root) {
  'use strict';
  var L = root.BoardLogic;
  var SVG_NS = 'http://www.w3.org/2000/svg';
  var SPARK_DAYS = 90;   // 迷你圖只畫最近 90 個資料點
  var W = 100, H = 24;

  function sparkline(company) {
    var vals = company.series.slice(-SPARK_DAYS).map(function (p) { return p.score; });
    var svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    svg.setAttribute('preserveAspectRatio', 'none');
    svg.setAttribute('aria-hidden', 'true');
    var line = document.createElementNS(SVG_NS, 'polyline');
    line.setAttribute('points', L.sparklinePoints(vals, W, H));
    line.setAttribute('fill', 'none');
    line.setAttribute('stroke', company.color);
    line.setAttribute('stroke-width', '1.5');
    line.setAttribute('vector-effect', 'non-scaling-stroke');
    svg.appendChild(line);
    return svg;
  }

  function cell(cls, text) {
    var el = document.createElement('span');
    el.className = cls;
    el.textContent = text;
    return el;
  }

  function row(company, onToggle) {
    var last = company.series[company.series.length - 1];
    var c = L.changeOver(company.series, 7);

    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'quote-row';
    btn.setAttribute('aria-pressed', 'true');
    btn.title = '點一下顯示／隱藏 ' + company.name;

    var name = cell('q-name', company.name);
    var dot = document.createElement('span');
    dot.className = 'dot';
    dot.style.background = company.color;
    name.prepend(dot);

    btn.append(
      name,
      cell('q-price', c.price.toFixed(1)),
      cell('q-model', L.shortModel(last.model)),
      cell('q-delta ' + L.deltaClass(c.delta), L.formatDelta(c)),
      sparkline(company)
    );
    btn.addEventListener('click', function () {
      var on = btn.getAttribute('aria-pressed') !== 'true';
      btn.setAttribute('aria-pressed', String(on));
      btn.classList.toggle('off', !on);
      onToggle(company, on);
    });
    return btn;
  }

  function render(container, companies, onToggle) {
    container.textContent = '';
    companies.forEach(function (c) { container.appendChild(row(c, onToggle)); });
  }

  root.BoardQuotes = { render: render };
})(window);
```

- [ ] **Step 3: 建立 `js/chart.js`**

```js
/* 主圖：ECharts 折線、模型名稱標籤、十字線、tooltip、事件線、區間縮放。 */
(function (root) {
  'use strict';
  var L = root.BoardLogic;
  var MUTED = '#8b949e';
  var GRID = '#1f2630';

  function create(el, data) {
    var chart = echarts.init(el);

    // 全域日期軸（tooltip 判斷「跨越方法變更」用）
    var dateSet = {};
    data.companies.forEach(function (c) { c.series.forEach(function (p) { dateSet[p.date] = 1; }); });
    var dates = Object.keys(dateSet).sort();

    var series = data.companies.map(function (c) {
      var labels = {};
      L.labelPoints(c.series).forEach(function (p) { labels[p.index] = p.label; });
      return {
        id: c.id,
        name: c.name,
        type: 'line',
        showSymbol: true,
        // 只有「換模型」的點畫圓點，其餘大小為 0
        symbolSize: function (val, params) { return labels[params.dataIndex] ? 7 : 0; },
        lineStyle: { width: 2, color: c.color },
        itemStyle: { color: c.color },
        emphasis: { focus: 'series' },
        label: { show: false },
        labelLayout: { hideOverlap: true },
        data: c.series.map(function (p, i) {
          var d = { value: [p.date, p.score], model: p.model };
          if (labels[i] !== undefined) {
            d.label = { show: true, formatter: labels[i], position: 'top', color: c.color, fontSize: 11 };
          }
          return d;
        }),
      };
    });

    // 事件線放在專屬的空資料序列上，避免使用者隱藏某家公司時事件線跟著消失
    series.push({
      id: '__events',
      name: '__events',
      type: 'line',
      data: [],
      silent: true,
      markLine: {
        silent: true,
        symbol: 'none',
        lineStyle: { type: 'dashed', color: MUTED },
        label: { color: MUTED, fontSize: 11, position: 'insideStartTop', rotate: 90 },
        data: (data.events || []).map(function (e) {
          return { xAxis: e.date, label: { formatter: e.date + ' ' + e.label } };
        }),
      },
    });

    function tooltipFormatter(params) {
      if (!params.length) return '';
      var date = params[0].data.value[0];
      var idx = dates.indexOf(date);
      var prev = idx > 0 ? dates[idx - 1] : date;
      var rows = params.slice()
        .sort(function (a, b) { return b.data.value[1] - a.data.value[1]; })
        .map(function (p) {
          return '<div class="tt-row"><span class="tt-dot" style="background:' + L.escapeHtml(p.color) + '"></span>' +
            L.escapeHtml(p.seriesName) + ' <b>' + p.data.value[1].toFixed(1) + '</b>' +
            '<span class="tt-model">' + L.escapeHtml(p.data.model) + '</span></div>';
        });
      var notes = L.breakingEventsBetween(data.events || [], prev, date).map(function (e) {
        return '<div class="tt-note">⚠ ' + L.escapeHtml(e.date) + ' ' + L.escapeHtml(e.label) +
          '：此日之後的分數與之前不可直接比較</div>';
      });
      return '<div class="tt-date">' + L.escapeHtml(date) + '</div>' + rows.join('') + notes.join('');
    }

    chart.setOption({
      animation: false,
      backgroundColor: 'transparent',
      grid: { left: 52, right: 24, top: 24, bottom: 64 },
      legend: { show: false, data: data.companies.map(function (c) { return c.name; }) },
      tooltip: {
        trigger: 'axis',
        confine: true,
        backgroundColor: '#161b22',
        borderColor: '#2a313c',
        textStyle: { color: '#e6edf3' },
        axisPointer: { type: 'cross', label: { backgroundColor: '#30363d' } },
        formatter: tooltipFormatter,
      },
      xAxis: {
        type: 'time',
        axisLine: { lineStyle: { color: '#2a313c' } },
        axisLabel: { color: MUTED },
        splitLine: { show: false },
      },
      yAxis: {
        type: 'value',
        scale: true,
        axisLabel: { color: MUTED },
        splitLine: { lineStyle: { color: GRID } },
      },
      dataZoom: [
        { type: 'inside' },
        { type: 'slider', height: 24, bottom: 10, textStyle: { color: MUTED }, borderColor: '#2a313c' },
      ],
      series: series,
    });

    // 切換區間：ALL 從第一個日期開始，其餘從最後日期往回推
    function setRange(key) {
      var end = dates[dates.length - 1];
      var start = L.rangeStart(end, key) || dates[0];
      chart.dispatchAction({
        type: 'dataZoom',
        startValue: echarts.time.parse(start).getTime(),
        endValue: echarts.time.parse(end).getTime(),
      });
    }

    function setVisible(company, on) {
      chart.dispatchAction({ type: on ? 'legendSelect' : 'legendUnSelect', name: company.name });
    }

    window.addEventListener('resize', function () { chart.resize(); });
    return { chart: chart, setRange: setRange, setVisible: setVisible };
  }

  root.BoardChart = { create: create };
})(window);
```

- [ ] **Step 4: 建立 `js/app.js`**

```js
/* 組裝：檢查資料、渲染各元件、區間按鈕、頁尾。 */
(function () {
  'use strict';

  function showError(msg) {
    var el = document.getElementById('error');
    el.textContent = msg;
    el.hidden = false;
  }

  if (typeof echarts === 'undefined') {
    showError('找不到圖表庫（lib/echarts.min.js 沒有載入）。');
    return;
  }
  var data = window.BOARD_DATA;
  if (!data || !Array.isArray(data.companies) || !data.companies.length) {
    showError('找不到資料（data/data.js 缺失或格式錯誤）。請先執行 scripts/build_data.py。');
    return;
  }

  var view = BoardChart.create(document.getElementById('chart'), data);
  BoardTicker.render(document.getElementById('ticker'), data.companies);
  BoardQuotes.render(document.getElementById('quotes'), data.companies, view.setVisible);

  // 區間按鈕
  var ranges = ['1M', '3M', '6M', '1Y', 'ALL'];
  var bar = document.getElementById('ranges');
  function select(key) {
    Array.prototype.forEach.call(bar.children, function (b) {
      b.setAttribute('aria-pressed', String(b.dataset.key === key));
    });
    view.setRange(key);
  }
  ranges.forEach(function (key) {
    var b = document.createElement('button');
    b.type = 'button';
    b.dataset.key = key;
    b.textContent = key;
    b.addEventListener('click', function () { select(key); });
    bar.appendChild(b);
  });
  select('ALL');

  // 頁尾：資料來源（CC-BY-4.0 要求標示）與免責
  var footer = document.getElementById('footer');
  var link = document.createElement('a');
  link.href = data.source.url;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.textContent = data.source.name;
  footer.append(
    '資料來源：',
    link,
    '（' + data.source.license + '）。分數為 Arena 的人類偏好投票結果，僅供娛樂參考；' +
    '本站為個人專案，與 Arena／LMArena 無關。資料產生時間：' + data.generatedAt + '。'
  );
})();
```

- [ ] **Step 5: 靜態檢查語法**

`node --check` 一次只檢查一個檔，所以逐一執行：
```bash
for f in js/ticker.js js/board.js js/chart.js js/app.js; do node --check "$f" && echo "ok $f"; done
```
Expected: 四行 `ok`。

- [ ] **Step 6: Commit**

```bash
git add js/ticker.js js/board.js js/chart.js js/app.js
git commit -F <訊息檔>
```
訊息：`新增跑馬燈、報價列表、主圖與頁面組裝`

---

### Task 7: 瀏覽器煙霧測試與目視驗證

**Files:**
- Create: `tests/ui_smoke.py`

- [ ] **Step 1: 建立 `tests/ui_smoke.py`**

```python
"""選用的瀏覽器煙霧測試：需另外安裝 playwright（不在 requirements.txt）。

用法（專案根目錄）：py -X utf8 tests/ui_smoke.py
截圖寫到 .cache/shots/，請人工打開檢查。
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / ".cache" / "shots"


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto((ROOT / "index.html").as_uri())
        page.wait_for_selector("#chart canvas")
        page.wait_for_timeout(800)
        page.screenshot(path=str(SHOTS / "01-all.png"))

        quotes = page.locator("#quotes .quote-row").count()
        ticker = page.locator("#ticker .ticker-item").count()
        buttons = page.locator("#ranges button").count()
        print(f"報價列 {quotes}、跑馬燈項目 {ticker}、區間按鈕 {buttons}")
        if (quotes, ticker, buttons) != (8, 16, 5):
            errors.append("元件數量不符（預期 8 / 16 / 5）")

        page.click("#ranges button:has-text('6M')")
        page.wait_for_timeout(500)
        page.screenshot(path=str(SHOTS / "02-6m.png"))

        box = page.locator("#chart").bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.4)
        page.wait_for_timeout(400)
        page.screenshot(path=str(SHOTS / "03-hover.png"))

        page.locator("#quotes .quote-row").nth(0).click()
        page.wait_for_timeout(400)
        pressed = page.locator("#quotes .quote-row").nth(0).get_attribute("aria-pressed")
        page.screenshot(path=str(SHOTS / "04-toggled-off.png"))
        if pressed != "false":
            errors.append("點擊報價列後 aria-pressed 應為 false")

        browser.close()

    if errors:
        print("FAIL:", *errors, sep="\n  ")
        sys.exit(1)
    print("OK，截圖在 .cache/shots/")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 執行煙霧測試**

Run: `py -X utf8 tests/ui_smoke.py`
Expected: `報價列 8、跑馬燈項目 16、區間按鈕 5` 與 `OK`。若找不到瀏覽器，先 `py -m playwright install chromium`（若被 TLS 攔截擋住，改用 `channel="msedge"` 已是內建備援）。有 console error 就先修，不要往下做。

- [ ] **Step 3: 目視檢查四張截圖**

用 Read 工具打開 `.cache/shots/01-all.png`、`02-6m.png`、`03-hover.png`、`04-toggled-off.png`，逐項確認：
1. 8 條線都在、顏色可區分，沒有線的顏色是紅或綠。
2. 折線上有模型名稱標籤，且換代點有圓點；標籤沒有糊成一團（重疊的會被自動隱藏）。
3. 兩條事件虛線（2025-05-16、2025-07-23）有出現並帶文字。若**沒有**出現，把 `markLine` 改掛到第一家公司的序列上再測，並在程式註解寫明原因。
4. hover 截圖有十字線與 tooltip，顯示各家分數與模型；游標在 2025-05-16 附近時 tooltip 底部有黃色警示。
5. 6M 截圖的 X 軸範圍縮到近半年，Y 軸自動貼合。
6. 點擊報價列後該公司線條消失，報價列變淡。
7. 跑馬燈漲跌色：上漲紅、下跌綠。

**不要**在沒有逐項看過截圖的情況下宣稱完成。有問題就修，修完重跑 Step 2 與 Step 3。

- [ ] **Step 4: 驗證錯誤處理**

暫時把 `data/data.js` 改名再開頁面，確認頁面頂端出現紅色錯誤訊息而不是空白，再改回原名：
```bash
mv data/data.js data/data.js.bak
py -X utf8 -c "from playwright.sync_api import sync_playwright as s; from pathlib import Path; p=s().start(); b=p.chromium.launch(); pg=b.new_page(); pg.goto((Path('index.html').resolve()).as_uri()); pg.wait_for_timeout(500); print(pg.locator('#error').inner_text()); b.close(); p.stop()"
mv data/data.js.bak data/data.js
git status --short
```
Expected: 印出「找不到資料（data/data.js 缺失或格式錯誤）。請先執行 scripts/build_data.py。」；`git status` 沒有 `data/data.js` 的異動。

- [ ] **Step 5: Commit**

```bash
git add tests/ui_smoke.py
git commit -F <訊息檔>
```
訊息：`新增瀏覽器煙霧測試`（若 Step 3 有修正前端，一併 `git add` 並在訊息中說明）

---

### Task 8: README、部署標頭、隱私掃描

**Files:**
- Create: `README.md`、`_headers`

- [ ] **Step 1: 建立 `_headers`**

```
/data/*
  Cache-Control: no-cache
```
此檔是 Cloudflare 靜態資源託管的標頭設定；是否生效要在實際部署後用 `curl -I` 驗證，**部署前不要宣稱已生效**。

- [ ] **Step 2: 建立 `README.md`**

````markdown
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
````

- [ ] **Step 3: 隱私掃描（工作區與歷史）**

比對字串在執行時才從本機環境取得，**不要把帳號、信箱、公司網域寫進這份計畫或任何檔案**：

```bash
git add -A
EMAIL="$(git config --global user.email)"
git grep -n -i -F -e "$(whoami)" -e "${EMAIL#*@}" -e "${EMAIL%@*}" -e "C:/Us""ers" -e 'C:\Us''ers' -- . ; echo "grep exit=$?"
git log --format='%an <%ae>%n%cn <%ce>' | sort -u
git ls-files | grep -E "^\.(cache|venv)/" ; echo "tracked cache/venv exit=$?"
```
Expected：
- 第一個 `git grep` **沒有任何輸出**（`exit=1`）。若有輸出，改掉該處（路徑改相對路徑，姓名／公司字樣刪除）並重新掃描；已 commit 的內容要用新 commit 修正**並在推送前**確認歷史也乾淨，必要時 `git rebase`／重建歷史（本倉庫尚未推送，可以改寫）。
- 另外對每個 commit 的內容也掃一次：`git log -p | grep -n -i -F -e "$(whoami)" -e "${EMAIL#*@}"`，預期沒有輸出。
- 作者清單只有 `poiu60177 <…@users.noreply.github.com>`。
- 最後一行 `exit=1`（沒有任何被追蹤的 `.cache/`、`.venv/`）。

- [ ] **Step 4: 全部測試最後跑一次**

```bash
.venv/Scripts/python.exe -I -X utf8 -m unittest discover -s tests -v
node --test tests/logic.test.js
```
Expected: Python 與 Node 測試全部通過。

- [ ] **Step 5: Commit**

```bash
git commit -F <訊息檔>
```
訊息：`新增 README、Cloudflare 標頭設定`

---

### Task 9: 發布到 GitHub（需使用者再次確認）

**Files:** 無

- [ ] **Step 1: 停下來向使用者確認**

建立**公開**倉庫並推送是對外動作且不易撤回。向使用者列出：倉庫 `poiu60177/ai-stock-board`、公開、會推送的 commit 數量與 `git log --oneline`、Task 8 隱私掃描的結果。以獨立一段文字詢問：「要把這個專案建立為 GitHub 公開倉庫 poiu60177/ai-stock-board 並推送 main 嗎？」得到明確同意才繼續。

- [ ] **Step 2: 詢問是否加 LICENSE**

程式碼預設沒有授權檔（等同保留所有權利）。詢問使用者要不要加 MIT 或其他授權；要加就新增 `LICENSE`、更新 README 一行並 commit，再回到隱私掃描一次。

- [ ] **Step 3: 建立倉庫並推送**

```bash
gh repo create poiu60177/ai-stock-board --public --source . --remote origin --push --description "AI 股市看板：把 Arena 排行榜分數做成股市折線圖"
```
Expected: 輸出倉庫網址，推送成功。若遇 TLS 攔截，改用 `git -c http.sslBackend=schannel push -u origin main`。

- [ ] **Step 4: 回讀驗證**

```bash
gh repo view poiu60177/ai-stock-board --json visibility,url,defaultBranchRef --jq '.'
git remote get-url origin | sed -E 's#//[^@/]*@#//#'
gh api repos/poiu60177/ai-stock-board/commits --jq '.[].commit.author.email' | sort -u
```
Expected: `visibility` 為 `PUBLIC`；遠端網址不含 token；遠端 commit 作者信箱只有 noreply。

- [ ] **Step 5: 記錄工作**

呼叫 `/daily-log` 記錄本次工作。
