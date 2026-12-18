<script lang="ts">
	import { formatTime } from '#lib/format.js';
	import { scada } from '#lib/scada.svelte.js';

	let tab = $state<'telemetry' | 'commands'>('telemetry');
	let recentHistory = $derived([...scada.history].reverse());
</script>

<section class="w-full">
	<div class="flex flex-wrap items-center justify-between gap-4 px-5 py-4 md:px-8">
		<div>
			<h1 class="font-mono text-xl text-[#1c2126]">Historia (L4)</h1>
			<p class="mt-0.5 font-mono text-xs text-[#4f5761]">
				Próbki: {scada.history.length} · Komendy: {scada.commandLog.length}
			</p>
		</div>

		<div class="flex gap-5 font-mono text-sm">
			<button
				type="button"
				class="cursor-pointer border-b-2 pb-1 {tab === 'telemetry'
					? 'border-[#1c2126] text-[#1c2126]'
					: 'border-transparent text-[#5c6570] hover:text-[#1c2126]'}"
				onclick={() => (tab = 'telemetry')}
			>
				Telemetria
			</button>
			<button
				type="button"
				class="cursor-pointer border-b-2 pb-1 {tab === 'commands'
					? 'border-[#1c2126] text-[#1c2126]'
					: 'border-transparent text-[#5c6570] hover:text-[#1c2126]'}"
				onclick={() => (tab = 'commands')}
			>
				Log komend
			</button>
		</div>
	</div>

	{#if tab === 'telemetry'}
		<div class="overflow-x-auto border-t-2 border-[#a5adb7]">
			<table class="w-full border-collapse text-left font-mono text-xs tabular-nums md:text-sm">
				<thead class="bg-[#c5cbd2] text-xs text-[#3f464e]">
					<tr class="border-b-2 border-[#8f97a1]">
						<th class="px-5 py-3 font-normal md:pl-8">Czas</th>
						<th class="px-3 py-3 font-normal">Stan</th>
						<th class="px-3 py-3 font-normal">Rec.</th>
						<th class="px-3 py-3 font-normal">R1 / R2 / R3</th>
						<th class="px-3 py-3 font-normal">OK / Odrz.</th>
						<th class="px-3 py-3 font-normal">Karuzela</th>
						<th class="px-3 py-3 font-normal">Zbiornik</th>
						<th class="px-5 py-3 font-normal md:pr-8">OEE</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-[#a5adb7]">
					{#each recentHistory as row, idx (row.id != null ? `id-${row.id}` : `ts-${row.ts ?? ''}-${idx}`)}
						<tr class="even:bg-[#cfd4da] hover:bg-[#c2c8cf]">
							<td class="px-5 py-2.5 md:pl-8">{formatTime(row.ts)}</td>
							<td class="px-3 py-2.5">{row.line_state}</td>
							<td class="px-3 py-2.5">{row.recipe_id}</td>
							<td class="px-3 py-2.5">{row.r1_state} / {row.r2_state} / {row.r3_state}</td>
							<td class="px-3 py-2.5">
								{row.bottles_ok} / {row.reject_no_cap + row.reject_dose + row.reject_label}
							</td>
							<td class="px-3 py-2.5">{row.mag_bottles}B / {row.mag_caps}Z</td>
							<td class="px-3 py-2.5">{row.tank_level_pct.toFixed(1)}%</td>
							<td class="px-5 py-2.5 md:pr-8">{row.oee_pct.toFixed(1)}%</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{:else if scada.commandLog.length === 0}
		<p class="border-t-2 border-[#a5adb7] px-5 py-8 font-mono text-sm text-[#4f5761] md:px-8">
			Brak wysłanych komend.
		</p>
	{:else}
		<ol class="divide-y divide-[#a5adb7] border-t-2 border-[#a5adb7]">
			{#each scada.commandLog as entry (entry.id)}
				<li class="flex flex-row items-center gap-4 px-5 py-3 font-mono text-xs even:bg-[#cfd4da] hover:bg-[#c2c8cf] md:px-8 md:text-sm">
					<span class="basis-1/5 text-[#4f5761] tabular-nums">{formatTime(entry.ts)}</span>
					<span class="basis-1/5 font-bold {entry.source === 'BŁĄD' ? 'text-[#991b1b]' : 'text-[#3f464e]'}">
						{entry.source}
					</span>
					<span class="flex-1">{entry.text}</span>
				</li>
			{/each}
		</ol>
	{/if}
</section>