import asyncio
import json
import logging
import os
import time
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import aiomqtt
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("piu-scada")

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://scada:scada_dev_pass@postgres:5432/scada")
MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

LINE_ID = "line-1"
TOPIC_TELEMETRY = f"piu/{LINE_ID}/telemetry"
TOPIC_STATUS = f"piu/{LINE_ID}/status"
TOPIC_CMD = f"piu/{LINE_ID}/cmd"

DB_SAVE_INTERVAL_S = float(os.getenv("TELEMETRY_DB_INTERVAL_S", "0.5"))

RECIPE_NOMINAL_CYCLE_S = {
    "STD": 3.5,
    "MINI": 2.4,
}
ALLOWED_LINE_STATES = {"IDLE", "RUN", "HOLD", "FAULT", "MAINT"}
ALLOWED_MODES = {"AUTO", "MANUAL"}
ALLOWED_RECIPES = {"STD", "MINI"}
ALLOWED_ROBOT_STATES = {"IDLE", "RUN", "BYPASS", "FAULT", "STOPPED"}
ALLOWED_FAULTS = {"FAULT_R1", "FAULT_R2", "FAULT_R3", "JAM_CONV"}
ALLOWED_PACKML_STATES = {
    "UNDEFINED", "OFF", "STOPPED", "STARTING", "IDLE", "SUSPENDED", "EXECUTE",
    "STOPPING", "ABORTING", "ABORTED", "HOLDING", "HELD", "UNHOLDING",
    "SUSPENDING", "UNSUSPENDING", "RESETTING", "CLEARING",
}

MAG_LOW_THRESHOLD = 10
TANK_LOW_THRESHOLD = 20.0
REJECT_STREAK_THRESHOLD = 3


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def serialize_row(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, val in row.items():
        if isinstance(val, datetime):
            out[key] = val.isoformat()
        else:
            out[key] = val
    return out


def compute_oee(
    recipe_id: str,
    bottles_ok: int,
    reject_no_cap: int,
    reject_dose: int,
    reject_label: int,
    planned_s: float,
    runtime_s: float,
) -> dict[str, float | int]:
    bottles_total = bottles_ok + reject_no_cap + reject_dose + reject_label
    nominal_cycle_s = RECIPE_NOMINAL_CYCLE_S.get(recipe_id, 3.5)

    avail = clamp(runtime_s / planned_s, 0.0, 1.0) if planned_s > 0 else 0.0
    perf = (
        clamp((bottles_total * nominal_cycle_s) / runtime_s, 0.0, 1.0)
        if runtime_s > 0
        else 0.0
    )
    qual = clamp(bottles_ok / bottles_total, 0.0, 1.0) if bottles_total > 0 else 1.0
    oee = clamp(avail * perf * qual, 0.0, 1.0)

    return {
        "bottles_total": bottles_total,
        "avail_pct": round(avail * 100.0, 2),
        "perf_pct": round(perf * 100.0, 2),
        "qual_pct": round(qual * 100.0, 2),
        "oee_pct": round(oee * 100.0, 2),
    }


@dataclass
class RuntimeState:
    pool: AsyncConnectionPool | None = None
    mqtt_client: aiomqtt.Client | None = None
    ws_clients: set[WebSocket] = field(default_factory=set)
    latest_telemetry: dict[str, Any] | None = None
    line_online: bool | None = None
    last_db_save_mono: float = 0.0
    mag_low_active: bool = False
    tank_low_active: bool = False
    reject_streak: int = 0
    active_plan: dict[str, Any] | None = None


state = RuntimeState()


class CommandPayload(BaseModel):
    action: str
    mode: str | None = None
    recipe_id: str | None = None
    target: str | None = None
    target_bottles: int | None = None


async def broadcast_ws(message: dict[str, Any]) -> None:
    if not state.ws_clients:
        return
    dead: list[WebSocket] = []
    for ws in list(state.ws_clients):
        try:
            await ws.send_json(message)
        except Exception:
            dead.append(ws)
    for ws in dead:
        state.ws_clients.discard(ws)


async def create_alarm(code: str, severity: str, message: str, line_id: str = LINE_ID) -> dict[str, Any] | None:
    if state.pool is None:
        return None
    async with state.pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                INSERT INTO alarms (line_id, code, severity, message)
                VALUES (%s, %s, %s, %s)
                RETURNING id, ts, line_id, code, severity, message, acknowledged, acknowledged_at
                """,
                (line_id, code, severity, message),
            )
            row = await cur.fetchone()
    if row is None:
        return None
    alarm = serialize_row(row)
    logger.warning("ALARM [%s] %s: %s", alarm["severity"], alarm["code"], alarm["message"])
    await broadcast_ws({"type": "alarm", "data": alarm})
    return alarm


async def save_telemetry(sample: dict[str, Any]) -> None:
    if state.pool is None:
        return
    async with state.pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO telemetry (
                    line_id, line_state, packml_state, packml_state_code, packml_substate,
                    packml_timers_json, mode, estop, recipe_id,
                    r1_state, r2_state, r3_state, active_fault,
                    mag_bottles, mag_caps, tank_level_pct,
                    batch_fill, batch_size, batch_count,
                    bottles_ok, reject_no_cap, reject_dose, reject_label,
                    planned_s, runtime_s,
                    oee_pct, avail_pct, perf_pct, qual_pct
                ) VALUES (
                    %(line_id)s, %(line_state)s, %(packml_state)s, %(packml_state_code)s, %(packml_substate)s,
                    %(packml_timers_json)s::jsonb, %(mode)s, %(estop)s, %(recipe_id)s,
                    %(r1_state)s, %(r2_state)s, %(r3_state)s, %(active_fault)s,
                    %(mag_bottles)s, %(mag_caps)s, %(tank_level_pct)s,
                    %(batch_fill)s, %(batch_size)s, %(batch_count)s,
                    %(bottles_ok)s, %(reject_no_cap)s, %(reject_dose)s, %(reject_label)s,
                    %(planned_s)s, %(runtime_s)s,
                    %(oee_pct)s, %(avail_pct)s, %(perf_pct)s, %(qual_pct)s
                )
                """,
                sample,
            )


