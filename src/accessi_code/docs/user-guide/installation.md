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

L’installation de Chromium permet à Playwright de rendre la page locale pour les contrôles qui ont besoin de styles calculés ou d’observations du navigateur. La préparation des fichiers et les contrôles fondés sur le code HTML peuvent fonctionner si le rendu est indisponible. [Documentation Playwright sur les navigateurs](https://playwright.dev/python/docs/browsers).

## Configurer Ollama pour les analyses IA

Les contrôles déterministes restent disponibles sans Ollama. Pour activer les analyses qui interprètent du texte ou des images, utilisez une installation Ollama locale ou un serveur auquel vous avez accès. Les modèles doivent être installés sur le serveur qui reçoit les requêtes.

Pour une installation locale, démarrez Ollama et téléchargez les modèles retenus. Les noms ci-dessous sont des exemples utilisés dans le projet.

```powershell
ollama pull gemma4:26b
ollama pull qwen3-vl:8b-instruct
```

Créez un fichier `.env` à la racine du dépôt.

```dotenv
OLLAMA_HOST=http://localhost:11434
LLM_MODEL=gemma4:26b
VLM_MODEL=qwen3-vl:8b-instruct
```

| Variable | Utilisation |
| --- | --- |
| `OLLAMA_HOST` | Adresse du serveur Ollama, avec le protocole et le port si nécessaire. |
| `LLM_MODEL` | Modèle textuel utilisé, par exemple pour estimer la pertinence d’un intitulé. |
| `VLM_MODEL` | Modèle de vision utilisé pour analyser le contenu d’images. |

Pour un serveur distant, remplacez l’adresse et les noms des modèles par ceux qui vous ont été communiqués. Les analyses IA envoient au serveur configuré les extraits de texte ou les images nécessaires au contrôle. Conservez le fichier `.env` dans votre copie locale.

## Ouvrir AccessiCode

Depuis la racine du dépôt, lancez la fenêtre de bureau.

```powershell
.\.venv\Scripts\python.exe src/accessi_code/ui/desktop.py
```

La fenêtre **AccessiCode** affiche l’interface servie sur le poste à l’adresse `http://127.0.0.1:7860`. Pour utiliser l’interface directement dans le navigateur, arrêtez le lanceur de bureau, puis exécutez les commandes suivantes.

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m accessi_code.ui.app
```

Poursuivez avec la [prise en main](prise-en-main.md) ou consultez le [dépannage](depannage.md) si la fenêtre ne s’ouvre pas.
