<script lang="ts">
	import { clampPct, robotVisual } from '#lib/format.js';
	import { scada } from '#lib/scada.svelte.js';

	let r1Visual = $derived(robotVisual(scada.telemetry?.r1_state));
	let r2Visual = $derived(robotVisual(scada.telemetry?.r2_state));
	let r3Visual = $derived(robotVisual(scada.telemetry?.r3_state));
	let convVisual = $derived(robotVisual(scada.conveyorState));
	let tankFillH = $derived((clampPct(scada.telemetry?.tank_level_pct ?? 0) / 100) * 62);
	let slotIndices = $derived(
		Array.from({ length: scada.currentRecipeMeta.batchSize }, (_, i) => i)
	);
</script>

<div>
	<div class="mb-3 flex flex-wrap items-baseline justify-between gap-2 font-mono">
		<h2 class="text-xs text-[#4f5761]">
			Schemat synoptyczny (L2) — kliknij urządzenie, aby otworzyć szczegóły
		</h2>
		<div class="flex items-center gap-3 text-xs">
			{#if scada.viewMode === 'DIAGNOSTICS' && scada.packmlState}
				<span class="border border-[#76808a] bg-[#e4e8ec] px-1.5 py-0.5 text-[#1c2126]">
					PackML: {scada.packmlState}
					{#if scada.telemetry?.packml_state_code !== undefined}
						({scada.telemetry.packml_state_code})
					{/if}
					{#if scada.telemetry?.packml_substate && scada.telemetry.packml_substate !== 'NORMAL'}
						· {scada.telemetry.packml_substate}
					{/if}
				</span>
			{/if}
			<span class="text-[#1c2126]">{scada.currentRecipeMeta.label}</span>
		</div>
	</div>

	<div class="border border-[#9aa3ad] bg-[#cdd2d8] p-2">
		<svg
			viewBox="0 0 600 366"
			class="block h-auto w-full"
			aria-label="Schemat synoptyczny 3-robotowej linii rozlewniczej"
		>
			<defs>
				<marker
					id="arr-n"
					viewBox="0 0 10 10"
					refX="8"
					refY="5"
					markerWidth="6"
					markerHeight="6"
					orient="auto-start-reverse"
				>
					<path d="M 0 1 L 10 5 L 0 9 z" fill="#3f464e" />
				</marker>
				<marker
					id="arr-rej"
					viewBox="0 0 10 10"
					refX="8"
					refY="5"
					markerWidth="6"
					markerHeight="6"
					orient="auto-start-reverse"
				>
					<path d="M 0 1 L 10 5 L 0 9 z" fill="#b91c1c" />
				</marker>
			</defs>

			<!-- Przepływ między stacjami -->
			<line x1="110" y1="81" x2="139" y2="81" stroke="#3f464e" stroke-width="1.8" marker-end="url(#arr-n)" />
			<line x1="258" y1="81" x2="285" y2="81" stroke="#3f464e" stroke-width="1.8" marker-end="url(#arr-n)" />
			<line x1="408" y1="81" x2="437" y2="81" stroke="#3f464e" stroke-width="1.8" marker-end="url(#arr-n)" />

			<!-- Połączenia do przenośnika -->
			<line x1="200" y1="126" x2="200" y2="154" stroke="#5c6570" stroke-width="1.5" />
			<line x1="348" y1="136" x2="348" y2="154" stroke="#5c6570" stroke-width="1.5" />
			<line x1="503" y1="126" x2="503" y2="154" stroke="#5c6570" stroke-width="1.5" />
			<line x1="503" y1="186" x2="503" y2="217" stroke="#3f464e" stroke-width="1.8" marker-end="url(#arr-n)" />

			<!-- Wyjście OK -->
			<line x1="440" y1="272" x2="381" y2="272" stroke="#1f242a" stroke-width="1.8" marker-end="url(#arr-n)" />
			<text x="410" y="263" text-anchor="middle" fill="#1f242a" font-size="10.5" font-family="monospace">
				OK
			</text>

			<!-- Ścieżka odrzutów -->
			<path
				d="M 503 324 L 503 346 L 99 346 L 99 327"
				fill="none"
				stroke="#b91c1c"
				stroke-width="1.8"
				stroke-dasharray="5 4"
				marker-end="url(#arr-rej)"
			/>
			<text x="301" y="360" text-anchor="middle" fill="#7f1d1d" font-size="9.5" font-family="monospace">
				ODRZUT (DOZA / BRAK ZAKRĘTKI / ETYKIETA)
			</text>

			<!-- Karuzela -->
			<a href="/stations/karuzela" aria-label="Karuzela" class="cursor-pointer hover:opacity-85">
				<g transform="translate(68, 81)">
					<circle
						r="42"
						fill={scada.magLow ? '#b45309' : '#e4e8ec'}
						stroke={scada.magLow ? '#78350f' : '#3f464e'}
						stroke-width="2"
					/>
					<circle
						r="34"
						fill="none"
						stroke={scada.magLow ? '#fde68a' : '#7b848e'}
						stroke-width="1.2"
						stroke-dasharray="5 5"
					/>
					<text y="-11" text-anchor="middle" fill={scada.magLow ? '#ffffff' : '#3f464e'} font-size="9.5" font-family="monospace">
						KARUZELA
					</text>
					<text y="6" text-anchor="middle" fill={scada.magLow ? '#ffffff' : '#1c2126'} font-size="11" font-family="monospace">
						B: {scada.telemetry?.mag_bottles ?? 0}
					</text>
					<text y="20" text-anchor="middle" fill={scada.magLow ? '#fef3c7' : '#3f464e'} font-size="10.5" font-family="monospace">
						Z: {scada.telemetry?.mag_caps ?? 0}
					</text>
				</g>
				{#if scada.magLow}
					<text x="68" y="140" text-anchor="middle" fill="#92400e" font-size="9.5" font-family="monospace" font-weight="700">
						◆ MAG_LOW
					</text>
				{/if}
			</a>

			<!-- R1 -->
			<a href="/stations/r1" aria-label="R1 Podawanie" class="cursor-pointer hover:opacity-85">
				<g transform="translate(142, 36)">
					<rect width="116" height="90" fill={r1Visual.fill} stroke={r1Visual.stroke} stroke-width="1.8" />
					<text x="58" y="21" text-anchor="middle" fill={r1Visual.text} font-size="11" font-family="monospace">
						R1 Podawanie
					</text>
					<circle cx="58" cy="47" r="11" fill="none" stroke={r1Visual.text} stroke-width="1.5" />
					<line x1="58" y1="47" x2="66" y2="41" stroke={r1Visual.text} stroke-width="1.8" />
					<text x="58" y="77" text-anchor="middle" fill={r1Visual.text} font-size="10.5" font-family="monospace">
						{r1Visual.symbol} {r1Visual.label}
					</text>
				</g>
			</a>

			<!-- Dozownik -->
			<a href="/stations/dozownik" aria-label="Dozownik" class="cursor-pointer hover:opacity-85">
				<g transform="translate(288, 26)">
					<rect
						width="120"
						height="110"
						fill={scada.tankLow ? '#fef3c7' : '#e4e8ec'}
						stroke={scada.tankLow ? '#b45309' : '#3f464e'}
						stroke-width="2"
					/>
					<text x="60" y="19" text-anchor="middle" fill="#1c2126" font-size="10.5" font-family="monospace">
						Dozownik
					</text>
					<rect x="14" y="30" width="24" height="66" fill="#cdd2d8" stroke="#4f5761" stroke-width="1.2" />
					<rect
						x="16"
						y={32 + (62 - tankFillH)}
						width="20"
						height={tankFillH}
						fill={scada.tankLow ? '#b45309' : '#4a5562'}
					/>
					<line x1="12" y1="81.6" x2="40" y2="81.6" stroke="#b45309" stroke-width="1.2" stroke-dasharray="2 2" />
					<text x="79" y="54" text-anchor="middle" fill="#1c2126" font-size="15" font-family="monospace">
						{(scada.telemetry?.tank_level_pct ?? 0).toFixed(0)}%
					</text>
					<text x="79" y="71" text-anchor="middle" fill="#4f5761" font-size="10" font-family="monospace">
						{scada.currentRecipeMeta.doseMl} ml
					</text>
					<text x="79" y="90" text-anchor="middle" fill={scada.tankLow ? '#92400e' : '#3f464e'} font-size="9.5" font-family="monospace">
						{scada.tankLow ? '◆ TANK_LOW' : 'OK'}
					</text>
				</g>
			</a>

			<!-- R2 -->
			<a href="/stations/r2" aria-label="R2 Zakrętka" class="cursor-pointer hover:opacity-85">
				<g transform="translate(440, 36)" opacity={r2Visual.opacity}>
					<rect
						width="126"
						height="90"
						fill={r2Visual.fill}
						stroke={r2Visual.stroke}
						stroke-width="1.8"
						stroke-dasharray={r2Visual.dashed ? '5 3' : undefined}
					/>
					<text x="63" y="21" text-anchor="middle" fill={r2Visual.text} font-size="11" font-family="monospace">
						R2 Zakrętka
					</text>
					<circle cx="63" cy="47" r="11" fill="none" stroke={r2Visual.text} stroke-width="1.5" />
					{#if scada.telemetry?.r2_state === 'BYPASS'}
						<line x1="55" y1="55" x2="71" y2="39" stroke={r2Visual.text} stroke-width="1.8" />
					{:else}
						<line x1="63" y1="47" x2="63" y2="38" stroke={r2Visual.text} stroke-width="1.8" />
					{/if}
					<text x="63" y="77" text-anchor="middle" fill={r2Visual.text} font-size="10.5" font-family="monospace">
						{r2Visual.symbol} {r2Visual.label}
					</text>
				</g>
			</a>

			<!-- Przenośnik główny -->
			<a href="/stations/przenosnik" aria-label="Przenośnik główny" class="cursor-pointer hover:opacity-85">
				<g transform="translate(142, 154)">
					<rect
						width="424"
						height="32"
						fill={convVisual.fill}
						stroke={convVisual.stroke}
						stroke-width="1.8"
					/>
					<text x="16" y="20" fill={convVisual.text} font-size="10.5" font-family="monospace">
						PRZENOŚNIK GŁÓWNY
					</text>
					<text x="408" y="20" text-anchor="end" fill={convVisual.text} font-size="10.5" font-family="monospace">
						{scada.telemetry?.active_fault === 'JAM_CONV'
							? '▲ JAM_CONV'
							: `${convVisual.symbol} ${convVisual.label}`}
					</text>
				</g>
			</a>

			<!-- R3 -->
			<a href="/stations/r3" aria-label="R3 Pakowacz" class="cursor-pointer hover:opacity-85">
				<g transform="translate(440, 220)">
					<rect width="126" height="104" fill={r3Visual.fill} stroke={r3Visual.stroke} stroke-width="1.8" />
					<text x="63" y="22" text-anchor="middle" fill={r3Visual.text} font-size="11" font-family="monospace">
						R3 Pakowacz
					</text>
					<circle cx="63" cy="50" r="12" fill="none" stroke={r3Visual.text} stroke-width="1.5" />
					<line x1="63" y1="50" x2="52" y2="50" stroke={r3Visual.text} stroke-width="1.8" />
					<text x="63" y="80" text-anchor="middle" fill={r3Visual.text} font-size="10.5" font-family="monospace">
						{r3Visual.symbol} {r3Visual.label}
					</text>
					<text x="63" y="95" text-anchor="middle" fill={r3Visual.text} font-size="9" font-family="monospace" opacity="0.8">
						OK / Odrzut
					</text>
				</g>
			</a>

			<!-- Paczka -->
			<a href="/stations/paczka" aria-label="Paczka wyjściowa" class="cursor-pointer hover:opacity-85">
				<g transform="translate(204, 220)">
					<rect width="174" height="104" fill="#e4e8ec" stroke="#3f464e" stroke-width="1.6" />
					<text x="12" y="20" fill="#1c2126" font-size="10.5" font-family="monospace">
						Paczka #{(scada.telemetry?.batch_count ?? 0) + 1}
					</text>
					<text x="162" y="20" text-anchor="end" fill="#3f464e" font-size="10.5" font-family="monospace">
						{scada.telemetry?.batch_fill ?? 0}/{scada.currentRecipeMeta.batchSize}
					</text>

					{#each slotIndices as idx (idx)}
						{@const gap = 5}
						{@const cols = scada.currentRecipeMeta.cols}
						{@const rows = scada.currentRecipeMeta.rows}
						{@const cw = (150 - (cols - 1) * gap) / cols}
						{@const ch = (62 - (rows - 1) * gap) / rows}
						{@const sx = 12 + (idx % cols) * (cw + gap)}
						{@const sy = 30 + Math.floor(idx / cols) * (ch + gap)}
						{@const filled = idx < (scada.telemetry?.batch_fill ?? 0)}
						<rect
							x={sx}
							y={sy}
							width={cw}
							height={ch}
							fill={filled ? scada.currentRecipeMeta.slotFill : '#d6dbe0'}
							stroke={filled ? '#1f242a' : '#7b848e'}
							stroke-width="1.1"
							stroke-dasharray={filled ? undefined : '3 2'}
						/>
					{/each}
				</g>
			</a>

			<!-- Kosz odrzutów -->
			<a href="/stations/odrzuty" aria-label="Kosz odrzutów" class="cursor-pointer hover:opacity-85">
				<g transform="translate(26, 220)">
					<rect
						width="146"
						height="104"
						fill={scada.rejectsTotal > 0 ? '#efe1e1' : '#e4e8ec'}
						stroke={scada.rejectsTotal > 0 ? '#b91c1c' : '#3f464e'}
						stroke-width="1.6"
					/>
					<text x="73" y="20" text-anchor="middle" fill={scada.rejectsTotal > 0 ? '#7f1d1d' : '#1c2126'} font-size="10.5" font-family="monospace">
						Kosz odrzutów
					</text>
					<text x="73" y="51" text-anchor="middle" fill={scada.rejectsTotal > 0 ? '#991b1b' : '#1c2126'} font-size="22" font-family="monospace">
						{scada.rejectsTotal}
					</text>
					<text x="73" y="73" text-anchor="middle" fill="#3f464e" font-size="9.5" font-family="monospace">
						DOZA: {scada.telemetry?.reject_dose ?? 0} · ZAKR: {scada.telemetry?.reject_no_cap ?? 0}
					</text>
					<text x="73" y="88" text-anchor="middle" fill="#4f5761" font-size="9.5" font-family="monospace">
						ETYKIETA: {scada.telemetry?.reject_label ?? 0}
					</text>
				</g>
			</a>
		</svg>
	</div>
</div>