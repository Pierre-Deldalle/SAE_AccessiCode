<script setup lang="ts">
import { ArrowUpRight, Globe, History, ScanLine, Settings as SettingsIcon } from '@lucide/vue';
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { browser } from 'wxt/browser';
import Brand from '../../components/Brand.vue';
import { errorMessage, send } from '../../services/messaging';
import { records, settings } from '../../services/storage';
import { active, defaultSettings, jobLabels, stages, type Mode, type RecordEntry } from '../../types';
import { hostPermission } from '../../utils/privacy';
import { duration } from '../../utils/report';

const config = ref(defaultSettings);
const tabId = ref<number>();
const host = ref('');
const favicon = ref('');
const selected = ref<RecordEntry>();
const focused = ref<string>();
const mode = ref<Mode>('quick');
const backend = ref('Connexion en cours');
const version = ref('4.1.2');
const error = ref('');
const busy = ref(false);
const now = ref(Date.now());
let timer: ReturnType<typeof setInterval>;
let refreshTimer: ReturnType<typeof setInterval>;
let polling = false;
const job = computed(() => selected.value?.job);
const running = computed(() => !!job.value && active(job.value.status));
const stepLabel = { waiting: 'En attente', running: 'En cours', done: 'Terminée', skipped: 'Ignorée', error: 'En erreur' };

async function load() {
  const entries = await records();
  selected.value = entries.find(item => item.job.id === focused.value)
    ?? entries.find(item => item.tabId === tabId.value && active(item.job.status))
    ?? entries.find(item => active(item.job.status))
    ?? entries.find(item => item.tabId === tabId.value);
}

function onStorage(changes: Record<string, unknown>, area: string) {
  if (area === 'local' && Object.keys(changes).some(key => key.startsWith('analysis:'))) void load();
}

async function checkConnection() {
  try {
    const health = await send<{ version: string }>({ type: 'health' });
    version.value = health.version;
    backend.value = 'Backend connecté';
  } catch (reason) { backend.value = errorMessage(reason); }
}

onMounted(async () => {
  const [tab] = await browser.tabs.query({ active: true, currentWindow: true });
  config.value = await settings();
  if (tab?.id !== undefined && tab.url && /^https?:\/\//.test(tab.url)) {
    tabId.value = tab.id;
    host.value = new URL(tab.url).hostname;
    if (tab.favIconUrl) {
      try {
        const icon = new URL(tab.favIconUrl, tab.url);
        if (icon.origin === new URL(tab.url).origin && !icon.search && !icon.hash) favicon.value = icon.href;
        if (/^data:image\/(?:png|jpeg|gif|webp);base64,/.test(tab.favIconUrl)) favicon.value = tab.favIconUrl;
      } catch { /* Icône facultative. */ }
    }
  }
  browser.storage.onChanged.addListener(onStorage);
  await load();
  void checkConnection();
  timer = setInterval(() => { now.value = Date.now(); }, 1000);
  refreshTimer = setInterval(async () => {
    if (!running.value || polling || !job.value) return;
    polling = true;
    try { await send({ type: 'refresh', id: job.value.id }); }
    catch { /* L’état de connexion est repris par le worker. */ }
    finally { polling = false; }
  }, 2200);
});

onUnmounted(() => {
  clearInterval(timer);
  clearInterval(refreshTimer);
  browser.storage.onChanged.removeListener(onStorage);
});

async function launch() {
  if (tabId.value === undefined) return;
  busy.value = true;
  error.value = '';
  try {
    const permission = { origins: [hostPermission(config.value.backend)] };
    if (!await browser.permissions.request(permission)) throw new Error('Permission d’accès au backend refusée.');
    focused.value = await send<string>({ type: 'start', tabId: tabId.value, mode: mode.value });
    await load();
    void checkConnection();
  } catch (reason) { error.value = errorMessage(reason); }
  finally { busy.value = false; }
}

async function cancel() {
  if (!job.value) return;
  busy.value = true;
  error.value = '';
  try { await send({ type: 'cancel', id: job.value.id }); }
  catch (reason) { error.value = errorMessage(reason); }
  finally { busy.value = false; }
}
</script>

