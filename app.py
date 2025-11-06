# app.py
import time
import random
import csv
from datetime import datetime
from zoneinfo import ZoneInfo
from flask import Flask, Response
import threading
import os

app = Flask(__name__)

# --- Edmonton timezone ---
edmonton_tz = ZoneInfo("America/Edmonton")

# --- Data constants ---
NUM_DEVICES = 10
NUM_ZONES = 8
NUM_MACHINES = 10

LOAD_TYPES = [f"Machine {i}" for i in range(1, 11)]
ENERGY_SOURCES = ["Grid", "PV", "EV"]

# --- Global variable to hold metrics text ---
latest_metrics = ""

# --- CSV file setup (create headers once) ---
csv_filename = "synthetic_energy_data.csv"
with open(csv_filename, mode="w", newline="") as file:
    writer = csv.writer(file)
    writer.writerow([
        "Sequence",
        "Timestamp",
        "Device ID",
        "Zone #",
        "Machine #",
        "Load Type",
        "Voltage",
        "Current",
        "Temperature",
        "Grid Status",
        "Energy Source",
        "Total Voltage",
        "Total Current"
    ])

# --- Data generator function (runs in background thread) ---
def generate_data():
    global latest_metrics
    sequence = 0
    while True:
        rows_to_write = []
        metrics_lines = []

        # metric help/type lines (these can be repeated; Prometheus accepts them)
        metrics_lines.append("# HELP zone_temperature Temperature in Celsius per zone")
        metrics_lines.append("# TYPE zone_temperature gauge")
        metrics_lines.append("# HELP voltage_total_zone Total voltage across all machines in a zone (V)")
        metrics_lines.append("# TYPE voltage_total_zone gauge")
        metrics_lines.append("# HELP current_total_zone Total current across all machines in a zone (A)")
        metrics_lines.append("# TYPE current_total_zone gauge")
        metrics_lines.append("# HELP grid_status Zone power state: 1 = ON, 0 = OFF")
        metrics_lines.append("# TYPE grid_status gauge")

        for device_id in range(1, NUM_DEVICES + 1):
            for zone_id in range(1, NUM_ZONES + 1):
                total_voltage = 0.0
                total_current = 0.0
                temperature = round(random.uniform(18, 28), 1)
                grid_status = random.choices(["ON", "OFF"], weights=[0.90, 0.10])[0]
                energy_source = random.choice(ENERGY_SOURCES)

                # generate machine-level readings and sums
                machine_voltages = []
                machine_currents = []
                for _ in range(NUM_MACHINES):
                    v = round(random.uniform(110, 125), 2)
                    c = round(random.uniform(5, 15), 2)
                    machine_voltages.append(v)
                    machine_currents.append(c)
                    total_voltage += v
                    total_current += c

                # Prometheus metrics lines for this zone
                grid_value = 1 if grid_status == "ON" else 0
                metrics_lines.append(
                    f'zone_temperature{{device="Device-{device_id:03}",zone="{zone_id}"}} {temperature}'
                )
                metrics_lines.append(
                    f'voltage_total_zone{{device="Device-{device_id:03}",zone="{zone_id}"}} {round(total_voltage,2)}'
                )
                metrics_lines.append(
                    f'current_total_zone{{device="Device-{device_id:03}",zone="{zone_id}"}} {round(total_current,2)}'
                )
                metrics_lines.append(
                    f'grid_status{{device="Device-{device_id:03}",zone="{zone_id}"}} {grid_value}'
                )
                # optional info label (prometheus text values are not numeric; keep as comment)
                metrics_lines.append(f'# energy_source{{device="Device-{device_id:03}",zone="{zone_id}"}} "{energy_source}"')

                # append CSV rows: one per machine
                for machine_index in range(NUM_MACHINES):
                    rows_to_write.append([
                        sequence,
                        datetime.now(edmonton_tz).isoformat(),
                        f"Device-{device_id:03}",
                        zone_id,
                        machine_index + 1,
                        LOAD_TYPES[machine_index],
                        machine_voltages[machine_index],
                        machine_currents[machine_index],
                        temperature,
                        grid_status,
                        energy_source,
                        round(total_voltage, 2),
                        round(total_current, 2)
                    ])

        # write batch to CSV
        with open(csv_filename, mode="a", newline="") as file:
            writer = csv.writer(file)
            writer.writerows(rows_to_write)

        # update shared metrics string (what /metrics serves)
        latest_metrics = "\n".join(metrics_lines) + "\n"
        sequence += 1

        # SLEEP: for demo keep to 1 second to avoid overload; change to 0.016 if needed
        time.sleep(1)

# --- Flask route to expose Prometheus metrics ---
@app.route("/metrics")
def metrics():
    # Return latest_metrics as plain text for Prometheus to scrape
    return Response(latest_metrics, mimetype="text/plain")

# --- Start generator in background thread and run Flask ---
if __name__ == "__main__":
    import threading
    t = threading.Thread(target=generate_data, daemon=True)
    t.start()
    # Bind to 0.0.0.0 so Codespaces can forward the port
    port = int(os.environ.get("PORT",10000))
    app.run(host="0.0.0.0", port=port)
