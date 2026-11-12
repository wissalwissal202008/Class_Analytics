"""Tests de modules/data_cleaning.py."""

from pathlib import Path

import pandas as pd
import pytest

from modules import data_cleaning
from modules.data_cleaning import clean_data
from modules.import_data import load_file

# Chemins calculés ici : les tests marchent avec ou sans tests/__init__.py
DATA = Path(__file__).resolve().parent.parent / "data"
TEST_FILES = DATA / "test_files"

CORRESPONDANCE = DATA / "correspondance_questions.csv"
COLONNES_PROPRES = ["Etudiant_ID", "Matiere", "Question_ID", "Notion", "Note", "Note_Max", "Taux"]


def _ligne(etudiant="E001", question="Q01", note="3", note_max="4", matiere="Python", notion="Boucles"):
    """Une réponse au format long, en texte comme après l'import."""
    return {"Etudiant_ID": etudiant, "Matiere": matiere, "Question_ID": question,
            "Notion": notion, "Note": note, "Note_Max": note_max}


def _motifs(erreurs):
    return {e["ligne"]: e["motif"] for e in erreurs}


# ── Fichiers de data/test_files

def test_colonne_note_max_absente_bareme_estime():
    # Pas de Note_Max ni de correspondance : barème = meilleure note, arrondie au-dessus
    propre, erreurs = clean_data(load_file(TEST_FILES / "colonne_manquante.csv"))
    assert erreurs == [] and len(propre) == 10
    assert propre.groupby("Question_ID")["Note_Max"].first().to_dict() == {"Q01": 4.0, "Q02": 3.0}


def test_colonne_note_absente_rejette_le_fichier():
    df = pd.DataFrame({"Etudiant_ID": ["E1"], "Question_ID": ["Q1"], "Matiere": ["Python"], "Notion": ["Boucles"]})
    with pytest.raises(ValueError, match="Note"):
        clean_data(df)


def test_note_superieure_max():
    propre, erreurs = clean_data(load_file(TEST_FILES / "note_superieure_max.csv"))
    assert len(propre) == 9
    assert _motifs(erreurs) == {
        4: "Note supérieure à Note_Max (6.0 > 5.0)",
        8: "Note supérieure à Note_Max (4.5 > 4.0)",
        12: "note négative (-1.0)",
    }
    assert all(e["colonne"] == "Note" for e in erreurs)


def test_manquants_doublons():
    propre, erreurs = clean_data(load_file(TEST_FILES / "manquants_doublons.csv"))
    motifs = _motifs(erreurs)
    assert sorted(motifs) == [4, 7, 9, 12]
    assert motifs[4] == "valeur manquante dans la colonne Note"
    assert motifs[9] == "valeur manquante dans la colonne Matiere"
    assert motifs[7] == "doublon : ligne identique à la ligne 5"
    assert motifs[12].startswith("doublon : même étudiant et même question")
    assert len(propre) == 8
    # « 2,5 » est acceptée et convertie
    note = propre.loc[(propre["Etudiant_ID"] == "E001") & (propre["Question_ID"] == "Q02"), "Note"]
    assert note.tolist() == [2.5]


def test_separateur_point_virgule_accepte():
    propre, erreurs = clean_data(load_file(TEST_FILES / "separateur_point_virgule.csv"))
    assert erreurs == []
    assert len(propre) == 10
    assert propre["Note"].iloc[0] == 2.5


def test_large_avec_correspondance_accepte():
    propre, erreurs = clean_data(load_file(TEST_FILES / "large_sans_correspondance.csv", CORRESPONDANCE))
    assert erreurs == []
    assert len(propre) == 60


# ── Format de sortie

def test_df_propre_colonnes_et_taux():
    propre, _ = clean_data(load_file(DATA / "sample_data.csv"))
    assert list(propre.columns) == COLONNES_PROPRES
    assert list(propre.index) == list(range(len(propre)))
    assert (propre["Taux"] == propre["Note"] / propre["Note_Max"]).all()
    assert propre["Note"].dtype == float and propre["Note_Max"].dtype == float


def test_dataframe_sans_numero_de_ligne():
    df = pd.DataFrame([_ligne(), _ligne(etudiant="E002", note="9")])
    propre, erreurs = clean_data(df)
    assert len(propre) == 1
    assert erreurs[0]["ligne"] == 3  # 2e ligne de données = ligne 3 du fichier


# ── Fonctions internes

def test_check_columns_supprime_les_colonnes_en_trop():
    df = pd.DataFrame([{**_ligne(), "Commentaire": "x"}])
    assert list(data_cleaning._check_columns(df).columns) == data_cleaning.config.COLONNES_REQUISES


