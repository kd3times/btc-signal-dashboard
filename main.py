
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
body{margin:0;background:#10151f;color:#eef2f8;font-family:Arial}
header{padding:16px;background:#192231}
h2{margin:0 0 8px}
.muted{color:#9aa8ba;font-size:13px}
.stats{display:flex;gap:10px;padding:12px;flex-wrap:wrap}
.card{background:#192231;border-radius:10px;padding:12px;flex:1;min-width:105px}
.value{font-size:19px;font-weight:bold;margin-top:6px}
#chart{height:430px;margin:8px}
.green{color:#20c981}.red{color:#ff5964}
.note{padding:12px 16px;color:#9aa8ba;font-size:12px}
</style>
</head>
<body>
<header>
<h2>BTC Signal Dashboard</h2>
<div class="muted">BTC-USD · 15-minute candles · Coinbase feed</div>
<div id="status">Connecting to Coinbase...</div>
</header>

<div class="stats">
<div class="card"><div class="muted">BTC price</div><div class="value" id="price">Loading...</div></div>
<div class="card"><div class="muted">EMA 20</div><div class="value" id="ema20">--</div></div>
<div class="card"><div class="muted">EMA 50</div><div class="value" id="ema50">--</div></div>
<div class="card"><div class="muted">Trend reading</div><div class="value" id="trend">WAIT</div></div>
</div>

<div id="chart"></div>
<div class="note">Coinbase BTC-USD data. 15-minute chart. EMA readings are indicators, not guaranteed predictions. Kalshi BRTI will remain a separate feed.</div>

<script>
const el=document.getElementById('chart');
const chart=LightweightCharts.createChart(el,{
 width:el.clientWidth,height:430,
 layout:{background:{color:'#10151f'},textColor:'#d7dfeb'},
 grid:{vertLines:{color:'#202b3a'},horzLines:{color:'#202b3a'}},
 timeScale:{timeVisible:true},
 rightPriceScale:{borderColor:'#39465a'}
});

const candles=chart.addCandlestickSeries({
 upColor:'#20c981',downColor:'#ff5964',
 borderUpColor:'#20c981',borderDownColor:'#ff5964',
 wickUpColor:'#20c981',wickDownColor:'#ff5964'
});
const ema20Line=chart.addLineSeries({color:'#f5c542',lineWidth:2,title:'EMA 20'});
const ema50Line=chart.addLineSeries({color:'#4da3ff',lineWidth:2,title:'EMA 50'});

let candleData=[];

function ema(period){
 let result=[],prev=null,m=2/(period+1);
 candleData.forEach(c=>{
  prev=prev===null?c.close:(c.close-prev)*m+prev;
  result.push({time:c.time,value:prev});
 });
 return result;
}

function indicators(){
 if(candleData.length<50)return;
 let a=ema(20),b=ema(50);
 ema20Line.setData(a);ema50Line.setData(b);
 let x=a[a.length-1].value,y=b[b.length-1].value;
 let p=candleData[candleData.length-1].close;
 document.getElementById('ema20').textContent=x.toFixed(2);
 document.getElementById('ema50').textContent=y.toFixed(2);
 let t=document.getElementById('trend');
 if(x>y&&p>x){t.textContent='UP TREND';t.className='value green';}
 else if(x<y&&p<x){t.textContent='DOWN TREND';t.className='value red';}
 else{t.textContent='WAIT';t.className='value';}
}

function updateCandle(c){
 let last=candleData[candleData.length-1];
 if(last&&last.time===c.time)candleData[candleData.length-1]=c;
 else candleData.push(c);
 candles.update(c);
 document.getElementById('price').textContent='$'+c.close.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
 indicators();
}

async function start(){
 const status=document.getElementById('status');
 try{
  status.textContent='Loading Coinbase candle history...';
  const r=await fetch('https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=900');
  if(!r.ok)throw new Error('History HTTP '+r.status);
  const rows=await r.json();
  candleData=rows.map(v=>({
   time:Number(v[0]),low:Number(v[1]),high:Number(v[2]),
   open:Number(v[3]),close:Number(v[4])
  })).sort((a,b)=>a.time-b.time);

  if(!candleData.length)throw new Error('No candle history received');
  candles.setData(candleData);
  indicators();
  chart.timeScale().fitContent();

  const ws=new WebSocket('wss://ws-feed.exchange.coinbase.com');
  ws.onopen=()=>{
   ws.send(JSON.stringify({
    type:'subscribe',product_ids:['BTC-USD'],channels:['ticker']
   }));
   status.textContent='Connected — waiting for live BTC price';
  };

  ws.onmessage=e=>{
   const m=JSON.parse(e.data);
   if(m.type!=='ticker'||m.product_id!=='BTC-USD'||!m.price)return;
   const p=Number(m.price);
   const ts=Math.floor(new Date(m.time).getTime()/1000);
   if(!Number.isFinite(p)||!Number.isFinite(ts))return;
   const time=Math.floor(ts/900)*900;
   const last=candleData[candleData.length-1];

   if(!last||time>last.time){
    updateCandle({time,open:last?last.close:p,high:p,low:p,close:p});
   }else if(time===last.time){
    updateCandle({time,open:last.open,high:Math.max(last.high,p),low:Math.min(last.low,p),close:p});
   }
   status.textContent='● LIVE — Coinbase BTC-USD';
   status.style.color='#20c981';
  };

  ws.onerror=()=>{status.textContent='Coinbase live connection error';};
  ws.onclose=()=>{status.textContent='Live feed disconnected — refresh to reconnect';};
 }catch(e){
  status.textContent='Could not connect to Coinbase: '+e.message;
  status.style.color='#ff5964';
 }
}

window.addEventListener('resize',()=>chart.applyOptions({width:el.clientWidth}));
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

