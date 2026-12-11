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
