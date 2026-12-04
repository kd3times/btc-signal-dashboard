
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
.value{font-size:18px;font-weight:bold;margin-top:6px}
.panel{margin:12px 8px;background:#151e2b;border-radius:8px;padding:8px}
.panel-title{padding:5px 8px;color:#9aa8ba;font-size:13px}
.chart{height:180px}
#mainChart{height:400px}
.green{color:#20c981}.red{color:#ff5964}
.note{padding:12px 16px;color:#9aa8ba;font-size:12px;line-height:1.5}
</style>
</head>
<body>
<header>
<h2>BTC Signal Dashboard</h2>
<div class="muted">BTC-USD · 15-minute candles · Coinbase Exchange</div>
<div id="status">Connecting...</div>
</header>

<div class="stats">
<div class="card"><div class="muted">BTC price</div><div class="value" id="price">Loading...</div></div>
<div class="card"><div class="muted">EMA 20</div><div class="value" id="ema20">--</div></div>
<div class="card"><div class="muted">EMA 50</div><div class="value" id="ema50">--</div></div>
<div class="card"><div class="muted">VWAP</div><div class="value" id="vwap">--</div></div>
</div>

<div class="panel">
<div class="panel-title">BTC 15-minute candlesticks · EMA 20 · EMA 50 · VWAP</div>
<div id="mainChart" class="chart" style="height:400px"></div>
</div>

<div class="stats">
<div class="card"><div class="muted">RSI (14)</div><div class="value" id="rsi">--</div></div>
<div class="card"><div class="muted">RSI reading</div><div class="value" id="rsiRead">WAIT</div></div>
<div class="card"><div class="muted">MACD</div><div class="value" id="macdRead">--</div></div>
</div>

<div class="panel">
<div class="panel-title">RSI (14) · Overbought 70 · Oversold 30</div>
<div id="rsiChart" class="chart"></div>
</div>

<div class="panel">
<div class="panel-title">MACD (12, 26, 9)</div>
<div id="macdChart" class="chart"></div>
</div>

<div class="note">
Data source: Coinbase Exchange BTC-USD. VWAP uses available candle volume and updates with live trade volume. RSI and MACD are technical indicators, not guaranteed predictions. Kalshi BRTI remains separate.
</div>

<script>
const L=LightweightCharts;
const green='#20c981',red='#ff5964';

function makeChart(id,height){
 const el=document.getElementById(id);
 return L.createChart(el,{
  width:el.clientWidth,height,
  layout:{background:{color:'#151e2b'},textColor:'#d7dfeb'},
  grid:{vertLines:{color:'#202b3a'},horzLines:{color:'#202b3a'}},
  timeScale:{timeVisible:true,secondsVisible:false},
  rightPriceScale:{borderColor:'#39465a'}
 });
}

const main=makeChart('mainChart',400);
const candles=main.addCandlestickSeries({
 upColor:green,downColor:red,
 borderUpColor:green,borderDownColor:red,
 wickUpColor:green,wickDownColor:red
});
const ema20Line=main.addLineSeries({color:'#f5c542',lineWidth:2,title:'EMA 20'});
const ema50Line=main.addLineSeries({color:'#4da3ff',lineWidth:2,title:'EMA 50'});
const vwapLine=main.addLineSeries({color:'#d68cff',lineWidth:2,title:'VWAP'});

const rsiChart=makeChart('rsiChart',180);
const rsiLine=rsiChart.addLineSeries({color:'#f5c542',lineWidth:2,title:'RSI'});
rsiLine.createPriceLine({price:70,color:red,lineStyle:2,title:'70'});
rsiLine.createPriceLine({price:30,color:green,lineStyle:2,title:'30'});

const macdChart=makeChart('macdChart',180);
const macdLine=macdChart.addLineSeries({color:'#4da3ff',lineWidth:2,title:'MACD'});
const signalLine=macdChart.addLineSeries({color:'#f5c542',lineWidth:2,title:'Signal'});
const histogram=macdChart.addHistogramSeries({title:'Histogram'});

let data=[];
let liveTradeVolume=0;

function emaValues(values,period){
 const out=[];
 const k=2/(period+1);
 let prev=null;
 values.forEach((v,i)=>{
  prev=prev===null?v:(v-prev)*k+prev;
  out.push({time:data[i].time,value:prev});
 });
 return out;
}

function calculateRSI(period=14){
 const out=[];
 let gains=0,losses=0;
 for(let i=1;i<data.length;i++){
  const change=data[i].close-data[i-1].close;
  if(i<=period){
   gains+=Math.max(change,0);
   losses+=Math.max(-change,0);
   if(i===period){
    let avgGain=gains/period,avgLoss=losses/period;
    out.push({time:data[i].time,value:avgLoss===0?100:100-(100/(1+avgGain/avgLoss))});
    calculateRSI.avgGain=avgGain;
    calculateRSI.avgLoss=avgLoss;
   }
  }else{
   const change=data[i].close-data[i-1].close;
   calculateRSI.avgGain=(calculateRSI.avgGain*(period-1)+Math.max(change,0))/period;
   calculateRSI.avgLoss=(calculateRSI.avgLoss*(period-1)+Math.max(-change,0))/period;
   const rs=calculateRSI.avgLoss===0?Infinity:calculateRSI.avgGain/calculateRSI.avgLoss;
   out.push({time:data[i].time,value:100-(100/(1+rs))});
  }
 }
 return out;
}

function calculateVWAP(){
 let totalPV=0,totalVolume=0;
 return data.map(c=>{
  const volume=Number(c.volume)||0;
  const typical=(c.high+c.low+c.close)/3;
  totalPV+=typical*volume;
  totalVolume+=volume;
  return {time:c.time,value:totalVolume?totalPV/totalVolume:c.close};
 });
}

function calculateMACD(){
 const fast=emaValues(data.map(c=>c.close),12);
 const slow=emaValues(data.map(c=>c.close),26);
 const values=fast.map((v,i)=>v.value-slow[i].value);
 const k=2/(9+1);
 let previous=null;
 const signal=values.map((v,i)=>{
  previous=previous===null?v:(v-previous)*k+previous;
  return {time:data[i].time,value:previous};
 });
 const macd=values.map((v,i)=>({time:data[i].time,value:v}));
 const hist=macd.map((v,i)=>({
  time:v.time,value:v.value-signal[i].value,
  color:v.value>=signal[i].value?green:red
 }));
 return {macd,signal,hist};
}

function refreshIndicators(){
 if(data.length<50)return;

 const e20=emaValues(data.map(c=>c.close),20);
 const e50=emaValues(data.map(c=>c.close),50);
 ema20Line.setData(e20);
 ema50Line.setData(e50);

 const vw=calculateVWAP();
 vwapLine.setData(vw);

 const last=data[data.length-1];
 document.getElementById('ema20').textContent=e20.at(-1).value.toFixed(2);
 document.getElementById('ema50').textContent=e50.at(-1).value.toFixed(2);
 document.getElementById('vwap').textContent=vw.at(-1).value.toFixed(2);

 const rsi=calculateRSI();
 rsiLine.setData(rsi);
 if(rsi.length){
  const value=rsi.at(-1).value;
  document.getElementById('rsi').textContent=value.toFixed(1);
  const reading=document.getElementById('rsiRead');
  if(value>=70){reading.textContent='OVERBOUGHT';reading.className='value red';}
  else if(value<=30){reading.textContent='OVERSOLD';reading.className='value green';}
  else{reading.textContent='NEUTRAL';reading.className='value';}
 }

 const m=calculateMACD();
 macdLine.setData(m.macd);
 signalLine.setData(m.signal);
 histogram.setData(m.hist);
 const current=m.macd.at(-1).value-m.signal.at(-1).value;
 const label=document.getElementById('macdRead');
 label.textContent=current.toFixed(2);
 label.className='value '+(current>=0?'green':'red');
}

function updateCandle(c){
 const last=data.at(-1);
 if(last&&last.time===c.time)data[data.length-1]=c;
 else data.push(c);
 candles.update(c);
 document.getElementById('price').textContent='$'+c.close.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
 refreshIndicators();
}

async function start(){
 const status=document.getElementById('status');
 try{
  status.textContent='Loading Coinbase history...';
  const response=await fetch('https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=900');
  if(!response.ok)throw new Error('History HTTP '+response.status);
  const rows=await response.json();
  data=rows.map(v=>({
   time:Number(v[0]),low:Number(v[1]),high:Number(v[2]),
   open:Number(v[3]),close:Number(v[4]),volume:Number(v[5])
  })).sort((a,b)=>a.time-b.time);

  if(!data.length)throw new Error('No candle history received');
  candles.setData(data);
  refreshIndicators();
  main.timeScale().fitContent();
  rsiChart.timeScale().fitContent();
  macdChart.timeScale().fitContent();

  const ws=new WebSocket('wss://ws-feed.exchange.coinbase.com');
  ws.onopen=()=>{
   ws.send(JSON.stringify({
    type:'subscribe',product_ids:['BTC-USD'],channels:['ticker']
   }));
   status.textContent='Connected — waiting for live prices';
  };

  ws.onmessage=e=>{
   const m=JSON.parse(e.data);
   if(m.type!=='ticker'||m.product_id!=='BTC-USD'||!m.price)return;
   const price=Number(m.price);
   const timestamp=Math.floor(new Date(m.time).getTime()/1000);
   if(!Number.isFinite(price)||!Number.isFinite(timestamp))return;

   const time=Math.floor(timestamp/900)*900;
   const last=data.at(-1);
   const tradeSize=Number(m.last_size)||0;

   if(!last||time>last.time){
    liveTradeVolume=tradeSize;
    updateCandle({time,open:last?last.close:price,high:price,low:price,close:price,volume:tradeSize});
   }else if(time===last.time){
    liveTradeVolume+=tradeSize;
    updateCandle({
     time,open:last.open,high:Math.max(last.high,price),
     low:Math.min(last.low,price),close:price,
     volume:(last.volume||0)+tradeSize
    });
   }
   status.textContent='● LIVE — Coinbase BTC-USD';
   status.style.color=green;
  };

  ws.onerror=()=>{status.textContent='Coinbase live connection error';};
  ws.onclose=()=>{status.textContent='Feed disconnected — refresh to reconnect';};
 }catch(error){
  status.textContent='Could not connect: '+error.message;
  status.style.color=red;
 }
}

window.addEventListener('resize',()=>{
 for(const [id,chart] of [['mainChart',main],['rsiChart',rsiChart],['macdChart',macdChart]]){
  chart.applyOptions({width:document.getElementById(id).clientWidth});
 }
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



