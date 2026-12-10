<script setup lang="ts">
import { Download, Printer } from '@lucide/vue';
import { computed, nextTick, onMounted, reactive, ref } from 'vue';
import Brand from '../../components/Brand.vue';
import FindingDetail from '../../components/FindingDetail.vue';
import { errorMessage, send } from '../../services/messaging';
import { methods, statuses, type Criterion, type Finding, type Report } from '../../types';
import { csvReport, download, duration, matches } from '../../utils/report';

const id = new URLSearchParams(location.search).get('id') ?? '';
const report = ref<Report>();
const loading = ref(true);
const error = ref('');
const feedback = ref('');
const printing = ref(false);
const filters = reactive({ theme: '', status: '', method: '', severity: '', id: '', query: '' });
const displayDate = new Intl.DateTimeFormat('fr', { dateStyle: 'long', timeStyle: 'short' });
const usedAi = (criterion: Criterion) => criterion.evaluationMethod === 'ai' || criterion.evaluationMethod === 'hybrid';
const assistedCount = computed(() => report.value?.criteria.filter(usedAi).length ?? 0);
const themes = computed(() => report.value?.themes.map(theme => {
  const all = report.value!.criteria.filter(criterion => criterion.themeId === theme.id);
  const visible = printing.value ? all : all.filter(criterion => matches(criterion, filters));
  const evaluated = all.filter(criterion => criterion.evaluated).length;
  const assisted = all.filter(usedAi).length;
  const issues = all.flatMap(criterion => criterion.findings).filter(finding => finding.confirmed).length;
  return { ...theme, all, visible, evaluated, assisted, issues };
}) ?? []);
const resultCount = computed(() => themes.value.reduce((sum, theme) => sum + theme.visible.length, 0));

onMounted(async () => {
  try { report.value = await send<Report>({ type: 'report', id }); }
  catch (reason) { error.value = errorMessage(reason); }
  finally { loading.value = false; }
});

function exportJson() {
  if (report.value) download(JSON.stringify(report.value, null, 2), `AccessiCode-${id}.json`, 'application/json');
}
function exportCsv() {
  if (report.value) download(csvReport(report.value), `AccessiCode-${id}.csv`, 'text/csv;charset=utf-8');
}
async function print() {
  printing.value = true;
  await nextTick();
  const details = [...document.querySelectorAll('details')];
  const closed = details.filter(detail => !detail.open);
  for (const detail of closed) detail.open = true;
  try { window.print(); }
  finally {
    for (const detail of closed) detail.open = false;
    printing.value = false;
  }
}
async function locate(finding: Finding) {
  error.value = feedback.value = '';
  try {
    await send({ type: 'locate', id, ref: finding.evidence.ref, message: finding.message });
    feedback.value = 'Élément surligné dans l’onglet d’origine.';
  } catch (reason) { error.value = errorMessage(reason); }
}
async function clearAnnotations() {
  try {
    await send({ type: 'clear-annotations', id });
    feedback.value = 'Annotations effacées.';
  } catch (reason) { error.value = errorMessage(reason); }
}
const statusClass = (result: Criterion) => result.status === 'non_compliant' ? 'error' : result.status === 'compliant' ? 'success' : '';
</script>

