"""Modelden bağımsız, kural tabanlı kontroller."""

TIMEOUT_S = 300          # bu süre mesaj gelmezse anomali
TEMP_JUMP_LIMIT = 6.0    # iki mesaj arası en fazla sıcaklık farkı (°C)

RANGES = {
    "temperature": (-20, 80, "bad_temp_range"),
    "humidity": (0, 100, "bad_humidity_range"),
    "battery": (0, 100, "bad_battery_range"),
    "linkquality": (0, 255, "bad_linkquality_range"),
    "voltage": (0, 100000, "bad_voltage_range"),
}

LABELS = {
    "model": "Alışılmadık ölçüm",
    "bad_temp_range": "Sıcaklık olması gereken aralığın dışında",
    "bad_humidity_range": "Nem olması gereken aralığın dışında",
    "bad_battery_range": "Pil değeri hatalı",
    "bad_linkquality_range": "Sinyal değeri hatalı",
    "bad_voltage_range": "Voltaj değeri hatalı",
    "abrupt_temp_change": "Sıcaklık aniden değişti",
    "no_signal_timeout": "Sensörden veri gelmiyor",
}


def range_reasons(values: dict) -> list:
    return [
        code for name, (low, high, code) in RANGES.items()
        if values.get(name) is not None and not low <= values[name] <= high
    ]


def describe(reasons) -> str:
    return ", ".join(LABELS.get(r, r) for r in reasons)
