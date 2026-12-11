"""Головне вікно графічного інтерфейсу системи моделювання «Розумний будинок»."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

from gui_dialogs import AddSensorDialog, EditSensorDialog
from sensor_plot import plot_results
from sensor_simulation import (
    DEFAULT_DATA_DIR,
    Environment,
    clear_sensor_data,
    create_sensor,
    simulate,
)


def parse_simulation_parameters(
    temp_text: str,
    hum_text: str,
    press_text: str,
    start_text: str,
    end_text: str,
    freq_text: str,
) -> tuple[float, int, int, datetime, datetime, int]:
    """Зчитує та валідує параметри середовища і симуляції, введені у GUI.

    Повертає кортеж ``(base_temp, base_hum, base_pres, start_dt, end_dt, step_minutes)``.
    """
    base_temp = float(temp_text.strip())
    base_hum = int(hum_text.strip())
    base_pres = int(press_text.strip())

    if not (0 <= base_hum <= 100):
        raise ValueError("Базова вологість має бути в межах від 0 до 100 %.")
    if base_pres <= 0:
        raise ValueError("Базовий атмосферний тиск має бути додатним числом.")

    start_dt = datetime.fromisoformat(start_text.strip())
    end_dt = datetime.fromisoformat(end_text.strip())
    if start_dt > end_dt:
        raise ValueError("Час початку не може бути пізнішим за час завершення симуляції.")

    freq = int(freq_text.strip())
    if freq <= 0 or freq > 60:
        raise ValueError("Частота зчитування має бути цілим числом від 1 до 60 разів/год.")

    step_minutes = int(60 / freq)
    return base_temp, base_hum, base_pres, start_dt, end_dt, step_minutes


class SmartHomeApp:
    """Клас головного вікна GUI-застосунку системи моделювання «Розумний будинок»."""

    def __init__(self, root: tk.Tk, data_dir: Path | None = None) -> None:
        self.root = root
        self.data_dir = data_dir or DEFAULT_DATA_DIR

        self.root.title("Система моделювання 'Розумний будинок'")
        self.root.geometry("750x650")
        self.root.minsize(750, 650)

        self.create_environment_frame()
        self.create_simulation_frame()
        self.create_sensors_frame()
        self.create_control_frame()

    def create_environment_frame(self) -> None:
        """Створює блок налаштування базових параметрів середовища."""
        env_frame = ttk.LabelFrame(self.root, text="Параметри середовища")
        env_frame.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(env_frame, text="Базова температура (°C):").grid(
            row=0, column=0, padx=5, pady=5, sticky=tk.W
        )
        self.temp_var = tk.StringVar(value="21.0")
        ttk.Entry(env_frame, textvariable=self.temp_var, width=10).grid(
            row=0, column=1, padx=5, pady=5
        )

        ttk.Label(env_frame, text="Базова вологість (%):").grid(
            row=0, column=2, padx=5, pady=5, sticky=tk.W
        )
        self.hum_var = tk.StringVar(value="48")
        ttk.Entry(env_frame, textvariable=self.hum_var, width=10).grid(
            row=0, column=3, padx=5, pady=5
        )

        ttk.Label(env_frame, text="Базовий тиск (Па):").grid(
            row=0, column=4, padx=5, pady=5, sticky=tk.W
        )
        self.press_var = tk.StringVar(value="101200")
        ttk.Entry(env_frame, textvariable=self.press_var, width=15).grid(
            row=0, column=5, padx=5, pady=5
        )

    def create_simulation_frame(self) -> None:
        """Створює блок налаштування часового інтервалу та частоти симуляції."""
        sim_frame = ttk.LabelFrame(self.root, text="Параметри симуляції")
        sim_frame.pack(fill=tk.X, padx=10, pady=5)

        ttk.Label(sim_frame, text="Початок (YYYY-MM-DDTHH:MM):").grid(
            row=0, column=0, padx=5, pady=5, sticky=tk.W
        )
        self.start_var = tk.StringVar(value="2025-11-01T00:00")
        ttk.Entry(sim_frame, textvariable=self.start_var, width=20).grid(
            row=0, column=1, padx=5, pady=5
        )

        ttk.Label(sim_frame, text="Кінець:").grid(row=0, column=2, padx=5, pady=5, sticky=tk.W)
        self.end_var = tk.StringVar(value="2025-11-01T23:00")
        ttk.Entry(sim_frame, textvariable=self.end_var, width=20).grid(
            row=0, column=3, padx=5, pady=5
        )

        ttk.Label(sim_frame, text="Частота (разів/год):").grid(
            row=1, column=0, padx=5, pady=5, sticky=tk.W
        )
        self.freq_var = tk.StringVar(value="2")
        ttk.Entry(sim_frame, textvariable=self.freq_var, width=10).grid(
            row=1, column=1, padx=5, pady=5
        )

    def create_sensors_frame(self) -> None:
        """Створює таблицю переліку сенсорів із прокруткою та кнопками керування."""
        sens_frame = ttk.LabelFrame(self.root, text="Перелік сенсорів")
        sens_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # 1. Панель кнопок пакується першою знизу, щоб завжди залишалась видимою
        btn_frame = ttk.Frame(sens_frame)
        btn_frame.pack(fill=tk.X, padx=5, pady=5, side=tk.BOTTOM)

        ttk.Button(btn_frame, text="Додати сенсор", command=self.open_add_sensor_dialog).pack(
            side=tk.LEFT, padx=5
        )
        ttk.Button(btn_frame, text="Редагувати", command=self.open_edit_sensor_dialog).pack(
            side=tk.LEFT, padx=5
        )
        ttk.Button(btn_frame, text="Видалити обраний", command=self.delete_selected_sensor).pack(
            side=tk.LEFT, padx=5
        )

        # 2. Контейнер таблиці Treeview та вертикальної смуги прокрутки
        tree_frame = ttk.Frame(sens_frame)
        tree_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        columns = ("id", "name", "lat", "lon", "type")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=10)

        self.tree.heading("id", text="ID")
        self.tree.heading("name", text="Назва")
        self.tree.heading("lat", text="Широта")
        self.tree.heading("lon", text="Довгота")
        self.tree.heading("type", text="Тип сенсора")

        self.tree.column("id", width=120)
        self.tree.column("name", width=150)
        self.tree.column("lat", width=100)
        self.tree.column("lon", width=100)
        self.tree.column("type", width=100)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        # Варіант 6: подвійний клік по рядку відкриває вікно редагування сенсора
        self.tree.bind("<Double-1>", self._on_tree_double_click)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, pady=5)

        # Стартові сенсори за замовчуванням відповідно до референсу інтерфейсу
        self.add_sensor_row("LivingRoom", "50.4501", "30.5234", "standard")
        self.add_sensor_row("Kitchen", "50.4490", "30.5240", "smart")

    def create_control_frame(self) -> None:
        """Створює нижню панель керування генерацією та візуалізацією даних."""
        ctrl_frame = ttk.Frame(self.root)
        ctrl_frame.pack(fill=tk.X, padx=10, pady=10)

        ttk.Button(ctrl_frame, text="Згенерувати дані", command=self.run_simulation).pack(
            side=tk.LEFT, padx=10, expand=True, fill=tk.X
        )
        ttk.Button(ctrl_frame, text="Показати графіки", command=self.show_plots).pack(
            side=tk.RIGHT, padx=10, expand=True, fill=tk.X
        )

    def add_sensor_row(self, name: str, lat: str, lon: str, sensor_type: str) -> str:
        """Додає новий рядок сенсора у таблицю Treeview з початковим ID '-'."""
        return self.tree.insert("", tk.END, values=("-", name, lat, lon, sensor_type))

    def open_add_sensor_dialog(self) -> AddSensorDialog:
        """Відкриває модальне діалогове вікно створення нового сенсора."""
        return AddSensorDialog(self.root, on_save=self.add_sensor_row)

    def _on_tree_double_click(self, event: tk.Event) -> None:
        """Обробник подвійного кліку по рядку таблиці Treeview (Варіант 6)."""
        region = self.tree.identify_region(event.x, event.y)
        if region not in ("cell", "tree"):
            return
        row_id = self.tree.identify_row(event.y)
        if row_id:
            self.tree.selection_set(row_id)
            self.open_edit_sensor_dialog(item_id=row_id)

    def open_edit_sensor_dialog(self, item_id: str | None = None) -> EditSensorDialog | None:
        """Відкриває модальне вікно редагування обраного сенсора (Варіант 6)."""
        if item_id is None:
            selected_items = self.tree.selection()
            if not selected_items:
                messagebox.showwarning("Увага", "Оберіть сенсор для редагування.")
                return None
            item_id = selected_items[0]

        values = self.tree.item(item_id, "values")
        if len(values) < 5:
            return None

        current_id = str(values[0])
        initial_data = (str(values[1]), str(values[2]), str(values[3]), str(values[4]))

        def save_changes(name: str, lat: str, lon: str, sensor_type: str) -> None:
            self.tree.item(item_id, values=(current_id, name, lat, lon, sensor_type))

        return EditSensorDialog(self.root, initial_data=initial_data, on_save=save_changes)

    def delete_selected_sensor(self) -> None:
        """Видаляє обрані користувачем рядки сенсорів із таблиці Treeview."""
        selected_items = self.tree.selection()
        if selected_items:
            for item in selected_items:
                self.tree.delete(item)
        else:
            messagebox.showwarning("Увага", "Оберіть сенсор.")

    def _collect_sensor_names(self) -> dict[str, str]:
        """Формує словник {sensor_id: назва} за поточними рядками таблиці."""
        mapping: dict[str, str] = {}
        for child in self.tree.get_children():
            values = self.tree.item(child, "values")
            if len(values) >= 2 and values[0] != "-":
                mapping[str(values[0])] = str(values[1])
        return mapping

    def run_simulation(self) -> None:
        """Зчитує налаштування з GUI, ініціалізує сенсори та запускає симуляцію."""
        try:
            children = self.tree.get_children()
            if not children:
                messagebox.showwarning("Увага", "Додайте сенсори!")
                return

            base_temp, base_hum, base_pres, start_dt, end_dt, step_minutes = (
                parse_simulation_parameters(
                    temp_text=self.temp_var.get(),
                    hum_text=self.hum_var.get(),
                    press_text=self.press_var.get(),
                    start_text=self.start_var.get(),
                    end_text=self.end_var.get(),
                    freq_text=self.freq_var.get(),
                )
            )

            # Ініціалізуємо синглтон середовища та скидаємо дрейф від попередніх запусків
            env = Environment(
                base_temp=base_temp,
                base_hum=base_hum,
                base_pres=base_pres,
            )
            env.reset_drift()

            # Очищаємо застарілі CSV-файли лише після успішної валідації параметрів
            clear_sensor_data(self.data_dir)

            sensors_list = []
            for child in children:
                values = self.tree.item(child, "values")
                name = str(values[1])
                lat_str, lon_str = str(values[2]), str(values[3])
                sensor_type = str(values[4])

                sensor_obj = create_sensor(
                    sensor_type=sensor_type,
                    lat=float(lat_str),
                    lon=float(lon_str),
                    name=name,
                    env=env,
                    output_dir=self.data_dir,
                )
                sensors_list.append(sensor_obj)
                # Оновлюємо згенерований ID у таблиці GUI
                self.tree.item(child, values=(sensor_obj.id, name, lat_str, lon_str, sensor_type))

            steps = simulate(sensors_list, start_dt, end_dt, step_minutes)
            messagebox.showinfo(
                "Успіх",
                f"Згенеровано дані для {len(sensors_list)} сенсорів ({steps} часових кроків).",
            )

        except ValueError as err:
            messagebox.showerror("Помилка вводу", f"Невірний формат: {err}")
        except Exception as err:
            messagebox.showerror("Помилка", f"Сталася помилка:\n{err}")

    def show_plots(self) -> None:
        """Викликає побудову графіків за згенерованими CSV-файлами."""
        try:
            success = plot_results(
                data_dir=self.data_dir,
                sensor_names=self._collect_sensor_names(),
            )
            if not success:
                messagebox.showwarning("Увага", "Не знайдено даних. Запустіть симуляцію.")
        except Exception as err:
            messagebox.showerror("Помилка", f"Помилка при побудові графіків:\n{err}")


def launch_app() -> None:
    """Налаштовує тему оформлення ttk та запускає головний цикл застосунку."""
    root = tk.Tk()
    style = ttk.Style(root)

    if "clam" in style.theme_names():
        style.theme_use("clam")

    # Синхронізуємо колір фону головного вікна з кольором теми ttk
    bg_color = style.lookup("TFrame", "background")
    if bg_color:
        root.configure(bg=bg_color)

    SmartHomeApp(root)
    root.mainloop()


if __name__ == "__main__":
    launch_app()
