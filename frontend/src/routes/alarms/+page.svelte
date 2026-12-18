
<script lang="ts">
	import { resolve } from '$app/paths';
	import { SEV_META, formatTime } from '#lib/format.js';
	import { scada } from '#lib/scada.svelte.js';

	let onlyActive = $state(false);
	let visibleAlarms = $derived(onlyActive ? scada.unackedAlarms : scada.alarms);
</script>

<section class="w-full">
	<div class="flex flex-wrap items-center justify-between gap-4 px-5 py-4 md:px-8">
		<div>
			<h1 class="font-mono text-xl text-[#1c2126]">Alarmy</h1>
			<p class="mt-0.5 font-mono text-xs text-[#4f5761]">
				Aktywne: {scada.unackedAlarms.length} · Wszystkie: {scada.alarms.length}
			</p>
		</div>

		<div class="flex flex-wrap items-center gap-4 font-mono text-xs">
			<label class="inline-flex cursor-pointer items-center gap-2 text-[#1c2126]">
				<input type="checkbox" bind:checked={onlyActive} class="accent-[#262b30]" />
				Tylko aktywne
			</label>
			{#if scada.unackedAlarms.length > 0}
				<button
					type="button"
					class="cursor-pointer border border-[#1f242a] bg-[#262b30] px-3 py-1.5 text-white hover:bg-[#3c444d]"
					onclick={() => scada.acknowledgeAll()}
				>
					ACK wszystkie
				</button>
			{/if}
		</div>
	</div>

	{#if visibleAlarms.length === 0}
		<p class="border-t-2 border-[#a5adb7] px-5 py-8 font-mono text-sm text-[#4f5761] md:px-8">
			Brak alarmów do wyświetlenia.
		</p>
	{:else}
		<ol class="divide-y divide-[#a5adb7] border-t-2 border-[#a5adb7]">
			{#each visibleAlarms as alarm (alarm.id)}
				<li
					class="flex flex-col gap-3 px-5 py-4 even:bg-[#cfd4da] hover:bg-[#c2c8cf] md:flex-row md:items-center md:px-8 {alarm.acknowledged
						? 'opacity-55'
						: ''}"
				>
					<a
						href={resolve('/alarms/[id]', { id: String(alarm.id) })}
						class="flex flex-1 flex-col gap-2 md:flex-row md:items-center"
					>
						<span class="basis-1/6 font-mono text-xs text-[#4f5761] tabular-nums">
							#{alarm.id} · {formatTime(alarm.ts)}
						</span>
						<span class="basis-1/6 font-mono text-xs">
							<span class="px-1.5 py-0.5 font-bold {alarm.acknowledged ? 'bg-[#8d96a0] text-white' : SEV_META[alarm.severity].badgeCls}">
								{SEV_META[alarm.severity].symbol} {alarm.severity}
							</span>
						</span>
						<span class="basis-1/6 font-mono text-sm font-bold">{alarm.code}</span>
						<span class="flex-1 text-sm">{alarm.message}</span>
					</a>

					<div>
						{#if alarm.acknowledged}
							<span class="font-mono text-xs text-[#4f5761]">ACK</span>
						{:else}
							<button
								type="button"
								class="cursor-pointer border border-[#1f242a] bg-[#262b30] px-3 py-1 font-mono text-xs text-white hover:bg-[#3c444d]"
								onclick={() => scada.acknowledgeAlarm(alarm.id)}
							>
								ACK
							</button>
						{/if}
					</div>
				</li>
			{/each}
		</ol>
	{/if}
</section>
