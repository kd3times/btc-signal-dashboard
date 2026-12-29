import os, sqlite3, time, math
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template
import requests

app = Flask(__name__)
DB = os.environ.get("DB_PATH", "forecasts.db")
COINS = ["HYPE", "BTC", "ETH", "XRP", "SOL"]
URL = "https://api.hyperliquid.xyz/info"

def candles(coin, interval, limit=80):
    now = int(time.time() * 1000)
    widths = {"1m":60000, "5m":300000, "15m":900000, "1h":3600000}
    start = now - widths[interval] * limit
    r = requests.post(URL, json={"type":"candleSnapshot","req":{"coin":coin,"interval":interval,"startTime":start,"endTime":now}}, timeout=12)
    r.raise_for_status()
    return r.json()

def pct(rows, bars):
    if len(rows) <= bars: return 0.0
    old = float(rows[-bars-1]["c"])
    new = float(rows[-1]["c"])
    return (new / old - 1) * 100 if old else 0.0

def init_db():
    with sqlite3.connect(DB) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS forecasts (
          window INTEGER PRIMARY KEY, predicted_leader TEXT, predicted_loser TEXT,
          actual_leader TEXT, actual_loser TEXT, settled INTEGER DEFAULT 0,
          created_at TEXT)""")
init_db()

def market_data():
    out = {}
    for coin in COINS:
        frames = {tf:candles(coin,tf) for tf in ["1m","5m","15m","1h"]}
        out[coin] = {
          "price": float(frames["1m"][-1]["c"]),
          "m1": pct(frames["1m"],1), "m5": pct(frames["5m"],1),
          "m15": pct(frames["15m"],1), "h1": pct(frames["1h"],1)
        }
    return out

def probabilities(data):
    # Heuristic ranking probabilities, not calibrated market odds.
    scores = {}
    for coin,d in data.items():
        scores[coin] = 0.45*d["m1"] + 0.25*d["m5"] + 0.20*d["m15"] + 0.10*d["h1"]
    scale = max(0.015, (max(scores.values())-min(scores.values()))/2)
    def softmax(vals):
        ex = {k: math.exp(max(-20,min(20,v/scale))) for k,v in vals.items()}
        total = sum(ex.values())
        return {k:100*v/total for k,v in ex.items()}
    return scores, softmax(scores), softmax({k:-v for k,v in scores.items()})

def record_and_settle(data, leader, loser):
    window = int(time.time() // 900) * 900
    with sqlite3.connect(DB) as c:
        c.execute("INSERT OR IGNORE INTO forecasts(window,predicted_leader,predicted_loser,created_at) VALUES(?,?,?,?)",
                  (window,leader,loser,datetime.now(timezone.utc).isoformat()))
        rows = c.execute("SELECT window FROM forecasts WHERE settled=0 AND window<=?", (int(time.time()//900)*900-900,)).fetchall()
        for (w,) in rows:
            # Compare the close at/after the forecast window with the close at its start.
            changes = {}
            for coin in COINS:
                cs = candles(coin,"15m",3)
                if len(cs)>=2:
                    changes[coin] = float(cs[-1]["c"])/float(cs[-2]["o"])-1
            if len(changes)==len(COINS):
                actual_hi=max(changes,key=changes.get); actual_lo=min(changes,key=changes.get)
                c.execute("UPDATE forecasts SET actual_leader=?,actual_loser=?,settled=1 WHERE window=?",(actual_hi,actual_lo,w))

def scorecard():
    with sqlite3.connect(DB) as c:
        rows=c.execute("SELECT predicted_leader,predicted_loser,actual_leader,actual_loser FROM forecasts WHERE settled=1 ORDER BY window DESC LIMIT 1000").fetchall()
    n=len(rows)
    return {"settled":n,"tracked_limit":1000,
      "leader_hits":sum(r[0]==r[2] for r in rows),
      "loser_hits":sum(r[1]==r[3] for r in rows),
      "leader_rate":round(100*sum(r[0]==r[2] for r in rows)/n,1) if n else None,
      "loser_rate":round(100*sum(r[1]==r[3] for r in rows)/n,1) if n else None}

@app.route("/")
def home(): return render_template("index.html")

@app.route("/api/data")
def api_data():
    try:
        data=market_data()
        scores, win, lose=probabilities(data)
        leader=max(scores,key=scores.get); loser=min(scores,key=scores.get)
        record_and_settle(data,leader,loser)
        ranked=sorted(COINS,key=lambda x:scores[x],reverse=True)
        return jsonify({"assets":[{"coin":x,**data[x],"score":round(scores[x],5),"leader_probability":round(win[x],1),"last_probability":round(lose[x],1),\n          "bearish_score":round(-(0.45*data[x]["m1"]+0.25*data[x]["m5"]+0.20*data[x]["m15"]+0.10*data[x]["h1"]),5),\n          "bearish_alignment":sum(data[x][tf] < 0 for tf in ["m1","m5","m15","h1"])} for x in ranked],
          "leader":leader,"last":loser,\n          "most_bearish":max(COINS,key=lambda x:-(0.45*data[x]["m1"]+0.25*data[x]["m5"]+0.20*data[x]["m15"]+0.10*data[x]["h1"])),\n          "updated":datetime.now(timezone.utc).isoformat(),"scorecard":scorecard()})
    except Exception as e:
        return jsonify({"error":str(e),"scorecard":scorecard()}),503

if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
