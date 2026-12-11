import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from api_rover.models import Rover, Telemetria
from mqtt_worker import (
    PayloadValidationError,
    RoverNotFoundError,
    process_payload,
    validate_payload,
)
from mqtt_worker import mqtt_config


class MqttWorkerTests(APITestCase):
    def setUp(self):
        self.team = Group.objects.create(name="Equipe MQTT teste")
        self.rover = Rover.objects.create(
            id_rover="ROVER-TESTE",
            nome="Rover fictício",
            equipe=self.team,
        )

    def test_valid_json_bytes_are_validated_without_broker_connection(self):
        payload = json.dumps(
            {
                "id_rover": self.rover.id_rover,
                "umidade_solo": 62.5,
                "umidade_ar": 70.2,
                "temperatura_ar": 28.4,
                "qualidade_ar": 85,
                "latitude": -21.2088,
                "longitude": -50.4328,
                "sinal_lora_rssi": -72,
            }
        ).encode("utf-8")

        validated = validate_payload(payload)

        self.assertEqual(validated["id_rover"], self.rover.id_rover)
        self.assertEqual(validated["temperatura_ar"], 28.4)
        self.assertEqual(Telemetria.objects.count(), 0)

    def test_valid_payload_is_persisted_and_updates_last_connection(self):
        previous_connection = self.rover.ultima_conexao
        telemetry = process_payload(
            json.dumps(
                {
                    "id_rover": self.rover.id_rover,
                    "umidade_solo": 62.5,
                    "umidade_ar": 70.2,
                    "temperatura_ar": 28.4,
                    "qualidade_ar": 85,
                    "latitude": -21.2088,
                    "longitude": -50.4328,
                    "sinal_lora_rssi": -72,
                }
            )
        )

        self.assertEqual(Telemetria.objects.count(), 1)
        self.assertEqual(telemetry.rover_id, self.rover.id_rover)
        self.assertEqual(telemetry.temperatura_ar, 28.4)
        self.rover.refresh_from_db()
        self.assertGreaterEqual(self.rover.ultima_conexao, previous_connection)

    def test_persisted_mqtt_telemetry_is_readable_from_api(self):
        process_payload(
            json.dumps(
                {
                    "id_rover": self.rover.id_rover,
                    "temperatura_ar": 28.4,
                }
            )
        )
        user = get_user_model().objects.create_user(
            username="mqtt-api-test-user",
            password="test-only-password",
        )
        user.groups.add(self.team)
        client = APIClient()
        token_response = client.post(
            reverse("token_obtain_pair"),
            {
                "username": user.username,
                "password": "test-only-password",
            },
            format="json",
        )
        client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token_response.data['access']}"
        )

        response = client.get(
            reverse("telemetria-list"),
            {"rover": self.rover.id_rover},
        )

        self.assertEqual(token_response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["temperatura_ar"], 28.4)

    def test_invalid_json_encoding_and_non_object_payloads_are_rejected(self):
        invalid_payloads = (
            "{",
            b"\xff",
            "[]",
            "null",
            '"telemetria"',
            "true",
            "NaN",
            "Infinity",
        )

        for payload in invalid_payloads:
            with self.subTest(payload=payload), self.assertRaises(
                PayloadValidationError
            ):
                validate_payload(payload)

        self.assertEqual(Telemetria.objects.count(), 0)

    def test_missing_or_invalid_rover_identifiers_are_rejected(self):
        for payload in (
            {},
            {"id_rover": ""},
            {"id_rover": "   "},
            {"id_rover": None},
            {"id_rover": 123},
        ):
            with self.subTest(payload=payload), self.assertRaises(
                PayloadValidationError
            ):
                validate_payload(json.dumps(payload))

        self.assertEqual(Telemetria.objects.count(), 0)

    def test_sensor_fields_accept_null_or_omission_and_reject_wrong_types(self):
        validated = validate_payload(
            json.dumps(
                {
                    "id_rover": self.rover.id_rover,
                    "umidade_solo": None,
                    "latitude": None,
                    "sinal_lora_rssi": None,
                }
            )
        )
        self.assertIsNone(validated["umidade_solo"])
        self.assertIsNone(validated["temperatura_ar"])

        invalid_payloads = (
            {"temperatura_ar": "28.4"},
            {"umidade_ar": True},
            {"temperatura_ar": 10**1000},
            {"latitude": "not-a-coordinate"},
            {"longitude": False},
            {"sinal_lora_rssi": -72.5},
            {"sinal_lora_rssi": True},
        )
        for invalid_field in invalid_payloads:
            payload = {"id_rover": self.rover.id_rover, **invalid_field}
            with self.subTest(payload=payload), self.assertRaises(
                PayloadValidationError
            ):
                validate_payload(json.dumps(payload))

        self.assertEqual(Telemetria.objects.count(), 0)

    def test_battery_and_extra_fields_are_persisted(self):
        telemetry = process_payload(
            json.dumps(
                {
                    "id_rover": self.rover.id_rover,
                    "bateria": 82.5,
                    "estado_solo": "SOLO IDEAL",
                    "chuva": False,
                    "leitura_chuva": 3200,
                }
            )
        )

        self.rover.refresh_from_db()
        self.assertEqual(self.rover.bateria, 82.5)
        self.assertEqual(telemetry.bateria, 82.5)
        self.assertEqual(telemetry.estado_solo, "SOLO IDEAL")
        self.assertFalse(telemetry.chuva)
        self.assertEqual(telemetry.leitura_chuva, 3200)

    def test_payload_without_battery_preserves_existing_battery(self):
        process_payload(
            json.dumps(
                {
                    "id_rover": self.rover.id_rover,
                    "temperatura_ar": 28.4,
                }
            )
        )

        self.rover.refresh_from_db()
        self.assertEqual(self.rover.bateria, 100.0)

    def test_invalid_battery_values_are_rejected(self):
        for value in (-1, 101, True, "82", float("inf")):
            with self.subTest(value=value), self.assertRaises(
                PayloadValidationError
            ):
                process_payload(
                    json.dumps(
                        {
                            "id_rover": self.rover.id_rover,
                            "bateria": value,
                        }
                    )
                )

        self.rover.refresh_from_db()
        self.assertEqual(self.rover.bateria, 100.0)

    def test_decimal_field_precision_is_checked_by_the_existing_serializer(self):
        with self.assertRaises(PayloadValidationError):
            process_payload(
                json.dumps(
                    {
                        "id_rover": self.rover.id_rover,
                        "latitude": -21.123456789,
                    }
                )
            )

        self.assertEqual(Telemetria.objects.count(), 0)

    def test_unknown_rover_is_rejected_without_persisting_telemetry(self):
        with self.assertRaises(RoverNotFoundError):
            process_payload(
                json.dumps(
                    {
                        "id_rover": "ROVER-INEXISTENTE",
                        "temperatura_ar": 28.4,
                    }
                )
            )

        self.assertEqual(Telemetria.objects.count(), 0)

    def test_worker_defaults_to_local_broker_and_reads_environment(self):
        self.assertEqual(
            mqtt_config(
                {
                    "MQTT_BROKER_HOST": "127.0.0.1",
                    "MQTT_BROKER_PORT": "1883",
                    "MQTT_TOPIC": "rover/telemetria",
                }
            ),
            ("127.0.0.1", 1883, "rover/telemetria"),
        )
        self.assertEqual(
            mqtt_config(
                {
                    "MQTT_BROKER_HOST": "mqtt-test.local",
                    "MQTT_BROKER_PORT": "1884",
                    "MQTT_TOPIC": "rover/teste",
                }
            ),
            ("mqtt-test.local", 1884, "rover/teste"),
        )

    def test_mqtt_port_and_topic_configuration_are_validated(self):
        for environ in (
            {"MQTT_BROKER_PORT": "not-a-port"},
            {"MQTT_BROKER_PORT": "0"},
            {"MQTT_BROKER_PORT": "65536"},
            {"MQTT_TOPIC": "   "},
        ):
            with self.subTest(environ=environ), self.assertRaises(ValueError):
                mqtt_config(environ)
