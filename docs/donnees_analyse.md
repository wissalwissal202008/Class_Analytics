# Bloc Données & Analyse – contenu pour le README

Responsable : Wissal · Branche : `feature/data-analysis` · Couches 1, 2 et 4 du CDC

Ce document fournit à Aya les sections du README qui concernent l'import, la
validation, les calculs et le pipeline. Chaque section peut être copiée telle quelle.

---

## Installation (partie Données & Analyse)

Python 3.11 ou plus récent. Depuis la racine du projet :

```bash
pip install -r requirements.txt
python data/generate_dataset.py   # régénère les données de démonstration (facultatif)
python -m pytest                  # lance les tests
```

Bibliothèques utilisées par ce bloc : `pandas`, `numpy`, `openpyxl` (lecture des
fichiers Excel) et `pytest`. Ce bloc n'utilise ni Streamlit ni LLM.

---

## Fichiers acceptés

Le professeur importe **son fichier tel qu'il est**, en **.csv** ou **.xlsx** : aucun
format ni nom de colonne n'est imposé. Le programme reconnaît automatiquement
l'organisation du tableau.

| Ce qui est reconnu | Exemples |
|---|---|
| Séparateur et encodage d'un CSV | `,` `;` ou tabulation ; UTF-8 ou Latin-1 ; virgule décimale `2,5` |
| Ligne d'en-tête | même avec un titre ou des lignes vides au-dessus du tableau |
| Rôle des colonnes, d'après leur nom (accents et majuscules ignorés) | `Élève`, `N° anonymat`, `Identifiant` → étudiant ; `Matière`, `Module` → matière ; `Question`, `Exercice` → question ; `Compétence`, `Chapitre` → notion ; `Note obtenue`, `Points` → note ; `Barème`, `Note max` → barème |
| Colonnes inutiles, ignorées | `Nom`, `Prénom`, `Classe`, `Total`, `Moyenne`, `Rang`, `Appréciation`… |
| Forme du tableau | une ligne par réponse (format long) ou une ligne par étudiant et une colonne par question (format large) |
| Questions d'un tableau large | toute colonne qui contient surtout des nombres (`Q1`, `Ex 3`, `Exercice 2`…) |
| Barème dans un tableau large | dans l'en-tête (`Q1 (/4)`, `Ex2 sur 5`, `Ex3 - 2 pts`) ou dans une ligne « Barème » |
| Notion ou matière dans un tableau large | ligne « Notion » ou « Matière » sous l'en-tête |
| Notes particulières | `3/4` (note et barème), `abs` ou `-` (absence = case vide) |

Si aucune colonne ne porte un nom d'identifiant, la première colonne est prise
comme identifiant de l'étudiant.

**Fichier de correspondance** (facultatif) : une ligne par question, avec une
colonne de questions et au moins une colonne parmi matière, notion et barème
(noms reconnus de la même façon). Il complète les informations absentes du fichier
de notes ; le fichier de notes reste prioritaire.

### Ce qui ne se devine pas

