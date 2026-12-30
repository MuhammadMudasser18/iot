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


DASHBOARD = """<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>IoT Smart Bin Dashboard</title><style>
*{box-sizing:border-box;font-family:Arial}body{margin:0;padding:20px;background:#101827;color:#fff}
.wrap{max-width:950px;margin:auto}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:16px;margin-top:20px}
.card{background:#1e293b;padding:22px;border-radius:15px;border:1px solid #334155}
.h{color:#94a3b8;font-size:14px}.v{font-size:38px;font-weight:bold;margin:14px 0}.u{font-size:16px;color:#94a3b8}
.bar{height:14px;background:#334155;border-radius:20px;overflow:hidden}#p{height:100%;width:0;background:#10b981;transition:.4s}
.alert{margin-top:18px;padding:16px;border-radius:12px;background:#1e293b}
@media(max-width:550px){.grid{grid-template-columns:1fr}}</style></head><body><div class="wrap">
<h1>Smart Bin Monitoring</h1><p style="color:#94a3b8">IoT semester project - bin fill level sensing with ML prediction</p>
<div class="grid">
<div class="card"><div class="h">GARBAGE FILL LEVEL</div><div class="v"><span id="fill">--</span><span class="u"> %</span></div><div class="bar"><div id="p"></div></div></div>
<div class="card"><div class="h">SENSOR DISTANCE</div><div class="v"><span id="dist">--</span><span class="u"> cm</span></div></div>
<div class="card"><div class="h">BIN STATUS</div><div class="v" id="binstatus" style="font-size:26px">Waiting</div></div>
<div class="card"><div class="h">ML PREDICTION</div><div class="v" id="ml" style="font-size:26px">--</div><div class="u" id="mlp"></div></div>
</div><div class="alert" id="alert">Waiting for Arduino sensor readings...</div>
<div class="card" style="margin-top:16px"><div class="h">LAST UPDATE</div><div id="upd">Waiting for data</div></div>
</div><script>
async function tick(){try{const d=await (await fetch('/data')).json();
if(!d.received){document.getElementById('alert').innerText='Waiting for Arduino sensor data...';return}
fill.innerText=d.fill.toFixed(1);dist.innerText=d.distance.toFixed(1);p.style.width=d.fill+'%';
let s='Normal',c='#34d399';if(d.fill>=80){s='FULL';c='#f87171'}else if(d.fill>=60){s='Nearly Full';c='#fbbf24'}else if(d.fill<=20){s='Empty'}
document.getElementById("binstatus").innerText=s;document.getElementById("binstatus").style.color=c;p.style.background=c;
document.getElementById("ml").innerText=d.ml_prediction===null?'Model not loaded':(d.ml_prediction===1?'FULL - collect now':'Not full');
document.getElementById("ml").style.color=d.ml_prediction===1?'#f87171':'#34d399';
document.getElementById("mlp").innerText=d.ml_probability===null?'':'ML full probability: '+(d.ml_probability*100).toFixed(1)+'%';
document.getElementById("alert").innerText=d.alert?'WARNING: Bin has reached 80%!':'Bin is operating normally.';
document.getElementById("upd").innerText=new Date(d.updated_at*1000).toLocaleTimeString();
}catch(e){document.getElementById("alert").innerText='Unable to get data from server.'}}
tick();setInterval(tick,1000);</script></body></html>"""


@app.get("/", response_class=HTMLResponse)
def home():
    return DASHBOARD
