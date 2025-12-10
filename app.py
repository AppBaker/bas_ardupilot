
import sys
import time
import threading  # для работы с потоками

import tkinter as tk
from pymavlink import mavutil, mavwp
from drone_monitor import DroneState, monitor_loop

# from mission_control import clear_mission, MissionItem
from flight_control import set_mode_guided, arm, set_mode_auto, disarm, land, takeoff

stop_flag = {"stop": False}
connection_string: str = "tcp:192.168.0.8:14550"

def connect(connection_string):
    """
    Подключение к SITL ArduPilot по TCP tcp:192.168.0.8:14550
    и ожидание HEARTBEAT.
    """
    master = mavutil.mavlink_connection(connection_string)
    master.wait_heartbeat()  # ждет первое сообщение от дрона
    print(f"Подключено к системе {master.target_system}, компонент {master.target_component}")
    return master

def get_current_position(master):
    """
    Получить широту и долготу из сообщения GLOBAL_POSITION_INT.
    Возвращает (lat_deg, lon_deg).
    """
    msg = master.recv_match(type='GLOBAL_POSITION_INT', blocking=True)  # Ждем сообщение
    msg = msg.to_dict()  # Преобразуем в словарь Python

    lat = msg["lat"] / 1e7  # degE7 -> градусы (например, 377123456 → 37.7123456°)
    lon = msg["lon"] / 1e7

    print(f"Текущие координаты: lat={lat:.7f}, lon={lon:.7f}")
    return lat, lon

def wait_for_coordinates(state: DroneState, timeout: float = 15.0) -> bool:
    """
    Ожидаем, пока модуль мониторинга получит актуальные координаты.
    Упрощённая проверка: lat/lon != 0 и было хоть одно обновление
    """
    print("Шаг 1. Ожидаем текущие координаты дрона (GPS/GLOBAL_POSITION_INT)...")
    end_time = time.time() + timeout

    while time.time() < end_time:
        if state.last_update > 0 and not (state.lat_deg == 0.0 and state.lon_deg == 0.0):
            print(
                f"Координаты получены: lat={state.lat_deg:.7f}, "
                f"lon={state.lon_deg:.7f}, alt_rel={state.alt_rel_m:.1f} м"
            )
            return True
        print("  координаты ещё не получены, ждём 1 секунду...")
        time.sleep(1.0)

    print("Не удалось получить координаты за отведённое время.")
    return False

# GUI COMMANDS

def arm_dron(master):
    print("  Пытаемся сделать ARM двигателей...")
    set_mode_guided(master)
    arm(master)
    print("ARM", "Двигатели включены")
    status_label.config(text="Статус: ARMED", fg="green")


def disarm_dron(master):
    print("DISARM", "Двигатели выключены")
    disarm(master)
    status_label.config(text="Статус: DISARMED", fg="red")

def takeoff_dron(monitor_thread):
    heigh = float(haigh_up.get())
    takeoff(master, heigh)

def land_dron(master):
    print("LAND", "Посадка выполнена")
    land(master)
    status_label.config(text="Статус: LANDED", fg="orange")


if __name__ == "__main__":
# GUI setup
# Создаем главное окно
    root = tk.Tk()
    root.title("Управление дроном")
    root.geometry("400x400")

# Заголовок
    title_label = tk.Label(root, text="УПРАВЛЕНИЕ ДРОНОМ", 
                      font=("Arial", 14, "bold"))
    title_label.pack(pady=10)

# Кнопка ARM
    arm_btn = tk.Button(root, text="ARM", 
                   command = lambda: arm_dron(master),
                   font=("Arial", 12),
                   height=2, width=15)
    arm_btn.pack(pady=5)

# Кнопка DISARM
    disarm_btn = tk.Button(root, text="DISARM", 
                      command = lambda: disarm_dron(master),
                      font=("Arial", 12),
                      height=2, width=15)
    disarm_btn.pack(pady=5)

# Кнопка LAND
    land_btn = tk.Button(root, text="LAND", 
                    command = lambda: land_dron(master),
                    font=("Arial", 12),
                    height=2, width=15)
    land_btn.pack(pady=5)


# Кнопка TAKEOFF
    takeoff_btn = tk.Button(root, text="TAKEOFF", 
                       command = lambda:takeoff_dron(master),
                       font=("Arial", 12),
                       height=2, width=15)
    takeoff_btn.pack(pady=5)
# Высота взлета
    haigh_up = tk.Entry(root, width=10, justify="right")
    haigh_up.pack(pady=5)

    heigh_label = tk.Label(root, text="высота", 
                       font=("Arial", 12),
                       fg="white")
    heigh_label.pack(pady=5)

# Метка статуса
    status_label = tk.Label(root, text="Статус: DISARMED", 
                       font=("Arial", 12),
                       fg="red")
    status_label.pack(pady=20)

    coordinates_label = tk.Label(root, text="Координаты", 
                       font=("Arial", 12))
    coordinates_label.pack(pady=5)


    # 1. Подключиться к дрону
    master = connect(connection_string)
    if master is None:
        print("Проверьте подключение к дрону (SITL/Mission Planner).")
        sys.exit(1)  # выходим из программы, если не получилось подключиться к дрону

    # 2. Запускаем мониторинг в отдельном потоке
    state = DroneState()  # датакласс состояний дрона, будет обновляться
    stop_flag = {"stop": False}

        # 3. В отдельном потоке запускаем цикл мониторинга
    monitor_thread = threading.Thread(
        target=monitor_loop,
        args=(master, state, coordinates_label, status_label, heigh_label, lambda: stop_flag["stop"]),
        daemon=False,  # чтобы поток останавливался, если остановилась основная программа (например при ошибке)
        )
    monitor_thread.start()  # чтобы началось выполнение функции monitor_loop
    print("Поток мониторинга запущен.")


        # 2. Получить текущие координаты и вывести
        # lat, lon = get_current_position(master)

    # Запуск приложения
    root.mainloop()