| Information absente de tous les fichiers | Ce que fait le programme |
|---|---|
| Barème d'une question | estimé d'après la meilleure note obtenue, arrondie à l'entier supérieur |
| Matière | toutes les questions sont regroupées dans la matière « Non renseignée » |
| Notion | notion « Non renseignée » : l'analyse par question fonctionne, mais aucune notion à revoir n'est signalée (aucune notion n'est inventée) |

Chaque cas produit un **avertissement** dans `erreurs` (`ligne` = `None`, motif
commençant par « avertissement : ») qui explique comment obtenir un calcul complet.

### Ce qui est rejeté

| Rejet | Cas |
|---|---|
| Fichier entier | extension non acceptée ; fichier vide ou illisible ; aucune colonne de notes ; correspondance sans matière, notion ni barème |
| Ligne seule | valeur manquante ou absence ; note non numérique ; note négative ; Note_Max ≤ 0 ; Note > Note_Max ; doublon ; incohérence (même question avec une autre matière, notion ou Note_Max) ; question absente de la correspondance |

Chaque ligne rejetée produit un message avec le numéro de ligne tel que le
professeur le voit dans son fichier (en-tête = ligne 1), la colonne et le motif, par
exemple : `ligne 4, colonne Note : Note supérieure à Note_Max (6.0 > 5.0)`.

---

## Utilisation : `run_analysis()`

Un seul appel enchaîne l'import, le nettoyage, les statistiques et l'analyse :

```python
from modules.pipeline import run_analysis

resultats = run_analysis("data/sample_data.csv")

# Avec un fichier de correspondance (matière, notion, barème de chaque question)
resultats = run_analysis("data/sample_data_large.xlsx", "data/correspondance_questions.csv")
```

Les deux paramètres acceptent un chemin (texte ou `Path`) ou un fichier téléversé
avec `st.file_uploader` (objet `UploadedFile` de Streamlit).

`run_analysis()` ne lève jamais d'exception pour un fichier invalide : il renvoie
`"statut": "erreur"`, le message dans `erreurs`, et `None` pour les résultats.

### Dictionnaire renvoyé

| Clé | Type | Contenu |
|---|---|---|
| `statut` | str | `"ok"` ou `"erreur"` |
| `resume_import` | dict | `lignes_acceptees`, `lignes_rejetees` (les avertissements ne sont pas comptés) |
| `erreurs` | list[dict] | d'abord les avertissements de l'import (`ligne` = `None`), puis une erreur par ligne rejetée : `ligne`, `colonne`, `motif` |
| `df_propre` | DataFrame | données validées + colonne `Taux` – **jamais envoyé au LLM** |
| `stats_generales` | dict | `nb_etudiants`, `moyenne_classe`, `mediane`, `min`, `max`, `taux_reussite`, `taux_echec` |
| `moyennes_etudiants` | DataFrame | `Etudiant_ID`, `Moyenne`, `Admis` |
| `par_matiere` | DataFrame | `Matiere`, `Moyenne`, `Taux_reussite` (Moyenne croissante) |
| `questions_faibles` | DataFrame | `Question_ID`, `Matiere`, `Notion`, `Taux_reussite` (5 questions les moins réussies) |
| `notions_a_revoir` | DataFrame | `Notion`, `Matiere`, `Taux_maitrise`, `Nb_questions`, `Difficulte_collective` |

Les taux sont des fractions entre 0 et 1 (4 décimales) : l'interface les affiche en
pourcentage. Les moyennes sont sur 20 (2 décimales).

Un exemple complet de ce dictionnaire, construit à la main, se trouve dans
`tests/fake_results.py` (`FAKE_RESULTS`).

---

## Fonctions appelées par l'agent

Ces fonctions prennent toutes `resultats["df_propre"]` en entrée et renvoient des
données agrégées, sans aucune donnée individuelle d'étudiant (sauf
`student_averages`, qui n'est pas un outil de l'agent).

| Outil de l'agent | Fonction | Renvoie |
|---|---|---|
| `stats_generales` | `statistics.general_stats(df)` | dict des indicateurs de la classe |
| `analyse_matieres` | `performance_analysis.by_subject(df)` | DataFrame par matière |
| `questions_faibles` | `performance_analysis.weakest_questions(df, n=5)` | les n questions les moins réussies |
| `notions_a_revoir` | `performance_analysis.notions_to_review(df)` | les notions sous le seuil (vide si aucune) |
| `detail_question` | `performance_analysis.question_details(df, question_id)` | dict : `question_id`, `matiere`, `notion`, `note_max`, `taux_reussite`, `taux_moyen`, `nb_reponses` ; `ValueError` si la question n'existe pas |

Le module `statistics.py` porte le même nom qu'un module standard de Python. Il faut
toujours l'importer ainsi :

```python
from modules import statistics
from modules import performance_analysis
```

---

## Règles de calcul

Les seuils sont définis dans `config.py` et ne sont jamais redéfinis dans le code.

