<script setup lang="ts">
import { Crosshair } from '@lucide/vue';
import type { Finding } from '../types';

defineProps<{ finding: Finding }>();
defineEmits<{ locate: [Finding] }>();
const source = { automatic: 'Moteur RGAA', browser: 'Contrôle DOM', visual: 'IA visuelle', semantic: 'IA sémantique' };
const severity = { high: 'Élevée', moderate: 'Modérée', review: 'À qualifier' };
</script>

<template>
  <article class="finding">
    <p class="row"><span class="tag">{{ source[finding.origin] }}</span>
      <strong :class="finding.confirmed ? 'error' : ''">{{ finding.confirmed ? 'Anomalie confirmée' : 'Observation à vérifier' }}</strong>
      <span class="tag">Gravité · {{ severity[finding.severity] }}</span></p>
    <p>{{ finding.message }}</p>
    <dl class="small">
      <dt>Élément du DOM</dt>
      <dd><code>&lt;{{ finding.evidence.tag }}&gt;</code> · Référence {{ finding.evidence.ref }}</dd>
      <dt v-if="finding.evidence.selector">Sélecteur CSS</dt>
      <dd v-if="finding.evidence.selector"><code>{{ finding.evidence.selector }}</code></dd>
      <dt v-if="finding.evidence.text">Texte collecté</dt>
      <dd v-if="finding.evidence.text">{{ finding.evidence.text }}</dd>
      <dt v-if="Object.keys(finding.evidence.attributes).length">Attributs filtrés</dt>
      <dd v-if="Object.keys(finding.evidence.attributes).length"><code>{{ JSON.stringify(finding.evidence.attributes) }}</code></dd>
      <dt v-if="Object.keys(finding.evidence.details).length">Preuve du contrôle</dt>
      <dd v-if="Object.keys(finding.evidence.details).length"><code>{{ JSON.stringify(finding.evidence.details) }}</code></dd>
      <dt v-if="finding.origin === 'visual' && finding.evidence.rect">Zone dans le viewport (x, y, largeur, hauteur)</dt>
      <dd v-if="finding.origin === 'visual' && finding.evidence.rect">{{ finding.evidence.rect.join(', ') }}</dd>
    </dl>
    <p v-if="finding.recommendation"><strong>Correction proposée</strong><br>{{ finding.recommendation }}</p>
    <pre v-if="finding.example">{{ finding.example }}</pre>
    <button class="no-print" type="button" @click="$emit('locate', finding)"><Crosshair :size="17" aria-hidden="true" /> Localiser sur la page</button>
  </article>
</template>

<style scoped>
.finding { border-left: 3px solid var(--blue); background: var(--base); padding: .8rem 1rem; border-radius: .45rem; }
dl { display: grid; grid-template-columns: minmax(0, 9rem) minmax(0, 1fr); gap: .35rem .7rem; }
dt { font-weight: 650; } dd { margin: 0; }
@media (max-width: 520px) { dl { display: block; } dd { margin-bottom: .35rem; } }
</style>
