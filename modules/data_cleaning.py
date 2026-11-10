"""Validation et nettoyage des données (couche 1 : Données).

clean_data() vérifie chaque réponse et sépare les lignes valides des lignes
rejetées. Chaque ligne rejetée produit exactement une erreur :
    {"ligne": int | None, "colonne": str | None, "motif": str}

« ligne » est le numéro de ligne dans le fichier du professeur (en-tête =
ligne 1). Pour un fichier au format large, « ligne » est la ligne de
l'étudiant et « colonne » le Question_ID concerné.
"""

import pandas as pd

import config

COLONNES_TEXTE = ["Etudiant_ID", "Matiere", "Question_ID", "Notion"]
COLONNES_NOMBRE = ["Note", "Note_Max"]
COLONNES_DESCRIPTION = ["Matiere", "Notion", "Note_Max"]  # identiques pour une même question


def _make_errors(rejets: pd.DataFrame, motifs, colonne: str | None, large: bool) -> list[dict]:
    """Construit la liste d'erreurs pour les lignes rejetées.

    Paramètres :
        rejets : lignes rejetées (index = numéro de ligne dans le fichier).
        motifs : un motif commun (str) ou une Series de motifs, ligne par ligne.
        colonne : colonne concernée (ignorée pour le format large).
        large : True si le fichier d'origine est au format large.
    """
    if isinstance(motifs, str):
        motifs = pd.Series(motifs, index=rejets.index)
    if large:
        colonnes = rejets["Question_ID"].astype(str).tolist()
    else:
        colonnes = [colonne] * len(rejets)
    return [
        {"ligne": int(ligne), "colonne": col, "motif": motif}
        for ligne, col, motif in zip(rejets.index, colonnes, motifs)
    ]


