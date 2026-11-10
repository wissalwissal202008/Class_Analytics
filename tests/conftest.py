"""Configuration commune des tests.

Contient la fixture df_mini : un petit DataFrame propre dont tous les
résultats se calculent à la main.
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

# Permet « import config » et « from modules import ... » depuis les tests
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

DATA = RACINE / "data"
TEST_FILES = DATA / "test_files"


@pytest.fixture
def df_mini() -> pd.DataFrame:
    """Mini DataFrame propre : 3 étudiants, 2 matières, 4 questions.

    Questions :
        Q01 Python        Boucles    Note_Max 4
        Q02 Python        Variables  Note_Max 2
        Q03 Mathématiques Fractions  Note_Max 5
        Q04 Mathématiques Fractions  Note_Max 5

    Notes (Taux entre parenthèses, R = réussie si Taux >= 0.5) :
        E01 : Q01 1 (0.25)   Q02 2   (1.0 R)  Q03 4 (0.8 R)  Q04 5   (1.0 R)
        E02 : Q01 2 (0.5 R)  Q02 1   (0.5 R)  Q03 2 (0.4)    Q04 3   (0.6 R)
        E03 : Q01 0 (0.0)    Q02 0.5 (0.25)   Q03 1 (0.2)    Q04 2.5 (0.5 R)

    Valeurs attendues (Note_Max total par étudiant = 16) :
        Moyennes : E01 12/16 → 15.0 ; E02 8/16 → 10.0 (admis : seuil inclus) ; E03 4/16 → 5.0
        general_stats : moyenne 10.0, médiane 10.0, min 5.0, max 15.0,
                        taux_reussite 2/3 = 0.6667, taux_echec 0.3333
        by_subject :
            Python (Note_Max 6)  : 3/6 → 10 ; 3/6 → 10 ; 0.5/6 → 1.67
                                   → Moyenne (10 + 10 + 1.67) / 3 = 7.22 ; Taux_reussite 0.6667
            Mathématiques (/10)  : 9 → 18 ; 5 → 10 ; 3.5 → 7
                                   → Moyenne 35 / 3 = 11.67 ; Taux_reussite 0.6667
        Taux de réussite des questions : Q01 0.3333, Q02 0.6667, Q03 0.3333, Q04 1.0
        Taux de maîtrise : Boucles 1/3 = 0.3333 (à revoir, 1 seule question → pas de
                           difficulté collective) ; Variables 0.6667 ; Fractions 4/6 = 0.6667
        question_details Q03 : taux_reussite 0.3333, taux_moyen (0.8 + 0.4 + 0.2) / 3 = 0.4667
    """
    questions = {
        "Q01": ("Python", "Boucles", 4.0),
        "Q02": ("Python", "Variables", 2.0),
        "Q03": ("Mathématiques", "Fractions", 5.0),
        "Q04": ("Mathématiques", "Fractions", 5.0),
    }
    notes = {
        "E01": [1.0, 2.0, 4.0, 5.0],
        "E02": [2.0, 1.0, 2.0, 3.0],
        "E03": [0.0, 0.5, 1.0, 2.5],
    }
    lignes = [
        {
            "Etudiant_ID": etudiant,
            "Matiere": questions[qid][0],
            "Question_ID": qid,
            "Notion": questions[qid][1],
            "Note": note,
            "Note_Max": questions[qid][2],
        }
        for etudiant, liste in notes.items()
        for qid, note in zip(questions, liste)
    ]
    df = pd.DataFrame(lignes)
    df["Taux"] = df["Note"] / df["Note_Max"]
    return df
