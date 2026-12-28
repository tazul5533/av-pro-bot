import os, time, threading, requests
from flask import Flask

app = Flask(__name__)
TOKEN = os.environ.get("BOT_TOKEN", "")
CHANNEL = os.environ.get("CHANNEL_ID", "")
PAIRS = ["CADJPY=X","USDJPY=X","EURUSD=X","GBPUSD=X","AUDUSD=X","EURJPY=X"]
NAMES = {"CADJPY=X":"CAD/JPY (OTC)","USDJPY=X":"USD/JPY (OTC)","EURUSD=X":"EUR/USD (OTC)","GBPUSD=X":"GBP/USD (OTC)","AUDUSD=X":"AUD/USD (OTC)","EURJPY=X":"EUR/JPY (OTC)"}
latest = {"pair":"Scanning...","dir":"WAIT","conf":0,"time":"--:--"}

def ema(data, n):
    k = 2/(n+1); v = data[0]
    for x in data[1:]: v = x*k + v*(1-k)
    return v

def analyze(symbol):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1m&range=1d"
    r = requests.get(url, headers={"User-Agent":"Mozilla/5.0"}, timeout=15).json()
    closes = [c for c in r["chart"]["result"][0]["indicators"]["quote"][0]["close"] if c]
    if len(closes) < 30: return None
    e5, e13, e21 = ema(closes,5), ema(closes,13), ema(closes,21)
    gains = [max(closes[i]-closes[i-1],0) for i in range(-14,0)]
    losses = [max(closes[i-1]-closes[i],0) for i in range(-14,0)]
    rsi = 100 - 100/(1 + (sum(gains)+1e-9)/(sum(losses)+1e-9))
    score = 0
    score += 2 if e5 > e13 else -2
    score += 2 if e13 > e21 else -2
    score += 1 if closes[-1] > e5 else -1
    score += 1 if 50 < rsi < 70 else -1 if 30 < rsi < 50 else 0
    direction = "UP - CALL" if score > 0 else "DOWN - PUT"
    conf = min(85, 55 + abs(score)*5)
    return {"pair":NAMES[symbol],"dir":direction,"conf":conf,"score":abs(score),
            "time":time.strftime("%H:%M")}

def send_telegram(s):
    if not TOKEN or not CHANNEL: return
    arrow = "🟢⬆️" if "UP" in s["dir"] else "🔴⬇️"
    text = (f"🔥 AV PRO\nAI LIVE SCAN COMPLETE\n\n✅ SIGNAL READY\n"
            f"Pair: {s['pair']}\n{arrow} {s['dir']}\nTime: 1 Minute\n"
            f"Confidence: {s['conf']}%\nEntry Time: {s['time']}")
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                      json={"chat_id":CHANNEL,"text":text}, timeout=15)
    except Exception as e:
        print("Telegram error:", e)

def loop():
    global latest
    last_key = ""
    while True:
        try:
            results = [x for x in (analyze(p) for p in PAIRS) if x]
            if results:
                latest = max(results, key=lambda x: x["score"])
                key = latest["pair"] + latest["dir"] + str(int(time.time())//300)
                if key != last_key:
                    send_telegram(latest); last_key = key
        except Exception as e:
            print("Scan error:", e)
        time.sleep(60)

@app.route("/")
def home():
    color = "#00ff88" if "UP" in latest["dir"] else "#ff3355"
    return f"""<meta http-equiv="refresh" content="10">
    <body style="background:#050510;color:white;font-family:Arial;text-align:center;padding:30px">
    <div style="max-width:420px;margin:auto;border:2px solid #00d4ff;border-radius:20px;padding:25px;box-shadow:0 0 25px #00d4ff">
    <h1 style="color:#00d4ff">AV PRO</h1><p>AI LIVE SCAN COMPLETE</p>
    <h2 style="color:#00ff88">✅ SIGNAL READY</h2>
    <h2>Pair: {latest['pair']}</h2>
    <h1 style="color:{color}">{latest['dir']}</h1>
    <p>Time: 1 Minute</p><p>Confidence: {latest['conf']}%</p>
    <p>Entry Time: {latest['time']}</p></div></body>"""

threading.Thread(target=loop, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
