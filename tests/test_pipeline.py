"""Tests de modules/pipeline.py."""

from pathlib import Path

import pandas as pd
import pytest

from modules.pipeline import run_analysis

# Avec tests/__init__.py (branche de Douaa), tests/ est un paquet ; sans, c'est un simple dossier
try:
    from tests.fake_results import FAKE_RESULTS
except ModuleNotFoundError:
    from fake_results import FAKE_RESULTS

# Chemins calculés ici : les tests marchent avec ou sans tests/__init__.py
DATA = Path(__file__).resolve().parent.parent / "data"
TEST_FILES = DATA / "test_files"

CORRESPONDANCE = DATA / "correspondance_questions.csv"


@pytest.fixture(scope="module")
def resultat_csv() -> dict:
    return run_analysis(DATA / "sample_data.csv")


# ── Contrat avec l'équipe : même format que FAKE_RESULTS

def test_cles_identiques_a_fake_results(resultat_csv):
    assert list(resultat_csv) == list(FAKE_RESULTS)
    assert set(resultat_csv["resume_import"]) == set(FAKE_RESULTS["resume_import"])
    assert set(resultat_csv["stats_generales"]) == set(FAKE_RESULTS["stats_generales"])


def test_colonnes_identiques_a_fake_results(resultat_csv):
    for cle, valeur in FAKE_RESULTS.items():
        if isinstance(valeur, pd.DataFrame):
            assert list(resultat_csv[cle].columns) == list(valeur.columns), cle


def test_format_des_erreurs_identique_a_fake_results():
    resultat = run_analysis(TEST_FILES / "note_superieure_max.csv")
    assert set(resultat["erreurs"][0]) == set(FAKE_RESULTS["erreurs"][0])


# ── Résultats

def test_statut_ok(resultat_csv):
    assert resultat_csv["statut"] == "ok"
    assert resultat_csv["resume_import"] == {"lignes_acceptees": 720, "lignes_rejetees": 0}
    assert resultat_csv["erreurs"] == []


def test_valeurs_de_reference_du_readme(resultat_csv):
    """Valeurs de data/README_dataset.md."""
    assert resultat_csv["stats_generales"] == {
        "nb_etudiants": 40, "moyenne_classe": 11.84, "mediane": 12.02,
        "min": 7.31, "max": 17.16, "taux_reussite": 0.75, "taux_echec": 0.25,
    }
    par_matiere = resultat_csv["par_matiere"]
    assert par_matiere["Matiere"].tolist() == ["Python", "Bases de données", "Mathématiques"]
    assert par_matiere["Moyenne"].tolist() == [10.64, 12.43, 12.49]
    assert par_matiere["Taux_reussite"].tolist() == [0.675, 0.85, 0.85]
    faibles = resultat_csv["questions_faibles"]
    assert faibles["Question_ID"].tolist() == ["Q04", "Q03", "Q17", "Q12", "Q01"]
    assert faibles["Taux_reussite"].tolist() == [0.25, 0.325, 0.6, 0.75, 0.775]


def test_boucles_seule_notion_a_revoir(resultat_csv):
    notions = resultat_csv["notions_a_revoir"]
    assert notions.to_dict("records") == [{
        "Notion": "Boucles", "Matiere": "Python", "Taux_maitrise": 0.2875,
        "Nb_questions": 2, "Difficulte_collective": True,
    }]


@pytest.mark.parametrize("fichier, correspondance", [
    (DATA / "sample_data.xlsx", None),
    (DATA / "sample_data_large.xlsx", CORRESPONDANCE),
])
def test_csv_excel_et_large_donnent_les_memes_resultats(resultat_csv, fichier, correspondance):
    autre = run_analysis(fichier, correspondance)
    assert list(autre) == list(resultat_csv)
    for cle, valeur in resultat_csv.items():
        if isinstance(valeur, pd.DataFrame):
            pd.testing.assert_frame_equal(autre[cle], valeur, obj=cle)
        else:
            assert autre[cle] == valeur, cle


