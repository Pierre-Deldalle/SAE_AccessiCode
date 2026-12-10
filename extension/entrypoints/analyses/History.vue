<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { browser } from 'wxt/browser';
import Brand from '../../components/Brand.vue';
import { errorMessage, send } from '../../services/messaging';
import { records } from '../../services/storage';
import { active, jobLabels, type RecordEntry } from '../../types';

const items = ref<RecordEntry[]>([]);
const search = ref('');
const error = ref('');
const status = ref('');
const pending = ref('');
const ready = ref(false);
const confirmDelete = ref<HTMLDialogElement>();
const toDelete = ref<RecordEntry>();
const domain = (url: string) => new URL(url).hostname;
const filtered = computed(() => items.value.filter(item => domain(item.url).includes(search.value.trim().toLowerCase())));
const date = new Intl.DateTimeFormat('fr', { dateStyle: 'medium', timeStyle: 'short' });

async function load() {
  items.value = (await records()).filter(item => item.retain || active(item.job.status));
  ready.value = true;
}

function onChange(changes: Record<string, unknown>, area: string) {
  if (area === 'local' && Object.keys(changes).some(key => key.startsWith('analysis:'))) void load();
}

onMounted(() => {
  void load();
  void send({ type: 'refresh' }).catch(() => undefined);
  browser.storage.onChanged.addListener(onChange);
});
onUnmounted(() => browser.storage.onChanged.removeListener(onChange));

async function action(item: RecordEntry, type: 'relaunch' | 'remove') {
  pending.value = item.job.id;
  error.value = status.value = '';
  try {
    const id = await send<string | null>({ type, id: item.job.id });
    status.value = type === 'remove' ? 'Analyse supprimée.'
      : id ? 'Analyse relancée.' : 'La page a été rouverte. Cliquez sur l’icône AccessiCode pour l’analyser.';
  } catch (reason) { error.value = errorMessage(reason); }
  finally { pending.value = ''; }
}

function ask(item: RecordEntry) {
  toDelete.value = item;
  confirmDelete.value?.showModal();
}
</script>

<template>
  <header class="bar"><div class="bar-inner between"><Brand /><a href="/options.html">Paramètres</a></div></header>
  <main class="page stack">
    <h1>Historique des analyses</h1>
    <label class="field" style="max-width: 28rem">Rechercher un domaine
      <input v-model="search" type="search" placeholder="exemple.fr">
    </label>
    <p v-if="error" role="alert" class="notice error">{{ error }}</p>
    <p v-if="status" role="status" class="success">{{ status }}</p>
    <p v-if="!ready" role="status">Chargement de l’historique…</p>
    <p v-else-if="!filtered.length">Aucune analyse trouvée.</p>
    <ul v-else class="stack list">
      <li v-for="item in filtered" :key="item.job.id" class="panel row between">
        <div>
          <h2>{{ item.title || domain(item.url) }}</h2>
          <p class="small muted">{{ domain(item.url) }} · {{ date.format(item.job.startedAt) }} · {{ item.mode === 'full' ? 'Complète' : 'Rapide' }}</p>
          <span class="tag">{{ jobLabels[item.job.status] }}</span>
          <span v-if="item.job.status !== 'completed'" class="small muted"> {{ item.connection || item.job.message }}</span>
        </div>
        <div class="row">
          <a v-if="item.job.status === 'completed'" class="button" :href="`/report.html?id=${item.job.id}`">Consulter</a>
          <button v-else-if="active(item.job.status)" :disabled="pending === item.job.id" @click="send({ type: 'refresh', id: item.job.id })">Actualiser</button>
          <button v-if="!active(item.job.status)" :disabled="pending === item.job.id" @click="action(item, 'relaunch')">Relancer</button>
          <button :disabled="pending === item.job.id" @click="ask(item)">Supprimer</button>
        </div>
      </li>
    </ul>
    <dialog ref="confirmDelete" aria-labelledby="delete-title">
      <h2 id="delete-title">Supprimer l’analyse</h2>
      <p>Effacer l’analyse du {{ toDelete ? date.format(toDelete.job.startedAt) : '' }} et son rapport associé ?</p>
      <form method="dialog" class="row">
        <button autofocus>Annuler</button><button type="button" @click="confirmDelete?.close(); toDelete && action(toDelete, 'remove')">Supprimer</button>
      </form>
    </dialog>
  </main>
</template>

<style scoped>
.list { list-style: none; padding: 0; margin: 0; }
.list li { align-items: start; }
dialog { max-width: min(460px, 90vw); border: 1px solid var(--line); border-radius: .9rem; color: var(--text); background: var(--surface); padding: 1.4rem; }
dialog::backdrop { background: #0e1929a6; }
</style>
