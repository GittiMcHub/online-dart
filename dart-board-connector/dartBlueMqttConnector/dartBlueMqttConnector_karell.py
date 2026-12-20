# Version v0.1.0
# MQTT Connector fuer die Karell Dartscheibe (Gegenstueck zu dartBlueMqttConnector_Smartness.py)

import paho.mqtt.client as mqtt
import asyncio
from bleak import BleakClient
import time
import threading
import argparse

MQTT_CONFIG_FILE = "./config/mqttbroker.conf"
DARTBOARD_CONFIG_FILE = "./config/dartboard.conf"
TOPIC_DARTBOARD = "dartboard/"
# Notify-Characteristic der Karell Scheibe
DEFAULT_DARTBOARD_UUID = "0000fff1-0000-1000-8000-00805f9b34fb"

# Karell Paket (10 Byte, Characteristic 0000fff1-...):
#   Byte 0-3: Wurfzaehler (uint32 little-endian), aendert sich bei jedem Wurf
#   Byte 4:   05 (Laenge der Nutzdaten)
#   Byte 5-8: Nutzdaten -> Schluessel in hex_mapping
#   Byte 9:   Pruefsumme = (Byte 5 + 6 + 7 + 8) & 0xFF
# Matrix eingelernt mit karell_felder_lernen.py
hex_mapping = {
    # Felder Aussen
    "000c0100": "101",  # Felder Aussen 1
    "000c0200": "102",  # Felder Aussen 2
    "000c0300": "103",  # Felder Aussen 3
    "000c0400": "104",  # Felder Aussen 4
    "000c0500": "105",  # Felder Aussen 5
    "000c0600": "106",  # Felder Aussen 6
    "000c0700": "107",  # Felder Aussen 7
    "000c0800": "108",  # Felder Aussen 8
    "000c0900": "109",  # Felder Aussen 9
    "000c0001": "110",  # Felder Aussen 10
    "000c0101": "111",  # Felder Aussen 11
    "000c0201": "112",  # Felder Aussen 12
    "000c0301": "113",  # Felder Aussen 13
    "000c0401": "114",  # Felder Aussen 14
    "000c0501": "115",  # Felder Aussen 15
    "000c0601": "116",  # Felder Aussen 16
    "000c0701": "117",  # Felder Aussen 17
    "000c0801": "118",  # Felder Aussen 18
    "000c0901": "119",  # Felder Aussen 19
    "000c0002": "120",  # Felder Aussen 20
    # Felder innen
    "000a0100": "101",  # Felder innen 1
    "000a0200": "102",  # Felder innen 2
    "000a0300": "103",  # Felder innen 3
    "000a0400": "104",  # Felder innen 4
    "000a0500": "105",  # Felder innen 5
    "000a0600": "106",  # Felder innen 6
    "000a0700": "107",  # Felder innen 7
    "000a0800": "108",  # Felder innen 8
    "000a0900": "109",  # Felder innen 9
    "000a0001": "110",  # Felder innen 10
    "000a0101": "111",  # Felder innen 11
    "000a0201": "112",  # Felder innen 12
    "000a0301": "113",  # Felder innen 13
    "000a0401": "114",  # Felder innen 14
    "000a0501": "115",  # Felder innen 15
    "000a0601": "116",  # Felder innen 16
    "000a0701": "117",  # Felder innen 17
    "000a0801": "118",  # Felder innen 18
    "000a0901": "119",  # Felder innen 19
    "000a0002": "120",  # Felder innen 20
    # Felder double
    "000d0100": "201",  # Felder double 1
    "000d0200": "202",  # Felder double 2
    "000d0300": "203",  # Felder double 3
    "000d0400": "204",  # Felder double 4
    "000d0500": "205",  # Felder double 5
    "000d0600": "206",  # Felder double 6
    "000d0700": "207",  # Felder double 7
    "000d0800": "208",  # Felder double 8
    "000d0900": "209",  # Felder double 9
    "000d0001": "210",  # Felder double 10
    "000d0101": "211",  # Felder double 11
    "000d0201": "212",  # Felder double 12
    "000d0301": "213",  # Felder double 13
    "000d0401": "214",  # Felder double 14
    "000d0501": "215",  # Felder double 15
    "000d0601": "216",  # Felder double 16
    "000d0701": "217",  # Felder double 17
    "000d0801": "218",  # Felder double 18
    "000d0901": "219",  # Felder double 19
    "000d0002": "220",  # Felder double 20
    # Felder triple
    "000b0100": "301",  # Felder triple 1
    "000b0200": "302",  # Felder triple 2
    "000b0300": "303",  # Felder triple 3
    "000b0400": "304",  # Felder triple 4
    "000b0500": "305",  # Felder triple 5
    "000b0600": "306",  # Felder triple 6
    "000b0700": "307",  # Felder triple 7
    "000b0800": "308",  # Felder triple 8
    "000b0900": "309",  # Felder triple 9
    "000b0001": "310",  # Felder triple 10
    "000b0101": "311",  # Felder triple 11
    "000b0201": "312",  # Felder triple 12
    "000b0301": "313",  # Felder triple 13
    "000b0401": "314",  # Felder triple 14
    "000b0501": "315",  # Felder triple 15
    "000b0601": "316",  # Felder triple 16
    "000b0701": "317",  # Felder triple 17
    "000b0801": "318",  # Felder triple 18
    "000b0901": "319",  # Felder triple 19
    "000b0002": "320",  # Felder triple 20
    # Bull und Knoepfe
    "000c000e": "125",  # Bull
    "000d000f": "225",  # Bullseye
    "000000ff": "999",  # Grosser roter Knopf (Next Player)
    "000000dd": "992",  # Kleiner grauer Knopf (oben und unten senden dasselbe)
}

