import json
import os
import random
import threading
import time
from typing import Any

import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))

LINE_ID = "line-1"
TOPIC_TELEMETRY = f"piu/{LINE_ID}/telemetry"
TOPIC_STATUS = f"piu/{LINE_ID}/status"
TOPIC_CMD = f"piu/{LINE_ID}/cmd"

TICK_S = 0.25  # 4 Hz
INITIAL_MAG_BOTTLES = 40
INITIAL_MAG_CAPS = 40

RECIPES: dict[str, dict[str, Any]] = {
    "STD": {
        "batch_size": 6,
        "cycle_s": 3.5,
        "dose_tank_pct": 2.5,
        "uses_r2": True,
        "dose_err_prob": 0.06,
        "cap_err_prob": 0.08,
        "label_err_prob": 0.04,
    },
    "MINI": {
        "batch_size": 12,
        "cycle_s": 2.4,
        "dose_tank_pct": 1.25,
        "uses_r2": False,
        "dose_err_prob": 0.05,
        "cap_err_prob": 0.0,
        "label_err_prob": 0.0,
    },
}

lock = threading.Lock()
state: dict[str, Any] = {
    "line_id": LINE_ID,
    "line_state": "IDLE",
    "mode": "AUTO",
    "estop": False,
    "recipe_id": "STD",
    "r1_state": "IDLE",
    "r2_state": "IDLE",
    "r3_state": "IDLE",
    "active_fault": None,
    "mag_bottles": INITIAL_MAG_BOTTLES,
    "mag_caps": INITIAL_MAG_CAPS,
    "tank_level_pct": 100.0,
    "batch_fill": 0,
    "batch_size": RECIPES["STD"]["batch_size"],
    "batch_count": 0,
    "bottles_ok": 0,
    "reject_no_cap": 0,
    "reject_dose": 0,
    "reject_label": 0,
    "planned_s": 0.0,
    "runtime_s": 0.0,
}
has_started = False
cycle_progress_s = 0.0


def set_robots_idle() -> None:
    uses_r2 = RECIPES[state["recipe_id"]]["uses_r2"]
    state["r1_state"] = "IDLE"
    state["r2_state"] = "IDLE" if uses_r2 else "BYPASS"
    state["r3_state"] = "IDLE"


def apply_command(cmd: dict[str, Any]) -> None:
    global has_started, cycle_progress_s
    action = str(cmd.get("action") or "").upper()

    with lock:
        if action == "ESTOP":
            state["estop"] = True
            state["line_state"] = "FAULT"
            state["r1_state"] = "FAULT"
            state["r2_state"] = "FAULT"
            state["r3_state"] = "FAULT"
            print("[CMD] E-STOP aktywowany")
            return

        if action == "RESET_ESTOP":
            state["estop"] = False
            if state["active_fault"] is None:
                state["line_state"] = "HOLD" if has_started else "IDLE"
                set_robots_idle()
            else:
                fault = state["active_fault"]
                state["line_state"] = "FAULT"
                set_robots_idle()
                if fault == "FAULT_R1":
                    state["r1_state"] = "FAULT"
                elif fault == "FAULT_R2":
                    state["r2_state"] = "FAULT"
                elif fault == "FAULT_R3":
                    state["r3_state"] = "FAULT"
                elif fault == "JAM_CONV":
                    state["r1_state"] = state["r2_state"] = state["r3_state"] = "FAULT"
            print("[CMD] RESET_ESTOP")
            return

        if action == "INJECT_FAULT":
            target = str(cmd.get("target") or "").upper()
            if target in {"FAULT_R1", "FAULT_R2", "FAULT_R3", "JAM_CONV"}:
                state["active_fault"] = target
                state["line_state"] = "FAULT"
                if target == "FAULT_R1":
                    state["r1_state"] = "FAULT"
                elif target == "FAULT_R2":
                    state["r2_state"] = "FAULT"
                elif target == "FAULT_R3":
                    state["r3_state"] = "FAULT"
                else:
                    state["r1_state"] = state["r2_state"] = state["r3_state"] = "FAULT"
                print(f"[CMD] Wstrzyknięto awarię: {target}")
            return

        if action == "RESET_FAULT":
            state["active_fault"] = None
            if not state["estop"]:
                state["line_state"] = "HOLD" if has_started else "IDLE"
                set_robots_idle()
            print("[CMD] RESET_FAULT")
            return

        if action == "REFILL_MAG":
            state["mag_bottles"] = INITIAL_MAG_BOTTLES
            state["mag_caps"] = INITIAL_MAG_CAPS
            print("[CMD] Uzupełniono podajnik obrotowy (40/40)")
            return

        if action == "REFILL_TANK":
            state["tank_level_pct"] = 100.0
            print("[CMD] Uzupełniono zbiornik dozownika (100%)")
            return

        if action == "SET_MODE":
            mode = str(cmd.get("mode") or "").upper()
            if mode in {"AUTO", "MANUAL"}:
                state["mode"] = mode
                print(f"[CMD] Tryb -> {mode}")
            return

        if action == "SET_RECIPE":
            recipe_id = str(cmd.get("recipe_id") or "").upper()
            if recipe_id not in RECIPES:
                return
            if state["estop"] or state["line_state"] not in {"IDLE", "HOLD"}:
                print(f"[CMD] Odrzucono SET_RECIPE {recipe_id} w stanie {state['line_state']}")
                return
            state["recipe_id"] = recipe_id
            state["batch_size"] = RECIPES[recipe_id]["batch_size"]
            state["batch_fill"] = 0
            cycle_progress_s = 0.0
            set_robots_idle()
            print(f"[CMD] Receptura -> {recipe_id} (paczka {state['batch_size']} szt.)")
            return

        if action == "STOP":
            if not state["estop"] and state["active_fault"] is None:
                state["line_state"] = "HOLD" if has_started else "IDLE"
                set_robots_idle()
                print("[CMD] STOP -> linia wstrzymana")
            return

        if action == "START":
            if state["estop"] or state["active_fault"] is not None:
                print("[CMD] Nie można uruchomić — aktywna blokada awaryjna lub E-STOP")
                return
            has_started = True
            uses_r2 = RECIPES[state["recipe_id"]]["uses_r2"]
            state["line_state"] = "RUN"
            state["r1_state"] = "RUN"
            state["r2_state"] = "RUN" if uses_r2 else "BYPASS"
            state["r3_state"] = "RUN"
            print(f"[CMD] START ({state['recipe_id']})")