def test_check_columns_liste_les_manquantes():
    with pytest.raises(ValueError, match="Notion, Note_Max"):
        data_cleaning._check_columns(pd.DataFrame(columns=["Etudiant_ID", "Matiere", "Question_ID", "Note"]))


def test_handle_missing_espaces_seuls():
    df = pd.DataFrame([_ligne(notion="   ")], index=pd.Index([2], name="Ligne"))
    reste, erreurs = data_cleaning._handle_missing(df, [], large=False)
    assert reste.empty
    assert erreurs == [{"ligne": 2, "colonne": "Notion", "motif": "valeur manquante dans la colonne Notion"}]


def test_question_absente_de_la_correspondance(tmp_path):
    chemin = tmp_path / "notes.csv"
    chemin.write_text("Etudiant_ID,Question_ID,Note\nE001,Q01,3\nE001,Q99,2\n", encoding="utf-8")
    propre, erreurs = clean_data(load_file(chemin, CORRESPONDANCE))
    assert len(propre) == 1
    assert erreurs == [{"ligne": 3, "colonne": "Matiere", "motif": "question absente du fichier de correspondance"}]


def test_format_large_ligne_etudiant_et_question(tmp_path):
    chemin = tmp_path / "large.csv"
    chemin.write_text("Etudiant_ID,Q01,Q02\nE001,3,\nE002,9,1\n", encoding="utf-8")
    _, erreurs = clean_data(load_file(chemin, CORRESPONDANCE))
    assert erreurs == [
        {"ligne": 2, "colonne": "Q02", "motif": "valeur manquante dans la colonne Note"},
        {"ligne": 3, "colonne": "Q01", "motif": "Note supérieure à Note_Max (9.0 > 4.0)"},
    ]


def test_check_types():
    df = pd.DataFrame([_ligne(note="2,5", etudiant=" E001 "), _ligne(etudiant="E002", note="abc")],
                      index=pd.Index([2, 3], name="Ligne"))
    reste, erreurs = data_cleaning._check_types(df, large=False)
    assert reste["Note"].tolist() == [2.5]
    assert reste["Etudiant_ID"].tolist() == ["E001"]
    assert erreurs == [{"ligne": 3, "colonne": "Note", "motif": "type invalide : Note n'est pas un nombre (« abc »)"}]


def test_check_values_note_max_nulle():
    df = pd.DataFrame([_ligne(note=0.0, note_max=0.0)], index=pd.Index([2], name="Ligne"))
    _, erreurs = data_cleaning._check_values(df, large=False)
    assert erreurs[0]["motif"] == "Note_Max inférieure ou égale à 0 (0.0)"
    assert erreurs[0]["colonne"] == "Note_Max"


def test_check_values_note_egale_au_max_acceptee():
    df = pd.DataFrame([_ligne(note=4.0, note_max=4.0), _ligne(note=0.0, note_max=4.0)],
                      index=pd.Index([2, 3], name="Ligne"))
    reste, erreurs = data_cleaning._check_values(df, large=False)
    assert len(reste) == 2 and erreurs == []


def test_remove_duplicates_exact_compare_les_nombres():
    # « 2 » et « 2.0 » donnent la même note après conversion : doublon exact
    df = pd.DataFrame([_ligne(note="2"), _ligne(note="2.0")], index=pd.Index([2, 3], name="Ligne"))
    df, _ = data_cleaning._check_types(df, large=False)
    reste, erreurs = data_cleaning._remove_duplicates(df, large=False)
    assert len(reste) == 1
    assert erreurs[0]["motif"] == "doublon : ligne identique à la ligne 2"


def test_check_consistency_rejette_la_minorite():
    lignes = [_ligne(etudiant=f"E00{i}", note=1.0, note_max=4.0) for i in range(1, 4)]
    lignes.append(_ligne(etudiant="E004", note=1.0, note_max=5.0))  # Note_Max différent
    lignes.append(_ligne(etudiant="E005", note=1.0, note_max=4.0, notion="Variables"))  # notion différente
    df = pd.DataFrame(lignes, index=pd.Index(range(2, 7), name="Ligne"))
    reste, erreurs = data_cleaning._check_consistency(df, large=False)
    assert len(reste) == 3
    assert [e["ligne"] for e in erreurs] == [5, 6]
    assert erreurs[0]["motif"] == (
        "incohérence : la question Q01 est décrite ailleurs comme Python / Boucles / Note_Max 4.0"
    )


def test_aucune_erreur_sur_sample_data():
    propre, erreurs = clean_data(load_file(DATA / "sample_data.csv"))
    assert erreurs == [] and len(propre) == 720
