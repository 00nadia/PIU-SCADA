<script lang="ts">
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
</script>

<div class="flex min-h-[70vh] w-full flex-col items-center justify-center gap-5 bg-[#d6dbe0] px-6 text-center font-mono text-[#1c2126]">
	<div class="border-l-4 border-[#b91c1c] bg-[#e6eaee] px-8 py-6 text-left">
		<div class="text-xs text-[#991b1b]">▲ BŁĄD ROUTINGU / API</div>
		<h1 class="mt-2 text-3xl md:text-4xl">
			{page.status} {page.error?.message ?? 'Wystąpił błąd'}
		</h1>
		<p class="mt-2 text-xs text-[#4f5761]">Sprawdź adres URL lub wróć do widoku linii.</p>
		<div class="mt-5 flex gap-3">
			<a
				href={resolve('/')}
				class="border border-[#1f242a] bg-[#262b30] px-4 py-2 text-xs text-white hover:bg-[#3c444d]"
			>
				Powrót do linii
			</a>
			<a
				href={resolve('/alarms')}
				class="border border-[#6d7782] bg-[#d6dbe0] px-4 py-2 text-xs text-[#1c2126] hover:bg-[#c5cbd2]"
			>
				Lista alarmów
			</a>
		</div>
	</div>
</div>