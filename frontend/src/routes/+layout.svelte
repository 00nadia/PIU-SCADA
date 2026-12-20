<script lang="ts">
  import "./layout.css";
  import { page } from "$app/state";
  import { resolve } from "$app/paths";
  import ControlDrawer from "#lib/components/ControlDrawer.svelte";
  import Toast from "#lib/components/Toast.svelte";
  import { scada } from "#lib/scada.svelte.js";

  let { children } = $props();

  let pathname = $derived(page.url.pathname);

  $effect(() => {
    return scada.connect();
  });

  function handleKeyDown(event: KeyboardEvent) {
    if (event.code === "Escape" && scada.drawerOpen) {
      scada.drawerOpen = false;
      return;
    }

    const target = event.target as HTMLElement | null;

    if (
      target &&
      ["INPUT", "TEXTAREA", "SELECT", "BUTTON", "A"].includes(target.tagName)
    ) {
      return;
    }

    if (event.code === "Space" && !event.repeat) {
      event.preventDefault();
      scada.sendCommand({ action: "STOP" }, "KLAWIATURA");
    }
  }
</script>

<svelte:head>
  <title>PIU-SCADA · {scada.telemetry?.line_id ?? "line-1"}</title>
</svelte:head>

<svelte:window onkeydown={handleKeyDown} />

