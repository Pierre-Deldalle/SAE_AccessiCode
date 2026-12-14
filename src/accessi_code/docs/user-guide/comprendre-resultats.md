# Comprendre les résultats

La page **Votre audit d’accessibilité** présente une carte par thématique RGAA. Commencez par lire les avertissements au-dessus des cartes. Ils peuvent indiquer la page capturée, des ressources manquantes ou l’indisponibilité de l’IA. La synthèse affiche aussi la durée de l’audit et l’utilisation de l’IA.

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

1. Ouvrez une carte et dépliez un critère. Le détail regroupe d’abord les **Critères non conformes**, puis les **Critères à vérifier manuellement** et les **Critères non évalués**. Le critère présente son intitulé, son impact pour les utilisateurs et un lien vers la fiche RGAA lorsque ces informations sont disponibles.
2. Repérez le numéro de test, son résumé et le nombre d’éléments analysés. Le test `8.6.1`, par exemple, porte sur la pertinence du titre de la page.
3. Lisez les observations. Lorsqu’ils sont disponibles, le fichier, le numéro de ligne et le bloc **Code concerné** aident à retrouver le problème. Pour un audit par URL, la ligne renvoie au HTML capturé après chargement. Pour retrouver le code dans votre projet, cherchez le texte, l’identifiant ou la balise de l’élément.
4. Pour un test **Non testé** ou en **Erreur d’exécution**, consultez les données manquantes ou le détail de l’erreur. L’interface montre jusqu’à 15 observations par test et indique combien d’autres existent.

## Utiliser les aides à la correction

- **Comment corriger** explique la modification à envisager.
- **Proposition de l’IA (à relire)** peut donner un titre de remplacement, une alternative textuelle ou un autre texte adapté à l’élément. Vérifiez que la proposition reprend les informations de votre page et préserve le sens ou la fonction de l’élément.
- **Exemple de correction** ou **Code corrigé (exemple)** montre une modification possible du code. Adaptez-la à votre page. Les changements s’appliquent dans le site ou dans le fichier source que vous maintenez.

Après correction, relancez l’audit avec la même page et les mêmes thèmes. Reproduisez aussi le parcours réel lorsque le contrôle dépend d’une interaction. [Vérification humaine](verification-humaine.md) · [Enregistrer et retrouver un audit](prise-en-main.md#5-enregistrer-et-retrouver-un-audit).
