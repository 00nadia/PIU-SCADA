<script lang="ts">
	import { clampPct, robotVisual } from '#lib/format.js';
	import { scada } from '#lib/scada.svelte.js';

	let r1Visual = $derived(robotVisual(scada.telemetry?.r1_state));
	let r2Visual = $derived(robotVisual(scada.telemetry?.r2_state));
	let r3Visual = $derived(robotVisual(scada.telemetry?.r3_state));
	let convVisual = $derived(robotVisual(scada.conveyorState));
	let tankFillH = $derived((clampPct(scada.telemetry?.tank_level_pct ?? 0) / 100) * 60);
	let slotIndices = $derived(
		Array.from({ length: scada.currentRecipeMeta.batchSize }, (_, i) => i)
	);
	let convJamFault = $derived(scada.telemetry?.active_fault === 'JAM_CONV');
</script>

<div>
	<div class="mb-3 flex flex-wrap items-baseline justify-between gap-2 font-mono">
		<h2 class="text-xs text-[#4f5761]">
			Schemat synoptyczny (L2, układ L — Webots) — kliknij urządzenie, aby otworzyć szczegóły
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
			viewBox="0 0 640 420"
			class="block h-auto w-full"
			aria-label="Schemat synoptyczny linii rozlewniczej w kształcie litery L (Webots)"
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

			<!-- Ramię 1 (+X): Karuzela butelek -> R1 -> Dozownik -> R2 (narożnik L) -->
			<line x1="104" y1="78" x2="134" y2="78" stroke="#3f464e" stroke-width="1.8" marker-end="url(#arr-n)" />
			<line x1="242" y1="78" x2="272" y2="78" stroke="#3f464e" stroke-width="1.8" marker-end="url(#arr-n)" />
			<line x1="392" y1="78" x2="432" y2="78" stroke="#3f464e" stroke-width="1.8" marker-end="url(#arr-n)" />

			<!-- Magazyn zakrętek (CAROUSEL_CAPS) -> R2 -->
			<line x1="566" y1="78" x2="546" y2="78" stroke="#3f464e" stroke-width="1.6" stroke-dasharray="4 3" marker-end="url(#arr-n)" />

			<!-- Ramię 2 (-Y): R2 -> Etykieciarka/CONV_2 -> QC Gate -> R3 -->
			<line x1="494" y1="126" x2="494" y2="152" stroke="#3f464e" stroke-width="1.8" marker-end="url(#arr-n)" />
			<line x1="494" y1="202" x2="494" y2="226" stroke="#3f464e" stroke-width="1.8" marker-end="url(#arr-n)" />
			<line x1="494" y1="274" x2="494" y2="298" stroke="#3f464e" stroke-width="1.8" marker-end="url(#arr-n)" />

			<!-- Rozdział R3: OK (w lewo do paczki) oraz REJECT (do kosza) -->
			<line x1="434" y1="342" x2="388" y2="342" stroke="#3f464e" stroke-width="1.8" marker-end="url(#arr-n)" />
			<text x="411" y="333" text-anchor="middle" fill="#3f464e" font-size="10" font-family="monospace">
				OK
			</text>

			<path
				d="M 494 384 L 494 402 L 106 402 L 106 388"
				fill="none"
				stroke="#b91c1c"
				stroke-width="1.8"
				stroke-dasharray="5 4"
				marker-end="url(#arr-rej)"
			/>
			<text x="300" y="415" text-anchor="middle" fill="#7f1d1d" font-size="9.5" font-family="monospace">
				REJECT (DOZA / BRAK ZAKRĘTKI / ETYKIETA)
			</text>

			<!-- 1. Karuzela butelek -->
			<a href="/stations/karuzela" aria-label="Karuzela butelek" class="cursor-pointer hover:opacity-85">
				<title>Magazyn butelek (CAROUSEL)</title>
				<g transform="translate(64, 78)">
					<circle
						r="40"
						fill={scada.bottleMagLow ? '#b45309' : '#e4e8ec'}
						stroke={scada.bottleMagLow ? '#78350f' : '#3f464e'}
						stroke-width="2"
					/>
					<text y="-10" text-anchor="middle" fill={scada.bottleMagLow ? '#ffffff' : '#3f464e'} font-size="9" font-family="monospace">
						BUTELEK
					</text>
					<text y="6" text-anchor="middle" fill={scada.bottleMagLow ? '#ffffff' : '#1c2126'} font-size="12" font-family="monospace">
						{scada.telemetry?.mag_bottles ?? 0}
					</text>
					<text y="21" text-anchor="middle" fill={scada.bottleMagLow ? '#fef3c7' : '#4f5761'} font-size="9" font-family="monospace">
						MAG_B
					</text>
				</g>
			</a>

			<!-- 2. R1 -->
			<a href="/stations/r1" aria-label="R1 Podawanie" class="cursor-pointer hover:opacity-85">
				<title>R1 Podawanie</title>
				<g transform="translate(136, 34)">
					<rect width="106" height="88" fill={r1Visual.fill} stroke={r1Visual.stroke} stroke-width="1.8" />
					<text x="53" y="20" text-anchor="middle" fill={r1Visual.text} font-size="10.5" font-family="monospace">
						R1 Podawanie
					</text>
					<circle cx="53" cy="46" r="10" fill="none" stroke={r1Visual.text} stroke-width="1.5" />
					<line x1="53" y1="46" x2="61" y2="40" stroke={r1Visual.text} stroke-width="1.8" />
					<text x="53" y="75" text-anchor="middle" fill={r1Visual.text} font-size="10" font-family="monospace">
						{r1Visual.symbol} {r1Visual.label}
					</text>
				</g>
			</a>

			<!-- 3. Dozownik (CONVEYOR_1) -->
			<a href="/stations/dozownik" aria-label="Dozownik" class="cursor-pointer hover:opacity-85">
				<title>Dozownik / Przenośnik 1</title>
				<g transform="translate(274, 26)">
					<rect
						width="118"
						height="104"
						fill={scada.tankLow ? '#fef3c7' : '#e4e8ec'}
						stroke={scada.tankLow ? '#b45309' : '#3f464e'}
						stroke-width="2"
					/>
					<text x="59" y="18" text-anchor="middle" fill="#1c2126" font-size="10.5" font-family="monospace">
						Dozownik
					</text>
					<rect x="14" y="28" width="22" height="64" fill="#cdd2d8" stroke="#4f5761" stroke-width="1.2" />
					<rect
						x="16"
						y={30 + (60 - tankFillH)}
						width="18"
						height={tankFillH}
						fill={scada.tankLow ? '#b45309' : '#4a5562'}
					/>
					<text x="79" y="52" text-anchor="middle" fill="#1c2126" font-size="15" font-family="monospace">
						{(scada.telemetry?.tank_level_pct ?? 0).toFixed(0)}%
					</text>
					<text x="79" y="69" text-anchor="middle" fill="#4f5761" font-size="10" font-family="monospace">
						{scada.currentRecipeMeta.doseMl} ml
					</text>
					<text x="79" y="88" text-anchor="middle" fill={scada.tankLow ? '#92400e' : '#3f464e'} font-size="9.5" font-family="monospace">
						{scada.tankLow ? '◆ TANK_LOW' : 'CONV_1'}
					</text>
				</g>
			</a>

			<!-- 4. R2 (narożnik L — zakręcanie) -->
			<a href="/stations/r2" aria-label="R2 Zakrętka" class="cursor-pointer hover:opacity-85">
				<title>R2 Zakręcanie (obsługuje BYPASS w MINI)</title>
				<g transform="translate(434, 34)" opacity={r2Visual.opacity}>
					<rect
						width="112"
						height="90"
						fill={r2Visual.fill}
						stroke={r2Visual.stroke}
						stroke-width="1.8"
						stroke-dasharray={r2Visual.dashed ? '5 3' : undefined}
					/>
					<text x="56" y="20" text-anchor="middle" fill={r2Visual.text} font-size="10.5" font-family="monospace">
						R2 Zakrętka
					</text>
					<circle cx="56" cy="46" r="10" fill="none" stroke={r2Visual.text} stroke-width="1.5" />
					{#if scada.telemetry?.r2_state === 'BYPASS'}
						<line x1="48" y1="54" x2="64" y2="38" stroke={r2Visual.text} stroke-width="1.8" />
					{:else}
						<line x1="56" y1="46" x2="56" y2="37" stroke={r2Visual.text} stroke-width="1.8" />
					{/if}
					<text x="56" y="75" text-anchor="middle" fill={r2Visual.text} font-size="10" font-family="monospace">
						{r2Visual.symbol} {r2Visual.label}
					</text>
				</g>
			</a>

			<!-- 5. Magazyn zakrętek (CAROUSEL_CAPS) -->
			<a href="/stations/karuzela" aria-label="Magazyn zakrętek" class="cursor-pointer hover:opacity-85">
				<title>Magazyn zakrętek (CAROUSEL_CAPS)</title>
				<g transform="translate(598, 78)">
					<circle
						r="30"
						fill={scada.capMagLow ? '#b45309' : '#e4e8ec'}
						stroke={scada.capMagLow ? '#78350f' : '#3f464e'}
						stroke-width="1.8"
					/>
					<text y="-7" text-anchor="middle" fill={scada.capMagLow ? '#ffffff' : '#3f464e'} font-size="8.5" font-family="monospace">
						ZAKR.
					</text>
					<text y="9" text-anchor="middle" fill={scada.capMagLow ? '#ffffff' : '#1c2126'} font-size="11.5" font-family="monospace">
						{scada.telemetry?.mag_caps ?? 0}
					</text>
				</g>
			</a>

			<!-- 6. Etykieciarka (CONVEYOR_2 — LABELER) -->
			<a href="/stations/przenosnik" aria-label="Etykieciarka i przenośnik 2" class="cursor-pointer hover:opacity-85">
				<title>Etykieciarka / Przenośnik 2 (wspólny kod JAM_CONV)</title>
				<g transform="translate(414, 152)">
					<rect
						width="160"
						height="48"
						fill={convJamFault ? '#efe1e1' : convVisual.fill}
						stroke={convJamFault ? '#b91c1c' : convVisual.stroke}
						stroke-width="1.8"
					/>
					<text x="80" y="20" text-anchor="middle" fill={convJamFault ? '#7f1d1d' : convVisual.text} font-size="10.5" font-family="monospace">
						ETYKIECIARKA (CONV_2)
					</text>
					<text x="80" y="36" text-anchor="middle" fill={convJamFault ? '#991b1b' : convVisual.text} font-size="9.5" font-family="monospace">
						{convJamFault ? '▲ JAM_CONV' : `${convVisual.symbol} ${convVisual.label}`}
					</text>
				</g>
			</a>

			<!-- 7. Bramka QC (QC_GATE) -->
			<a href="/stations/przenosnik" aria-label="Bramka kontroli jakości QC" class="cursor-pointer hover:opacity-85">
				<title>Bramka QC (wspólny kod JAM_CONV)</title>
				<g transform="translate(414, 226)">
					<rect
						width="160"
						height="46"
						fill={convJamFault ? '#efe1e1' : '#e4e8ec'}
						stroke={convJamFault ? '#b91c1c' : '#3f464e'}
						stroke-width="1.8"
					/>
					<text x="80" y="20" text-anchor="middle" fill="#1c2126" font-size="10.5" font-family="monospace">
						QC_GATE (SKANER)
					</text>
					<text x="80" y="35" text-anchor="middle" fill="#4f5761" font-size="9.5" font-family="monospace">
						OK: {scada.telemetry?.bottles_ok ?? 0} · NG: {scada.rejectsTotal}
					</text>
				</g>
			</a>

			<!-- 8. R3 Pakowacz -->
			<a href="/stations/r3" aria-label="R3 Pakowacz" class="cursor-pointer hover:opacity-85">
				<title>R3 Pakowacz</title>
				<g transform="translate(436, 298)">
					<rect width="116" height="86" fill={r3Visual.fill} stroke={r3Visual.stroke} stroke-width="1.8" />
					<text x="58" y="20" text-anchor="middle" fill={r3Visual.text} font-size="10.5" font-family="monospace">
						R3 Pakowacz
					</text>
					<circle cx="58" cy="45" r="10" fill="none" stroke={r3Visual.text} stroke-width="1.5" />
					<text x="58" y="73" text-anchor="middle" fill={r3Visual.text} font-size="10" font-family="monospace">
						{r3Visual.symbol} {r3Visual.label}
					</text>
				</g>
			</a>

			<!-- 9. Paczka / OK_CRATE -->
			<a href="/stations/paczka" aria-label="Skrzynka OK i paczka" class="cursor-pointer hover:opacity-85">
				<title>Skrzynka OK i paczka</title>
				<g transform="translate(208, 286)">
					<rect width="178" height="102" fill="#e4e8ec" stroke="#3f464e" stroke-width="1.6" />
					<text x="10" y="19" fill="#1c2126" font-size="10" font-family="monospace">
						OK #{(scada.telemetry?.batch_count ?? 0) + 1}
					</text>
					<text x="168" y="19" text-anchor="end" fill="#1c2126" font-size="10" font-family="monospace">
						{scada.telemetry?.batch_fill ?? 0}/{scada.currentRecipeMeta.batchSize}
					</text>

					{#each slotIndices as idx (idx)}
						{@const gap = 4}
						{@const cols = scada.currentRecipeMeta.cols}
						{@const rows = scada.currentRecipeMeta.rows}
						{@const cw = (158 - (cols - 1) * gap) / cols}
						{@const ch = (64 - (rows - 1) * gap) / rows}
						{@const sx = 10 + (idx % cols) * (cw + gap)}
						{@const sy = 28 + Math.floor(idx / cols) * (ch + gap)}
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

			<!-- 10. Kosz odrzutów / REJECT_BIN -->
			<a href="/stations/odrzuty" aria-label="Kosz odrzutów" class="cursor-pointer hover:opacity-85">
				<title>Kosz odrzutów (Doza / Brak zakrętki / Etykieta)</title>
				<g transform="translate(26, 286)">
					<rect
						width="156"
						height="102"
						fill={scada.rejectsTotal > 0 ? '#efe1e1' : '#e4e8ec'}
						stroke={scada.rejectsTotal > 0 ? '#b91c1c' : '#3f464e'}
						stroke-width="1.8"
					/>
					<text x="78" y="19" text-anchor="middle" fill={scada.rejectsTotal > 0 ? '#7f1d1d' : '#1c2126'} font-size="10" font-family="monospace">
						Kosz odrzutów
					</text>
					<text x="78" y="49" text-anchor="middle" fill={scada.rejectsTotal > 0 ? '#991b1b' : '#1c2126'} font-size="21" font-family="monospace">
						{scada.rejectsTotal}
					</text>
					<text x="78" y="70" text-anchor="middle" fill="#3f464e" font-size="9" font-family="monospace">
						Doza:{scada.telemetry?.reject_dose ?? 0} Zakr:{scada.telemetry?.reject_no_cap ?? 0} Etyk:{scada.telemetry?.reject_label ?? 0}
					</text>
				</g>
			</a>
		</svg>
	</div>
</div>