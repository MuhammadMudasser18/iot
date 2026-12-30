# IoT Smart Bin Server

Separate IoT semester project (not SMRS FYP).

- `app.py` — Oracle dashboard + ML prediction API (port 3200)
- `bridge_oracle.py` — run on local PC connected to Arduino
- Model: `../models/smart_bin_best_model.pkl` (joblib, scikit-learn 1.6.1)
- Live: https://iot-smart-bin.duckdns.org

## Update workflow
1. Push changes to GitHub `main`.
2. Server (PuTTY): `cd ~/iot-smart-bin && git pull && cd server && set -a && source .env && pm2 restart iot-bin --update-env`
3. Local Arduino PC (CMD): `git pull`, then run `python server\bridge_oracle.py` with `ARDUINO_PORT`, `IOT_SERVER_URL`, `IOT_API_KEY` set. Never commit `.env` or API key.
