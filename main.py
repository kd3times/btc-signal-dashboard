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
.card{background:#192231;border-radius:10px;padding:12px;flex:1;min-width:100px}
.value{font-size:18px;font-weight:bold;margin-top:6px}
.panel{margin:12px 8px;background:#151e2b;border-radius:8px;padding:10px}
.panel-title{padding:5px 8px;color:#9aa8ba;font-size:13px}
#mainChart{height:430px}
.chart{height:160px}
.green{color:#20c981}.red{color:#ff5964}
.signal{font-size:28px;font-weight:bold;text-align:center;padding:12px}
table{width:100%;border-collapse:collapse;font-size:13px}
td,th{padding:10px 5px;text-align:left;border-bottom:1px solid #293548}
.note{padding:12px 16px;color:#9aa8ba;font-size:12px;line-height:1.5}
.entry-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px;padding:10px}
.entry-box{background:#192231;padding:12px;border-radius:8px}
.big{font-size:23px;font-weight:bold;margin-top:6px}
#countdown{font-size:30px;font-weight:bold;color:#f5c542}
</style>
</head>
<body>

<header>
<h2>BTC Signal Dashboard</h2>
<div class="muted">BTC-USD · Coinbase Exchange</div>
<div id="status">Connecting...</div>
</header>

<div class="stats">
<div class="card"><div class="muted">BTC price</div><div class="value" id="price">Loading...</div></div>
<div class="card"><div class="muted">EMA 20</div><div class="value" id="ema20">--</div></div>
<div class="card"><div class="muted">EMA 50</div><div class="value" id="ema50">--</div></div>
<div class="card"><div class="muted">VWAP</div><div class="value" id="vwap">--</div></div>
</div>

<div class="panel">
<div class="panel-title">TREND BY TIMEFRAME</div>
<table>
<thead><tr><th>Timeframe</th><th>Direction</th><th>Agreement</th></tr></thead>
<tbody>
<tr><td>1 Hour</td><td id="tf1h">Loading</td><td id="sc1h">--</td></tr>
<tr><td>15 Minutes</td><td id="tf15m">Loading</td><td id="sc15m">--</td></tr>
<tr><td>5 Minutes</td><td id="tf5m">Loading</td><td id="sc5m">--</td></tr>
<tr><td>1 Minute</td><td id="tf1m">Loading</td><td id="sc1m">--</td></tr>
</tbody>
</table>
<div class="muted" style="padding:8px">Each timeframe uses its own Coinbase candle data.</div>
</div>

<div class="panel">
<div class="panel-title">15-MINUTE SIGNAL</div>
<div class="signal" id="signal">WAIT</div>
<div style="text-align:center" id="agreement">Waiting for indicators...</div>
<div style="text-align:center;padding:8px" id="strength">Agreement: --</div>
</div>

<div class="panel">
<div class="panel-title">15-MINUTE ENTRY TRACKER</div>
<div class="entry-grid">
 <div class="entry-box">
  <div class="muted">Entry price</div>
  <div class="big" id="entryPrice">--</div>
 </div>
 <div class="entry-box">
  <div class="muted">Entry time</div>
  <div class="big" id="entryTime">--</div>
 </div>
 <div class="entry-box">
  <div class="muted">Next 15-minute candle in</div>
  <div id="countdown">15:00</div>
 </div>
 <div class="entry-box">
  <div class="muted">Signal locked</div>
  <div class="big" id="lockedSignal">WAIT</div>
 </div>
</div>
</div>

<div class="panel">
<div class="panel-title">BTC 15-MINUTE CANDLES · EMA 20 · EMA 50 · VWAP</div>
<div id="mainChart"></div>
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

<div class="panel">
<div class="panel-title">PREDICTION RESULTS</div>
<div class="stats">
<div class="card"><div class="muted">Wins</div><div class="value green" id="wins">0</div></div>
<div class="card"><div class="muted">Losses</div><div class="value red" id="losses">0</div></div>
<div class="card"><div class="muted">Accuracy</div><div class="value" id="accuracy">--</div></div>
</div>
<div class="muted" style="padding:8px">Last 10 completed predictions</div>
<table>
<thead><tr><th>Signal</th><th>Entry</th><th>Exit</th><th>Result</th></tr></thead>
<tbody id="history"><tr><td colspan="4">No completed predictions yet</td></tr></tbody>
</table>
</div>

<div class="note">
Signals are experimental indicator readings, not guaranteed predictions or financial advice.
A 4/4 score means all four indicators agree; it does not mean a 100% chance of success.
Prediction results are saved in this browser only.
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
  timeScale:{timeVisible:true},
  rightPriceScale:{borderColor:'#39465a'}
 });
}

const main=makeChart('mainChart',430);
const candles=main.addCandlestickSeries({
 upColor:green,downColor:red,borderUpColor:green,borderDownColor:red,
 wickUpColor:green,wickDownColor:red
});
const ema20Line=main.addLineSeries({color:'#f5c542',lineWidth:2,title:'EMA 20'});
const ema50Line=main.addLineSeries({color:'#4da3ff',lineWidth:2,title:'EMA 50'});
const vwapLine=main.addLineSeries({color:'#d68cff',lineWidth:2,title:'VWAP'});

const rsiChart=makeChart('rsiChart',160);
const rsiLine=rsiChart.addLineSeries({color:'#f5c542',lineWidth:2,title:'RSI'});
rsiLine.createPriceLine({price:70,color:red,lineStyle:2});
rsiLine.createPriceLine({price:30,color:green,lineStyle:2});

const macdChart=makeChart('macdChart',160);
const macdLine=macdChart.addLineSeries({color:'#4da3ff',lineWidth:2,title:'MACD'});
const signalLine=macdChart.addLineSeries({color:'#f5c542',lineWidth:2,title:'Signal'});
const histogram=macdChart.addHistogramSeries({title:'Histogram'});

let data=[];
let history=[];
let pending=null;
let lockedCandle=null;
let lockedDirection='WAIT';
let lastPrice=0;

try{
 history=JSON.parse(localStorage.getItem('btcSignalHistory')||'[]');
 pending=JSON.parse(localStorage.getItem('btcPendingSignal')||'null');
}catch(e){history=[];pending=null;}

function emaArray(values,period){
 const out=[];
 const k=2/(period+1);
 let prev=null;
 values.forEach(v=>{
  prev=prev===null?v:(v-prev)*k+prev;
  out.push(prev);
 });
 return out;
}

function calculateRSI(values,period=14){
 if(values.length<=period)return [];
 let gains=0,losses=0,avgGain=0,avgLoss=0;
 const out=[];
 for(let i=1;i<values.length;i++){
  const change=values[i]-values[i-1];
  const gain=Math.max(change,0),loss=Math.max(-change,0);
  if(i<=period){
   gains+=gain;losses+=loss;
   if(i===period){avgGain=gains/period;avgLoss=losses/period;}
  }else{
   avgGain=(avgGain*(period-1)+gain)/period;
   avgLoss=(avgLoss*(period-1)+loss)/period;
  }
  if(i>=period){
   const rs=avgLoss===0?Infinity:avgGain/avgLoss;
   out.push(100-100/(1+rs));
  }
 }
 return out;
}

function calculateMACD(values){
 const fast=emaArray(values,12);
 const slow=emaArray(values,26);
 const macd=values.map((v,i)=>fast[i]-slow[i]);
 const signal=emaArray(macd,9);
 return {macd,signal};
}

function getTrend(bars){
 if(!bars||bars.length<55)return {direction:'WAIT',score:'--'};
 const closes=bars.map(c=>c.close);
 const e20=emaArray(closes,20);
 const e50=emaArray(closes,50);
 const rsi=calculateRSI(closes);
 const macd=calculateMACD(closes);
 const last=closes.length-1;
 const currentRsi=rsi[rsi.length-1];
 const currentMacd=macd.macd[last];
 const currentSignal=macd.signal[last];

 const votes=[
  e20[last]>e50[last],
  closes[last]>closes[last-1],
  currentRsi>50,
  currentMacd>currentSignal
 ];
 const up=votes.filter(Boolean).length;
 const down=4-up;
 let direction='WAIT';
 if(up>=3)direction='UP';
 else if(down>=3)direction='DOWN';
 return {direction,score:Math.max(up,down)+'/4'};
}

function showTrend(key,result){
 const direction=document.getElementById('tf'+key);
 const score=document.getElementById('sc'+key);
 direction.textContent=result.direction;
 direction.className=result.direction==='UP'?'green':
  result.direction==='DOWN'?'red':'';
 score.textContent=result.score;
}

async function loadTimeframes(){
 const frames=[
  {key:'1h',seconds:3600},
  {key:'15m',seconds:900},
  {key:'5m',seconds:300},
  {key:'1m',seconds:60}
 ];
 for(const frame of frames){
  try{
   const url='https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity='+frame.seconds;
   const response=await fetch(url);
   if(!response.ok)throw new Error('Feed unavailable');
   const rows=await response.json();
   const bars=rows.map(v=>({
    time:Number(v[0]),low:Number(v[1]),high:Number(v[2]),
    open:Number(v[3]),close:Number(v[4]),volume:Number(v[5])
   })).sort((a,b)=>a.time-b.time);
   showTrend(frame.key,getTrend(bars));
  }catch(e){
   document.getElementById('tf'+frame.key).textContent='Unavailable';
   document.getElementById('sc'+frame.key).textContent='--';
  }
 }
}

function calculateIndicators(){
 const closes=data.map(c=>c.close);
 const e20=emaArray(closes,20);
 const e50=emaArray(closes,50);
 const rsiValues=calculateRSI(closes);
 const macd=calculateMACD(closes);

 let pv=0,vol=0;
 const vw=data.map(c=>{
  const typical=(c.high+c.low+c.close)/3;
  const volume=Number(c.volume)||0;
  pv+=typical*volume;
  vol+=volume;
  return vol?pv/vol:c.close;
 });

 ema20Line.setData(data.map((c,i)=>({time:c.time,value:e20[i]})));
 ema50Line.setData(data.map((c,i)=>({time:c.time,value:e50[i]})));
 vwapLine.setData(data.map((c,i)=>({time:c.time,value:vw[i]})));

 const rsiData=[];
 for(let i=0;i<rsiValues.length;i++){
  rsiData.push({time:data[i+14].time,value:rsiValues[i]});
 }
 rsiLine.setData(rsiData);

 macdLine.setData(data.map((c,i)=>({time:c.time,value:macd.macd[i]})));
 signalLine.setData(data.map((c,i)=>({time:c.time,value:macd.signal[i]})));
 histogram.setData(data.map((c,i)=>({
  time:c.time,value:macd.macd[i]-macd.signal[i],
  color:macd.macd[i]>=macd.signal[i]?green:red
 })));

 return {e20,e50,vw,rsiValues,macd};
}

function get15mSignal(ind){
 const i=data.length-1;
 if(i<50||!ind.rsiValues.length)return {direction:'WAIT',up:0,down:0};
 const rsi=ind.rsiValues[ind.rsiValues.length-1];
 const votes=[
  ind.e20[i]>ind.e50[i],
  data[i].close>ind.vw[i],
  rsi>50,
  ind.macd.macd[i]>ind.macd.signal[i]
 ];
 const up=votes.filter(Boolean).length;
 const down=4-up;
 return {
  direction:up>=3?'UP':down>=3?'DOWN':'WAIT',
  up,down
 };
}

function displayLockedSignal(direction,up,down){
 const el=document.getElementById('signal');
 el.textContent=direction;
 el.className='signal '+(direction==='UP'?'green':direction==='DOWN'?'red':'');
 document.getElementById('agreement').textContent=
  up+' of 4 indicators bullish · '+down+' of 4 bearish';
 document.getElementById('strength').textContent='Locked agreement: '+Math.max(up,down)+'/4';
 document.getElementById('lockedSignal').textContent=direction;
 document.getElementById('lockedSignal').className='big '+(direction==='UP'?'green':direction==='DOWN'?'red':'');
}

function lockNew15mSignal(nextCandleTime){
 if(!data.length)return;
 const ind=calculateIndicators();
 const result=get15mSignal(ind);
 const last=data[data.length-1];

 lockedDirection=result.direction;
 lockedCandle=nextCandleTime;

 document.getElementById('entryPrice').textContent='$'+last.close.toFixed(2);
 document.getElementById('entryTime').textContent=
  new Date(nextCandleTime*1000).toLocaleTimeString();

 displayLockedSignal(result.direction,result.up,result.down);

 if(result.direction!=='WAIT'){
  pending={
   direction:result.direction,
   entry:last.close,
   entryTime:nextCandleTime,
   targetTime:nextCandleTime+900
  };
 }else{
  pending=null;
 }
 saveResults();
}

function settlePrediction(closedCandle){
 if(!pending||pending.targetTime!==closedCandle.time)return;
 const result=closedCandle.close>pending.entry?'WIN':
  closedCandle.close<pending.entry?'LOSS':'TIE';
 history.unshift({
  direction:pending.direction,
  entry:pending.entry,
  exit:closedCandle.close,
  result
 });
 history=history.slice(0,100);
 pending=null;
 saveResults();
}

function refresh(){
 if(data.length<50)return;
 const ind=calculateIndicators();
 const i=data.length-1;
 document.getElementById('ema20').textContent=ind.e20[i].toFixed(2);
 document.getElementById('ema50').textContent=ind.e50[i].toFixed(2);
 document.getElementById('vwap').textContent=ind.vw[i].toFixed(2);

 const rv=ind.rsiValues[ind.rsiValues.length-1];
 document.getElementById('rsi').textContent=rv.toFixed(1);
 const rr=document.getElementById('rsiRead');
 rr.textContent=rv>=70?'OVERBOUGHT':rv<=30?'OVERSOLD':'NEUTRAL';
 rr.className='value '+(rv>=70?'red':rv<=30?'green':'');

 document.getElementById('macdRead').textContent=
  (ind.macd.macd[i]-ind.macd.signal[i]).toFixed(2);
}

function showResults(){
 const wins=history.filter(x=>x.result==='WIN').length;
 const losses=history.filter(x=>x.result==='LOSS').length;
 const total=wins+losses;
 document.getElementById('wins').textContent=wins;
 document.getElementById('losses').textContent=losses;
 document.getElementById('accuracy').textContent=
  total?(wins/total*100).toFixed(1)+'%':'--';

 const body=document.getElementById('history');
 body.innerHTML='';
 if(!history.length){
  body.innerHTML='<tr><td colspan="4">No completed predictions yet</td></tr>';
  return;
 }
 history.slice(0,10).forEach(x=>{
  const tr=document.createElement('tr');
  [x.direction,'$'+x.entry.toFixed(2),'$'+x.exit.toFixed(2),x.result].forEach((v,i)=>{
   const td=document.createElement('td');
   td.textContent=v;
   if(i===3)td.className=x.result==='WIN'?'green':x.result==='LOSS'?'red':'';
   tr.appendChild(td);
  });
  body.appendChild(tr);
 });
}

function saveResults(){
 localStorage.setItem('btcSignalHistory',JSON.stringify(history));
 localStorage.setItem('btcPendingSignal',JSON.stringify(pending));
 showResults();
}

function updateCountdown(){
 const now=Math.floor(Date.now()/1000);
 const remaining=900-(now%900);
 const mm=String(Math.floor(remaining/60)).padStart(2,'0');
 const ss=String(remaining%60).padStart(2,'0');
 document.getElementById('countdown').textContent=mm+':'+ss;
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

  if(!data.length)throw new Error('No candle history');

  candles.setData(data);
  refresh();
  main.timeScale().fitContent();
  rsiChart.timeScale().fitContent();
  macdChart.timeScale().fitContent();

  const currentBucket=Math.floor(Date.now()/1000/900)*900;
  const last=data[data.length-1];

  if(last.time<currentBucket){
   lockNew15mSignal(currentBucket);
  }else{
   const nextBoundary=last.time+900;
   lockNew15mSignal(nextBoundary);
  }

  loadTimeframes();
  setInterval(loadTimeframes,60000);
  setInterval(updateCountdown,1000);
  updateCountdown();
  showResults();

  const ws=new WebSocket('wss://ws-feed.exchange.coinbase.com');
  ws.onopen=()=>{
   ws.send(JSON.stringify({
    type:'subscribe',
    product_ids:['BTC-USD'],
    channels:['ticker']
   }));
   status.textContent='Connected — waiting for live prices';
  };

  ws.onmessage=e=>{
   const m=JSON.parse(e.data);
   if(m.type!=='ticker'||m.product_id!=='BTC-USD'||!m.price)return;

   const price=Number(m.price);
   const ts=Math.floor(new Date(m.time).getTime()/1000);
   if(!Number.isFinite(price)||!Number.isFinite(ts))return;

   lastPrice=price;
   const time=Math.floor(ts/900)*900;
   const last=data[data.length-1];
   const size=Number(m.last_size)||0;

   if(!last||time>last.time){
    if(last){
     settlePrediction(last);
     lockNew15mSignal(time);
    }
    const candle={
     time,open:last?last.close:price,
     high:price,low:price,close:price,volume:size
    };
    data.push(candle);
    candles.update(candle);
   }else if(time===last.time){
    const candle={
     time,open:last.open,
     high:Math.max(last.high,price),
     low:Math.min(last.low,price),
     close:price,
     volume:(last.volume||0)+size
    };
    data[data.length-1]=candle;
    candles.update(candle);
   }

   document.getElementById('price').textContent=
    '$'+price.toLocaleString('en-US',{
     minimumFractionDigits:2,maximumFractionDigits:2
    });
   status.textContent='● LIVE — Coinbase BTC-USD';
   status.style.color=green;
   refresh();
  };

  ws.onerror=()=>{status.textContent='Coinbase live connection error';};
  ws.onclose=()=>{status.textContent='Feed disconnected — refresh to reconnect';};

 }catch(e){
  status.textContent='Could not connect: '+e.message;
  status.style.color=red;
 }
}

window.addEventListener('resize',()=>{
 for(const [id,c] of [
  ['mainChart',main],['rsiChart',rsiChart],['macdChart',macdChart]
 ]){
  c.applyOptions({width:document.getElementById(id).clientWidth});
 }
});

showResults();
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