def _check_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Vérifie les colonnes obligatoires et supprime les colonnes en trop.

    Exceptions :
        ValueError : au moins une colonne obligatoire manque (fichier rejeté).
    """
    manquantes = [col for col in config.COLONNES_REQUISES if col not in df.columns]
    if manquantes:
        raise ValueError("Colonne(s) obligatoire(s) manquante(s) : " + ", ".join(manquantes) + ".")
    return df[config.COLONNES_REQUISES]


def _handle_missing(df: pd.DataFrame, completees: list[str], large: bool) -> tuple[pd.DataFrame, list[dict]]:
    """Rejette les lignes ayant une valeur manquante dans une colonne obligatoire.

    Une seule erreur par ligne : celle de la première colonne vide trouvée.
    Si la colonne vide venait du fichier de correspondance, c'est que la
    question n'y figure pas.
    """
    erreurs = []
    for colonne in config.COLONNES_REQUISES:
        vide = df[colonne].isna() | df[colonne].astype(str).str.strip().eq("")
        if colonne in completees:
            motif = "question absente du fichier de correspondance"
        else:
            motif = f"valeur manquante dans la colonne {colonne}"
        erreurs += _make_errors(df[vide], motif, colonne, large)
        df = df[~vide]
    return df, erreurs


def _check_types(df: pd.DataFrame, large: bool) -> tuple[pd.DataFrame, list[dict]]:
    """Nettoie les textes et convertit Note et Note_Max en nombres.

    La virgule décimale est acceptée (« 2,5 » devient 2.5).
    """
    df = df.copy()
    for colonne in COLONNES_TEXTE:
        df[colonne] = df[colonne].astype(str).str.strip()

    erreurs = []
    for colonne in COLONNES_NOMBRE:
        texte = df[colonne].astype(str).str.strip().str.replace(",", ".", regex=False)
        nombres = pd.to_numeric(texte, errors="coerce")
        invalide = nombres.isna()
        motifs = "type invalide : " + colonne + " n'est pas un nombre (« " + df.loc[invalide, colonne].astype(str) + " »)"
        erreurs += _make_errors(df[invalide], motifs, colonne, large)
        df = df[~invalide].copy()
        df[colonne] = nombres[~invalide].astype(float)
    return df, erreurs


def _check_values(df: pd.DataFrame, large: bool) -> tuple[pd.DataFrame, list[dict]]:
    """Rejette les Note_Max <= 0, les notes négatives et les Note > Note_Max."""
    regles = [
        ("Note_Max", df["Note_Max"] <= 0, "Note_Max inférieure ou égale à 0 ({max})"),
        ("Note", df["Note"] < 0, "note négative ({note})"),
        ("Note", df["Note"] > df["Note_Max"], "Note supérieure à Note_Max ({note} > {max})"),
    ]
    erreurs = []
    rejete = pd.Series(False, index=df.index)
    for colonne, condition, modele in regles:
        nouvelles = condition & ~rejete
        lignes = df[nouvelles]
        motifs = [modele.format(note=n, max=m) for n, m in zip(lignes["Note"], lignes["Note_Max"])]
        erreurs += _make_errors(lignes, motifs, colonne, large)
        rejete |= nouvelles
    return df[~rejete], erreurs


def _first_line_of_group(df: pd.DataFrame, colonnes: list[str]) -> pd.Series:
    """Pour chaque ligne, numéro de la première ligne ayant les mêmes valeurs."""
    numeros = pd.Series(df.index, index=df.index)
    return numeros.groupby([df[col] for col in colonnes], sort=False).transform("first")


def _remove_duplicates(df: pd.DataFrame, large: bool) -> tuple[pd.DataFrame, list[dict]]:
    """Supprime les doublons en gardant la première occurrence.

    1. Lignes strictement identiques : doublon exact.
    2. Même couple (Etudiant_ID, Question_ID) avec une note différente.
    """
    erreurs = []

    exact = df.duplicated(subset=config.COLONNES_REQUISES, keep="first")
    origine = _first_line_of_group(df, config.COLONNES_REQUISES)
    motifs = "doublon : ligne identique à la ligne " + origine[exact].astype(str)
    erreurs += _make_errors(df[exact], motifs, None, large)
    df = df[~exact]

    cle = ["Etudiant_ID", "Question_ID"]
    meme_couple = df.duplicated(subset=cle, keep="first")
    origine = _first_line_of_group(df, cle)
    motifs = (
        "doublon : même étudiant et même question avec une note différente (déjà présent ligne "
        + origine[meme_couple].astype(str) + ")"
    )
    erreurs += _make_errors(df[meme_couple], motifs, "Note", large)
    return df[~meme_couple], erreurs


def _check_consistency(df: pd.DataFrame, large: bool) -> tuple[pd.DataFrame, list[dict]]:
    """Vérifie qu'une question a toujours la même Matiere, Notion et Note_Max.

    La description la plus fréquente de chaque question est la référence
    (en cas d'égalité : celle qui apparaît en premier) ; les lignes
    minoritaires sont rejetées.
    """
    description = ["Question_ID"] + COLONNES_DESCRIPTION
    comptage = df.groupby(description, sort=False).size().reset_index(name="nb")
    reference = (
        comptage.sort_values("nb", ascending=False, kind="stable")
        .drop_duplicates(subset="Question_ID")
        .drop(columns="nb")
    )

    ref = df[["Question_ID"]].merge(reference, on="Question_ID", how="left")
    ref.index = df.index
    differente = (df[COLONNES_DESCRIPTION] != ref[COLONNES_DESCRIPTION]).any(axis=1)

    lignes = ref[differente]
    motifs = [
        f"incohérence : la question {q} est décrite ailleurs comme {m} / {n} / Note_Max {nm}"
        for q, m, n, nm in zip(lignes["Question_ID"], lignes["Matiere"], lignes["Notion"], lignes["Note_Max"])
    ]
    erreurs = _make_errors(df[differente], motifs, "Question_ID", large)
    return df[~differente], erreurs


def clean_data(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Valide et nettoie les données au format long.

    Paramètres :
        df : DataFrame renvoyé par import_data.load_file(). Un DataFrame
            construit autrement est accepté : ses lignes sont alors numérotées
            à partir de 2 (comme sous un en-tête).

    Retour :
        (df_propre, erreurs)
        - df_propre : colonnes Etudiant_ID, Matiere, Question_ID, Notion, Note,
          Note_Max, Taux (= Note / Note_Max), index réinitialisé ;
        - erreurs : une erreur par ligne rejetée, triées par numéro de ligne.

    Exceptions :
        ValueError : colonne obligatoire manquante (fichier entier rejeté).
    """
    large = df.attrs.get("format") == "large"
    completees = df.attrs.get("colonnes_completees", [])

    df = _check_columns(df).copy()
    if df.index.name != "Ligne":
        df.index = pd.RangeIndex(2, len(df) + 2, name="Ligne")

    erreurs = []
    df, nouvelles = _handle_missing(df, completees, large)
    erreurs += nouvelles
    df, nouvelles = _check_types(df, large)
    erreurs += nouvelles
    df, nouvelles = _check_values(df, large)
    erreurs += nouvelles
    df, nouvelles = _remove_duplicates(df, large)
    erreurs += nouvelles
    df, nouvelles = _check_consistency(df, large)
    erreurs += nouvelles

    df = df.assign(Taux=df["Note"] / df["Note_Max"]).reset_index(drop=True)
    df.attrs = {}
    erreurs.sort(key=lambda e: (e["ligne"], str(e["colonne"])))
    return df, erreurs
