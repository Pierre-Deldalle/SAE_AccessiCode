# Extension AccessiCode

AccessiCode analyse l’état actuellement affiché dans l’onglet actif. Le popup suit l’avancement et le rapport s’ouvre dans un onglet dédié. Le rapport documente la couverture, les anomalies justifiées par les données collectées et les points à vérifier manuellement selon les 106 critères du RGAA 4.1.2.

## Installation locale

Prérequis ‒ Python 3.14, Node.js 22.12 ou supérieur et un navigateur Chromium récent ou Firefox de bureau 142 ou supérieur.

Depuis la racine du dépôt, dans PowerShell sous Windows.

```powershell
py -3.14 -m pip install -r requirements.txt
$env:PYTHONPATH = (Resolve-Path .\src).Path
py -3.14 -m accessi_code.extension_api
```

Avec un shell POSIX, lancer `python3.14 -m pip install -r requirements.txt` puis `PYTHONPATH=src python3.14 -m accessi_code.extension_api`.

L’API écoute par défaut sur `http://127.0.0.1:8765`. Depuis un deuxième terminal à la racine du dépôt.

```sh
cd extension
npm ci
npm run build
npm run build:firefox
```

| Navigateur | Page de gestion | Installation locale |
|---|---|---|
| Chrome | `chrome://extensions` | Activer le mode développeur, puis **Charger l’extension non empaquetée** et sélectionner `extension/.output/chrome-mv3`. |
| Edge | `edge://extensions` | Activer le mode développeur, puis **Charger l’extension non empaquetée** et sélectionner le build Chromium. |
| Brave | `brave://extensions` | Activer le mode développeur et charger le même dossier Chromium. |
| Opera | `opera://extensions` | Activer le mode développeur et charger le même dossier Chromium. |
| Firefox | `about:debugging#/runtime/this-firefox` | Sélectionner **Charger un module complémentaire temporaire**, puis `extension/.output/firefox-mv3/manifest.json`. Le chargement temporaire prend fin au redémarrage de Firefox. |

Ouvrir une page web HTTP(S), cliquer sur l’icône AccessiCode et lancer l’analyse. Au premier lancement, autoriser l’accès à l’origine du backend. Le popup peut être fermé dès que l’analyse est lancée. Sélectionner **Analyse complète** pour demander les observations IA, puis activer la capture dans les paramètres si l’analyse visuelle est souhaitée.

## Configuration et données

L’analyse rapide fonctionne dès le démarrage de l’API. Pour l’analyse complète, démarrer Ollama et configurer le même fichier `.env` que l’application de bureau, à la racine du dépôt.

```dotenv
OLLAMA_HOST=http://127.0.0.1:11434
LLM_MODEL=gemma4:26b
VLM_MODEL=qwen3-vl:8b-instruct
```

```sh
ollama pull gemma4:26b
ollama pull qwen3-vl:8b-instruct
```

L’API peut aussi être lancée avec `--port`, `--host` et `--database`. Pour un backend distant, placer l’API derrière un reverse proxy HTTPS, configurer un `ACCESSICODE_EXTENSION_TOKEN` d’au moins 32 caractères dans l’environnement du service et renseigner l’origine HTTPS et le jeton dans les paramètres de l’extension. Firefox demande un consentement distinct pour l’envoi du jeton. Accéder à Ollama depuis le serveur AccessiCode.

Les rapports sont conservés dans `workspace/extension.sqlite3` pendant sept jours avec l’historique ou une heure lorsque celui-ci est désactivé. Le navigateur stocke l’identifiant d’installation, les paramètres, l’état des analyses, l’adresse de page filtrée et la référence de l’onglet. Supprimer une analyse retire également son rapport du backend. Une suppression depuis l’historique demande que le serveur hébergeant le rapport soit joignable.

| Permission | Usage |
|---|---|
| `activeTab` | Accéder temporairement à l’onglet après ouverture du popup. |
| `scripting` | Injecter le collecteur isolé dans le document principal à la demande. |
| `storage` | Conserver les préférences et l’état nécessaire à la reprise. |
| `alarms` | Réveiller le script d’arrière-plan pour reprendre le suivi. |
| Hôte facultatif | Joindre l’origine sélectionnée pour l’API. Le backend local utilise `127.0.0.1` ou `localhost`. |

