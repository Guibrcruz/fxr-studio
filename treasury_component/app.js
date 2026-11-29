/* Treasury Studio chart component */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const COLORS = {
    strategy: "#00c2a8",
    fixed: "#f0a43a",
    spy: "#9aa4b2",
    rsp: "#4c8dff",
    sphq: "#f0b90b",
    bnd: "#ef5350",
    yield: "#4c8dff",
    rising: "#4c8dff",
    falling: "#f0a43a",
  };
  const ASSETS = ["SPY", "RSP", "SPHQ", "BND"];
  const state = { payload: null, view: "growth", range: "max", log: true, chart: null, ro: null };

  function fmtPct(v, digits) {
    if (v == null || !isFinite(v)) return "—";
    return (v * 100).toFixed(digits == null ? 1 : digits) + "%";
  }
  function fmtX(v) {
    if (v == null || !isFinite(v)) return "—";
    return v.toFixed(2) + "x";
  }
  function fmtYield(v) {
    if (v == null || !isFinite(v)) return "—";
    return v.toFixed(2) + "%";
  }
  function fmtDate(time) {
    if (!time) return "";
    if (typeof time === "string") {
      const d = new Date(time + "T00:00:00Z");
      return d.getUTCDate() + " " + MONTHS[d.getUTCMonth()] + " " + d.getUTCFullYear();
    }
    if (time.year) return time.day + " " + MONTHS[time.month - 1] + " " + time.year;
    return "";
  }
  function timeKey(time) {
    if (typeof time === "string") return time;
    if (time && time.year) {
      return time.year + "-" + String(time.month).padStart(2, "0") + "-" + String(time.day).padStart(2, "0");
    }
    return "";
  }
  function isoDate(d) {
    return d.getUTCFullYear() + "-" + String(d.getUTCMonth() + 1).padStart(2, "0") + "-" + String(d.getUTCDate()).padStart(2, "0");
  }
  function lastTime(series) {
    return series && series.length ? series[series.length - 1].time : null;
  }
  function pctFormat(digits) {
    return {
      type: "custom",
      formatter: (v) => (v * 100).toFixed(digits == null ? 1 : digits) + "%",
      minMove: 0.0001,
    };
  }
  function yieldFormat() {
    return {
      type: "custom",
      formatter: (v) => v.toFixed(2) + "%",
      minMove: 0.01,
    };
  }
  function tickLabel(time) {
    let d;
    if (typeof time === "string") d = new Date(time + "T00:00:00Z");
    else if (time && time.year) d = new Date(Date.UTC(time.year, time.month - 1, time.day));
    else if (typeof time === "number") d = new Date(time * 1000);
    else return "";
    if (isNaN(d.getTime())) return "";
    const month = d.getUTCMonth();
    const year = d.getUTCFullYear();
    if (month !== 0 && state.range !== "1y") return "";
    return month === 0 ? String(year) : MONTHS[month] + " '" + String(year).slice(-2);
  }

  function setFrameHeight() {
    window.parent.postMessage({ isStreamlitMessage: true, type: "streamlit:setFrameHeight", height: 610 }, "*");
  }

  /* ------------------------------------------------------------------ */
  /* chart                                                               */
  /* ------------------------------------------------------------------ */
  function createChart() {
    const el = $("chart");
    if (!el) return null;
    if (state.ro) {
      state.ro.disconnect();
      state.ro = null;
    }
    if (state.chart) {
      try { state.chart.remove(); } catch (e) { /* ignore */ }
      state.chart = null;
    }
    el.innerHTML = "";

    const chart = LightweightCharts.createChart(el, {
      width: el.clientWidth,
      height: el.clientHeight,
      layout: {
        background: { type: LightweightCharts.ColorType.Solid, color: "#0b0e11" },
        textColor: "#8b96a8",
        fontSize: 10,
        fontFamily: "Inter, Segoe UI, system-ui, sans-serif",
        attributionLogo: true,
      },
      grid: { vertLines: { color: "#141a23" }, horzLines: { color: "#141a23" } },
      crosshair: {
        mode: LightweightCharts.CrosshairMode.Normal,
        vertLine: { color: "#3a4556", width: 1, style: LightweightCharts.LineStyle.Dashed, labelBackgroundColor: "#1c2330" },
        horzLine: { color: "#3a4556", width: 1, style: LightweightCharts.LineStyle.Dashed, labelBackgroundColor: "#1c2330" },
      },
      rightPriceScale: { borderColor: "#232b38", scaleMargins: { top: 0.14, bottom: 0.09 } },
      timeScale: {
        borderColor: "#232b38",
        timeVisible: false,
        secondsVisible: false,
        rightOffset: 0,
        barSpacing: 5,
        minBarSpacing: 0.02,
        tickMarkFormatter: tickLabel,
      },
      handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
      handleScale: { axisPressedMouseMove: true, mouseWheel: true, pinch: true },
      localization: {
        priceFormatter: (v) => v.toFixed(2),
      },
      watermark: {
        visible: true,
        text: "TREASURY STUDIO",
        color: "rgba(255,255,255,.025)",
        fontSize: 42,
        fontFamily: "Inter, Segoe UI, sans-serif",
        horzAlign: "center",
        vertAlign: "center",
      },
    });
    state.chart = chart;

    state.ro = new ResizeObserver(() => {
      if (!state.chart) return;
      const box = $("chart");
      state.chart.applyOptions({ width: box.clientWidth, height: box.clientHeight });
      applyRange();
    });
    state.ro.observe(el);
    return chart;
  }

  function setRangeByIndex(startIdx, endIdx) {
    if (!state.chart) return;
    const ts = state.chart.timeScale();
    const n = Math.max(1, endIdx - startIdx + 1);
    const padBars = Math.max(2, Math.min(120, Math.round(n * 0.03)));
    const width = Math.max(120, ts.width());
    const spacing = Math.max(0.02, Math.min(5, width / (n + 2 * padBars)));
    ts.applyOptions({ barSpacing: spacing, rightOffset: 0 });
    ts.setVisibleLogicalRange({ from: startIdx - padBars, to: endIdx + padBars });
  }

  function activeSeries() {
    const p = state.payload;
    if (!p) return [];
    if (state.view === "price") return p.prices.candles;
    if (state.view === "exposure") return p.exposure.equity;
    if (state.view === "signal") return p.signal.yield;
    if (state.view === "drawdown") return p.drawdown.strategy;
    if (state.view === "rolling") return p.rolling.strategy;
    return p.growth.strategy;
  }

  function applyRange() {
    if (!state.chart || !state.payload) return;
    const series = activeSeries();
    if (!series.length) return;
    let startIdx = 0;
    const endIdx = series.length - 1;
    if (state.range !== "max") {
      const years = state.range === "5y" ? 5 : state.range === "3y" ? 3 : 1;
      const last = lastTime(series);
      const end = new Date(last + "T00:00:00Z");
      const start = new Date(Date.UTC(end.getUTCFullYear() - years, end.getUTCMonth(), end.getUTCDate()));
      const startStr = isoDate(start);
      const found = series.findIndex((d) => d.time >= startStr);
      if (found >= 0) startIdx = found;
    }
    setRangeByIndex(startIdx, endIdx);
  }

  function addBaseline(chart, series, value, title) {
    series.createPriceLine({
      price: value,
      color: "#3a4556",
      lineWidth: 1,
      lineStyle: LightweightCharts.LineStyle.Dashed,
      axisLabelVisible: false,
      title: title || "",
    });
  }

  /* ------------------------------------------------------------------ */
  /* views                                                               */
  /* ------------------------------------------------------------------ */
  function renderGrowth(chart) {
    const p = state.payload;
    const s = chart.addLineSeries({ color: COLORS.strategy, lineWidth: 2, priceLineVisible: false, lastValueVisible: true, title: "Strategy" });
    const f = chart.addLineSeries({ color: COLORS.fixed, lineWidth: 1.4, lineStyle: LightweightCharts.LineStyle.Dashed, priceLineVisible: false, lastValueVisible: false, title: "" });
    const b = chart.addLineSeries({ color: COLORS.spy, lineWidth: 1.2, priceLineVisible: false, lastValueVisible: true, title: "SPY" });
    s.setData(p.growth.strategy);
    f.setData(p.growth.fixed);
    b.setData(p.growth.spy);
    addBaseline(chart, s, 1.0, "1.0x");
    chart.priceScale("right").applyOptions({
      mode: state.log ? LightweightCharts.PriceScaleMode.Logarithmic : LightweightCharts.PriceScaleMode.Normal,
    });
    chart.applyOptions({ localization: { priceFormatter: (v) => v.toFixed(2) + "x" } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setGrowthLegend(); return; }
      const sv = param.seriesData.get(s), fv = param.seriesData.get(f), bv = param.seriesData.get(b);
      $("legend").innerHTML =
        "<span style='color:" + COLORS.strategy + "'>Strategy</span> <b>" + fmtX(sv && sv.value) + "</b>" +
        " · <span style='color:" + COLORS.fixed + "'>Fixed mix</span> <b>" + fmtX(fv && fv.value) + "</b>" +
        " · <span style='color:" + COLORS.spy + "'>SPY</span> <b>" + fmtX(bv && bv.value) + "</b>" +
        " · <span class='muted'>" + fmtDate(param.time) + "</span>";
    });
    setGrowthLegend();
  }

  function setGrowthLegend() {
    const f = state.payload.growth.final;
    $("legend").innerHTML =
      "<span style='color:" + COLORS.strategy + "'>Strategy</span> <b>" + fmtX(f.strategy) + "</b>" +
      " · <span style='color:" + COLORS.fixed + "'>Fixed mix</span> <b>" + fmtX(f.fixed) + "</b>" +
      " · <span style='color:" + COLORS.spy + "'>SPY</span> <b>" + fmtX(f.spy) + "</b>";
  }

  function renderPrice(chart) {
    const p = state.payload;
    const candles = chart.addCandlestickSeries({
      upColor: "#26a69a",
      downColor: "#ef5350",
      borderVisible: false,
      wickUpColor: "#26a69a",
      wickDownColor: "#ef5350",
      priceLineVisible: true,
      priceLineColor: "#4c8dff",
      priceLineStyle: LightweightCharts.LineStyle.Dotted,
      priceFormat: { type: "price", precision: 2, minMove: 0.01 },
    });
    candles.setData(p.prices.candles);
    const markers = p.prices.trades.map((t) => ({
      time: t.execDate,
      position: t.action === "buy" ? "belowBar" : "aboveBar",
      color: t.action === "buy" ? "#26a69a" : "#ef5350",
      shape: t.action === "buy" ? "arrowUp" : "arrowDown",
      text: "",
      size: 1,
    }));
    candles.setMarkers(markers);
    const tradeByDate = {};
    for (const t of p.prices.trades) tradeByDate[t.execDate] = t;
    chart.applyOptions({ localization: { priceFormatter: (v) => v.toFixed(2) } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setPriceLegend(); return; }
      const c = param.seriesData.get(candles);
      if (c) {
        const trade = tradeByDate[timeKey(param.time)];
        const tradeText = trade
          ? " · <span style='color:" + (trade.action === "buy" ? "#26a69a" : "#ef5350") + "'>" +
            trade.action.toUpperCase() + " @ " + trade.price.toFixed(2) + "</span>"
          : "";
        $("legend").innerHTML =
          "O <b>" + c.open.toFixed(2) + "</b> H <b>" + c.high.toFixed(2) + "</b> L <b>" + c.low.toFixed(2) +
          "</b> C <b>" + c.close.toFixed(2) + "</b>" + tradeText +
          " · <span class='muted'>" + fmtDate(param.time) + "</span>";
      } else {
        setPriceLegend();
      }
    });
    setPriceLegend();
  }

  function setPriceLegend() {
    const p = state.payload.prices;
    const last = p.candles[p.candles.length - 1];
    const buys = p.trades.filter((t) => t.action === "buy").length;
    const sells = p.trades.filter((t) => t.action === "sell").length;
    $("legend").innerHTML =
      "<b>" + p.ticker + "</b> " + (last ? last.close.toFixed(2) : "—") +
      " · <span style='color:" + COLORS.strategy + "'>" + buys + " buys</span>" +
      " / <span style='color:#ef5350'>" + sells + " sells</span>";
  }

  function renderExposure(chart) {
    const p = state.payload;
    const eq = chart.addAreaSeries({
      lineColor: COLORS.strategy,
      topColor: "rgba(0,194,168,.28)",
      bottomColor: "rgba(0,194,168,.02)",
      lineWidth: 1.8,
      lineType: LightweightCharts.LineType.WithSteps,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "Equity",
      priceFormat: pctFormat(0),
    });
    const bd = chart.addLineSeries({
      color: COLORS.fixed,
      lineWidth: 1.7,
      lineStyle: LightweightCharts.LineStyle.Dashed,
      lineType: LightweightCharts.LineType.WithSteps,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "BND",
      priceFormat: pctFormat(0),
    });
    eq.setData(p.exposure.equity);
    bd.setData(p.exposure.bond);
    chart.applyOptions({ localization: { priceFormatter: (v) => (v * 100).toFixed(0) + "%" } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setExposureLegend(); return; }
      const ev = param.seriesData.get(eq), bv = param.seriesData.get(bd);
      $("legend").innerHTML =
        "Equity <b>" + fmtPct(ev && ev.value) + "</b>" +
        " · BND <b>" + fmtPct(bv && bv.value) + "</b>" +
        " · <span class='muted'>" + fmtDate(param.time) + "</span>";
    });
    setExposureLegend();
  }

  function setExposureLegend() {
    const c = state.payload.exposure.current;
    $("legend").innerHTML =
      "Equity <b>" + fmtPct(c.equity) + "</b>" +
      " · BND <b>" + fmtPct(c.bond) + "</b>";
  }

  function stateAt(date) {
    const regime = state.payload.signal.regime;
    let current = "—";
    for (const item of regime) {
      if (item.time <= date) current = item.state;
      else break;
    }
    return current;
  }

  function renderSignal(chart) {
    const p = state.payload;
    const y = chart.addLineSeries({
      color: COLORS.yield,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "3Y yield",
      priceFormat: yieldFormat(),
    });
    y.setData(p.signal.yield);
    const markers = p.signal.markers.map((m) => ({
      time: m.time,
      position: m.state === "Rising" ? "aboveBar" : "belowBar",
      color: m.state === "Rising" ? COLORS.rising : COLORS.falling,
      shape: m.state === "Rising" ? "arrowUp" : "arrowDown",
      text: "",
      size: 1,
    }));
    y.setMarkers(markers);
    chart.applyOptions({ localization: { priceFormatter: (v) => v.toFixed(2) + "%" } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setSignalLegend(); return; }
      const v = param.seriesData.get(y);
      $("legend").innerHTML =
        "3Y yield <b>" + fmtYield(v && v.value) + "</b>" +
        " · regime <b>" + stateAt(timeKey(param.time)) + "</b>" +
        " · <span class='muted'>" + fmtDate(param.time) + "</span>";
    });
    setSignalLegend();
  }

  function setSignalLegend() {
    const c = state.payload.signal.current;
    $("legend").innerHTML =
      "3Y yield <b>" + fmtYield(c.yield) + "</b>" +
      " · <span style='color:" + (c.state === "Rising" ? COLORS.rising : COLORS.falling) + "'>" + c.state + "</span>" +
      " · last move <b>" + c.change.toFixed(2) + "pp</b>";
  }

  function renderDrawdown(chart) {
    const p = state.payload;
    const s = chart.addBaselineSeries({
      baseValue: { type: "price", price: 0 },
      topLineColor: "rgba(0,194,168,.9)",
      topFillColor1: "rgba(0,194,168,.08)",
      topFillColor2: "rgba(0,194,168,.02)",
      bottomLineColor: COLORS.strategy,
      bottomFillColor1: "rgba(0,194,168,.04)",
      bottomFillColor2: "rgba(0,194,168,.24)",
      lineWidth: 1.6,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "Strategy",
      priceFormat: pctFormat(),
    });
    const f = chart.addLineSeries({ color: COLORS.fixed, lineWidth: 1.2, lineStyle: LightweightCharts.LineStyle.Dashed, priceLineVisible: false, lastValueVisible: false, title: "Fixed mix", priceFormat: pctFormat() });
    const b = chart.addLineSeries({ color: COLORS.spy, lineWidth: 1.1, priceLineVisible: false, lastValueVisible: true, title: "SPY", priceFormat: pctFormat() });
    s.setData(p.drawdown.strategy);
    f.setData(p.drawdown.fixed);
    b.setData(p.drawdown.spy);
    chart.applyOptions({ localization: { priceFormatter: (v) => (v * 100).toFixed(0) + "%" } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setDrawdownLegend(); return; }
      const sv = param.seriesData.get(s), fv = param.seriesData.get(f), bv = param.seriesData.get(b);
      $("legend").innerHTML =
        "<span style='color:" + COLORS.strategy + "'>Strategy</span> <b>" + fmtPct(sv && sv.value) + "</b>" +
        " · <span style='color:" + COLORS.fixed + "'>Fixed mix</span> <b>" + fmtPct(fv && fv.value) + "</b>" +
        " · <span style='color:" + COLORS.spy + "'>SPY</span> <b>" + fmtPct(bv && bv.value) + "</b>" +
        " · <span class='muted'>" + fmtDate(param.time) + "</span>";
    });
    setDrawdownLegend();
  }

  function setDrawdownLegend() {
    const m = state.payload.drawdown.max;
    $("legend").innerHTML =
      "Max drawdown · <span style='color:" + COLORS.strategy + "'>Strategy</span> <b>" + fmtPct(m.strategy) + "</b>" +
      " · <span style='color:" + COLORS.fixed + "'>Fixed mix</span> <b>" + fmtPct(m.fixed) + "</b>" +
      " · <span style='color:" + COLORS.spy + "'>SPY</span> <b>" + fmtPct(m.spy) + "</b>";
  }

  function renderRolling(chart) {
    const p = state.payload;
    const s = chart.addLineSeries({ color: COLORS.strategy, lineWidth: 1.8, priceLineVisible: false, lastValueVisible: true, title: "Strategy", priceFormat: pctFormat() });
    const f = chart.addLineSeries({ color: COLORS.fixed, lineWidth: 1.2, lineStyle: LightweightCharts.LineStyle.Dashed, priceLineVisible: false, lastValueVisible: false, title: "Fixed mix", priceFormat: pctFormat() });
    const b = chart.addLineSeries({ color: COLORS.spy, lineWidth: 1.1, priceLineVisible: false, lastValueVisible: true, title: "SPY", priceFormat: pctFormat() });
    s.setData(p.rolling.strategy);
    f.setData(p.rolling.fixed);
    b.setData(p.rolling.spy);
    addBaseline(chart, s, 0, "0%");
    chart.applyOptions({ localization: { priceFormatter: (v) => (v * 100).toFixed(0) + "%" } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setRollingLegend(); return; }
      const sv = param.seriesData.get(s), fv = param.seriesData.get(f), bv = param.seriesData.get(b);
      $("legend").innerHTML =
        "<span style='color:" + COLORS.strategy + "'>Strategy</span> <b>" + fmtPct(sv && sv.value) + "</b>" +
        " · <span style='color:" + COLORS.fixed + "'>Fixed mix</span> <b>" + fmtPct(fv && fv.value) + "</b>" +
        " · <span style='color:" + COLORS.spy + "'>SPY</span> <b>" + fmtPct(bv && bv.value) + "</b>" +
        " · <span class='muted'>" + fmtDate(param.time) + "</span>";
    });
    setRollingLegend();
  }

  function setRollingLegend() {
    const r = state.payload.rolling.summary;
    $("legend").innerHTML =
      "Median <b>" + fmtPct(r.strategy["Median"]) + "</b>" +
      " · Worst <b>" + fmtPct(r.strategy["Worst"]) + "</b>" +
      " · Best <b>" + fmtPct(r.strategy["Best"]) + "</b>" +
      " · <span class='muted'>" + r.windows.toLocaleString() + " windows</span>";
  }

  function render() {
    const p = state.payload;
    if (!p || !window.LightweightCharts) return;
    const chart = createChart();
    if (!chart) return;

    const view = state.view;
    const titles = {
      growth: "Growth of $1",
      price: p.prices.ticker + " price and executed trades",
      exposure: "Equity vs bond exposure",
      signal: "3-year Treasury yield",
      drawdown: "Drawdown from peak",
      rolling: "Rolling 24-month return",
    };
    const notes = {
      growth: "Teal = strategy (net) · orange dashed = fixed mix · gray = SPY" + (state.log ? " · log scale" : " · linear scale"),
      price: "Adjusted OHLC · " + p.prices.mode + "; full log in Trades & costs",
      exposure: "Daily weights after each rebalance · equity sleeve vs BND",
      signal: "Month-end 3-year yield · arrows mark Falling / Rising regime changes",
      drawdown: "Negative values are declines from the previous peak",
      rolling: "Overlapping 504-trading-day returns; windows are not independent",
    };
    const viewNotes = {
      growth: "All series start at 1",
      price: "Selected ETF only",
      exposure: "Equity vs BND",
      signal: "3Y yield · monthly",
      drawdown: "Peak-to-trough",
      rolling: "24-month horizon",
    };
    $("chartTitle").textContent = titles[view] || "";
    $("chartNote").textContent = notes[view] || "";
    $("logBtn").style.display = view === "growth" ? "" : "none";
    $("viewNote").textContent = viewNotes[view] || "";
    $("strategySub").textContent =
      p.params.lookback + "-month yield · " + p.params.cost.toFixed(0) + " bps · t+" + p.params.lag +
      (p.params.confirmation > 0 ? " · " + p.params.confirmation.toFixed(0) + " bps band" : "");

    if (view === "growth") renderGrowth(chart);
    else if (view === "price") renderPrice(chart);
    else if (view === "exposure") renderExposure(chart);
    else if (view === "signal") renderSignal(chart);
    else if (view === "drawdown") renderDrawdown(chart);
    else renderRolling(chart);

    $("dataDate").textContent = p.meta.sampleShort;
    $("statsLine").textContent =
      "CAGR " + fmtPct(p.metrics.CAGR, 2) + " · Vol " + fmtPct(p.metrics.Volatility, 2) +
      " · Sharpe " + p.metrics.Sharpe.toFixed(2) + " · Beta " + p.metrics.Beta.toFixed(2) +
      " · Max DD " + fmtPct(p.metrics.MaxDrawdown, 2);
    applyRange();
  }

  /* ------------------------------------------------------------------ */
  /* controls / boot                                                     */
  /* ------------------------------------------------------------------ */
  function bind() {
    document.querySelectorAll("#viewbar button").forEach((b) => {
      b.addEventListener("click", () => {
        if (state.view === b.dataset.view) return;
        document.querySelectorAll("#viewbar button").forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
        state.view = b.dataset.view;
        render();
      });
    });
    document.querySelectorAll("#rangeGroup button").forEach((b) => {
      b.addEventListener("click", () => {
        if (state.range === b.dataset.range) return;
        document.querySelectorAll("#rangeGroup button").forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
        state.range = b.dataset.range;
        applyRange();
      });
    });
    $("logBtn").addEventListener("click", () => {
      state.log = !state.log;
      $("logBtn").classList.toggle("active", state.log);
      if (state.chart && state.view === "growth") {
        state.chart.priceScale("right").applyOptions({
          mode: state.log ? LightweightCharts.PriceScaleMode.Logarithmic : LightweightCharts.PriceScaleMode.Normal,
        });
        $("chartNote").textContent =
          "Teal = strategy (net) · orange dashed = fixed mix · gray = SPY" +
          (state.log ? " · log scale" : " · linear scale");
      }
    });
    window.addEventListener("resize", () => {
      if (state.chart) {
        const el = $("chart");
        state.chart.applyOptions({ width: el.clientWidth, height: el.clientHeight });
        applyRange();
      }
    });
    $("logBtn").classList.toggle("active", state.log);
  }

  function keepSidebarOpen() {
    try {
      const doc = window.parent.document;
      const sidebar = doc.querySelector('[data-testid="stSidebar"]');
      if (!sidebar || sidebar.getBoundingClientRect().width >= 50) return;
      const button = doc.querySelector('[data-testid="stExpandSidebarButton"]');
      if (button) button.click();
    } catch (e) {
      /* The component can also run outside the Streamlit page. */
    }
  }

  function pinSidebar() {
    keepSidebarOpen();
    setTimeout(keepSidebarOpen, 150);
    setTimeout(keepSidebarOpen, 600);
  }

  function applyPayload(payload) {
    state.payload = payload;
    render();
    pinSidebar();
  }

  window.addEventListener("message", (event) => {
    const data = event.data;
    if (!data || data.type !== "streamlit:render") return;
    const payload = data.args && data.args.payload;
    if (payload) applyPayload(payload);
  });

  function boot() {
    window.parent.postMessage({ isStreamlitMessage: true, type: "streamlit:componentReady", apiVersion: 1 }, "*");
    setFrameHeight();
    bind();
    pinSidebar();
    const el = $("chart");
    if (el && !el.dataset.ready) {
      el.dataset.ready = "1";
      el.innerHTML = '<div class="loading">Loading strategy…</div>';
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