def normalize_telemetry(raw: dict[str, Any]) -> dict[str, Any]:
    line_state = str(raw["line_state"]).upper()
    mode = str(raw["mode"]).upper()
    recipe_id = str(raw["recipe_id"]).upper()
    r1_state = str(raw["r1_state"]).upper()
    r2_state = str(raw["r2_state"]).upper()
    r3_state = str(raw["r3_state"]).upper()

    if line_state not in ALLOWED_LINE_STATES:
        raise ValueError(f"Nieprawidłowy line_state: {line_state}")
    if mode not in ALLOWED_MODES:
        raise ValueError(f"Nieprawidłowy mode: {mode}")
    if recipe_id not in ALLOWED_RECIPES:
        raise ValueError(f"Nieprawidłowy recipe_id: {recipe_id}")
    for name, val in (("r1_state", r1_state), ("r2_state", r2_state), ("r3_state", r3_state)):
        if val not in ALLOWED_ROBOT_STATES:
            raise ValueError(f"Nieprawidłowy {name}: {val}")

    fallback_packml = {
        "RUN": "EXECUTE",
        "HOLD": "HELD",
        "FAULT": "ABORTED",
        "IDLE": "IDLE",
        "MAINT": "HELD",
    }[line_state]
    packml_state = str(raw.get("packml_state") or fallback_packml).upper()
    if packml_state not in ALLOWED_PACKML_STATES:
        raise ValueError(f"Nieprawidłowy packml_state: {packml_state}")

    packml_state_code = int(raw.get("packml_state_code") or 0)
    packml_substate = str(raw.get("packml_substate") or "NORMAL").upper()

    raw_timers = raw.get("packml_timers_s")
    packml_timers_s: dict[str, float] = {}
    if isinstance(raw_timers, dict):
        for k, v in raw_timers.items():
            key = str(k).upper()
            if key in ALLOWED_PACKML_STATES:
                packml_timers_s[key] = round(max(0.0, float(v)), 2)

    active_fault_raw = raw.get("active_fault")
    active_fault = str(active_fault_raw).upper() if active_fault_raw else None

    dose_state_raw = raw.get("dose_state")
    dose_state = str(dose_state_raw).upper() if dose_state_raw else None
    if dose_state not in ALLOWED_ROBOT_STATES:
        dose_state = None

    label_state_raw = raw.get("label_state")
    label_state = str(label_state_raw).upper() if label_state_raw else None
    if label_state not in ALLOWED_ROBOT_STATES:
        label_state = None

    conveyor_busy = bool(raw.get("conveyor_busy", True))

    raw_starved = raw.get("starved_stations")
    starved_stations = (
        [str(s).upper() for s in raw_starved if isinstance(s, str)]
        if isinstance(raw_starved, list)
        else []
    )

    bottles_ok = max(0, int(raw["bottles_ok"]))
    reject_no_cap = max(0, int(raw["reject_no_cap"]))
    reject_dose = max(0, int(raw["reject_dose"]))
    reject_label = max(0, int(raw["reject_label"]))
    planned_s = max(0.0, float(raw["planned_s"]))
    runtime_s = max(0.0, float(raw["runtime_s"]))

    kpis = compute_oee(
        recipe_id=recipe_id,
        bottles_ok=bottles_ok,
        reject_no_cap=reject_no_cap,
        reject_dose=reject_dose,
        reject_label=reject_label,
        planned_s=planned_s,
        runtime_s=runtime_s,
    )

    return {
        "line_id": str(raw.get("line_id") or LINE_ID),
        "line_state": line_state,
        "packml_state": packml_state,
        "packml_state_code": packml_state_code,
        "packml_substate": packml_substate,
        "packml_timers_s": packml_timers_s,
        "packml_timers_json": json.dumps(packml_timers_s),
        "mode": mode,
        "estop": bool(raw["estop"]),
        "recipe_id": recipe_id,
        "r1_state": r1_state,
        "r2_state": r2_state,
        "r3_state": r3_state,
        "dose_state": dose_state,
        "label_state": label_state,
        "conveyor_busy": conveyor_busy,
        "starved_stations": starved_stations,
        "active_fault": active_fault,
        "mag_bottles": max(0, int(raw["mag_bottles"])),
        "mag_caps": max(0, int(raw["mag_caps"])),
        "tank_level_pct": round(clamp(float(raw["tank_level_pct"]), 0.0, 100.0), 2),
        "batch_fill": max(0, int(raw["batch_fill"])),
        "batch_size": max(1, int(raw["batch_size"])),
        "batch_count": max(0, int(raw["batch_count"])),
        "bottles_ok": bottles_ok,
        "reject_no_cap": reject_no_cap,
        "reject_dose": reject_dose,
        "reject_label": reject_label,
        "planned_s": round(planned_s, 2),
        "runtime_s": round(runtime_s, 2),
        **kpis,
        "plan_active": bool(raw.get("plan_active", False)),
        "plan_target_bottles": (
            int(raw["plan_target_bottles"])
            if raw.get("plan_target_bottles") is not None
            else None
        ),
        "plan_produced_total": max(0, int(raw.get("plan_produced_total", 0))),
        "plan_completed": bool(raw.get("plan_completed", False)),
        "ts": datetime.now(timezone.utc).isoformat(),
    }


