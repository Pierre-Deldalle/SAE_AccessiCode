# Glossaire

## Accessibilité numérique

Capacité d'un service numérique à être utilisé par le plus grand nombre de personnes possible, notamment par les personnes utilisant des technologies ou des modes d'interaction différents.

## AccessiCode

Outil d'aide à l'analyse de l'accessibilité de pages Web développé autour de contrôles RGAA automatisés et, pour certaines vérifications, d'analyses par intelligence artificielle.

## Alternative textuelle

Information textuelle permettant de transmettre le contenu ou la fonction d'un élément non textuel, notamment une image, lorsque cela est nécessaire.

## Audit

Examen structuré d'un site, d'une page ou d'un contenu permettant d'identifier des écarts par rapport à des règles ou à un référentiel.

## Capture de page

Copie de l’état d’une page après son chargement dans le navigateur. Lors d’un audit par URL, AccessiCode récupère le HTML rendu et prend séparément des captures d’écran pour les contrôles visuels.

## Critère

Règle du RGAA utilisée pour déterminer si un aspect donné de l'accessibilité est respecté.

Un critère peut être associé à plusieurs tests.

## Test RGAA

Vérification numérotée rattachée à un critère. Par exemple, le test `8.6.1` porte sur la pertinence du titre de la page et appartient au critère `8.6`.

## Focus clavier

Position courante du clavier dans la page. Un indicateur visible aide à identifier l’élément qui recevra la prochaine action.

## HTML

**HyperText Markup Language**.

Langage utilisé pour structurer le contenu d'une page Web.

## IA

**Intelligence artificielle**.

Dans AccessiCode, certaines analyses utilisent un modèle d'intelligence artificielle lorsqu'une simple règle automatique ne suffit pas à interpréter le contenu.

## Ollama

Service qui exécute les modèles d’intelligence artificielle configurés pour AccessiCode. Un modèle textuel (LLM) interprète du texte. Un modèle de vision (VLM) aide à interpréter les images et les captures d’écran.

## Playwright

Outil qui pilote le navigateur pour ouvrir une URL, prendre des captures ou mesurer le rendu d’une page. AccessiCode utilise Chromium pour ces opérations.

## Rendu local

Affichage dans un navigateur de la copie d’une page récupérée par URL ou importée depuis des fichiers. AccessiCode peut y relever, par exemple, les couleurs réellement appliquées aux textes.

## Token

Unité utilisée par un modèle d’IA pour traiter une requête et produire sa réponse. Le compteur de tokens donne une indication de l’utilisation de l’IA pendant l’audit.

## Lecteur d'écran

Logiciel permettant notamment de restituer vocalement ou sous une autre forme accessible les informations affichées à l'écran.

Il est utilisé par certaines personnes aveugles ou malvoyantes.

## RGAA

**Référentiel général d'amélioration de l'accessibilité**.

Référentiel français permettant d'évaluer l'accessibilité des services numériques à partir de critères et de tests.

## Technologie d'assistance

Logiciel ou matériel permettant de faciliter l'utilisation d'un service numérique.

Les lecteurs d'écran font partie des technologies d'assistance.

## `pass`

Statut indiquant qu'aucune anomalie n'a été détectée par le contrôle dans les éléments examinés.

## `fail`

Statut indiquant qu'une ou plusieurs anomalies ont été détectées.

## `needs_review`

Statut indiquant qu'une vérification humaine est nécessaire avant de pouvoir conclure.

## `not_applicable`

Statut indiquant que le contrôle ne s'applique pas au contenu analysé.

## `not_tested`

Statut indiquant que le contrôle n'a pas été exécuté.

## `error`

Statut indiquant qu'une erreur technique a empêché le contrôle d'aboutir.
