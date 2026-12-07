# Jeu de données de démonstration

Généré par `python data/generate_dataset.py` (graine `np.random.seed(42)`).
Données fictives : aucune donnée personnelle réelle.

## Fichiers

| Fichier | Contenu |
|---|---|
| `sample_data.csv` | format long, séparateur `,`, UTF-8, 720 lignes de données |
| `sample_data.xlsx` | même contenu au format Excel |
| `sample_data_large.xlsx` | format large : 40 lignes, `Etudiant_ID` + 18 colonnes Q01 à Q18 |
| `correspondance_questions.csv` | Question_ID, Matiere, Notion, Note_Max |

## Valeurs générales

- Nombre de lignes (format long) : **720**
- Nombre d'étudiants : **40**
- Nombre de questions : **18**
- Moyenne de la classe : **11.84 / 20**
- Médiane : **12.02**
- Minimum : **7.31** ; maximum : **17.16**
- Taux de réussite (moyenne ≥ 10) : **0.75**

## Par matière

| Matière | Moyenne /20 | Taux de réussite |
|---|---|---|
| Python | 10.64 | 0.675 |
| Bases de données | 12.43 | 0.85 |
| Mathématiques | 12.49 | 0.85 |

## Taux de maîtrise par notion (seuil : 0.5)

| Matière | Notion | Taux de maîtrise | Nb questions | À revoir |
|---|---|---|---|---|
| Python | Variables | 0.8375 | 2 | non |
| Python | Boucles | 0.2875 | 2 | **oui** |
| Python | Fonctions | 0.8625 | 2 | non |
| Mathématiques | Fractions | 0.9125 | 2 | non |
| Mathématiques | Équations | 0.9 | 2 | non |
| Mathématiques | Probabilités | 0.7875 | 2 | non |
| Bases de données | Modélisation | 0.85 | 2 | non |
| Bases de données | Requêtes SQL | 0.95 | 2 | non |
| Bases de données | Jointures | 0.6875 | 2 | non |

## Notion attendue « à revoir »

- **Boucles** (Python) : taux de maîtrise 0.2875, 2 questions → difficulté collective.

## Les 5 questions les moins réussies

| Question | Matière | Notion | Taux de réussite |
|---|---|---|---|
| Q04 | Python | Boucles | 0.25 |
| Q03 | Python | Boucles | 0.325 |
| Q17 | Bases de données | Jointures | 0.6 |
| Q12 | Mathématiques | Probabilités | 0.75 |
| Q01 | Python | Variables | 0.775 |
