"""Laptop bridge: Arduino Uno serial -> Oracle IoT dashboard (latest reading only)."""
import os, time
import requests, serial
PORT=os.environ.get("ARDUINO_PORT","COM9")
URL=os.environ.get("IOT_SERVER_URL","https://iot-smart-bin.duckdns.org/update")
KEY=os.environ.get("IOT_API_KEY","")
def parse(line):
    if "Distance:" not in line or "Fill Level:" not in line: return None
    try:
        return (float(line.split("|")[0].split(":")[1].replace("cm","").strip()),
                float(line.split("|")[1].split(":")[1].replace("%","").strip()))
    except Exception: return None
def main():
    print("IoT SMART BIN BRIDGE ->",URL)
    arduino=serial.Serial(PORT,9600,timeout=2); time.sleep(2)
    print("Arduino connected on",PORT)
    s=requests.Session()
    while True:
        latest=parse(arduino.readline().decode("utf-8","ignore").strip())
        # Drop old queued readings: keep only newest in serial buffer
        while arduino.in_waiting:
            v=parse(arduino.readline().decode("utf-8","ignore").strip())
            if v: latest=v
        if not latest: continue
        distance,fill=latest
        try:
            r=s.post(URL,json={"distance":distance,"fill":fill},headers={"X-API-Key":KEY},timeout=5)
            print(distance,"cm |",fill,"% ->",r.status_code,r.text[:160],flush=True)
        except Exception as exc: print("Error:",exc,flush=True)
if __name__=="__main__": main()
