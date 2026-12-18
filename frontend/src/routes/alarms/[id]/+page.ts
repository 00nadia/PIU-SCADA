import { error } from '@sveltejs/kit';
import { API_URL } from '#lib/config.js';
import type { AlarmItem } from '#lib/types.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ params, fetch }) => {
	const id = Number(params.id);
	if (!Number.isInteger(id) || id <= 0) {
		error(400, `Nieprawidłowe ID alarmu: "${params.id}"`);
	}

	let list: AlarmItem[] | null = null;
	let statusError: number | null = null;
	try {
		const res = await fetch(`${API_URL}/api/alarms?only_active=false`);
		if (res.ok) {
			list = (await res.json()) as AlarmItem[];
		} else {
			statusError = res.status;
		}
	} catch {
		return { alarmId: id, initialAlarm: null };
	}

	if (statusError !== null) {
		error(statusError, `Błąd backendu przy pobieraniu alarmu #${id}`);
	}

	const alarm = list?.find((a) => a.id === id) ?? null;
	if (!alarm) {
		error(404, `Alarm #${id} nie istnieje`);
	}

	return { alarmId: id, initialAlarm: alarm };
};