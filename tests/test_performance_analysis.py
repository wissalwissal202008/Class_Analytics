"""Tests de modules/performance_analysis.py (valeurs calculées à la main dans conftest.py)."""

from pathlib import Path

import pandas as pd
import pytest

from modules import performance_analysis as perf
from modules.data_cleaning import clean_data
from modules.import_data import load_file

# Chemins calculés ici : les tests marchent avec ou sans tests/__init__.py
DATA = Path(__file__).resolve().parent.parent / "data"
TEST_FILES = DATA / "test_files"


def test_by_subject(df_mini):
    attendu = pd.DataFrame({
        "Matiere": ["Python", "Mathématiques"],
        "Moyenne": [7.22, 11.67],
        "Taux_reussite": [0.6667, 0.6667],
    })
    pd.testing.assert_frame_equal(perf.by_subject(df_mini), attendu, check_dtype=False)


def test_weakest_questions(df_mini):
    attendu = pd.DataFrame({
        "Question_ID": ["Q01", "Q03", "Q02", "Q04"],  # égalité Q01/Q03 : ordre des identifiants
        "Matiere": ["Python", "Mathématiques", "Python", "Mathématiques"],
        "Notion": ["Boucles", "Fractions", "Variables", "Fractions"],
        "Taux_reussite": [0.3333, 0.3333, 0.6667, 1.0],
    })
    pd.testing.assert_frame_equal(perf.weakest_questions(df_mini), attendu, check_dtype=False)


def test_weakest_questions_limite_n(df_mini):
    assert perf.weakest_questions(df_mini, n=2)["Question_ID"].tolist() == ["Q01", "Q03"]


def test_notions_to_review(df_mini):
    attendu = pd.DataFrame({
        "Notion": ["Boucles"],
        "Matiere": ["Python"],
        "Taux_maitrise": [0.3333],
        "Nb_questions": [1],
        "Difficulte_collective": [False],  # une seule question
    })
    pd.testing.assert_frame_equal(perf.notions_to_review(df_mini), attendu, check_dtype=False)


def test_notions_to_review_vide(df_mini):
    df = df_mini.assign(Note=df_mini["Note_Max"], Taux=1.0)
    resultat = perf.notions_to_review(df)
    assert resultat.empty
    assert list(resultat.columns) == perf.COLONNES_NOTIONS


def test_notion_identifiee_par_matiere_et_notion(df_mini):
    # Même nom de notion dans deux matières : deux notions distinctes
    df = df_mini.copy()
    df.loc[df["Question_ID"] == "Q03", "Notion"] = "Boucles"
    resultat = perf.notions_to_review(df)
    assert set(zip(resultat["Matiere"], resultat["Notion"])) == {("Python", "Boucles"), ("Mathématiques", "Boucles")}


def test_question_details(df_mini):
    assert perf.question_details(df_mini, "Q03") == {
        "question_id": "Q03",
        "matiere": "Mathématiques",
        "notion": "Fractions",
        "note_max": 5.0,
        "taux_reussite": 0.3333,
        "taux_moyen": 0.4667,
        "nb_reponses": 3,
    }


def test_question_details_inconnue(df_mini):
    with pytest.raises(ValueError, match="Q99"):
        perf.question_details(df_mini, "Q99")


def test_boucles_seule_notion_a_revoir_sur_sample_data():
    propre, _ = clean_data(load_file(DATA / "sample_data.csv"))
    resultat = perf.notions_to_review(propre)
    assert resultat[["Notion", "Matiere"]].values.tolist() == [["Boucles", "Python"]]
    assert resultat["Difficulte_collective"].tolist() == [True]
    assert 0.20 <= resultat["Taux_maitrise"].iloc[0] <= 0.35


def test_notion_non_renseignee_jamais_a_revoir(df_mini):
    # Sans notions dans le fichier, aucune notion n'est inventée
    df = df_mini.assign(Notion=perf.VALEUR_NON_RENSEIGNEE)
    assert perf.notions_to_review(df).empty
