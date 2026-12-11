# Лабораторна робота №5 (Варіант 6) — GUI-застосунок системи моделювання «Розумний будинок»

Графічний застосунок на Python (`tkinter` + `ttk` + `matplotlib`) для налаштування параметрів середовища, керування переліком кліматичних сенсорів (додавання, **редагування параметрів існуючого сенсора — Варіант 6** через кнопку «Редагувати» або подвійний клік `<Double-1>`, видалення), покрокового моделювання показників та візуалізації результатів.

## Структура проєкту

```text
lab_05_gui/
├── main.py               # Точка входу для запуску застосунку
├── main_gui.py           # Головне вікно SmartHomeApp та валідація параметрів симуляції
├── gui_dialogs.py        # Модальне діалогове вікно AddSensorDialog
├── sensor_simulation.py  # Бізнес-логіка (Environment, StandardClimateSensor, SmartAlertSensor, simulate)
├── sensor_plot.py        # Зчитування CSV та побудова графіків у matplotlib (plot_results)
├── algorithm.mmd         # Опис алгоритму роботи програми мовою Mermaid
├── requirements.txt      # Зовнішні залежності (matplotlib)
├── tests/
│   └── test_lab05.py     # Автоматизовані тести логіки, валідації та GUI
└── sensor_data/          # Створюється автоматично при генерації CSV-даних
```

## Встановлення залежностей та запуск (Windows / PowerShell)

1. Перейдіть у папку проєкту:
   ```powershell
   cd "D:\Нужные картинки\ИИ\По учёбе\lab_05_gui"
   ```
2. (Рекомендовано) Створіть та активуйте віртуальне середовище:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
3. Встановіть залежність `matplotlib`:
   ```powershell
   python -m pip install -r requirements.txt
   ```
4. Запустіть програму:
   ```powershell
   python main.py
   ```
   *(Також підтримується запуск напряму через `python main_gui.py`.)*

## Запуск тестів

```powershell
python -m unittest discover -s tests -v
```
