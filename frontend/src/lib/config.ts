import type { FaultCode, RecipeId } from './types';

export const API_URL =
	(import.meta.env.VITE_API_URL as string | undefined) || 'http://localhost:8000';
export const WS_URL =
	(import.meta.env.VITE_WS_URL as string | undefined) || 'ws://localhost:8000/ws';

export const THRESHOLDS = {
	magWarn: 10,
	magMax: 40,
	tankWarn: 20,
	oeeTarget: 80,
	oeeWarn: 55,
	qualTarget: 90,
	rejectStreak: 3
};

export const RECIPE_META: Record<
	RecipeId,
	{
		label: string;
		short: string;
		doseMl: number;
		cycleS: number;
		batchSize: number;
		cols: number;
		rows: number;
		slotFill: string;
		usesR2: boolean;
	}
> = {
	STD: {
		label: 'STD · 500 ml (z zakrętką)',
		short: 'STD',
		doseMl: 500,
		cycleS: 3.5,
		batchSize: 6,
		cols: 3,
		rows: 2,
		slotFill: '#49525c',
		usesR2: true
	},
	MINI: {
		label: 'MINI · 250 ml (R2 BYPASS)',
		short: 'MINI',
		doseMl: 250,
		cycleS: 2.4,
		batchSize: 12,
		cols: 4,
		rows: 3,
		slotFill: '#646f7a',
		usesR2: false
	}
};

export const FAULT_OPTIONS: Array<{ code: FaultCode; label: string }> = [
	{ code: 'FAULT_R1', label: 'Awaria R1' },
	{ code: 'FAULT_R2', label: 'Awaria R2' },
	{ code: 'FAULT_R3', label: 'Awaria R3' },
	{ code: 'JAM_CONV', label: 'Zacięcie przenośnika' }
];

export type StationId =
	| 'karuzela'
	| 'r1'
	| 'dozownik'
	| 'r2'
	| 'przenosnik'
	| 'r3'
	| 'paczka'
	| 'odrzuty';

export interface StationMeta {
	id: StationId;
	name: string;
	shortName: string;
	role: string;
	description: string;
	faultCode: FaultCode | null;
}

export const STATION_ORDER: StationId[] = [
	'karuzela',
	'r1',
	'dozownik',
	'r2',
	'przenosnik',
	'r3',
	'paczka',
	'odrzuty'
];

export const STATIONS: Record<string, StationMeta> = {
	karuzela: {
		id: 'karuzela',
		name: 'Karuzela (podajnik obrotowy)',
		shortName: 'Karuzela',
		role: 'Bufor wejściowy',
		description:
			'Magazynuje puste butelki i zakrętki. Przy poziomie <= 10 szt. zgłasza alarm MAG_LOW.',
		faultCode: null
	},
	r1: {
		id: 'r1',
		name: 'R1 · Robot podający',
		shortName: 'R1',
		role: 'Stacja robocza 1',
		description: 'Pobiera butelkę z karuzeli i podaje ją na przenośnik pod stanowisko dozownika.',
		faultCode: 'FAULT_R1'
	},
	dozownik: {
		id: 'dozownik',
		name: 'Dozownik statyczny',
		shortName: 'Dozownik',
		role: 'Nalewanie cieczy',
		description:
			'Dozuje 500 ml (STD) lub 250 ml (MINI). Przy poziomie zbiornika <= 20% zgłasza TANK_LOW.',
		faultCode: null
	},
	r2: {
		id: 'r2',
		name: 'R2 · Robot zakręcający',
		shortName: 'R2',
		role: 'Stacja warunkowa',
		description: 'Zakręca butelkę dla receptury STD. W recepturze MINI pracuje w trybie BYPASS.',
		faultCode: 'FAULT_R2'
	},
	przenosnik: {
		id: 'przenosnik',
		name: 'Przenośnik główny',
		shortName: 'Przenośnik',
		role: 'Transport międzyoperacyjny',
		description:
			'Transportuje butelki między R1, dozownikiem, R2 i R3. Zacięcie taśmy zgłasza alarm JAM_CONV.',
		faultCode: 'JAM_CONV'
	},
	r3: {
		id: 'r3',
		name: 'R3 · Robot pakujący / sortownik',
		shortName: 'R3',
		role: 'Sortowanie i pakowanie',
		description:
			'Odkłada dobre butelki do paczki (2x3 lub 3x4), a wadliwe kieruje do kosza odrzutów.',
		faultCode: 'FAULT_R3'
	},
	paczka: {
		id: 'paczka',
		name: 'Paczka wyjściowa (sloty OK)',
		shortName: 'Paczka',
		role: 'Wyjście dobrych sztuk',
		description:
			'Grupuje butelki OK w partie po 6 szt. (STD) lub 12 szt. (MINI), a po zapełnieniu zlicza gotową paczkę.',
		faultCode: null
	},
	odrzuty: {
		id: 'odrzuty',
		name: 'Kosz odrzutów',
		shortName: 'Odrzuty',
		role: 'Kontrola jakości',
		description: 'Zbiera sztuki odrzucone z powodów DOSE_ERR, NO_CAP oraz LABEL_ERR.',
		faultCode: null
	}
};