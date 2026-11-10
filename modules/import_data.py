"""Import des fichiers de notes (couche 1 : Données).

Lit un fichier CSV ou Excel, détecte son format (long ou large), le convertit
au format long et le complète avec le fichier de correspondance des questions.
Aucune validation métier ici : c'est le rôle de data_cleaning.clean_data().

Le DataFrame renvoyé a pour index le numéro de ligne dans le fichier du
professeur (index nommé « Ligne », en-tête = ligne 1). Deux informations sont
aussi rangées dans df.attrs pour clean_data :
    - "format" : "long" ou "large" ;
    - "colonnes_completees" : colonnes ajoutées par la correspondance.
"""

import io
from pathlib import Path

import pandas as pd

import config

NOM_INDEX_LIGNE = "Ligne"
PREMIERE_LIGNE_DONNEES = 2  # ligne 1 = en-tête


def _file_name(fichier) -> str:
    """Renvoie le nom du fichier (chemin ou objet UploadedFile de Streamlit)."""
    return Path(str(getattr(fichier, "name", fichier))).name


def _read_bytes(fichier) -> bytes:
    """Lit le contenu brut d'un chemin ou d'un fichier téléversé.

    Exceptions :
        ValueError : fichier introuvable ou illisible.
    """
    if hasattr(fichier, "getvalue"):  # UploadedFile de Streamlit, BytesIO
        return fichier.getvalue()
    if hasattr(fichier, "read"):
        return fichier.read()
    try:
        return Path(fichier).read_bytes()
    except OSError as erreur:
        raise ValueError(f"Impossible de lire le fichier « {_file_name(fichier)} » : {erreur}") from erreur


def _decode_text(contenu: bytes) -> str:
    """Décode un CSV : essaie UTF-8 (avec ou sans BOM), puis Latin-1."""
    try:
        return contenu.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenu.decode("latin-1")


def _detect_separator(texte: str) -> str:
    """Choisit le séparateur « ; » ou « , » d'après la ligne d'en-tête."""
    entete = next((ligne for ligne in texte.splitlines() if ligne.strip()), "")
    return ";" if entete.count(";") > entete.count(",") else ","


def _read_table(fichier) -> pd.DataFrame:
    """Lit un fichier CSV ou Excel sans aucune conversion de type.

    Toutes les cellules sont lues comme du texte (les identifiants restent
    donc du texte, ex. « E001 ») ; les nombres seront convertis par clean_data.

    Paramètres :
        fichier : chemin (str ou Path) ou objet UploadedFile de Streamlit.

    Retour :
        DataFrame brut, noms de colonnes sans espaces autour, index = numéro
        de ligne dans le fichier ; les lignes entièrement vides sont ignorées.

    Exceptions :
        ValueError : extension non acceptée, fichier vide ou illisible.
    """
    nom = _file_name(fichier)
    extension = Path(nom).suffix.lower()
    if extension not in config.EXTENSIONS_ACCEPTEES:
        acceptees = ", ".join(config.EXTENSIONS_ACCEPTEES)
        raise ValueError(f"Extension « {extension or 'aucune'} » non acceptée pour « {nom} » (acceptées : {acceptees}).")

    contenu = _read_bytes(fichier)
    if not contenu.strip():
        raise ValueError(f"Le fichier « {nom} » est vide.")

    try:
        if extension == ".csv":
            texte = _decode_text(contenu)
            df = pd.read_csv(io.StringIO(texte), sep=_detect_separator(texte), dtype=str, skip_blank_lines=False)
        else:
            df = pd.read_excel(io.BytesIO(contenu), sheet_name=0, engine="openpyxl", dtype=str)
    except Exception as erreur:  # format corrompu, Excel invalide, etc.
        raise ValueError(f"Le fichier « {nom} » est illisible : {erreur}") from erreur

    df.columns = df.columns.astype(str).str.strip()
    # Numéro de ligne tel que le professeur le voit (en-tête = ligne 1)
    df.index = pd.RangeIndex(PREMIERE_LIGNE_DONNEES, PREMIERE_LIGNE_DONNEES + len(df), name=NOM_INDEX_LIGNE)
    df = df.dropna(how="all")
    if df.empty:
        raise ValueError(f"Le fichier « {nom} » ne contient aucune donnée.")
    return df


