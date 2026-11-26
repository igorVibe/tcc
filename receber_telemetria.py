
import json
import os
import ssl

import paho.mqtt.client as mqtt


MQTT_HOST = os.getenv(
    "MQTT_BROKER_HOST", "jaragua.lmq.cloudamqp.com"
)
MQTT_PORT = int(os.getenv("MQTT_BROKER_PORT", "8883"))
MQTT_USER = os.getenv("MQTT_USERNAME", "")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")

ROVER_ID = "ROVER-01"

TOPICO_TELEMETRIA = (
    f"agrotech/rover/{ROVER_ID}/telemetria"
)
TOPICO_STATUS = (
    f"agrotech/rover/{ROVER_ID}/status"
)


def ao_conectar(
    client, userdata, flags, reason_code, properties
):
    if reason_code == 0:
        print("Conectado ao broker MQTT!")

        client.subscribe(TOPICO_TELEMETRIA)
        client.subscribe(TOPICO_STATUS)

        print(f"Escutando: {TOPICO_TELEMETRIA}")
        print(f"Escutando: {TOPICO_STATUS}")
    else:
        print(f"Falha na conexao MQTT: {reason_code}")


def ao_receber_mensagem(client, userdata, mensagem):
    conteudo = mensagem.payload.decode(
        "utf-8", errors="replace"
    )

    print("\n================================")
    print(f"Topico: {mensagem.topic}")

    if mensagem.topic == TOPICO_STATUS:
        print(f"Status do Rover: {conteudo}")
        return

    try:
        dados = json.loads(conteudo)
    except json.JSONDecodeError:
        print("Mensagem recebida nao e um JSON valido.")
        print(conteudo)
        return

    print("--- TELEMETRIA DO ROVER ---")
    print(f"Rover: {dados.get('rover_id', dados.get('id_rover'))}")
    print(f"Umidade: {dados.get('umidade', dados.get('umidade_solo'))}")
    print(f"Estado do solo: {dados.get('estado_solo', 'Nao informado')}")
    print(f"Chuva: {dados.get('chuva', 'Nao informado')}")
    print(f"Leitura da chuva: {dados.get('leitura_chuva', 'Nao informada')}")
    print(f"Temperatura do ar: {dados.get('temperatura_ar', 'Nao informada')}")
    print(f"Bateria: {dados.get('bateria', 'Nao informada')}")


def main():
    if not MQTT_USER or not MQTT_PASSWORD:
        raise ValueError(
            "Configure MQTT_USERNAME e MQTT_PASSWORD no terminal."
        )

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="rover-agrotech-monitor",
        protocol=mqtt.MQTTv311,
    )

    client.username_pw_set(MQTT_USER, MQTT_PASSWORD)

    if MQTT_PORT == 8883:
        client.tls_set(
            cert_reqs=ssl.CERT_REQUIRED,
            tls_version=ssl.PROTOCOL_TLS_CLIENT,
        )

    client.on_connect = ao_conectar
    client.on_message = ao_receber_mensagem

    print(f"Conectando a {MQTT_HOST}:{MQTT_PORT}...")

    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)

    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("\nMonitor encerrado.")
    finally:
        client.disconnect()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        print(f"Erro MQTT: {error}")
