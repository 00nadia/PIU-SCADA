<script lang="ts">
  import LineSynoptic from "#lib/components/LineSynoptic.svelte";
  import TrendCharts from "#lib/components/TrendCharts.svelte";
  import { THRESHOLDS } from "#lib/config.js";
  import {
    SEV_META,
    clampPct,
    formatDuration,
    formatTime,
    oeeBarColor,
  } from "#lib/format.js";
  import { scada } from "#lib/scada.svelte.js";

  let previewAlarms = $derived(scada.unackedAlarms.slice(0, 5));
</script>

<section
  class="flex flex-col divide-y-2 divide-[#a5adb7] sm:flex-row sm:divide-x-2 sm:divide-y-0"
>
  <div class="basis-1/4 p-5 hover:bg-[#c8ced4] md:p-6">
    <div class="font-mono text-xs text-[#4f5761]">
      OEE ({scada.currentRecipeMeta.short} · {scada.currentRecipeMeta.cycleS}s)
    </div>
    <div class="mt-1 font-mono text-3xl text-[#1c2126] tabular-nums">
      {(scada.telemetry?.oee_pct ?? 0).toFixed(1)}%
    </div>
    <div class="relative mt-3 h-2 w-full border border-[#7b848e] bg-[#e6eaee]">
      <div
        class="h-full {oeeBarColor(scada.telemetry?.oee_pct)}"
        style="width: {clampPct(scada.telemetry?.oee_pct ?? 0)}%"
      ></div>
      <div
        class="absolute inset-y-0 w-0.5 bg-[#1c2126]"
        style="left: {THRESHOLDS.oeeTarget}%"
        title="Cel OEE: {THRESHOLDS.oeeTarget}%"
      ></div>
    </div>
  </div>

  <div class="basis-1/4 p-5 hover:bg-[#c8ced4] md:p-6">
    <div class="font-mono text-xs text-[#4f5761]">
      Dostępność / Wydajność / Jakość
    </div>
    <div class="mt-2 flex justify-between gap-2 font-mono tabular-nums">
      <div>
        <div class="text-[11px] text-[#4f5761]">D</div>
        <div class="text-lg text-[#1c2126]">
          {(scada.telemetry?.avail_pct ?? 0).toFixed(1)}%
        </div>
      </div>
      <div>
        <div class="text-[11px] text-[#4f5761]">W</div>
        <div class="text-lg text-[#1c2126]">
          {(scada.telemetry?.perf_pct ?? 0).toFixed(1)}%
        </div>
      </div>
      <div>
        <div class="text-[11px] text-[#4f5761]">J</div>
        <div class="text-lg text-[#1c2126]">
          {(scada.telemetry?.qual_pct ?? 100).toFixed(1)}%
        </div>
      </div>
    </div>
    {#if scada.viewMode === "DIAGNOSTICS"}
      <div
        class="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 border-b-2 border-[#a5adb7] bg-[#dce1e6] px-5 py-2 font-mono text-xs text-[#1c2126] tabular-nums md:px-6"
      >
        <span>
          TRYB: <strong>{scada.telemetry?.mode ?? "—"}</strong>
        </span>
        <span>
          R1: <strong>{scada.telemetry?.r1_state ?? "—"}</strong> · R2:
          <strong>{scada.telemetry?.r2_state ?? "—"}</strong> · R3:
          <strong>{scada.telemetry?.r3_state ?? "—"}</strong>
        </span>
        <span>
          ETYK: <strong>{scada.telemetry?.label_state ?? "—"}</strong>
        </span>
        <span>
          PackML substate: <strong>
            {scada.telemetry?.packml_substate ?? "NORMAL"}
          </strong>
        </span>
      </div>
    {/if}
  </div>

  <div class="basis-1/4 p-5 hover:bg-[#c8ced4] md:p-6">
    <div class="font-mono text-xs text-[#4f5761]">
      Produkcja (partii: {scada.telemetry?.batch_count ?? 0})
    </div>
    <div class="mt-1 font-mono text-3xl text-[#1c2126] tabular-nums">
      {scada.telemetry?.bottles_ok ?? 0}
      <span
        class="text-base {scada.rejectsTotal > 0
          ? 'text-[#991b1b]'
          : 'text-[#4f5761]'}"
      >
        / {scada.rejectsTotal} odrz.
      </span>
    </div>
    <div class="mt-2 font-mono text-[11px] text-[#4f5761] tabular-nums">
      Doza: {scada.telemetry?.reject_dose ?? 0} · Zakr.: {scada.telemetry
        ?.reject_no_cap ?? 0} · Etyk.: {scada.telemetry?.reject_label ?? 0}
    </div>
  </div>

  <div class="basis-1/4 p-5 hover:bg-[#c8ced4] md:p-6">
    <div
      class="flex items-center justify-between gap-2 font-mono text-xs text-[#4f5761]"
    >
      <span>Aktywne alarmy</span>
      <a href="/alarms" class="text-[#1c2126] underline">Wszystkie</a>
    </div>
    <div
      class="mt-1 font-mono text-3xl tabular-nums {scada.criticalBannerAlarm
        ? 'text-[#991b1b]'
        : scada.unackedAlarms.length > 0
          ? 'text-[#92400e]'
          : 'text-[#1c2126]'}"
    >
      {scada.unackedAlarms.length}
    </div>
    <div class="mt-2 font-mono text-[11px] text-[#4f5761]">
      Łącznie wpisów: {scada.alarms.length}
    </div>
  </div>