<template>
  <main class="hud stack">
    <header class="row between">
      <Brand />
      <nav class="row" aria-label="Navigation">
        <a class="button icon-button" href="/analyses.html" target="_blank" aria-label="Historique" title="Historique"><History :size="18" aria-hidden="true" /></a>
        <a class="button icon-button" href="/options.html" target="_blank" aria-label="Paramètres" title="Paramètres"><SettingsIcon :size="18" aria-hidden="true" /></a>
      </nav>
    </header>
    <section class="panel site">
      <div class="row">
        <img v-if="favicon" :src="favicon" alt="" width="20" height="20" crossorigin="anonymous" referrerpolicy="no-referrer" @error="favicon = ''">
        <Globe v-else :size="20" aria-hidden="true" />
        <h1>{{ host || 'Onglet indisponible' }}</h1>
      </div>
      <p class="small muted" role="status">{{ backend }} · RGAA {{ version }}</p>
    </section>

    <section v-if="job && running" class="panel stack" aria-labelledby="job-heading">
      <div>
        <h2 id="job-heading">{{ jobLabels[job.status] }}</h2>
        <p v-if="selected?.url" class="small muted current-page">{{ selected.url }}</p>
        <p class="small" role="status">{{ selected?.connection || job.message }}</p>
        <progress :value="job.progress ?? undefined" max="100" :aria-label="stages[job.stage]" />
        <p v-if="job.progress !== null" class="small muted percentage">{{ job.progress }} % de la phase de tests traitée</p>
      </div>
      <dl class="metrics hud-metrics">
        <div><dt>Temps écoulé</dt><dd>{{ duration(now - job.startedAt) }}</dd></div>
        <div><dt>Tests exécutés</dt><dd>{{ job.executedTests }}</dd></div>
        <div><dt>Critères évalués</dt><dd>{{ job.evaluatedCriteria }}</dd></div>
        <div><dt>Anomalies</dt><dd>{{ job.issues }}</dd></div>
      </dl>
      <ol class="steps">
        <li v-for="(label, stage) in stages" :key="stage" :aria-current="stage === job.stage ? 'step' : undefined">
          <span>{{ label }}</span><span>{{ stepLabel[job.steps[stage].status] }}</span>
        </li>
      </ol>
      <button type="button" :disabled="busy" @click="cancel">Annuler l’analyse</button>
    </section>
    <section v-else class="stack">
      <div v-if="job?.status === 'completed'" class="panel stack">
        <div>
          <h2>Analyse terminée</h2>
          <p class="small muted">{{ selected?.url }} · {{ duration((job.finishedAt ?? now) - job.startedAt) }}</p>
        </div>
        <dl v-if="job.summary" class="metrics hud-metrics">
          <div><dt>Conformes</dt><dd>{{ job.summary.compliant }}</dd></div>
          <div><dt>Non conformes</dt><dd>{{ job.summary.non_compliant }}</dd></div>
          <div><dt>À vérifier</dt><dd>{{ job.summary.manual_review }}</dd></div>
        </dl>
        <a class="button" :href="`/report.html?id=${job.id}`" target="_blank">Consulter le rapport <ArrowUpRight :size="16" aria-hidden="true" /></a>
      </div>
      <div v-else-if="job" class="notice" :class="{ error: job.status !== 'cancelled' }" role="status">
        <strong>{{ jobLabels[job.status] }}</strong><br>{{ job.message }}
      </div>
      <div v-if="tabId !== undefined" class="stack">
        <label v-if="config.ai" class="field">Mode d’analyse
          <select v-model="mode">
            <option value="quick">Analyse rapide · tests automatisés</option>
            <option value="full">Analyse complète · tests et IA</option>
          </select>
        </label>
        <p class="small muted">Le DOM filtré sera envoyé à votre backend AccessiCode.
          <span v-if="mode === 'full' && config.screenshot">Une capture de la zone visible sera aussi envoyée.</span>
        </p>
        <button class="primary" type="button" :disabled="busy" @click="launch">
          <ScanLine :size="18" aria-hidden="true" /> {{ busy ? 'Initialisation…' : 'Analyser cette page' }}
        </button>
      </div>
      <p v-else class="small muted">Ouvrez une page web HTTP ou HTTPS, puis rouvrez AccessiCode.</p>
    </section>
    <p v-if="error" class="notice error" role="alert">{{ error }}</p>
  </main>
</template>

<style scoped>
.hud { width: 380px; max-width: 100vw; padding: 1rem; }
.hud h1 { font-size: 1.08rem; margin: 0; overflow-wrap: anywhere; min-width: 0; }
.icon-button { padding: .5rem; min-width: 40px; }
.site p { margin: .55rem 0 0; }
.hud-metrics { grid-template-columns: repeat(auto-fit, minmax(min(100%, 6.7rem), 1fr)); gap: .45rem; }
.steps { margin: 0; padding: 0; list-style: none; font-size: .85rem; }
.steps li { display: flex; justify-content: space-between; gap: .5rem; border-top: 1px solid var(--line); padding-block: .35rem; }
.steps li[aria-current] { color: var(--blue); font-weight: 700; }
.steps li span:last-child { white-space: nowrap; }
.current-page { overflow-wrap: anywhere; }
.percentage { margin: .4rem 0 0; }
</style>
