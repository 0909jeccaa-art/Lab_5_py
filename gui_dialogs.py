"""Модальні діалогові вікна створення та редагування сенсора."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk

SensorSaveCallback = Callable[[str, str, str, str], None]
SensorFields = tuple[str, str, str, str]


def validate_sensor_fields(
    name: str,
    lat_text: str,
    lon_text: str,
    sensor_type: str,
) -> SensorFields:
    """Валідує поля сенсора.

    Повертає очищений кортеж ``(name, lat_text, lon_text, sensor_type)`` або
    викидає ``ValueError`` із зрозумілим повідомленням для користувача.
    """
    clean_name = name.strip()
    clean_lat = lat_text.strip()
    clean_lon = lon_text.strip()
    clean_type = sensor_type.strip()

    if not clean_name or not clean_lat or not clean_lon:
        raise ValueError("Заповніть всі поля.")

    try:
        lat_val = float(clean_lat)
        lon_val = float(clean_lon)
    except ValueError as exc:
        raise ValueError("Координати мають бути числами.") from exc

    if not (-90.0 <= lat_val <= 90.0):
        raise ValueError("Широта має знаходитись у межах від -90 до 90.")
    if not (-180.0 <= lon_val <= 180.0):
        raise ValueError("Довгота має знаходитись у межах від -180 до 180.")
    if clean_type not in ("standard", "smart"):
        raise ValueError("Оберіть коректний тип сенсора ('standard' або 'smart').")

    return clean_name, clean_lat, clean_lon, clean_type


class SensorDialog(tk.Toplevel):
    """Універсальне модальне діалогове вікно створення/редагування сенсора."""

    def __init__(
        self,
        parent: tk.Misc,
        on_save: SensorSaveCallback,
        title: str = "Додати сенсор",
        initial_data: SensorFields | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_save = on_save
        self._initial_data = initial_data

        self.title(title)
        self.geometry("300x200")
        self.minsize(300, 200)
        self.transient(parent)
        self.grab_set()

        # Синхронізація фону діалогу з активною темою ttk
        bg_color = ttk.Style(self).lookup("TFrame", "background")
        if bg_color:
            self.configure(bg=bg_color)

        self._build_widgets()
        self.bind("<Return>", lambda _event: self._handle_save())
        self.bind("<Escape>", lambda _event: self.destroy())
        self.name_entry.focus_set()
        if self._initial_data is not None:
            self.name_entry.selection_range(0, tk.END)

    def _build_widgets(self) -> None:
        """Створює поля введення, комбобокс типу та кнопки керування."""
        default_name, default_lat, default_lon, default_type = (
            self._initial_data
            if self._initial_data is not None
            else ("", "50.4500", "30.5200", "standard")
        )

        ttk.Label(self, text="Назва:").grid(row=0, column=0, padx=10, pady=10, sticky=tk.W)
        self.name_entry = ttk.Entry(self)
        self.name_entry.grid(row=0, column=1, padx=10, pady=10)
        if default_name:
            self.name_entry.insert(0, default_name)

        ttk.Label(self, text="Широта:").grid(row=1, column=0, padx=10, pady=5, sticky=tk.W)
        self.lat_entry = ttk.Entry(self)
        self.lat_entry.grid(row=1, column=1, padx=10, pady=5)
        self.lat_entry.insert(0, default_lat)

        ttk.Label(self, text="Довгота:").grid(row=2, column=0, padx=10, pady=5, sticky=tk.W)
        self.lon_entry = ttk.Entry(self)
        self.lon_entry.grid(row=2, column=1, padx=10, pady=5)
        self.lon_entry.insert(0, default_lon)

        ttk.Label(self, text="Тип:").grid(row=3, column=0, padx=10, pady=10, sticky=tk.W)
        self.type_cb = ttk.Combobox(self, values=["standard", "smart"], state="readonly")
        self.type_cb.grid(row=3, column=1, padx=10, pady=10)
        self.type_cb.set(default_type if default_type in ("standard", "smart") else "standard")

        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=4, column=0, columnspan=2, pady=10)
        ttk.Button(btn_frame, text="Зберегти", command=self._handle_save).pack(
            side=tk.LEFT, padx=5
        )
        ttk.Button(btn_frame, text="Скасувати", command=self.destroy).pack(
            side=tk.LEFT, padx=5
        )

    def _handle_save(self) -> None:
        """Перевіряє введені дані, передає їх у головне вікно та закриває діалог."""
        try:
            validated = validate_sensor_fields(
                name=self.name_entry.get(),
                lat_text=self.lat_entry.get(),
                lon_text=self.lon_entry.get(),
                sensor_type=self.type_cb.get(),
            )
        except ValueError as err:
            messagebox.showerror("Помилка", str(err), parent=self)
            return

        self._on_save(*validated)
        self.destroy()


class AddSensorDialog(SensorDialog):
    """Модальне діалогове вікно для додавання нового кліматичного сенсора."""

    def __init__(self, parent: tk.Misc, on_save: SensorSaveCallback) -> None:
        super().__init__(parent=parent, on_save=on_save, title="Додати сенсор", initial_data=None)


class EditSensorDialog(SensorDialog):
    """Модальне діалогове вікно редагування параметрів існуючого сенсора (Варіант 6)."""

    def __init__(
        self,
        parent: tk.Misc,
        initial_data: SensorFields,
        on_save: SensorSaveCallback,
    ) -> None:
        super().__init__(
            parent=parent,
            on_save=on_save,
            title="Редагувати сенсор",
            initial_data=initial_data,
        )