async def evaluate_alarms(prev: dict[str, Any] | None, curr: dict[str, Any]) -> None:
    line_id = curr["line_id"]

    if curr["estop"] and (prev is None or not prev["estop"]):
        await create_alarm("ESTOP_ACTIVE", "CRITICAL", "Aktywowano awaryjne zatrzymanie linii (E-STOP).", line_id)

    fault = curr["active_fault"]
    prev_fault = prev["active_fault"] if prev is not None else None
    if fault and fault != prev_fault:
        labels = {
            "FAULT_R1": "Awaria ramienia R1 (podawanie butelek).",
            "FAULT_R2": "Awaria ramienia R2 (zakręcanie zakrętek).",
            "FAULT_R3": "Awaria ramienia R3 (pakowanie / odrzut).",
            "JAM_CONV": "Zacięcie na strefie przejściowej / przenośniku.",
        }
        await create_alarm(fault, "CRITICAL", labels.get(fault, f"Awaria stanowiska: {fault}"), line_id)

    mag_low = curr["mag_bottles"] <= MAG_LOW_THRESHOLD or curr["mag_caps"] <= MAG_LOW_THRESHOLD
    if mag_low and not state.mag_low_active:
        state.mag_low_active = True
        await create_alarm(
            "MAG_LOW",
            "WARNING",
            f"Niski zapas w podajniku obrotowym (butelki: {curr['mag_bottles']}, zakrętki: {curr['mag_caps']}).",
            line_id,
        )
    elif not mag_low:
        state.mag_low_active = False

    tank_low = curr["tank_level_pct"] <= TANK_LOW_THRESHOLD
    if tank_low and not state.tank_low_active:
        state.tank_low_active = True
        await create_alarm(
            "TANK_LOW",
            "WARNING",
            f"Niski poziom zbiornika dozownika: {curr['tank_level_pct']:.1f}%.",
            line_id,
        )
    elif not tank_low:
        state.tank_low_active = False

    if prev is not None:
        if curr["bottles_total"] < prev["bottles_total"]:
            state.reject_streak = 0
        else:
            prev_rej = prev["reject_no_cap"] + prev["reject_dose"] + prev["reject_label"]
            curr_rej = curr["reject_no_cap"] + curr["reject_dose"] + curr["reject_label"]
            delta_ok = curr["bottles_ok"] - prev["bottles_ok"]
            delta_rej = curr_rej - prev_rej

            if delta_ok > 0:
                state.reject_streak = 0
            elif delta_rej > 0:
                state.reject_streak += delta_rej
                if state.reject_streak >= REJECT_STREAK_THRESHOLD:
                    await create_alarm(
                        "REJECT_STREAK",
                        "WARNING",
                        f"Wykryto serię {state.reject_streak} kolejnych odrzutów.",
                        line_id,
                    )
                    state.reject_streak = 0


