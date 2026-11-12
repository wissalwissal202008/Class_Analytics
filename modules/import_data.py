"""Import des fichiers de notes (couche 1 : Données).

Le professeur importe son fichier tel qu'il est : le programme reconnaît
automatiquement l'organisation du tableau, sans imposer de noms de colonnes.

Ce qui est reconnu automatiquement :
    - fichier CSV (séparateur « , », « ; » ou tabulation, UTF-8 ou Latin-1) ou Excel ;
    - ligne d'en-tête, même si un titre se trouve au-dessus du tableau ;
    - rôle de chaque colonne d'après son nom (accents et majuscules ignorés) :
      « Élève », « N° anonymat » → étudiant ; « Matière » → matière ; « Barème » → note maximale… ;
    - colonnes inutiles ignorées : Nom, Prénom, Total, Moyenne, Classe, Appréciation… ;
    - forme du tableau : une ligne par réponse (format long) ou une ligne par
      étudiant avec une colonne par question (format large) ;
    - en format large : barème écrit dans l'en-tête (« Q1 (/4) », « Ex2 – 5 pts »),
      lignes « Barème », « Notion » ou « Matière » sous l'en-tête ;
    - notes écrites « 3/4 », virgule décimale, absences (« abs », « - »).

Ce qui ne se devine pas est complété ainsi :
    - le fichier de correspondance, s'il est fourni, complète les informations manquantes ;
    - barème introuvable : estimé d'après la meilleure note obtenue à la question ;
    - matière ou notion introuvable : VALEUR_NON_RENSEIGNEE.
Chaque estimation produit un avertissement (df.attrs["avertissements"]).

Le DataFrame renvoyé est au format long, avec les noms de colonnes internes de
config.COLONNES_REQUISES. Son index est le numéro de ligne dans le fichier du
professeur (index nommé « Ligne »). df.attrs contient aussi "format" et
"colonnes_completees" pour clean_data.
"""

import csv
import io
import math
import re
import unicodedata
from pathlib import Path

import openpyxl
import pandas as pd

import config

NOM_INDEX_LIGNE = "Ligne"
VALEUR_NON_RENSEIGNEE = "Non renseignée"  # matière ou notion absente de tous les fichiers
NB_LIGNES_RECHERCHE_EN_TETE = 20
PART_MINIMALE_NOMBRES = 0.5  # une colonne est une question si au moins la moitié de ses cases sont des nombres

# ── Noms reconnus pour chaque colonne interne (écrits sans accent ni majuscule)
SYNONYMES = {
    "Etudiant_ID": [
        "etudiant id", "etudiant", "etudiants", "eleve", "eleves", "id", "id etudiant", "id eleve",
        "identifiant", "identifiant etudiant", "identifiant eleve", "num etudiant", "numero etudiant",
        "n etudiant", "no etudiant", "anonymat", "n anonymat", "no anonymat", "numero anonymat",
        "code", "code etudiant", "code eleve", "matricule", "candidat", "apprenant", "student", "student id",
    ],
    "Matiere": ["matiere", "matieres", "discipline", "module", "cours", "ue", "enseignement", "subject"],
    "Question_ID": [
        "question id", "question", "questions", "id question", "num question", "numero question",
        "n question", "exercice", "item", "q",
    ],
    "Notion": ["notion", "notions", "competence", "competences", "theme", "chapitre", "objectif", "savoir", "topic"],
    "Note": [
        "note", "notes", "score", "points", "point", "resultat", "note obtenue", "points obtenus", "grade", "mark",
    ],
    "Note_Max": [
        "note max", "note maximale", "note maximum", "max", "bareme", "sur", "points max", "max points",
        "total possible", "note sur", "score max",
    ],
}
ROLE_PAR_NOM = {nom: role for role, noms in SYNONYMES.items() for nom in noms}

