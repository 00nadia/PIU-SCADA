# PIU-SCADA — Koncepcja i architektura cyfrowego bliźniaka linii rozlewniczej

## Streszczenie

Projekt **PIU-SCADA** dotyczy budowy systemu nadzoru i wizualizacji klasy SCADA opartego na koncepcji cyfrowego bliźniaka (*Digital Twin*) dla zautomatyzowanej linii rozlewniczej o geometrii litery L (`line-1`). Rozwiązanie integruje środowisko symulacji fizycznej (Webots), magistralę komunikatów MQTT, warstwę aplikacyjną i składowania danych (FastAPI, PostgreSQL) oraz kliencki interfejs diagnostyczno-operatorski (SvelteKit), wdrażany w kontenerach Docker za odwrotnym proxy Nginx pod prefiksem `/PIU-SCADA/`.

## Architektura systemu

Rozwiązanie zaprojektowano w architekturze warstwowej, co pozwala oddzielić fizykę procesu i logikę sterowania od akwizycji telemetrii, analityki oraz prezentacji stanu:

1. **Warstwa symulacji i sterowania (Webots / Python).** Kontroler `ProductionLineController` (z wykorzystaniem interfejsu `Supervisor`) odwzorowuje ciąg linii o układzie litery L wraz z pulą obiektów (`BOTTLE_POOL_SIZE = 24`), karuzelami butelek i zakrętek, zbiornikiem dozującym, sygnalizacją lokalną oraz wieżą świetlną. Manipulatory `ArmRig` realizują zadania podawania (**R1**), zakręcania z możliwością pominięcia technologicznego `BYPASS` (**R2**) oraz kompletacji/odrzutu (**R3**) z użyciem analitycznej kinematyki odwrotnej (2-link IK). Logika cyklu opiera się na automacie stanów PackML (m.in. `IDLE`, `STARTING`, `EXECUTE`, `HOLDING`, `HELD`, `SUSPENDING`, `SUSPENDED`, `ABORTING`, `ABORTED`, `RESETTING`, `CLEARING`), z uwzględnieniem przezbrojeń (`DRAINING` → `CHANGEOVER`), opróżniania ciągu (`DRAIN_LINE`) oraz harmonogramowania (`SET_PLAN`). Integrację sieciową zapewnia `ScadaMqttBridge` (`paho-mqtt`), publikując telemetrię (`piu/{line_id}/telemetry`) i status LWT (`piu/{line_id}/status`) oraz subskrybując komendy (`piu/{line_id}/cmd`).
2. **Warstwa transportowa (MQTT).** Zapewnia asynchroniczną wymianę ramek pomiarowych, informacji o dostępności węzła (`online`/`offline`) oraz poleceń sterujących pomiędzy symulatorem a warstwą serwerową.
3. **Warstwa serwerowa i persystencji (FastAPI, PostgreSQL).** Konsument oparty na `aiomqtt` waliduje i normalizuje strumień wejściowy (`normalize_telemetry`), wyznacza metryki efektywności (`compute_oee`) i archiwizuje dane w relacyjnych strukturach PostgreSQL (`telemetry`, `alarms`). Warstwa HTTP i WebSocket (`/ws`) udostępnia punkty końcowe `/health`, `/api/telemetry`, `/api/alarms`, `/api/alarms/{alarm_id}/ack`, `/api/cmd` oraz `/api/plan`. Reguły zdarzeniowe wykrywają stany krytyczne i eksploatacyjne (m.in. `ESTOP_ACTIVE`, `FAULT_R1`–`FAULT_R3`, `JAM_CONV`, `MAG_LOW`, `TANK_LOW`, `REJECT_STREAK`, `LINE_OFFLINE`).
4. **Warstwa prezentacji (SvelteKit, Vite, Tailwind CSS).** Centralny magazyn stanu `ScadaStore` (`scada.svelte.js`) koordynuje synchronizację WS/REST, liczniki produkcyjne, rygory PackML, tryby pracy (`OPERATOR`, `DIAGNOSTICS`), panel komend oraz powiadomienia. Interfejs obejmuje układ nadrzędny z belkami bezpieczeństwa (`+layout.svelte`), widok zbiorczy z OEE i kolejką alarmów (`+page.svelte`), synoptyk wektorowy SVG (`LineSynoptic.svelte`) powiązany z kartami stacji (`/stations/[id]`), wykresy przebiegów, obsługę alarmów (`/alarms`) oraz przegląd historyczny (`/history`).
5. **Środowisko uruchomieniowe (Docker, Nginx).** Wielostanowiskowy `Dockerfile` (`node:22-alpine` → `nginx:1.27-alpine`) kompiluje statyczny pakiet (`@sveltejs/adapter-static`) z parametrami `PUBLIC_API_URL` i `PUBLIC_WS_URL`. Nginx obsługuje zasoby pod `/PIU-SCADA/` i zachowuje semantykę kodów HTTP (`error_page 404 /PIU-SCADA/404.html;`).

## Parametryzacja receptur i przebieg procesu

| Wariant | Pojemność | Parametry wizualne (kolor/skala) | Dozowanie | Zakręcanie (R2) | Matryca partii | Czas nominalny |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **STD** | 500 ml | `1.0, 1.0, 1.0` | aktywne (2.0 s, 4.0%) | aktywne (`r2_active: True`) | 6 (2×3) | 3.5 s |
| **MINI** | 250 ml | `0.88, 0.88, 0.78` | aktywne (1.2 s, 2.2%) | pomijane (`BYPASS`) | 12 (3×4) | 2.4 s |

Sekwencja operacyjna obejmuje: pobranie z magazynu (R1) → dozowanie (`DOSING`) → zakręcanie (`CAPPING`, R2) → etykietowanie (`LABELING`) → weryfikację jakościową (`QC_CHECK`) → rozładunek (R3) do zasobnika wyrobów zgodnych albo odrzutów (`NO_CAP`, `DOSE_ERR`, `LABEL_ERR`).

## Metryki OEE i semantyka telemetrii

* **Jakość (Q):** $Q = \frac{\text{bottles\_ok}}{\text{bottles\_ok} + \text{reject\_no\_cap} + \text{reject\_dose} + \text{reject\_label}}$ (z wartością graniczną 100% przy braku wolumenu).
* **Dostępność (A):** $A = \frac{\text{runtime\_s}}{\text{planned\_s}}$; w toku prac zwrócono uwagę na konieczność inkrementacji `planned_s` również podczas przestojów i awarii, aby wskaźnik odzwierciedlał rzeczywiste straty czasu.
* **Wydajność (P):** $P = \frac{\text{bottles\_total} \cdot \text{nominal\_cycle\_s}}{\text{runtime\_s}}$.
* **OEE:** iloczyn niezaokrąglonych składowych $A \cdot P \cdot Q$, kwantowany dopiero na etapie prezentacji w celu uniknięcia błędu kumulacji.
* **Obciążenie węzłów:** rozdzielenie sygnałów zajętości (`r1_busy`, `r2_busy`, `r3_busy`, `dose_busy`, `label_state`, `conveyor_busy`) eliminuje rozbieżność pomiędzy stanem `RUN` a fizycznym brakiem detali na przenośniku.



## Autorstwo

* **Autorzy:** Nadia Tyburska, Mikołaj Goździelewski