# Pakete, die bekannt sind, aber keinen Wurf darstellen werden ignoriert.
#   000000ee: kommt beim roten Knopf direkt vor dem eigentlichen Paket 000000ff
ignore_keys = {"000000ee"}

# Karell Scheiben schicken verpasste Treffer teilweise viel spaeter nach (kleinerer Wurfzaehler).
# Solche veralteten Pakete werden verworfen. Ist der Zaehler deutlich kleiner, wird von einem
# Neustart der Scheibe ausgegangen und das Paket normal verarbeitet.
STALE_WINDOW = 100

class DartBlueMqttConnector():
    def __init__(self, mqtt_ip=None, mqtt_port=None, mqtt_user=None, mqtt_pw=None, mqtt_qos=None, dartboard_mac=None, dartboard_uuid=None, dartboard_id=None):
        # Wenn Skript mit Argumenten aufgerufen wurde, dann die Werte aus den Argumenten setzen
        if (mqtt_ip and mqtt_port and mqtt_user and mqtt_pw and mqtt_qos and dartboard_mac and dartboard_id):
            self.MQTT_BROKER_IP = mqtt_ip
            self.MQTT_BROKER_PORT = mqtt_port
            self.USERNAME = mqtt_user
            self.PASSWORT = mqtt_pw
            self.QOS = int(mqtt_qos)
            self.DARTBOARD_MAC = dartboard_mac
            self.DARTBOARD_UUID = dartboard_uuid or DEFAULT_DARTBOARD_UUID
            self.DARTBOARD_ID = dartboard_id
        else:
            self.read_mqtt_config()
            self.read_dartboard_config()
        self.DARTBOARD_UUID = self.DARTBOARD_UUID.strip().lower()
        self.last_counter = None

        self.publishTopic = TOPIC_DARTBOARD + str(self.DARTBOARD_ID)
        if hasattr(mqtt, "CallbackAPIVersion"):  # paho-mqtt 2.x
            self.mqttc = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv311)
        else:  # paho-mqtt 1.x
            self.mqttc = mqtt.Client(protocol=mqtt.MQTTv311)
        self.mqttc.username_pw_set(self.USERNAME, self.PASSWORT)
        self.mqttc.on_connect = self.on_connect

    def on_connect(self, client, userdata, flags, reason_code, properties=None):
        print(f"Connected with result code {reason_code}")

    # Funktion zum Lesen der MQTT-Broker-Informationen aus der Datei
    def read_mqtt_config(self):
        with open(MQTT_CONFIG_FILE, "r") as file:
            lines = file.readlines()
            self.MQTT_BROKER_IP = lines[0].split(":")[1].strip()
            self.MQTT_BROKER_PORT = int(lines[1].split(":")[1].strip())
            self.USERNAME = lines[2].split(":")[1].strip()
            self.PASSWORT = lines[3].split(":")[1].strip()
            self.QOS = int(lines[4].split(":")[1].strip())

    # Funktion zum Lesen der Dartboard-Informationen aus der Datei (gleiches Format wie bei Smartness)
    #   Zeile 1: MAC;EE:34:9F:2F:0D:9A
    #   Zeile 2: UUID;0000fff1-0000-1000-8000-00805f9b34fb
    #   Zeile 3: ID;<dartboard id>
    def read_dartboard_config(self):
        with open(DARTBOARD_CONFIG_FILE, "r") as file:
            lines = file.readlines()
            self.DARTBOARD_MAC = lines[0].split(";")[1].strip()
            self.DARTBOARD_UUID = lines[1].split(";")[1].strip() or DEFAULT_DARTBOARD_UUID
            self.DARTBOARD_ID = lines[2].split(";")[1].strip()

    # Paket pruefen und in den Wert fuer den Server uebersetzen (None = nichts senden)
    def translate(self, data: bytearray):
        if len(data) != 10 or data[4] != 0x05:
            print("Unbekanntes Paketformat, wird ignoriert.")
            return None
        if sum(data[5:9]) & 0xFF != data[9]:
            print("Pruefsumme falsch, Paket wird ignoriert.")
            return None

        counter = int.from_bytes(data[0:4], "little")
        if self.last_counter is not None:
            behind = self.last_counter - counter
            if behind == 0:
                print(f"Wurf {counter} doppelt empfangen, wird ignoriert.")
                return None
            if 0 < behind <= STALE_WINDOW:
                print(f"Wurf {counter} kommt zu spaet (letzter Wurf {self.last_counter}), wird ignoriert.")
                return None
        self.last_counter = counter

        key = data[5:9].hex()
        if key in ignore_keys:
            return None
        value = hex_mapping.get(key)
        if value is None:
            print(f"Unbekanntes Feld {key}, wird ignoriert.")
        return value

    # Nachricht vom Dartboard empfangen, uebersetzen und per MQTT verschicken
    async def handle_notifications(self, sender, data: bytearray):
        print(f"Received data from handle {sender}: {data.hex()}")
        value = self.translate(data)
        if value is None:
            return
        self.mqttc.publish(self.publishTopic, value, qos=self.QOS)
        print("Value: "+ value +" published.")

    async def connect_and_subscribe(self):
        async with BleakClient(self.DARTBOARD_MAC, timeout=20.0) as dartboard:
            print(f"Connected to {self.DARTBOARD_MAC}")
            # Characteristic fuer Handle Value Notifications finden
            notification_char = dartboard.services.get_characteristic(self.DARTBOARD_UUID)
            if notification_char is None:
                raise RuntimeError("Notification characteristic not found.")

            # Handle Value Notifications aktivieren
            await dartboard.start_notify(notification_char, self.handle_notifications)

            print("Listening for Handle Value Notifications. Press Ctrl+C to exit.")
            # Laeuft, bis die Verbindung zur Scheibe abbricht, danach baut reconnect_bt sie neu auf
            while dartboard.is_connected:
                await asyncio.sleep(1)
            print("Verbindung zur Dartscheibe getrennt.")

    def reconnect_mqtt(self):
        while True:
            if not self.mqttc.is_connected():
                print("Reconnecting to MQTT broker...")
                try:
                    self.mqttc.connect(self.MQTT_BROKER_IP, self.MQTT_BROKER_PORT, 60)
                    self.mqttc.loop_forever()
                except Exception as e:
                    print(f"MQTT Verbindung fehlgeschlagen: {e}")
            time.sleep(10)

    def reconnect_bt(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        while True:
            print("Reconnecting to Dartboard...")
            try:
                loop.run_until_complete(self.connect_and_subscribe())
            except Exception as e:
                print(f"Dartboard Verbindung fehlgeschlagen: {e}")
            time.sleep(5)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="MQTT and Karell Dartboard Connector")
    parser.add_argument("--mqttbrokerip", type=str, required=False, help="MQTT broker hostname or IP address")
    parser.add_argument("--mqttbrokerport", type=int, required=False, help="MQTT broker port")
    parser.add_argument("--mqttuser", type=str, required=False, help="MQTT broker username")
    parser.add_argument("--mqttpassword", type=str, required=False, help="MQTT broker password")
    parser.add_argument("--mqttqos", type=str, required=False, help="MQTT broker Quality of Service")

    parser.add_argument("--dartboard_mac", type=str, required=False, help="Dartboard MAC-Adresse")
    # optional, Standard ist 0000fff1-0000-1000-8000-00805f9b34fb
    parser.add_argument("--dartboard_uuid", type=str, required=False, help="Dartboard Bluetooth UUID")
    parser.add_argument("--dartboard_id", type=str, required=False, help="Dartboard id")

    args = parser.parse_args()

    if(args.mqttbrokerip and args.mqttbrokerport and args.mqttuser and args.mqttpassword and args.mqttqos and args.dartboard_mac and args.dartboard_id):
        connector = DartBlueMqttConnector(args.mqttbrokerip, args.mqttbrokerport, args.mqttuser, args.mqttpassword, args.mqttqos, args.dartboard_mac, args.dartboard_uuid, args.dartboard_id)
    else:
        connector = DartBlueMqttConnector()

    # Starten des Reconnect-Mechanismus in einem separaten Thread
    threading.Thread(target=connector.reconnect_mqtt, daemon=True).start()
    threading.Thread(target=connector.reconnect_bt, daemon=True).start()

    while True:
        print("Main Thread läuft noch")
        time.sleep(60)