# ── Colonnes sans utilité pour l'analyse (ou données personnelles)
COLONNES_IGNOREES = {
    "nom", "prenom", "nom prenom", "prenom nom", "nom et prenom", "classe", "groupe", "date", "sexe",
    "genre", "age", "email", "mail", "note finale", "note globale", "note totale", "absent",
}
MOTIF_COLONNE_IGNOREE = re.compile(
    r"\b(total|totaux|moyenne|moy|rang|classement|appreciations?|commentaires?|observations?|remarques?|mention)\b"
    r"|^(note|total|resultat) (sur )?20$"
)

# ── Libellés des lignes spéciales d'un fichier large (« Barème », « Notion », « Matière »)
LIGNES_SPECIALES = {
    "Note_Max": set(SYNONYMES["Note_Max"]) | {"points", "total"},
    "Notion": set(SYNONYMES["Notion"]),
    "Matiere": set(SYNONYMES["Matiere"]),
}

VALEURS_ABSENCE = {"abs", "absent", "absente", "absence", "na", "n a", "nan", "none"}
NOMBRE = r"\d+(?:[.,]\d+)?"
BAREME_EN_TETE = [
    re.compile(rf"^(?P<nom>.*?)[\s(\[\-–:]*(?:/|sur)\s*(?P<max>{NOMBRE})\s*(?:pts?|points?)?\s*[)\]]?\s*$", re.I),
    re.compile(rf"^(?P<nom>.*?)[\s(\[\-–:]+(?P<max>{NOMBRE})\s*(?:pts?|points?)\s*[)\]]?\s*$", re.I),
]
NOTE_FRACTION = re.compile(rf"^\s*(?P<note>{NOMBRE})\s*/\s*(?P<max>{NOMBRE})\s*$")


# ─────────────────────────────────────────────────────────────────────────────
# Outils de texte
# ─────────────────────────────────────────────────────────────────────────────

def _normalize(texte) -> str:
    """Met un texte en minuscules, sans accents ni ponctuation (« N° Élève » → « n eleve »)."""
    texte = unicodedata.normalize("NFKD", str(texte))
    texte = "".join(c for c in texte if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", texte).strip()


def _to_number(serie: pd.Series) -> pd.Series:
    """Convertit une colonne de texte en nombres (« 2,5 » → 2.5, « 3/4 » → 3) ; NaN sinon."""
    texte = serie.astype(str).str.strip().str.replace(",", ".", regex=False)
    texte = texte.str.replace(r"^([0-9.]+)\s*/.*$", r"\1", regex=True)
    return pd.to_numeric(texte, errors="coerce")


def _cell_text(valeur) -> str | None:
    """Transforme une cellule lue (texte, nombre, date) en texte nettoyé ; None si vide."""
    if valeur is None:
        return None
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)  # 3.0 dans Excel s'affiche « 3 »
    texte = str(valeur).strip()
    return texte or None


# ─────────────────────────────────────────────────────────────────────────────
# Lecture du fichier
# ─────────────────────────────────────────────────────────────────────────────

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
    """Choisit le séparateur (« , », « ; » ou tabulation) qui découpe le mieux le fichier.

    Le bon séparateur donne le même nombre de colonnes sur le plus grand nombre
    de lignes (une virgule décimale ne découpe pas les lignes de façon régulière).
    """
    lignes = [ligne for ligne in texte.splitlines() if ligne.strip()][:30]
    meilleur, meilleur_score = ",", (0, 0)
    for separateur in [",", ";", "\t"]:
        tailles = [len(champs) for champs in csv.reader(lignes, delimiter=separateur)]
        tailles = [t for t in tailles if t > 1]
        if not tailles:
            continue
        taille_frequente = max(set(tailles), key=tailles.count)
        score = (tailles.count(taille_frequente), taille_frequente)
        if score > meilleur_score:
            meilleur, meilleur_score = separateur, score
    return meilleur