<template>
  <a class="skip" href="#results">Aller aux critères</a>
  <header class="bar"><div class="bar-inner row between">
    <Brand />
    <nav class="row no-print" aria-label="Navigation"><a href="/analyses.html">Historique</a><a href="/options.html">Paramètres</a></nav>
  </div></header>
  <main class="page stack">
    <p v-if="loading" role="status">Chargement du rapport…</p>
    <div v-if="error" class="notice error" role="alert">{{ error }}</div>
    <div v-if="feedback" class="notice" role="status">{{ feedback }}</div>
    <template v-if="report">
      <section class="panel hero" aria-labelledby="report-title">
        <div>
          <div class="row"><span class="tag">RGAA {{ report.version }}</span><span class="tag">{{ report.mode === 'full' ? 'Analyse complète' : 'Analyse rapide' }}</span></div>
          <h1 id="report-title">{{ report.title || 'Rapport d’accessibilité' }}</h1>
          <p class="muted url">{{ report.url }}</p>
          <dl class="metadata">
            <div><dt>Date</dt><dd>{{ displayDate.format(report.startedAt) }}</dd></div>
            <div><dt>Durée</dt><dd>{{ duration(report.finishedAt - report.startedAt) }}</dd></div>
            <div><dt>Rapport</dt><dd><code>{{ report.id }}</code></dd></div>
          </dl>
        </div>
        <figure v-if="report.screenshot">
          <img :src="report.screenshot" alt="Aperçu de la zone visible de la page au moment de la collecte, avec masquage" width="360">
          <figcaption class="small muted">Capture du viewport</figcaption>
        </figure>
      </section>

      <section class="panel stack" aria-labelledby="overview-title">
        <div>
          <h2 id="overview-title">Vue d’ensemble</h2>
          <p class="muted">Résultats du pré-audit de cette page. La couverture mesure les contrôles exécutés sur le contenu capturé.</p>
        </div>
        <dl class="metrics">
          <div><dt>Critères du référentiel</dt><dd>{{ report.totalCriteria }}</dd></div>
          <div v-for="(label, key) in statuses" :key="key"><dt>{{ label }}</dt><dd>{{ report.summary[key] }}</dd></div>
          <div v-if="report.outOfScopeCriteria"><dt>Hors périmètre</dt><dd>{{ report.outOfScopeCriteria }}</dd></div>
          <div><dt>Anomalies confirmées</dt><dd>{{ report.issues }}</dd></div>
        </dl>
        <div class="coverage">
          <strong>{{ report.evaluatedCriteria }} / {{ report.totalCriteria }} critères avec un contrôle automatique exploitable</strong>
          <progress :value="report.evaluatedCriteria" :max="report.totalCriteria" aria-label="Couverture des critères" />
          <span class="small muted">{{ report.executedTests }} tests exécutés sur {{ report.totalTests }} contrôles sélectionnés</span>
          <span v-if="report.mode === 'full'" class="small muted">{{ assistedCount }} critère(s) examiné(s) par l’IA pour vérification humaine</span>
        </div>
        <div class="row no-print">
          <button type="button" @click="exportJson"><Download :size="17" aria-hidden="true" /> JSON</button>
          <button type="button" @click="exportCsv"><Download :size="17" aria-hidden="true" /> CSV</button>
          <button type="button" @click="print"><Printer :size="17" aria-hidden="true" /> Imprimer ou enregistrer en PDF</button>
          <button type="button" @click="clearAnnotations">Effacer les annotations</button>
        </div>
      </section>

      <details class="panel limits" open>
        <summary>Périmètre et limites</summary>
        <ul><li v-for="limit in report.limitations" :key="limit">{{ limit }}</li></ul>
      </details>

      <section id="results" class="stack" aria-labelledby="results-title" tabindex="-1">
        <h2 id="results-title">Résultats par thématique</h2>
        <form class="panel filters no-print" @submit.prevent>
          <label class="field">Rechercher<input v-model="filters.query" type="search" placeholder="Titre, anomalie ou recommandation"></label>
          <label class="field">Thématique<select v-model="filters.theme"><option value="">Toutes</option><option v-for="theme in themes" :key="theme.id" :value="theme.id">{{ theme.title }}</option></select></label>
          <label class="field">Statut<select v-model="filters.status"><option value="">Tous</option><option v-for="(label, key) in statuses" :key="key" :value="key">{{ label }}</option><option value="out_of_scope">Hors périmètre</option></select></label>
          <label class="field">Méthode<select v-model="filters.method"><option value="">Toutes</option><option v-for="(label, key) in methods" :key="key" :value="key">{{ label }}</option></select></label>
          <label class="field">Gravité<select v-model="filters.severity"><option value="">Toutes</option><option value="high">Élevée</option><option value="moderate">Modérée</option><option value="review">À qualifier</option></select></label>
          <label class="field">Identifiant RGAA<input v-model="filters.id" placeholder="8.5"></label>
        </form>
        <p class="small muted no-print" role="status">{{ resultCount }} critère(s) affiché(s)</p>
        <details v-for="theme in themes.filter(item => item.visible.length)" :key="theme.id" class="panel theme">
          <summary>
            <span class="theme-title">{{ theme.title }}</span>
            <span class="small muted">
              · {{ theme.evaluated }}/{{ theme.all.length }} avec un contrôle automatique
              <template v-if="report.mode === 'full'"> · {{ theme.assisted }} examiné(s) par l’IA</template>
              · {{ theme.issues }} anomalie(s)
            </span>
          </summary>
          <div class="theme-body stack">
            <progress :value="theme.evaluated" :max="theme.all.length" :aria-label="`Couverture automatique · ${theme.title}`" />
            <div class="row">
              <span v-for="(label, key) in statuses" :key="key" class="tag">{{ label }} · {{ theme.all.filter(c => c.status === key).length }}</span>
              <span v-if="theme.all.some(c => c.status === null)" class="tag">Hors périmètre · {{ theme.all.filter(c => c.status === null).length }}</span>
            </div>
            <details v-for="criterion in theme.visible" :key="criterion.id" class="criterion">
              <summary>{{ criterion.id }} · {{ criterion.title }} <span class="tag" :class="statusClass(criterion)">{{ criterion.status ? statuses[criterion.status] : 'Hors périmètre' }}</span></summary>
              <div class="stack criterion-body">
                <p>{{ criterion.impact }}</p>
                <p v-if="criterion.status !== null || usedAi(criterion)" class="small">Méthode appliquée · <strong>{{ methods[criterion.evaluationMethod] }}</strong>
                  <span v-if="criterion.method !== criterion.evaluationMethod"> · Méthode disponible {{ methods[criterion.method].toLowerCase() }}</span>
                </p>
                <div v-if="criterion.findings.length" class="stack">
                  <FindingDetail v-for="(finding, index) in criterion.findings" :key="index" :finding="finding" @locate="locate" />
                </div>
                <details :open="printing || undefined">
                  <summary>Tests et conditions d’applicabilité</summary>
                  <ul class="tests">
                    <li v-for="test in criterion.tests" :key="test.id">
                      <strong>{{ test.id }} · {{ test.status ? statuses[test.status] : 'Hors périmètre' }}</strong>
                      <p>{{ test.summary }} <span v-if="test.testedElements">({{ test.testedElements }} élément(s))</span></p>
                      <ul><li v-for="(condition, index) in test.conditions" :key="index">{{ condition }}</li></ul>
                    </li>
                  </ul>
                  <template v-if="criterion.particularCases.length">
                    <h3>Cas particuliers du référentiel</h3>
                    <ul><li v-for="(condition, index) in criterion.particularCases" :key="index">{{ condition }}</li></ul>
                  </template>
                  <template v-if="criterion.technicalNotes.length">
                    <h3>Notes techniques du référentiel</h3>
                    <ul><li v-for="(note, index) in criterion.technicalNotes" :key="index">{{ note }}</li></ul>
                  </template>
                </details>
                <a :href="criterion.officialReference" target="_blank" rel="noopener noreferrer">Consulter le critère {{ criterion.id }} dans le référentiel</a>
              </div>
            </details>
          </div>
        </details>
      </section>
    </template>
  </main>