async def handle_telemetry_message(payload_text: str) -> None:
    try:
        raw = json.loads(payload_text)
        if not isinstance(raw, dict):
            raise ValueError("Payload telemetrii musi być obiektem JSON.")
        sample = normalize_telemetry(raw)
    except (json.JSONDecodeError, ValueError, KeyError, TypeError) as exc:
        logger.warning("Pominięto nieprawidłową ramkę telemetrii: %s", exc)
        return

    prev = state.latest_telemetry
    state.latest_telemetry = sample

    if sample["plan_active"] and sample["plan_target_bottles"] is not None:
        state.active_plan = {
            "active": True,
            "target_bottles": sample["plan_target_bottles"],
            "produced_total": sample["plan_produced_total"],
            "recipe_id": sample["recipe_id"],
            "completed": sample["plan_completed"],
        }
    elif sample["plan_completed"] and state.active_plan is not None:
        state.active_plan = {
            **state.active_plan,
            "active": False,
            "produced_total": sample["plan_produced_total"],
            "completed": True,
        }

    now_mono = time.monotonic()
    state_changed = prev is None or any(
        prev[k] != sample[k]
        for k in (
            "line_state",
            "packml_state",
            "packml_substate",
            "estop",
            "recipe_id",
            "active_fault",
            "bottles_total",
            "batch_count",
            "plan_active",
            "plan_produced_total",
            "plan_completed",
        )
    )
    if state_changed or (now_mono - state.last_db_save_mono >= DB_SAVE_INTERVAL_S):
        state.last_db_save_mono = now_mono
        try:
            await save_telemetry(sample)
        except Exception as exc:
            logger.error("Błąd zapisu telemetrii do PostgreSQL: %s", exc)

    await evaluate_alarms(prev, sample)
    await broadcast_ws({"type": "telemetry", "data": sample})


async def handle_status_message(payload_text: str) -> None:
    normalized = payload_text.strip().lower().strip('"')
    if normalized not in ("online", "offline"):
        return

    is_online = normalized == "online"
    was_online = state.line_online
    if was_online is is_online:
        return

    state.line_online = is_online
    logger.info("Status linii %s: %s", LINE_ID, normalized)
    await broadcast_ws({"type": "status", "online": is_online})

    if was_online is True and not is_online:
        await create_alarm(
            "LINE_OFFLINE",
            "CRITICAL",
            "Utracono połączenie z symulacją linii (LWT / offline).",
            LINE_ID,
        )


