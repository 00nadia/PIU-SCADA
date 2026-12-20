import { API_URL, RECIPE_META, THRESHOLDS, WS_URL } from './config';
import type {
	AlarmItem,
	CommandLogEntry,
	FaultCode,
	RecipeId,
	RobotCommand,
	RobotState,
	TelemetryData,
	ViewMode,
	WsIncomingMessage
} from './types';

const HISTORY_LIMIT = 80;

export interface ToastMessage {
	id: number;
	tone: 'info' | 'warn' | 'error';
	text: string;
}

const PACKML_TRANSITION_STATES = new Set([
	'STARTING',
	'HOLDING',
	'UNHOLDING',
	'SUSPENDING',
	'UNSUSPENDING',
	'STOPPING',
	'ABORTING',
	'CLEARING',
	'RESETTING'
]);

const RECIPE_BLOCKED_PACKML = new Set([
	'ABORTING',
	'ABORTED',
	'CLEARING',
	'STOPPING',
	'HOLDING',
	'UNHOLDING'
]);

class ScadaStore {
	wsConnected = $state(false);
	lineOnline = $state(false);
	viewMode = $state<ViewMode>('OPERATOR');
	drawerOpen = $state(false);
	errorBanner = $state<string | null>(null);
	toast = $state<ToastMessage | null>(null);

	telemetry = $state<TelemetryData | null>(null);
	history = $state<TelemetryData[]>([]);
	alarms = $state<AlarmItem[]>([]);
	commandLog = $state<CommandLogEntry[]>([]);

	private socket: WebSocket | null = null;
	private nextLogId = 1;
	private nextToastId = 1;
	private toastTimer: ReturnType<typeof setTimeout> | null = null;
	private pendingRecipeId: RecipeId | null = null;

	unackedAlarms = $derived(this.alarms.filter((a) => !a.acknowledged));
	criticalBannerAlarm = $derived(
		this.unackedAlarms.find((a) => a.severity === 'CRITICAL') ?? null
	);
	currentRecipeMeta = $derived(RECIPE_META[this.telemetry?.recipe_id ?? 'STD']);
	rejectsTotal = $derived(
		this.telemetry
			? this.telemetry.reject_no_cap +
					this.telemetry.reject_dose +
					this.telemetry.reject_label
			: 0
	);
	controlsOffline = $derived(!this.wsConnected || !this.lineOnline || !this.telemetry);
	packmlState = $derived(this.telemetry?.packml_state ?? null);
	isTransitioning = $derived(
		Boolean(this.packmlState && PACKML_TRANSITION_STATES.has(this.packmlState))
	);
	isChangeover = $derived(
		this.telemetry?.packml_substate === 'DRAINING' ||
			this.telemetry?.packml_substate === 'CHANGEOVER'
	);
	startBlocked = $derived(
		this.controlsOffline ||
			Boolean(this.telemetry?.estop) ||
			Boolean(this.telemetry?.active_fault) ||
			this.isTransitioning ||
			this.packmlState === 'EXECUTE'
	);
	stopBlocked = $derived(
		this.controlsOffline ||
			this.isTransitioning ||
			this.packmlState !== 'EXECUTE'
	);
	recipeBlocked = $derived(
		this.controlsOffline ||
			Boolean(this.telemetry?.estop) ||
			Boolean(this.telemetry?.active_fault) ||
			Boolean(this.packmlState && RECIPE_BLOCKED_PACKML.has(this.packmlState)) ||
			(this.telemetry?.line_state !== 'IDLE' &&
				this.telemetry?.line_state !== 'HOLD' &&
				this.telemetry?.line_state !== 'RUN')
	);
	planActive = $derived(Boolean(this.telemetry?.plan_active));
	isDraining = $derived(this.telemetry?.packml_substate === 'DRAINING');
	drainBlocked = $derived(
		this.controlsOffline ||
			Boolean(this.telemetry?.estop) ||
			Boolean(this.telemetry?.active_fault) ||
			this.isTransitioning ||
			this.isDraining
	);
	planTarget = $derived(this.telemetry?.plan_target_bottles ?? null);
	planProduced = $derived(this.telemetry?.plan_produced_total ?? 0);
	planCompleted = $derived(Boolean(this.telemetry?.plan_completed));
	planProgressPct = $derived.by(() => {
		if (!this.planTarget || this.planTarget <= 0) return 0;
		return Math.max(0, Math.min(100, (this.planProduced / this.planTarget) * 100));
	});
	planBlocked = $derived(
		this.controlsOffline ||
			Boolean(this.telemetry?.estop) ||
			Boolean(this.telemetry?.active_fault) ||
			Boolean(
				this.packmlState &&
					['ABORTING', 'ABORTED', 'CLEARING', 'STOPPING'].includes(this.packmlState)
			)
	);
	bottleMagLow = $derived(
		Boolean(this.telemetry && this.telemetry.mag_bottles <= THRESHOLDS.magWarn)
	);
	capMagLow = $derived(
		Boolean(this.telemetry && this.telemetry.mag_caps <= THRESHOLDS.magWarn)
	);
	magLow = $derived(this.bottleMagLow || this.capMagLow);
	tankLow = $derived(
		Boolean(this.telemetry && this.telemetry.tank_level_pct <= THRESHOLDS.tankWarn)
	);

