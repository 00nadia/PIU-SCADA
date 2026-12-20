<script lang="ts">
	import { scada } from '#lib/scada.svelte.js';

	let styleClasses = $derived.by(() => {
		if (!scada.toast) return '';
		if (scada.toast.tone === 'error') {
			return 'border-[#991b1b] bg-[#fef2f2] text-[#7f1d1d]';
		}
		if (scada.toast.tone === 'warn') {
			return 'border-[#92400e] bg-[#fffbeb] text-[#78350f]';
		}
		return 'border-[#4f5761] bg-[#e4e8ec] text-[#1c2126]';
	});
</script>

{#if scada.toast}
	<div
		role="status"
		aria-live="polite"
		class={`fixed right-4 bottom-4 z-50 flex max-w-md items-start gap-3 border px-3.5 py-2.5 font-mono text-xs shadow-sm ${styleClasses}`}
	>
		<span class="leading-snug">{scada.toast.text}</span>
		<button
			type="button"
			onclick={() => scada.dismissToast()}
			class="shrink-0 opacity-75 hover:opacity-100"
			aria-label="Zamknij powiadomienie"
		>
			✕
		</button>
	</div>
{/if}