def step_simulation() -> dict[str, Any]:
    global cycle_progress_s

    with lock:
        recipe = RECIPES[state["recipe_id"]]
        uses_r2 = recipe["uses_r2"]

        if has_started and state["line_state"] in {"RUN", "HOLD", "FAULT"}:
            state["planned_s"] = round(state["planned_s"] + TICK_S, 2)

        if state["line_state"] == "RUN":
            if (
                state["mag_bottles"] <= 0
                or (uses_r2 and state["mag_caps"] <= 0)
                or state["tank_level_pct"] < recipe["dose_tank_pct"]
            ):
                state["line_state"] = "HOLD"
                set_robots_idle()
                print("[SIM] Brak surowca — linia przeszła w HOLD (użyj REFILL_MAG / REFILL_TANK)")
            else:
                state["runtime_s"] = round(state["runtime_s"] + TICK_S, 2)
                cycle_progress_s += TICK_S

                if cycle_progress_s >= recipe["cycle_s"]:
                    cycle_progress_s -= recipe["cycle_s"]
                    state["mag_bottles"] -= 1
                    if uses_r2:
                        state["mag_caps"] -= 1
                    state["tank_level_pct"] = round(
                        max(0.0, state["tank_level_pct"] - recipe["dose_tank_pct"]), 1
                    )

                    roll = random.random()
                    if roll < recipe["dose_err_prob"]:
                        state["reject_dose"] += 1
                        print("[SIM] Butelka ODRZUT: DOSE_ERR")
                    elif roll < recipe["dose_err_prob"] + recipe["cap_err_prob"]:
                        state["reject_no_cap"] += 1
                        print("[SIM] Butelka ODRZUT: NO_CAP")
                    elif roll < recipe["dose_err_prob"] + recipe["cap_err_prob"] + recipe["label_err_prob"]:
                        state["reject_label"] += 1
                        print("[SIM] Butelka ODRZUT: LABEL_ERR")
                    else:
                        state["bottles_ok"] += 1
                        state["batch_fill"] += 1
                        if state["batch_fill"] >= state["batch_size"]:
                            state["batch_count"] += 1
                            state["batch_fill"] = 0
                            print(f"[SIM] Paczka #{state['batch_count']} gotowa ({state['recipe_id']})")
                        else:
                            print(
                                f"[SIM] Butelka OK ({state['batch_fill']}/{state['batch_size']}) "
                                f"| zbiornik={state['tank_level_pct']}%"
                            )

        return dict(state)


def on_connect(client: mqtt.Client, _userdata: Any, _flags: Any, reason_code: Any, _properties: Any) -> None:
    if reason_code.is_failure:
        print(f"[MQTT] Błąd połączenia: {reason_code}")
        return
    print(f"[MQTT] Połączono z {MQTT_HOST}:{MQTT_PORT}")
    client.publish(TOPIC_STATUS, payload="online", qos=1, retain=True)
    client.subscribe(TOPIC_CMD, qos=1)


def on_message(_client: mqtt.Client, _userdata: Any, msg: mqtt.MQTTMessage) -> None:
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        if isinstance(payload, dict):
            apply_command(payload)
    except Exception as exc:
        print(f"[MQTT] Błędna komenda: {exc}")


def main() -> None:
    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="piu-mock-line-1",
    )
    client.will_set(TOPIC_STATUS, payload="offline", qos=1, retain=True)
    client.on_connect = on_connect
    client.on_message = on_message

    client.connect(MQTT_HOST, MQTT_PORT, keepalive=15)
    client.loop_start()
    print(f"Symulator {LINE_ID} działa (4 Hz). Zatrzymaj przez Ctrl+C.")

    try:
        while True:
            snapshot = step_simulation()
            client.publish(TOPIC_TELEMETRY, payload=json.dumps(snapshot), qos=0)
            time.sleep(TICK_S)
    except KeyboardInterrupt:
        print("\nZamykanie symulatora — publikacja statusu offline...")
    finally:
        info = client.publish(TOPIC_STATUS, payload="offline", qos=1, retain=True)
        info.wait_for_publish(timeout=2.0)
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()