<div class="min-h-screen w-full overflow-x-hidden bg-[#d6dbe0] text-[#1c2126]">
  <header
    class="w-full border-b-2 border-[#161a1e] bg-[#262b30] px-5 py-4 text-neutral-200 md:px-8"
  >
    <div class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <a
          href={resolve("/")}
          class="font-mono text-2xl font-normal tracking-tight text-white hover:opacity-90 md:text-3xl"
        >
          PIU-SCADA / {scada.telemetry?.line_id ?? "line-1"}
        </a>

        <p class="mt-1 font-mono text-xs {scada.statusText.color}">
          {scada.statusText.label} · WS: {scada.wsConnected ? "OK" : "BRAK"} · Linia:
          {scada.lineOnline ? "ONLINE" : "OFFLINE"} · Receptura:
          {scada.currentRecipeMeta.short}
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-4">
        <nav class="flex gap-4 font-mono text-sm" aria-label="Nawigacja główna">
          <a
            href={resolve("/")}
            class="border-b-2 pb-1 {pathname === '/' ||
            pathname.startsWith('/stations')
              ? 'border-white text-white'
              : 'border-transparent text-[#aeb6bf] hover:text-white'}"
          >
            Linia
          </a>

          <a
            href={resolve("/alarms")}
            class="border-b-2 pb-1 {pathname.startsWith('/alarms')
              ? 'border-white text-white'
              : 'border-transparent text-[#aeb6bf] hover:text-white'}"
          >
            Alarmy ({scada.unackedAlarms.length})
          </a>

          <a
            href={resolve("/history")}
            class="border-b-2 pb-1 {pathname.startsWith('/history')
              ? 'border-white text-white'
              : 'border-transparent text-[#aeb6bf] hover:text-white'}"
          >
            Historia
          </a>
        </nav>

        <div
          class="flex gap-3 border-l border-[#4c555f] pl-4 font-mono text-xs"
          role="group"
          aria-label="Tryb widoku"
        >
          <button
            type="button"
            class="cursor-pointer pb-1 {scada.viewMode === 'OPERATOR'
              ? 'border-b-2 border-white text-white'
              : 'text-[#9aa3ad] hover:text-white'}"
            onclick={() => (scada.viewMode = "OPERATOR")}
          >
            Operator
          </button>

          <button
            type="button"
            class="cursor-pointer pb-1 {scada.viewMode === 'DIAGNOSTICS'
              ? 'border-b-2 border-white text-white'
              : 'text-[#9aa3ad] hover:text-white'}"
            onclick={() => (scada.viewMode = "DIAGNOSTICS")}
          >
            Diagnostyka
          </button>
        </div>

        <button
          type="button"
          onclick={() => (scada.drawerOpen = true)}
          class="cursor-pointer border border-[#727c87] bg-[#363d45] px-4 py-1.5 font-mono text-xs text-white hover:bg-[#464f59]"
        >
          Sterowanie
        </button>

        {#if scada.telemetry?.estop}
          <button
            type="button"
            disabled={!scada.wsConnected}
            onclick={() => scada.sendCommand({ action: "RESET_ESTOP" })}
            class="cursor-pointer border border-[#e5e7eb] bg-[#1c2126] px-4 py-1.5 font-mono text-xs font-bold text-white hover:bg-[#3a424a] disabled:opacity-40"
          >
            RESET E-STOP
          </button>
        {:else}
          <button
            type="button"
            disabled={!scada.wsConnected}
            onclick={() => scada.sendCommand({ action: "ESTOP" })}
            class="cursor-pointer border border-[#7f1d1d] bg-[#b91c1c] px-4 py-1.5 font-mono text-xs font-bold text-white hover:bg-[#991b1b] disabled:opacity-40"
          >
            ▲ E-STOP
          </button>
        {/if}
      </div>
    </div>
  </header>

  <div class="divide-y-2 divide-[#a5adb7]">
    {#if scada.errorBanner}
      <div
        class="flex items-center justify-between gap-4 bg-[#fef3c7] px-5 py-3 text-xs text-[#78350f] md:px-8"
        role="status"
      >
        <span class="font-mono">◆ {scada.errorBanner}</span>

        <button
          type="button"
          class="cursor-pointer font-mono underline hover:text-[#451a03]"
          onclick={() => (scada.errorBanner = null)}
        >
          Zamknij
        </button>
      </div>
    {/if}

    {#if scada.telemetry?.estop || scada.criticalBannerAlarm}
      <div
        class="flex flex-wrap items-center justify-between gap-4 bg-[#b91c1c] px-5 py-3.5 text-white md:px-8"
        role="alert"
      >
        <div class="flex items-center gap-2 font-mono text-xs md:text-sm">
          <span class="inline-block h-2.5 w-2.5 animate-pulse bg-white"></span>

          <strong class="mr-2">
            {scada.telemetry?.estop
              ? "AKTYWNY E-STOP"
              : scada.criticalBannerAlarm?.code}
          </strong>

          <span>
            {scada.telemetry?.estop
              ? "Wszystkie stacje zatrzymane — usuń przyczynę i kliknij RESET E-STOP."
              : scada.criticalBannerAlarm?.message}
          </span>
        </div>

        <div class="flex gap-2">
          {#if scada.telemetry?.active_fault && !scada.telemetry?.estop}
            <button
              type="button"
              class="cursor-pointer border border-white/60 bg-[#7f1d1d] px-3 py-1 font-mono text-xs text-white hover:bg-[#450a0a]"
              onclick={() => scada.sendCommand({ action: "RESET_FAULT" })}
            >
              RESET AWARII
            </button>
          {/if}

          {#if scada.criticalBannerAlarm}
            <a
              href={resolve("/alarms/[id]", {
                id: String(scada.criticalBannerAlarm.id),
              })}
              class="border border-white/60 bg-[#7f1d1d] px-3 py-1 font-mono text-xs text-white hover:bg-[#450a0a]"
            >
              Szczegóły
            </a>

            <button
              type="button"
              class="cursor-pointer border border-white bg-white px-3 py-1 font-mono text-xs font-bold text-[#7f1d1d] hover:bg-[#f3f4f6]"
              onclick={() =>
                scada.acknowledgeAlarm(scada.criticalBannerAlarm!.id)}
            >
              ACK
            </button>
          {/if}
        </div>
      </div>
    {/if}

    {@render children()}
  </div>

  <ControlDrawer />
  <Toast />
</div>
