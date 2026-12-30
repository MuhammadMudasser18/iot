"""IoT Smart Bin - cloud dashboard + ML prediction server.

Separate semester project. NOT part of SMRS FYP.
Arduino Uno -> laptop bridge -> POST /update -> this server -> dashboard.
ML model: original trained pickle from the IoT repo
(models/smart_bin_best_model.pkl), features: fill_level_pct, distance_cm.
"""
import os
import pickle
import time
from collections import deque
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

BASE = Path(__file__).resolve().parent
MODEL_PATH = Path(os.environ.get("MODEL_PATH", BASE.parent / "models" / "smart_bin_best_model.pkl"))
API_KEY = os.environ.get("IOT_API_KEY", "").strip()
ALERT_LEVEL = 80.0

app = FastAPI(title="IoT Smart Bin")

model = None
model_error = None
try:
    import joblib
    model = joblib.load(MODEL_PATH)
except Exception:
    try:
        with open(MODEL_PATH, "rb") as f:
            model = pickle.load(f)
    except Exception as exc:  # dashboard still works with the 80% rule
        model_error = f"{type(exc).__name__}: {exc}"

last = {"received": False, "distance": None, "fill": None,
        "ml_prediction": None, "ml_probability": None, "updated_at": None}
history = deque(maxlen=100)


def predict(fill: float, distance: float):
    """Return (prediction, probability_of_full) or (None, None)."""
    if model is None:
        return None, None
    try:
        import pandas as pd
        X = pd.DataFrame([{"fill_level_pct": fill, "distance_cm": distance}])
        pred = int(model.predict(X)[0])
        prob = None
        if hasattr(model, "predict_proba"):
            proba = model.predict_proba(X)[0]
            classes = list(model.classes_) if hasattr(model, "classes_") else [0, 1]
            if 1 in classes:
                prob = float(proba[classes.index(1)])
        return pred, prob
    except Exception:
        return None, None


@app.get("/health")
def health():
    return {"status": "ok", "project": "iot-smart-bin",
            "model_loaded": model is not None,
            "model_type": type(model).__name__ if model is not None else None,
            "model_error": model_error, "alert_level": ALERT_LEVEL}


@app.post("/update")
async def update(request: Request):
    if API_KEY and request.headers.get("x-api-key", "") != API_KEY:
        return JSONResponse({"error": "invalid api key"}, status_code=401)
    distance = fill = None
    ctype = request.headers.get("content-type", "")
    if "application/json" in ctype:
        body = await request.json()
        distance = body.get("distance", body.get("distance_cm"))
        fill = body.get("fill", body.get("fill_level_pct"))
    else:
        text = (await request.body()).decode("utf-8", "ignore").strip()
        if "," in text:
            a, b = text.split(",", 1)
            distance, fill = float(a), float(b)
    if distance is None or fill is None:
        return JSONResponse({"error": "send distance and fill"}, status_code=400)
    distance, fill = float(distance), max(0.0, min(100.0, float(fill)))
    pred, prob = predict(fill, distance)
    last.update(received=True, distance=round(distance, 2), fill=round(fill, 2),
                ml_prediction=pred,
                ml_probability=round(prob, 4) if prob is not None else None,
                updated_at=time.time())
    history.append(dict(last))
    return {"ok": True, **last}


@app.get("/data")
def data():
    fresh = bool(last["received"] and time.time() - (last["updated_at"] or 0) < 15)
    return {**last, "received": fresh, "alert": bool(last["fill"] is not None and last["fill"] >= ALERT_LEVEL),
            "history": list(history)[-30:]}


