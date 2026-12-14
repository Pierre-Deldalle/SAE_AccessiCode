---
title: "Guide utilisateur - AccessiCode"
author: "Équipe AccessiCode"
lang: fr-FR
---

# Guide utilisateur

## 1. À quoi sert AccessiCode ?

AccessiCode est une application de bureau de pré-audit. Elle aide à repérer des problèmes d’accessibilité dans une page web en combinant des règles automatiques, l’analyse du rendu et, pour certains contrôles, l’interprétation de textes et d’images par intelligence artificielle. Le diagnostic s’appuie sur le **RGAA 4.1.2**. Une évaluation complète de conformité demande un audit humain des pages et des parcours.

## 2. Installer et lancer l’application

Dans PowerShell sous Windows, avec Git et Python 3.14 installés, récupérez la version de l’application sur `main`.

```powershell
git clone --branch main https://github.com/Pierre-Deldalle/SAE_AccessiCode.git
cd SAE_AccessiCode
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe src/accessi_code/ui/desktop.py
```

Chromium sert à ouvrir les URL, à prendre des captures et à effectuer les contrôles qui dépendent du rendu. Après une mise à jour, relancez les commandes d’installation des bibliothèques et de Chromium. Pour les contrôles assistés par IA, utilisez un serveur Ollama joignable, avec les modèles installés sur ce serveur. À la racine du dépôt, créez un fichier `.env` en adaptant l’exemple ci-dessous à votre installation.

```dotenv
OLLAMA_HOST=http://localhost:11434
LLM_MODEL=qwen3-vl:8b-instruct
VLM_MODEL=qwen3-vl:8b-instruct
```

Vous pouvez commencer sans Ollama. Les analyses qui nécessitent l’IA peuvent rester à vérifier ou non évaluées. Les extraits de contenu, images et captures nécessaires aux analyses IA sont transmis au serveur renseigné dans `OLLAMA_HOST`.

## 3. Réaliser un audit

1. Après l’écran d’accueil, collez l’adresse de la page dans **Lien du site web** ou déposez un fichier `.html` ou `.htm` dans **Insérer vos documents** avec ses ressources. Vous pouvez saisir l’adresse de votre serveur de développement local.
2. Par URL, AccessiCode capture la page après son chargement et peut récupérer jusqu’à trois pages internes pour certaines comparaisons. Si vous fournissez aussi un fichier HTML, AccessiCode analyse l’import et utilise l’URL pour les captures d’écran. Si vous importez plusieurs pages, `index.html` ou `index.htm` est prioritaire. Sinon, le premier fichier HTML devient la page principale.
3. Choisissez les **Thématiques RGAA à auditer**. Les 13 sont cochées au départ. Cliquez sur **Lancer l’audit**.
4. Suivez la progression et l’estimation du temps restant. **Annuler l’audit** revient à la préparation en conservant vos saisies.
5. Sur **Votre audit d’accessibilité**, lisez les avertissements, ouvrez la carte d’une thématique et dépliez le critère à examiner.

Pour un premier essai, utilisez les fichiers du dossier `test_files/site_demo_rgaa`.

## 4. Lire la synthèse

Chaque carte présente un état ou un pourcentage. Le pourcentage est la part de critères **conformes** parmi les critères tranchés **conformes ou non conformes**. Par exemple, quatre conformes et un non conforme donnent 80 %, même si d’autres critères sont encore à vérifier. Une bordure rouge en pointillés indique que des critères n’ont pas pu être évalués. Le détail montre combien de critères ont été tranchés et liste les tests, les éléments concernés et les recommandations disponibles.

| Statut | Signification |
| --- | --- |
| Conforme | Le contrôle a été satisfait pour les éléments examinés. |
| Non conforme | Le contrôle signale une anomalie à vérifier dans la page réelle. |
| À vérifier manuellement | Une personne doit compléter la vérification. |
| Non applicable | Le contrôle ne concerne pas la page ou les éléments présents. |
| Non testé | Il manque une donnée ou une capacité nécessaire à l’exécution. |
| Erreur d’exécution | Un problème technique a empêché le contrôle d’aboutir. |

Les cartes rouges couvrent les scores de 0 à 35 %, les jaunes de 36 à 65 % et les vertes de 66 à 100 %. Un thème sans score peut signaler une revue manuelle, une erreur, des données manquantes ou l’absence d’éléments concernés. Consultez son libellé et son détail.

Le détail peut afficher le fichier, le numéro de ligne, le **Code concerné**, une recommandation et un exemple de correction. En mode URL, la ligne correspond au HTML capturé. Relisez toute **Proposition de l’IA** et adaptez l’exemple au site avant de modifier le code source.

## 5. Connaître la couverture

Le registre contient **260 tests répartis sur 106 critères dans les 13 thèmes**. Les thèmes couvrent les images, cadres, couleurs, médias, tableaux, liens et scripts, ainsi que les éléments obligatoires, la structuration, la présentation, les formulaires, la navigation et la consultation. Certains contrôles complémentaires peuvent examiner une capture pour repérer les informations transmises par la couleur, la forme, la taille ou la position. Utilisez le numéro affiché pour retrouver la méthode du contrôle. [Critères et tests officiels du RGAA 4.1.2](https://accessibilite.numerique.gouv.fr/methode/criteres-et-tests/).

## 6. Vérifier et corriger

Pour une anomalie, relevez la référence du test et retrouvez l’élément dans le code ou la page affichée. Reproduisez le parcours dans le navigateur, au clavier ou au lecteur d’écran selon le contrôle. Confirmez l’observation, corrigez la page, puis relancez l’audit et répétez la vérification humaine.

Le navigateur utilisé pour une capture par URL ouvre sa propre session. Vérifiez les parcours authentifiés, l’ordre du focus, les messages d’erreur et les équivalents des contenus multimédias dans la page réelle. L’analyse du rendu de fichiers importés peut exécuter leur JavaScript. Utilisez des fichiers de confiance.

## Enregistrer et retrouver les résultats

Sur la page de résultats, cliquez sur **Enregistrer l’audit**, saisissez un titre et validez. Depuis la préparation, cliquez sur **Audits enregistrés**, choisissez une entrée et ouvrez-la. Le même menu permet de renommer ou de supprimer un audit. Les sauvegardes se trouvent par défaut dans `Documents/AccessiCode/audits` pour votre compte. Elles conservent les résultats tels qu’ils étaient, même si le site évolue.

## 7. Résoudre les problèmes courants

- **L’audit ne démarre pas.** Vérifiez qu’une URL ou un fichier HTML et au moins un thème sont renseignés.
- **Le lien ne peut pas être ouvert.** Vérifiez qu’il est joignable et que la page est accessible sans reprendre votre session habituelle. Essayez l’import de fichiers si la capture échoue.
- **Le rendu est incomplet.** Relancez l’installation de Chromium avec le Python de l’application et vérifiez l’accès aux ressources. L’import de fichiers individuels peut rompre les chemins vers les sous-dossiers.
- **L’IA est indisponible.** Vérifiez l’adresse du serveur et les modèles dans `.env`, puis vérifiez les contrôles concernés manuellement si besoin.
- **L’audit est lent.** Limitez la sélection aux thèmes utiles. La durée dépend notamment du nombre de contrôles et de la disponibilité du serveur Ollama.
- **Un test est en erreur ou non testé.** Consultez son détail pour identifier une erreur technique ou les données manquantes avant de relancer.

Pour aller plus loin, consultez la [prise en main](prise-en-main.md), le [détail des résultats](comprendre-resultats.md) ou le [dépannage](depannage.md).
