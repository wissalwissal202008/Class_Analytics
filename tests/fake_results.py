"""Faux résultats de run_analysis(), construits à la main.

Ce fichier permet à Douaa (agent) et à Aya (interface) de développer
sans attendre les vrais calculs. Le dictionnaire FAKE_RESULTS a
exactement les mêmes clés et les mêmes colonnes que celui renvoyé
par modules.pipeline.run_analysis().

Jeu de données fictif : 4 étudiants, 2 matières, 5 questions, 3 notions.

    Question  Matiere        Notion     Note_Max
    Q01       Python         Boucles    4
    Q02       Python         Boucles    4
    Q03       Python         Variables  2
    Q04       Mathématiques  Fractions  5
    Q05       Mathématiques  Fractions  5

Toutes les valeurs ci-dessous ont été recalculées à partir de df_propre
avec les règles du projet (seuils de config.py) : elles sont cohérentes
entre elles. Boucles est la seule notion à revoir (2 questions, donc
Difficulte_collective = True).

Ce fichier n'importe que pandas.
"""

import pandas as pd

# ── Notes brutes : (Etudiant_ID, Question_ID, Note)
_NOTES = [
    ("E001", "Q01", 1.0), ("E001", "Q02", 3.0), ("E001", "Q03", 2.0), ("E001", "Q04", 4.0), ("E001", "Q05", 5.0),
    ("E002", "Q01", 0.5), ("E002", "Q02", 1.0), ("E002", "Q03", 1.5), ("E002", "Q04", 3.0), ("E002", "Q05", 2.5),
    ("E003", "Q01", 2.0), ("E003", "Q02", 1.0), ("E003", "Q03", 1.0), ("E003", "Q04", 2.0), ("E003", "Q05", 1.0),
    ("E004", "Q01", 1.0), ("E004", "Q02", 0.0), ("E004", "Q03", 2.0), ("E004", "Q04", 5.0), ("E004", "Q05", 4.0),
]

# ── Description des questions : Question_ID -> (Matiere, Notion, Note_Max)
_QUESTIONS = {
    "Q01": ("Python", "Boucles", 4.0),
    "Q02": ("Python", "Boucles", 4.0),
    "Q03": ("Python", "Variables", 2.0),
    "Q04": ("Mathématiques", "Fractions", 5.0),
    "Q05": ("Mathématiques", "Fractions", 5.0),
}

# ── df_propre : 6 colonnes obligatoires + Taux (20 lignes)
_df_propre = pd.DataFrame(
    [
        {
            "Etudiant_ID": etudiant,
            "Matiere": _QUESTIONS[question][0],
            "Question_ID": question,
            "Notion": _QUESTIONS[question][1],
            "Note": note,
            "Note_Max": _QUESTIONS[question][2],
        }
        for etudiant, question, note in _NOTES
    ]
)
_df_propre["Taux"] = _df_propre["Note"] / _df_propre["Note_Max"]

# ── Moyennes des étudiants (/20) = somme des notes / somme des Note_Max × 20
#    Somme des Note_Max d'un étudiant : 4 + 4 + 2 + 5 + 5 = 20
#    E001 : 15/20 × 20 = 15.00   E002 : 8.5/20 × 20 = 8.50
#    E003 :  7/20 × 20 =  7.00   E004 :  12/20 × 20 = 12.00
_moyennes_etudiants = pd.DataFrame(
    {
        "Etudiant_ID": ["E001", "E002", "E003", "E004"],
        "Moyenne": [15.0, 8.5, 7.0, 12.0],
        "Admis": [True, False, False, True],
    }
)

# ── Statistiques générales (sur les 4 moyennes 15 ; 8.5 ; 7 ; 12)
_stats_generales = {
    "nb_etudiants": 4,
    "moyenne_classe": 10.62,   # 42.5 / 4 = 10.625, arrondi à 2 décimales (arrondi pair de pandas)
    "mediane": 10.25,          # (8.5 + 12) / 2
    "min": 7.0,
    "max": 15.0,
    "taux_reussite": 0.5,      # 2 admis sur 4
    "taux_echec": 0.5,
}

# ── Par matière, trié par Moyenne croissante
#    Python (Note_Max 4 + 4 + 2 = 10) :
#      E001 6/10 → 12 ; E002 3/10 → 6 ; E003 4/10 → 8 ; E004 3/10 → 6
#      → Moyenne = 32 / 4 = 8.00 ; admis dans la matière : E001 seul → 0.25
#    Mathématiques (Note_Max 5 + 5 = 10) :
#      E001 9/10 → 18 ; E002 5.5/10 → 11 ; E003 3/10 → 6 ; E004 9/10 → 18
#      → Moyenne = 53 / 4 = 13.25 ; admis : E001, E002, E004 → 0.75
_par_matiere = pd.DataFrame(
    {
        "Matiere": ["Python", "Mathématiques"],
        "Moyenne": [8.0, 13.25],
        "Taux_reussite": [0.25, 0.75],
    }
)

# ── Questions les moins réussies (taux = part des étudiants avec Taux >= 0.5)
_questions_faibles = pd.DataFrame(
    {
        "Question_ID": ["Q01", "Q02", "Q04", "Q05", "Q03"],
        "Matiere": ["Python", "Python", "Mathématiques", "Mathématiques", "Python"],
        "Notion": ["Boucles", "Boucles", "Fractions", "Fractions", "Variables"],
        "Taux_reussite": [0.25, 0.25, 0.75, 0.75, 1.0],
    }
)

# ── Notions à revoir (Taux_maitrise < 0.5)
#    Boucles : 2 réponses réussies sur 8 = 0.25 ; Fractions : 6/8 = 0.75 ; Variables : 4/4 = 1.0
_notions_a_revoir = pd.DataFrame(
    {
        "Notion": ["Boucles"],
        "Matiere": ["Python"],
        "Taux_maitrise": [0.25],
        "Nb_questions": [2],
        "Difficulte_collective": [True],
    }
)

# ── Dictionnaire final, au format exact de run_analysis()
FAKE_RESULTS = {
    "statut": "ok",
    "resume_import": {"lignes_acceptees": 20, "lignes_rejetees": 1},
    "erreurs": [
        {"ligne": 22, "colonne": "Note", "motif": "Note supérieure à Note_Max (6.0 > 5.0)"},
    ],
    "df_propre": _df_propre,  # jamais envoyé au LLM
    "stats_generales": _stats_generales,
    "moyennes_etudiants": _moyennes_etudiants,
    "par_matiere": _par_matiere,
    "questions_faibles": _questions_faibles,
    "notions_a_revoir": _notions_a_revoir,
}
