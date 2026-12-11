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
