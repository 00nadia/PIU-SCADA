import { error } from '@sveltejs/kit';
import { STATIONS } from '#lib/config.js';
import type { PageLoad } from './$types';

export const load: PageLoad = ({ params }) => {
	const station = STATIONS[params.id];
	if (!station) {
		error(404, `Nie znaleziono stacji "${params.id}"`);
	}
	return { station };
};