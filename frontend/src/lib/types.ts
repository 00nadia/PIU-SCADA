export type LineState = 'IDLE' | 'RUN' | 'HOLD' | 'FAULT' | 'MAINT';
export type PackmlState =
	| 'UNDEFINED'
	| 'OFF'
	| 'STOPPED'
	| 'STARTING'
	| 'IDLE'
	| 'SUSPENDED'
	| 'EXECUTE'
	| 'STOPPING'
	| 'ABORTING'
	| 'ABORTED'
	| 'HOLDING'
	| 'HELD'
	| 'UNHOLDING'
	| 'SUSPENDING'
	| 'UNSUSPENDING'
	| 'RESETTING'
	| 'CLEARING';
export type OperatingMode = 'AUTO' | 'MANUAL';
export type RecipeId = 'STD' | 'MINI';
export type RobotState = 'IDLE' | 'RUN' | 'BYPASS' | 'FAULT' | 'STOPPED';
export type AlarmSeverity = 'INFO' | 'WARNING' | 'CRITICAL';
export type ViewMode = 'OPERATOR' | 'DIAGNOSTICS';

export type FaultCode = 'FAULT_R1' | 'FAULT_R2' | 'FAULT_R3' | 'JAM_CONV';

export interface TelemetryData {
	id?: number;
	ts: string;
	line_id: string;
	line_state: LineState;
	mode: OperatingMode;
	estop: boolean;
	recipe_id: RecipeId;
	r1_state: RobotState;
	r2_state: RobotState;
	r3_state: RobotState;
	dose_state?: RobotState | null;
	label_state?: RobotState | null;
	conveyor_busy?: boolean;
	starved_stations?: string[];
	active_fault: FaultCode | null;
	mag_bottles: number;
	mag_caps: number;
	tank_level_pct: number;
	batch_fill: number;
	batch_size: number;
	batch_count: number;
	bottles_ok: number;
	reject_no_cap: number;
	reject_dose: number;
	reject_label: number;
	planned_s: number;
	runtime_s: number;
	oee_pct: number;
	avail_pct: number;
	perf_pct: number;
	qual_pct: number;
	bottles_total: number;
	packml_state?: PackmlState;
	packml_state_code?: number;
	packml_substate?: string;
	packml_timers_s?: Record<string, number>;
	plan_active?: boolean;
	plan_target_bottles?: number | null;
	plan_produced_total?: number;
	plan_completed?: boolean;
}

export interface AlarmItem {
	id: number;
	ts: string;
	line_id: string;
	code: string;
	severity: AlarmSeverity;
	message: string;
	acknowledged: boolean;
	acknowledged_at: string | null;
}

export type RobotCommand =
	| { action: 'START' }
	| { action: 'STOP' }
	| { action: 'ESTOP' }
	| { action: 'RESET_ESTOP' }
	| { action: 'RESET_FAULT' }
	| { action: 'SET_MODE'; mode: OperatingMode }
	| { action: 'SET_RECIPE'; recipe_id: RecipeId }
	| { action: 'REFILL_MAG' }
	| { action: 'REFILL_TANK' }
	| { action: 'RESET_COUNTERS' }
	| { action: 'INJECT_FAULT'; target: FaultCode }
	| { action: 'SET_PLAN'; target_bottles: number; recipe_id?: RecipeId }
	| { action: 'CLEAR_PLAN' }
	| { action: 'DRAIN_LINE' };

export interface CommandLogEntry {
	id: number;
	ts: string;
	source: 'UI' | 'SYSTEM' | 'BŁĄD' | (string & {});
	text: string;
}

export interface PlanState {
	active: boolean;
	target_bottles: number;
	produced_total: number;
	recipe_id: RecipeId;
	completed: boolean;
}

export type WsIncomingMessage =
	| { type: 'telemetry'; data: TelemetryData }
	| { type: 'alarm'; data: AlarmItem }
	| { type: 'status'; online: boolean; line_id?: string }
	| { type: 'error'; message: string }
	| { type: 'plan'; data: PlanState | null };