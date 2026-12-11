import math
from datetime import timedelta

from django.utils import timezone


ROVER_ID = "ROVER-01"
SIMULATED_ROVER_IDS = (
    ROVER_ID,
    "ROVER-02",
    "ROVER-03",
    "ROVER-04",
    "ROVER-05",
)
SAMPLE_INTERVAL_MINUTES = 15
HISTORY_DAYS = 7

ROVER_PROFILES = {
    "ROVER-02": {
        "soil_base": 68,
        "soil_swing": 7,
        "air_base": 78,
        "air_swing": 8,
        "temperature_base": 25,
        "temperature_swing": 2.8,
        "quality_base": 76,
        "quality_swing": 8,
        "rssi_base": -65,
        "rssi_swing": 4,
        "phase": 0.6,
        "latitude": "-22.00000000",
        "longitude": "-47.00000000",
        "battery": 88,
        "rain_hours": (14, 15, 16),
        "rain_day_mod": 3,
    },
    "ROVER-03": {
        "soil_base": 50,
        "soil_swing": 5,
        "air_base": 59,
        "air_swing": 6,
        "temperature_base": 32,
        "temperature_swing": 3.8,
        "quality_base": 70,
        "quality_swing": 9,
        "rssi_base": -73,
        "rssi_swing": 3.5,
        "phase": 1.3,
        "latitude": "-21.14500000",
        "longitude": "-50.48000000",
        "battery": 81,
        "rain_hours": (15, 16),
        "rain_day_mod": 4,
    },
    "ROVER-04": {
        "soil_base": 31,
        "soil_swing": 4,
        "air_base": 46,
        "air_swing": 5,
        "temperature_base": 33,
        "temperature_swing": 3,
        "quality_base": 62,
        "quality_swing": 7,
        "rssi_base": -78,
        "rssi_swing": 3,
        "phase": 1.9,
        "latitude": "-21.27000000",
        "longitude": "-50.39000000",
        "battery": 76,
        "rain_hours": (13,),
        "rain_day_mod": 5,
    },
    "ROVER-05": {
        "soil_base": 48,
        "soil_swing": 14,
        "air_base": 62,
        "air_swing": 13,
        "temperature_base": 26,
        "temperature_swing": 3,
        "quality_base": 68,
        "quality_swing": 8,
        "rssi_base": -69,
        "rssi_swing": 5,
        "phase": 2.4,
        "latitude": "-21.18000000",
        "longitude": "-50.34000000",
        "battery": 84,
        "rain_hours": (14, 15, 16),
        "rain_day_mod": 2,
    },
}


def generate_simulated_telemetries(rover_id=ROVER_ID):
    if rover_id != ROVER_ID:
        return _generate_profile_telemetries(rover_id)

    latest_sample = timezone.now()
    sample_count = (
        HISTORY_DAYS * 24 * 60 // SAMPLE_INTERVAL_MINUTES
    ) + 1
    samples = []

    for index in range(sample_count):
        measured_at = latest_sample - timedelta(
            minutes=index * SAMPLE_INTERVAL_MINUTES
        )
        timestamp = measured_at.timestamp()
        hour_of_day = measured_at.hour + measured_at.minute / 60
        daily_phase = 2 * math.pi * hour_of_day / 24
        age_hours = (latest_sample - measured_at).total_seconds() / 3600

        raining = measured_at.hour in (14, 15) and measured_at.day % 3 == 0
        position_phase = 2 * math.pi * timestamp / (6 * 60 * 60)

        samples.append(
            {
                "id": -(index + 1),
                "rover": ROVER_ID,
                "umidade_solo": round(
                    48 + 6 * math.cos(2 * math.pi * age_hours / 48)
                    + 1.2 * math.sin(age_hours / 5),
                    1,
                ),
                "umidade_ar": round(
                    64 + 9 * math.cos(daily_phase - 0.8)
                    + 1.5 * math.sin(age_hours / 3),
                    1,
                ),
                "temperatura_ar": round(
                    27 + 4.5 * math.sin(daily_phase - 1.1)
                    + 0.7 * math.sin(age_hours / 2),
                    1,
                ),
                "qualidade_ar": round(
                    72 + 8 * math.sin(daily_phase + 0.4)
                    + 1.5 * math.sin(age_hours / 4),
                    1,
                ),
                "latitude": (
                    f"{-21.2088 + 0.00035 * math.sin(position_phase):.8f}"
                ),
                "longitude": (
                    f"{-50.4328 + 0.00035 * math.cos(position_phase):.8f}"
                ),
                "sinal_lora_rssi": round(
                    -72 + 5 * math.sin(age_hours / 4)
                    + 1.5 * math.cos(age_hours / 2),
                ),
                "bateria": round(84 + age_hours * 0.015, 1),
                "estado_solo": "SOLO UMIDO" if raining else "SOLO IDEAL",
                "chuva": raining,
                "leitura_chuva": 1200 if raining else 3200,
                "data_hora": measured_at.isoformat(),
            }
        )

    return samples


def _generate_profile_telemetries(rover_id):
    try:
        profile = ROVER_PROFILES[rover_id]
    except KeyError as error:
        raise ValueError(f"No simulation profile for {rover_id}") from error

    latest_sample = timezone.now()
    sample_count = (
        HISTORY_DAYS * 24 * 60 // SAMPLE_INTERVAL_MINUTES
    ) + 1
    samples = []

    for index in range(sample_count):
        measured_at = latest_sample - timedelta(
            minutes=index * SAMPLE_INTERVAL_MINUTES
        )
        hour_of_day = measured_at.hour + measured_at.minute / 60
        daily_phase = 2 * math.pi * hour_of_day / 24
        age_hours = (latest_sample - measured_at).total_seconds() / 3600
        phase = profile["phase"]
        raining = (
            measured_at.hour in profile["rain_hours"]
            and measured_at.day % profile["rain_day_mod"] == 0
        )

        samples.append(
            {
                "id": -(index + 1),
                "rover": rover_id,
                "umidade_solo": round(
                    profile["soil_base"]
                    + profile["soil_swing"]
                    * math.cos(2 * math.pi * age_hours / 48 + phase)
                    + 1.2 * math.sin(age_hours / 5 + phase),
                    1,
                ),
                "umidade_ar": round(
                    profile["air_base"]
                    + profile["air_swing"]
                    * math.cos(daily_phase - 0.8 + phase)
                    + 1.5 * math.sin(age_hours / 3 + phase),
                    1,
                ),
                "temperatura_ar": round(
                    profile["temperature_base"]
                    + profile["temperature_swing"]
                    * math.sin(daily_phase - 1.1 + phase)
                    + 0.7 * math.sin(age_hours / 2 + phase),
                    1,
                ),
                "qualidade_ar": round(
                    profile["quality_base"]
                    + profile["quality_swing"]
                    * math.sin(daily_phase + 0.4 + phase)
                    + 1.5 * math.sin(age_hours / 4 + phase),
                    1,
                ),
                "latitude": profile["latitude"],
                "longitude": profile["longitude"],
                "sinal_lora_rssi": round(
                    profile["rssi_base"]
                    + profile["rssi_swing"]
                    * math.sin(age_hours / 4 + phase)
                    + 1.5 * math.cos(age_hours / 2 + phase),
                ),
                "bateria": round(
                    profile["battery"] + age_hours * 0.015,
                    1,
                ),
                "estado_solo": "SOLO UMIDO" if raining else "SOLO IDEAL",
                "chuva": raining,
                "leitura_chuva": 1200 if raining else 3200,
                "data_hora": measured_at.isoformat(),
            }
        )

    return samples
