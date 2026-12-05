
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
.chart{height:180px}
#mainChart{height:400px}
.green{color:#20c981}.red{color:#ff5964}
.signal{font-size:28px;font-weight:bold;text-align:center;padding:12px}
table{width:100%;border-collapse:collapse;font-size:12px}
td,th{padding:9px 5px;text-align:left;border-bottom:1px solid #293548}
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
<div class="panel-title">LIVE SIGNAL</div>
<div class="signal" id="signal">WAIT</div>
<div style="text-align:center" id="agreement">Waiting for indicators...</div>
<div style="text-align:center;padding:8px" id="strength">Signal strength: --</div>
</div>

<div class="panel">
<div class="panel-title">BTC 15-minute candles · EMA 20 · EMA 50 · VWAP</div>
<div id="mainChart" style="height:400px"></div>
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
Coinbase Exchange BTC-USD data. Signals are experimental, not guaranteed predictions. Each prediction is evaluated against the next completed 15-minute candle. Results are saved in this browser only. Clearing browser data can erase them. Kalshi BRTI is a separate price source.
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

const main=makeChart('mainChart',400);
const candles=main.addCandlestickSeries({
 upColor:green,downColor:red,borderUpColor:green,borderDownColor:red,
 wickUpColor:green,wickDownColor:red
});
const ema20Line=main.addLineSeries({color:'#f5c542',lineWidth:2,title:'EMA 20'});
const ema50Line=main.addLineSeries({color:'#4da3ff',lineWidth:2,title:'EMA 50'});
const vwapLine=main.addLineSeries({color:'#d68cff',lineWidth:2,title:'VWAP'});

const rsiChart=makeChart('rsiChart',180);
const rsiLine=rsiChart.addLineSeries({color:'#f5c542',lineWidth:2,title:'RSI'});
rsiLine.createPriceLine({price:70,color:red,lineStyle:2});
rsiLine.createPriceLine({price:30,color:green,lineStyle:2});

const macdChart=makeChart('macdChart',180);
const macdLine=macdChart.addLineSeries({color:'#4da3ff',lineWidth:2,title:'MACD'});
const signalLine=macdChart.addLineSeries({color:'#f5c542',lineWidth:2,title:'Signal'});
const histogram=macdChart.addHistogramSeries({title:'Histogram'});

let data=[];
let currentSignal='WAIT';
let lastSignalCandle=null;
let pending=null;
let history=[];

try{
 history=JSON.parse(localStorage.getItem('btcSignalHistory')||'[]');
 pending=JSON.parse(localStorage.getItem('btcPendingSignal')||'null');
}catch(e){history=[];pending=null;}

function emaValues(values,period){
 const out=[],k=2/(period+1);
 let prev=null;
 values.forEach((v,i)=>{
  prev=prev===null?v:(v-prev)*k+prev;
  out.push({time:data[i].time,value:prev});
 });
 return out;
}

function calculateRSI(period=14){
 const out=[];
 let gains=0,losses=0,avgGain=0,avgLoss=0;
 for(let i=1;i<data.length;i++){
  const change=data[i].close-data[i-1].close;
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
   out.push({time:data[i].time,value:100-100/(1+rs)});
  }
 }
 return out;
}

function calculateVWAP(){
 let pv=0,vol=0;
 return data.map(c=>{
  const v=Number(c.volume)||0;
  pv+=((c.high+c.low+c.close)/3)*v;
  vol+=v;
  return {time:c.time,value:vol?pv/vol:c.close};
 });
}

function calculateMACD(){
 const fast=emaValues(data.map(c=>c.close),12);
 const slow=emaValues(data.map(c=>c.close),26);
 const values=fast.map((v,i)=>v.value-slow[i].value);
 const k=2/10;
 let prev=null;
 const signal=values.map((v,i)=>{
  prev=prev===null?v:(v-prev)*k+prev;
  return {time:data[i].time,value:prev};
 });
 const macd=values.map((v,i)=>({time:data[i].time,value:v}));
 const hist=macd.map((v,i)=>({
  time:v.time,value:v.value-signal[i].value,
  color:v.value>=signal[i].value?green:red
 }));
 return {macd,signal,hist};
}

function calculateIndicators(){
 const e20=emaValues(data.map(c=>c.close),20);
 const e50=emaValues(data.map(c=>c.close),50);
 const vw=calculateVWAP();
 const rsi=calculateRSI();
 const macd=calculateMACD();
 ema20Line.setData(e20);
 ema50Line.setData(e50);
 vwapLine.setData(vw);
 rsiLine.setData(rsi);
 macdLine.setData(macd.macd);
 signalLine.setData(macd.signal);
 histogram.setData(macd.hist);
 return {e20,e50,vw,rsi,macd};
}

function showResults(){
 const wins=history.filter(x=>x.result==='WIN').length;
 const losses=history.filter(x=>x.result==='LOSS').length;
 const total=wins+losses;
 document.getElementById('wins').textContent=wins;
 document.getElementById('losses').textContent=losses;
 document.getElementById('accuracy').textContent=total?(wins/total*100).toFixed(1)+'%':'--';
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
   if(i===3)td.className=x.result==='WIN'?'green':'red';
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

function makeSignal(ind){
 if(data.length<50||!ind.rsi.length)return;
 const i=ind.rsi.length-1;
 const price=data.at(-1).close;
 const votes=[
  ind.e20.at(-1).value>ind.e50.at(-1).value?1:-1,
  price>ind.vw.at(-1).value?1:-1,
  ind.rsi[i].value>50?1:-1,
  ind.macd.macd.at(-1).value>ind.macd.signal.at(-1).value?1:-1
 ];
 const score=votes.reduce((a,b)=>a+b,0);
 const up=votes.filter(v=>v===1).length;
 const down=4-up;
 let direction='WAIT';
 if(up>=3)direction='UP';
 else if(down>=3)direction='DOWN';

 const el=document.getElementById('signal');
 el.textContent=direction;
 el.className='signal '+(direction==='UP'?'green':direction==='DOWN'?'red':'');
 document.getElementById('agreement').textContent=
  up+' of 4 indicators bullish · '+down+' of 4 bearish';
 document.getElementById('strength').textContent=
  'Agreement: '+Math.max(up,down)+'/4 · '+(direction==='WAIT'?'No clear direction':'Not a probability');

 currentSignal=direction;
 return direction;
}

function settlePrediction(closedCandle){
 if(!pending||pending.targetTime!==closedCandle.time)return;
 if(pending.direction!=='WAIT'){
  const result=closedCandle.close>pending.entry?'WIN':
   closedCandle.close<pending.entry?'LOSS':'TIE';
  history.unshift({
   direction:pending.direction,entry:pending.entry,
   exit:closedCandle.close,result
  });
  history=history.slice(0,100);
 }
 pending=null;
 saveResults();
}

function updateSignal(ind,newCandleTime){
 if(lastSignalCandle===newCandleTime)return;
 lastSignalCandle=newCandleTime;
 const direction=makeSignal(ind);
 if(!direction)return;
 const closed=data[data.length-1];
 if(direction!=='WAIT'){
  pending={
   direction,
   entry:closed.close,
   targetTime:newCandleTime
  };
  saveResults();
 }
}

function refresh(){
 if(data.length<50)return;
 const ind=calculateIndicators();
 const last=data.at(-1);
 document.getElementById('ema20').textContent=ind.e20.at(-1).value.toFixed(2);
 document.getElementById('ema50').textContent=ind.e50.at(-1).value.toFixed(2);
 document.getElementById('vwap').textContent=ind.vw.at(-1).value.toFixed(2);
 const rv=ind.rsi.at(-1).value;
 document.getElementById('rsi').textContent=rv.toFixed(1);
 const rr=document.getElementById('rsiRead');
 rr.textContent=rv>=70?'OVERBOUGHT':rv<=30?'OVERSOLD':'NEUTRAL';
 rr.className='value '+(rv>=70?'red':rv<=30?'green':'');
 document.getElementById('macdRead').textContent=
  (ind.macd.macd.at(-1).value-ind.macd.signal.at(-1).value).toFixed(2);
 makeSignal(ind);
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
  showResults();

  const ws=new WebSocket('wss://ws-feed.exchange.coinbase.com');
  ws.onopen=()=>{
   ws.send(JSON.stringify({type:'subscribe',product_ids:['BTC-USD'],channels:['ticker']}));
   status.textContent='Connected — waiting for live prices';
  };
  ws.onmessage=e=>{
   const m=JSON.parse(e.data);
   if(m.type!=='ticker'||m.product_id!=='BTC-USD'||!m.price)return;
   const price=Number(m.price);
   const ts=Math.floor(new Date(m.time).getTime()/1000);
   if(!Number.isFinite(price)||!Number.isFinite(ts))return;
   const time=Math.floor(ts/900)*900;
   const last=data.at(-1);
   const size=Number(m.last_size)||0;

   if(!last||time>last.time){
    if(last){
     settlePrediction(last);
     const ind=calculateIndicators();
     updateSignal(ind,time);
    }
    const candle={time,open:last?last.close:price,high:price,low:price,close:price,volume:size};
    data.push(candle);
    candles.update(candle);
   }else if(time===last.time){
    const candle={time,open:last.open,high:Math.max(last.high,price),
     low:Math.min(last.low,price),close:price,
     volume:(last.volume||0)+size};
    data[data.length-1]=candle;
    candles.update(candle);
   }
   document.getElementById('price').textContent='$'+price.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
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
 for(const [id,c] of [['mainChart',main],['rsiChart',rsiChart],['macdChart',macdChart]]){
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