def _read_rows(contenu: bytes, extension: str) -> list[list]:
    """Lit toutes les lignes du fichier, sans en-tête, ligne 1 du fichier en premier."""
    if extension == ".csv":
        texte = _decode_text(contenu)
        return list(csv.reader(io.StringIO(texte), delimiter=_detect_separator(texte)))
    classeur = openpyxl.load_workbook(io.BytesIO(contenu), read_only=True, data_only=True)
    lignes = [list(ligne) for ligne in classeur.worksheets[0].iter_rows(values_only=True)]
    classeur.close()
    return lignes


def _find_header_row(brut: pd.DataFrame) -> int:
    """Trouve la ligne d'en-tête : la première assez remplie (un titre seul est ignoré)."""
    remplies = brut.head(NB_LIGNES_RECHERCHE_EN_TETE).notna().sum(axis=1)
    if remplies.empty:
        return 0
    seuil = max(2, math.ceil(remplies.max() / 2))
    candidates = remplies[remplies >= seuil]
    return int(candidates.index[0]) if not candidates.empty else 0


def _unique_names(noms: list) -> list[str]:
    """Donne un nom à chaque colonne (« Colonne 3 » si vide) et rend les noms uniques."""
    resultat = []
    for position, nom in enumerate(noms, start=1):
        nom = nom or f"Colonne {position}"
        while nom in resultat:
            nom = f"{nom} ({position})"
        resultat.append(nom)
    return resultat


def _read_table(fichier) -> pd.DataFrame:
    """Lit un fichier CSV ou Excel et repère son en-tête, sans conversion de type.

    Paramètres :
        fichier : chemin (str ou Path) ou objet UploadedFile de Streamlit.

    Retour :
        DataFrame de texte : colonnes = en-tête du fichier, index = numéro de
        ligne dans le fichier ; lignes et colonnes entièrement vides ignorées.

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
        lignes = _read_rows(contenu, extension)
    except Exception as erreur:  # Excel corrompu, format inconnu, etc.
        raise ValueError(f"Le fichier « {nom} » est illisible : {erreur}") from erreur

    largeur = max((len(ligne) for ligne in lignes), default=0)
    brut = pd.DataFrame([[_cell_text(v) for v in ligne] + [None] * (largeur - len(ligne)) for ligne in lignes])
    if brut.empty or brut.notna().sum().sum() == 0:
        raise ValueError(f"Le fichier « {nom} » est vide.")

    position_en_tete = _find_header_row(brut)
    df = brut.iloc[position_en_tete + 1:].copy()
    df.columns = _unique_names(brut.iloc[position_en_tete].tolist())
    # Numéro de ligne tel que le professeur le voit (première ligne du fichier = 1)
    df.index = pd.RangeIndex(position_en_tete + 2, position_en_tete + 2 + len(df), name=NOM_INDEX_LIGNE)
    df = df.dropna(how="all").dropna(axis=1, how="all")
    if df.empty:
        raise ValueError(f"Le fichier « {nom} » ne contient aucune donnée sous son en-tête.")
    return df


# ─────────────────────────────────────────────────────────────────────────────
# Reconnaissance des colonnes
# ─────────────────────────────────────────────────────────────────────────────

def _column_role(nom: str) -> str | None:
    """Rôle d'une colonne d'après son nom : nom interne, "ignorer" ou None (inconnu)."""
    normalise = _normalize(nom)
    if normalise in ROLE_PAR_NOM:
        return ROLE_PAR_NOM[normalise]
    if normalise in COLONNES_IGNOREES or MOTIF_COLONNE_IGNOREE.search(normalise):
        return "ignorer"
    return None


def _recognize_columns(df: pd.DataFrame, cle: str = "Etudiant_ID") -> pd.DataFrame:
    """Renomme les colonnes reconnues avec les noms internes et supprime les colonnes inutiles.

    Si aucune colonne ne correspond à la clé (l'étudiant pour un fichier de notes,
    la question pour une correspondance), la première colonne restante la remplace :
    c'est là que se trouve l'identifiant dans un tableau de notes.

    Paramètres :
        df : tableau lu par _read_table.
        cle : colonne interne attendue en premier.

    Retour :
        DataFrame avec les colonnes renommées ; les colonnes inconnues sont gardées.
    """
    renommage, a_supprimer = {}, []
    for nom in df.columns:
        role = _column_role(nom)
        if role == "ignorer":
            a_supprimer.append(nom)
        elif role and role not in renommage.values():
            renommage[nom] = role
    df = df.drop(columns=a_supprimer).rename(columns=renommage)
    if cle not in df.columns and len(df.columns) > 0:
        df = df.rename(columns={df.columns[0]: cle})
    return df


def _detect_format(df: pd.DataFrame) -> str:
    """Détecte le format du fichier de notes.

    Retour :
        "large" si le fichier a une colonne Etudiant_ID et ni Question_ID ni Note
        (une colonne par question), "long" sinon.
    """
    colonnes = set(df.columns)
    if "Etudiant_ID" in colonnes and not {"Question_ID", "Note"} & colonnes:
        return "large"
    return "long"


# ─────────────────────────────────────────────────────────────────────────────
# Format large
# ─────────────────────────────────────────────────────────────────────────────

def _split_header(nom: str) -> tuple[str, float | None]:
    """Sépare le nom d'une question et son barème écrit dans l'en-tête (« Q1 (/4) » → Q1, 4)."""
    for modele in BAREME_EN_TETE:
        trouve = modele.match(nom)
        if trouve and trouve.group("nom").strip(" -–:([)]"):
            return trouve.group("nom").strip(" -–:([)]"), float(trouve.group("max").replace(",", "."))
    return nom, None


def _is_note_column(serie: pd.Series) -> bool:
    """Vrai si la colonne contient surtout des nombres : c'est une question notée."""
    remplies = serie.dropna()
    remplies = remplies[~remplies.map(_normalize).isin(VALEURS_ABSENCE) & (remplies.str.strip() != "-")]
    if remplies.empty:
        return False
    return _to_number(remplies).notna().mean() >= PART_MINIMALE_NOMBRES


