
import json
import logging
import math
import os
import ssl

import django
import paho.mqtt.client as mqtt


DEFAULT_TOPIC = "agrotech/rover/+/telemetria"
CLIENT_ID = "rover-agrotech-django-worker"

FLOAT_FIELDS = (
    "umidade_solo",
    "umidade_ar",
    "temperatura_ar",
    "qualidade_ar",
    "bateria",
)
DECIMAL_FIELDS = ("latitude", "longitude")
INTEGER_FIELDS = ("sinal_lora_rssi", "leitura_chuva")
TELEMETRY_FIELDS = (
    "umidade_solo",
    "umidade_ar",
    "temperatura_ar",
    "qualidade_ar",
    "latitude",
    "longitude",
    "sinal_lora_rssi",
    "bateria",
    "estado_solo",
    "chuva",
    "leitura_chuva",
)

logger = logging.getLogger(__name__)


class PayloadValidationError(ValueError):
    pass


class RoverNotFoundError(ValueError):
    pass


def mqtt_config(environ=None):
    environ = os.environ if environ is None else environ
    host = environ.get(
        "MQTT_BROKER_HOST", "jaragua.lmq.cloudamqp.com"
    ).strip()
    port = int(environ.get("MQTT_BROKER_PORT", "8883"))
    topic = environ.get("MQTT_TOPIC", DEFAULT_TOPIC).strip()

    if not host:
        raise ValueError("MQTT_BROKER_HOST nao pode ser vazio.")

    if not 1 <= port <= 65535:
        raise ValueError("Porta MQTT invalida.")

    if not topic:
        raise ValueError("MQTT_TOPIC nao pode ser vazio.")

    return host, port, topic


def validate_payload(payload):
    if isinstance(payload, bytes):
        try:
            payload = payload.decode("utf-8")
        except UnicodeDecodeError as error:
            raise PayloadValidationError(
                "A mensagem deve usar UTF-8."
            ) from error

    try:
        data = json.loads(payload)
    except (ValueError, TypeError) as error:
        raise PayloadValidationError(
            "A mensagem nao contem JSON valido."
        ) from error

    if not isinstance(data, dict):
        raise PayloadValidationError(
            "O JSON deve ser um objeto."
        )

    # Aceita os nomes usados pelo ESP32 e pelo modelo Django.
    allowed_fields = {
        "id_rover",
        "rover_id",
        *TELEMETRY_FIELDS,
        "umidade",
        "estado_solo",
        "chuva",
        "leitura_chuva",
    }

    unknown_fields = set(data) - allowed_fields
    if unknown_fields:
        logger.warning(
            "Campos MQTT desconhecidos ignorados: %s",
            ", ".join(sorted(unknown_fields)),
        )

    rover_id = data.get("id_rover", data.get("rover_id"))

    if not isinstance(rover_id, str) or not rover_id.strip():
        raise PayloadValidationError(
            "O campo rover_id/id_rover e obrigatorio."
        )

    normalized = {"id_rover": rover_id.strip()}

    # Converte a leitura enviada pelo ESP32 para o campo do Django.
    if "umidade_solo" in data:
        normalized["umidade_solo"] = data["umidade_solo"]
    elif "umidade" in data:
        normalized["umidade_solo"] = data["umidade"]
    else:
        normalized["umidade_solo"] = None

    for field in FLOAT_FIELDS:
        if field == "umidade_solo":
            continue
        normalized[field] = data.get(field)

    normalized["bateria"] = data.get("bateria")
    normalized["estado_solo"] = data.get("estado_solo")
    normalized["chuva"] = data.get("chuva")
    normalized["leitura_chuva"] = data.get("leitura_chuva")

    for field in DECIMAL_FIELDS:
        normalized[field] = data.get(field)

    for field in INTEGER_FIELDS:
        normalized[field] = data.get(field)

    for field in FLOAT_FIELDS + DECIMAL_FIELDS:
        value = normalized[field]

        if value is not None:
            try:
                finite = (
                    not isinstance(value, bool)
                    and isinstance(value, (int, float))
                    and math.isfinite(value)
                )
            except (OverflowError, TypeError):
                finite = False

            if not finite:
                raise PayloadValidationError(
                    f"{field} deve ser um numero finito ou null."
                )

    for field in INTEGER_FIELDS:
        value = normalized[field]

        if value is not None and (
            isinstance(value, bool) or not isinstance(value, int)
        ):
            raise PayloadValidationError(
                f"{field} deve ser um inteiro ou null."
            )

    if normalized["bateria"] is not None:
        if not 0 <= normalized["bateria"] <= 100:
            raise PayloadValidationError(
                "bateria deve estar entre 0 e 100."
            )

    if normalized["estado_solo"] is not None and (
        not isinstance(normalized["estado_solo"], str)
        or not normalized["estado_solo"].strip()
    ):
        raise PayloadValidationError(
            "estado_solo deve ser uma string ou null."
        )

    if normalized["chuva"] is not None and not isinstance(
        normalized["chuva"], bool
    ):
        raise PayloadValidationError(
            "chuva deve ser booleano ou null."
        )

    if normalized["estado_solo"] is not None:
        normalized["estado_solo"] = normalized["estado_solo"].strip()

    return normalized


