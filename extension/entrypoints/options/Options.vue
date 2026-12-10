<script setup lang="ts">
import { reactive, ref } from 'vue';
import { browser } from 'wxt/browser';
import Brand from '../../components/Brand.vue';
import { errorMessage, send } from '../../services/messaging';
import { allowAuthentication, authenticationAllowed } from '../../services/permissions';
import { records, settings } from '../../services/storage';
import { defaultSettings } from '../../types';
import { backendAddress, hostPermission } from '../../utils/privacy';

const config = reactive({ ...defaultSettings });
const status = ref('');
const error = ref('');
const working = ref(false);
const confirmation = ref<HTMLDialogElement>();
const firefox = import.meta.env.FIREFOX;
const permitted = ref(!firefox);
void settings().then(saved => Object.assign(config, saved));
void authenticationAllowed().then(allowed => { permitted.value = allowed; });

async function authorizeToken() {
  error.value = '';
  try {
    permitted.value = await allowAuthentication();
    if (!permitted.value) throw new Error('Permission d’envoi du jeton refusée.');
  } catch (reason) { error.value = errorMessage(reason); }
}

async function save() {
  working.value = true;
  status.value = error.value = '';
  try {
    const backend = backendAddress(config.backend);
    if (config.token.trim() && !permitted.value) {
      throw new Error('Autorisez d’abord l’envoi du jeton.');
    }
    if (!await browser.permissions.request({ origins: [hostPermission(backend)] })) {
      throw new Error('Permission d’accès au backend refusée.');
    }
    await browser.storage.local.set({ settings: { ...config, backend, token: config.token.trim() } });
    config.backend = backend;
    status.value = 'Paramètres enregistrés.';
    const info = await send<{ version: string }>({ type: 'health' });
    status.value = `Paramètres enregistrés. Backend connecté · RGAA ${info.version}.`;
  } catch (reason) { error.value = errorMessage(reason); }
  finally { working.value = false; }
}

async function clearData() {
  confirmation.value?.close();
  working.value = true;
  status.value = error.value = '';
  try {
    const results = await Promise.allSettled((await records()).map(item => send({ type: 'remove', id: item.job.id })));
    if (results.some(item => item.status === 'rejected')) {
      throw new Error('Certains rapports n’ont pas pu être supprimés. Rétablissez la connexion au backend correspondant.');
    }
    status.value = 'Données d’analyse supprimées.';
  } catch (reason) { error.value = errorMessage(reason); }
  finally { working.value = false; }
}
</script>

<template>
  <header class="bar"><div class="bar-inner between"><Brand /><a href="/analyses.html">Historique</a></div></header>
  <main class="page stack settings-page">
    <h1>Paramètres</h1>
    <form class="stack" @submit.prevent="save">
      <fieldset class="panel stack">
        <legend>Connexion au backend</legend>
        <label class="field">URL du backend
          <input v-model="config.backend" type="url" required maxlength="250" spellcheck="false">
          <small class="muted">L’adresse doit utiliser HTTPS ou pointer vers le service local.</small>
        </label>
        <label class="field">Jeton d’accès au backend
          <input v-model="config.token" type="password" maxlength="512" autocomplete="off">
          <small class="muted">Renseignez le jeton fourni par la personne qui héberge le service, si celui-ci en demande un.</small>
        </label>
        <div v-if="firefox && config.token.trim() && !permitted">
          <button type="button" @click="authorizeToken">Autoriser l’envoi du jeton</button>
        </div>
      </fieldset>
      <fieldset class="panel stack">
        <legend>Présentation</legend>
        <label class="field">Thème
          <select v-model="config.theme"><option value="system">Système</option><option value="light">Clair</option><option value="dark">Sombre</option></select>
        </label>
        <label class="row"><input v-model="config.autoOpen" type="checkbox"> Ouvrir automatiquement les rapports terminés</label>
      </fieldset>
      <fieldset class="panel stack">
        <legend>Analyse et confidentialité</legend>
        <label class="row"><input v-model="config.ai" type="checkbox"> Activer le mode d’analyse complète avec IA</label>
        <label class="row"><input v-model="config.screenshot" type="checkbox" :disabled="!config.ai" aria-describedby="capture-privacy"> Autoriser la capture du viewport en analyse complète</label>
        <small id="capture-privacy" class="muted">La capture est envoyée au backend après masquage des champs, cadres et motifs sensibles détectés. Vérifiez le contenu visible avant d’activer cette option sur une page privée.</small>
        <label class="row"><input v-model="config.retain" type="checkbox" aria-describedby="retention"> Conserver les nouvelles analyses dans l’historique</label>
        <small id="retention" class="muted">Rapports conservés 7 jours avec historique, 1 heure sinon.</small>
      </fieldset>
      <div class="row"><button class="primary" :disabled="working" type="submit">Enregistrer</button>
      <button :disabled="working" type="button" @click="confirmation?.showModal()">Supprimer les données d’analyse</button></div>
      <p v-if="status" role="status" class="success">{{ status }}</p>
      <p v-if="error" role="alert" class="notice error">{{ error }}</p>
    </form>
    <dialog ref="confirmation" aria-labelledby="clear-title">
      <h2 id="clear-title">Supprimer les données d’analyse</h2>
      <p>Cette action efface l’historique local et les rapports associés sur le backend.</p>
      <form method="dialog" class="row">
        <button autofocus>Annuler</button><button type="button" @click="clearData">Supprimer</button>
      </form>
    </dialog>
  </main>
</template>

<style scoped>
.settings-page { max-width: 760px; }
legend { padding-inline: .5rem; font-weight: 750; }
dialog { max-width: min(460px, 90vw); border: 1px solid var(--line); border-radius: .9rem; color: var(--text); background: var(--surface); padding: 1.4rem; }
dialog::backdrop { background: #0e1929a6; }
</style>
