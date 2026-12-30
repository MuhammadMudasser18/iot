

#include <ESP8266WiFi.h>
#include <ESP8266WebServer.h>

const char* ssid = "Harry";
const char* password = "0987654321";

ESP8266WebServer server(80);

float distance = 0;
float fillLevel = 0;
bool dataReceived = false;
unsigned long lastUpdate = 0;

const char webpage[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Smart Bin Dashboard</title>

<style>
* { box-sizing:border-box; font-family:Arial; }
body { margin:0; padding:20px; background:#101827; color:white; }
.container { max-width:950px; margin:auto; }
header { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; }
h1 { font-size:26px; }
.subtitle { color:#94a3b8; }
.badge { background:#064e3b; color:#6ee7b7; padding:9px 13px; border-radius:20px; }
.grid { display:grid; grid-template-columns:repeat(2,1fr); gap:16px; margin-top:25px; }
.card { background:#1e293b; padding:23px; border-radius:15px; border:1px solid #334155; }
.heading { color:#94a3b8; font-size:14px; }
.value { font-size:38px; font-weight:bold; margin:15px 0; }
.unit { font-size:17px; color:#94a3b8; }
.bar { height:14px; background:#334155; border-radius:20px; overflow:hidden; }
#progress { height:100%; width:0%; background:#10b981; transition:.4s; }
.status { font-size:23px; margin-top:15px; font-weight:bold; }
.alert { margin-top:20px; padding:16px; background:#1e293b; border-radius:12px; }
footer { text-align:center; color:#64748b; margin-top:30px; font-size:12px; }
@media(max-width:550px) { .grid { grid-template-columns:1fr; } }
</style>
</head>

<body>
<div class="container">

<header>
<div>
<h1>Smart Bin Monitoring</h1>
<p class="subtitle">IoT Waste Management System</p>
</div>
<div class="badge">● NODEMCU ONLINE</div>
</header>

<div class="grid">

<div class="card">
<p class="heading">GARBAGE FILL LEVEL</p>
<div class="value"><span id="fill">--</span><span class="unit"> %</span></div>
<div class="bar"><div id="progress"></div></div>
</div>

<div class="card">
<p class="heading">SENSOR DISTANCE</p>
<div class="value"><span id="distance">--</span><span class="unit"> cm</span></div>
</div>

<div class="card">
<p class="heading">BIN STATUS</p>
<div class="status" id="binStatus">Waiting</div>
</div>

<div class="card">
<p class="heading">BUZZER STATUS</p>
<div class="status" id="buzzer">--</div>
</div>

</div>

<div class="alert" id="alert">
Waiting for actual Arduino sensor readings...
</div>

<div class="card" style="margin-top:20px">
<p class="heading">LAST SENSOR UPDATE</p>
<div id="lastUpdate">Waiting for data</div>
</div>

<footer>Smart Bin Monitoring System | Actual Sensor Data</footer>
</div>

<script>
async function updateDashboard() {
  try {
    const response = await fetch('/data');
    const data = await response.json();

    if (!data.received) {
      document.getElementById('alert').innerText =
        'Waiting for Arduino sensor data...';
      return;
    }

    const fill = Number(data.fill);
    const distance = Number(data.distance);

    document.getElementById('fill').innerText = fill.toFixed(2);
    document.getElementById('distance').innerText = distance.toFixed(2);
    document.getElementById('progress').style.width = fill + '%';

    let status = 'Normal';
    let color = '#34d399';

    if (fill >= 80) {
      status = 'FULL';
      color = '#f87171';
    } else if (fill >= 60) {
      status = 'Nearly Full';
      color = '#fbbf24';
    } else if (fill <= 20) {
      status = 'Empty';
    }

    document.getElementById('binStatus').innerText = status;
    document.getElementById('binStatus').style.color = color;
    document.getElementById('progress').style.background = color;

    const buzzer = fill >= 80;

    document.getElementById('buzzer').innerText =
      buzzer ? 'ON' : 'OFF';

    document.getElementById('buzzer').style.color =
      buzzer ? '#f87171' : '#34d399';

    document.getElementById('alert').innerText =
      buzzer ? 'WARNING: Bin has reached 80%!' :
      'Bin is operating normally.';

    document.getElementById('lastUpdate').innerText =
      new Date().toLocaleTimeString();

  } catch(error) {
    document.getElementById('alert').innerText =
      'Unable to get data from NodeMCU.';
  }
}

updateDashboard();
setInterval(updateDashboard, 1000);
</script>
</body>
</html>
)rawliteral";

void handleRoot()
{
  server.send_P(200, "text/html", webpage);
}

void handleData()
{
  String json = "{";
  json += "\"received\":";
  json += (dataReceived && millis() - lastUpdate < 10000) ? "true" : "false";
  json += ",\"distance\":";
  json += String(distance, 2);
  json += ",\"fill\":";
  json += String(fillLevel, 2);
  json += "}";

  server.send(200, "application/json", json);
}

void handleUpdate()
{
  String body = server.arg("plain");

  int comma = body.indexOf(',');

  if (comma > 0)
  {
    distance = body.substring(0, comma).toFloat();
    fillLevel = body.substring(comma + 1).toFloat();

    fillLevel = constrain(fillLevel, 0, 100);

    dataReceived = true;
    lastUpdate = millis();

    Serial.println("New Arduino reading received:");
    Serial.println(body);

    server.send(200, "text/plain", "Reading received");
  }
  else
  {
    server.send(400, "text/plain", "Invalid data format");
  }
}

void setup()
{
  Serial.begin(115200);

  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);

  Serial.print("Connecting to WiFi");

  while (WiFi.status() != WL_CONNECTED)
  {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("WiFi Connected!");
  Serial.print("IP Address: ");
  Serial.println(WiFi.localIP());

  server.on("/", handleRoot);
  server.on("/data", HTTP_GET, handleData);
  server.on("/update", HTTP_POST, handleUpdate);

  server.begin();

  Serial.println("Smart Bin Receiver Started!");
}

void loop()
{
  server.handleClient();
}