</section>

<section
  class="grid grid-cols-1 divide-y-2 divide-[#a5adb7] lg:grid-cols-[minmax(0,1.65fr)_minmax(290px,0.9fr)] lg:divide-x-2 lg:divide-y-0"
>
  <div class="min-w-0 p-5 md:p-6">
    <LineSynoptic />
  </div>
  <TrendCharts />
</section>

<section class="w-full">
  <div class="flex items-center justify-between px-5 py-3 md:px-8">
    <h2 class="font-mono text-xs text-[#4f5761]">
      Niepotwierdzone alarmy (L1)
    </h2>
    <div class="flex gap-4 font-mono text-xs">
      {#if scada.unackedAlarms.length > 0}
        <button
          type="button"
          class="cursor-pointer text-[#1c2126] underline"
          onclick={() => scada.acknowledgeAll()}
        >
          ACK wszystkie
        </button>
      {/if}
      <a href="/alarms" class="text-[#3f464e] hover:text-[#1c2126]">
        Lista alarmów →
      </a>
    </div>
  </div>

  {#if previewAlarms.length === 0}
    <p
      class="border-t-2 border-[#a5adb7] px-5 py-5 font-mono text-xs text-[#4f5761] md:px-8"
    >
      Brak niepotwierdzonych alarmów.
    </p>
  {:else}
    <ol class="divide-y divide-[#a5adb7] border-t-2 border-[#a5adb7]">
      {#each previewAlarms as alarm (alarm.id)}
        <li>
          <a
            href="/alarms/{alarm.id}"
            class="flex flex-col gap-2 px-5 py-3.5 hover:bg-[#c8ced4] active:bg-[#b8c0c8] md:flex-row md:items-center md:px-8"
          >
            <span
              class="basis-1/6 font-mono text-xs text-[#4f5761] tabular-nums"
            >
              {formatTime(alarm.ts)}
            </span>
            <span
              class="basis-1/6 font-mono text-xs font-bold {SEV_META[
                alarm.severity
              ].textCls}"
            >
              {SEV_META[alarm.severity].symbol}
              {alarm.severity}
            </span>
            <span class="basis-1/6 font-mono text-sm">{alarm.code}</span>
            <span class="flex-1 text-sm">{alarm.message}</span>
            <span class="font-mono text-xs text-[#3f464e]">Szczegóły →</span>
          </a>
        </li>
      {/each}
    </ol>
  {/if}
</section>