def test_fichier_long_sans_notion_avec_correspondance(tmp_path, resultat_csv):
    chemin = tmp_path / "sans_notion.csv"
    pd.read_csv(DATA / "sample_data.csv").drop(columns="Notion").to_csv(chemin, index=False)
    resultat = run_analysis(chemin, CORRESPONDANCE)
    assert resultat["statut"] == "ok"
    pd.testing.assert_frame_equal(resultat["notions_a_revoir"], resultat_csv["notions_a_revoir"])


def test_lignes_rejetees_comptees():
    resultat = run_analysis(TEST_FILES / "manquants_doublons.csv")
    assert resultat["statut"] == "ok"
    assert resultat["resume_import"] == {"lignes_acceptees": 8, "lignes_rejetees": 4}


# ── Fichiers de professeurs incomplets : acceptés avec avertissements

def test_fichier_large_sans_correspondance_analyse(resultat_csv):
    resultat = run_analysis(TEST_FILES / "large_sans_correspondance.csv")
    assert resultat["statut"] == "ok"
    assert resultat["resume_import"] == {"lignes_acceptees": 60, "lignes_rejetees": 0}  # avertissements non comptés
    avertissements = [e for e in resultat["erreurs"] if e["motif"].startswith("avertissement : ")]
    assert {e["colonne"] for e in avertissements} == {"Note_Max", "Matiere", "Notion"}
    assert all(e["ligne"] is None for e in avertissements)
    assert len(resultat["questions_faibles"]) == 5
    assert resultat["notions_a_revoir"].empty  # aucune notion inventée
    assert list(resultat["notions_a_revoir"].columns) == list(resultat_csv["notions_a_revoir"].columns)


# ── Fichiers rejetés : statut "erreur", aucune exception

def _fichier(tmp_path, nom, texte):
    chemin = tmp_path / nom
    chemin.write_text(texte, encoding="utf-8")
    return chemin


@pytest.mark.parametrize("nom, texte, avec_correspondance, extrait", [
    ("notes.md", "texte", False, "Extension"),
    ("vide.csv", "", False, "vide"),
    ("liste.csv", "Etudiant,Classe\nE1,BTS1\n", False, "Aucune colonne de notes"),
    ("notes.csv", "Etudiant,Q1\nE1,3\n", True, "incomplet"),
])
def test_fichier_rejete(tmp_path, nom, texte, avec_correspondance, extrait):
    correspondance = _fichier(tmp_path, "corresp.csv", "Question,Commentaire\nQ1,x\n") if avec_correspondance else None
    resultat = run_analysis(_fichier(tmp_path, nom, texte), correspondance)
    assert resultat["statut"] == "erreur"
    assert list(resultat) == list(FAKE_RESULTS)
    assert resultat["resume_import"] == {"lignes_acceptees": 0, "lignes_rejetees": 0}
    assert len(resultat["erreurs"]) == 1 and extrait in resultat["erreurs"][0]["motif"]
    assert all(resultat[cle] is None for cle in ["df_propre", "stats_generales", "moyennes_etudiants",
                                                  "par_matiere", "questions_faibles", "notions_a_revoir"])


def test_aucune_ligne_valide(tmp_path):
    chemin = tmp_path / "tout_faux.csv"
    chemin.write_text(
        "Etudiant_ID,Matiere,Question_ID,Notion,Note,Note_Max\nE001,Python,Q01,Boucles,9,4\n", encoding="utf-8"
    )
    resultat = run_analysis(chemin)
    assert resultat["statut"] == "erreur"
    assert resultat["resume_import"] == {"lignes_acceptees": 0, "lignes_rejetees": 1}
    assert resultat["erreurs"][-1]["motif"] == "Aucune ligne valide dans le fichier."
    assert resultat["df_propre"] is None
