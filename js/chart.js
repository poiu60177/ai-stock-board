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