async def mqtt_listener() -> None:
    while True:
        try:
            async with aiomqtt.Client(hostname=MQTT_HOST, port=MQTT_PORT) as client:
                state.mqtt_client = client
                await client.subscribe(TOPIC_TELEMETRY)
                await client.subscribe(TOPIC_STATUS)
                logger.info("Połączono z MQTT %s:%s (subskrypcja %s, %s)", MQTT_HOST, MQTT_PORT, TOPIC_TELEMETRY, TOPIC_STATUS)

                async for message in client.messages:
                    topic = str(message.topic)
                    if isinstance(message.payload, (bytes, bytearray)):
                        text = message.payload.decode("utf-8", errors="replace")
                    else:
                        text = str(message.payload)

                    if topic == TOPIC_TELEMETRY:
                        await handle_telemetry_message(text)
                    elif topic == TOPIC_STATUS:
                        await handle_status_message(text)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Rozłączono z MQTT (%s). Ponowienie za 3 s...", exc)
            await asyncio.sleep(3)
        finally:
            state.mqtt_client = None


def validate_command(raw: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    action = str(raw.get("action") or "").upper().strip()
    if action in {
        "START",
        "STOP",
        "DRAIN_LINE",
        "ESTOP",
        "RESET_ESTOP",
        "RESET_FAULT",
        "REFILL_MAG",
        "REFILL_TANK",
        "RESET_COUNTERS",
    }:
        if action in {"START", "DRAIN_LINE"} and state.latest_telemetry is not None:
            if state.latest_telemetry.get("mode") == "MANUAL":
                return None, f"Akcja {action} jest zablokowana w trybie MANUAL. Przełącz na AUTO."

        if action == "DRAIN_LINE" and state.latest_telemetry is not None:
            if state.latest_telemetry["estop"]:
                return None, "Nie można opróżnić linii podczas aktywnego E-STOP."
            packml_state = state.latest_telemetry.get("packml_state")
            if packml_state in {"ABORTING", "ABORTED", "CLEARING", "STOPPING"}:
                return None, f"Opróżnianie linii zablokowane w stanie {packml_state}."
        return {"action": action}, None

    if action == "SET_MODE":
        mode = str(raw.get("mode") or "").upper().strip()
        if mode not in ALLOWED_MODES:
            return None, f"Nieprawidłowy tryb: {mode} (dozwolone: AUTO, MANUAL)."
        return {"action": "SET_MODE", "mode": mode}, None

    if action == "SET_RECIPE":
        recipe_id = str(raw.get("recipe_id") or "").upper().strip()
        if recipe_id not in ALLOWED_RECIPES:
            return None, f"Nieprawidłowa receptura: {recipe_id} (dozwolone: STD, MINI)."
        if state.latest_telemetry is not None:
            if state.latest_telemetry["estop"]:
                return None, "Nie można zmienić receptury podczas aktywnego E-STOP."
            packml_state = state.latest_telemetry.get("packml_state")
            if packml_state in {"ABORTING", "ABORTED", "CLEARING", "STOPPING", "HOLDING", "UNHOLDING"}:
                return None, f"Zmiana receptury zablokowana w stanie {packml_state}."
            if state.latest_telemetry["line_state"] not in ("IDLE", "HOLD", "RUN"):
                return None, f"Zmiana receptury zablokowana w stanie {state.latest_telemetry['line_state']}."
        return {"action": "SET_RECIPE", "recipe_id": recipe_id}, None

    if action == "INJECT_FAULT":
        target = str(raw.get("target") or "").upper().strip()
        if target not in ALLOWED_FAULTS:
            return None, f"Nieprawidłowy cel awarii: {target} (dozwolone: {', '.join(sorted(ALLOWED_FAULTS))})."
        return {"action": "INJECT_FAULT", "target": target}, None

    if action == "SET_PLAN":
        raw_target = raw.get("target_bottles")
        try:
            target_bottles = int(raw_target)
        except (TypeError, ValueError):
            return None, "Nieprawidłowy target_bottles (wymagana liczba całkowita > 0)."
        if target_bottles <= 0:
            return None, "target_bottles musi być większe od 0."

        recipe_id: str | None = None
        if raw.get("recipe_id") is not None:
            recipe_id = str(raw["recipe_id"]).upper().strip()
            if recipe_id not in ALLOWED_RECIPES:
                return None, f"Nieprawidłowa receptura: {recipe_id} (dozwolone: STD, MINI)."

        if state.latest_telemetry is not None:
            if state.latest_telemetry.get("mode") == "MANUAL":
                return None, "Nie można ustawić planu w trybie MANUAL. Przełącz na AUTO."
            if state.latest_telemetry["estop"]:
                return None, "Nie można ustawić planu podczas aktywnego E-STOP."
            packml_state = state.latest_telemetry.get("packml_state")
            if packml_state in {"ABORTING", "ABORTED", "CLEARING", "STOPPING"}:
                return None, f"Ustawienie planu zablokowane w stanie {packml_state}."

        cmd: dict[str, Any] = {"action": "SET_PLAN", "target_bottles": target_bottles}
        if recipe_id is not None:
            cmd["recipe_id"] = recipe_id
        return cmd, None

    if action == "CLEAR_PLAN":
        return {"action": "CLEAR_PLAN"}, None

    return None, f"Nieznana akcja komendy: {action}"


async def publish_command(cmd: dict[str, Any]) -> str | None:
    if state.mqtt_client is None:
        return "Backend nie jest obecnie połączony z brokerem MQTT."
    try:
        await state.mqtt_client.publish(TOPIC_CMD, payload=json.dumps(cmd), qos=1)
        logger.info("Wysłano komendę MQTT: %s", cmd)
        return None
    except aiomqtt.MqttError as exc:
        logger.error("Błąd publikacji komendy MQTT: %s", exc)
        return "Nie udało się opublikować komendy do brokera MQTT."


@asynccontextmanager
async def lifespan(_: FastAPI):
    pool = AsyncConnectionPool(
        conninfo=DATABASE_URL,
        min_size=1,
        max_size=5,
        open=False,
        kwargs={"autocommit": True},
    )
    await pool.open()
    state.pool = pool
    mqtt_task = asyncio.create_task(mqtt_listener())
    logger.info("Backend PIU-SCADA uruchomiony.")
    try:
        yield
    finally:
        mqtt_task.cancel()
        with suppress(asyncio.CancelledError):
            await mqtt_task
        await pool.close()
        state.pool = None
        logger.info("Backend PIU-SCADA zatrzymany.")


app = FastAPI(title="PIU SCADA Bottling Line API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "mqtt_connected": state.mqtt_client is not None,
        "line_online": bool(state.line_online),
    }


@app.get("/api/telemetry")
async def get_telemetry(limit: int = Query(default=120, ge=1, le=1000)) -> list[dict[str, Any]]:
    if state.pool is None:
        raise HTTPException(status_code=503, detail="Baza danych niedostępna")
    async with state.pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                SELECT
                    id, ts, line_id, line_state, packml_state, packml_state_code,
                    packml_substate, packml_timers_json AS packml_timers_s,
                    mode, estop, recipe_id,
                    r1_state, r2_state, r3_state, active_fault,
                    mag_bottles, mag_caps, tank_level_pct,
                    batch_fill, batch_size, batch_count,
                    bottles_ok, reject_no_cap, reject_dose, reject_label,
                    planned_s, runtime_s,
                    oee_pct, avail_pct, perf_pct, qual_pct
                FROM telemetry
                ORDER BY ts DESC, id DESC
                LIMIT %s
                """,
                (limit,),
            )
            rows = await cur.fetchall()

    result: list[dict[str, Any]] = []
    for row in rows:
        item = serialize_row(row)
        item["bottles_total"] = (
            item["bottles_ok"] + item["reject_no_cap"] + item["reject_dose"] + item["reject_label"]
        )
        result.append(item)
    return result


@app.get("/api/alarms")
async def get_alarms(only_active: bool = Query(default=False)) -> list[dict[str, Any]]:
    if state.pool is None:
        raise HTTPException(status_code=503, detail="Baza danych niedostępna")
    query = """
        SELECT id, ts, line_id, code, severity, message, acknowledged, acknowledged_at
        FROM alarms
    """
    if only_active:
        query += " WHERE acknowledged = FALSE"
    query += " ORDER BY ts DESC, id DESC LIMIT 200"

    async with state.pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(query)
            rows = await cur.fetchall()
    return [serialize_row(row) for row in rows]


@app.post("/api/alarms/{alarm_id}/ack")
async def acknowledge_alarm(alarm_id: int) -> dict[str, Any]:
    if state.pool is None:
        raise HTTPException(status_code=503, detail="Baza danych niedostępna")
    async with state.pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                UPDATE alarms
                SET acknowledged = TRUE, acknowledged_at = NOW()
                WHERE id = %s
                RETURNING id, ts, line_id, code, severity, message, acknowledged, acknowledged_at
                """,
                (alarm_id,),
            )
            row = await cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono alarmu.")

    alarm = serialize_row(row)
    await broadcast_ws({"type": "alarm", "data": alarm})
    return alarm


