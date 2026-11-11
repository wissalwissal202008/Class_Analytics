"""Tests de modules/import_data.py."""

from pathlib import Path

import io

import pandas as pd
import pytest

from modules import import_data
from modules.import_data import load_file

# Chemins calculés ici : les tests marchent avec ou sans tests/__init__.py
DATA = Path(__file__).resolve().parent.parent / "data"
TEST_FILES = DATA / "test_files"

CORRESPONDANCE = DATA / "correspondance_questions.csv"


class FakeUploadedFile(io.BytesIO):
    """Imite l'objet UploadedFile de Streamlit (flux binaire + attribut .name)."""

    def __init__(self, contenu: bytes, name: str):
        super().__init__(contenu)
        self.name = name


# ── _read_table

def test_read_table_csv_virgule():
    df = import_data._read_table(DATA / "sample_data.csv")
    assert list(df.columns) == ["Etudiant_ID", "Matiere", "Question_ID", "Notion", "Note", "Note_Max"]
    assert len(df) == 720
    assert df.index[0] == 2  # première donnée = ligne 2 du fichier


def test_read_table_point_virgule():
    df = import_data._read_table(TEST_FILES / "separateur_point_virgule.csv")
    assert "Note_Max" in df.columns
    assert len(df) == 10
    assert df.loc[2, "Note"] == "2,5"  # la virgule décimale est gérée par clean_data


def test_read_table_excel_identifiants_texte():
    df = import_data._read_table(DATA / "sample_data.xlsx")
    assert len(df) == 720
    assert df["Etudiant_ID"].iloc[0] == "E001"


def test_read_table_latin1(tmp_path):
    chemin = tmp_path / "latin1.csv"
    chemin.write_bytes("Etudiant_ID;Matiere\nE001;Mathématiques\n".encode("latin-1"))
    df = import_data._read_table(chemin)
    assert df["Matiere"].iloc[0] == "Mathématiques"


def test_read_table_espaces_dans_entetes(tmp_path):
    chemin = tmp_path / "espaces.csv"
    chemin.write_text(" Etudiant_ID , Note \nE001,3\n", encoding="utf-8")
    assert list(import_data._read_table(chemin).columns) == ["Etudiant_ID", "Note"]


def test_read_table_extension_refusee(tmp_path):
    chemin = tmp_path / "notes.txt"
    chemin.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Extension"):
        import_data._read_table(chemin)


def test_read_table_fichier_vide(tmp_path):
    chemin = tmp_path / "vide.csv"
    chemin.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="vide"):
        import_data._read_table(chemin)


def test_read_table_entete_seule(tmp_path):
    chemin = tmp_path / "entete.csv"
    chemin.write_text("Etudiant_ID,Note\n", encoding="utf-8")
    with pytest.raises(ValueError, match="aucune donnée"):
        import_data._read_table(chemin)


def test_read_table_excel_illisible(tmp_path):
    chemin = tmp_path / "faux.xlsx"
    chemin.write_bytes(b"ceci n'est pas un fichier Excel")
    with pytest.raises(ValueError, match="illisible"):
        import_data._read_table(chemin)


def test_read_table_fichier_introuvable(tmp_path):
    with pytest.raises(ValueError, match="Impossible de lire"):
        import_data._read_table(tmp_path / "absent.csv")


def test_read_table_uploaded_file():
    contenu = (TEST_FILES / "note_superieure_max.csv").read_bytes()
    df = import_data._read_table(FakeUploadedFile(contenu, "notes.csv"))
    assert len(df) == 12


# ── _detect_format et _wide_to_long

def test_detect_format():
    assert import_data._detect_format(pd.DataFrame(columns=["Etudiant_ID", "Q01", "Q02"])) == "large"
    assert import_data._detect_format(pd.DataFrame(columns=["Etudiant_ID", "Question_ID", "Note"])) == "long"
    assert import_data._detect_format(pd.DataFrame(columns=["Etudiant_ID", "Note", "Q01"])) == "long"


def test_wide_to_long_garde_les_numeros_de_ligne():
    large = pd.DataFrame(
        {"Etudiant_ID": ["E001", "E002"], "Q01": ["3", "1"], "Q02": ["2", None]},
        index=pd.Index([2, 3], name="Ligne"),
    )
    long = import_data._wide_to_long(large)
    assert list(long.columns) == ["Etudiant_ID", "Question_ID", "Note"]
    assert list(long.index) == [2, 2, 3, 3]
    assert list(long["Question_ID"]) == ["Q01", "Q02", "Q01", "Q02"]
    assert pd.isna(long["Note"].iloc[3])


# ── _merge_mapping

def test_merge_mapping_fichier_notes_prioritaire():
    notes = pd.DataFrame({"Question_ID": ["Q01"], "Notion": ["Notion du prof"], "Note": ["2"]})
    corresp = pd.DataFrame({"Question_ID": ["Q01"], "Matiere": ["Python"], "Notion": ["Autre"], "Note_Max": ["4"]})
    fusion = import_data._merge_mapping(notes, corresp)
    assert fusion["Notion"].iloc[0] == "Notion du prof"
    assert fusion["Matiere"].iloc[0] == "Python"
    assert fusion.attrs["colonnes_completees"] == ["Matiere", "Note_Max"]


def test_merge_mapping_question_absente():
    notes = pd.DataFrame({"Question_ID": ["Q01", "Q99"], "Note": ["2", "1"]})
    corresp = pd.DataFrame({"Question_ID": ["Q01"], "Matiere": ["Python"], "Notion": ["Boucles"], "Note_Max": ["4"]})
    fusion = import_data._merge_mapping(notes, corresp)
    assert len(fusion) == 2
    assert pd.isna(fusion["Matiere"].iloc[1])


def test_merge_mapping_incomplete():
    corresp = pd.read_csv(TEST_FILES / "correspondance_incomplete.csv", dtype=str)
    with pytest.raises(ValueError, match="Notion"):
        import_data._merge_mapping(pd.DataFrame({"Question_ID": ["Q01"]}), corresp)


# ── load_file

def test_load_file_long():
    df = load_file(DATA / "sample_data.csv")
    assert df.attrs["format"] == "long"
    assert len(df) == 720


def test_load_file_chemin_texte():
    assert len(load_file(str(DATA / "sample_data.csv"))) == 720


def test_load_file_large_avec_correspondance():
    df = load_file(DATA / "sample_data_large.xlsx", CORRESPONDANCE)
    assert df.attrs["format"] == "large"
    assert len(df) == 40 * 18
    assert set(df.columns) == {"Etudiant_ID", "Question_ID", "Note", "Matiere", "Notion", "Note_Max"}
    assert df.index[0] == 2 and df.index[-1] == 41  # lignes des étudiants


def test_load_file_large_sans_correspondance():
    with pytest.raises(ValueError, match="correspondance"):
        load_file(TEST_FILES / "large_sans_correspondance.csv")


def test_load_file_large_test_avec_correspondance():
    df = load_file(TEST_FILES / "large_sans_correspondance.csv", CORRESPONDANCE)
    assert len(df) == 10 * 6


def test_load_file_correspondance_incomplete():
    with pytest.raises(ValueError, match="incomplet"):
        load_file(TEST_FILES / "large_sans_correspondance.csv", TEST_FILES / "correspondance_incomplete.csv")


def test_load_file_uploaded_files():
    notes = FakeUploadedFile((DATA / "sample_data_large.xlsx").read_bytes(), "notes.xlsx")
    corresp = FakeUploadedFile(CORRESPONDANCE.read_bytes(), "correspondance.csv")
    assert len(load_file(notes, corresp)) == 720
