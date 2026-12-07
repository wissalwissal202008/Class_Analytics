# Hypothèses du bloc Données & Analyse – à valider par l'équipe

Auteur : Wissal · Branche : `feature/data-analysis` · Modules concernés : `modules/`

Ces choix ne sont pas fixés par le cahier des charges. Ils sont déjà appliqués
dans le code et couverts par les tests. Pour chaque point, indiquez si vous le
validez ; s'il faut le changer, la modification est localisée dans le module cité.

| # | Hypothèse | Exemple | Module | Validé ? |
|---|---|---|---|---|
| 1 | La moyenne de chaque étudiant (générale et par matière) est arrondie à 2 décimales **avant** de décider « admis » et de calculer les moyennes de la classe et des matières. | 9,996 → 10,00 → admis | `statistics.py`, `performance_analysis.py` (`by_subject`) | ☐ |
| 2 | Le seuil des notions à revoir s'applique au taux **exact** ; l'arrondi à 4 décimales ne sert qu'à l'affichage. | 0,49996 reste « à revoir » | `performance_analysis.py` (`notions_to_review`) | ☐ |
| 3 | En cas d'égalité, les questions sont classées par `Question_ID`. Pour une incohérence, la description de référence d'une question est la plus fréquente ; en cas d'égalité, celle qui apparaît en premier dans le fichier. | Q01 et Q03 à 0,3333 → Q01 puis Q03 | `performance_analysis.py`, `data_cleaning.py` | ☐ |
| 4 | Une ligne qui a plusieurs défauts ne produit qu'**une** erreur : la première rencontrée (ordre : manquant, type, valeurs, doublon, incohérence). Ainsi `lignes_rejetees` = nombre d'erreurs. | | `data_cleaning.py` | ☐ |
| 5 | Fichier entièrement rejeté : `resume_import = {"lignes_acceptees": 0, "lignes_rejetees": 0}` et `erreurs` contient un seul élément (`ligne` et `colonne` à `None`). Si aucune ligne n'est valide, le message « Aucune ligne valide dans le fichier. » est ajouté à la fin des erreurs. | | `pipeline.py` | ☐ |
| 6 | Les lignes entièrement vides du fichier sont ignorées sans être signalées. La numérotation des lignes reste celle du fichier. | | `import_data.py` | ☐ |
| 7 | `load_file` range le numéro de ligne du fichier dans l'index du DataFrame (nommé `Ligne`) et le format dans `df.attrs`. Si `clean_data` reçoit un DataFrame construit à la main, ses lignes sont numérotées à partir de 2. | | `import_data.py`, `data_cleaning.py` | ☐ |
| 8 | Les motifs d'erreur sont des phrases en français, prêtes à afficher telles quelles dans l'interface. | voir liste ci-dessous | `data_cleaning.py` | ☐ |
| 9 | Le professeur importe son fichier tel qu'il est : les colonnes sont reconnues d'après leur nom (accents et majuscules ignorés) et leur contenu, les colonnes inutiles (Nom, Total, Moyenne…) sont ignorées. Sans nom d'identifiant reconnu, la première colonne est l'identifiant. | « N° anonymat », « Ex1 (/4) » | `import_data.py` | ☐ |
| 10 | Barème absent de tous les fichiers : estimé d'après la meilleure note obtenue, arrondie à l'entier supérieur, avec un avertissement. | meilleure note 3,5 → barème 4 | `import_data.py` | ☐ |
| 11 | Matière ou notion absente de tous les fichiers : valeur « Non renseignée », avec un avertissement ; une notion « Non renseignée » n'est jamais signalée « à revoir ». | | `import_data.py`, `performance_analysis.py` | ☐ |
| 12 | Les avertissements sont placés au début de `erreurs` (`ligne` = `None`) et ne sont pas comptés dans `lignes_rejetees`. | | `pipeline.py` | ☐ |

**Écart avec le CDC (section 4.3 et critères 8.2)** : un fichier large sans correspondance
et une correspondance sans ses 4 colonnes ne sont plus rejetés ; ils sont analysés avec
des avertissements (décision de Wissal : le professeur ne doit pas adapter son fichier).

## Motifs d'erreur produits (hypothèse 8)

| Cas | Motif | `colonne` |
|---|---|---|
| Valeur manquante | `valeur manquante dans la colonne Note` | colonne vide |
| Question absente de la correspondance | `question absente du fichier de correspondance` | colonne complétée |
| Type invalide | `type invalide : Note n'est pas un nombre (« abc »)` | `Note` ou `Note_Max` |
| Note_Max ≤ 0 | `Note_Max inférieure ou égale à 0 (0.0)` | `Note_Max` |
| Note négative | `note négative (-1.0)` | `Note` |
| Note > Note_Max | `Note supérieure à Note_Max (6.0 > 5.0)` | `Note` |
| Doublon exact | `doublon : ligne identique à la ligne 5` | `None` |
| Même étudiant et même question | `doublon : même étudiant et même question avec une note différente (déjà présent ligne 10)` | `Note` |
| Incohérence | `incohérence : la question Q01 est décrite ailleurs comme Python / Boucles / Note_Max 4.0` | `Question_ID` |
| Fichier rejeté | message de la `ValueError` (ex. `Aucune colonne de notes n'a été trouvée dans le fichier.`) | `None` |
| Information estimée (barème, matière, notion) | `avertissement : barème non indiqué, estimé d'après la meilleure note obtenue (Q1 → 4, …)` | `Note_Max`, `Matiere` ou `Notion` ; `ligne` = `None` |

Pour un fichier au format large, `ligne` est la ligne de l'étudiant et `colonne`
contient le `Question_ID` concerné, quel que soit le motif.
