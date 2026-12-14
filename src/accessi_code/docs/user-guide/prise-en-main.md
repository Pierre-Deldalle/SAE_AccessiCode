# Prise en main

Vous pouvez auditer une page accessible dans un navigateur ou importer une copie de ses fichiers. Si AccessiCode n’est pas installé, commencez par [l’installation](installation.md).

## 1. Préparer la page et ses ressources

### Auditer une adresse web

Dans **Lien du site web**, collez l’adresse exacte de la page, par exemple `https://www.exemple.com/contact`. Pour un site que vous développez sur votre poste, vous pouvez aussi utiliser une adresse comme `http://localhost:3000/contact` si votre serveur de développement est démarré.

AccessiCode ouvre la page dans un navigateur, récupère le HTML après son chargement et prend des captures d’écran. Il essaie aussi de récupérer les ressources utiles et jusqu’à trois pages internes liées. La page saisie reste celle qui est auditée en détail. Les pages internes servent à certains contrôles de cohérence. Pour les auditer en détail, lancez un audit avec l’adresse de chacune.

### Auditer des fichiers

Dans **Insérer vos documents**, déposez un fichier `.html` ou `.htm`, puis ajoutez ses ressources utiles, comme les feuilles CSS, les images ou les sous-titres. Utilisez de préférence les fichiers correspondant à la page affichée aux utilisateurs.

La zone d’import accepte plusieurs fichiers individuels. Ceux-ci sont copiés dans un dossier de travail. Si la page référence une ressource via un sous-dossier, cet import peut rompre le lien relatif. Pour un essai, préparez une copie avec des ressources dans le même dossier et adaptez les références dans cette copie.

### Si vous importez plusieurs pages

AccessiCode privilégie `index.html` ou `index.htm`. En leur absence, le premier fichier HTML devient la page principale. Les autres pages servent à certaines comparaisons entre pages, par exemple la cohérence des formulaires et de la navigation. Pour obtenir une analyse détaillée d’une autre page, lancez un audit en la fournissant comme page principale.

### Utiliser une adresse et des fichiers ensemble

Avec un fichier HTML et une URL, AccessiCode analyse les fichiers importés et utilise l’URL uniquement pour prendre des captures d’écran. Utilisez une URL qui correspond au HTML fourni pour éviter que le code et l’image décrivent deux versions différentes de la page.

Vous pouvez aussi joindre des documents complémentaires à un audit par URL, par exemple un fichier mentionné sur la page, sans importer de fichier HTML.

## 2. Préparer l’audit

La préparation s’affiche automatiquement au démarrage. Après avoir renseigné l’adresse ou ajouté vos fichiers, sélectionnez au moins une **thématique RGAA à auditer**. Les 13 thèmes sont cochés par défaut. Pour vérifier une correction ciblée, utilisez **Tout désélectionner** puis cochez le thème concerné.

Le bouton **?** ouvre l’aide intégrée à la page de préparation.

## 3. Lancer et suivre l’audit

Cliquez sur **Lancer l’audit**. AccessiCode commence par préparer les fichiers ou capturer la page, puis exécute les contrôles. L’écran indique l’étape en cours, le nombre de tests terminés pendant les contrôles et, lorsqu’il peut être estimé, le temps restant. Une page lente à charger ou un serveur d’IA peu réactif peut allonger l’audit.

**Annuler l’audit** interrompt l’exécution et revient à la préparation en conservant vos saisies.

## 4. Lire les résultats et refaire un audit

Sur **Votre audit d’accessibilité**, commencez par lire les avertissements, puis ouvrez une carte et dépliez un critère pour voir les tests et leurs observations. Consultez [Comprendre les résultats](comprendre-resultats.md) pour interpréter le pourcentage et savoir quoi vérifier en priorité.

Le bouton **Nouvel audit** revient à l’accueil après confirmation. Enregistrez d’abord les résultats si vous souhaitez les retrouver.

## 5. Enregistrer et retrouver un audit

1. Sur la page de résultats, cliquez sur **Enregistrer l’audit**. Donnez-lui un titre, par exemple « Contact avant correction », puis cliquez sur **Enregistrer**. La date est ajoutée automatiquement. Deux audits portant le même titre sont conservés.
2. Depuis la préparation, cliquez sur **Audits enregistrés**. Sélectionnez un audit, puis cliquez sur **Ouvrir l’audit** pour réafficher ses résultats sans relancer les contrôles.
3. Dans ce même menu, vous pouvez modifier le titre avec **Renommer** ou supprimer une entrée avec **Supprimer**. La suppression demande une confirmation et est définitive.

Le dossier de sauvegarde est affiché dans le menu. Par défaut, il se trouve dans `Documents/AccessiCode/audits` pour votre compte. La sauvegarde contient les résultats, les observations et les avertissements. Gardez séparément les fichiers ou l’adresse qui vous permettront de refaire l’audit après correction.

## Essayer avec les exemples du dépôt

Importez les fichiers de `test_files/site_demo_rgaa` pour voir des situations conformes, des anomalies et des contrôles à vérifier manuellement. Le dossier `test_files` propose aussi `site_conforme` et `site_non_conforme` pour comparer deux ensembles d’exemples. Les résultats dépendent des thèmes sélectionnés, du navigateur et de la disponibilité d’Ollama.
