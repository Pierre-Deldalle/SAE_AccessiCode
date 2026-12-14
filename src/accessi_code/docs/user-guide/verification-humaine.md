# Vérification humaine

Les résultats **À vérifier manuellement** indiquent les contrôles que l’application ne peut pas trancher. Examinez aussi les non-conformités remontées, les contrôles non testés ou en erreur, et les résultats assistés par IA qui semblent incohérents avec la page réelle.

## Confirmer un constat

1. Notez le numéro du test, la page, l’élément concerné et l’état de l’interface. Par exemple, précisez si le menu est ouvert ou si le formulaire affiche une erreur. Dans un audit par URL, le numéro de ligne correspond à la page capturée. Utilisez l’extrait ou le texte de l’élément pour retrouver l’endroit à corriger dans votre projet.
2. Lisez le [test officiel correspondant](https://accessibilite.numerique.gouv.fr/methode/criteres-et-tests/) et reproduisez le parcours dans le navigateur.
3. Relevez une preuve vérifiable, par exemple un extrait de code, une capture annotée ou les étapes nécessaires pour reproduire le problème.
4. Si le défaut est confirmé, relisez la proposition ou l’exemple de correction, lorsqu’il y en a un. Vérifiez qu’il transmet la bonne information ou conserve la fonction de l’élément. Après modification, relancez l’audit et reproduisez la vérification.

Pour retrouver l’état initial, [enregistrez l’audit avant correction](prise-en-main.md#5-enregistrer-et-retrouver-un-audit). Vous pourrez consulter les deux résultats avec des titres distincts dans **Audits enregistrés**.

## Vérifier selon le type de problème

| Sujet | Que vérifier dans la page réelle ? |
| --- | --- |
| **Clavier et focus** | Avec Tab et Maj+Tab, parcourez la page et suivez le focus visible. Activez les commandes au clavier et vérifiez que vous pouvez quitter les menus ou fenêtres. |
| **Lecteur d’écran** | Écoutez le nom des liens et des champs, l’annonce des messages d’erreur et l’ordre de lecture. Testez les actions dans leur contexte. |
| **Images et textes** | Vérifiez que l’alternative transmet l’information ou la fonction de l’image. Contrôlez que les titres, intitulés et consignes restent compréhensibles dans la page. |
| **Couleurs et mise en page** | Vérifiez les contrastes dans les états interactifs, utilisez le zoom et une fenêtre étroite, puis contrôlez que l’information reste disponible sans sa seule couleur. |
| **Médias et mouvements** | Vérifiez le contenu et la synchronisation des équivalents textuels. Testez aussi les commandes qui permettent de maîtriser la lecture ou un mouvement. |

## Conserver des décisions dans un rapport JSON existant

Ce parcours s’adresse aux développeurs qui disposent déjà d’un rapport JSON produit par le moteur, par exemple dans une intégration. Le bouton **Enregistrer l’audit** crée un fichier de sauvegarde destiné à la réouverture dans l’application. Les commandes ci-dessous attendent le format du rapport du moteur.

Depuis le dépôt installé, préparez la liste des tests dont le statut est `needs_review`.

```powershell
$env:PYTHONPATH = "src"
python -m accessi_code.review.template audit.json -o decisions_a_completer.json
```

Pour chaque test que vous avez vérifié, choisissez `pass`, `fail` ou `not_applicable`, renseignez le nom du réviseur, le motif et au moins une preuve. Une décision `fail` exige aussi une observation avec l’élément, le message et une recommandation. Retirez de la liste les entrées que vous n’avez pas encore traitées pour les laisser en `needs_review`.

```powershell
python -m accessi_code.review.resolve audit.json decisions_a_completer.json -o audit_verifie.json
```

Le second script crée une copie du rapport avec les décisions, leurs preuves et les statistiques recalculées. Conservez le rapport initial pour garder la trace de l’audit automatique.
