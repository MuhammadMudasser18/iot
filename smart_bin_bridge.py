
import serial
import requests
import time

# Arduino Uno COM port
ARDUINO_PORT = "COM9"

# Arduino serial baud rate
BAUD_RATE = 9600

# NodeMCU IP address
NODEMCU_URL = "http://10.96.38.73/update"


def main():

    print("SMART BIN DATA BRIDGE")
    print("---------------------")

    try:
        arduino = serial.Serial(
            ARDUINO_PORT,
            BAUD_RATE,
            timeout=2
        )

        time.sleep(2)

        print("Arduino connected on", ARDUINO_PORT)
        print("Waiting for sensor readings...\n")

        while True:

            line = arduino.readline().decode(
                "utf-8",
                errors="ignore"
            ).strip()

            if not line:
                continue

            print("Arduino:", line)

            if "Distance:" not in line or "Fill Level:" not in line:
                continue

            try:
                distance_part = line.split("|")[0]
                fill_part = line.split("|")[1]

                distance = float(
                    distance_part.split(":")[1]
                    .replace("cm", "")
                    .strip()
                )

                fill = float(
                    fill_part.split(":")[1]
                    .replace("%", "")
                    .strip()
                )

                data = f"{distance},{fill}"

                response = requests.post(
                    NODEMCU_URL,
                    data=data,
                    timeout=3
                )

                print("Sent to NodeMCU:", data)
                print("Server response:", response.text)
                print("---------------------")

            except (ValueError, IndexError) as error:
                print("Reading format error:", error)

            except requests.RequestException as error:
                print("NodeMCU connection error:", error)

    except serial.SerialException as error:
        print("Arduino serial error:", error)

    except KeyboardInterrupt:
        print("\nBridge stopped.")

    finally:
        if 'arduino' in locals() and arduino.is_open:
            arduino.close()


if __name__ == "__main__":
    main()