def _detect_format(df: pd.DataFrame) -> str:
    """Détecte le format du fichier de notes.

    Retour :
        "large" si le fichier a une colonne Etudiant_ID et ni Question_ID ni Note,
        "long" sinon.
    """
    colonnes = set(df.columns)
    if "Etudiant_ID" in colonnes and not {"Question_ID", "Note"} & colonnes:
        return "large"
    return "long"


def _wide_to_long(df: pd.DataFrame) -> pd.DataFrame:
    """Convertit le format large (une colonne par question) en format long.

    Le numéro de ligne de l'étudiant est conservé dans l'index.

    Retour :
        DataFrame [Etudiant_ID, Question_ID, Note].
    """
    long = pd.melt(df, id_vars="Etudiant_ID", var_name="Question_ID", value_name="Note", ignore_index=False)
    # Remet les réponses dans l'ordre du fichier : étudiant par étudiant
    return long.sort_index(kind="stable")


def _strip_text(serie: pd.Series) -> pd.Series:
    """Supprime les espaces autour des textes, sans toucher aux valeurs manquantes."""
    return serie.where(serie.isna(), serie.astype(str).str.strip())


def _merge_mapping(df: pd.DataFrame, df_corresp: pd.DataFrame) -> pd.DataFrame:
    """Complète le fichier de notes avec le fichier de correspondance.

    Seules les colonnes absentes du fichier de notes sont ajoutées
    (le fichier de notes est prioritaire), par jointure gauche sur Question_ID.

    Paramètres :
        df : notes au format long.
        df_corresp : correspondance [Question_ID, Matiere, Notion, Note_Max].

    Retour :
        DataFrame complété ; l'index (numéros de ligne) est conservé.

    Exceptions :
        ValueError : il manque une colonne obligatoire à la correspondance.
    """
    manquantes = [col for col in config.COLONNES_CORRESPONDANCE if col not in df_corresp.columns]
    if manquantes:
        raise ValueError(
            "Fichier de correspondance incomplet : colonne(s) manquante(s) " + ", ".join(manquantes) + "."
        )

    a_ajouter = [col for col in config.COLONNES_CORRESPONDANCE[1:] if col not in df.columns]
    if not a_ajouter or "Question_ID" not in df.columns:
        return df

    corresp = df_corresp[config.COLONNES_CORRESPONDANCE].copy()
    corresp["Question_ID"] = _strip_text(corresp["Question_ID"])
    corresp = corresp.dropna(subset=["Question_ID"]).drop_duplicates(subset="Question_ID")

    df = df.copy()
    df["Question_ID"] = _strip_text(df["Question_ID"])
    fusion = df.merge(corresp[["Question_ID"] + a_ajouter], on="Question_ID", how="left")
    fusion.index = df.index  # jointure gauche sans doublon : même ordre, mêmes lignes
    fusion.attrs["colonnes_completees"] = a_ajouter
    return fusion


def load_file(fichier, fichier_correspondance=None) -> pd.DataFrame:
    """Importe un fichier de notes et le renvoie au format long.

    Paramètres :
        fichier : fichier de notes (chemin str/Path ou UploadedFile Streamlit),
            au format long ou large (détection automatique).
        fichier_correspondance : fichier optionnel [Question_ID, Matiere,
            Notion, Note_Max], obligatoire pour le format large.

    Retour :
        DataFrame brut au format long, sans validation métier.

    Exceptions :
        ValueError : extension non acceptée, fichier vide ou illisible,
            format large sans correspondance, correspondance incomplète.
    """
    df = _read_table(fichier)
    format_fichier = _detect_format(df)

    if format_fichier == "large":
        if fichier_correspondance is None:
            raise ValueError(
                "Le fichier est au format large (une colonne par question) : "
                "un fichier de correspondance des questions est obligatoire."
            )
        df = _wide_to_long(df)

    colonnes_completees = []
    if fichier_correspondance is not None:
        df = _merge_mapping(df, _read_table(fichier_correspondance))
        colonnes_completees = df.attrs.get("colonnes_completees", [])

    df.attrs["format"] = format_fichier
    df.attrs["colonnes_completees"] = colonnes_completees
    return df
