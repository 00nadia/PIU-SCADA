import type { StationId } from './config';
import type { AlarmSeverity, RobotState } from './types';

export const SEV_META: Record<
	AlarmSeverity,
	{ symbol: string; textCls: string; badgeCls: string }
> = {
	INFO: {
		symbol: '●',
		textCls: 'text-[#1e40af]',
		badgeCls: 'bg-[#1d4ed8] text-white'
	},
	WARNING: {
		symbol: '◆',
		textCls: 'text-[#92400e]',
		badgeCls: 'bg-[#b45309] text-white'
	},
	CRITICAL: {
		symbol: '▲',
		textCls: 'text-[#991b1b]',
		badgeCls: 'bg-[#b91c1c] text-white'
	}
};

export function clampPct(value: number): number {
	return Math.max(0, Math.min(100, value));
}

export function robotVisual(state: RobotState | undefined): {
	symbol: string;
	label: string;
	stroke: string;
	fill: string;
	text: string;
	dashed: boolean;
	opacity: number;
} {
	switch (state) {
		case 'RUN':
			return {
				symbol: '▶',
				label: 'RUN',
				stroke: '#1f242a',
				fill: '#f4f6f8',
				text: '#1f242a',
				dashed: false,
				opacity: 1
			};
		case 'FAULT':
			return {
				symbol: '▲',
				label: 'FAULT',
				stroke: '#7f1d1d',
				fill: '#b91c1c',
				text: '#ffffff',
				dashed: false,
				opacity: 1
			};
		case 'STOPPED':
			return {
				symbol: '■',
				label: 'STOPPED',
				stroke: '#92400e',
				fill: '#fef3c7',
				text: '#78350f',
				dashed: false,
				opacity: 1
			};
		case 'BYPASS':
			return {
				symbol: '⊘',
				label: 'BYPASS',
				stroke: '#6c7580',
				fill: '#cfd4d9',
				text: '#47505a',
				dashed: true,
				opacity: 0.78
			};
		default:
			return {
				symbol: '■',
				label: 'IDLE',
				stroke: '#525b65',
				fill: '#bcc3ca',
				text: '#2c3238',
				dashed: false,
				opacity: 1
			};
	}
}

export function formatTime(iso: string | undefined | null): string {
	if (!iso) return '--:--:--';
	const date = new Date(iso);
	if (Number.isNaN(date.getTime())) return '--:--:--';
	return date.toLocaleTimeString('pl-PL', {
		hour: '2-digit',
		minute: '2-digit',
		second: '2-digit'
	});
}

export function formatDateTime(iso: string | undefined | null): string {
	if (!iso) return '—';
	const date = new Date(iso);
	if (Number.isNaN(date.getTime())) return '—';
	return date.toLocaleString('pl-PL', {
		year: 'numeric',
		month: '2-digit',
		day: '2-digit',
		hour: '2-digit',
		minute: '2-digit',
		second: '2-digit'
	});
}

export function formatDuration(seconds: number | undefined): string {
	const s = Math.max(0, Math.floor(seconds ?? 0));
	const mins = Math.floor(s / 60);
	const rem = s % 60;
	return `${mins}m ${String(rem).padStart(2, '0')}s`;
}

export function oeeBarColor(val: number | undefined): string {
	if (val === undefined) return 'bg-[#6b7480]';
	if (val >= 80) return 'bg-[#3f4750]';
	if (val >= 55) return 'bg-[#b45309]';
	return 'bg-[#b91c1c]';
}

export function alarmToStationId(code: string): StationId | null {
	switch (code) {
		case 'MAG_LOW':
			return 'karuzela';
		case 'TANK_LOW':
			return 'dozownik';
		case 'FAULT_R1':
			return 'r1';
		case 'FAULT_R2':
			return 'r2';
		case 'FAULT_R3':
			return 'r3';
		case 'JAM_CONV':
			return 'przenosnik';
		case 'REJECT_STREAK':
			return 'odrzuty';
		default:
			return null;
	}
}