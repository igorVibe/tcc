
import json
import os
import ssl
import threading

import paho.mqtt.client as mqtt


MQTT_HOST = os.getenv(
    "MQTT_BROKER_HOST", "jaragua.lmq.cloudamqp.com"
)
MQTT_PORT = int(os.getenv("MQTT_BROKER_PORT", "8883"))
MQTT_USER = os.getenv("MQTT_USERNAME", "")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")

ROVER_ID = "ROVER-01"
TOPIC = f"agrotech/rover/{ROVER_ID}/telemetria"

telemetria = {
    "rover_id": ROVER_ID,
    "umidade": 1200,
    "estado_solo": "SOLO IDEAL",
    "chuva": False,
    "leitura_chuva": 3200,
    "bateria": 82.5,
}


def publicar_teste():
    if not MQTT_USER or not MQTT_PASSWORD:
        raise ValueError(
            "Configure MQTT_USERNAME e MQTT_PASSWORD."
        )

    conectado = threading.Event()
    erro_conexao = []

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="rover-agrotech-test-publisher",
        protocol=mqtt.MQTTv311,
    )

    client.username_pw_set(MQTT_USER, MQTT_PASSWORD)

    if MQTT_PORT == 8883:
        client.tls_set(
            cert_reqs=ssl.CERT_REQUIRED,
            tls_version=ssl.PROTOCOL_TLS_CLIENT,
        )

    def ao_conectar(
        client, userdata, flags, reason_code, properties
    ):
        if reason_code == 0:
            conectado.set()
        else:
            erro_conexao.append(str(reason_code))
            conectado.set()

    client.on_connect = ao_conectar

    loop_iniciado = False

    try:
        print(f"Conectando a {MQTT_HOST}:{MQTT_PORT}...")
        client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)

        client.loop_start()
        loop_iniciado = True

        if not conectado.wait(timeout=15):
            raise TimeoutError(
                "Tempo esgotado aguardando conexao MQTT."
            )

        if erro_conexao:
            raise ConnectionError(
                f"Broker recusou a conexao: {erro_conexao[0]}"
            )

        mensagem = json.dumps(telemetria)

        resultado = client.publish(
            TOPIC,
            mensagem,
            qos=1,
        )

        if resultado.rc != mqtt.MQTT_ERR_SUCCESS:
            raise ConnectionError(
                f"Falha ao publicar: codigo {resultado.rc}"
            )

        resultado.wait_for_publish(timeout=10)

        if not resultado.is_published():
            raise TimeoutError(
                "A publicacao nao foi confirmada."
            )

        print("Mensagem de teste publicada!")
        print(f"Topico: {TOPIC}")
        print(f"Payload: {mensagem}")

    finally:
        if loop_iniciado:
            client.disconnect()
            client.loop_stop()
        elif client.is_connected():
            client.disconnect()


if __name__ == "__main__":
    try:
        publicar_teste()
    except (ValueError, OSError, ConnectionError, TimeoutError) as error:
        print(f"Erro no teste MQTT: {error}")
