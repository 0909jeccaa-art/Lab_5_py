"""Модуль бізнес-логіки моделювання кліматичних сенсорів «Розумний будинок».

Містить модель показів сенсора, синглтон-модель середовища, ієрархію класів
сенсорів (абстрактний, стандартний та розумний з виявленням аномалій),
а також функції підготовки директорії даних і запуску симуляції.
"""

from __future__ import annotations

import csv
import math
import random
import secrets
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

# Директорія за замовчуванням для збереження CSV-файлів симуляції
DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "sensor_data"

# Порогові межі температури (°C) для спрацювання тривоги розумного сенсора
ALERT_TEMP_MIN = 18.0
ALERT_TEMP_MAX = 26.0


@dataclass
class SensorReading:
    """Структура даних для одного вимірювання кліматичного сенсора."""

    timestamp: str
    temperature: float
    humidity: int
    pressure: int
    alert: bool = False


class Environment:
    """Синглтон-модель навколишнього середовища для генерації кліматичних умов.

    Використовує гармонічні добові коливання та стохастичний дрейф для
    моделювання реалістичних змін температури, вологості й атмосферного тиску.
    """

    _instance: Environment | None = None

    def __new__(
        cls,
        base_temp: float = 20.0,
        base_hum: int = 50,
        base_pres: int = 101000,
    ) -> Environment:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(
        self,
        base_temp: float = 20.0,
        base_hum: int = 50,
        base_pres: int = 101000,
    ) -> None:
        # Оновлюємо базові параметри при кожному виклику (зокрема з GUI)
        self.base_temp = float(base_temp)
        self.base_hum = int(base_hum)
        self.base_pres = int(base_pres)

        if not getattr(self, "_initialized", False):
            self._t_drift = 0.0
            self._h_drift = 0.0
            self._p_drift = 0.0
            self._initialized = True

    def reset_drift(self) -> None:
        """Скидає накопичений стохастичний дрейф перед новою симуляцією."""
        self._t_drift = 0.0
        self._h_drift = 0.0
        self._p_drift = 0.0

    def get_conditions(self, timestamp: datetime) -> tuple[float, int, int]:
        """Повертає змодельовані (температура °C, вологість %, тиск Па) на момент часу."""
        hour = timestamp.hour + timestamp.minute / 60.0

        # Авторегресійний стохастичний дрейф (імітація плавних погодних змін)
        self._t_drift = 0.90 * self._t_drift + random.gauss(0, 0.4)
        self._h_drift = 0.85 * self._h_drift + random.gauss(0, 1.2)
        self._p_drift = 0.98 * self._p_drift + random.gauss(0, 5.0)
        self._p_drift = max(-1500.0, min(1500.0, self._p_drift))

        # Добова хвиля температури з максимумом близько 15:00
        t_angle1 = 2 * math.pi * (hour - 15) / 24
        t_angle2 = 2 * math.pi * (hour - 15) / 12
        t_wave = 6.0 * (0.85 * math.cos(t_angle1) + 0.15 * math.cos(t_angle2))
        temp = self.base_temp + t_wave + self._t_drift

        # Добова хвиля вологості з максимумом близько 05:00
        h_angle = 2 * math.pi * (hour - 5) / 24
        h_wave = 15.0 * math.cos(h_angle)
        hum = self.base_hum + h_wave + self._h_drift
        hum = max(0.0, min(100.0, hum))

        # Напівдобове коливання атмосферного тиску
        p_angle = 2 * math.pi * hour / 12
        p_wave = 30.0 * math.cos(p_angle)
        pres = self.base_pres + p_wave + self._p_drift

        return round(temp, 1), int(hum), int(pres)


