# Crypto Leader 15M
A separate five-asset relative momentum dashboard for HYPE, BTC, ETH, XRP and SOL.

## Deploy on Render
Create a new **Web Service** from this repository and set:
- Root Directory: `crypto-leader`
- Runtime: Python
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`

Add a persistent disk mounted at `/var/data` and set environment variable `DB_PATH=/var/data/forecasts.db` to preserve the 1,000-result score history. Without a persistent disk, the history can reset on redeploy/restart.

## Notes
The leader/last-place percentages are heuristic softmax estimates, not statistically calibrated probabilities. The service does not execute trades. Data is pulled from Hyperliquid public perpetual candle endpoints.
