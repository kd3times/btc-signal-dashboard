import os, sqlite3, time, math, json
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template
import requests

app = Flask(__name__)
DB = os.environ.get("DB_PATH", "forecasts.db")
COINS = ["HYPE", "BTC", "ETH", "XRP", "SOL"]
URL = "https://api.hyperliquid.xyz/info"
TIMEFRAMES = ["1m", "5m", "15m", "1h"]

def candles(coin, interval, limit=100):
    now = int(time.time() * 1000)
    widths = {"1m": 60000, "5m": 300000, "15m": 900000, "1h": 3600000}
    start = now - widths[interval] * limit
    r = requests.post(URL, json={"type": "candleSnapshot", "req": {
        "coin": coin, "interval": interval, "startTime": start, "endTime": now
    }}, timeout=15)
    r.raise_for_status()
    rows = r.json()
    if not isinstance(rows, list) or len(rows) < 30:
        raise ValueError(f"Not enough {interval} candles for {coin}")
    return rows

def pct(rows, bars=1):
    if len(rows) <= bars:
        return 0.0
    old, new = float(rows[-bars-1]["c"]), float(rows[-1]["c"])
    return (new / old - 1) * 100 if old else 0.0

def ema(values, period):
    if not values:
        return 0.0
    k = 2 / (period + 1)
    value = values[0]
    for item in values[1:]:
        value = item * k + value * (1 - k)
    return value

