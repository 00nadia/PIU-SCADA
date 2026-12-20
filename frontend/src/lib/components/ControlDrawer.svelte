<script lang="ts">
	import { FAULT_OPTIONS } from '#lib/config.js';
	import { scada } from '#lib/scada.svelte.js';
	import type { RecipeId } from '#lib/types.js';

	let planTargetInput = $state(24);
	let planRecipeInput = $state<RecipeId | ''>('');

	function submitPlan() {
		scada.setPlan(planTargetInput, planRecipeInput || undefined);
	}
</script>

{#if scada.drawerOpen}
	<div
		class="fixed inset-0 z-40 bg-[#1c2126]/55"
		aria-hidden="true"
		onclick={() => (scada.drawerOpen = false)}
	></div>
{/if}

<div
	role="dialog"
	aria-modal="true"
	aria-label="Panel sterowania linią"
	class="fixed inset-y-0 right-0 z-50 flex w-full max-w-md flex-col border-l-2 border-[#76808a] bg-[#d6dbe0] text-[#1c2126] transition-transform duration-150 {scada.drawerOpen
		? 'translate-x-0'
		: 'pointer-events-none translate-x-full'}"
>
	<div class="flex items-center justify-between border-b-2 border-[#1b2025] bg-[#262b30] px-5 py-4 text-white">
		<div>
			<h2 class="font-mono text-lg">Sterowanie</h2>
			<p class="font-mono text-xs {scada.statusText.color}">{scada.statusText.label}</p>
			{#if scada.viewMode === 'DIAGNOSTICS' && scada.packmlState}
				<p class="mt-0.5 font-mono text-[11px] text-[#adb5bd]">
					PackML: {scada.packmlState}
					{#if scada.telemetry?.packml_substate && scada.telemetry.packml_substate !== 'NORMAL'}
						· {scada.telemetry.packml_substate}
					{/if}
				</p>
			{/if}
		</div>
		<button
			type="button"
			class="cursor-pointer border border-[#616a73] px-3 py-1 font-mono text-xs text-neutral-200 hover:bg-[#363d44] hover:text-white"
			onclick={() => (scada.drawerOpen = false)}
		>
			Zamknij [Esc]
		</button>
	</div>

	<div class="flex-1 divide-y-2 divide-[#a5adb7] overflow-y-auto">
		<div class="space-y-3 p-5">
			<div class="font-mono text-xs text-[#4f5761]">Ruch linii i przenośnika (Spacja = STOP)</div>
			<div class="grid grid-cols-2 gap-2">
				<button
					type="button"
					disabled={scada.startBlocked}
					onclick={() => scada.sendCommand({ action: 'START' })}
					class="cursor-pointer border border-[#1f242a] bg-[#2b3138] py-3 font-mono text-sm text-white hover:bg-[#3c444d] active:bg-[#181c20] disabled:cursor-not-allowed disabled:opacity-40"
				>
					▶ START
				</button>
				<button
					type="button"
					disabled={scada.stopBlocked}
					onclick={() => scada.sendCommand({ action: 'STOP' })}
					class="cursor-pointer border border-[#5f6873] bg-[#edf0f2] py-3 font-mono text-sm text-[#1c2126] hover:bg-[#c5cbd2] active:bg-[#b5bcc4] disabled:cursor-not-allowed disabled:opacity-40"
				>
					■ STOP
				</button>
			</div>

			<button
				type="button"
				disabled={scada.drainBlocked}
				onclick={() => scada.sendCommand({ action: 'DRAIN_LINE' })}
				class="w-full cursor-pointer border border-[#5f6873] bg-[#e6eaee] py-2 font-mono text-xs font-bold text-[#1c2126] hover:bg-[#c5cbd2] disabled:cursor-not-allowed disabled:opacity-40"
			>
				{scada.isDraining ? '⏳ TRWA DOKOŃCZENIE BUTELEK...' : '⏭ DOKOŃCZ BUTELKI (DRAIN)'}
			</button>

			{#if scada.telemetry?.active_fault}
				<button
					type="button"
					onclick={() => scada.sendCommand({ action: 'RESET_FAULT' })}
					class="w-full cursor-pointer border border-[#78350f] bg-[#b45309] py-2.5 font-mono text-xs font-bold text-white hover:bg-[#92400e]"
				>
					◆ RESET AWARII ({scada.telemetry.active_fault})
				</button>
			{/if}

			{#if scada.telemetry?.estop}
				<button
					type="button"
					disabled={!scada.wsConnected}
					onclick={() => scada.sendCommand({ action: 'RESET_ESTOP' })}
					class="w-full cursor-pointer border border-[#1f242a] bg-[#2b3138] py-2.5 font-mono text-xs font-bold text-white hover:bg-[#3c444d] disabled:opacity-40"
				>
					RESET E-STOP
				</button>
			{:else}
				<button
					type="button"
					disabled={!scada.wsConnected}
					onclick={() => scada.sendCommand({ action: 'ESTOP' })}
					class="w-full cursor-pointer border border-[#7f1d1d] bg-[#b91c1c] py-2.5 font-mono text-xs font-bold text-white hover:bg-[#991b1b] disabled:opacity-40"
				>
					▲ E-STOP
				</button>
			{/if}
		</div>

		<div class="space-y-3 p-5">
			<div class="flex items-center justify-between font-mono text-xs text-[#4f5761]">
				<span>Receptura</span>
				{#if scada.recipeBlocked}
					<span>blokada ({scada.packmlState ?? scada.telemetry?.line_state ?? 'OFFLINE'})</span>
				{/if}
			</div>
			<div class="grid grid-cols-2 gap-2">
				<button
					type="button"
					disabled={scada.recipeBlocked}
					onclick={() => scada.setRecipe('STD')}
					class="cursor-pointer border p-3 text-left font-mono disabled:cursor-not-allowed disabled:opacity-45 {scada.telemetry?.recipe_id === 'STD'
						? 'border-[#1f242a] bg-[#262b30] text-white'
						: 'border-[#7c858f] bg-[#e6eaee] text-[#1c2126] hover:bg-[#c8ced4]'}"
				>
					<div class="text-sm font-bold">STD</div>
					<div class="text-[11px] opacity-80">500 ml · 6 szt.</div>
				</button>
				<button
					type="button"
					disabled={scada.recipeBlocked}
					onclick={() => scada.setRecipe('MINI')}
					class="cursor-pointer border p-3 text-left font-mono disabled:cursor-not-allowed disabled:opacity-45 {scada.telemetry?.recipe_id === 'MINI'
						? 'border-[#1f242a] bg-[#262b30] text-white'
						: 'border-[#7c858f] bg-[#e6eaee] text-[#1c2126] hover:bg-[#c8ced4]'}"
				>
					<div class="text-sm font-bold">MINI</div>
					<div class="text-[11px] opacity-80">250 ml · R2 BYPASS</div>
				</button>
			</div>
		</div>

		<div class="space-y-3 p-5 font-mono">
			<div class="flex items-center justify-between text-xs text-[#4f5761]">
				<span>Plan produkcji (szt. łącznie)</span>
				{#if scada.planActive && scada.planTarget}
					<span class="font-bold text-[#1c2126]">
						{scada.planProduced}/{scada.planTarget} ({scada.planProgressPct.toFixed(0)}%)
					</span>
				{:else if scada.planCompleted}
					<span class="text-[#166534]">UKOŃCZONO ({scada.planProduced})</span>
				{/if}
			</div>

			{#if scada.planActive && scada.planTarget}
				<div class="h-2 w-full overflow-hidden border border-[#5f6873] bg-[#c5cbd2]">
					<div
						class="h-full bg-[#262b30] transition-all duration-200"
						style="width: {scada.planProgressPct}%"
					></div>
				</div>
			{/if}

			<div class="grid grid-cols-2 gap-2">
				<label class="space-y-1 text-[11px] text-[#4f5761]">
					<span>Liczba sztuk</span>
					<input
						type="number"
						min="1"
						step="1"
						bind:value={planTargetInput}
						disabled={scada.planBlocked}
						class="w-full border border-[#7c858f] bg-[#edf0f2] px-2.5 py-2 text-xs text-[#1c2126] disabled:opacity-45"
					/>
				</label>
				<label class="space-y-1 text-[11px] text-[#4f5761]">
					<span>Receptura</span>
					<select
						bind:value={planRecipeInput}
						disabled={scada.planBlocked}
						class="w-full border border-[#7c858f] bg-[#edf0f2] px-2 py-2 text-xs text-[#1c2126] disabled:opacity-45"
					>
						<option value="">Bieżąca</option>
						<option value="STD">STD</option>
						<option value="MINI">MINI</option>
					</select>
				</label>
			</div>

			<div class="grid grid-cols-2 gap-2">
				<button
					type="button"
					disabled={scada.planBlocked}
					onclick={submitPlan}
					class="cursor-pointer border border-[#1f242a] bg-[#2b3138] py-2 text-xs text-white hover:bg-[#3c444d] disabled:cursor-not-allowed disabled:opacity-40"
				>
					Ustaw plan
				</button>
				<button
					type="button"
					disabled={scada.controlsOffline || (!scada.planActive && !scada.planCompleted)}
					onclick={() => scada.clearPlan()}
					class="cursor-pointer border border-[#6d7782] bg-[#e6eaee] py-2 text-xs text-[#1c2126] hover:bg-[#c5cbd2] disabled:cursor-not-allowed disabled:opacity-40"
				>
					Wyczyść plan
				</button>
			</div>
		</div>

		<div class="space-y-3 p-5">
			<div class="font-mono text-xs text-[#4f5761]">Tryb pracy</div>
			<div class="grid grid-cols-2 gap-2">
				<button
					type="button"
					disabled={scada.controlsOffline}
					onclick={() => scada.sendCommand({ action: 'SET_MODE', mode: 'AUTO' })}
					class="cursor-pointer border py-2.5 font-mono text-sm disabled:cursor-not-allowed disabled:opacity-45 {scada.telemetry?.mode === 'AUTO'
						? 'border-[#1f242a] bg-[#262b30] text-white'
						: 'border-[#7c858f] bg-[#e6eaee] text-[#1c2126] hover:bg-[#c8ced4]'}"
				>
					AUTO
				</button>
				<button
					type="button"
					disabled={scada.controlsOffline}
					onclick={() => scada.sendCommand({ action: 'SET_MODE', mode: 'MANUAL' })}
					class="cursor-pointer border py-2.5 font-mono text-sm disabled:cursor-not-allowed disabled:opacity-45 {scada.telemetry?.mode === 'MANUAL'
						? 'border-[#1f242a] bg-[#262b30] text-white'
						: 'border-[#7c858f] bg-[#e6eaee] text-[#1c2126] hover:bg-[#c8ced4]'}"
				>
					MANUAL
				</button>
			</div>
		</div>

		<div class="space-y-3 p-5 font-mono text-sm">
			<div class="text-xs text-[#4f5761]">Zapasy</div>
			<div class="flex items-center justify-between gap-3">
				<span class={scada.magLow ? 'font-bold text-[#92400e]' : 'text-[#1c2126]'}>
					Karuzela: {scada.telemetry?.mag_bottles ?? 0}B / {scada.telemetry?.mag_caps ?? 0}Z
				</span>
				<button
					type="button"
					disabled={scada.controlsOffline}
					onclick={() => scada.sendCommand({ action: 'REFILL_MAG' })}
					class="cursor-pointer border px-3 py-1.5 text-xs disabled:opacity-40 {scada.magLow
						? 'border-[#78350f] bg-[#b45309] text-white hover:bg-[#92400e]'
						: 'border-[#6d7782] bg-[#e6eaee] text-[#1c2126] hover:bg-[#c5cbd2]'}"
				>
					Uzupełnij
				</button>
			</div>
			<div class="flex items-center justify-between gap-3">
				<span class={scada.tankLow ? 'font-bold text-[#92400e]' : 'text-[#1c2126]'}>
					Zbiornik: {(scada.telemetry?.tank_level_pct ?? 0).toFixed(1)}%
				</span>
				<button
					type="button"
					disabled={scada.controlsOffline}
					onclick={() => scada.sendCommand({ action: 'REFILL_TANK' })}
					class="cursor-pointer border px-3 py-1.5 text-xs disabled:opacity-40 {scada.tankLow
						? 'border-[#78350f] bg-[#b45309] text-white hover:bg-[#92400e]'
						: 'border-[#6d7782] bg-[#e6eaee] text-[#1c2126] hover:bg-[#c5cbd2]'}"
				>
					Dolej 100%
				</button>
			</div>
		</div>

		<div class="space-y-2 p-5 font-mono">
			<div class="text-xs text-[#4f5761]">Liczniki produkcji</div>
			<button
				type="button"
				disabled={scada.controlsOffline}
				onclick={() => scada.resetCounters()}
				class="w-full cursor-pointer border border-[#5f6873] bg-[#edf0f2] py-2.5 text-xs font-bold text-[#1c2126] hover:bg-[#c5cbd2] disabled:cursor-not-allowed disabled:opacity-40"
			>
				RESET LICZNIKÓW (RESET_COUNTERS)
			</button>
			<p class="text-[11px] leading-snug text-[#4f5761]">
				Zeruje liczniki partii, butelek OK i odrzutów w kontrolerze; nie kasuje historii w PostgreSQL.
			</p>
		</div>

		{#if scada.viewMode === 'DIAGNOSTICS'}
			<div class="space-y-3 bg-[#cfd4da] p-5">
				<div class="font-mono text-xs text-[#4f5761]">Symulacja awarii (INJECT_FAULT)</div>
				<div class="grid grid-cols-2 gap-2">
					{#each FAULT_OPTIONS as item (item.code)}
						<button
							type="button"
							disabled={scada.controlsOffline}
							onclick={() => scada.injectFault(item.code)}
							class="cursor-pointer border border-[#991b1b] bg-[#ebd8d8] py-2 font-mono text-xs text-[#7f1d1d] hover:bg-[#dfc2c2] disabled:opacity-40"
						>
							{item.label}
						</button>
					{/each}
				</div>
			</div>
		{/if}
	</div>
</div>