</template>

<style>
.hero { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 1.2rem; }
.hero h1 { margin-top: .55rem; }
.hero figure { margin: 0; max-width: 100%; }
.hero figure img { display: block; max-width: min(100%, 360px); height: auto; border: 1px solid var(--line); border-radius: .55rem; }
.url { overflow-wrap: anywhere; }
.metadata { display: flex; flex-wrap: wrap; gap: .5rem 1.1rem; margin-bottom: 0; font-size: .88rem; }
.metadata dt { color: var(--muted); } .metadata dd { margin: 0; }
.coverage { display: grid; gap: .3rem; max-width: 36rem; }
.filters { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 10rem), 1fr)); gap: .65rem; }
.filters label:first-child { grid-column: 1 / -1; }
.limits ul { margin-bottom: 0; }
.theme-title { font-size: 1.12rem; }
.theme-body, .criterion-body { margin-top: .9rem; }
.criterion { border: 1px solid var(--line); border-radius: .65rem; padding: .8rem; }
.tests > li { margin-bottom: .7rem; }
.skip { position: absolute; inset: .6rem auto auto .6rem; padding: .55rem; background: var(--surface); transform: translateY(-180%); z-index: 1; }
.skip:focus { transform: none; }
@media (max-width: 740px) { .hero { grid-template-columns: minmax(0, 1fr); } }
@media print {
  .no-print, .skip { display: none !important; }
  :root[data-theme] { color-scheme: light; --base: white; --surface: white; --text: #17212b; --muted: #354456; --line: #b6c1ce; --blue: #0153c6; }
  .page { width: 100%; padding: 0; }
  .hero { grid-template-columns: minmax(0, 1fr); }
  .criterion { break-inside: avoid; }
}
</style>
