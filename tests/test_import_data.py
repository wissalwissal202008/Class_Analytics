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


def test_merge_mapping_sans_information_utile():
    # Une correspondance sans matière, notion ni barème n'apporte rien : fichier rejeté
    corresp = pd.DataFrame({"Question_ID": ["Q01"], "Commentaire": ["à revoir"]})
    with pytest.raises(ValueError, match="incomplet"):
        import_data._merge_mapping(pd.DataFrame({"Question_ID": ["Q01"]}), corresp)


def test_merge_mapping_colonnes_reconnues_et_cases_vides_completees():
    notes = pd.DataFrame({"Question_ID": ["Q01", "Q02"], "Note": ["2", "1"], "Note_Max": ["4", None]})
    corresp = pd.DataFrame({"Question": ["q01", "Q02"], "Compétence": ["Boucles", "Variables"], "Barème": ["9", "3"]})
    fusion = import_data._merge_mapping(notes, corresp)
    assert fusion["Notion"].tolist() == ["Boucles", "Variables"]  # « q01 » retrouve « Q01 »
    assert fusion["Note_Max"].tolist() == ["4", "3"]  # le fichier de notes reste prioritaire
    assert fusion.attrs["colonnes_completees"] == ["Notion"]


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


def _motifs_avertissements(df):
    return {a["colonne"]: a["motif"] for a in df.attrs["avertissements"]}


def test_load_file_large_sans_correspondance_accepte_avec_avertissements():
    df = load_file(TEST_FILES / "large_sans_correspondance.csv")
    assert len(df) == 10 * 6
    # Barème estimé d'après la meilleure note : Q01 max 4 → 4 ; Q04 max 3 → 3
    baremes = df.groupby("Question_ID")["Note_Max"].first()
    assert baremes["Q01"] == "4" and baremes["Q04"] == "3"
    assert (df["Notion"] == import_data.VALEUR_NON_RENSEIGNEE).all()
    avertissements = _motifs_avertissements(df)
    assert set(avertissements) == {"Note_Max", "Matiere", "Notion"}
    assert all(m.startswith("avertissement : ") for m in avertissements.values())


def test_load_file_large_test_avec_correspondance():
    df = load_file(TEST_FILES / "large_sans_correspondance.csv", CORRESPONDANCE)
    assert len(df) == 10 * 6


def test_load_file_correspondance_sans_notion():
    df = load_file(TEST_FILES / "large_sans_correspondance.csv", TEST_FILES / "correspondance_incomplete.csv")
    assert (df["Matiere"] == "Python").all()
    assert (df["Notion"] == import_data.VALEUR_NON_RENSEIGNEE).all()
    assert set(_motifs_avertissements(df)) == {"Notion"}  # le barème vient de la correspondance


# ── Fichiers de professeurs non formatés

def test_fichier_excel_reel(tmp_path):
    """Titre au-dessus, colonnes Nom/Total/Appréciation, barème dans l'en-tête, ligne Notion, absence."""
    import openpyxl

    classeur = openpyxl.Workbook()
    feuille = classeur.active
    feuille.append(["Contrôle n°2 – BTS SIO1"])
    feuille.append([])
    feuille.append(["N° anonymat", "Nom", "Prénom", "Ex1 (/4)", "Ex2 sur 3", "Ex3 - 5 pts", "Total /12", "Appréciation"])
    feuille.append(["Notion", None, None, "Boucles", "Boucles", "Fonctions", None, None])
    feuille.append(["A01", "X", "Y", 1, 0.5, 4, 5.5, "ok"])
    feuille.append(["A02", "X", "Y", "abs", 3, 5, 8, "bien"])
    chemin = tmp_path / "controle.xlsx"
    classeur.save(chemin)

    df = load_file(chemin)
    assert df.attrs["format"] == "large"
    assert set(df.columns) == {"Etudiant_ID", "Question_ID", "Note", "Note_Max", "Notion", "Matiere"}
    assert df["Question_ID"].unique().tolist() == ["Ex1", "Ex2", "Ex3"]  # Nom, Total… ignorés
    assert df.groupby("Question_ID")["Note_Max"].first().to_dict() == {"Ex1": 4.0, "Ex2": 3.0, "Ex3": 5.0}
    assert df.groupby("Question_ID")["Notion"].first().to_dict() == {"Ex1": "Boucles", "Ex2": "Boucles", "Ex3": "Fonctions"}
    assert sorted(set(df.index)) == [5, 6]  # vraies lignes du fichier Excel
    assert pd.isna(df.loc[(df.index == 6) & (df["Question_ID"] == "Ex1"), "Note"]).all()  # « abs » = vide


