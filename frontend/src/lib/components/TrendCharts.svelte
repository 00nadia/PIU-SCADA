<script lang="ts">
	import { THRESHOLDS } from '#lib/config.js';
	import { scada } from '#lib/scada.svelte.js';

	const W = 320;
	const H = 84;
	const PX = 30;
	const PY = 6;
	const PW = W - PX - 8;
	const PH = H - PY - 8;

	function valY(v: number): number {
		const clamped = Math.max(0, Math.min(100, v));
		return PY + (1 - clamped / 100) * PH;
	}

	function linePoints(values: number[]): string {
		if (values.length < 2) return '';
		return values
			.map((v, i) => {
				const x = PX + (i / (values.length - 1)) * PW;
				return `${x.toFixed(1)},${valY(v).toFixed(1)}`;
			})
			.join(' ');
	}

	let oeeValues = $derived(scada.history.map((h) => h.oee_pct));
	let qualValues = $derived(scada.history.map((h) => h.qual_pct));
	let tankValues = $derived(scada.history.map((h) => h.tank_level_pct));

	let oeePts = $derived(linePoints(oeeValues));
	let qualPts = $derived(linePoints(qualValues));
	let tankPts = $derived(linePoints(tankValues));

	let oeeVal = $derived(scada.telemetry?.oee_pct ?? 0);
	let qualVal = $derived(scada.telemetry?.qual_pct ?? 100);
	let tankVal = $derived(scada.telemetry?.tank_level_pct ?? 0);
</script>

<div class="flex min-w-0 flex-col divide-y-2 divide-[#a5adb7]">
	<div class="p-5">
		<div class="mb-1.5 flex justify-between font-mono text-xs">
			<span class="text-[#4f5761]">OEE (norma >= {THRESHOLDS.oeeTarget}%, n={scada.history.length})</span>
			<span
				class="tabular-nums font-bold {oeeVal < THRESHOLDS.oeeWarn
					? 'text-[#991b1b]'
					: oeeVal < THRESHOLDS.oeeTarget
						? 'text-[#92400e]'
						: 'text-[#1c2126]'}"
			>
				{oeeVal.toFixed(1)}%
			</span>
		</div>
		<svg viewBox="0 0 {W} {H}" class="block h-20 w-full border border-[#9aa3ad] bg-[#cdd2d8]">
			<rect x={PX} y={valY(100)} width={PW} height={valY(THRESHOLDS.oeeTarget) - valY(100)} fill="#eaedf0" />
			<line x1={PX} x2={PX + PW} y1={valY(THRESHOLDS.oeeTarget)} y2={valY(THRESHOLDS.oeeTarget)} stroke="#4f5761" stroke-dasharray="3 3" stroke-width="1" />
			<line x1={PX} x2={PX + PW} y1={valY(THRESHOLDS.oeeWarn)} y2={valY(THRESHOLDS.oeeWarn)} stroke="#b45309" stroke-dasharray="3 3" stroke-width="1" />
			<text x={PX - 4} y={valY(100) + 4} text-anchor="end" fill="#4f5761" font-size="8.5" font-family="monospace">100</text>
			<text x={PX - 4} y={valY(50) + 3} text-anchor="end" fill="#4f5761" font-size="8.5" font-family="monospace">50</text>
			<text x={PX - 4} y={valY(0)} text-anchor="end" fill="#4f5761" font-size="8.5" font-family="monospace">0</text>
			{#if oeePts}
				<polyline fill="none" stroke="#1f242a" stroke-width="1.8" points={oeePts} />
			{:else}
				<text x={PX + PW / 2} y={PY + PH / 2} text-anchor="middle" fill="#4f5761" font-size="9.5" font-family="monospace">brak próbek</text>
			{/if}
		</svg>
	</div>

	<div class="p-5">
		<div class="mb-1.5 flex justify-between font-mono text-xs">
			<span class="text-[#4f5761]">Jakość (norma >= {THRESHOLDS.qualTarget}%)</span>
			<span class="tabular-nums font-bold {qualVal < THRESHOLDS.qualTarget ? 'text-[#92400e]' : 'text-[#1c2126]'}">
				{qualVal.toFixed(1)}%
			</span>
		</div>
		<svg viewBox="0 0 {W} {H}" class="block h-20 w-full border border-[#9aa3ad] bg-[#cdd2d8]">
			<rect x={PX} y={valY(100)} width={PW} height={valY(THRESHOLDS.qualTarget) - valY(100)} fill="#eaedf0" />
			<line x1={PX} x2={PX + PW} y1={valY(THRESHOLDS.qualTarget)} y2={valY(THRESHOLDS.qualTarget)} stroke="#4f5761" stroke-dasharray="3 3" stroke-width="1" />
			<text x={PX - 4} y={valY(100) + 4} text-anchor="end" fill="#4f5761" font-size="8.5" font-family="monospace">100</text>
			<text x={PX - 4} y={valY(50) + 3} text-anchor="end" fill="#4f5761" font-size="8.5" font-family="monospace">50</text>
			<text x={PX - 4} y={valY(0)} text-anchor="end" fill="#4f5761" font-size="8.5" font-family="monospace">0</text>
			{#if qualPts}
				<polyline fill="none" stroke="#1f242a" stroke-width="1.8" points={qualPts} />
			{:else}
				<text x={PX + PW / 2} y={PY + PH / 2} text-anchor="middle" fill="#4f5761" font-size="9.5" font-family="monospace">brak próbek</text>
			{/if}
		</svg>
	</div>

	<div class="p-5">
		<div class="mb-1.5 flex justify-between font-mono text-xs">
			<span class="text-[#4f5761]">Zbiornik (próg {THRESHOLDS.tankWarn}%)</span>
			<span class="tabular-nums font-bold {tankVal <= THRESHOLDS.tankWarn ? 'text-[#92400e]' : 'text-[#1c2126]'}">
				{tankVal.toFixed(1)}%
			</span>
		</div>
		<svg viewBox="0 0 {W} {H}" class="block h-20 w-full border border-[#9aa3ad] bg-[#cdd2d8]">
			<rect x={PX} y={valY(100)} width={PW} height={valY(THRESHOLDS.tankWarn) - valY(100)} fill="#eaedf0" />
			<rect x={PX} y={valY(THRESHOLDS.tankWarn)} width={PW} height={valY(0) - valY(THRESHOLDS.tankWarn)} fill="#efe0c6" />
			<line x1={PX} x2={PX + PW} y1={valY(THRESHOLDS.tankWarn)} y2={valY(THRESHOLDS.tankWarn)} stroke="#b45309" stroke-dasharray="3 3" stroke-width="1.2" />
			<text x={PX - 4} y={valY(100) + 4} text-anchor="end" fill="#4f5761" font-size="8.5" font-family="monospace">100</text>
			<text x={PX - 4} y={valY(THRESHOLDS.tankWarn) + 3} text-anchor="end" fill="#92400e" font-size="8.5" font-family="monospace">{THRESHOLDS.tankWarn}</text>
			<text x={PX - 4} y={valY(0)} text-anchor="end" fill="#4f5761" font-size="8.5" font-family="monospace">0</text>
			{#if tankPts}
				<polyline fill="none" stroke={tankVal <= THRESHOLDS.tankWarn ? '#b45309' : '#1f242a'} stroke-width="1.8" points={tankPts} />
			{:else}
				<text x={PX + PW / 2} y={PY + PH / 2} text-anchor="middle" fill="#4f5761" font-size="9.5" font-family="monospace">brak próbek</text>
			{/if}
		</svg>
	</div>
</div>