def rsi(values, period=14):
    if len(values) <= period:
        return 50.0
    gains, losses = [], []
    for i in range(1, len(values)):
        change = values[i] - values[i-1]
        gains.append(max(change, 0))
        losses.append(max(-change, 0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period-1) + gains[i]) / period
        avg_loss = (avg_loss * (period-1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0 if avg_gain else 50.0
    rs = avg_gain / avg_loss
    return 100 - 100 / (1 + rs)

def technicals(rows):
    closes = [float(x["c"]) for x in rows]
    highs = [float(x["h"]) for x in rows]
    lows = [float(x["l"]) for x in rows]
    volumes = [float(x.get("v", 0)) for x in rows]
    e9, e20, e50 = ema(closes[-80:], 9), ema(closes[-80:], 20), ema(closes[-80:], 50)
    macd_line = ema(closes, 12) - ema(closes, 26)
    # MACD signal line from the rolling MACD series.
    macd_series = []
    for i in range(26, len(closes)+1):
        macd_series.append(ema(closes[:i], 12) - ema(closes[:i], 26))
    macd_signal = ema(macd_series, 9) if macd_series else macd_line
    macd_hist = macd_line - macd_signal
    true_ranges = []
    for i in range(1, len(rows)):
        high, low, prev = highs[i], lows[i], closes[i-1]
        true_ranges.append(max(high-low, abs(high-prev), abs(low-prev)))
    atr = sum(true_ranges[-14:]) / max(1, len(true_ranges[-14:]))
    typical = [(highs[i] + lows[i] + closes[i]) / 3 for i in range(len(rows))]
    vol_sum = sum(volumes[-30:])
    vwap = sum(typical[i] * volumes[i] for i in range(len(rows)-30, len(rows))) / vol_sum if vol_sum > 0 else sum(closes[-30:]) / min(30, len(closes))
    prior_vol = volumes[-21:-1]
    avg_vol = sum(prior_vol) / len(prior_vol) if prior_vol else 0
    vol_ratio = volumes[-1] / avg_vol if avg_vol > 0 else 0
    # Use the preceding 20 completed candles for levels, excluding the latest candle.
    support = min(lows[-21:-1])
    resistance = max(highs[-21:-1])
    return {
        "rsi": rsi(closes), "ema9": e9, "ema20": e20, "ema50": e50,
        "macd": macd_line, "macd_signal": macd_signal, "macd_hist": macd_hist,
        "vwap": vwap, "atr": atr, "atr_pct": atr / closes[-1] * 100 if closes[-1] else 0,
        "volume": volumes[-1], "volume_ratio": vol_ratio,
        "support": support, "resistance": resistance,
        "price": closes[-1]
    }

def init_db():
    with sqlite3.connect(DB) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS forecasts (
          window INTEGER PRIMARY KEY, predicted_leader TEXT, predicted_loser TEXT,
          actual_leader TEXT, actual_loser TEXT, settled INTEGER DEFAULT 0,
          created_at TEXT, start_prices TEXT)""")
        cols = {row[1] for row in c.execute("PRAGMA table_info(forecasts)")}
        if "start_prices" not in cols:
            c.execute("ALTER TABLE forecasts ADD COLUMN start_prices TEXT")

init_db()

def market_data():
    out = {}
    for coin in COINS:
        frames = {tf: candles(coin, tf) for tf in TIMEFRAMES}
        tech = technicals(frames["1m"])
        out[coin] = {
            **tech,
            "m1": pct(frames["1m"], 1),
            "m5": pct(frames["5m"], 1),
            "m15": pct(frames["15m"], 1),
            "h1": pct(frames["1h"], 1)
        }
    # Cross-asset relative strength, based on the same weighted multi-timeframe score.
    for coin, d in out.items():
        d["momentum_score"] = 0.45*d["m1"] + 0.25*d["m5"] + 0.20*d["m15"] + 0.10*d["h1"]
    ordered = sorted(COINS, key=lambda x: out[x]["momentum_score"], reverse=True)
    for rank, coin in enumerate(ordered):
        out[coin]["relative_rank"] = rank + 1
        out[coin]["relative_strength"] = round((len(COINS)-1-rank) / (len(COINS)-1) * 100, 1)
    for coin, d in out.items():
        bullish = [
            d["price"] > d["ema20"],
            d["macd_hist"] > 0,
            d["rsi"] > 50,
            d["price"] > d["vwap"],
            d["relative_rank"] <= 2
        ]
        bearish = [
            d["price"] < d["ema20"],
            d["macd_hist"] < 0,
            d["rsi"] < 50,
            d["price"] < d["vwap"],
            d["relative_rank"] >= 4
        ]
        d["bullish_agreement"] = sum(bullish)
        d["bearish_agreement"] = sum(bearish)
        d["signal_direction"] = "UP" if sum(bullish) >= 4 else "DOWN" if sum(bearish) >= 4 else "MIXED"
        d["signal_agreement"] = max(sum(bullish), sum(bearish))
        # Agreement score, not a statistical probability of winning.
        d["confidence_score"] = round(max(sum(bullish), sum(bearish)) / 5 * 100)
    return out

def probabilities(data):
    scores = {coin: d["momentum_score"] for coin, d in data.items()}
    scale = max(0.015, (max(scores.values()) - min(scores.values())) / 2)
    def softmax(vals):
        ex = {k: math.exp(max(-20, min(20, v/scale))) for k, v in vals.items()}
        total = sum(ex.values())
        return {k: 100*v/total for k, v in ex.items()}
    return scores, softmax(scores), softmax({k: -v for k, v in scores.items()})

def record_and_settle(data, leader, loser):
    now_window = int(time.time() // 900) * 900
    current_prices = {coin: d["price"] for coin, d in data.items()}
    with sqlite3.connect(DB) as c:
        # Settle the previous 15-minute forecast using the first live snapshot
        # observed after its window closes, compared with its saved starting prices.
        old_rows = c.execute(
            "SELECT window, start_prices FROM forecasts WHERE settled=0 AND window<?",
            (now_window,)
        ).fetchall()
        for window, raw_prices in old_rows:
            if not raw_prices:
                continue
            starts = json.loads(raw_prices)
            changes = {coin: current_prices[coin] / starts[coin] - 1
                       for coin in COINS if coin in starts and starts[coin]}
            if len(changes) == len(COINS):
                actual_hi = max(changes, key=changes.get)
                actual_lo = min(changes, key=changes.get)
                c.execute(
                    "UPDATE forecasts SET actual_leader=?,actual_loser=?,settled=1 WHERE window=?",
                    (actual_hi, actual_lo, window)
                )
        c.execute(
            "INSERT OR IGNORE INTO forecasts(window,predicted_leader,predicted_loser,created_at,start_prices) VALUES(?,?,?,?,?)",
            (now_window, leader, loser, datetime.now(timezone.utc).isoformat(), json.dumps(current_prices))
        )

def scorecard():
    cutoff = int(time.time()) - 86400
    with sqlite3.connect(DB) as c:
        rows = c.execute(
            "SELECT predicted_leader,predicted_loser,actual_leader,actual_loser FROM forecasts WHERE settled=1 ORDER BY window DESC LIMIT 1000"
        ).fetchall()
        recent = c.execute(
            "SELECT actual_leader, COUNT(*) FROM forecasts "
            "WHERE settled=1 AND window>=? GROUP BY actual_leader",
            (cutoff,)
        ).fetchall()
        recent_lows = c.execute(
            "SELECT actual_loser, COUNT(*) FROM forecasts "
            "WHERE settled=1 AND window>=? GROUP BY actual_loser",
            (cutoff,)
        ).fetchall()
    n = len(rows)
    leader_hits = sum(r[0] == r[2] for r in rows)
    loser_hits = sum(r[1] == r[3] for r in rows)
    wins_24h = {coin: 0 for coin in COINS}
    for coin, count in recent:
        if coin in wins_24h:
            wins_24h[coin] = count
    downs_24h = {coin: 0 for coin in COINS}
    for coin, count in recent_lows:
        if coin in downs_24h:
            downs_24h[coin] = count
    return {
        "settled": n, "tracked_limit": 1000,
        "leader_hits": leader_hits, "loser_hits": loser_hits,
        "leader_rate": round(100*leader_hits/n, 1) if n else None,
        "loser_rate": round(100*loser_hits/n, 1) if n else None,
        "wins_24h": wins_24h,\n        "downs_24h": downs_24h,
        "settled_24h": sum(wins_24h.values())
    }

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/api/data")
def api_data():
    try:
        data = market_data()
        scores, win, lose = probabilities(data)
        leader = max(scores, key=scores.get)
        loser = min(scores, key=scores.get)
        most_bearish = min(scores, key=scores.get)
        record_and_settle(data, leader, loser)
        ranked = sorted(COINS, key=lambda x: scores[x], reverse=True)
        assets = []
        for coin in ranked:
            d = data[coin]
            assets.append({
                "coin": coin, **d,
                "score": round(scores[coin], 6),
                "leader_probability": round(win[coin], 1),
                "last_probability": round(lose[coin], 1),
                "bearish_alignment": sum(d[tf] < 0 for tf in ["m1", "m5", "m15", "h1"])
            })
        return jsonify({
            "assets": assets, "leader": leader, "last": loser,
            "most_bearish": most_bearish,
            "updated": datetime.now(timezone.utc).isoformat(),
            "scorecard": scorecard()
        })
    except Exception as e:
        return jsonify({"error": str(e), "scorecard": scorecard()}), 503

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