La collecte transmet une projection bornée du DOM et des styles utiles. Elle anonymise les identifiants DOM et les destinations des ressources, retire les paramètres et fragments d’URL et masque les motifs sensibles détectés. Les cookies, mots de passe et valeurs des contrôles de formulaire sont exclus de la collecte. La capture du viewport est désactivée par défaut. Lorsqu’elle est activée, le navigateur masque les champs, cadres, zones d’édition et motifs détectés avant transmission. Le texte en clair et des informations personnelles affichées dans la page ou les images peuvent subsister après filtrage. Vérifier le viewport avant de demander une capture sur une page privée.

## Architecture

- `entrypoints/popup`, `options`, `analyses` et `report` contiennent les interfaces Vue et TypeScript.
- `entrypoints/inspect.ts` injecte à la demande le collecteur et les contrôles complémentaires dans le contexte isolé du document. La localisation vérifie l’onglet, le document et l’élément d’origine avant d’afficher un repère temporaire.
- `services/` gère les permissions, le stockage, les messages d’extension, la capture et la communication HTTP.
- `src/accessi_code/extension_api/` adapte la collecte à `AuditContext` et lance les contrôles du `TestRegistry` avec `AuditService`. Il utilise les clients Ollama du projet. Les analyses s’exécutent en arrière-plan sur le serveur, avec une seule exécution simultanée et une file bornée.
- WXT produit un service worker Chromium et un script d’arrière-plan événementiel pour Firefox, tous deux sous Manifest V3. Les événements SSE publient l’état et sa révision. Si le navigateur suspend le script ou si le flux se coupe, les alarmes et le popup reprennent le dernier état via GET. Après redémarrage de l’API, les rapports terminés restent disponibles et les tâches interrompues sont marquées expirées.

| Endpoint | Usage |
|---|---|
| `GET /api/extension/health` | Vérification de la connexion et de la version de l’API. |
| `POST /api/extension/analyses` | Validation de la collecte et retour immédiat de l’identifiant et de l’état. Le même identifiant rend la requête idempotente. |
| `GET /api/extension/analyses/:id` | Dernier état de l’analyse et compteurs. |
| `GET /api/extension/analyses/:id/events` | Instantanés SSE numérotés à chaque évolution de l’état. |
| `GET /api/extension/analyses/:id/report` | Rapport complet associé à l’analyse. |
| `POST /api/extension/analyses/:id/cancel` | Annulation d’une analyse active. |
| `DELETE /api/extension/analyses/:id` | Annulation et suppression du rapport associé. |

Chaque requête utilise l’en-tête `X-AccessiCode-Client` propre à l’installation. Une instance distante ajoute un jeton Bearer. Le backend reçoit la collecte sans charger l’URL ni les ressources de la page auditée.

## Méthodologie RGAA

