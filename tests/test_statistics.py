"""Tests de modules/statistics.py (valeurs calculées à la main dans conftest.py)."""

import pandas as pd

from modules import statistics as stats


def test_student_averages(df_mini):
    moyennes = stats.student_averages(df_mini)
    attendu = pd.DataFrame({
        "Etudiant_ID": ["E01", "E02", "E03"],
        "Moyenne": [15.0, 10.0, 5.0],
        "Admis": [True, True, False],  # 10.0 : le seuil est inclus
    })
    pd.testing.assert_frame_equal(moyennes, attendu, check_dtype=False)
    assert moyennes["Admis"].dtype == bool


def test_student_averages_trie_par_identifiant(df_mini):
    melange = df_mini.sample(frac=1, random_state=0)
    assert stats.student_averages(melange)["Etudiant_ID"].tolist() == ["E01", "E02", "E03"]


def test_student_averages_arrondi(df_mini):
    # E03 : 4.5 / 16 × 20 = 5.625 → arrondi à 2 décimales
    df = df_mini.copy()
    df.loc[(df["Etudiant_ID"] == "E03") & (df["Question_ID"] == "Q01"), "Note"] = 0.5
    moyenne = stats.student_averages(df).set_index("Etudiant_ID").loc["E03", "Moyenne"]
    assert moyenne == round(5.625, 2)


def test_general_stats(df_mini):
    assert stats.general_stats(df_mini) == {
        "nb_etudiants": 3,
        "moyenne_classe": 10.0,
        "mediane": 10.0,
        "min": 5.0,
        "max": 15.0,
        "taux_reussite": 0.6667,
        "taux_echec": 0.3333,
    }
