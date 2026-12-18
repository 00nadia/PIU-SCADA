# Kontrakt komunikacji — Linia rozlewnicza PIU-SCADA

Identyfikator linii: `line-1`

## 1. Kanały

| Kanał | Kierunek | Opis |
| --- | --- | --- |
| `MQTT piu/line-1/telemetry` | Webots / mock → Backend (~2–5 Hz) | Bieżący stan linii, robotów, zapasów i liczników (JSON) |
| `MQTT piu/line-1/status` | Webots / mock → Backend (retained + LWT) | `"online"` lub `"offline"` (wykrycie rozłączenia symulacji) |
| `MQTT piu/line-1/cmd` | Backend → Webots / mock | Komendy sterujące w formacie JSON |
| `WS ws://localhost:8000/ws` | Backend ↔ Frontend | Do frontu: `telemetry`, `alarm`, `status`; z frontu: komendy JSON jak na MQTT |
| `REST GET /health` | Backend → Frontend | `{"status": "ok"}` |
| `REST GET /api/telemetry?limit=120` | Backend → Frontend | Ostatnie próbki z tabeli `telemetry` |
| `REST GET /api/alarms?only_active=false` | Backend → Frontend | Lista alarmów z tabeli `alarms` |
| `REST POST /api/alarms/{id}/ack` | Frontend → Backend | Potwierdzenie alarmu (`acknowledged = true`) |

## 2. Payload telemetrii (`piu/line-1/telemetry`)

Webots wysyła wyłącznie surowe liczniki i czasy (bez OEE — OEE wylicza backend):

```json
{
  "line_id": "line-1",
  "line_state": "RUN",
  "mode": "AUTO",
  "estop": false,
  "recipe_id": "STD",
  "r1_state": "RUN",
  "r2_state": "RUN",
  "r3_state": "RUN",
  "active_fault": null,
  "mag_bottles": 42,
  "mag_caps": 38,
  "tank_level_pct": 76.5,
  "batch_fill": 3,
  "batch_size": 6,
  "batch_count": 4,
  "bottles_ok": 27,
  "reject_no_cap": 1,
  "reject_dose": 1,
  "reject_label": 0,
  "planned_s": 140.0,
  "runtime_s": 112.5
}
```

Dozwolone wartości:
- `line_state`: `IDLE` | `RUN` | `HOLD` | `FAULT` | `MAINT`
- `mode`: `AUTO` | `MANUAL`
- `recipe_id`: `STD` | `MINI`
- `r1_state`, `r2_state`, `r3_state`: `IDLE` | `RUN` | `BYPASS` | `FAULT`
- `active_fault`: `null` | `FAULT_R1` | `FAULT_R2` | `FAULT_R3` | `JAM_CONV`

## 3. Receptury

Zmiana receptury jest dozwolona wyłącznie w stanie `IDLE` lub `HOLD` (zablokowana podczas `RUN`, `FAULT` oraz aktywnego `estop`).

| `recipe_id` | Opis | Dawka | Ramię 2 (zakrętka) | `batch_size` | Nominalny czas cyklu |
| --- | --- | --- | --- | --- | --- |
| `STD` | Standardowa (niebieska, 500 ml) | 500 ml (2.0 s) | `RUN` | 6 szt. (2×3) | 3.5 s |
| `MINI` | OPEN / MINI (zielona, 250 ml) | 250 ml (1.2 s) | `BYPASS` | 12 szt. (3×4) | 2.4 s |

*(Opcjonalny tryb `TEST` / `EMPTY` bez dozowania i zakrętki może zostać dopisany później.)*

## 4. Komendy (`piu/line-1/cmd` oraz WS Frontend → Backend)

- `{"action": "START"}`
- `{"action": "STOP"}`
- `{"action": "ESTOP"}`
- `{"action": "RESET_ESTOP"}`
- `{"action": "RESET_FAULT"}`
- `{"action": "SET_MODE", "mode": "AUTO"}` (`AUTO` | `MANUAL`)
- `{"action": "SET_RECIPE", "recipe_id": "STD"}` (`STD` | `MINI`)
- `{"action": "REFILL_MAG"}` (uzupełnia zapas butelek i zakrętek w podajniku)
- `{"action": "REFILL_TANK"}` (uzupełnia poziom zbiornika dozownika do 100%)
- `{"action": "INJECT_FAULT", "target": "FAULT_R2"}` *(opcjonalne pod testy/obronę: `FAULT_R1` | `FAULT_R2` | `FAULT_R3` | `JAM_CONV`)*

## 5. Wyliczanie OEE i kody alarmów (po stronie backendu)

- `bottles_total = bottles_ok + reject_no_cap + reject_dose + reject_label`
- `avail_pct = clamp((runtime_s / planned_s) * 100, 0, 100)` (jeśli `planned_s > 0`, inaczej `0.0`)
- `perf_pct = clamp((bottles_total * nominal_cycle_s / runtime_s) * 100, 0, 100)` (jeśli `runtime_s > 0`, inaczej `0.0`)
- `qual_pct = clamp((bottles_ok / bottles_total) * 100, 0, 100)` (jeśli `bottles_total > 0`, inaczej `100.0`)
- `oee_pct = round((avail_pct / 100) * (perf_pct / 100) * (qual_pct / 100) * 100, 2)`

Kody alarmów w tabeli `alarms`:
- `CRITICAL`: `ESTOP_ACTIVE`, `FAULT_R1`, `FAULT_R2`, `FAULT_R3`, `JAM_CONV`, `LINE_OFFLINE`
- `WARNING`: `MAG_LOW` (`mag_bottles <= 10` lub `mag_caps <= 10`), `TANK_LOW` (`tank_level_pct <= 20`), `REJECT_STREAK` (3 kolejne odrzuty)

## 6. Ramki WebSocket (Backend → Frontend)

- `{"type": "telemetry", "data": { ...pola z MQTT, "bottles_total": 29, "oee_pct": 78.4, "avail_pct": 80.36, "perf_pct": 100.0, "qual_pct": 93.1, "ts": "2026-12-18T14:00:00Z" }}`
- `{"type": "alarm", "data": { "id": 1, "ts": "...", "line_id": "line-1", "code": "FAULT_R2", "severity": "CRITICAL", "message": "...", "acknowledged": false, "acknowledged_at": null }}`
- `{"type": "status", "online": true}`