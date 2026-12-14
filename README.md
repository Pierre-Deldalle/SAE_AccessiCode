# AccessiCode : audit d'accessibilité web assisté par IA

> Application de bureau qui repère les problèmes d'accessibilité d'une page web selon le **RGAA 4.1.2**, en combinant des contrôles automatiques en Python et des modèles d'IA exécutés avec Ollama.

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![Gradio](https://img.shields.io/badge/Interface-Gradio%206-F97316)
![Ollama](https://img.shields.io/badge/IA-Ollama-000000)
![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC)

Projet réalisé dans le cadre d'une **SAE** du **BUT Informatique, 3ᵉ année** (groupe BUT3 / TD1) :
COUSIN Bastien, DELDALLE Pierre, DEQUIDT Clément, FASQUEL Willard Nathan.

**Liens du projet :** [Trello](https://trello.com/invite/b/6a9e69cd9e7ecc7f81be4bd1/ATTI6d5ce03476f4f8542936dcd7c278e0caA8BD6A55/sae-application-intelligente-accessicode) · [Figma](https://www.figma.com/design/8FGVnLvrAo31LO5pBpBqtt/AccessiCode?node-id=0-1&p=f) · [Fiche de suivi](https://docs.google.com/document/d/1w9C-9mvlSV3VlXGjUvGZlzjsYjKelKRgISQbcst7Enw/edit?usp=sharing) · [Répartition IA / algorithme des critères RGAA](https://docs.google.com/spreadsheets/d/1b0ENA1tPMe_H5hl4iJYG6QZLoS3Tq-K3sDEvVHtcV9o/edit?usp=sharing)

---

## Sommaire

1. [Présentation](#1-présentation)
2. [Fonctionnalités](#2-fonctionnalités)
3. [Installation](#3-installation)
4. [Configuration de l'IA](#4-configuration-de-lia)
5. [Utilisation](#5-utilisation)
6. [Lire les résultats](#6-lire-les-résultats)
7. [Architecture](#7-architecture)
8. [Tests et qualité](#8-tests-et-qualité)

---

## 1. Présentation

Vérifier l'accessibilité d'un site demande de connaître le RGAA, de lire le HTML et de juger le sens des contenus (une alternative d'image est-elle pertinente ? un titre de page a-t-il du sens ?). AccessiCode automatise ce qui peut l'être et indique clairement ce qui doit être vérifié à la main.

| Approche | Quand | Exemple |
|---|---|---|
| **Analyse automatique** (Python) | La règle est objective | « La page a-t-elle une balise `<title>` ? » |
| **Analyse par IA** (texte ou image) | Il faut comprendre un contenu | « Ce titre de page est-il pertinent ? » |
| **Vérification humaine** | La machine n'est pas assez sûre | Statut « À vérifier manuellement » |

> ⚠️ AccessiCode est un **outil de pré-audit**. Il ne délivre pas de certification et ne remplace pas un audit humain complet.

---

## 2. Fonctionnalités

- **Les 13 thématiques du RGAA** sont couvertes, avec **260 tests** automatisés (images, cadres, couleurs, multimédia, tableaux, liens, scripts, éléments obligatoires, structuration, présentation, formulaires, navigation, consultation).
- **Deux façons d'auditer** :
  - importer les fichiers d'un site (HTML, CSS, images, sous-titres…), y compris **plusieurs pages HTML** ;
  - saisir **l'adresse (URL) d'une page** : elle est ouverte dans un navigateur, enregistrée avec ses ressources et quelques pages internes liées.
- **Choix des thématiques** à auditer.
- **Progression réelle** de l'audit (étape en cours, tests terminés).
- **Résultats par thématique** : score, critères, anomalies avec l'élément concerné et son emplacement, recommandations de correction.
- **Audits enregistrés** : un audit peut être sauvegardé puis rouvert plus tard.
- **Extension navigateur** (Chrome, Edge, Firefox…) : analyse la page affichée dans l'onglet actif avec le même moteur Python, exposé par une API locale. Installation et utilisation : [extension/README.md](extension/README.md).
- **Fonctionnement sans IA** : si Ollama n'est pas disponible, l'audit continue et les tests qui en dépendent sont signalés « à vérifier manuellement ».

---

## 3. Installation

### Prérequis

- **Python 3.14**
- **Git**
- **Ollama** (facultatif, voir [Configuration de l'IA](#4-configuration-de-lia))
- Un navigateur **Chromium, Chrome ou Edge** pour l'analyse d'URL et les captures d'écran

Le projet a été développé et testé sous **Windows**.

### Étapes (PowerShell)

```powershell
# 1. Récupérer le projet
git clone https://github.com/Pierre-Deldalle/SAE_AccessiCode.git
cd SAE_AccessiCode

# 2. Créer et activer un environnement virtuel
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Installer les dépendances
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-dev.txt   # outils de développement (pytest, ruff)

# 4. (Facultatif) Installer le navigateur de Playwright
#    Sans cette étape, AccessiCode utilise Edge ou Chrome s'ils sont installés.
python -m playwright install chromium
```

---

## 4. Configuration de l'IA

Créer un fichier **`.env`** à la racine du projet (il est ignoré par Git) :

```dotenv
OLLAMA_HOST=http://localhost:11434
LLM_MODEL=gemma4:26b
VLM_MODEL=qwen3-vl:8b-instruct
```

| Variable | Rôle |
|---|---|
| `OLLAMA_HOST` | Adresse du serveur Ollama (local ou distant) |
| `LLM_MODEL` | Modèle de langage : juge le sens d'un texte (titre, langue, intitulé de lien…) |
| `VLM_MODEL` | Modèle de vision : analyse les images et les captures d'écran |

Pour installer ces modèles en local :

```powershell
ollama pull gemma4:26b
ollama pull qwen3-vl:8b-instruct
```

Ce sont les modèles avec lesquels le projet a été évalué. Si le fichier `.env` est absent ou si Ollama ne répond pas, l'audit se fait sans IA et un avertissement s'affiche.

---

## 5. Utilisation

### Lancer l'application

```powershell
python src/accessi_code/ui/desktop.py
```

Une fenêtre « AccessiCode » s'ouvre (l'interface Gradio tourne en arrière-plan sur `http://127.0.0.1:7860`).

### Réaliser un audit

1. **Importer** les fichiers de la page à auditer, ou **saisir son URL**.
2. **Choisir les thématiques** RGAA (toutes sont cochées par défaut).
3. Cliquer sur **« Lancer l'audit »** et suivre la progression.
4. Sur la page de résultats, **cliquer sur une thématique** pour voir ses critères, ses anomalies et les corrections proposées.
5. **Enregistrer** l'audit pour le retrouver plus tard. Les audits sont stockés dans `Documents/AccessiCode/audits`.

Des sites d'exemple sont fournis dans [`test_files/`](test_files/) : `site_conforme`, `site_non_conforme`, `site_demo_rgaa` et `consultation_file`.

---

## 6. Lire les résultats

### Statuts

| Statut | Signification |
|---|---|
| **Conforme** | Le contrôle est réussi |
| **Non conforme** | Une non-conformité est détectée |
| **À vérifier manuellement** | La machine n'est pas sûre : un humain doit trancher |
| **Non applicable** | Le contrôle ne concerne pas cette page |
| **Non testé** | Une ressource nécessaire manque (image, capture, IA…) |
| **Erreur** | Un problème est survenu pendant l'analyse |

Le statut « À vérifier manuellement » évite de confondre « je ne sais pas » avec « c'est conforme ».

### Score d'une thématique

```text
score = critères conformes / (critères conformes + critères non conformes)
```

Seuls les critères tranchés comptent. S'il n'y en a aucun, aucun pourcentage n'est affiché.

| Couleur | Signification |
|---|---|
| 🔴 Rouge (0 à 35 %) | Priorité élevée |
| 🟡 Jaune (36 à 65 %) | À surveiller |
| 🟢 Vert (66 à 100 %) | Satisfaisant |
| 🔵 Cyan | À vérifier manuellement |
| ⚪ Gris | Non évaluée |

> Ces seuils sont propres à AccessiCode et servent à prioriser les corrections. **Ce n'est pas un taux officiel de conformité RGAA.**

---

## 7. Architecture

Le code est découpé en couches indépendantes : les tests RGAA ne connaissent pas l'interface, et l'interface ne contient aucune règle RGAA.

```mermaid
flowchart LR
    UI["Interface<br/>ui/"] --> ORCH["Orchestrateur<br/>service/"]
    ORCH --> CTX["Préparation des fichiers<br/>ou capture de l'URL<br/>input/"]
    ORCH --> RUN["Exécution des tests RGAA<br/>rgaa/"]
    RUN --> ANA["Analyse HTML / CSS<br/>analysis/"]
    RUN --> AI["IA via Ollama<br/>ai/"]
    RUN --> RES["Résultats et scores<br/>service/"] --> UI
```

```text
src/accessi_code/
├── ui/          Interface (Gradio dans une fenêtre pywebview) ; point d'entrée : desktop.py
├── service/     Orchestration d'un audit, progression, scores, audits enregistrés
├── input/       Collecte des fichiers, capture d'une URL, construction du contexte d'audit
├── rgaa/        Moteur de tests ; un dossier par thématique dans rgaa/tests/
├── analysis/    Fonctions d'analyse (DOM, CSS, contrastes, liens, formulaires…)
├── ai/          Clients Ollama, prompts et analyseurs IA
├── models/      Structures de données (contexte, résultats, statuts)
└── extension_api/  API locale utilisée par l'extension navigateur (code de l'extension : extension/)
```

Autres dossiers : [`tests/`](tests/) (tests unitaires), [`evals/`](evals/) (évaluation et optimisation des prompts IA), [`scripts/`](scripts/) (débogage du moteur sans interface), [`test_files/`](test_files/) (sites d'exemple).

Chaque test RGAA est une classe qui hérite de `RGAATest` et implémente une méthode asynchrone `run`. La méthode pour en ajouter un est décrite dans [CONVENTIONS.md](CONVENTIONS.md).

**Technologies :** Python 3.14, BeautifulSoup (HTML), Gradio et pywebview (interface), Playwright (navigateur), Ollama et aiohttp (IA), pydantic-settings (configuration), pytest et Ruff (qualité).

---

## 8. Tests et qualité

```powershell
python -m pytest -q             # tests unitaires (l'IA est simulée, Ollama n'est pas nécessaire)
python -m ruff check .          # lint
python -m ruff format .         # formatage
```

### Évaluer les prompts IA

Le dossier [`evals/`](evals/) mesure la qualité des réponses de l'IA sur des jeux de données annotés (titre de page, langue, alternatives d'images, structure…), découpés en `train`, `validation` et `test`. Ces commandes nécessitent Ollama :

```powershell
python -m evals.run_evals title --dataset validation   # évaluer le prompt d'une tâche
python -m evals.compare_prompts title                 # comparer plusieurs prompts candidats
python -m evals.optimize_prompt title                 # générer et tester de meilleurs prompts
```

### Intégration continue

À chaque push ou pull request sur `main`, GitHub Actions ([`ci.yml`](.github/workflows/ci.yml)) vérifie le formatage et le lint, puis lance les tests.

Le projet a été mené en **sprints** (suivi sur Trello, comptes rendus dans [`src/accessi_code/docs/monitoring/`](src/accessi_code/docs/monitoring/)), avec **une branche par user story** fusionnée dans `main` par pull request.
