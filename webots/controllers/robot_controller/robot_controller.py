from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Optional

from controller import Keyboard, Supervisor

import json
import os
import queue
import threading

import paho.mqtt.client as mqtt

WORK_Z = 0.60
SHOULDER_Z = 0.96
L1 = 0.45
L2 = 0.45

R1_BASE = (-1.35, 1.28)
R2_BASE = (0.78, 0.75)
R3_BASE = (0.25, -1.35)

P_PICK = (-1.57, 0.75, WORK_Z)
P_CAP_PICK = (0.78, 1.20, WORK_Z)

S_IN = 0.00
S_DOSE = 0.68
S_CAP = 1.38
S_LABEL = 2.28
S_QC = 2.65
S_OUT = 2.98

P_IN = (-1.13, 0.75, WORK_Z)
P_CAP = (0.25, 0.75, WORK_Z)
P_OUT = (0.25, -0.85, WORK_Z)

OK_CRATE_CENTER = (0.85, -1.35, 0.54)
REJECT_BIN_CENTER = (-0.32, -1.35, 0.06)

WRIST_TO_BOTTLE = 0.18
GRIP_LIFT_Z = 0.99

MIN_BOTTLE_GAP = 0.26
MIN_IN_CLEAR = 0.34

CAROUSEL_MAX_BOTTLES = 50
CAROUSEL_MAX_CAPS = 50
BOTTLE_POOL_SIZE = 24
CONV_SPEED = 0.55
LABEL_TIME_S = 0.65
QC_SCAN_S = 0.30
CHANGEOVER_S = 5.0

TRANSITION_TIMERS = {
    "STARTING": 1.0,
    "HOLDING": 0.6,
    "UNHOLDING": 0.6,
    "SUSPENDING": 0.6,
    "UNSUSPENDING": 0.6,
    "STOPPING": 0.6,
    "ABORTING": 0.4,
    "CLEARING": 0.6,
    "RESETTING": 0.8,
}

PACKML_STATE_CODES = {
    "UNDEFINED": 0,
    "OFF": 1,
    "STOPPED": 2,
    "STARTING": 3,
    "IDLE": 4,
    "SUSPENDED": 5,
    "EXECUTE": 6,
    "STOPPING": 7,
    "ABORTING": 8,
    "ABORTED": 9,
    "HOLDING": 10,
    "HELD": 11,
    "UNHOLDING": 12,
    "SUSPENDING": 13,
    "UNSUSPENDING": 14,
    "RESETTING": 15,
    "CLEARING": 16,
}

PARK_Z = -5.0

RECIPES = {
    "STD": {
        "label": "STD (500 ml, blue)",
        "color": (0.12, 0.48, 0.92),
        "scale": (1.0, 1.0, 1.0),
        "dose_active": True,
        "dose_ml": 500,
        "dose_s": 2.0,
        "tank_use_pct": 4.0,
        "r2_active": True,
        "batch_size": 6,
        "grid": (2, 3),
        "slot_spacing": (0.12, 0.115),
        "nominal_cycle_s": 3.5,
    },
    "MINI": {
        "label": "MINI (250 ml, green)",
        "color": (0.12, 0.72, 0.36),
        "scale": (0.88, 0.88, 0.78),
        "dose_active": True,
        "dose_ml": 250,
        "dose_s": 1.2,
        "tank_use_pct": 2.2,
        "r2_active": False,
        "batch_size": 12,
        "grid": (3, 4),
        "slot_spacing": (0.092, 0.095),
        "nominal_cycle_s": 2.4,
    },
}
RECIPE_ORDER = ["STD", "MINI"]

DEFECT_COLOR = (0.90, 0.14, 0.14)
COL_GREEN = (0.12, 0.85, 0.25)
COL_AMBER = (0.96, 0.68, 0.10)
COL_RED = (0.92, 0.14, 0.14)
COL_CYAN = (0.15, 0.68, 0.96)


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def path_to_xy(s: float) -> tuple[float, float]:
    if s <= S_CAP:
        return (-1.13 + s, 0.75)
    return (0.25, 0.75 - (s - S_CAP))


def solve_2link_ik(
    base_xy: tuple[float, float], target_xyz: tuple[float, float, float]
) -> tuple[float, float, float]:
    dx = target_xyz[0] - base_xy[0]
    dy = target_xyz[1] - base_xy[1]
    yaw = math.atan2(dy, dx)
    r = math.hypot(dx, dy)
    h = target_xyz[2] - SHOULDER_Z

    d_max = L1 + L2 - 0.02
    d_min = abs(L1 - L2) + 0.02
    d = clamp(math.hypot(r, h), d_min, d_max)
    cos_b = clamp((d * d - L1 * L1 - L2 * L2) / (2.0 * L1 * L2), -1.0, 1.0)
    b = -math.acos(cos_b)
    k1 = L1 + L2 * math.cos(b)
    k2 = L2 * math.sin(b)
    a = math.atan2(h, r) - math.atan2(k2, k1)
    return yaw, a, b


def arm_fk_wrist(
    base_xy: tuple[float, float], yaw: float, a: float, b: float
) -> tuple[float, float, float]:
    r = L1 * math.cos(a) + L2 * math.cos(a + b)
    z = SHOULDER_Z + L1 * math.sin(a) + L2 * math.sin(a + b)
    return (
        base_xy[0] + r * math.cos(yaw),
        base_xy[1] + r * math.sin(yaw),
        z,
    )


class ArmRig:
    def __init__(
        self,
        sup: Supervisor,
        prefix: str,
        base_xy: tuple[float, float],
        home_xyz: tuple[float, float, float],
        has_spinner: bool = False,
    ) -> None:
        self.base_xy = base_xy
        self.yaw_node = sup.getFromDef(f"{prefix}_YAW")
        self.shoulder_node = sup.getFromDef(f"{prefix}_SHOULDER")
        self.elbow_node = sup.getFromDef(f"{prefix}_ELBOW")
        self.wrist_node = sup.getFromDef(f"{prefix}_WRIST")
        self.beacon_mat = sup.getFromDef(f"{prefix}_BEACON_MAT")
        self.spinner_node = sup.getFromDef(f"{prefix}_SPINNER") if has_spinner else None
        self.held_cap_node = (
            sup.getFromDef(f"{prefix}_HELD_CAP") if has_spinner else None
        )

        self.home_xyz = home_xyz
        self.pos = list(home_xyz)
        self.yaw, self.a, self.b = solve_2link_ik(base_xy, home_xyz)
        self.spin_angle = 0.0
        self.apply_joints()
        self.set_held_cap(False)

    def move_toward(
        self, target: tuple[float, float, float], speed: float, dt: float
    ) -> bool:
        dx = target[0] - self.pos[0]
        dy = target[1] - self.pos[1]
        dz = target[2] - self.pos[2]
        dist = math.sqrt(dx * dx + dy * dy + dz * dz)
        step = speed * dt
        if dist <= step or dist < 1e-4:
            self.pos = [target[0], target[1], target[2]]
            reached = True
        else:
            k = step / dist
            self.pos[0] += dx * k
            self.pos[1] += dy * k
            self.pos[2] += dz * k
            reached = False
        self.yaw, self.a, self.b = solve_2link_ik(self.base_xy, tuple(self.pos))
        self.apply_joints()
        return reached

    def wrist_world_pos(self) -> tuple[float, float, float]:
        return arm_fk_wrist(self.base_xy, self.yaw, self.a, self.b)

    def spin_capper(self, rate: float, dt: float) -> None:
        if self.spinner_node is not None:
            self.spin_angle += rate * dt
            self.spinner_node.getField("rotation").setSFRotation(
                [0.0, 0.0, 1.0, self.spin_angle]
            )

    def set_held_cap(self, visible: bool) -> None:
        if self.held_cap_node is not None:
            f = self.held_cap_node.getField("scale")
            if f is not None:
                s = 1.0 if visible else 0.001
                f.setSFVec3f([s, s, s])

    def apply_joints(self) -> None:
        self.yaw_node.getField("rotation").setSFRotation([0.0, 0.0, 1.0, self.yaw])
        self.shoulder_node.getField("rotation").setSFRotation([0.0, 1.0, 0.0, -self.a])
        self.elbow_node.getField("rotation").setSFRotation([0.0, 1.0, 0.0, -self.b])
        self.wrist_node.getField("rotation").setSFRotation(
            [0.0, 1.0, 0.0, self.a + self.b]
        )

    def set_beacon(
        self, color: tuple[float, float, float], intensity: float = 1.2
    ) -> None:
        if self.beacon_mat is not None:
            self.beacon_mat.getField("baseColor").setSFColor(list(color))
            self.beacon_mat.getField("emissiveColor").setSFColor(list(color))
            self.beacon_mat.getField("emissiveIntensity").setSFFloat(intensity)


