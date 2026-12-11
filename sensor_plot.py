"""Модуль візуалізації результатів симуляції за допомогою matplotlib.

Зчитує згенеровані CSV-файли сенсорів із директорії ``sensor_data`` та
будує три синхронізовані за часом графіки: температури (з позначенням
аномалій розумних сенсорів червоними хрестиками), вологості та тиску.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any

from sensor_simulation import DEFAULT_DATA_DIR


def load_sensor_csv_data(
    data_dir: Path | str | None = None,
) -> dict[str, dict[str, list[Any]]]:
    """Зчитує всі CSV-файли сенсорів ``sensor_*.csv`` із заданої директорії.

    Повертає словник ``{sensor_id: {"time": [...], "temp": [...], "hum": [...],
    "press": [...], "alert": [...]}}``.
    """
    target_dir = Path(data_dir) if data_dir is not None else DEFAULT_DATA_DIR
    if not target_dir.exists():
        return {}

    files = sorted(target_dir.glob("sensor_*.csv"))
    sensor_data: dict[str, dict[str, list[Any]]] = {}

    for file_path in files:
        sensor_id = file_path.stem.replace("sensor_", "")
        timestamps: list[datetime] = []
        temps: list[float] = []
        hums: list[int] = []
        presses: list[int] = []
        alerts: list[bool] = []

        with file_path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                timestamps.append(datetime.fromisoformat(row["timestamp"]))
                temps.append(float(row["temperature"]))
                hums.append(int(row["humidity"]))
                presses.append(int(row["pressure"]))
                alerts.append(row.get("alert", "NO") == "YES")

        sensor_data[sensor_id] = {
            "time": timestamps,
            "temp": temps,
            "hum": hums,
            "press": presses,
            "alert": alerts,
        }

    return sensor_data


def plot_results(
    data_dir: Path | str | None = None,
    sensor_names: dict[str, str] | None = None,
    show: bool = True,
) -> bool:
    """Будує три графіки кліматичних показників за згенерованими CSV-файлами.

    Параметри:
        data_dir: шлях до директорії з CSV-файлами (за замовчуванням ``sensor_data``).
        sensor_names: опціональне відображення ``{sensor_id: назва}`` для легенди.
        show: чи викликати ``plt.show()`` (можна вимкнути у тестах).

    Повертає:
        ``True``, якщо дані знайдено і графіки побудовано; ``False``, якщо CSV-файлів немає.
    """
    sensor_data = load_sensor_csv_data(data_dir)
    if not sensor_data:
        return False

    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError(
            "Бібліотека 'matplotlib' не встановлена.\n"
            "Встановіть її командою:\n    pip install matplotlib"
        ) from exc

    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    if fig.canvas.manager is not None:
        fig.canvas.manager.set_window_title("Результати моделювання кліматичних сенсорів")
    alert_legend_added = False

    def _legend_label(sid: str) -> str:
        if sensor_names and sid in sensor_names:
            return f"{sensor_names[sid]} ({sid})"
        return sid

    # Графік 1: Температура та аномалії розумних сенсорів
    for sid, data in sensor_data.items():
        ax1.plot(data["time"], data["temp"], label=_legend_label(sid), alpha=0.7)
        alert_times = [t for t, is_alert in zip(data["time"], data["alert"]) if is_alert]
        alert_temps = [temp for temp, is_alert in zip(data["temp"], data["alert"]) if is_alert]

        if alert_times:
            label = "Аномалія (Smart Alert)" if not alert_legend_added else None
            ax1.scatter(
                alert_times,
                alert_temps,
                color="red",
                marker="x",
                s=60,
                zorder=5,
                label=label,
            )
            alert_legend_added = True

    ax1.set_title("Температура, °C")
    ax1.grid(True)
    ax1.legend(loc="center left", bbox_to_anchor=(1, 0.5))

    # Графік 2: Відносна вологість
    for sid, data in sensor_data.items():
        ax2.plot(data["time"], data["hum"], label=_legend_label(sid), alpha=0.7)
    ax2.set_title("Вологість, %")
    ax2.grid(True)
    ax2.legend(loc="center left", bbox_to_anchor=(1, 0.5))

    # Графік 3: Атмосферний тиск
    for sid, data in sensor_data.items():
        ax3.plot(data["time"], data["press"], label=_legend_label(sid), alpha=0.7)
    ax3.set_title("Атмосферний тиск, Па")
    ax3.grid(True)
    ax3.legend(loc="center left", bbox_to_anchor=(1, 0.5))

    plt.xlabel("Час")
    plt.tight_layout()
    if show:
        plt.show()
    else:
        plt.close(fig)
    return True
