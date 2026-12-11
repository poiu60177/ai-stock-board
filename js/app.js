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
