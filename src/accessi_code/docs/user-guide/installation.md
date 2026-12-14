# Installation et configuration

Ces instructions concernent la version de l’application sur la branche `main`. Les commandes ci-dessous utilisent Windows et PowerShell.

## Installer l’application

1. Installez Git et Python 3.14.
2. Depuis le dossier où vous voulez placer le projet, ouvrez PowerShell et exécutez les commandes suivantes.

    ```powershell
    git clone --branch main https://github.com/Pierre-Deldalle/SAE_AccessiCode.git
    cd SAE_AccessiCode
    py -3.14 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m playwright install chromium
    ```

Playwright utilise Chromium pour ouvrir une URL, prendre des captures d’écran et effectuer certains contrôles visuels sur les fichiers importés. La commande `playwright install chromium` installe le navigateur séparément des bibliothèques Python. Si le navigateur est indisponible, vous pouvez encore importer le HTML et exécuter les contrôles qui utilisent ce code seul. [Documentation Playwright sur les navigateurs](https://playwright.dev/python/docs/browsers).

Si vous venez de mettre à jour le projet, relancez les deux dernières commandes pour installer les dépendances actuelles et le Chromium correspondant à la version de Playwright.

## Configurer Ollama pour les analyses IA

Vous pouvez faire un premier audit sans configurer Ollama. AccessiCode affiche un avertissement et poursuit les contrôles qui peuvent fonctionner seuls. Pour activer les analyses qui interprètent du texte ou des images et certaines propositions de correction, utilisez Ollama sur votre poste ou sur un serveur auquel vous avez accès. Les modèles doivent être installés sur la machine qui reçoit les requêtes.

AccessiCode utilise Qwen pour les analyses de texte et d’images. Pour une installation locale, démarrez Ollama et téléchargez le modèle une seule fois.

```powershell
ollama pull qwen3-vl:8b-instruct
```

Créez un fichier `.env` à la racine du dépôt.

```dotenv
OLLAMA_HOST=http://localhost:11434
LLM_MODEL=qwen3-vl:8b-instruct
VLM_MODEL=qwen3-vl:8b-instruct
```

| Variable | Utilisation |
| --- | --- |
| `OLLAMA_HOST` | Adresse du serveur Ollama, avec le protocole et le port si nécessaire. |
| `LLM_MODEL` | Modèle textuel utilisé, par exemple pour estimer la pertinence d’un intitulé. |
| `VLM_MODEL` | Modèle de vision utilisé pour analyser des images et certaines captures d’écran. |

Pour un serveur distant, remplacez l’adresse et les noms des modèles par ceux qui vous ont été communiqués. Les analyses IA transmettent au serveur configuré les extraits de texte, les images ou les captures nécessaires au contrôle. Si la page contient des informations confidentielles, choisissez un serveur autorisé à les traiter. Conservez le fichier `.env` dans votre copie locale.

## Ouvrir AccessiCode

Depuis la racine du dépôt, lancez la fenêtre de bureau.

```powershell
.\.venv\Scripts\python.exe src/accessi_code/ui/desktop.py
```

La fenêtre **AccessiCode** s’ouvre et affiche automatiquement la page de préparation après l’écran d’accueil. Pour utiliser l’interface directement dans le navigateur, arrêtez le lanceur de bureau, exécutez les commandes suivantes, puis ouvrez `http://127.0.0.1:7860`.

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m accessi_code.ui.app
```

Poursuivez avec la [prise en main](prise-en-main.md) ou consultez le [dépannage](depannage.md) si la fenêtre ne s’ouvre pas.
