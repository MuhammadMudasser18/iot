
const int trigPin = 9;
const int echoPin = 10;
const int buzzerPin = 6;

const float binHeight = 50.0;
const float alertLevel = 80.0;

long duration;
float distance;
float fillPercentage;

void setup()
{
  Serial.begin(9600);

  pinMode(trigPin, OUTPUT);
  pinMode(echoPin, INPUT);
  pinMode(buzzerPin, OUTPUT);
}

void loop()
{
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);

  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);

  duration = pulseIn(echoPin, HIGH, 30000);

  if (duration == 0)
  {
    Serial.println("No reading");
    digitalWrite(buzzerPin, LOW);
  }
  else
  {
    distance = duration * 0.0343 / 2;

    fillPercentage =
      ((binHeight - distance) / binHeight) * 100;

    fillPercentage = constrain(fillPercentage, 0, 100);

    Serial.print("Distance: ");
    Serial.print(distance);
    Serial.print(" cm | Fill Level: ");
    Serial.print(fillPercentage);
    Serial.println("%");

    if (fillPercentage >= alertLevel)
    {
      digitalWrite(buzzerPin, HIGH);
    }
    else
    {
      digitalWrite(buzzerPin, LOW);
    }
  }

  delay(1000);
}
