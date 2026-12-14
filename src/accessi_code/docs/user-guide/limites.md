# Limites d’AccessiCode

AccessiCode aide à repérer des problèmes et à préparer un audit. L’évaluation complète de la conformité d’un site demande un échantillon de pages et de parcours, ainsi que des vérifications humaines selon la méthode du RGAA.

## Périmètre des fichiers et des pages

Un audit porte sur une page principale. À partir d’une URL, AccessiCode peut capturer jusqu’à quatre pages au total, en comptant celle que vous avez saisie. Les autres pages capturées ou fournies servent à certaines comparaisons. Pour contrôler un site, choisissez ses pages et ses parcours représentatifs et auditez-les séparément.

Un document partiel, une image absente ou un chemin CSS cassé peut changer le rendu ou priver un test de ses données. Examinez les avertissements de l’audit, puis comparez le résultat avec la page réellement utilisée.

## Rendu local et interactions

L’audit par URL ouvre un navigateur indépendant, sans reprendre la session de votre navigateur habituel. Si une page demande une connexion, l’audit risque de porter sur l’écran de connexion. Il observe l’état obtenu au chargement, puis analyse une copie du HTML capturé. Les scripts de cette copie ne sont pas réexécutés lors du rendu local.

Le rendu de fichiers HTML importés peut exécuter leur JavaScript. Utilisez des fichiers de confiance. Certaines images, feuilles de style ou données chargées par le site peuvent manquer. Vérifiez les menus ouverts, les erreurs de saisie, la navigation au clavier et le comportement avec les technologies d’assistance dans la page réelle.

## Analyses assistées par IA

L’IA intervient quand un contrôle demande d’interpréter un texte, une image ou une capture. Une réponse dépend du modèle, de la disponibilité d’Ollama et du contexte fourni. Le rôle d’une image peut par exemple changer selon sa légende, son lien ou le texte qui l’entoure.

Une confiance faible ou un manque d’indices peut conduire à **À vérifier manuellement**. Une forte confiance peut aussi accompagner un verdict erroné. Vérifiez les suggestions de correction et utilisez les [critères et tests officiels](https://accessibilite.numerique.gouv.fr/methode/criteres-et-tests/) pour confirmer les constats importants.

## Lecture d’un résultat incomplet

Même lorsque les 13 thèmes sont sélectionnés, certains contrôles peuvent rester non applicables, non testés, en erreur ou à vérifier. Les cartes calculent leur [score](comprendre-resultats.md#comment-le-pourcentage-est-calcule) sur les seuls critères tranchés. Vous pouvez [enregistrer les résultats sur votre poste](prise-en-main.md#5-enregistrer-et-retrouver-un-audit) et les rouvrir dans AccessiCode. L’interface ne propose pas d’export PDF ou de rapport à partager.