	conveyorState = $derived.by((): RobotState => {
		if (!this.telemetry) return 'IDLE';
		if (this.telemetry.active_fault === 'JAM_CONV') return 'FAULT';
		if (this.telemetry.estop) return 'IDLE';
		return this.packmlState === 'EXECUTE' || this.telemetry.line_state === 'RUN' ? 'RUN' : 'IDLE';
	});

	statusText = $derived.by((): { label: string; color: string } => {
		if (!this.wsConnected) return { label: 'BRAK BACKENDU', color: 'text-[#9aa3ad]' };
		if (!this.lineOnline) return { label: 'LINIA OFFLINE', color: 'text-[#9aa3ad]' };
		if (!this.telemetry) return { label: 'OCZEKIWANIE', color: 'text-[#cfd4d9]' };

		const pState = this.telemetry.packml_state;
		const sub = this.telemetry.packml_substate;
		const subSuffix = sub && sub !== 'NORMAL' ? ` (${sub})` : '';

		if (this.viewMode === 'DIAGNOSTICS' && pState) {
			if (pState === 'ABORTING' || pState === 'ABORTED' || this.telemetry.estop) {
				return { label: `▲ ${pState}${subSuffix}`, color: 'text-[#fca5a5]' };
			}
			if (pState === 'EXECUTE') {
				return { label: `▶ ${pState}${subSuffix}`, color: 'text-[#86efac]' };
			}
			if (pState === 'IDLE' || pState === 'STOPPED') {
				return { label: `■ ${pState}${subSuffix}`, color: 'text-[#dfe3e7]' };
			}
			return { label: `◆ ${pState}${subSuffix}`, color: 'text-[#fcd34d]' };
		}

		if (this.telemetry.estop) return { label: '▲ E-STOP', color: 'text-[#fca5a5]' };
		if (this.telemetry.active_fault) {
			return { label: `▲ ${this.telemetry.active_fault}`, color: 'text-[#fca5a5]' };
		}
		if (pState === 'SUSPENDING' || pState === 'SUSPENDED' || sub === 'CHANGEOVER') {
			return { label: '◆ PRZEZBROJENIE', color: 'text-[#fcd34d]' };
		}
		if (this.isTransitioning) {
			return { label: `◆ ${pState}`, color: 'text-[#fcd34d]' };
		}
		if (this.telemetry.line_state === 'FAULT' || pState === 'ABORTED') {
			return { label: '▲ AWARIA', color: 'text-[#fca5a5]' };
		}
		if (this.telemetry.line_state === 'RUN' || pState === 'EXECUTE') {
			return { label: '▶ RUN', color: 'text-[#f1f3f5]' };
		}
		if (this.telemetry.line_state === 'HOLD' || pState === 'HELD') {
			return { label: '◆ HOLD', color: 'text-[#fcd34d]' };
		}
		if (this.telemetry.line_state === 'MAINT') return { label: '◆ SERWIS', color: 'text-[#fcd34d]' };
		return { label: '■ IDLE', color: 'text-[#dfe3e7]' };
	});

	showToast(text: string, tone: ToastMessage['tone'] = 'info', durationMs = 4500) {
		if (this.toastTimer) clearTimeout(this.toastTimer);
		const id = this.nextToastId++;
		this.toast = { id, tone, text };
		this.toastTimer = setTimeout(() => {
			if (this.toast?.id === id) {
				this.toast = null;
			}
		}, durationMs);
	}

	dismissToast() {
		if (this.toastTimer) clearTimeout(this.toastTimer);
		this.toastTimer = null;
		this.toast = null;
	}

