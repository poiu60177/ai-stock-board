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