@app.post("/api/cmd")
async def post_command(payload: CommandPayload) -> dict[str, Any]:
    cmd, err = validate_command(payload.model_dump(exclude_none=True))
    if err or cmd is None:
        raise HTTPException(status_code=409, detail=err or "Nieprawidłowa komenda.")
    pub_err = await publish_command(cmd)
    if pub_err:
        raise HTTPException(status_code=503, detail=pub_err)
    return {"sent": True, "command": cmd}


@app.get("/api/plan")
async def get_plan() -> dict[str, Any]:
    return {
        "plan": state.active_plan,
        "telemetry_plan": (
            {
                "plan_active": state.latest_telemetry.get("plan_active"),
                "plan_target_bottles": state.latest_telemetry.get("plan_target_bottles"),
                "plan_produced_total": state.latest_telemetry.get("plan_produced_total"),
                "plan_completed": state.latest_telemetry.get("plan_completed"),
            }
            if state.latest_telemetry
            else None
        ),
    }


@app.post("/api/plan")
async def set_plan(payload: dict[str, Any]) -> dict[str, Any]:
    cmd, err = validate_command({"action": "SET_PLAN", **payload})
    if err or cmd is None:
        raise HTTPException(status_code=409, detail=err or "Nieprawidłowy plan.")
    pub_err = await publish_command(cmd)
    if pub_err:
        raise HTTPException(status_code=503, detail=pub_err)
    produced = (
        int(state.latest_telemetry.get("plan_produced_total", 0))
        if state.latest_telemetry
        else 0
    )
    state.active_plan = {
        "active": True,
        "target_bottles": cmd["target_bottles"],
        "produced_total": produced,
        "recipe_id": cmd.get("recipe_id")
        or (state.latest_telemetry["recipe_id"] if state.latest_telemetry else "STD"),
        "completed": False,
    }
    await broadcast_ws({"type": "plan", "data": state.active_plan})
    return {"sent": True, "command": cmd, "plan": state.active_plan}