	private addLog(source: CommandLogEntry['source'], text: string) {
		const entry: CommandLogEntry = {
			id: this.nextLogId++,
			ts: new Date().toISOString(),
			source,
			text
		};
		this.commandLog = [entry, ...this.commandLog].slice(0, 60);
	}

	private pushTelemetry(sample: TelemetryData) {
		const prevRecipe = this.telemetry?.recipe_id;
		this.telemetry = sample;
		this.history = [...this.history, sample].slice(-HISTORY_LIMIT);

		if (this.pendingRecipeId && sample.recipe_id === this.pendingRecipeId) {
			this.showToast(`Receptura zmieniona na ${sample.recipe_id}.`, 'info', 3500);
			this.pendingRecipeId = null;
		} else if (
			this.pendingRecipeId &&
			prevRecipe !== sample.recipe_id &&
			sample.packml_substate === 'CHANGEOVER'
		) {
			this.showToast(`Trwa przezbrojenie (CHANGEOVER) → ${this.pendingRecipeId}…`, 'warn', 6000);
		}
	}

	upsertAlarm(incoming: AlarmItem) {
		const idx = this.alarms.findIndex((a) => a.id === incoming.id);
		if (idx === -1) {
			this.alarms = [incoming, ...this.alarms].slice(0, 120);
		} else {
			this.alarms = this.alarms.map((a) => (a.id === incoming.id ? incoming : a));
		}
	}

	async loadInitialData() {
		try {
			const [telRes, alarmRes] = await Promise.all([
				fetch(`${API_URL}/api/telemetry?limit=${HISTORY_LIMIT}`),
				fetch(`${API_URL}/api/alarms?only_active=false`)
			]);
			if (telRes.ok) {
				const rows = (await telRes.json()) as TelemetryData[];
				if (Array.isArray(rows) && rows.length > 0) {
					const ordered = [...rows].reverse();
					this.history = ordered.slice(-HISTORY_LIMIT);
					this.telemetry = ordered[ordered.length - 1];
				}
			}
			if (alarmRes.ok) {
				const alarmRows = (await alarmRes.json()) as AlarmItem[];
				if (Array.isArray(alarmRows)) {
					this.alarms = alarmRows;
				}
			}
		} catch {
			this.errorBanner = 'Brak odpowiedzi REST API — czekam na WebSocket.';
		}
	}

	connect(): () => void {
		let disposed = false;
		let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

		this.loadInitialData();

		const openSocket = () => {
			if (disposed) return;
			const socket = new WebSocket(WS_URL);
			this.socket = socket;

			socket.onopen = () => {
				if (disposed) return;
				this.wsConnected = true;
				this.errorBanner = null;
				this.addLog('SYSTEM', 'WS /ws połączony');
			};

			socket.onmessage = (event) => {
				if (disposed) return;
				try {
					const msg = JSON.parse(event.data) as WsIncomingMessage;
					if (msg.type === 'telemetry') {
						this.pushTelemetry(msg.data);
					} else if (msg.type === 'alarm') {
						this.upsertAlarm(msg.data);
					} else if (msg.type === 'status') {
						this.lineOnline = msg.online;
						this.addLog('SYSTEM', `Linia: ${msg.online ? 'ONLINE' : 'OFFLINE'}`);
					} else if (msg.type === 'error') {
						this.errorBanner = msg.message;
						this.showToast(msg.message, 'error', 5000);
						this.addLog('BŁĄD', msg.message);
					} else if (msg.type === 'plan') {
						this.addLog(
							'SYSTEM',
							msg.data
								? `Plan: ${msg.data.produced_total ?? 0}/${msg.data.target_bottles} (${msg.data.recipe_id ?? 'STD'})`
								: 'Plan wyczyszczony'
						);
					}
				} catch {
					// niepoprawny JSON
				}
			};

			socket.onclose = () => {
				if (disposed) return;
				this.wsConnected = false;
				this.lineOnline = false;
				this.socket = null;
				reconnectTimer = setTimeout(openSocket, 2500);
			};

			socket.onerror = () => {
				socket.close();
			};
		};

		openSocket();

		return () => {
			disposed = true;
			if (reconnectTimer) clearTimeout(reconnectTimer);
			this.dismissToast();
			this.socket?.close();
			this.socket = null;
			this.wsConnected = false;
			this.lineOnline = false;
		};
	}

