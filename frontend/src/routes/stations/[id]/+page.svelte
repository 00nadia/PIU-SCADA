<script lang="ts">
	import { resolve } from '$app/paths';
	import { STATIONS, STATION_ORDER } from '#lib/config.js';
	import { SEV_META, alarmToStationId, formatTime } from '#lib/format.js';
	import { scada } from '#lib/scada.svelte.js';

	let { data } = $props();

	let station = $derived(data.station);
	let currentIndex = $derived(STATION_ORDER.indexOf(station.id));
	let prevStation = $derived(
		currentIndex > 0 ? STATIONS[STATION_ORDER[currentIndex - 1]] : null
	);
	let nextStation = $derived(
		currentIndex < STATION_ORDER.length - 1
			? STATIONS[STATION_ORDER[currentIndex + 1]]
			: null
	);

	let stationAlarms = $derived(
		scada.alarms.filter((a) => alarmToStationId(a.code) === station.id)
	);

	let isActiveFaultHere = $derived(
		Boolean(station.faultCode && scada.telemetry?.active_fault === station.faultCode)
	);
</script>

<section class="w-full">
	<div class="flex flex-wrap items-center justify-between gap-4 px-5 py-4 md:px-8">
		<a href={resolve('/')} class="font-mono text-xs text-[#1c2126] underline">
			← Powrót do schematu linii
		</a>
		<div class="flex gap-4 font-mono text-xs">
			{#if prevStation}
				<a
					href={resolve('/stations/[id]', { id: String(prevStation.id) })}
					class="text-[#3f464e] hover:text-[#1c2126]"
				>
					← {prevStation.shortName}
				</a>
			{/if}
			{#if nextStation}
				<a
					href={resolve('/stations/[id]', { id: String(nextStation.id) })}
					class="text-[#3f464e] hover:text-[#1c2126]"
				>
					{nextStation.shortName} →
				</a>
			{/if}
		</div>
	</div>

	<div class="divide-y-2 divide-[#a5adb7] border-t-2 border-[#a5adb7]">
		<div class="flex flex-wrap items-start justify-between gap-6 px-5 py-6 md:px-8">
			<div class="max-w-2xl">
				<div class="font-mono text-xs text-[#4f5761]">L3 · {station.role}</div>
				<h1 class="mt-1 font-mono text-2xl text-[#1c2126] md:text-3xl">{station.name}</h1>
				<p class="mt-2 text-sm text-[#3f464e]">{station.description}</p>
			</div>

			<div class="flex flex-wrap gap-2 font-mono text-xs">
				{#if station.id === 'przenosnik'}
					<button
						type="button"
						disabled={scada.startBlocked}
						onclick={() => scada.sendCommand({ action: 'START' })}
						class="cursor-pointer border border-[#1f242a] bg-[#262b30] px-4 py-2 text-white hover:bg-[#3c444d] disabled:opacity-40"
					>
						▶ START linii
					</button>
					<button
						type="button"
						disabled={scada.controlsOffline}
						onclick={() => scada.sendCommand({ action: 'STOP' })}
						class="cursor-pointer border border-[#6d7782] bg-[#e6eaee] px-4 py-2 text-[#1c2126] hover:bg-[#c5cbd2] disabled:opacity-40"
					>
						■ STOP linii
					</button>
				{/if}
				{#if station.id === 'karuzela'}
					<button
						type="button"
						disabled={scada.controlsOffline}
						onclick={() => scada.sendCommand({ action: 'REFILL_MAG' })}
						class="cursor-pointer border border-[#1f242a] bg-[#262b30] px-4 py-2 text-white hover:bg-[#3c444d] disabled:opacity-40"
					>
						Uzupełnij karuzelę
					</button>
				{/if}
				{#if station.id === 'dozownik'}
					<button
						type="button"
						disabled={scada.controlsOffline}
						onclick={() => scada.sendCommand({ action: 'REFILL_TANK' })}
						class="cursor-pointer border border-[#1f242a] bg-[#262b30] px-4 py-2 text-white hover:bg-[#3c444d] disabled:opacity-40"
					>
						Dolej zbiornik do 100%
					</button>
				{/if}
				{#if isActiveFaultHere}
					<button
						type="button"
						onclick={() => scada.sendCommand({ action: 'RESET_FAULT' })}
						class="cursor-pointer border border-[#78350f] bg-[#b45309] px-4 py-2 font-bold text-white hover:bg-[#92400e]"
					>
						◆ RESET AWARII ({station.faultCode})
					</button>
				{/if}
				{#if scada.viewMode === 'DIAGNOSTICS' && station.faultCode}
					<button
						type="button"
						disabled={scada.controlsOffline}
						onclick={() => scada.injectFault(station.faultCode!)}
						class="cursor-pointer border border-[#991b1b] bg-[#ebd8d8] px-4 py-2 text-[#7f1d1d] hover:bg-[#dfc2c2] disabled:opacity-40"
					>
						Wstrzyknij {station.faultCode}
					</button>
				{/if}
			</div>
		</div>

		<div class="grid grid-cols-1 divide-y-2 divide-[#a5adb7] font-mono sm:grid-cols-3 sm:divide-x-2 sm:divide-y-0">
			{#if station.id === 'karuzela'}
				<div class="p-5 md:px-8">
					<div class="text-xs text-[#4f5761]">Butelki</div>
					<div class="mt-1 text-3xl text-[#1c2126] tabular-nums">{scada.telemetry?.mag_bottles ?? 0}</div>
				</div>
				<div class="p-5">
					<div class="text-xs text-[#4f5761]">Zakrętki</div>
					<div class="mt-1 text-3xl text-[#1c2126] tabular-nums">{scada.telemetry?.mag_caps ?? 0}</div>
				</div>
				<div class="p-5 md:pr-8">
					<div class="text-xs text-[#4f5761]">Próg alarmu</div>
					<div class="mt-1 text-2xl {scada.magLow ? 'font-bold text-[#92400e]' : 'text-[#1c2126]'}">
						{scada.magLow ? '◆ MAG_LOW' : 'OK (<= 10)'}
					</div>
				</div>
			{:else if station.id === 'dozownik'}
				<div class="p-5 md:px-8">
					<div class="text-xs text-[#4f5761]">Poziom zbiornika</div>
					<div class="mt-1 text-3xl text-[#1c2126] tabular-nums">
						{(scada.telemetry?.tank_level_pct ?? 0).toFixed(1)}%
					</div>
				</div>
				<div class="p-5">
					<div class="text-xs text-[#4f5761]">Dawka ({scada.currentRecipeMeta.short})</div>
					<div class="mt-1 text-3xl text-[#1c2126]">{scada.currentRecipeMeta.doseMl} ml</div>
				</div>
				<div class="p-5 md:pr-8">
					<div class="text-xs text-[#4f5761]">Status</div>
					<div class="mt-1 text-2xl {scada.tankLow ? 'font-bold text-[#92400e]' : 'text-[#1c2126]'}">
						{scada.tankLow ? '◆ TANK_LOW' : 'OK'}
					</div>
				</div>
			{:else if station.id === 'przenosnik'}
				<div class="p-5 md:px-8">
					<div class="text-xs text-[#4f5761]">Stan przenośnika</div>
					<div class="mt-1 text-3xl {scada.conveyorState === 'FAULT' ? 'font-bold text-[#991b1b]' : 'text-[#1c2126]'}">
						{scada.conveyorState}
					</div>
				</div>
				<div class="p-5">
					<div class="text-xs text-[#4f5761]">Stan linii</div>
					<div class="mt-1 text-3xl text-[#1c2126]">{scada.telemetry?.line_state ?? '—'}</div>
				</div>
				<div class="p-5 md:pr-8">
					<div class="text-xs text-[#4f5761]">Kod awarii</div>
					<div class="mt-1 text-2xl {isActiveFaultHere ? 'font-bold text-[#991b1b]' : 'text-[#4f5761]'}">
						{station.faultCode}
					</div>
				</div>
			{:else if station.id === 'r1' || station.id === 'r2' || station.id === 'r3'}
				<div class="p-5 md:px-8">
					<div class="text-xs text-[#4f5761]">Stan robota</div>
					<div class="mt-1 text-3xl text-[#1c2126]">
						{station.id === 'r1'
							? scada.telemetry?.r1_state ?? '—'
							: station.id === 'r2'
								? scada.telemetry?.r2_state ?? '—'
								: scada.telemetry?.r3_state ?? '—'}
					</div>
				</div>
				<div class="p-5">
					<div class="text-xs text-[#4f5761]">Receptura linii</div>
					<div class="mt-1 text-3xl text-[#1c2126]">{scada.telemetry?.recipe_id ?? '—'}</div>
				</div>
				<div class="p-5 md:pr-8">
					<div class="text-xs text-[#4f5761]">Kod awarii</div>
					<div class="mt-1 text-2xl {isActiveFaultHere ? 'font-bold text-[#991b1b]' : 'text-[#4f5761]'}">
						{station.faultCode}
					</div>
				</div>
			{:else if station.id === 'paczka'}
				<div class="p-5 md:px-8">
					<div class="text-xs text-[#4f5761]">Bieżąca partia</div>
					<div class="mt-1 text-3xl text-[#1c2126] tabular-nums">
						{scada.telemetry?.batch_fill ?? 0} / {scada.currentRecipeMeta.batchSize}
					</div>
				</div>
				<div class="p-5">
					<div class="text-xs text-[#4f5761]">Gotowe paczki</div>
					<div class="mt-1 text-3xl text-[#1c2126] tabular-nums">{scada.telemetry?.batch_count ?? 0}</div>
				</div>
				<div class="p-5 md:pr-8">
					<div class="text-xs text-[#4f5761]">Butelki OK łącznie</div>
					<div class="mt-1 text-3xl text-[#1c2126] tabular-nums">{scada.telemetry?.bottles_ok ?? 0}</div>
				</div>
			{:else}
				<div class="p-5 md:px-8">
					<div class="text-xs text-[#4f5761]">DOSE_ERR</div>
					<div class="mt-1 text-3xl {scada.telemetry?.reject_dose ? 'text-[#991b1b]' : 'text-[#1c2126]'} tabular-nums">
						{scada.telemetry?.reject_dose ?? 0}
					</div>
				</div>
				<div class="p-5">
					<div class="text-xs text-[#4f5761]">NO_CAP</div>
					<div class="mt-1 text-3xl {scada.telemetry?.reject_no_cap ? 'text-[#991b1b]' : 'text-[#1c2126]'} tabular-nums">
						{scada.telemetry?.reject_no_cap ?? 0}
					</div>
				</div>
				<div class="p-5 md:pr-8">
					<div class="text-xs text-[#4f5761]">LABEL_ERR</div>
					<div class="mt-1 text-3xl {scada.telemetry?.reject_label ? 'text-[#991b1b]' : 'text-[#1c2126]'} tabular-nums">
						{scada.telemetry?.reject_label ?? 0}
					</div>
				</div>
			{/if}
		</div>

		<div>
			<h2 class="px-5 py-3 font-mono text-xs text-[#4f5761] md:px-8">
				Alarmy powiązane ze stacją ({stationAlarms.length})
			</h2>
			{#if stationAlarms.length === 0}
				<p class="border-t border-[#a5adb7] px-5 py-5 font-mono text-xs text-[#4f5761] md:px-8">
					Brak zapisanych alarmów dla tej stacji.
				</p>
			{:else}
				<ol class="divide-y divide-[#a5adb7] border-t-2 border-[#a5adb7]">
					{#each stationAlarms as alarm (alarm.id)}
						<li>
							<a
								href={resolve('/alarms/[id]', { id: String(alarm.id) })}
								class="flex flex-col gap-2 px-5 py-3.5 even:bg-[#cfd4da] hover:bg-[#c2c8cf] md:flex-row md:items-center md:px-8 {alarm.acknowledged
									? 'opacity-55'
									: ''}"
							>
								<span class="basis-1/6 font-mono text-xs text-[#4f5761] tabular-nums">
									#{alarm.id} · {formatTime(alarm.ts)}
								</span>
								<span class="basis-1/6 font-mono text-xs font-bold {SEV_META[alarm.severity].textCls}">
									{SEV_META[alarm.severity].symbol} {alarm.severity}
								</span>
								<span class="basis-1/6 font-mono text-sm">{alarm.code}</span>
								<span class="flex-1 text-sm">{alarm.message}</span>
								<span class="font-mono text-xs text-[#3f464e]">→</span>
							</a>
						</li>
					{/each}
				</ol>
			{/if}
		</div>
	</div>
</section>