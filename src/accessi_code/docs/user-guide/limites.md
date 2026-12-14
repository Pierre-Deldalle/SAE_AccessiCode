# Limites d’AccessiCode

AccessiCode aide à repérer des problèmes et à préparer un audit. L’évaluation complète de la conformité d’un site demande un échantillon de pages et de parcours, ainsi que des vérifications humaines selon la méthode du RGAA.

## Périmètre des fichiers et des pages

L’audit prend une page HTML principale comme point de départ, importée ou capturée à partir de son lien. Les autres pages fournies, ou les quelques pages internes capturées, alimentent certaines comparaisons. L’exploration complète d’un site, l’accès aux pages protégées par une connexion et le passage automatique par tous les états d’un parcours ne sont pas disponibles.

Un document partiel, une image absente ou un chemin CSS cassé peut changer le rendu ou priver un test de ses données. Examinez les avertissements de l’audit, puis comparez le résultat avec la page réellement utilisée.

## Rendu local et interactions

Playwright peut ouvrir la page locale pour récupérer des styles calculés et certaines observations d’interaction. Utilisez pour cette analyse des fichiers de confiance, car le rendu peut exécuter leur JavaScript. La page locale peut se comporter différemment d’un site servi avec son API, une session authentifiée ou des données chargées dynamiquement. Vérifiez les états ouverts, les erreurs de saisie, la navigation au clavier et le comportement avec les technologies d’assistance sur la page réelle.

## Analyses assistées par IA

L’IA intervient quand un contrôle demande d’interpréter un texte ou une image. Une réponse dépend du modèle, de la disponibilité d’Ollama et du contexte fourni. Le rôle d’une image peut par exemple changer selon sa légende, son lien ou le texte qui l’entoure.

Une confiance faible ou un manque d’indices peut conduire à **À vérifier manuellement**. Une forte confiance peut aussi accompagner un verdict erroné. Vérifiez les suggestions de correction et utilisez les [critères et tests officiels](https://accessibilite.numerique.gouv.fr/methode/criteres-et-tests/) pour confirmer les constats importants.

## Lecture d’un résultat incomplet

Même lorsque les 13 thèmes sont sélectionnés, certains contrôles peuvent rester non applicables, non testés, en erreur ou à vérifier. Les cartes calculent leur [score](comprendre-resultats.md#comment-le-pourcentage-est-calcule) sur les seuls critères tranchés. L’interface présente ces résultats à l’écran. Un audit peut être enregistré et rouvert dans AccessiCode, mais il n’existe pas d’export de rapport (PDF, tableur…).