@dataclass
class Bottle:
    idx: int
    pose_node: object
    mat_node: object
    cap_node: object
    label_node: object
    stage: str = "POOL"
    s: float = 0.0
    x: float = 0.0
    y: float = 0.0
    z: float = PARK_Z
    recipe_id: str = "STD"
    defect: Optional[str] = None
    capped: bool = False
    labeled: bool = False
    qc_checked: bool = False
    qc_rejected: bool = False
    slot_idx: int = -1

    def park(self) -> None:
        self.stage = "POOL"
        self.s = 0.0
        self.defect = None
        self.capped = False
        self.labeled = False
        self.qc_checked = False
        self.qc_rejected = False
        self.slot_idx = -1
        self.x, self.y, self.z = 0.0, 0.0, PARK_Z
        self.set_transform(0.0, 0.0, PARK_Z, (1.0, 1.0, 1.0))
        self.set_cap_visible(False)
        self.set_label_visible(False)

    def set_transform(
        self,
        x: float,
        y: float,
        z: float,
        scale: Optional[tuple[float, float, float]] = None,
    ) -> None:
        self.x, self.y, self.z = x, y, z
        self.pose_node.getField("translation").setSFVec3f([x, y, z])
        if scale is not None:
            f = self.pose_node.getField("scale")
            if f is not None:
                f.setSFVec3f(list(scale))

    def set_color(self, rgb: tuple[float, float, float]) -> None:
        self.mat_node.getField("baseColor").setSFColor(list(rgb))

    def set_cap_visible(self, visible: bool) -> None:
        self.capped = visible
        f = self.cap_node.getField("scale")
        if f is not None:
            s = 1.0 if visible else 0.001
            f.setSFVec3f([s, s, s])

    def set_label_visible(self, visible: bool) -> None:
        self.labeled = visible
        f = self.label_node.getField("scale")
        if f is not None:
            s = 1.0 if visible else 0.001
            f.setSFVec3f([s, s, s])


CONVEYOR_STAGES = (
    "CONV_TO_DOSE",
    "DOSING",
    "CONV_TO_CAP",
    "CAPPING",
    "CONV_TO_LABEL",
    "LABELING",
    "CONV_TO_QC",
    "QC_CHECK",
    "CONV_TO_OUT",
    "WAIT_R3",
)


class ScadaMqttBridge:
    def __init__(self, line_id: str = "line-1") -> None:
        self.host = os.getenv("MQTT_HOST", "localhost")
        self.port = int(os.getenv("MQTT_PORT", "1883"))
        self.topic_telemetry = f"piu/{line_id}/telemetry"
        self.topic_status = f"piu/{line_id}/status"
        self.topic_cmd = f"piu/{line_id}/cmd"
        self.commands: queue.Queue[dict] = queue.Queue()
        self._stop = threading.Event()

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.client.will_set(self.topic_status, payload="offline", qos=1, retain=True)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=10)

        threading.Thread(target=self._connect_loop, daemon=True).start()

    def _connect_loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.client.connect(self.host, self.port, keepalive=30)
                self.client.loop_forever()
            except Exception as exc:
                print(f"[MQTT] Connect retry: {exc}")
                self._stop.wait(3.0)

    def _on_connect(
        self, client, userdata, flags, reason_code, properties=None
    ) -> None:
        client.publish(self.topic_status, payload="online", qos=1, retain=True)
        client.subscribe(self.topic_cmd, qos=1)
        print(f"[MQTT] Connected to {self.host}:{self.port}")

    def _on_message(self, client, userdata, msg) -> None:
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
            if isinstance(payload, dict):
                self.commands.put(payload)
        except Exception as exc:
            print(f"[MQTT] Bad cmd payload: {exc}")

    def publish_telemetry(self, telemetry: dict) -> None:
        if self.client.is_connected():
            self.client.publish(
                self.topic_telemetry, json.dumps(telemetry), qos=0, retain=True
            )

    def close(self) -> None:
        self._stop.set()
        try:
            self.client.publish(
                self.topic_status, payload="offline", qos=1, retain=True
            )
            self.client.disconnect()
        except Exception:
            pass