def process_payload(payload):
    data = validate_payload(payload)

    from django.db import transaction
    from api_rover.models import Rover
    from api_rover.api.serializers import TelemetriaSerializer

    try:
        with transaction.atomic():
            rover = Rover.objects.get(id_rover=data["id_rover"])

            serializer = TelemetriaSerializer(
                data={
                    "rover": rover.pk,
                    **{
                        field: data[field]
                        for field in TELEMETRY_FIELDS
                    },
                }
            )

            if not serializer.is_valid():
                raise PayloadValidationError(
                    f"Dados rejeitados pelo Django: {serializer.errors}"
                )

            telemetry = serializer.save()
            if data["bateria"] is not None:
                rover.bateria = data["bateria"]
            update_fields = ["ultima_conexao"]
            if data["bateria"] is not None:
                update_fields.append("bateria")
            rover.save(update_fields=update_fields)

    except Rover.DoesNotExist as error:
        raise RoverNotFoundError(
            f"O Rover '{data['id_rover']}' nao existe no banco."
        ) from error

    return telemetry


def on_connect(client, userdata, flags, reason_code, properties):
    _, _, topic = mqtt_config()

    if reason_code == 0:
        logger.info("Conectado ao broker MQTT.")
        logger.info("Assinando topico: %s", topic)

        result, message_id = client.subscribe(topic, qos=0)

        if result != mqtt.MQTT_ERR_SUCCESS:
            logger.error(
                "Falha ao assinar o topico. Codigo: %s", result
            )
    else:
        logger.error(
            "Conexao MQTT recusada: %s", reason_code
        )


def on_message(client, userdata, message):
    try:
        telemetry = process_payload(message.payload)

    except PayloadValidationError as error:
        logger.warning("Mensagem rejeitada: %s", error)

    except RoverNotFoundError as error:
        logger.warning("Rover nao cadastrado: %s", error)

    except Exception:
        logger.exception(
            "Erro inesperado ao salvar telemetria."
        )

    else:
        logger.info(
            "Telemetria %s salva para %s.",
            telemetry.pk,
            telemetry.rover_id,
        )


def on_disconnect(
    client, userdata, disconnect_flags, reason_code, properties
):
    logger.warning(
        "Cliente MQTT desconectado: %s", reason_code
    )


def main():
    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE", "setup.settings"
    )
    django.setup()

    host, port, topic = mqtt_config()
    username = os.getenv("MQTT_USERNAME", "")
    password = os.getenv("MQTT_PASSWORD", "")

    if not username or not password:
        raise ValueError(
            "Configure MQTT_USERNAME e MQTT_PASSWORD."
        )

    logger.info(
        "Iniciando worker: %s:%s, topico %s",
        host, port, topic
    )

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=CLIENT_ID,
        protocol=mqtt.MQTTv311,
    )

    client.username_pw_set(username, password)

    if port == 8883:
        client.tls_set(
            cert_reqs=ssl.CERT_REQUIRED,
            tls_version=ssl.PROTOCOL_TLS_CLIENT,
        )

    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect
    client.reconnect_delay_set(min_delay=2, max_delay=10)

    client.connect(host, port, keepalive=60)
    client.loop_forever()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    try:
        main()
    except KeyboardInterrupt:
        logger.info("Worker MQTT encerrado.")
    except Exception:
        logger.exception("Nao foi possivel iniciar o worker MQTT.")