class AbstractSensor(ABC):
    """Абстрактний базовий клас кліматичного сенсора."""

    def __init__(
        self,
        lat: float,
        lon: float,
        name: str | None = None,
        env: Environment | None = None,
        output_dir: Path | str | None = None,
    ) -> None:
        self._id = secrets.token_hex(4)
        self._name = name or f"Sensor-{self._id}"
        self._lat = float(lat)
        self._lon = float(lon)
        self.env = env or Environment()

        self.output_dir = Path(output_dir) if output_dir is not None else DEFAULT_DATA_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.csv_filepath = self.output_dir / f"sensor_{self._id}.csv"
        self._init_csv()

    @property
    def id(self) -> str:
        """Унікальний 8-символьний hex-ідентифікатор сенсора."""
        return self._id

    @property
    def name(self) -> str:
        """Назва сенсора."""
        return self._name

    @property
    def lat(self) -> float:
        """Географічна широта розташування сенсора."""
        return self._lat

    @property
    def lon(self) -> float:
        """Географічна довгота розташування сенсора."""
        return self._lon

    @abstractmethod
    def _init_csv(self) -> None:
        """Створює CSV-файл сенсора та записує рядок заголовків."""

    @abstractmethod
    def read(self, timestamp: datetime) -> SensorReading:
        """Зчитує покази середовища на заданий момент часу."""

    @abstractmethod
    def save(self, reading: SensorReading) -> None:
        """Дописує один запис вимірювань у CSV-файл."""


class StandardClimateSensor(AbstractSensor):
    """Стандартний кліматичний сенсор (температура, вологість, тиск)."""

    def _init_csv(self) -> None:
        header = ["timestamp", "temperature", "humidity", "pressure"]
        with self.csv_filepath.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)

    def read(self, timestamp: datetime) -> SensorReading:
        temp, hum, pres = self.env.get_conditions(timestamp)
        return SensorReading(
            timestamp=timestamp.isoformat(timespec="minutes"),
            temperature=temp,
            humidity=hum,
            pressure=pres,
        )

    def save(self, reading: SensorReading) -> None:
        with self.csv_filepath.open("a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [reading.timestamp, reading.temperature, reading.humidity, reading.pressure]
            )


class SmartAlertSensor(StandardClimateSensor):
    """Розумний кліматичний сенсор із фіксацією температурних аномалій.

    Аномалія (alert=True / "YES") реєструється, якщо температура виходить за межі
    діапазону [18.0; 26.0] °C.
    """

    def _init_csv(self) -> None:
        header = ["timestamp", "temperature", "humidity", "pressure", "alert"]
        with self.csv_filepath.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)

    def read(self, timestamp: datetime) -> SensorReading:
        reading = super().read(timestamp)
        if reading.temperature > ALERT_TEMP_MAX or reading.temperature < ALERT_TEMP_MIN:
            reading.alert = True
        return reading

    def save(self, reading: SensorReading) -> None:
        with self.csv_filepath.open("a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    reading.timestamp,
                    reading.temperature,
                    reading.humidity,
                    reading.pressure,
                    "YES" if reading.alert else "NO",
                ]
            )


def create_sensor(
    sensor_type: str,
    lat: float,
    lon: float,
    name: str,
    env: Environment,
    output_dir: Path | str | None = None,
) -> AbstractSensor:
    """Фабрична функція для створення екземпляра сенсора за його типом."""
    normalized_type = sensor_type.strip().lower()
    if normalized_type == "smart":
        return SmartAlertSensor(lat=lat, lon=lon, name=name, env=env, output_dir=output_dir)
    if normalized_type == "standard":
        return StandardClimateSensor(lat=lat, lon=lon, name=name, env=env, output_dir=output_dir)
    raise ValueError(f"Невідомий тип сенсора: '{sensor_type}'. Очікується 'standard' або 'smart'.")


def clear_sensor_data(output_dir: Path | str | None = None) -> int:
    """Видаляє попередні CSV-файли симуляції у директорії даних.

    Повертає кількість видалених файлів.
    """
    target_dir = Path(output_dir) if output_dir is not None else DEFAULT_DATA_DIR
    removed = 0
    if target_dir.exists():
        for csv_file in target_dir.glob("sensor_*.csv"):
            csv_file.unlink()
            removed += 1
    return removed


def simulate(
    sensors: list[AbstractSensor],
    start_dt: datetime,
    end_dt: datetime,
    step_minutes: int,
) -> int:
    """Запускає покрокове моделювання показів для списку сенсорів.

    Повертає кількість змодельованих часових кроків.
    """
    if step_minutes <= 0:
        raise ValueError("Крок симуляції у хвилинах має бути додатним цілим числом.")
    if start_dt > end_dt:
        raise ValueError("Час початку симуляції не може бути пізнішим за час завершення.")

    steps = 0
    current = start_dt
    while current <= end_dt:
        for sensor in sensors:
            reading = sensor.read(current)
            sensor.save(reading)
        current += timedelta(minutes=step_minutes)
        steps += 1
    return steps