def test_fichier_long_noms_francais_latin1(tmp_path):
    chemin = tmp_path / "notes.csv"
    texte = "Élève;Matière;Question;Compétence;Note obtenue;Barème\nE1;Mathématiques;Q1;Fractions;2,5;4\n"
    chemin.write_bytes(texte.encode("latin-1"))
    df = load_file(chemin)
    assert df.attrs["format"] == "long"
    assert df.iloc[0][["Etudiant_ID", "Matiere", "Question_ID", "Notion", "Note", "Note_Max"]].tolist() == [
        "E1", "Mathématiques", "Q1", "Fractions", "2,5", "4"]
    assert df.attrs["avertissements"] == []


def test_notes_ecrites_en_fraction(tmp_path):
    chemin = tmp_path / "fractions.csv"
    chemin.write_text("Etudiant;Exercice 1;Exercice 2\nE1;3/4;1/2\nE2;2,5/4;abs\n", encoding="utf-8")
    df = load_file(chemin)
    assert df["Note"].tolist()[:3] == ["3", "1", "2,5"]
    assert df["Note_Max"].tolist()[:3] == ["4", "2", "4"]
    assert "Note_Max" not in _motifs_avertissements(df)  # barème lu dans les notes


def test_premiere_colonne_prise_comme_identifiant(tmp_path):
    chemin = tmp_path / "sans_nom.csv"
    chemin.write_text(",Q1,Q2\nE1,3,4\nE2,1,2\n", encoding="utf-8")
    df = load_file(chemin)
    assert df["Etudiant_ID"].tolist() == ["E1", "E1", "E2", "E2"]


def test_aucune_colonne_de_notes(tmp_path):
    chemin = tmp_path / "liste.csv"
    chemin.write_text("Etudiant,Classe\nE1,BTS1\nE2,BTS1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Aucune colonne de notes"):
        load_file(chemin)


@pytest.mark.parametrize("entete, attendu", [
    ("Q1 (/4)", ("Q1", 4.0)),
    ("Ex2 /2,5", ("Ex2", 2.5)),
    ("Exercice 3 sur 5", ("Exercice 3", 5.0)),
    ("Ex4 - 2 pts", ("Ex4", 2.0)),
    ("Exercice 1", ("Exercice 1", None)),
])
def test_split_header(entete, attendu):
    assert import_data._split_header(entete) == attendu


def test_detect_separator_virgule_decimale():
    texte = "Etudiant;Q1;Q2\nE1;2,5;3,5\nE2;1,5;4\n"
    assert import_data._detect_separator(texte) == ";"
    assert import_data._detect_separator("Etudiant\tQ1\nE1\t3\n") == "\t"


@pytest.mark.parametrize("nom, role", [
    ("Élève", "Etudiant_ID"), ("N° anonymat", "Etudiant_ID"), ("MATIÈRE", "Matiere"),
    ("Compétence", "Notion"), ("Note obtenue", "Note"), ("Barème", "Note_Max"),
    ("Nom", "ignorer"), ("Moyenne générale", "ignorer"), ("Total /20", "ignorer"), ("Ex1", None),
])
def test_column_role(nom, role):
    assert import_data._column_role(nom) == role


def test_load_file_uploaded_files():
    notes = FakeUploadedFile((DATA / "sample_data_large.xlsx").read_bytes(), "notes.xlsx")
    corresp = FakeUploadedFile(CORRESPONDANCE.read_bytes(), "correspondance.csv")
    assert len(load_file(notes, corresp)) == 720
