import serial
import time
import sqlite3
import random
import re

# ===== 串口配置 =====
PORT = "COM3"
BAUDRATE = 115200
TIMEOUT = 1

# ===== 数据库配置 =====
DB_NAME = "static\\database\\sensor_data.db"
ROOM_ID = "207"   # 注意：你的 roomid 是 TEXT
UPDATE_INTERVAL = 10  # 秒

last_update_time = 0


def parse_data(text):
    """解析温度和烟雾"""
    temp_match = re.search(r"温度:(\d+\.?\d*)", text)
    smoke_match = re.search(r"烟雾:(\d+\.?\d*)", text)

    if not temp_match or not smoke_match:
        return None

    temper = float(temp_match.group(1))
    yanwu = float(smoke_match.group(1))
    return temper, yanwu


def generate_humidity(temperature):
    """温度 ↑ 湿度 ↓（模拟合理值）"""
    humidity = 50 - (temperature - 25) * 2
    humidity += random.uniform(-3, 3)
    humidity = max(30, min(70, humidity))
    return round(humidity, 1)


def save_to_wsd(temper, shidu, yanwu):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # 判断 roomid 是否存在
    cursor.execute(
        "SELECT 1 FROM wsd WHERE roomid = ?",
        (ROOM_ID,)
    )

    if cursor.fetchone():
        cursor.execute("""
            UPDATE wsd
            SET tamper = ?, shidu = ?, yanwu = ?
            WHERE roomid = ?
        """, (temper, shidu, yanwu, ROOM_ID))
    else:
        cursor.execute("""
            INSERT INTO wsd (roomid, tamper, shidu, yanwu)
            VALUES (?, ?, ?, ?)
        """, (ROOM_ID, temper, shidu, yanwu))

    conn.commit()
    conn.close()

    print(f"[DB] roomid={ROOM_ID} 温度={temper} 湿度={shidu} 烟雾={yanwu}")


def start_serial_service():
    global last_update_time

    try:
        ser = serial.Serial(PORT, BAUDRATE, timeout=TIMEOUT)
        print(f"[+] 串口已打开: {ser.name}")

        while True:
            if ser.in_waiting:
                raw = ser.readline()
                try:
                    text = raw.decode("gbk").strip()
                except UnicodeDecodeError:
                    continue

                print(f"[RX] {text}")

                parsed = parse_data(text)
                if not parsed:
                    continue

                temperature, smoke = parsed
                humidity = generate_humidity(temperature)

                now = time.time()
                if now - last_update_time >= UPDATE_INTERVAL:
                    save_to_wsd(temperature, humidity, smoke)
                    last_update_time = now

            time.sleep(0.05)

    except serial.SerialException as e:
        print(f"[!] 串口异常: {e}")
    finally:
        if 'ser' in locals() and ser.is_open:
            ser.close()
            print("[+] 串口已关闭")

    if __name__ == "__main__":
        start_serial_service()
