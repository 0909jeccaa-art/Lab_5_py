"""Автоматизовані тести бекенду, валідації, CSV-обробки та GUI-компонентів ЛР №5."""

from __future__ import annotations

import csv
import importlib.util
import sys
import tempfile
import tkinter as tk
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

# Додаємо корінь проєкту у sys.path для прямого імпорту модулів
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from gui_dialogs import AddSensorDialog, EditSensorDialog, validate_sensor_fields
from main_gui import SmartHomeApp, parse_simulation_parameters
from sensor_plot import load_sensor_csv_data, plot_results
from sensor_simulation import (
    Environment,
    SmartAlertSensor,
    StandardClimateSensor,
    clear_sensor_data,
    create_sensor,
    simulate,
)


class TestSimulationBackend(unittest.TestCase):
    """Тести бізнес-логіки моделювання (sensor_simulation.py)."""

    def test_environment_singleton_and_updates(self) -> None:
        env1 = Environment(base_temp=21.0, base_hum=48, base_pres=101200)
        env2 = Environment(base_temp=25.5, base_hum=60, base_pres=100500)
        self.assertIs(env1, env2)
        self.assertEqual(env1.base_temp, 25.5)
        self.assertEqual(env1.base_hum, 60)
        self.assertEqual(env1.base_pres, 100500)

        env1.reset_drift()
        temp, hum, pres = env1.get_conditions(datetime(2025, 11, 1, 15, 0))
        self.assertIsInstance(temp, float)
        self.assertIsInstance(hum, int)
        self.assertIsInstance(pres, int)
        self.assertGreaterEqual(hum, 0)
        self.assertLessEqual(hum, 100)

    def test_standard_and_smart_sensors_simulation_and_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            env = Environment(base_temp=28.0, base_hum=45, base_pres=101300)
            env.reset_drift()

            std = create_sensor("standard", 50.4501, 30.5234, "LivingRoom", env, output_dir=out_dir)
            smt = create_sensor("smart", 50.4490, 30.5240, "Kitchen", env, output_dir=out_dir)

            self.assertIsInstance(std, StandardClimateSensor)
            self.assertIsInstance(smt, SmartAlertSensor)
            self.assertEqual(len(std.id), 8)
            self.assertEqual(len(smt.id), 8)

            steps = simulate(
                [std, smt],
                datetime(2025, 11, 1, 12, 0),
                datetime(2025, 11, 1, 15, 0),
                step_minutes=30,
            )
            self.assertEqual(steps, 7)

            # Перевірка структури CSV-файлів
            with std.csv_filepath.open(newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], ["timestamp", "temperature", "humidity", "pressure"])
            self.assertEqual(len(rows), 8)

            with smt.csv_filepath.open(newline="", encoding="utf-8") as f:
                rows_smart = list(csv.reader(f))
            self.assertEqual(
                rows_smart[0], ["timestamp", "temperature", "humidity", "pressure", "alert"]
            )
            self.assertEqual(len(rows_smart), 8)
            # При базовій температурі 28°C о 12:00-15:00 температура гарантовано > 26°C
            self.assertTrue(any(r[4] == "YES" for r in rows_smart[1:]))

            # Перевірка зчитування через sensor_plot.load_sensor_csv_data
            loaded = load_sensor_csv_data(out_dir)
            self.assertEqual(set(loaded.keys()), {std.id, smt.id})
            self.assertEqual(len(loaded[std.id]["time"]), 7)
            self.assertTrue(any(loaded[smt.id]["alert"]))
            self.assertFalse(any(loaded[std.id]["alert"]))

            # Перевірка очищення
            removed = clear_sensor_data(out_dir)
            self.assertEqual(removed, 2)
            self.assertEqual(load_sensor_csv_data(out_dir), {})

    def test_simulate_validation(self) -> None:
        with self.assertRaises(ValueError):
            simulate([], datetime(2025, 11, 1, 10, 0), datetime(2025, 11, 1, 9, 0), 30)
        with self.assertRaises(ValueError):
            simulate([], datetime(2025, 11, 1, 10, 0), datetime(2025, 11, 1, 11, 0), 0)

    def test_plot_results_behavior(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            # Без CSV-файлів має повернути False
            self.assertFalse(plot_results(data_dir=out_dir, show=False))

            env = Environment(21.0, 48, 101200)
            s = SmartAlertSensor(50.45, 30.52, "Test", env, output_dir=out_dir)
            simulate([s], datetime(2025, 11, 1, 0, 0), datetime(2025, 11, 1, 1, 0), 30)

            has_mpl = importlib.util.find_spec("matplotlib") is not None
            if has_mpl:
                self.assertTrue(plot_results(data_dir=out_dir, show=False))
            else:
                with self.assertRaises(RuntimeError) as ctx:
                    plot_results(data_dir=out_dir, show=False)
                self.assertIn("matplotlib", str(ctx.exception))


class TestValidationHelpers(unittest.TestCase):
    """Тести валідації полів діалогу та головного вікна."""

    def test_validate_sensor_fields(self) -> None:
        self.assertEqual(
            validate_sensor_fields(" Bedroom ", " 50.45 ", " 30.52 ", "smart"),
            ("Bedroom", "50.45", "30.52", "smart"),
        )
        with self.assertRaises(ValueError):
            validate_sensor_fields("", "50.45", "30.52", "standard")
        with self.assertRaises(ValueError):
            validate_sensor_fields("Room", "abc", "30.52", "standard")
        with self.assertRaises(ValueError):
            validate_sensor_fields("Room", "95.0", "30.52", "standard")
        with self.assertRaises(ValueError):
            validate_sensor_fields("Room", "50.0", "200.0", "standard")

    def test_parse_simulation_parameters(self) -> None:
        parsed = parse_simulation_parameters(
            "21.0", "48", "101200", "2025-11-01T00:00", "2025-11-01T23:00", "2"
        )
        self.assertEqual(parsed[0], 21.0)
        self.assertEqual(parsed[1], 48)
        self.assertEqual(parsed[2], 101200)
        self.assertEqual(parsed[5], 30)

        # Захист від freq > 60 (який раніше давав step_minutes == 0 і нескінченний цикл)
        with self.assertRaises(ValueError):
            parse_simulation_parameters(
                "21.0", "48", "101200", "2025-11-01T00:00", "2025-11-01T23:00", "120"
            )
        # Початок пізніше за кінець
        with self.assertRaises(ValueError):
            parse_simulation_parameters(
                "21.0", "48", "101200", "2025-11-02T00:00", "2025-11-01T23:00", "2"
            )
        # Некоректна вологість
        with self.assertRaises(ValueError):
            parse_simulation_parameters(
                "21.0", "150", "101200", "2025-11-01T00:00", "2025-11-01T23:00", "2"
            )


class TestTkinterGUI(unittest.TestCase):
    """Інтеграційні тести віджетів головного та діалогового вікон tkinter."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = SmartHomeApp(self.root, data_dir=Path(self.tmp_dir.name))

    def tearDown(self) -> None:
        self.root.destroy()
        self.tmp_dir.cleanup()

    def test_initial_state_and_add_delete_flow(self) -> None:
        rows = self.app.tree.get_children()
        self.assertEqual(len(rows), 2)
        self.assertEqual(self.app.tree.item(rows[0], "values")[1], "LivingRoom")
        self.assertEqual(self.app.tree.item(rows[1], "values")[1], "Kitchen")

        # Відкриття діалогу додавання сенсора та збереження
        dialog = self.app.open_add_sensor_dialog()
        self.assertIsInstance(dialog, AddSensorDialog)
        dialog.name_entry.insert(0, "Balcony")
        dialog.type_cb.set("smart")
        dialog._handle_save()

        rows_after = self.app.tree.get_children()
        self.assertEqual(len(rows_after), 3)
        self.assertEqual(
            self.app.tree.item(rows_after[2], "values"),
            ("-", "Balcony", "50.4500", "30.5200", "smart"),
        )

        # Видалення обраного сенсора
        self.app.tree.selection_set(rows_after[2])
        self.app.delete_selected_sensor()
        self.assertEqual(len(self.app.tree.get_children()), 2)

    @patch("main_gui.messagebox.showwarning")
    def test_variant6_edit_requires_selection(self, mock_warn) -> None:
        self.app.tree.selection_remove(self.app.tree.selection())
        dialog = self.app.open_edit_sensor_dialog()
        self.assertIsNone(dialog)
        mock_warn.assert_called_once()

    def test_variant6_edit_sensor_prefills_and_updates_row(self) -> None:
        first_row = self.app.tree.get_children()[0]
        # Імітуємо вже згенерований ID, щоб переконатися, що він зберігається при редагуванні
        self.app.tree.item(first_row, values=("abcd1234", "LivingRoom", "50.4501", "30.5234", "standard"))
        self.app.tree.selection_set(first_row)

        dialog = self.app.open_edit_sensor_dialog()
        self.assertIsInstance(dialog, EditSensorDialog)
        assert dialog is not None
        self.assertEqual(dialog.title(), "Редагувати сенсор")
        self.assertEqual(dialog.name_entry.get(), "LivingRoom")
        self.assertEqual(dialog.lat_entry.get(), "50.4501")
        self.assertEqual(dialog.lon_entry.get(), "30.5234")
        self.assertEqual(dialog.type_cb.get(), "standard")

        # Змінюємо значення та зберігаємо
        dialog.name_entry.delete(0, tk.END)
        dialog.name_entry.insert(0, "LivingRoom_Updated")
        dialog.lat_entry.delete(0, tk.END)
        dialog.lat_entry.insert(0, "50.4600")
        dialog.lon_entry.delete(0, tk.END)
        dialog.lon_entry.insert(0, "30.5300")
        dialog.type_cb.set("smart")
        dialog._handle_save()

        # Кількість рядків не змінилась, рядок оновлено на місці зі збереженням ID
        self.assertEqual(len(self.app.tree.get_children()), 2)
        self.assertEqual(
            self.app.tree.item(first_row, "values"),
            ("abcd1234", "LivingRoom_Updated", "50.4600", "30.5300", "smart"),
        )

    @patch("gui_dialogs.messagebox.showerror")
    def test_variant6_edit_validation_rejects_invalid_input(self, mock_err) -> None:
        first_row = self.app.tree.get_children()[0]
        original_values = self.app.tree.item(first_row, "values")
        self.app.tree.selection_set(first_row)

        dialog = self.app.open_edit_sensor_dialog()
        assert dialog is not None
        dialog.lat_entry.delete(0, tk.END)
        dialog.lat_entry.insert(0, "not_a_number")
        dialog._handle_save()

        mock_err.assert_called_once()
        # Рядок у таблиці не повинен змінитися, діалог залишається відкритим
        self.assertEqual(self.app.tree.item(first_row, "values"), original_values)
        dialog.destroy()

    @patch("main_gui.messagebox.showinfo")
    def test_run_simulation_updates_ids_and_creates_csv(self, mock_info) -> None:
        self.app.run_simulation()
        mock_info.assert_called_once()

        for child in self.app.tree.get_children():
            sensor_id = self.app.tree.item(child, "values")[0]
            self.assertNotEqual(sensor_id, "-")
            self.assertEqual(len(sensor_id), 8)
            self.assertTrue((Path(self.tmp_dir.name) / f"sensor_{sensor_id}.csv").exists())


if __name__ == "__main__":
    unittest.main()
