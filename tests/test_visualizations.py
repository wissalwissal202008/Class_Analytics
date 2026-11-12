"""Tests des graphiques (modules/visualizations.py)."""

import pandas as pd
import plotly.graph_objects as go
import pytest

import config
from modules import visualizations as viz


@pytest.fixture
def questions():
    return pd.DataFrame(
        {
            "Question_ID": ["Q01", "Q02", "Q03"],
            "Notion": ["Variables", "Boucles", "Fonctions"],
            "Matiere": ["Python"] * 3,
            "Taux_reussite": [0.8, 0.3, 0.55],
        }
    )


@pytest.fixture
def notions():
    return pd.DataFrame(
        {
            "Notion": ["Variables", "Boucles", "Jointures"],
            "Taux_maitrise": [0.8, 0.3, 0.45],
            "Nb_questions": [2, 3, 1],
        }
    )


def test_toutes_les_fonctions_renvoient_une_figure(questions, notions):
    moyennes = pd.DataFrame({"Etudiant_ID": ["E001", "E002"], "Moyenne": [8.5, 14.0]})
    matieres = pd.DataFrame(
        {"Matiere": ["Python", "Maths"], "Moyenne": [11.2, 9.8], "Taux_reussite": [0.6, 0.45]}
    )
    for fig in (
        viz.plot_distribution_moyennes(moyennes),
        viz.plot_moyenne_par_matiere(matieres),
        viz.plot_taux_reussite_questions(questions),
        viz.plot_maitrise_notions(notions),
    ):
        assert isinstance(fig, go.Figure)
        assert len(fig.data) >= 1


def test_questions_triees_par_taux_croissant(questions):
    fig = viz.plot_taux_reussite_questions(questions)
    assert list(fig.data[0].x) == ["Q02", "Q03", "Q01"]
    assert list(fig.data[0].y) == [0.3, 0.55, 0.8]


def test_questions_homonymes_distinguees_par_matiere():
    df = pd.DataFrame(
        {
            "Question_ID": ["Q01", "Q01"],
            "Matiere": ["Python", "Maths"],
            "Taux_reussite": [0.4, 0.6],
        }
    )
    fig = viz.plot_taux_reussite_questions(df)
    assert list(fig.data[0].x) == ["Q01 · Python", "Q01 · Maths"]


def test_notions_sous_le_seuil_marquees_a_revoir(notions):
    fig = viz.plot_maitrise_notions(notions, seuil=0.5)
    traces = {t.name: list(t.y) for t in fig.data}
    assert sorted(traces["À revoir"]) == ["Boucles", "Jointures"]
    assert traces["Maîtrisée"] == ["Variables"]


def test_notions_homonymes_distinguees_par_matiere():
    df = pd.DataFrame(
        {
            "Notion": ["Boucles", "Boucles"],
            "Matiere": ["Python", "Algorithmique"],
            "Taux_maitrise": [0.3, 0.4],
            "Nb_questions": [2, 1],
            "Difficulte_collective": [True, False],
        }
    )
    fig = viz.plot_maitrise_notions(df, titre="Notions sous le seuil de maîtrise")
    assert sorted(fig.data[0].y) == ["Boucles (Algorithmique)", "Boucles (Python)"]
    assert fig.layout.title.text == "Notions sous le seuil de maîtrise"


def test_notions_ligne_du_seuil_et_plus_faible_en_haut(notions):
    fig = viz.plot_maitrise_notions(notions)
    lignes = [s for s in fig.layout.shapes if s.type == "line"]
    assert lignes and lignes[0].x0 == config.SEUIL_MAITRISE
    # Plotly empile les catégories de bas en haut : la plus faible est la dernière.
    assert list(fig.layout.yaxis.categoryarray)[-1] == "Boucles"


def test_taux_en_pourcentage_ramenes_en_proportion(notions):
    en_pourcent = notions.assign(Taux_maitrise=notions["Taux_maitrise"] * 100)
    fig = viz.plot_maitrise_notions(en_pourcent, seuil=50)
    valeurs = sorted(v for t in fig.data for v in t.x)
    assert valeurs == pytest.approx([0.3, 0.45, 0.8])


def test_histogramme_ligne_admis():
    fig = viz.plot_distribution_moyennes(pd.DataFrame({"Moyenne": [5.0, 12.0, 15.5]}))
    assert fig.layout.shapes[0].x0 == config.SEUIL_ADMIS


@pytest.mark.parametrize(
    "fonction",
    [
        viz.plot_distribution_moyennes,
        viz.plot_moyenne_par_matiere,
        viz.plot_taux_reussite_questions,
        viz.plot_maitrise_notions,
    ],
)
def test_dataframe_vide_ou_absent(fonction):
    assert isinstance(fonction(pd.DataFrame()), go.Figure)
    assert isinstance(fonction(None), go.Figure)


def test_colonne_manquante_message_clair():
    with pytest.raises(ValueError, match="Taux_maitrise"):
        viz.plot_maitrise_notions(pd.DataFrame({"Notion": ["Boucles"]}))