	sendCommand(cmd: RobotCommand, source: CommandLogEntry['source'] = 'UI') {
		this.errorBanner = null;
		let summary: string = cmd.action;
		if (cmd.action === 'SET_MODE') summary = `SET_MODE ${cmd.mode}`;
		if (cmd.action === 'SET_RECIPE') summary = `SET_RECIPE ${cmd.recipe_id}`;
		if (cmd.action === 'INJECT_FAULT') summary = `INJECT_FAULT ${cmd.target}`;

		if (cmd.action === 'SET_PLAN') {
			summary = `SET_PLAN ${cmd.target_bottles} szt.${cmd.recipe_id ? ` (${cmd.recipe_id})` : ''}`;
		}
		if (cmd.action === 'CLEAR_PLAN') summary = 'CLEAR_PLAN';
		if (cmd.action === 'DRAIN_LINE') summary = 'DRAIN_LINE';

		if (!this.socket || this.socket.readyState !== WebSocket.OPEN) {
			this.errorBanner = 'Brak połączenia WebSocket z backendem.';
			this.showToast('Brak WS — komenda nie wysłana.', 'error', 4500);
			this.addLog('BŁĄD', `Brak WS — ${summary}`);
			return;
		}

		this.socket.send(JSON.stringify(cmd));
		this.addLog(source, summary);
	}

	setRecipe(recipeId: RecipeId) {
		if (this.recipeBlocked) {
			const msg = `Zmiana receptury na ${recipeId} zablokowana (stan ${this.packmlState ?? this.telemetry?.line_state ?? 'OFFLINE'} lub aktywna awaria/E-STOP).`;
			this.errorBanner = msg;
			this.showToast(msg, 'error', 5000);
			this.addLog('BŁĄD', msg);
			return;
		}

		this.pendingRecipeId = recipeId;
		this.sendCommand({ action: 'SET_RECIPE', recipe_id: recipeId }, 'UI');
		this.showToast(
			`Wysłano SET_RECIPE ${recipeId} — Webots opróżni linię i wykona przezbrojenie.`,
			'warn',
			6000
		);
	}

	resetCounters() {
		if (this.controlsOffline) {
			const msg = 'Reset liczników zablokowany — brak połączenia z linią lub backendem.';
			this.errorBanner = msg;
			this.showToast(msg, 'error', 4500);
			this.addLog('BŁĄD', `Brak WS — RESET_COUNTERS`);
			return;
		}

		this.sendCommand({ action: 'RESET_COUNTERS' }, 'UI');
		this.showToast(
			'Wysłano RESET_COUNTERS — wyzerowano liczniki linii; historia w PostgreSQL pozostaje bez zmian.',
			'info',
			5500
		);
	}

	injectFault(target: FaultCode) {
		this.sendCommand({ action: 'INJECT_FAULT', target }, 'UI');
	}

	setPlan(targetBottles: number, recipeId?: RecipeId) {
		const target = Math.floor(targetBottles);
		if (!Number.isFinite(target) || target <= 0) {
			this.errorBanner = 'Docelowa liczba sztuk musi być większa od 0.';
			return;
		}
		if (this.planBlocked) {
			const msg = `Ustawienie planu zablokowane (stan ${this.packmlState ?? this.telemetry?.line_state ?? 'OFFLINE'}).`;
			this.errorBanner = msg;
			this.addLog('BŁĄD', msg);
			return;
		}
		const cmd: RobotCommand = recipeId
			? { action: 'SET_PLAN', target_bottles: target, recipe_id: recipeId }
			: { action: 'SET_PLAN', target_bottles: target };
		this.sendCommand(cmd, 'UI');
	}

	clearPlan() {
		this.sendCommand({ action: 'CLEAR_PLAN' }, 'UI');
	}

	async acknowledgeAlarm(id: number): Promise<AlarmItem | null> {
		try {
			const res = await fetch(`${API_URL}/api/alarms/${id}/ack`, { method: 'POST' });
			if (!res.ok) throw new Error(`HTTP ${res.status}`);
			const updated = (await res.json()) as AlarmItem;
			this.upsertAlarm(updated);
			this.addLog('UI', `ACK #${id} (${updated.code})`);
			return updated;
		} catch {
			this.errorBanner = `Nie udało się potwierdzić alarmu #${id}.`;
			return null;
		}
	}

	async acknowledgeAll() {
		const ids = this.unackedAlarms.map((a) => a.id);
		for (const id of ids) {
			await this.acknowledgeAlarm(id);
		}
	}
}

export const scada = new ScadaStore();