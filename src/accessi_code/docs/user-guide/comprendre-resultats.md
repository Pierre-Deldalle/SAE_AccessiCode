# Comprendre les résultats

La page **Votre audit d’accessibilité** présente une carte par thématique RGAA. Une carte indique un pourcentage quand au moins un critère a pu être tranché, ou un état qui explique l’absence de score. Ouvrez une carte pour consulter les critères, les tests et leurs observations.

## Comment le pourcentage est calculé

AccessiCode divise le nombre de critères **conformes** par le nombre total de critères **conformes ou non conformes**. Le calcul se fait au niveau des critères. Si un critère regroupe quatre tests, il compte une seule fois.

Par exemple, quatre critères conformes et un non conforme donnent **80 %**. Si deux autres critères sont à vérifier manuellement, le score reste à 80 %. Le détail de la carte indique le nombre de critères tranchés et ceux qui concernent la page. Un score de 100 % peut donc coexister avec des contrôles à reprendre. Le pourcentage sert à orienter la lecture du rapport AccessiCode. Le calcul officiel d’une conformité RGAA relève d’un audit complet.

| Repère sur la carte | Signification |
| --- | --- |
| Rouge, de 0 à 35 % | Le détail indique **Priorité élevée**. |
| Jaune, de 36 à 65 % | Le détail indique **À surveiller**. |
| Vert, de 66 à 100 % | Le détail indique **Satisfaisant**. |
| Cyan | Au moins un critère demande une revue humaine et aucun n’a pu être tranché. |
| Gris | Consultez le libellé pour connaître l’état de la thématique sans score. |
| Bordure rouge en pointillés | Résultat incomplet. Certains critères sont non testés ou en erreur. |

## Que signifient les statuts ?

| Libellé | Code dans les sorties techniques | Comment l’interpréter |
| --- | --- | --- |
| Conforme | `pass` | Le contrôle a été satisfait pour les éléments examinés. |
| Non conforme | `fail` | Le contrôle signale une anomalie à confirmer et à corriger dans son contexte. |
| À vérifier manuellement | `needs_review` | Les preuves sont insuffisantes ou une vérification en situation réelle est nécessaire. |
| Non applicable | `not_applicable` | Le contrôle ne concerne pas la page ou les éléments présents. |
| Non testé | `not_tested` | Le moteur n’avait pas les données ou les capacités requises pour exécuter le contrôle. |
| Erreur d’exécution | `error` | Le contrôle a rencontré un problème technique. Consultez son détail avant de relancer. |

La carte **Non sélectionnée** correspond à un thème laissé hors du périmètre de cet audit. Pour un critère composé de plusieurs tests, une non-conformité l’emporte sur les autres statuts.

## Exploiter le détail d’un thème

1. Repérez le numéro de critère et le numéro de test. Le test `8.6.1`, par exemple, porte sur la pertinence du titre.
2. Lisez le résumé, le nombre d’éléments analysés, puis l’identifiant de l’élément, le constat et la recommandation, si elle est disponible. Pour les longues listes, l’interface affiche jusqu’à 15 observations par test et indique combien d’autres existent.
3. Consultez **Contrôles à vérifier manuellement** pour préparer la suite de l’audit. Les résultats non testés ou en erreur peuvent indiquer une donnée manquante ou la cause du problème.
4. Confirmez les constats dans la page réellement utilisée, corrigez puis relancez l’audit. [Vérification humaine](verification-humaine.md).

Le moteur peut associer à une observation un nom de fichier, une ligne ou un extrait HTML. Ces détails sont accessibles lorsqu’ils sont disponibles via le script de diagnostic par thème. [Dépannage en ligne de commande](depannage.md#essayer-un-controle-en-ligne-de-commande).
