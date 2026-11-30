# Contrôles RGAA disponibles

AccessiCode suit la numérotation du **RGAA 4.1.2**. Le registre contient **258 tests rattachés à 106 critères** et répartis sur les **13 thématiques**. Le nombre de tests effectivement applicables varie selon la page, les fichiers fournis et les informations accessibles au moteur. Un même critère peut comporter un contrôle automatique et une vérification manuelle complémentaire.

## Couverture par thème

| Thème | Tests intégrés | Exemples de contrôles |
| --- | ---: | --- |
| 1. Images | 59 | Rôle informatif ou décoratif, alternative textuelle, CAPTCHA, description détaillée et légende. |
| 2. Cadres | 2 | Présence et pertinence du titre d’un cadre. |
| 3. Couleurs | 15 | Information transmise par la couleur, contrastes du texte et des éléments non textuels. |
| 4. Multimédia | 25 | Alternatives, sous-titres, audiodescriptions, commandes et accès au clavier. |
| 5. Tableaux | 15 | Résumé, titre, en-têtes et associations de cellules, tableaux de présentation. |
| 6. Liens | 6 | Intitulé présent et explicite dans son contexte. |
| 7. Scripts | 11 | Composants interactifs, accès au clavier, changements de contexte et messages de statut. |
| 8. Éléments obligatoires | 13 | Type de document, validité de certains aspects du code HTML, titres, langues et sens de lecture. |
| 9. Structuration de l’information | 9 | Titres, zones de page, listes et citations. |
| 10. Présentation de l’information | 29 | Lisibilité sans styles, focus, information sensorielle, repli de la mise en page et espacement du texte. |
| 11. Formulaires | 34 | Étiquettes et leur position, regroupements, consignes, erreurs et aide à la saisie. |
| 12. Navigation | 19 | Menus et autres moyens d’accès, liens d’évitement et ordre du focus. |
| 13. Consultation | 21 | Délais, ouverture de fenêtres, documents téléchargeables, clignotements et mouvements. |

## Quelles données servent aux contrôles ?

- **Code et ressources importés.** Les contrôles peuvent vérifier directement la présence d’une étiquette, la déclaration d’une langue ou l’association d’un en-tête à une cellule.
- **Rendu dans un navigateur.** Les styles calculés aident à mesurer des contrastes. Certaines observations de navigation et de position des étiquettes dépendent aussi du rendu.
- **Sens du texte ou de l’image.** L’IA peut aider à juger la pertinence d’un titre ou d’une alternative. Le résultat dépend du contenu fourni, du modèle et de la qualité des indices.
- **Vérification en situation réelle.** L’expérience avec une aide technique, la qualité d’une audiodescription ou la possibilité de maîtriser un mouvement peuvent demander un contrôle humain.

Retrouvez la règle exacte et la méthode de vérification à partir du numéro du test. [Critères et tests officiels du RGAA 4.1.2](https://accessibilite.numerique.gouv.fr/methode/criteres-et-tests/).