@app.delete("/api/plan")
async def clear_plan() -> dict[str, Any]:
    cmd = {"action": "CLEAR_PLAN"}
    pub_err = await publish_command(cmd)
    if pub_err:
        raise HTTPException(status_code=503, detail=pub_err)
    state.active_plan = None
    await broadcast_ws({"type": "plan", "data": None})
    return {"sent": True, "command": cmd}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    state.ws_clients.add(websocket)
    try:
        if state.line_online is not None:
            await websocket.send_json({"type": "status", "online": state.line_online})
        if state.latest_telemetry is not None:
            await websocket.send_json({"type": "telemetry", "data": state.latest_telemetry})

        while True:
            raw_text = await websocket.receive_text()
            try:
                raw_obj = json.loads(raw_text)
                if not isinstance(raw_obj, dict):
                    raise ValueError("Komenda musi być obiektem JSON.")
            except (json.JSONDecodeError, ValueError):
                await websocket.send_json({"type": "error", "message": "Nieprawidłowy format JSON komendy."})
                continue

            cmd, err = validate_command(raw_obj)
            if err or cmd is None:
                await websocket.send_json({"type": "error", "message": err or "Nieprawidłowa komenda."})
                continue

            pub_err = await publish_command(cmd)
            if pub_err:
                await websocket.send_json({"type": "error", "message": pub_err})
    except WebSocketDisconnect:
        pass
    finally:
        state.ws_clients.discard(websocket)