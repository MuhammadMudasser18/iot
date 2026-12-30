# IoT Smart Bin Monitoring

IoT semester project for smart-bin fill-level sensing with machine-learning prediction and a live web dashboard. This project is separate from the SMRS Final Year Project.

**Live dashboard:** https://iot-smart-bin.duckdns.org

## How it works

```text
Arduino Uno + ultrasonic sensor
        | USB serial (COM port)
        v
Local PC bridge (server/bridge_oracle.py)
        | HTTPS + API key
        v
Oracle server dashboard + ML API (server/app.py)
        |
        v
Live web dashboard
```

1. The ultrasonic sensor measures distance inside a 50 cm bin.
2. Arduino calculates fill level percentage and turns the buzzer on at 80% or above.
3. The local bridge sends only the latest reading to the Oracle server.
4. The server runs the trained Random Forest model and updates the dashboard.
5. ML prediction `1` means the bin is full / needs collection; `0` means not full.

## Project structure

```text
data/       Training dataset (smart_bin_dataset.csv)
distance/   Arduino Uno ultrasonic + buzzer sketch
models/     Trained model (smart_bin_best_model.pkl)
server/     Oracle dashboard, ML API and local Arduino bridge
webpage/    NodeMCU ESP8266 local dashboard sketch
```

## Hardware

- Arduino Uno
- HC-SR04 ultrasonic sensor (Trig pin 9, Echo pin 10)
- Buzzer (pin 6)
- Optional NodeMCU ESP8266 for the local dashboard
- Bin height used in the sketch: 50 cm
- Full alert level: 80%

## Machine-learning model

- Model file: `models/smart_bin_best_model.pkl`
- Format: joblib
- Algorithm: Random Forest pipeline
- Inputs: `fill_level_pct`, `distance_cm`
- Output: `0` = not full, `1` = full
- Server packages are pinned in `server/requirements.txt` because the model was trained with scikit-learn 1.6.1.

## Run the local Arduino bridge

On the PC connected to Arduino:

```cmd
git clone https://github.com/thisishammaddev/IoT-Smart-Bin-Monitoring.git
cd IoT-Smart-Bin-Monitoring
pip install pyserial requests
set ARDUINO_PORT=COM9
set IOT_SERVER_URL=https://iot-smart-bin.duckdns.org/update
set IOT_API_KEY=PASTE_KEY_HERE
python server\bridge_oracle.py
```

Change `COM9` to the Arduino port shown in Arduino IDE. Close Arduino Serial Monitor before starting the bridge.

## Update workflow

All changes go to GitHub first. No zip or manual file-copy updates.

1. Push changes to GitHub `main`.
2. Oracle server: `git pull`, then restart the `iot-bin` PM2 process.
3. Local Arduino PC: `git pull`, then restart `server\bridge_oracle.py`.

Never commit `.env`, API keys, passwords or private keys.