DASHBOARD = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>IoT Smart Bin Monitoring</title>
<meta name="description" content="Live smart bin fill-level monitoring with Arduino ultrasonic sensing and Random Forest ML prediction.">
<style>
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;color:#eef6f2;font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif;background:#07120e;overflow-x:hidden}
.bg{position:fixed;inset:0;z-index:-2;background:radial-gradient(900px 500px at 15% -5%,rgba(47,191,113,.35),transparent 60%),radial-gradient(800px 500px at 90% 0%,rgba(56,189,248,.25),transparent 60%),radial-gradient(700px 600px at 50% 110%,rgba(245,181,68,.18),transparent 60%),linear-gradient(160deg,#07120e,#0b1f18 55%,#071521)}
.grid-bg{position:fixed;inset:0;z-index:-1;opacity:.16;background-image:linear-gradient(rgba(255,255,255,.14) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.14) 1px,transparent 1px);background-size:44px 44px;mask-image:linear-gradient(to bottom,black,transparent 75%)}
.wrap{max-width:1180px;margin:auto;padding:26px 18px 54px}
nav{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:12px;font-weight:800;letter-spacing:.02em}
.logo{width:44px;height:44px;border-radius:14px;display:grid;place-items:center;background:linear-gradient(145deg,#2fbf71,#0ea5e9);box-shadow:0 12px 30px rgba(47,191,113,.35);font-size:22px}
.live{display:flex;align-items:center;gap:9px;padding:9px 14px;border-radius:999px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16);backdrop-filter:blur(14px);font-size:13px;font-weight:700}
.dot{width:10px;height:10px;border-radius:50%;background:#f5b544;box-shadow:0 0 0 0 rgba(245,181,68,.6);animation:pulse 1.6s infinite}
.dot.on{background:#2fbf71;box-shadow:0 0 0 0 rgba(47,191,113,.6)}
@keyframes pulse{70%{box-shadow:0 0 0 10px transparent}100%{box-shadow:0 0 0 0 transparent}}
.hero{text-align:center;padding:52px 10px 30px}
.eyebrow{color:#7ee2ae;font-weight:800;letter-spacing:.22em;font-size:12px;text-transform:uppercase}
h1{font-size:clamp(38px,7vw,72px);line-height:1.02;margin:14px 0 14px;letter-spacing:-.04em}
h1 span{background:linear-gradient(90deg,#2fbf71,#38bdf8,#f5b544);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero p{max-width:760px;margin:auto;color:#b9cec4;font-size:clamp(16px,2.4vw,20px);line-height:1.65}
.alert{margin:22px 0;padding:18px 20px;border-radius:20px;border:1px solid rgba(255,255,255,.18);background:rgba(255,255,255,.08);backdrop-filter:blur(18px);font-weight:800;font-size:clamp(16px,2.6vw,21px);display:flex;gap:12px;align-items:center;transition:.35s}
.alert.ok{border-color:rgba(47,191,113,.55);background:rgba(47,191,113,.14);color:#bbf7d0}
.alert.warn{border-color:rgba(245,181,68,.65);background:rgba(245,181,68,.16);color:#fde68a}
.alert.full{border-color:rgba(244,87,76,.8);background:rgba(244,87,76,.2);color:#fecaca;animation:flash 1s infinite alternate}
@keyframes flash{from{box-shadow:0 0 0 rgba(244,87,76,0)}to{box-shadow:0 0 34px rgba(244,87,76,.45)}}
.main{display:grid;grid-template-columns:1.15fr .85fr;gap:18px}
.glass{background:linear-gradient(145deg,rgba(255,255,255,.13),rgba(255,255,255,.055));border:1px solid rgba(255,255,255,.17);border-radius:28px;padding:26px;backdrop-filter:blur(20px);box-shadow:0 24px 60px rgba(0,0,0,.28)}
.label{color:#9fb8ab;font-size:12px;font-weight:800;letter-spacing:.18em;text-transform:uppercase}
.gauge-wrap{display:grid;grid-template-columns:230px 1fr;gap:24px;align-items:center;margin-top:18px}
.ring{position:relative;width:220px;height:220px;margin:auto}
.ring svg{transform:rotate(-90deg)}
.ring .center{position:absolute;inset:0;display:grid;place-content:center;text-align:center}
.big{font-size:56px;font-weight:900;letter-spacing:-.05em;line-height:1}
.unit{color:#9fb8ab;font-weight:700}
.bin{height:190px;border:3px solid rgba(255,255,255,.35);border-top:0;border-radius:0 0 28px 28px;position:relative;overflow:hidden;background:rgba(255,255,255,.05)}
.bin:before{content:"";position:absolute;top:0;left:-8px;right:-8px;height:12px;background:rgba(255,255,255,.35);border-radius:8px}
#binfill{position:absolute;left:0;right:0;bottom:0;height:0;background:linear-gradient(to top,#16a34a,#2fbf71,#a7f3d0);transition:height .6s ease,background .4s}
.bin-lines{position:absolute;inset:18px 14px;background:repeating-linear-gradient(to top,transparent 0 34px,rgba(255,255,255,.14) 34px 35px)}
.stats{display:grid;grid-template-columns:repeat(2,1fr);gap:18px}
.stat .value{font-size:clamp(30px,5vw,44px);font-weight:900;margin:12px 0 4px;letter-spacing:-.03em}
.sub{color:#a9c2b5;line-height:1.55}
.bar{height:12px;background:rgba(255,255,255,.12);border-radius:999px;overflow:hidden;margin-top:14px}
.bar i{display:block;height:100%;width:0;border-radius:999px;background:#2fbf71;transition:.5s}
.legend{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}
.chip{padding:7px 11px;border-radius:999px;font-size:12px;font-weight:800;border:1px solid rgba(255,255,255,.16);background:rgba(255,255,255,.07)}
canvas{width:100%;height:190px;display:block;margin-top:14px}
.section{margin-top:22px}
.section h2{font-size:clamp(26px,4vw,38px);margin:0 0 8px;letter-spacing:-.03em}
.section>p{color:#aec6b9;line-height:1.7;max-width:820px}
.steps{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-top:20px}
.step{padding:22px;border-radius:24px;background:rgba(255,255,255,.075);border:1px solid rgba(255,255,255,.14);backdrop-filter:blur(16px)}
.step .n{width:38px;height:38px;border-radius:12px;display:grid;place-items:center;font-weight:900;background:linear-gradient(145deg,#2fbf71,#0ea5e9);margin-bottom:14px}
.step h3{margin:0 0 8px}.step p{color:#aec6b9;line-height:1.65;margin:0}
.two{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:18px}
ul{color:#c4d8cd;line-height:1.85;padding-left:20px}
button{border:0;cursor:pointer;border-radius:999px;padding:12px 18px;font-weight:900;color:#052e1b;background:linear-gradient(90deg,#2fbf71,#7ee2ae)}
footer{text-align:center;color:#8fa99b;padding:34px 10px 0;line-height:1.7}
@media(max-width:900px){.main,.two{grid-template-columns:1fr}.steps{grid-template-columns:repeat(2,1fr)}}
@media(max-width:600px){.wrap{padding:18px 12px 42px}.hero{padding:36px 4px 22px}.gauge-wrap{grid-template-columns:1fr}.stats{grid-template-columns:1fr}.steps{grid-template-columns:1fr}.glass{padding:20px;border-radius:22px}.ring{width:200px;height:200px}}
</style></head><body><div class="bg"></div><div class="grid-bg"></div><div class="wrap">
<nav><div class="brand"><div class="logo">♻</div><div>IoT Smart Bin<br><small style="color:#9fb8ab">Monitoring System</small></div></div>
<div class="live"><span class="dot" id="dot"></span><span id="liveText">Waiting for Arduino</span></div></nav>

<header class="hero"><div class="eyebrow">IoT Semester Project</div>
<h1>Smart Bin<br><span>Monitoring</span></h1>
<p>Live fill-level sensing with Arduino ultrasonic measurement, Random Forest machine-learning prediction and instant full-bin alerts on a modern web dashboard.</p></header>

<div class="alert" id="alert"><span id="alertIcon">◌</span><span id="alertText">Waiting for Arduino sensor data...</span></div>

<section class="main">
<div class="glass"><div class="label">Live garbage fill level</div>
<div class="gauge-wrap">
<div class="ring"><svg width="220" height="220" viewBox="0 0 220 220"><circle cx="110" cy="110" r="92" fill="none" stroke="rgba(255,255,255,.12)" stroke-width="16"/><circle id="ringArc" cx="110" cy="110" r="92" fill="none" stroke="#2fbf71" stroke-width="16" stroke-linecap="round" stroke-dasharray="578" stroke-dashoffset="578" style="transition:.6s"/></svg>
<div class="center"><div class="big"><span id="fill">--</span><span class="unit">%</span></div><div class="sub" id="binstatus">Waiting</div></div></div>
<div><div class="bin"><div id="binfill"></div><div class="bin-lines"></div></div>
<div class="legend"><span class="chip" style="color:#7dd3fc">● Empty ≤20%</span><span class="chip" style="color:#7ee2ae">● Normal</span><span class="chip" style="color:#fcd34d">● Nearly full ≥60%</span><span class="chip" style="color:#fca5a5">● FULL ≥80%</span></div></div>
</div></div>

<div class="stats">
<div class="glass stat"><div class="label">Sensor distance</div><div class="value"><span id="dist">--</span> <span class="unit">cm</span></div><div class="sub">Distance from ultrasonic sensor to garbage surface. Smaller distance means fuller bin.</div></div>
<div class="glass stat"><div class="label">ML prediction</div><div class="value" id="ml">--</div><div class="sub" id="mlp">Random Forest model result will appear here.</div><div class="bar"><i id="probBar"></i></div></div>
<div class="glass stat"><div class="label">Alert level</div><div class="value">80<span class="unit">%</span></div><div class="sub">Buzzer and red dashboard alert activate when fill level reaches 80%.</div></div>
<div class="glass stat"><div class="label">Last update</div><div class="value" id="upd" style="font-size:30px">Waiting</div><div class="sub">Dashboard refreshes every second with the latest Arduino reading.</div><p><button id="notifyBtn">Enable browser alerts</button></p></div>
</div></section>

<section class="glass section"><div class="label">Recent readings</div><h2>Fill-level history</h2><p>Latest readings received from Arduino. The red line marks the 80% full-alert level.</p><canvas id="chart" width="1000" height="260"></canvas></section>

<section class="section"><div class="eyebrow">Project explanation</div><h2>How this system works</h2>
<p>An ultrasonic sensor measures the empty space inside the bin. Arduino converts distance into fill percentage, the local bridge sends the newest reading to the cloud server, and the trained ML model predicts whether the bin needs collection.</p>
<div class="steps">
<div class="step"><div class="n">1</div><h3>Sense</h3><p>HC-SR04 ultrasonic sensor measures distance inside the 50 cm bin every second.</p></div>
<div class="step"><div class="n">2</div><h3>Calculate</h3><p>Arduino Uno calculates fill percentage and turns the buzzer on at 80% or above.</p></div>
<div class="step"><div class="n">3</div><h3>Send</h3><p>The local Python bridge sends only the latest reading through HTTPS to the Oracle server.</p></div>
<div class="step"><div class="n">4</div><h3>Predict & alert</h3><p>Random Forest predicts full or not full. Dashboard changes color and shows a clear collection alert.</p></div>
</div></section>

<section class="two">
<div class="glass"><div class="label">Machine learning</div><h2 style="font-size:30px;margin:10px 0">Random Forest model</h2><ul>
<li>Inputs: fill level percentage and sensor distance</li><li>Output 0: bin is not full</li><li>Output 1: bin is full, collect now</li><li>Probability shows model confidence for full class</li></ul></div>
<div class="glass"><div class="label">Why it matters</div><h2 style="font-size:30px;margin:10px 0">Cleaner, smarter collection</h2><ul>
<li>No need to check bins manually again and again</li><li>Collection team gets alert before overflow</li><li>Live status visible from anywhere on web</li><li>Less smell, less litter, better hygiene</li></ul></div>
</section>
<footer>IoT Smart Bin Monitoring • Arduino Uno • Ultrasonic Sensing • Random Forest ML • FastAPI Cloud Dashboard</footer>
</div><script>
const $=id=>document.getElementById(id);let wasFull=false;
function state(fill){if(fill>=80)return['FULL','#f4574c','full','🚨','FULL BIN ALERT — collect now! Fill level reached 80% or above.'];
if(fill>=60)return['Nearly Full','#f5b544','warn','⚠','Warning — bin is nearly full. Collection should be planned soon.'];
if(fill<=20)return['Empty','#38bdf8','ok','✓','Bin is empty or almost empty.'];
return['Normal','#2fbf71','ok','✓','Bin is operating normally.'];}
function draw(hist){const c=$('chart'),x=c.getContext('2d');x.clearRect(0,0,c.width,c.height);
x.strokeStyle='rgba(244,87,76,.75)';x.setLineDash([8,8]);x.beginPath();let y=c.height-20-(.8*(c.height-40));x.moveTo(0,y);x.lineTo(c.width,y);x.stroke();x.setLineDash([]);
if(!hist||hist.length<2)return;x.strokeStyle='#2fbf71';x.lineWidth=4;x.lineJoin='round';x.beginPath();
hist.forEach((h,i)=>{let px=i/(hist.length-1)*(c.width-20)+10,py=c.height-20-((h.fill||0)/100*(c.height-40));i?x.lineTo(px,py):x.moveTo(px,py)});x.stroke();
x.lineTo(c.width-10,c.height-20);x.lineTo(10,c.height-20);x.closePath();x.fillStyle='rgba(47,191,113,.16)';x.fill();}
async function tick(){try{const d=await(await fetch('/data',{cache:'no-store'})).json();
if(!d.received){$('dot').className='dot';$('liveText').innerText='Waiting for Arduino';$('alert').className='alert warn';$('alertIcon').innerText='◌';$('alertText').innerText='Waiting for Arduino sensor data... Start the local bridge to go live.';return}
$('dot').className='dot on';$('liveText').innerText='LIVE • Arduino connected';
let[s,color,cls,icon,msg]=state(d.fill);
$('fill').innerText=d.fill.toFixed(1);$('dist').innerText=d.distance.toFixed(1);
$('binstatus').innerText=s;$('binstatus').style.color=color;
$('ringArc').style.stroke=color;$('ringArc').style.strokeDashoffset=578-(578*d.fill/100);
$('binfill').style.height=d.fill+'%';$('binfill').style.background=color;
$('ml').innerText=d.ml_prediction===null?'Model offline':(d.ml_prediction===1?'FULL':'Not full');
$('ml').style.color=d.ml_prediction===1?'#f4574c':'#2fbf71';
let prob=d.ml_probability===null?0:d.ml_probability*100;
$('mlp').innerText=d.ml_probability===null?'ML probability unavailable.':'ML full probability: '+prob.toFixed(1)+'%';
$('probBar').style.width=prob+'%';$('probBar').style.background=d.ml_prediction===1?'#f4574c':'#2fbf71';
$('alert').className='alert '+cls;$('alertIcon').innerText=icon;$('alertText').innerText=msg;
$('upd').innerText=new Date(d.updated_at*1000).toLocaleTimeString();draw(d.history);
if(d.alert&&!wasFull){if(navigator.vibrate)navigator.vibrate([200,100,200]);
if(window.Notification&&Notification.permission==='granted')new Notification('Smart Bin FULL',{body:'Fill level '+d.fill.toFixed(1)+'% — collect now.'});}
wasFull=!!d.alert;
}catch(e){$('alert').className='alert warn';$('alertText').innerText='Unable to get data from server.'}}
$('notifyBtn').onclick=async()=>{if(!window.Notification)return alert('Browser alerts are not supported here.');
let p=await Notification.requestPermission();$('notifyBtn').innerText=p==='granted'?'Browser alerts enabled ✓':'Alerts not enabled';};
tick();setInterval(tick,1000);</script></body></html>"""


@app.get("/", response_class=HTMLResponse)
def home():
    return DASHBOARD
