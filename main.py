
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI(title="BTC Signal Dashboard")

PAGE = r"""
<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>BTC Signal Dashboard</title>
  <script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
  <style>
    body { margin:0; background:#10151f; color:#eef2f8; font-family:Arial,sans-serif; }
    header { padding:16px; background:#192231; }
    h2 { margin:0 0 8px; font-size:20px; }
    .muted { color:#9aa8ba; font-size:13px; }
    .stats { display:flex; gap:10px; padding:12px; flex-wrap:wrap; }
    .card { background:#192231; border-radius:10px; padding:12px; flex:1; min-width:105px; }
    .value { font-size:19px; font-weight:bold; margin-top:6px; }
    #chart { height:430px; margin:8px; }
    #status { color:#f0bd4e; }
    .green { color:#20c981; }
    .red { color:#ff5964; }
    .note { padding:12px 16px; color:#9aa8ba; font-size:12px; line-height:1.5; }
  </style>
</head>
<body>
<header>
  <h2>BTC Signal Dashboard</h2>
  <div class="muted">BTC/USDT · 15-minute candles · Binance live feed</div>
  <div id="status">Connecting to live market...</div>
</header>

<div class="stats">
  <div class="card">
    <div class="muted">BTC price</div>
    <div class="value" id="price">Loading...</div>
  </div>
  <div class="card">
    <div class="muted">EMA 20</div>
    <div class="value" id="ema20">--</div>
  </div>
  <div class="card">
    <div class="muted">EMA 50</div>
    <div class="value" id="ema50">--</div>
  </div>
  <div class="card">
    <div class="muted">Trend reading</div>
    <div class="value" id="trend">WAIT</div>
  </div>
</div>

<div id="chart"></div>

<div class="note">
  This is a live market chart, not a guaranteed prediction. EMA trend is a basic
  indicator only. Kalshi BRTI, additional indicators, signal accuracy tracking
  and paper alerts will be added and tested separately.
</div>

<script>
const chartElement = document.getElementById('chart');

const chart = LightweightCharts.createChart(chartElement, {
  width: chartElement.clientWidth,
  height: 430,
  layout: {
    background: { color: '#10151f' },
    textColor: '#d7dfeb'
  },
  grid: {
    vertLines: { color: '#202b3a' },
    horzLines: { color: '#202b3a' }
  },
  timeScale: { timeVisible: true, secondsVisible: false },
  rightPriceScale: { borderColor: '#39465a' }
});

const candles = chart.addCandlestickSeries({
  upColor: '#20c981',
  downColor: '#ff5964',
  borderUpColor: '#20c981',
  borderDownColor: '#ff5964',
  wickUpColor: '#20c981',
  wickDownColor: '#ff5964'
});

const ema20Line = chart.addLineSeries({
  color: '#f5c542',
  lineWidth: 2,
  title: 'EMA 20'
});

const ema50Line = chart.addLineSeries({
  color: '#4da3ff',
  lineWidth: 2,
  title: 'EMA 50'
});

let candleData = [];

function calculateEMA(values, period) {
  const result = [];
  const multiplier = 2 / (period + 1);
  let previous = null;

  values.forEach(item => {
    if (previous === null) {
      previous = item.close;
    } else {
      previous = (item.close - previous) * multiplier + previous;
    }
    result.push({ time: item.time, value: previous });
  });

  return result;
}

function updateIndicators() {
  if (candleData.length < 50) return;

  const ema20 = calculateEMA(candleData, 20);
  const ema50 = calculateEMA(candleData, 50);

  ema20Line.setData(ema20);
  ema50Line.setData(ema50);

  const latest20 = ema20[ema20.length - 1].value;
  const latest50 = ema50[ema50.length - 1].value;
  const lastPrice = candleData[candleData.length - 1].close;

  document.getElementById('ema20').textContent = latest20.toFixed(2);
  document.getElementById('ema50').textContent = latest50.toFixed(2);

  const trend = document.getElementById('trend');

  if (latest20 > latest50 && lastPrice > latest20) {
    trend.textContent = 'UP TREND';
    trend.className = 'value green';
  } else if (latest20 < latest50 && lastPrice < latest20) {
    trend.textContent = 'DOWN TREND';
    trend.className = 'value red';
  } else {
    trend.textContent = 'WAIT';
    trend.className = 'value';
  }
}

function updateCandle(k) {
  const candle = {
    time: Math.floor(k.t / 1000),
    open: Number(k.o),
    high: Number(k.h),
    low: Number(k.l),
    close: Number(k.c)
  };

  const last = candleData[candleData.length - 1];

  if (last && last.time === candle.time) {
    candleData[candleData.length - 1] = candle;
  } else {
    candleData.push(candle);
  }

  candles.update(candle);
  document.getElementById('price').textContent =
    '$' + candle.close.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});

  updateIndicators();
}

async function start() {
  try {
    const response = await fetch(
      'https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=15m&limit=500'
    );

    if (!response.ok) throw new Error('Could not load candle history');

    const rows = await response.json();

    candleData = rows.map(row => ({
      time: Math.floor(row[0] / 1000),
      open: Number(row[1]),
      high: Number(row[2]),
      low: Number(row[3]),
      close: Number(row[4])
    }));

    candles.setData(candleData);
    updateIndicators();
    chart.timeScale().fitContent();

    const socket = new WebSocket(
      'wss://stream.binance.com:9443/ws/btcusdt@kline_15m'
    );

    socket.onopen = () => {
      document.getElementById('status').textContent = '● LIVE — Binance feed connected';
      document.getElementById('status').style.color = '#20c981';
    };

    socket.onmessage = event => {
      const message = JSON.parse(event.data);
      updateCandle(message.k);
    };

    socket.onclose = () => {
      document.getElementById('status').textContent = 'Feed disconnected — refresh to reconnect';
      document.getElementById('status').style.color = '#ff5964';
    };

    socket.onerror = () => {
      document.getElementById('status').textContent = 'Connection error — try refreshing';
    };

  } catch (error) {
    document.getElementById('status').textContent = 'Could not connect: ' + error.message;
  }
}

window.addEventListener('resize', () => {
  chart.applyOptions({ width: chartElement.clientWidth });
});

start();
</script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return PAGE

@app.get("/health")
def health():
    return {"status": "ok"}
