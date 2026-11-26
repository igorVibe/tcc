import os

from django.core.exceptions import ImproperlyConfigured

from .settings import *


def _required_environment(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(
            f"Defina {name} explicitamente para o ambiente de integração."
        )
    return value


def _require_loopback(name):
    value = _required_environment(name)
    if value.lower() not in {"localhost", "127.0.0.1", "::1"}:
        raise ImproperlyConfigured(f"{name} deve apontar exclusivamente para loopback.")
    return value


integration_database_name = _required_environment("ROVER_INTEGRATION_DB_NAME")
if integration_database_name.casefold() == "tcc":
    raise ImproperlyConfigured(
        "ROVER_INTEGRATION_DB_NAME não pode ser o banco principal TCC."
    )

configured_database_name = _required_environment("DB_NAME")
if configured_database_name != integration_database_name:
    raise ImproperlyConfigured(
        "DB_NAME deve corresponder exatamente a ROVER_INTEGRATION_DB_NAME."
    )

_require_loopback("DB_HOST")
_required_environment("DB_USER")
_required_environment("DB_PASSWORD")
database_port = _required_environment("DB_PORT")
if not database_port.isdecimal() or not 1 <= int(database_port) <= 65535:
    raise ImproperlyConfigured("DB_PORT deve ser uma porta TCP válida.")

_require_loopback("MQTT_BROKER_HOST")
mqtt_port = _required_environment("MQTT_BROKER_PORT")
if not mqtt_port.isdecimal() or not 1 <= int(mqtt_port) <= 65535:
    raise ImproperlyConfigured("MQTT_BROKER_PORT deve ser uma porta TCP válida.")

mqtt_topic = _required_environment("MQTT_TOPIC")
if not mqtt_topic.startswith("rover/test/"):
    raise ImproperlyConfigured(
        "MQTT_TOPIC deve usar o prefixo isolado rover/test/."
    )

if os.environ.get("MQTT_ALLOW_REMOTE_BROKER", "").lower() in {
    "1",
    "true",
    "yes",
}:
    raise ImproperlyConfigured(
        "MQTT_ALLOW_REMOTE_BROKER não pode habilitar brokers remotos."
    )