| Indicateur | Règle | Seuil (`config.py`) |
|---|---|---|
| Taux d'une réponse | Note / Note_Max | – |
| Réponse réussie | Taux ≥ 0,5 | `SEUIL_REUSSITE` |
| Moyenne d'un étudiant | somme des Note / somme des Note_Max × 20 | – |
| Étudiant admis | Moyenne ≥ 10 | `SEUIL_ADMIS` |
| Taux de réussite d'une question | part des étudiants ayant réussi la question | – |
| Taux de maîtrise d'une notion | part des réponses réussies sur les questions de la notion | – |
| Notion à revoir | Taux de maîtrise < 0,5 | `SEUIL_MAITRISE` |
| Difficulté collective | notion à revoir évaluée par au moins 2 questions | `MIN_QUESTIONS_DIFFICULTE` |
| Moyenne d'une matière | moyenne des moyennes des étudiants sur cette matière | – |

Une notion est identifiée par le couple (Matière, Notion) : « Boucles » en Python et
« Boucles » dans une autre matière sont deux notions différentes.

---

## Intégration à une plateforme

Les couches Données, Analyse et Pipeline ne dépendent pas de Streamlit. La
plateforme du professeur peut les utiliser sans `app.py` :

```python
from modules.pipeline import run_analysis

resultats = run_analysis(chemin_du_fichier, chemin_de_la_correspondance)
if resultats["statut"] == "ok":
    notions = resultats["notions_a_revoir"]      # DataFrame
    stats = resultats["stats_generales"]         # dict
else:
    print(resultats["erreurs"][0]["motif"])
```

Pour envoyer un résultat à un autre service ou à un LLM, convertir les DataFrames
avec `df.to_dict("records")`. Ne jamais transmettre `df_propre`.

Les fichiers sont seulement lus : aucune note n'est enregistrée ni envoyée ailleurs
par ce bloc.

---

## Jeu de démonstration

Les fichiers de `data/` sont fictifs et générés par `data/generate_dataset.py`
(graine fixe, résultat toujours identique) : 40 étudiants, 3 matières (Python,
Mathématiques, Bases de données), 18 questions, 720 réponses.

| Fichier | Contenu |
|---|---|
| `sample_data.csv` / `sample_data.xlsx` | format long |
| `sample_data_large.xlsx` | mêmes notes au format large |
| `correspondance_questions.csv` | Q01 à Q18 avec matière, notion et barème |
| `README_dataset.md` | valeurs attendues, pour vérifier les calculs à la main |
| `test_files/` | 6 fichiers volontairement invalides, pour tester les rejets |

Valeurs attendues : moyenne de la classe 11,84/20, taux de réussite 75 %, et une
seule notion à revoir, **Boucles (Python)**, avec un taux de maîtrise de 28,75 %
sur 2 questions (difficulté collective).

---

## Tests

`python -m pytest` depuis la racine : 69 tests pour ce bloc. Ils vérifient
notamment :

- chaque fichier de `data/test_files/` donne le résultat attendu ;
- le CSV, l'Excel long et l'Excel large donnent exactement les mêmes résultats ;
- Boucles est la seule notion à revoir sur le jeu de démonstration ;
- les valeurs calculées correspondent à `README_dataset.md` ;
- `run_analysis()` a les mêmes clés et colonnes que `FAKE_RESULTS`.

---

## Décisions techniques

Les choix que le cahier des charges ne fixait pas sont détaillés, avec un exemple
pour chacun, dans [`docs/hypotheses_donnees_analyse.md`](hypotheses_donnees_analyse.md).
En résumé :

- les moyennes des étudiants sont arrondies à 2 décimales avant de décider « admis » ;
- le seuil des notions s'applique au taux exact, avant l'arrondi d'affichage ;
- une ligne qui a plusieurs défauts ne produit qu'un seul message d'erreur ;
- les lignes entièrement vides du fichier sont ignorées ;
- les messages d'erreur sont en français et prêts à afficher.
