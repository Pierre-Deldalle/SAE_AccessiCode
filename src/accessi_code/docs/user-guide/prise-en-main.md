# Prise en main

Cette page explique comment passer d’une page web (ses fichiers ou son adresse) à un premier rapport d’accessibilité. Si AccessiCode n’est pas installé, commencez par [l’installation](installation.md).

## 1. Préparer la page et ses ressources

Prévoyez un fichier `.html` ou `.htm` lisible, puis ajoutez les ressources locales nécessaires au contrôle. Une feuille CSS référencée, une image ou un fichier de sous-titres peut modifier les conclusions. Utilisez autant que possible le HTML et les ressources correspondant à la page affichée aux utilisateurs.

La zone d’import accepte plusieurs fichiers individuels. Ceux-ci sont copiés dans un dossier de travail. Si la page référence une ressource via un sous-dossier, cet import peut rompre le lien relatif. Pour un essai, préparez une copie avec des ressources dans le même dossier et adaptez les références dans cette copie.

### Si vous auditez une page à partir de son lien

Avec un lien seul, AccessiCode ouvre la page dans un navigateur et attend la fin de son chargement. Le HTML obtenu après exécution du JavaScript est enregistré avec les feuilles de style, les images et les fichiers associés. Jusqu’à trois pages internes liées depuis la page sont capturées de la même façon pour les critères qui comparent plusieurs pages. Une page protégée par une connexion ne peut pas être capturée.

### Si vous importez plusieurs pages

AccessiCode privilégie `index.html` ou `index.htm`. En leur absence, le premier fichier HTML devient la page principale. Les autres pages servent à certaines comparaisons entre pages, par exemple la cohérence des formulaires et de la navigation. Pour obtenir une analyse détaillée d’une autre page, lancez un audit en la fournissant comme page principale.

## 2. Préparer l’audit

1. Cliquez sur **Accéder à l’application**.
2. Dans **Insérer vos documents**, déposez vos fichiers ou sélectionnez-les, **ou** saisissez l’adresse de la page dans **Lien du site web**. Si des fichiers HTML sont importés, ce sont eux qui sont audités : le lien sert alors seulement aux captures d’écran de la page.
3. Sélectionnez au moins une **thématique RGAA à auditer**. Les 13 thèmes sont cochés par défaut. Les boutons **Tout sélectionner** et **Tout désélectionner** permettent de repartir d’une sélection complète ou vide.

Le bouton **?** ouvre l’aide intégrée à la page de préparation.

## 3. Lancer et suivre l’audit

Cliquez sur **Lancer l’audit**. Selon les thèmes choisis, AccessiCode prépare les fichiers, analyse le rendu, exécute les contrôles puis prépare la synthèse. L’écran de chargement affiche le nombre de tests terminés ainsi qu’une estimation du temps restant. Les estimations se précisent à partir des audits précédents et varient notamment selon le serveur IA.

**Annuler l’audit** interrompt l’exécution et revient à la préparation.

## 4. Lire les résultats et refaire un audit

Sur **Votre audit d’accessibilité**, commencez par lire les avertissements, puis ouvrez une carte pour voir les critères, les tests et les observations du thème. Consultez [Comprendre les résultats](comprendre-resultats.md) pour interpréter le pourcentage et savoir quoi vérifier en priorité.

Cliquez sur **💾 Enregistrer l’audit** et donnez-lui un titre pour le conserver. Le bouton **📂 Audits enregistrés**, sur la page de préparation, permet ensuite de rouvrir, renommer ou supprimer un audit. Les audits sont stockés dans `Documents/AccessiCode/audits`.

Le bouton **Nouvel audit** vous ramène à l’accueil après confirmation.

## Essayer avec les exemples du dépôt

Importez les fichiers de `test_files/site_demo_rgaa` pour voir des situations conformes, des anomalies et des contrôles à vérifier manuellement. Le dossier `test_files` propose aussi `site_conforme` et `site_non_conforme` pour comparer deux ensembles d’exemples. Les résultats dépendent des thèmes sélectionnés, du navigateur et de la disponibilité d’Ollama.
