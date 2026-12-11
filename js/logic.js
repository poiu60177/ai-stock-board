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