def _prepare_wide(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Repère les questions d'un fichier large et les informations écrites dans le fichier.

    - Les lignes « Barème », « Notion » et « Matière » sont retirées des étudiants.
    - Une colonne est une question si elle contient surtout des nombres ; les
      autres colonnes (texte) sont ignorées.
    - Le barème peut être écrit dans l'en-tête de la question.

    Retour :
        (df_large, infos) : df_large = Etudiant_ID (+ Matiere/Notion si présentes)
        et une colonne par question ; infos = une ligne par question
        [Question_ID, Note_Max, Notion, Matiere] (NaN si inconnu).

    Exceptions :
        ValueError : aucune colonne de notes trouvée.
    """
    libelles = df["Etudiant_ID"].map(_normalize)
    lignes_speciales = {role: df[libelles.isin(noms)] for role, noms in LIGNES_SPECIALES.items()}
    est_speciale = libelles.isin(set().union(*LIGNES_SPECIALES.values()))
    etudiants = df[~est_speciale]

    colonnes_fixes = [c for c in ["Etudiant_ID", "Matiere", "Notion"] if c in df.columns]
    questions = [c for c in df.columns if c not in config.COLONNES_REQUISES and _is_note_column(etudiants[c])]
    if not questions:
        raise ValueError("Aucune colonne de notes n'a été trouvée dans le fichier.")

    infos, renommage = [], {}
    for colonne in questions:
        nom, bareme = _split_header(colonne)
        nom = nom if nom not in renommage.values() else colonne
        renommage[colonne] = nom
        info = {"Question_ID": nom, "Note_Max": bareme}
        for role, lignes in lignes_speciales.items():
            if not lignes.empty and pd.notna(lignes[colonne].iloc[0]):
                valeur = lignes[colonne].iloc[0]
                info[role] = valeur if role != "Note_Max" or bareme is None else bareme
        infos.append(info)

    df_large = etudiants[colonnes_fixes + questions].rename(columns=renommage)
    infos = pd.DataFrame(infos).reindex(columns=["Question_ID", "Note_Max", "Notion", "Matiere"])
    return df_large, infos


def _wide_to_long(df: pd.DataFrame) -> pd.DataFrame:
    """Convertit le format large (une colonne par question) en format long avec pd.melt.

    Le numéro de ligne de l'étudiant est conservé dans l'index.

    Retour :
        DataFrame [Etudiant_ID (+ Matiere/Notion), Question_ID, Note].
    """
    colonnes_fixes = [c for c in ["Etudiant_ID", "Matiere", "Notion"] if c in df.columns]
    long = pd.melt(df, id_vars=colonnes_fixes, var_name="Question_ID", value_name="Note", ignore_index=False)
    # Remet les réponses dans l'ordre du fichier : étudiant par étudiant
    return long.sort_index(kind="stable")


def _fill_by_question(df: pd.DataFrame, infos: pd.DataFrame) -> pd.DataFrame:
    """Complète Matiere, Notion et Note_Max à partir d'une table par question.

    Les valeurs déjà présentes dans le fichier de notes sont prioritaires ;
    seules les cases vides (ou les colonnes absentes) sont complétées.
    """
    df = df.copy()
    cles = df["Question_ID"].map(_normalize)
    table = infos.assign(cle=infos["Question_ID"].map(_normalize)).drop_duplicates("cle").set_index("cle")
    for colonne in ["Matiere", "Notion", "Note_Max"]:
        if colonne not in table.columns or table[colonne].isna().all():
            continue
        valeurs = cles.map(table[colonne])
        df[colonne] = df[colonne].where(df[colonne].notna(), valeurs) if colonne in df.columns else valeurs
    return df


# ─────────────────────────────────────────────────────────────────────────────
# Notes, correspondance et informations manquantes
# ─────────────────────────────────────────────────────────────────────────────

def _clean_notes(df: pd.DataFrame) -> pd.DataFrame:
    """Vide les absences (« abs », « - ») et sépare les notes écrites « 3/4 »."""
    df = df.copy()
    notes = df["Note"]
    absences = notes.notna() & (notes.map(_normalize).isin(VALEURS_ABSENCE) | (notes.astype(str).str.strip() == "-"))
    df["Note"] = notes.where(~absences)

    fractions = df["Note"].astype(str).str.extract(NOTE_FRACTION)
    est_fraction = fractions["note"].notna()
    if est_fraction.any():
        df.loc[est_fraction, "Note"] = fractions.loc[est_fraction, "note"]
        if "Note_Max" not in df.columns:
            df["Note_Max"] = None
        sans_bareme = est_fraction & df["Note_Max"].isna()
        df.loc[sans_bareme, "Note_Max"] = fractions.loc[sans_bareme, "max"]
    return df


def _merge_mapping(df: pd.DataFrame, df_corresp: pd.DataFrame) -> pd.DataFrame:
    """Complète le fichier de notes avec le fichier de correspondance des questions.

    Les colonnes de la correspondance sont reconnues automatiquement comme
    celles du fichier de notes. Le fichier de notes reste prioritaire : seules
    les colonnes absentes et les cases vides sont complétées (par Question_ID).

    Paramètres :
        df : notes au format long.
        df_corresp : correspondance (une ligne par question).

    Retour :
        DataFrame complété ; l'index (numéros de ligne) est conservé ;
        attrs["colonnes_completees"] = colonnes absentes du fichier de notes.

    Exceptions :
        ValueError : la correspondance n'apporte ni matière, ni notion, ni barème.
    """
    corresp = _recognize_columns(df_corresp, cle="Question_ID")
    utiles = [c for c in ["Matiere", "Notion", "Note_Max"] if c in corresp.columns]
    if not utiles:
        raise ValueError(
            "Fichier de correspondance incomplet : aucune colonne Matière, Notion ou Barème n'a été reconnue."
        )
    if "Question_ID" not in df.columns:
        return df

    absentes = [c for c in utiles if c not in df.columns]
    fusion = _fill_by_question(df, corresp.dropna(subset=["Question_ID"]))
    fusion.attrs["colonnes_completees"] = absentes
    return fusion


def _estimate_missing_max(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Estime le barème des questions qui n'en ont pas : meilleure note obtenue, arrondie au-dessus.

    Retour :
        (df, avertissements)
    """
    df = df.copy()
    if "Note_Max" not in df.columns:
        df["Note_Max"] = None
    sans_bareme = df["Note_Max"].isna()
    if not sans_bareme.any():
        return df, []

    meilleures = _to_number(df.loc[sans_bareme, "Note"]).groupby(df.loc[sans_bareme, "Question_ID"]).max()
    estimes = meilleures.map(lambda note: math.ceil(note) if pd.notna(note) and note > 0 else None).dropna()
    # Valeurs brutes en texte, comme le reste de l'import (clean_data les convertit)
    df["Note_Max"] = df["Note_Max"].astype(object)
    df.loc[sans_bareme, "Note_Max"] = df.loc[sans_bareme, "Question_ID"].map(estimes.map(lambda m: str(int(m))))
    if estimes.empty:
        return df, []

    detail = ", ".join(f"{q} → {int(m)}" for q, m in estimes.items())
    return df, [{
        "ligne": None,
        "colonne": "Note_Max",
        "motif": f"avertissement : barème non indiqué, estimé d'après la meilleure note obtenue ({detail}). "
                 "Ajoutez le barème (en-tête « Q1 (/4) », ligne Barème ou fichier de correspondance) "
                 "pour un calcul exact.",
    }]


def _fill_unknown_text(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Remplit Matiere et Notion avec VALEUR_NON_RENSEIGNEE quand aucun fichier ne les donne."""
    df = df.copy()
    avertissements = []
    messages = {
        "Matiere": "matière non indiquée : toutes les questions sont regroupées dans une seule matière.",
        "Notion": "notions non indiquées : les notions à revoir ne peuvent pas être calculées. "
                  "Ajoutez une colonne ou une ligne « Notion », ou un fichier de correspondance.",
    }
    for colonne, message in messages.items():
        if colonne not in df.columns:
            df[colonne] = VALEUR_NON_RENSEIGNEE
            avertissements.append({"ligne": None, "colonne": colonne, "motif": "avertissement : " + message})
    return df, avertissements


def load_file(fichier, fichier_correspondance=None) -> pd.DataFrame:
    """Importe un fichier de notes, quelle que soit son organisation, au format long.

    Paramètres :
        fichier : fichier de notes (chemin str/Path ou UploadedFile Streamlit),
            CSV ou Excel, au format long ou large (détection automatique).
        fichier_correspondance : fichier optionnel qui donne, par question,
            la matière, la notion et/ou le barème.

    Retour :
        DataFrame brut au format long, colonnes internes de config.COLONNES_REQUISES,
        sans validation métier (faite par clean_data).
        attrs : "format", "colonnes_completees", "avertissements" (liste d'erreurs
        au format {"ligne": None, "colonne", "motif"} pour les estimations).

    Exceptions :
        ValueError : extension non acceptée, fichier vide ou illisible, aucune
            colonne de notes, correspondance sans aucune information utile.
    """
    df = _recognize_columns(_read_table(fichier))
    format_fichier = _detect_format(df)

    if format_fichier == "large":
        df_large, infos = _prepare_wide(df)
        df = _fill_by_question(_wide_to_long(df_large), infos)

    if "Note" in df.columns:
        df = _clean_notes(df)

    colonnes_completees = []
    if fichier_correspondance is not None:
        df = _merge_mapping(df, _read_table(fichier_correspondance))
        colonnes_completees = df.attrs.get("colonnes_completees", [])

    avertissements = []
    if {"Question_ID", "Note"} <= set(df.columns):
        df, avertissements = _estimate_missing_max(df)
        df, autres = _fill_unknown_text(df)
        avertissements += autres

    df.attrs["format"] = format_fichier
    df.attrs["colonnes_completees"] = colonnes_completees
    df.attrs["avertissements"] = avertissements
    return df
