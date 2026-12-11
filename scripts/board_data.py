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
