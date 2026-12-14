# Dépannage

## La fenêtre ne s’ouvre pas ou reste vide

Lancez AccessiCode depuis la racine du dépôt, avec le Python de l’environnement où vous avez installé `requirements.txt`. Si le terminal signale que le port `7860` est déjà utilisé, fermez l’autre instance d’AccessiCode ou le processus qui occupe ce port. Pour isoler un problème de fenêtre de bureau, essayez le [lancement dans le navigateur](installation.md#ouvrir-accessicode).

## Une bibliothèque est introuvable après une mise à jour

Avec l’environnement de l’application créé dans le dossier `.venv`, relancez ces commandes depuis la racine du dépôt.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

## L’audit ne démarre pas

- **Aucune page à auditer.** Renseignez une URL dans **Lien du site web** ou ajoutez un fichier `.html` ou `.htm` lisible dans **Insérer vos documents**.
- **Aucun thème sélectionné.** Cochez au moins une thématique. Le bouton **Lancer l’audit** est désactivé quand la sélection est vide.
- **Fichier introuvable ou fichier d’une précédente sélection.** Retirez l’entrée, puis ajoutez à nouveau le fichier depuis son emplacement actuel.
- **Page principale inattendue.** Lors d’un import multiple, `index.html` ou `index.htm` est prioritaire. Vérifiez le nom indiqué dans les avertissements ou relancez avec le seul fichier HTML que vous souhaitez auditer.

## Le lien ne peut pas être capturé

1. Ouvrez l’adresse dans votre navigateur habituel pour vérifier qu’elle est joignable. Utilisez une adresse `https://` ou `http://` et, pour un site local, vérifiez que le serveur est démarré.
2. Vérifiez si la page exige une connexion, affiche une redirection ou bloque l’accès. AccessiCode ouvre une session indépendante de la vôtre. Choisissez une page accessible directement ou importez son HTML et ses ressources.
3. Si le message signale **Aucun navigateur compatible accessible**, réinstallez Chromium en suivant les commandes ci-dessus. Si l’audit démarre mais signale des pages internes ou des ressources manquantes, examinez les avertissements sur l’écran de résultats puis vérifiez les contrôles concernés dans la page réelle.

## L’analyse du rendu est incomplète

Vérifiez que la page et ses fichiers CSS ou images s’ouvrent bien localement. Les dépendances qui pointent vers un sous-dossier ou un serveur peuvent manquer après l’import. Consultez [comment préparer les ressources](prise-en-main.md#1-preparer-la-page-et-ses-ressources).

Si le navigateur Playwright est absent, installez Chromium avec le Python qui lance AccessiCode, puis relancez l’audit. Pour les contrôles visuels qui demandent une capture, utilisez l’URL de la page, éventuellement en complément des fichiers HTML correspondants. Vérifiez dans le navigateur habituel les contrastes, l’ordre du focus ou la disposition des étiquettes que l’application n’a pas pu évaluer.

## L’IA est indisponible ou l’audit dure longtemps

Vérifiez l’adresse `OLLAMA_HOST` et les noms `LLM_MODEL` et `VLM_MODEL` dans le fichier `.env`. Le serveur doit être joignable et disposer des modèles correspondants. Si Ollama est local, assurez-vous qu’il est démarré. Vérifiez les modèles installés avec `ollama list` sur la machine qui héberge le service. [Configuration d’Ollama](installation.md#configurer-ollama-pour-les-analyses-ia).

Quand le service est indisponible, l’application peut poursuivre les contrôles déterministes et indiquer les contrôles à reprendre manuellement. Quand il répond lentement, laissez le test en cours se terminer ou utilisez **Annuler l’audit** et relancez avec les seules thématiques utiles.

## Un audit enregistré n’apparaît pas

Dans **Audits enregistrés**, vérifiez le dossier affiché et le compte utilisé pour lancer l’application. Les audits sont enregistrés sur le poste, dans ce dossier. Si deux audits portent le même nom, distinguez-les par leur date. Si **Enregistrer l’audit** affiche une erreur, vérifiez que le dossier n’est pas protégé en écriture et que le disque dispose de place.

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
