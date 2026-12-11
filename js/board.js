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