Le catalogue versionné reprend le RGAA 4.1.2 de la DINUM sous Licence Ouverte 2.0. Il fournit les intitulés, les tests, les cas particuliers et les liens officiels. [Référentiel officiel](https://accessibilite.numerique.gouv.fr/methode/criteres-et-tests/) · [Données source et licence](https://github.com/DISIC/accessibilite.numerique.gouv.fr#licence)

| Contrôles | Tests ou critères couverts sur le document principal |
|---|---|
| Moteur Python | Alternatives des images `1.1.1–1.1.3` et `1.1.5–1.1.8` selon le rôle prouvable. Présence d’un titre de cadre `2.1.1`. Échantillons de contraste du texte `3.2.1–3.2.5`, avec vérification humaine des cas partiels. Nom des liens `6.2.1`. Langue déclarée et syntaxe du code `8.3.1`, `8.4.1`. Présence du titre de page `8.5.1`. Structure des titres `9.1.1`, `9.1.3`. Étiquetage et correspondance des labels `11.1.1–11.1.2`. |
| Moteur Python, contrôles DOM supplémentaires | Pistes de sous-titres candidates `4.3.1`, déclaration des cellules et en-têtes de tableaux `5.6.1–5.6.4`, sens de lecture `8.10.1–8.10.2`, structure des listes `9.3.1–9.3.3` et repères des zones de navigation `12.6.1`. |
| Contrôles complémentaires du navigateur | Détection des boutons HTML sans nom apparent, des attributs ARIA inconnus, de certaines valeurs ARIA invalides et des identifiants référencés en double. Ces observations orientent la vérification manuelle du test `7.1.1`. |
| Qwen3-VL | Observations sur les alternatives visuelles `1.3` et l’information par la couleur `3.1`. Requiert la capture du viewport. |
| Gemma | Observations sur les intitulés des liens `6.1`, le titre de page `8.6`, les titres de sections `9.1`, les étiquettes `11.2` et les messages d’erreur `11.10`. |
| Vérification humaine | Les autres critères et conditions nécessitant des interactions, une interprétation, une technologie d’assistance ou des preuves hors de la collecte. |

Les sorties Ollama sont validées avec un schéma JSON. Chaque référence retournée doit correspondre à un candidat du lot transmis. Le backend associe lui-même le critère, la preuve collectée et la recommandation au candidat. Les observations IA sont soumises à vérification humaine. Une indisponibilité ou une réponse invalide laisse un rapport partiel avec les résultats disponibles.

Le statut **Non testé** signale un contrôle programmé auquel il manque une donnée obligatoire, conformément à [CONVENTIONS.md](../CONVENTIONS.md). **Hors périmètre** signale un contrôle absent de l’analyse et apparaît comme un statut nul dans le JSON. **À vérifier** signale un contrôle partiel, incertain ou une observation à confirmer.

Les couvertures affichées correspondent à l’état d’une page, avec des tests parfois partiels. Un audit complet du site exige un échantillon de pages, des entrées au clavier, des vérifications manuelles et les technologies d’assistance prévues par le référentiel. La collecte est limitée à 5 000 éléments et au document principal. Le contenu interne des iframes et des racines Shadow DOM, les zones masquées, les états au survol ou au focus et les interactions ultérieures restent hors du périmètre. Certaines applications modifient leur DOM pendant la collecte. L’extension écarte les données complémentaires qu’elle ne peut plus attribuer avec suffisamment de certitude.

Le rapport propose des exports JSON et CSV complets. **Imprimer ou enregistrer en PDF** développe toutes les thématiques et ouvre la boîte d’impression du navigateur.

## Développement et validation

Depuis `extension/`.

```sh
npm ci
npm run dev
npm run dev:firefox
npm run typecheck
npm run test
npm run build
npm run build:firefox
npm run zip
npm run zip:firefox
```

Exécuter les scripts `dev` séparément. Les archives se trouvent dans `extension/.output/`. Le ZIP Firefox est accompagné d’une archive des sources WXT. Une mise en boutique passe ensuite par la revue et la signature du navigateur concerné.

Depuis la racine du dépôt, exécuter `py -3.14 -m pytest`. Pour l’intégration automatisée sous Chromium, installer le navigateur avec `py -3.14 -m playwright install chromium`, construire le build Chromium, puis exécuter `py -3.14 extension/tests/browser_smoke.py`. Le test utilise axe-core pour contrôler l’accessibilité des interfaces. Pour Firefox, construire le build Firefox, installer Selenium avec `py -3.14 -m pip install selenium` et exécuter `py -3.14 extension/tests/browser_smoke.py --firefox`. Le profil d’essai autorise l’hôte local pour pouvoir exécuter le scénario sans interaction avec une boîte de permission native. Les pages HTML dans `extension/tests/fixtures/` peuvent aussi être servies par `py -3.14 -m http.server 8766 --bind 127.0.0.1 --directory extension/tests/fixtures`.

Un essai manuel sur un profil vierge vérifie également la première permission d’hôte, les pages protégées et les prompts de consentement du navigateur. Sur la page de test, lancer une analyse complète, fermer le HUD, basculer d’onglet, puis le rouvrir. Une fois le rapport ouvert, développer un critère, localiser l’élément, retirer les annotations et essayer les exports. Pour vérifier le repli, arrêter Ollama et relancer une analyse complète. Pour vérifier la reprise réseau, interrompre l’accès au backend pendant le traitement, puis rétablir la connexion.