class ProductionLineController:
    def __init__(self) -> None:
        self.sup = Supervisor()
        self.timestep = int(self.sup.getBasicTimeStep())
        self.kb = Keyboard()
        self.kb.enable(self.timestep)

        self.carousel_disc = self.sup.getFromDef("CAROUSEL_DISC")
        self.carousel_bottles = [
            self.sup.getFromDef(f"CAROUSEL_BOTTLE_{i}") for i in range(6)
        ]
        self.carousel_bottle_mats = [
            self.sup.getFromDef(f"CAROUSEL_BOTTLE_{i}_MAT") for i in range(6)
        ]
        self.caps_carousel_disc = self.sup.getFromDef("CAPS_CAROUSEL_DISC")
        self.cap_stocks = [self.sup.getFromDef(f"CAP_STOCK_{i}") for i in range(6)]

        self.tank_liquid = self.sup.getFromDef("TANK_LIQUID")
        self.tank_liquid_mat = self.sup.getFromDef("TANK_LIQUID_MAT")
        self.dose_lamp_mat = self.sup.getFromDef("DOSE_LAMP_MAT")
        self.labeler_lamp_mat = self.sup.getFromDef("LABELER_LAMP_MAT")
        self.labeler_reel = self.sup.getFromDef("LABELER_REEL")
        self.qc_lamp_mat = self.sup.getFromDef("QC_LAMP_MAT")
        self.qc_beam_mat = self.sup.getFromDef("QC_BEAM_MAT")

        self.tower_green = self.sup.getFromDef("TOWER_GREEN_MAT")
        self.tower_amber = self.sup.getFromDef("TOWER_AMBER_MAT")
        self.tower_red = self.sup.getFromDef("TOWER_RED_MAT")

        self.r1 = ArmRig(self.sup, "R1", R1_BASE, (-1.35, 0.85, 1.04))
        self.r2 = ArmRig(self.sup, "R2", R2_BASE, (0.78, 1.08, 1.24), has_spinner=True)
        self.r3 = ArmRig(self.sup, "R3", R3_BASE, (0.25, -1.06, 1.06))

        self.pool = [
            Bottle(
                idx=i,
                pose_node=self.sup.getFromDef(f"BOTTLE_{i}"),
                mat_node=self.sup.getFromDef(f"BOTTLE_{i}_MAT"),
                cap_node=self.sup.getFromDef(f"BOTTLE_{i}_CAP"),
                label_node=self.sup.getFromDef(f"BOTTLE_{i}_LABEL"),
            )
            for i in range(BOTTLE_POOL_SIZE)
        ]
        for b in self.pool:
            b.park()

        self.packml_state = "IDLE"
        self.line_state = "IDLE"
        self.mode = "AUTO"
        self.estop_active = False
        self.active_fault: Optional[str] = None
        self.recipe_id = "STD"

        self._transition_timer = 0.0
        self._post_transition_state: Optional[str] = None
        self._pending_reset = False
        self.packml_timers_s: dict[str, float] = {
            k: 0.0 for k in PACKML_STATE_CODES if k != "UNDEFINED"
        }

        self.mag_bottles = CAROUSEL_MAX_BOTTLES
        self.mag_caps = CAROUSEL_MAX_CAPS
        self.tank_level_pct = 100.0
        self.batch_fill = 0
        self.batch_count = 0
        self.bottles_ok = 0
        self.reject_no_cap = 0
        self.reject_dose = 0
        self.reject_label = 0
        self.planned_s = 0.0
        self.runtime_s = 0.0

        self.r1_starved = False
        self.r2_starved = False
        self.dose_starved = False
        self.last_counter_reset_ts: Optional[float] = None
        self.plan_dispatched_total = 0

        self.carousel_angle = 0.0
        self.caps_carousel_angle = 0.0
        self.reel_angle = 0.0
        self.force_next_defect = False
        self.crate_bottles: list[Bottle] = []
        self.reject_bottles: list[Bottle] = []

        self.r1_phase = "IDLE"
        self.r1_bottle: Optional[Bottle] = None
        self.r1_carrying = False

        self.dose_bottle: Optional[Bottle] = None
        self.dose_timer = 0.0

        self.r2_phase = "IDLE"
        self.r2_bottle: Optional[Bottle] = None
        self.r2_timer = 0.0

        self.label_bottle: Optional[Bottle] = None
        self.label_timer = 0.0

        self.qc_bottle: Optional[Bottle] = None
        self.qc_timer = 0.0
        self.qc_last_result = "IDLE"
        self.qc_flash_timer = 0.0

        self.r3_phase = "IDLE"
        self.r3_bottle: Optional[Bottle] = None
        self.r3_carrying = False

        self.pending_recipe_id: Optional[str] = None
        self.changeover_phase: Optional[str] = None
        self.changeover_timer = 0.0
        self.resume_after_changeover = True
        self.manual_draining = False

        self.plan_active = False
        self.plan_target_bottles: Optional[int] = None
        self.plan_baseline_total = 0
        self.plan_produced_total = 0
        self.plan_draining = False
        self.plan_completed = False

        self.last_hud_update = -1.0
        self.sim_time = 0.0

        self.last_telemetry_pub = -1.0
        self.mqtt = ScadaMqttBridge(line_id="line-1")

        self._apply_recipe_visuals()
        self._update_lights()
        self._update_hud(force=True)
        self._sync_legacy_line_state()
        print("[PIU-SCADA] L-shaped Webots standalone controller ready.")
        print(
            "[KEYS] SPACE=Run/Hold | R=Change Recipe (drain + 5s) | E=E-STOP | "
            "1/2/3=Fault R1/R2/R3 | C=Clear Fault | M=Refill Mag | T=Refill Tank | D=Force Defect"
        )

    def _total_bottles_processed(self) -> int:
        return (
            self.bottles_ok + self.reject_no_cap + self.reject_dose + self.reject_label
        )

    def set_production_plan(
        self, target_bottles: Optional[int], recipe_id: Optional[str] = None
    ) -> None:
        if target_bottles is not None and target_bottles > 0 and self.mode == "MANUAL":
            print("[CMD] SET_PLAN blocked — switch to AUTO mode")
            return
        if recipe_id and recipe_id in RECIPES and recipe_id != self.recipe_id:
            self.set_recipe(recipe_id)
        if target_bottles is None or target_bottles <= 0:
            self.plan_active = False
            self.plan_target_bottles = None
            self.plan_dispatched_total = 0
            self.plan_draining = False
            self.plan_completed = False
            print("[PLAN] Cleared")
            return
        self.plan_active = True
        self.plan_target_bottles = int(target_bottles)
        self.plan_baseline_total = self._total_bottles_processed()
        self.plan_dispatched_total = 0
        self.plan_produced_total = 0
        self.plan_draining = False
        self.plan_completed = False
        print(f"[PLAN] Active -> target={self.plan_target_bottles} total bottles")

    def _plan_can_dispatch_more(self) -> bool:
        if not self.plan_active or self.plan_target_bottles is None:
            return True
        return self.plan_dispatched_total < self.plan_target_bottles

    def _step_production_plan(self) -> None:
        if not self.plan_active or self.plan_target_bottles is None:
            return
        curr_total = self._total_bottles_processed()
        if curr_total < self.plan_baseline_total:
            self.plan_baseline_total = curr_total
        self.plan_produced_total = max(0, curr_total - self.plan_baseline_total)

        if (
            not self.plan_draining
            and self.plan_dispatched_total >= self.plan_target_bottles
        ):
            self.plan_draining = True
            print(
                f"[PLAN] Dispatch limit reached ({self.plan_dispatched_total}/{self.plan_target_bottles}) -> draining"
            )

        if self.plan_draining and not self._has_active_bottles():
            self._dispatch_batch(partial=True)
            self.plan_active = False
            self.plan_draining = False
            self.plan_completed = True
            if self.packml_state == "EXECUTE":
                self._enter_packml_state(
                    "HOLDING", next_state="HELD", reason="plan completed"
                )
            print(
                f"[PLAN] Completed ({self.plan_produced_total}/{self.plan_target_bottles})"
            )

    def _sync_legacy_line_state(self) -> None:
        mapping = {
            "EXECUTE": "RUN",
            "STARTING": "RUN",
            "UNHOLDING": "RUN",
            "UNSUSPENDING": "RUN",
            "HOLDING": "HOLD",
            "HELD": "HOLD",
            "SUSPENDING": "HOLD",
            "SUSPENDED": "HOLD",
            "STOPPING": "HOLD",
            "STOPPED": "IDLE",
            "IDLE": "IDLE",
            "RESETTING": "IDLE",
            "CLEARING": "IDLE",
            "ABORTING": "FAULT",
            "ABORTED": "FAULT",
            "OFF": "IDLE",
        }
        self.line_state = mapping.get(self.packml_state, "IDLE")

    def _enter_packml_state(
        self, state: str, next_state: Optional[str] = None, reason: str = ""
    ) -> None:
        if self.packml_state == state and next_state is None:
            return
        prev = self.packml_state
        self.packml_state = state
        self._post_transition_state = next_state
        self._transition_timer = TRANSITION_TIMERS.get(state, 0.0)
        self._sync_legacy_line_state()
        suffix = f" ({reason})" if reason else ""
        if prev != state:
            print(f"[PACKML] {prev} -> {state}{suffix}")

    def _enter_aborting(self, reason: str) -> None:
        if self.packml_state in ("ABORTING", "ABORTED"):
            self._sync_legacy_line_state()
            return
        self._pending_reset = False
        self.changeover_phase = None
        self.pending_recipe_id = None
        self.manual_draining = False
        self._enter_packml_state("ABORTING", next_state="ABORTED", reason=reason)

    def _step_packml_transitions(self, dt: float) -> None:
        self.packml_timers_s[self.packml_state] = (
            self.packml_timers_s.get(self.packml_state, 0.0) + dt
        )

        if self.estop_active or self.active_fault is not None:
            if self.packml_state not in ("ABORTING", "ABORTED"):
                self._enter_aborting(
                    "ESTOP" if self.estop_active else str(self.active_fault)
                )
            elif self.packml_state == "ABORTING":
                self._transition_timer -= dt
                if self._transition_timer <= 0.0:
                    self._enter_packml_state("ABORTED")
            return

        if self._post_transition_state is not None:
            self._transition_timer -= dt
            if self._transition_timer <= 0.0:
                target = self._post_transition_state
                self._post_transition_state = None
                self._enter_packml_state(target)
                if target == "STARTING" and self._pending_reset:
                    self._pending_reset = False
                    self._enter_packml_state("EXECUTE", reason="reset+start complete")

        if self.changeover_phase == "CHANGEOVER":
            if self.packml_state not in ("SUSPENDING", "SUSPENDED"):
                self._enter_packml_state("SUSPENDED", reason="changeover pause")
        elif self.changeover_phase == "DRAINING":
            if self.packml_state not in ("SUSPENDING", "EXECUTE"):
                self._enter_packml_state("EXECUTE", reason="draining")

    def start(self) -> None:
        if self.mode == "MANUAL":
            print("[CMD] START blocked — switch to AUTO mode")
            return
        if self.estop_active or self.active_fault:
            print("[CMD] START blocked — active fault/ESTOP")
            return
        if self.changeover_phase == "CHANGEOVER":
            self.resume_after_changeover = True
            print("[CMD] START queued — will resume after changeover")
            return
        if self.packml_state in ("IDLE", "STOPPED"):
            self._enter_packml_state(
                "RESETTING", next_state="STARTING", reason="CMD START"
            )
            self._pending_reset = True
        elif self.packml_state == "HELD":
            self._enter_packml_state(
                "UNHOLDING", next_state="EXECUTE", reason="CMD START"
            )
        elif self.packml_state == "SUSPENDED":
            self._enter_packml_state(
                "UNSUSPENDING", next_state="EXECUTE", reason="CMD START"
            )
        print(f"[CMD] START -> {self.packml_state}")

    def stop(self) -> None:
        self.manual_draining = False
        if self.estop_active or self.active_fault:
            return
        if self.packml_state == "EXECUTE":
            self._enter_packml_state("HOLDING", next_state="HELD", reason="CMD STOP")
            print("[CMD] STOP -> HOLDING/HELD")

    def drain_line(self) -> None:
        if self.mode == "MANUAL":
            print("[CMD] DRAIN_LINE blocked — switch to AUTO mode")
            return
        if self.estop_active or self.active_fault:
            print("[CMD] DRAIN_LINE blocked — active fault/ESTOP")
            return
        if self.changeover_phase == "CHANGEOVER":
            print("[CMD] DRAIN_LINE blocked — changeover in progress")
            return
        if not self._has_active_bottles():
            print("[CMD] DRAIN_LINE — line already empty")
            return
        self.manual_draining = True
        if self.packml_state in ("IDLE", "STOPPED"):
            self._enter_packml_state(
                "RESETTING", next_state="STARTING", reason="DRAIN_LINE"
            )
            self._pending_reset = True
        elif self.packml_state == "HELD":
            self._enter_packml_state(
                "UNHOLDING", next_state="EXECUTE", reason="DRAIN_LINE"
            )
        elif self.packml_state == "SUSPENDED":
            self._enter_packml_state(
                "UNSUSPENDING", next_state="EXECUTE", reason="DRAIN_LINE"
            )
        print("[CMD] DRAIN_LINE -> draining active bottles")

    def trigger_estop(self) -> None:
        self.estop_active = True
        self._enter_aborting("ESTOP ACTIVE")
        print("[CMD] ESTOP ACTIVE")

    def reset_estop(self) -> None:
        if self.estop_active:
            self.estop_active = False
            print("[CMD] RESET_ESTOP")
            if self.active_fault is None and self.packml_state == "ABORTED":
                self._enter_packml_state(
                    "CLEARING", next_state="STOPPED", reason="ESTOP cleared"
                )

    def inject_fault(self, fault_code: str) -> None:
        if fault_code in ("FAULT_R1", "FAULT_R2", "FAULT_R3", "JAM_CONV"):
            self.active_fault = fault_code
            self._enter_aborting(fault_code)
            print(f"[CMD] INJECT_FAULT -> {fault_code}")

    def reset_fault(self) -> None:
        if self.active_fault:
            print(f"[CMD] RESET_FAULT ({self.active_fault})")
            self.active_fault = None
            if not self.estop_active and self.packml_state == "ABORTED":
                self._enter_packml_state(
                    "CLEARING", next_state="STOPPED", reason="fault cleared"
                )

    def _has_active_bottles(self) -> bool:
        if (
            self.r1_phase != "IDLE"
            or self.r2_phase != "IDLE"
            or self.r3_phase != "IDLE"
        ):
            return True
        if (
            self.dose_bottle is not None
            or self.label_bottle is not None
            or self.qc_bottle is not None
        ):
            return True
        return any(
            b.stage in CONVEYOR_STAGES or b.stage in ("R1_CARRY", "R3_CARRY")
            for b in self.pool
        )

    def set_recipe(self, recipe_id: str) -> bool:
        if recipe_id not in RECIPES:
            return False
        if self.estop_active or self.active_fault:
            print(f"[CMD] SET_RECIPE({recipe_id}) blocked — clear fault/ESTOP first!")
            return False
        if recipe_id == self.recipe_id:
            if self.changeover_phase == "DRAINING":
                self.pending_recipe_id = None
                self.changeover_phase = None
                self._enter_packml_state(
                    "EXECUTE" if self.resume_after_changeover else "HELD",
                    reason="changeover cancelled",
                )
                print(f"[CHANGEOVER] Cancelled — staying on {self.recipe_id}")
                return True
            return False

        if self.changeover_phase is None:
            self.resume_after_changeover = self.packml_state in (
                "EXECUTE",
                "STARTING",
                "UNHOLDING",
                "UNSUSPENDING",
            )
        self.pending_recipe_id = recipe_id

        if self._has_active_bottles():
            self.changeover_phase = "DRAINING"
            self._enter_packml_state("EXECUTE", reason="draining for changeover")
            print(
                f"[CHANGEOVER] Draining line for recipe switch: "
                f"{self.recipe_id} -> {recipe_id}"
            )
        else:
            self.changeover_phase = "CHANGEOVER"
            self.changeover_timer = CHANGEOVER_S
            self._enter_packml_state(
                "SUSPENDING", next_state="SUSPENDED", reason="changeover start"
            )
            self._dispatch_batch(partial=True)
            print(
                f"[CHANGEOVER] Line empty — {CHANGEOVER_S:.1f}s changeover: "
                f"{self.recipe_id} -> {recipe_id}"
            )
        return True

    def refill_mag(self) -> None:
        self.mag_bottles = CAROUSEL_MAX_BOTTLES
        self.mag_caps = CAROUSEL_MAX_CAPS
        self.r1_starved = False
        self.r2_starved = False
        print("[CMD] REFILL_MAG -> 50/50")

    def refill_tank(self) -> None:
        self.tank_level_pct = 100.0
        self.dose_starved = False
        print("[CMD] REFILL_TANK -> 100%")

    def reset_counters(self) -> None:
        self.batch_fill = 0
        self.batch_count = 0
        self.bottles_ok = 0
        self.reject_no_cap = 0
        self.reject_dose = 0
        self.reject_label = 0
        self._clear_crate()
        for b in list(self.reject_bottles):
            b.park()
        self.reject_bottles.clear()
        self.last_counter_reset_ts = self.sim_time
        print("[CMD] RESET_COUNTERS -> ok/reject/batch counters cleared")

    def get_telemetry(self) -> dict:
        recipe = RECIPES[self.recipe_id]
        r1_busy = self.r1_bottle is not None or self.r1_phase != "IDLE"
        r2_busy = self.r2_bottle is not None or self.r2_phase != "IDLE"
        r3_busy = self.r3_bottle is not None or self.r3_phase != "IDLE"
        dose_busy = self.dose_bottle is not None
        label_busy = self.label_bottle is not None

        r1_state = (
            "FAULT"
            if self.active_fault == "FAULT_R1"
            else (
                "STOPPED"
                if self.r1_starved
                else ("RUN" if (self.line_state == "RUN" and r1_busy) else "IDLE")
            )
        )
        r2_state = (
            "FAULT"
            if self.active_fault == "FAULT_R2"
            else (
                "STOPPED"
                if self.r2_starved
                else (
                    "BYPASS"
                    if not recipe["r2_active"]
                    else ("RUN" if (self.line_state == "RUN" and r2_busy) else "IDLE")
                )
            )
        )
        r3_state = (
            "FAULT"
            if self.active_fault == "FAULT_R3"
            else ("RUN" if (self.line_state == "RUN" and r3_busy) else "IDLE")
        )
        dose_state = (
            "STOPPED"
            if self.dose_starved
            else ("RUN" if (self.line_state == "RUN" and dose_busy) else "IDLE")
        )
        label_state = (
            "FAULT"
            if self.active_fault == "JAM_CONV"
            else ("RUN" if (self.line_state == "RUN" and label_busy) else "IDLE")
        )
        starved_stations = [
            name
            for name, flag in (
                ("R1", self.r1_starved),
                ("R2", self.r2_starved),
                ("DOSER", self.dose_starved),
            )
            if flag
        ]
        return {
            "line_id": "line-1",
            "line_state": self.line_state,
            "mode": self.mode,
            "estop": self.estop_active,
            "recipe_id": self.recipe_id,
            "r1_state": r1_state,
            "r2_state": r2_state,
            "r3_state": r3_state,
            "dose_state": dose_state,
            "label_state": label_state,
            "conveyor_busy": self._has_active_bottles(),
            "starved_stations": starved_stations,
            "active_fault": self.active_fault,
            "mag_bottles": self.mag_bottles,
            "mag_caps": self.mag_caps,
            "tank_level_pct": round(self.tank_level_pct, 1),
            "batch_fill": self.batch_fill,
            "batch_size": recipe["batch_size"],
            "batch_count": self.batch_count,
            "bottles_ok": self.bottles_ok,
            "reject_no_cap": self.reject_no_cap,
            "reject_dose": self.reject_dose,
            "reject_label": self.reject_label,
            "planned_s": round(self.planned_s, 1),
            "runtime_s": round(self.runtime_s, 1),
            "packml_state": self.packml_state,
            "packml_state_code": PACKML_STATE_CODES.get(self.packml_state, 0),
            "packml_substate": (
                "DRAINING"
                if (self.changeover_phase == "DRAINING" or self.manual_draining)
                else (self.changeover_phase or "NORMAL")
            ),
            "packml_timers_s": {
                k: round(v, 1) for k, v in self.packml_timers_s.items() if v > 0.0
            },
            "plan_active": self.plan_active,
            "plan_target_bottles": self.plan_target_bottles,
            "plan_produced_total": self.plan_produced_total,
            "plan_completed": self.plan_completed,
            "plan_dispatched_total": self.plan_dispatched_total,
        }

    def _recipe(self) -> dict:
        return RECIPES[self.recipe_id]

    def _acquire_bottle(self) -> Optional[Bottle]:
        for b in self.pool:
            if b.stage == "POOL":
                rec = self._recipe()
                b.recipe_id = self.recipe_id
                b.defect = None
                b.qc_checked = False
                b.qc_rejected = False
                b.s = S_IN
                b.set_cap_visible(False)
                b.set_label_visible(False)
                b.set_color(rec["color"])
                b.set_transform(P_PICK[0], P_PICK[1], P_PICK[2], rec["scale"])
                return b
        return None

    def _clear_crate(self) -> None:
        for b in self.crate_bottles:
            b.park()
        self.crate_bottles.clear()

    def _crate_slot_pos(self, slot_idx: int) -> tuple[float, float, float]:
        rec = self._recipe()
        rows, cols = rec["grid"]
        dy, dx = rec["slot_spacing"]
        r = slot_idx // cols
        c = slot_idx % cols
        x = OK_CRATE_CENTER[0] + (c - (cols - 1) / 2.0) * dx
        y = OK_CRATE_CENTER[1] + ((rows - 1) / 2.0 - r) * dy
        return (x, y, OK_CRATE_CENTER[2])

    def _apply_recipe_visuals(self) -> None:
        color = self._recipe()["color"]
        for mat in self.carousel_bottle_mats:
            if mat is not None:
                mat.getField("baseColor").setSFColor(list(color))
        if self.tank_liquid_mat is not None:
            liq_col = color if self._recipe()["dose_active"] else (0.75, 0.78, 0.82)
            self.tank_liquid_mat.getField("baseColor").setSFColor(list(liq_col))

    def _update_carousels_visuals(self, dt: float) -> None:
        if self.packml_state == "EXECUTE" and self.changeover_phase != "CHANGEOVER":
            self.carousel_angle += 0.55 * dt
            self.carousel_disc.getField("rotation").setSFRotation(
                [0.0, 0.0, 1.0, self.carousel_angle]
            )
            self.caps_carousel_angle -= 0.45 * dt
            self.caps_carousel_disc.getField("rotation").setSFRotation(
                [0.0, 0.0, 1.0, self.caps_carousel_angle]
            )

        vis_bottles = (
            min(6, math.ceil(self.mag_bottles / 8.0)) if self.mag_bottles > 0 else 0
        )
        scale = self._recipe()["scale"]
        for i, node in enumerate(self.carousel_bottles):
            if node is not None:
                f = node.getField("scale")
                if f is not None:
                    f.setSFVec3f(
                        list(scale if i < vis_bottles else (0.001, 0.001, 0.001))
                    )

        vis_caps = min(6, math.ceil(self.mag_caps / 8.0)) if self.mag_caps > 0 else 0
        for i, node in enumerate(self.cap_stocks):
            if node is not None:
                f = node.getField("scale")
                if f is not None:
                    s = 0.999 if i < vis_caps else 0.001
                    f.setSFVec3f([s, s, s])

    def _update_station_lamps(self, dt: float) -> None:
        lvl = clamp(self.tank_level_pct / 100.0, 0.02, 1.0)
        self.tank_liquid.getField("scale").setSFVec3f([1.0, 1.0, lvl])

        dosing_now = (
            self.dose_bottle is not None
            and self.packml_state == "EXECUTE"
            and not self.dose_starved
        )
        self.dose_lamp_mat.getField("emissiveIntensity").setSFFloat(
            1.8 if dosing_now else 0.12
        )

        labeling_now = self.label_bottle is not None and self.packml_state == "EXECUTE"
        self.labeler_lamp_mat.getField("emissiveIntensity").setSFFloat(
            1.8 if labeling_now else 0.12
        )
        if labeling_now:
            self.reel_angle += 3.2 * dt
            self.labeler_reel.getField("rotation").setSFRotation(
                [0.0, 0.0, 1.0, self.reel_angle]
            )

        if self.qc_flash_timer > 0.0:
            self.qc_flash_timer = max(0.0, self.qc_flash_timer - dt)
            if self.qc_flash_timer == 0.0 and self.qc_bottle is None:
                self.qc_last_result = "IDLE"

        if self.qc_last_result == "NG":
            qc_col = COL_RED
            lamp_i, beam_i = 2.0, 1.6
        elif self.qc_last_result == "OK":
            qc_col = COL_GREEN
            lamp_i, beam_i = 1.8, 1.2
        elif self.qc_bottle is not None:
            qc_col = COL_AMBER
            lamp_i, beam_i = 1.6, 1.4
        else:
            qc_col = COL_CYAN
            lamp_i, beam_i = 0.3, 0.5

        for mat, intensity in ((self.qc_lamp_mat, lamp_i), (self.qc_beam_mat, beam_i)):
            if mat is not None:
                mat.getField("baseColor").setSFColor(list(qc_col))
                mat.getField("emissiveColor").setSFColor(list(qc_col))
                mat.getField("emissiveIntensity").setSFFloat(intensity)

    def _update_lights(self) -> None:
        is_fault = self.packml_state in ("ABORTING", "ABORTED")
        is_run = (
            self.packml_state == "EXECUTE" and self.changeover_phase != "CHANGEOVER"
        )
        self.tower_green.getField("emissiveIntensity").setSFFloat(
            1.6 if is_run else 0.08
        )
        self.tower_amber.getField("emissiveIntensity").setSFFloat(
            1.6 if (not is_run and not is_fault) else 0.08
        )
        self.tower_red.getField("emissiveIntensity").setSFFloat(
            1.8 if is_fault else 0.08
        )

        def beacon_for(
            fault_name: str, starved: bool = False, bypass: bool = False
        ) -> tuple[float, float, float]:
            if self.estop_active or self.active_fault == fault_name:
                return COL_RED
            if starved:
                return COL_AMBER
            if bypass:
                return COL_CYAN
            if self.packml_state == "EXECUTE":
                return COL_GREEN
            return COL_AMBER

        self.r1.set_beacon(beacon_for("FAULT_R1", starved=self.r1_starved))
        self.r2.set_beacon(
            beacon_for(
                "FAULT_R2",
                starved=self.r2_starved,
                bypass=not self._recipe()["r2_active"],
            )
        )
        self.r3.set_beacon(beacon_for("FAULT_R3"))

    def _poll_keyboard(self) -> None:
        while True:
            key = self.kb.getKey()
            if key == -1:
                break
            if key == ord(" "):
                if self.line_state == "RUN":
                    self.stop()
                else:
                    self.start()
            elif key == ord("R"):
                base_recipe = self.pending_recipe_id or self.recipe_id
                idx = (RECIPE_ORDER.index(base_recipe) + 1) % len(RECIPE_ORDER)
                self.set_recipe(RECIPE_ORDER[idx])
            elif key == ord("E"):
                if self.estop_active:
                    self.reset_estop()
                else:
                    self.trigger_estop()
            elif key == ord("1"):
                self.inject_fault("FAULT_R1")
            elif key == ord("2"):
                self.inject_fault("FAULT_R2")
            elif key == ord("3"):
                self.inject_fault("FAULT_R3")
            elif key == ord("C"):
                self.reset_fault()
            elif key == ord("M"):
                self.refill_mag()
            elif key == ord("T"):
                self.refill_tank()
            elif key == ord("D"):
                self.force_next_defect = True
                print("[DEMO] Next bottle will be flagged defective.")

    def _conveyor_entry_clear(self) -> bool:
        for b in self.pool:
            if b.stage in CONVEYOR_STAGES and b.s < MIN_IN_CLEAR:
                return False
        return True

    def _mark_defect(self, b: Bottle, reason: str) -> None:
        b.defect = reason

    def _step_r1(self, dt: float) -> None:
        if self.mag_bottles <= 0 and self.r1_phase == "IDLE" and not self.r1_carrying:
            self.r1_starved = True
            self.r1.move_toward(self.r1.home_xyz, 0.75, dt)
            return
        if self.mag_bottles > 0:
            self.r1_starved = False

        if self.r1_phase == "IDLE":
            if (
                self.changeover_phase is None
                and not self.plan_draining
                and not self.manual_draining
                and self._plan_can_dispatch_more()
                and self.mag_bottles > 0
                and self._conveyor_entry_clear()
            ):
                self.r1_phase = "GO_PICK_ABOVE"
            else:
                self.r1.move_toward(self.r1.home_xyz, 0.85, dt)
        elif self.r1_phase == "GO_PICK_ABOVE":
            if self.r1.move_toward((P_PICK[0], P_PICK[1], GRIP_LIFT_Z), 0.95, dt):
                self.r1_phase = "PICK_DOWN"
        elif self.r1_phase == "PICK_DOWN":
            if self.r1.move_toward(
                (P_PICK[0], P_PICK[1], P_PICK[2] + WRIST_TO_BOTTLE), 0.85, dt
            ):
                b = self._acquire_bottle()
                if b is not None:
                    self.mag_bottles -= 1
                    if self.plan_active:
                        self.plan_dispatched_total += 1
                    b.stage = "R1_CARRY"
                    self.r1_bottle = b
                    self.r1_carrying = True
                    self.r1_phase = "LIFT"
                else:
                    self.r1_phase = "IDLE"
        elif self.r1_phase == "LIFT":
            if self.r1.move_toward((P_PICK[0], P_PICK[1], GRIP_LIFT_Z), 0.95, dt):
                self.r1_phase = "TO_IN_ABOVE"
        elif self.r1_phase == "TO_IN_ABOVE":
            if self.r1.move_toward((P_IN[0], P_IN[1], GRIP_LIFT_Z), 1.0, dt):
                self.r1_phase = "PLACE_DOWN"
        elif self.r1_phase == "PLACE_DOWN":
            if self.r1.move_toward(
                (P_IN[0], P_IN[1], P_IN[2] + WRIST_TO_BOTTLE), 0.85, dt
            ):
                if self.r1_bottle is not None:
                    self.r1_bottle.s = S_IN
                    self.r1_bottle.set_transform(P_IN[0], P_IN[1], P_IN[2])
                    self.r1_bottle.stage = "CONV_TO_DOSE"
                    self.r1_bottle = None
                self.r1_carrying = False
                self.r1_phase = "RETURN_UP"
        elif self.r1_phase == "RETURN_UP":
            if self.r1.move_toward((P_IN[0], P_IN[1], GRIP_LIFT_Z), 0.95, dt):
                self.r1_phase = "IDLE"

        if self.r1_carrying and self.r1_bottle is not None:
            wx, wy, wz = self.r1.wrist_world_pos()
            self.r1_bottle.set_transform(wx, wy, wz - WRIST_TO_BOTTLE)

    def _step_conveyor_and_stations(self, dt: float) -> None:
        rec = self._recipe()
        active = sorted(
            (b for b in self.pool if b.stage in CONVEYOR_STAGES),
            key=lambda b: b.s,
            reverse=True,
        )

        prev_s: Optional[float] = None
        for b in active:
            max_allowed_s = S_OUT if prev_s is None else (prev_s - MIN_BOTTLE_GAP)

            if b.stage == "CONV_TO_DOSE":
                target_s = min(S_DOSE, max_allowed_s)
                b.s = min(target_s, b.s + CONV_SPEED * dt)
                if abs(b.s - S_DOSE) < 1e-3 and self.dose_bottle is None:
                    if rec["dose_active"]:
                        if self.tank_level_pct <= 0.5:
                            self.dose_starved = True
                            x, y = path_to_xy(b.s)
                            b.set_transform(x, y, WORK_Z)
                            prev_s = b.s
                            continue
                        self.dose_starved = False
                        b.stage = "DOSING"
                        self.dose_bottle = b
                        self.dose_timer = rec["dose_s"]
                    else:
                        self.dose_starved = False
                        b.stage = "CONV_TO_CAP"

            elif b.stage == "DOSING":
                self.dose_timer -= dt
                if self.tank_level_pct > 0.0:
                    rate = rec["tank_use_pct"] / max(rec["dose_s"], 0.1)
                    self.tank_level_pct = max(0.0, self.tank_level_pct - rate * dt)
                if self.dose_timer <= 0.0:
                    if (
                        self.tank_level_pct <= 0.5
                        or (self.force_next_defect and random.random() < 0.35)
                        or random.random() < 0.04
                    ):
                        self._mark_defect(b, "DOSE_ERR")
                        self.force_next_defect = False
                    b.stage = "CONV_TO_CAP"
                    self.dose_bottle = None

            elif b.stage == "CONV_TO_CAP":
                target_s = min(S_CAP, max_allowed_s)
                b.s = min(target_s, b.s + CONV_SPEED * dt)
                if abs(b.s - S_CAP) < 1e-3 and self.r2_bottle is None:
                    if rec["r2_active"]:
                        if self.mag_caps <= 0:
                            self.r2_starved = True
                            x, y = path_to_xy(b.s)
                            b.set_transform(x, y, WORK_Z)
                            prev_s = b.s
                            continue
                        self.r2_starved = False
                        b.stage = "CAPPING"
                        self.r2_bottle = b
                        self.r2_phase = "CAP_PICK_ABOVE"
                    else:
                        self.r2_starved = False
                        b.stage = "CONV_TO_LABEL"

            elif b.stage == "CONV_TO_LABEL":
                target_s = min(S_LABEL, max_allowed_s)
                b.s = min(target_s, b.s + CONV_SPEED * dt)
                if abs(b.s - S_LABEL) < 1e-3 and self.label_bottle is None:
                    b.stage = "LABELING"
                    self.label_bottle = b
                    self.label_timer = LABEL_TIME_S

            elif b.stage == "LABELING":
                self.label_timer -= dt
                if self.label_timer <= 0.0:
                    label_err = (
                        self.force_next_defect and b.defect is None
                    ) or random.random() < 0.05
                    if label_err and b.defect is None:
                        self._mark_defect(b, "LABEL_ERR")
                        b.set_label_visible(False)
                        self.force_next_defect = False
                    else:
                        b.set_label_visible(True)
                    b.stage = "CONV_TO_QC"
                    self.label_bottle = None

            elif b.stage == "CONV_TO_QC":
                target_s = min(S_QC, max_allowed_s)
                b.s = min(target_s, b.s + CONV_SPEED * dt)
                if abs(b.s - S_QC) < 1e-3 and self.qc_bottle is None:
                    b.stage = "QC_CHECK"
                    self.qc_bottle = b
                    self.qc_timer = QC_SCAN_S

            elif b.stage == "QC_CHECK":
                self.qc_timer -= dt
                if self.qc_timer <= 0.0:
                    b.qc_checked = True
                    if b.defect is not None:
                        b.qc_rejected = True
                        b.set_color(DEFECT_COLOR)
                        self.qc_last_result = "NG"
                        print(f"[QC] REJECT detected: {b.defect}")
                    else:
                        b.qc_rejected = False
                        self.qc_last_result = "OK"
                    self.qc_flash_timer = 0.70
                    b.stage = "CONV_TO_OUT"
                    self.qc_bottle = None

            elif b.stage == "CONV_TO_OUT":
                target_s = min(S_OUT, max_allowed_s)
                b.s = min(target_s, b.s + CONV_SPEED * dt)
                if abs(b.s - S_OUT) < 1e-3:
                    b.stage = "WAIT_R3"

            x, y = path_to_xy(b.s)
            b.set_transform(x, y, WORK_Z)
            prev_s = b.s

    def _step_r2(self, dt: float) -> None:
        if not self._recipe()["r2_active"]:
            self.r2_starved = False
            self.r2.set_held_cap(False)
            self.r2.move_toward(self.r2.home_xyz, 0.75, dt)
            return

        if self.mag_caps <= 0 and self.r2_bottle is None:
            self.r2_starved = True
            self.r2.set_held_cap(False)
            self.r2.move_toward(self.r2.home_xyz, 0.75, dt)
            return
        if self.mag_caps > 0:
            self.r2_starved = False

        if self.r2_bottle is None:
            self.r2.set_held_cap(False)
            self.r2.move_toward(self.r2.home_xyz, 0.85, dt)
            return

        cap_press_z = WORK_Z + 0.205 * self._recipe()["scale"][2] + 0.128
        cap_pick_z = WORK_Z + 0.068 + 0.128

        if self.r2_phase == "NO_CAP_SKIP":
            if self.r2_bottle.defect is None:
                self._mark_defect(self.r2_bottle, "NO_CAP")
            self.r2_bottle.stage = "CONV_TO_LABEL"
            self.r2_bottle = None
            self.r2_phase = "IDLE"

        elif self.r2_phase == "CAP_PICK_ABOVE":
            if self.r2.move_toward((P_CAP_PICK[0], P_CAP_PICK[1], 1.15), 1.0, dt):
                self.r2_phase = "CAP_PICK_DOWN"

        elif self.r2_phase == "CAP_PICK_DOWN":
            if self.r2.move_toward((P_CAP_PICK[0], P_CAP_PICK[1], cap_pick_z), 0.9, dt):
                if self.mag_caps > 0:
                    self.mag_caps -= 1
                    self.r2.set_held_cap(True)
                    self.r2_phase = "CAP_LIFT"
                else:
                    self.r2_phase = "NO_CAP_SKIP"

        elif self.r2_phase == "CAP_LIFT":
            if self.r2.move_toward((P_CAP_PICK[0], P_CAP_PICK[1], 1.18), 1.0, dt):
                self.r2_phase = "TO_BOTTLE_ABOVE"

        elif self.r2_phase == "TO_BOTTLE_ABOVE":
            if self.r2.move_toward((P_CAP[0], P_CAP[1], 1.18), 1.05, dt):
                self.r2_phase = "DOWN"

        elif self.r2_phase == "DOWN":
            if self.r2.move_toward((P_CAP[0], P_CAP[1], cap_press_z), 0.85, dt):
                self.r2_timer = 0.65
                self.r2_phase = "SPIN"

        elif self.r2_phase == "SPIN":
            self.r2.spin_capper(9.5, dt)
            self.r2_timer -= dt
            if self.r2_timer <= 0.0:
                b = self.r2_bottle
                self.r2.set_held_cap(False)
                no_cap_err = random.random() < 0.05
                if no_cap_err and b.defect is None:
                    self._mark_defect(b, "NO_CAP")
                else:
                    b.set_cap_visible(True)
                self.r2_phase = "UP"

        elif self.r2_phase == "UP":
            if self.r2.move_toward((P_CAP[0], P_CAP[1], 1.18), 0.9, dt):
                if self.r2_bottle is not None:
                    self.r2_bottle.stage = "CONV_TO_LABEL"
                    self.r2_bottle = None
                self.r2_phase = "IDLE"

    def _step_r3(self, dt: float) -> None:
        if self.r3_phase == "IDLE":
            ready = next((b for b in self.pool if b.stage == "WAIT_R3"), None)
            if ready is not None:
                self.r3_bottle = ready
                self.r3_carrying = False
                self.r3_phase = "GO_PICK_ABOVE"
            else:
                self.r3.move_toward(self.r3.home_xyz, 0.85, dt)

        elif self.r3_phase == "GO_PICK_ABOVE":
            if self.r3.move_toward((P_OUT[0], P_OUT[1], GRIP_LIFT_Z), 1.0, dt):
                self.r3_phase = "PICK_DOWN"

        elif self.r3_phase == "PICK_DOWN":
            if self.r3.move_toward(
                (P_OUT[0], P_OUT[1], P_OUT[2] + WRIST_TO_BOTTLE), 0.9, dt
            ):
                if self.r3_bottle is not None:
                    self.r3_bottle.stage = "R3_CARRY"
                    self.r3_carrying = True
                self.r3_phase = "LIFT"

        elif self.r3_phase == "LIFT":
            if self.r3.move_toward((P_OUT[0], P_OUT[1], GRIP_LIFT_Z), 1.0, dt):
                self.r3_phase = "TO_DROP_ABOVE"

        elif self.r3_phase == "TO_DROP_ABOVE":
            if self.r3_bottle is not None and self.r3_bottle.qc_rejected:
                tx, ty = REJECT_BIN_CENTER[0], REJECT_BIN_CENTER[1]
            else:
                tx, ty = OK_CRATE_CENTER[0], OK_CRATE_CENTER[1]
            if self.r3.move_toward((tx, ty, GRIP_LIFT_Z), 1.05, dt):
                self.r3_phase = "DROP_DOWN"

        elif self.r3_phase == "DROP_DOWN":
            b = self.r3_bottle
            if b is not None and b.qc_rejected:
                target = (REJECT_BIN_CENTER[0], REJECT_BIN_CENTER[1], 0.72)
            else:
                target = (
                    OK_CRATE_CENTER[0],
                    OK_CRATE_CENTER[1],
                    OK_CRATE_CENTER[2] + WRIST_TO_BOTTLE + 0.06,
                )
            if self.r3.move_toward(target, 0.9, dt):
                self.r3_carrying = False
                self.r3_bottle = None
                if b is not None:
                    if b.qc_rejected:
                        self._place_in_reject_bin(b)
                    else:
                        self._place_in_ok_crate(b)
                self.r3_phase = "RETURN_UP"

        elif self.r3_phase == "RETURN_UP":
            if self.r3.move_toward(
                (self.r3.pos[0], self.r3.pos[1], GRIP_LIFT_Z), 1.0, dt
            ):
                self.r3_phase = "IDLE"

        if self.r3_carrying and self.r3_bottle is not None:
            wx, wy, wz = self.r3.wrist_world_pos()
            self.r3_bottle.set_transform(wx, wy, wz - WRIST_TO_BOTTLE)

    def _dispatch_batch(self, partial: bool = False) -> None:
        if self.batch_fill <= 0:
            self._clear_crate()
            return
        self.batch_count += 1
        batch_size = self._recipe()["batch_size"]
        if partial and self.batch_fill < batch_size:
            print(
                f"[BATCH] Dispatched partial batch #{self.batch_count} "
                f"({self.recipe_id}, {self.batch_fill}/{batch_size})"
            )
        else:
            print(f"[BATCH] Completed batch #{self.batch_count} ({self.recipe_id})")
        self._clear_crate()
        self.batch_fill = 0

    def _place_in_ok_crate(self, b: Bottle) -> None:
        slot = self.batch_fill
        sx, sy, sz = self._crate_slot_pos(slot)
        b.stage = "CRATE"
        b.slot_idx = slot
        b.set_transform(sx, sy, sz)
        self.crate_bottles.append(b)
        self.bottles_ok += 1
        self.batch_fill += 1
        if self.batch_fill >= self._recipe()["batch_size"]:
            self._dispatch_batch(partial=False)

    def _place_in_reject_bin(self, b: Bottle) -> None:
        reason = b.defect or "LABEL_ERR"
        if reason == "NO_CAP":
            self.reject_no_cap += 1
        elif reason == "DOSE_ERR":
            self.reject_dose += 1
        else:
            self.reject_label += 1

        if len(self.reject_bottles) >= 4:
            oldest = self.reject_bottles.pop(0)
            oldest.park()

        idx = len(self.reject_bottles)
        ox = REJECT_BIN_CENTER[0] + (-0.09 if idx % 2 == 0 else 0.09)
        oy = REJECT_BIN_CENTER[1] + (-0.07 if idx < 2 else 0.07)
        b.stage = "REJECTED"
        b.set_transform(ox, oy, REJECT_BIN_CENTER[2])
        self.reject_bottles.append(b)
        print(f"[REJECT] Reason={reason}")

    def _update_hud(self, force: bool = False) -> None:
        if not force and (self.sim_time - self.last_hud_update) < 0.25:
            return
        self.last_hud_update = self.sim_time
        t = self.get_telemetry()
        fault_txt = "ESTOP" if t["estop"] else (t["active_fault"] or "none")
        rejects = t["reject_no_cap"] + t["reject_dose"] + t["reject_label"]
        if self.changeover_phase == "DRAINING":
            state_txt = f"DRAINING -> {self.pending_recipe_id}"
        elif self.changeover_phase == "CHANGEOVER":
            state_txt = (
                f"CHANGEOVER -> {self.pending_recipe_id} ({self.changeover_timer:.1f}s)"
            )
        else:
            state_txt = t["line_state"]
        hud = (
            f"PIU-SCADA | {state_txt} | Recipe: {t['recipe_id']} | Fault: {fault_txt}\n"
            f"MAG Bottles: {t['mag_bottles']}  Caps: {t['mag_caps']}  Tank: {t['tank_level_pct']:.0f}%\n"
            f"OK: {t['bottles_ok']}  Rejects: {rejects} (cap:{t['reject_no_cap']} dose:{t['reject_dose']} lbl:{t['reject_label']})\n"
            f"Batch: {t['batch_fill']}/{t['batch_size']}  Completed: {t['batch_count']}"
        )
        color = (
            0xFF3333
            if (t["estop"] or t["active_fault"])
            else (
                0xB86B00
                if self.changeover_phase is not None
                else (0x181C22 if t["line_state"] == "RUN" else 0x8A5200)
            )
        )
        self.sup.setLabel(0, hud, 0.02, 0.02, 0.065, color, 0.0, "Lucida Console")
        keys_hud = "[SPACE] Run/Hold  [R] Change Recipe  [E] E-STOP  [1/2/3] Fault  [C] Reset  [M] Mag  [T] Tank  [D] Defect"
        self.sup.setLabel(
            1, keys_hud, 0.02, 0.94, 0.048, 0x22262E, 0.0, "Lucida Console"
        )

    def run(self) -> None:
        dt = self.timestep / 1000.0
        try:
            while self.sup.step(self.timestep) != -1:
                self.sim_time += dt
                self._drain_mqtt_commands()
                self._poll_keyboard()
                self._step_packml_transitions(dt)

                if (
                    self.changeover_phase == "CHANGEOVER"
                    and not self.estop_active
                    and not self.active_fault
                ):
                    self.planned_s += dt
                    self.changeover_timer -= dt
                    self.r1.move_toward(self.r1.home_xyz, 0.7, dt)
                    self.r2.move_toward(self.r2.home_xyz, 0.7, dt)
                    self.r3.move_toward(self.r3.home_xyz, 0.7, dt)
                    if self.changeover_timer <= 0.0:
                        self.recipe_id = self.pending_recipe_id
                        self.pending_recipe_id = None
                        self.changeover_phase = None
                        self.changeover_timer = 0.0
                        self._apply_recipe_visuals()
                        resume = "EXECUTE" if self.resume_after_changeover else "HELD"
                        self._enter_packml_state(
                            "UNSUSPENDING",
                            next_state=resume,
                            reason="changeover complete",
                        )
                        print(
                            f"[CHANGEOVER] Complete -> active recipe: "
                            f"{self.recipe_id} ({RECIPES[self.recipe_id]['label']})"
                        )
                elif self.packml_state == "EXECUTE":
                    self.planned_s += dt
                    self.runtime_s += dt
                    self._step_r1(dt)
                    self._step_conveyor_and_stations(dt)
                    self._step_r2(dt)
                    self._step_r3(dt)
                    self._step_production_plan()
                    if self.manual_draining and not self._has_active_bottles():
                        self.manual_draining = False
                        self._dispatch_batch(partial=True)
                        self._enter_packml_state(
                            "HOLDING", next_state="HELD", reason="manual drain complete"
                        )
                        print("[DRAIN] Line drained -> HOLDING/HELD")
                    if (
                        self.changeover_phase == "DRAINING"
                        and not self._has_active_bottles()
                    ):
                        self.changeover_phase = "CHANGEOVER"
                        self.changeover_timer = CHANGEOVER_S
                        self._enter_packml_state(
                            "SUSPENDING", next_state="SUSPENDED", reason="line drained"
                        )
                        self._dispatch_batch(partial=True)
                        print(
                            f"[CHANGEOVER] Line drained — {CHANGEOVER_S:.1f}s changeover: "
                            f"{self.recipe_id} -> {self.pending_recipe_id}"
                        )
                elif self.packml_state in (
                    "HELD",
                    "SUSPENDED",
                    "HOLDING",
                    "SUSPENDING",
                    "UNHOLDING",
                    "UNSUSPENDING",
                ):
                    self.planned_s += dt

                self._update_carousels_visuals(dt)
                self._update_station_lamps(dt)
                self._update_lights()
                self._update_hud()

                if (self.sim_time - self.last_telemetry_pub) >= 0.5:
                    self.last_telemetry_pub = self.sim_time
                    self.mqtt.publish_telemetry(self.get_telemetry())
        finally:
            self.mqtt.close()

    def _drain_mqtt_commands(self) -> None:
        while True:
            try:
                cmd = self.mqtt.commands.get_nowait()
            except queue.Empty:
                break

            action = str(cmd.get("action") or "").upper().strip()
            if action == "START":
                self.start()
            elif action == "STOP":
                self.stop()
            elif action == "SET_MODE":
                mode = str(cmd.get("mode") or "").upper().strip()
                if mode in ("AUTO", "MANUAL") and mode != self.mode:
                    self.mode = mode
                    print(f"[CMD] SET_MODE -> {self.mode}")
                    if self.mode == "MANUAL" and self.packml_state == "EXECUTE":
                        self.manual_draining = False
                        self._enter_packml_state(
                            "HOLDING", next_state="HELD", reason="switched to MANUAL"
                        )
            elif action == "SET_RECIPE":
                recipe_id = str(cmd.get("recipe_id") or "").upper().strip()
                self.set_recipe(recipe_id)
            elif action == "ESTOP":
                self.trigger_estop()
            elif action == "RESET_ESTOP":
                self.reset_estop()
            elif action == "INJECT_FAULT":
                target = str(cmd.get("target") or "").upper().strip()
                if target in ("FAULT_R1", "FAULT_R2", "FAULT_R3"):
                    self.inject_fault(target)
                elif target == "JAM_CONV":
                    self.inject_fault("JAM_CONV")
            elif action == "RESET_FAULT":
                self.reset_fault()
            elif action == "REFILL_MAG":
                self.refill_mag()
            elif action == "REFILL_TANK":
                self.refill_tank()
            elif action == "RESET_COUNTERS":
                self.reset_counters()
            elif action == "SET_PLAN":
                raw_target = cmd.get("target_bottles")
                target = int(raw_target) if raw_target is not None else None
                recipe = str(cmd.get("recipe_id") or "").upper().strip() or None
                self.set_production_plan(target, recipe)
            elif action == "CLEAR_PLAN":
                self.set_production_plan(None)
            elif action == "DRAIN_LINE":
                self.drain_line()


if __name__ == "__main__":
    ProductionLineController().run()
