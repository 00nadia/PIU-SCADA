
<script lang="ts">
	import { resolve } from '$app/paths';
	import { STATIONS } from '#lib/config.js';
	import { SEV_META, alarmToStationId, formatDateTime } from '#lib/format.js';
	import { scada } from '#lib/scada.svelte.js';

	let { data } = $props();

	let alarm = $derived(
		scada.alarms.find((a) => a.id === data.alarmId) ?? data.initialAlarm
	);
	let stationId = $derived(alarm ? alarmToStationId(alarm.code) : null);
	let station = $derived(stationId ? STATIONS[stationId] : null);
</script>

<section class="w-full">
	<div class="flex flex-wrap items-center justify-between gap-4 px-5 py-4 md:px-8">
		<a href={resolve('/alarms')} class="font-mono text-xs text-[#1c2126] underline">
			← Powrót do listy alarmów
		</a>
		{#if station}
			<a
				href={resolve('/stations/[id]', { id: String(station.id) })}
				class="border border-[#6d7782] bg-[#e6eaee] px-3 py-1.5 font-mono text-xs text-[#1c2126] hover:bg-[#c5cbd2]"
			>
				Otwórz stację: {station.shortName} →
			</a>
		{/if}
	</div>

	{#if !alarm}
		<div class="border-t-2 border-[#a5adb7] bg-[#fef3c7] px-5 py-8 font-mono text-sm text-[#78350f] md:px-8">
			Nie udało się pobrać alarmu #{data.alarmId} — sprawdź połączenie z backendem.
		</div>
	{:else}
		<div class="divide-y-2 divide-[#a5adb7] border-t-2 border-[#a5adb7]">
			<div class="px-5 py-6 md:px-8">
				<div class="font-mono text-xs font-bold {SEV_META[alarm.severity].textCls}">
					{SEV_META[alarm.severity].symbol} ALARM #{alarm.id} · {alarm.severity}
				</div>
				<h1 class="mt-2 font-mono text-3xl text-[#1c2126]">{alarm.code}</h1>
				<p class="mt-2 text-sm text-[#2c3238]">{alarm.message}</p>

				<div class="mt-5 flex flex-wrap gap-3">
					{#if !alarm.acknowledged}
						<button
							type="button"
							onclick={() => scada.acknowledgeAlarm(alarm.id)}
							class="cursor-pointer border border-[#1f242a] bg-[#262b30] px-4 py-2 font-mono text-xs text-white hover:bg-[#3c444d]"
						>
							Potwierdź alarm (ACK)
						</button>
					{/if}
					{#if scada.telemetry?.active_fault === alarm.code}
						<button
							type="button"
							onclick={() => scada.sendCommand({ action: 'RESET_FAULT' })}
							class="cursor-pointer border border-[#78350f] bg-[#b45309] px-4 py-2 font-mono text-xs font-bold text-white hover:bg-[#92400e]"
						>
							◆ RESET AWARII ({alarm.code})
						</button>
					{/if}
				</div>
			</div>

			<dl class="grid grid-cols-1 divide-y-2 divide-[#a5adb7] font-mono sm:grid-cols-2 sm:divide-x-2 sm:divide-y-0 lg:grid-cols-4">
				<div class="p-5 md:px-8">
					<dt class="text-xs text-[#4f5761]">Linia</dt>
					<dd class="mt-1 text-base text-[#1c2126]">{alarm.line_id}</dd>
				</div>
				<div class="p-5">
					<dt class="text-xs text-[#4f5761]">Czas wystąpienia</dt>
					<dd class="mt-1 text-sm text-[#1c2126] tabular-nums">{formatDateTime(alarm.ts)}</dd>
				</div>
				<div class="p-5">
					<dt class="text-xs text-[#4f5761]">Status</dt>
					<dd class="mt-1 text-sm font-bold {alarm.acknowledged ? 'text-[#3f464e]' : 'text-[#92400e]'}">
						{alarm.acknowledged ? 'Potwierdzony (ACK)' : 'Aktywny'}
					</dd>
				</div>
				<div class="p-5 md:pr-8">
					<dt class="text-xs text-[#4f5761]">Czas potwierdzenia</dt>
					<dd class="mt-1 text-sm text-[#1c2126] tabular-nums">
						{formatDateTime(alarm.acknowledged_at)}
					</dd>
				</div>
			</dl>
		</div>
	{/if}
</section>
