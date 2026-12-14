# Dépannage

## La fenêtre ne s’ouvre pas ou reste vide

Lancez AccessiCode depuis la racine du dépôt, avec le Python de l’environnement où vous avez installé `requirements.txt`. Si le terminal signale que le port `7860` est déjà utilisé, fermez l’autre instance d’AccessiCode ou le processus qui occupe ce port. Pour isoler un problème de fenêtre de bureau, essayez le [lancement dans le navigateur](installation.md#ouvrir-accessicode).

## L’audit ne démarre pas

- **Aucun document HTML.** Ajoutez un fichier `.html` ou `.htm` lisible dans **Insérer vos documents**, ou saisissez une adresse complète (par exemple `https://www.exemple.com`) dans **Lien du site web**.
- **La page du lien n’a pas pu être capturée.** Vérifiez l’adresse, la connexion à Internet et qu’aucune authentification n’est demandée. Sinon, enregistrez la page depuis votre navigateur et importez ses fichiers.
- **Aucun thème sélectionné.** Cochez au moins une thématique. Le bouton **Lancer l’audit** est désactivé quand la sélection est vide.
- **Fichier introuvable ou fichier d’une précédente sélection.** Retirez l’entrée, puis ajoutez à nouveau le fichier depuis son emplacement actuel.
- **Page principale inattendue.** Lors d’un import multiple, `index.html` ou `index.htm` est prioritaire. Vérifiez le nom indiqué dans les avertissements ou relancez avec le seul fichier HTML que vous souhaitez auditer.

## L’analyse du rendu est incomplète

Vérifiez que la page et ses fichiers CSS ou images s’ouvrent bien localement. Les dépendances qui pointent vers un sous-dossier ou un serveur peuvent manquer après l’import. Consultez [comment préparer les ressources](prise-en-main.md#1-preparer-la-page-et-ses-ressources).

Si le navigateur Playwright est absent, installez Chromium dans l’environnement de l’application avec `python -m playwright install chromium`, puis relancez. En attendant, vérifiez dans le navigateur habituel les contrastes, l’ordre du focus ou la disposition des étiquettes qui n’ont pu être évalués automatiquement.

## L’IA est indisponible ou l’audit dure longtemps

Vérifiez l’adresse `OLLAMA_HOST` et les noms `LLM_MODEL` et `VLM_MODEL` dans le fichier `.env`. Le serveur doit être joignable et disposer des modèles correspondants. Si Ollama est local, assurez-vous qu’il est démarré. Vérifiez les modèles installés avec `ollama list` sur la machine qui héberge le service. [Configuration d’Ollama](installation.md#configurer-ollama-pour-les-analyses-ia).

Quand le service est indisponible, l’application peut poursuivre les contrôles déterministes et indiquer les contrôles à reprendre manuellement. Quand il répond lentement, laissez le test en cours se terminer ou utilisez **Annuler l’audit** et relancez avec les seules thématiques utiles.

## Un test affiche une erreur ou un résultat inattendu

| Situation | Action |
| --- | --- |
| **Erreur d’exécution** | Ouvrez le détail du test, puis vérifiez la ressource, le navigateur ou le service mentionné. Réessayez si nécessaire avec une page d’exemple. |
| **Non testé** | Cherchez les données manquantes dans le détail. Ajoutez les fichiers requis ou vérifiez le contrôle manuellement. |
| **À vérifier manuellement** | Examinez la page réelle et reproduisez l’interaction concernée. Ce statut peut être attendu même avec une installation correcte. |
| **Résultat en désaccord avec la page** | Vérifiez le fichier principal, reproduisez l’état de la page et comparez le constat avec le test RGAA correspondant. |

## Essayer un contrôle en ligne de commande

Depuis la racine du dépôt, avec l’environnement Python de l’application et un fichier `.env` complet, lancez par exemple les contrôles du thème Cadres sur un site d’exemple.

```powershell
$env:PYTHONPATH = "src"
python -m scripts.debug_theme --theme 2 --site site_demo_rgaa --no-ai
```

Ce script affiche le fichier, la ligne et l’extrait HTML lorsqu’ils ont pu être déterminés. `--no-ai` désactive les requêtes à Ollama. Le script charge tout de même la configuration au démarrage. Pour reproduire les résultats qui dépendent du rendu, utilisez l’interface, qui prépare les données Playwright lorsque les thèmes choisis le demandent.
