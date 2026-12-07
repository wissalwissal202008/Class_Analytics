"""Génération du jeu de données de démonstration de Class Analytics.

Usage (depuis la racine du projet) :
    python data/generate_dataset.py

Le script est reproductible (np.random.seed(42)) et écrit dans le dossier data/ :
    - sample_data.csv              format long complet (séparateur ",", UTF-8)
    - sample_data.xlsx             même contenu au format Excel
    - sample_data_large.xlsx       mêmes notes au format large (une colonne par question)
    - correspondance_questions.csv Q01 à Q18 avec Matiere, Notion, Note_Max
    - README_dataset.md            valeurs de référence pour vérifier les calculs

La notion « Boucles » (Python) est volontairement faible : c'est la seule
notion dont le taux de maîtrise est sous le seuil.

Les valeurs de référence sont calculées ici directement avec pandas,
sans utiliser les modules du projet, pour servir de contrôle indépendant.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Permet d'importer config.py situé à la racine du projet
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
import config  # noqa: E402

DOSSIER_DATA = Path(__file__).resolve().parent

NB_ETUDIANTS = 40

# Matière -> liste de notions (2 questions par notion)
PROGRAMME = {
    "Python": ["Variables", "Boucles", "Fonctions"],
    "Mathématiques": ["Fractions", "Équations", "Probabilités"],
    "Bases de données": ["Modélisation", "Requêtes SQL", "Jointures"],
}

# Note_Max de chaque question, dans l'ordre Q01 à Q18 (entre 2 et 5)
NOTES_MAX = [4, 3, 5, 4, 2, 5, 3, 4, 5, 2, 4, 3, 4, 5, 3, 2, 4, 5]

# Décalage de difficulté par notion (négatif = plus difficile)
DIFFICULTE = {"Boucles": -0.29, "Probabilités": -0.10, "Jointures": -0.08}

# Bornes visées pour les taux de maîtrise (section 7 du cahier des charges)
MAITRISE_BOUCLES = (0.20, 0.35)
MAITRISE_AUTRES_MIN = 0.55


def build_questions() -> pd.DataFrame:
    """Construit la table de correspondance des 18 questions.

    Retour :
        DataFrame [Question_ID, Matiere, Notion, Note_Max].
    """
    lignes = []
    for matiere, notions in PROGRAMME.items():
        for notion in notions:
            for _ in range(2):
                lignes.append({"Matiere": matiere, "Notion": notion})
    questions = pd.DataFrame(lignes)
    questions.insert(0, "Question_ID", [f"Q{i:02d}" for i in range(1, len(questions) + 1)])
    questions["Note_Max"] = NOTES_MAX
    return questions


def build_long_data(questions: pd.DataFrame) -> pd.DataFrame:
    """Génère les notes de tous les étudiants au format long.

    Taux visé = niveau de l'étudiant + difficulté de la notion + bruit,
    puis la note est arrondie au pas de 0,5 et bornée entre 0 et Note_Max.

    Paramètres :
        questions : table de correspondance des questions.

    Retour :
        DataFrame au format long [Etudiant_ID, Matiere, Question_ID, Notion, Note, Note_Max].
    """
    etudiants = pd.DataFrame({
        "Etudiant_ID": [f"E{i:03d}" for i in range(1, NB_ETUDIANTS + 1)],
        "Niveau": np.random.normal(0.68, 0.12, NB_ETUDIANTS),
    })

    # Produit cartésien étudiants × questions
    df = etudiants.merge(questions, how="cross")
    decalage = df["Notion"].map(DIFFICULTE).fillna(0.0)
    bruit = np.random.normal(0.0, 0.15, len(df))
    taux = (df["Niveau"] + decalage + bruit).clip(0, 1)

    # Note au pas de 0,5
    df["Note"] = (np.round(taux * df["Note_Max"] * 2) / 2).clip(0, df["Note_Max"])
    df["Note_Max"] = df["Note_Max"].astype(float)
    return df[config.COLONNES_REQUISES]


def to_wide(df: pd.DataFrame) -> pd.DataFrame:
    """Convertit le format long en format large (une colonne par question)."""
    large = df.pivot(index="Etudiant_ID", columns="Question_ID", values="Note")
    large.columns.name = None
    return large.reset_index()


def compute_reference(df: pd.DataFrame) -> dict:
    """Calcule les valeurs de référence selon les règles du projet.

    Paramètres :
        df : données au format long.

    Retour :
        dictionnaire avec les moyennes, les taux par notion, par matière et par question.
    """
    df = df.assign(Reussi=df["Note"] / df["Note_Max"] >= config.SEUIL_REUSSITE)

    # Moyenne de chaque étudiant (/20)
    somme = df.groupby("Etudiant_ID")[["Note", "Note_Max"]].sum()
    moyennes = (somme["Note"] / somme["Note_Max"] * 20).round(2)

    # Par matière : moyenne des moyennes des étudiants sur la matière seule
    somme_mat = df.groupby(["Matiere", "Etudiant_ID"])[["Note", "Note_Max"]].sum()
    moy_mat = (somme_mat["Note"] / somme_mat["Note_Max"] * 20).round(2)
    par_matiere = pd.DataFrame({
        "Moyenne": moy_mat.groupby("Matiere").mean().round(2),
        "Taux_reussite": (moy_mat >= config.SEUIL_ADMIS).groupby("Matiere").mean().round(4),
    }).sort_values("Moyenne")

    notions = (
        df.groupby(["Matiere", "Notion"], sort=False)
        .agg(Taux_maitrise=("Reussi", "mean"), Nb_questions=("Question_ID", "nunique"))
        .round({"Taux_maitrise": 4})
    )
    par_question = (
        df.groupby(["Question_ID", "Matiere", "Notion"])["Reussi"].mean().round(4)
        .rename("Taux_reussite").reset_index()
        .sort_values(["Taux_reussite", "Question_ID"])
    )
    return {
        "moyennes": moyennes,
        "par_matiere": par_matiere,
        "notions": notions,
        "par_question": par_question,
    }


def check_reference(ref: dict) -> None:
    """Vérifie que Boucles est bien la seule notion à revoir, dans les bornes visées."""
    taux = ref["notions"]["Taux_maitrise"]
    boucles = taux[("Python", "Boucles")]
    autres = taux.drop(("Python", "Boucles"))
    if not MAITRISE_BOUCLES[0] <= boucles <= MAITRISE_BOUCLES[1]:
        raise RuntimeError(f"Taux de maîtrise de Boucles hors bornes : {boucles:.2%}")
    if (autres <= MAITRISE_AUTRES_MIN).any():
        raise RuntimeError(f"Notion(s) trop faible(s) :\n{autres[autres <= MAITRISE_AUTRES_MIN]}")


def write_readme(df: pd.DataFrame, ref: dict) -> None:
    """Écrit README_dataset.md avec les valeurs de référence."""
    moyennes = ref["moyennes"]
    taux_admis = (moyennes >= config.SEUIL_ADMIS).mean()
    notions = ref["notions"].reset_index()
    a_revoir = notions[notions["Taux_maitrise"] < config.SEUIL_MAITRISE]

    lignes = [
        "# Jeu de données de démonstration",
        "",
        "Généré par `python data/generate_dataset.py` (graine `np.random.seed(42)`).",
        "Données fictives : aucune donnée personnelle réelle.",
        "",
        "## Fichiers",
        "",
        "| Fichier | Contenu |",
        "|---|---|",
        f"| `sample_data.csv` | format long, séparateur `,`, UTF-8, {len(df)} lignes de données |",
        "| `sample_data.xlsx` | même contenu au format Excel |",
        f"| `sample_data_large.xlsx` | format large : {df['Etudiant_ID'].nunique()} lignes, "
        f"`Etudiant_ID` + {df['Question_ID'].nunique()} colonnes Q01 à Q18 |",
        "| `correspondance_questions.csv` | Question_ID, Matiere, Notion, Note_Max |",
        "",
        "## Valeurs générales",
        "",
        f"- Nombre de lignes (format long) : **{len(df)}**",
        f"- Nombre d'étudiants : **{df['Etudiant_ID'].nunique()}**",
        f"- Nombre de questions : **{df['Question_ID'].nunique()}**",
        f"- Moyenne de la classe : **{round(moyennes.mean(), 2)} / 20**",
        f"- Médiane : **{round(moyennes.median(), 2)}**",
        f"- Minimum : **{moyennes.min()}** ; maximum : **{moyennes.max()}**",
        f"- Taux de réussite (moyenne ≥ {config.SEUIL_ADMIS}) : **{round(taux_admis, 4)}**",
        "",
        "## Par matière",
        "",
        "| Matière | Moyenne /20 | Taux de réussite |",
        "|---|---|---|",
    ]
    for matiere, ligne in ref["par_matiere"].iterrows():
        lignes.append(f"| {matiere} | {ligne['Moyenne']} | {ligne['Taux_reussite']} |")

    lignes += [
        "",
        f"## Taux de maîtrise par notion (seuil : {config.SEUIL_MAITRISE})",
        "",
        "| Matière | Notion | Taux de maîtrise | Nb questions | À revoir |",
        "|---|---|---|---|---|",
    ]
    for _, ligne in notions.iterrows():
        revoir = "**oui**" if ligne["Taux_maitrise"] < config.SEUIL_MAITRISE else "non"
        lignes.append(
            f"| {ligne['Matiere']} | {ligne['Notion']} | {ligne['Taux_maitrise']} "
            f"| {ligne['Nb_questions']} | {revoir} |"
        )

    lignes += [
        "",
        "## Notion attendue « à revoir »",
        "",
    ]
    for _, ligne in a_revoir.iterrows():
        lignes.append(
            f"- **{ligne['Notion']}** ({ligne['Matiere']}) : taux de maîtrise "
            f"{ligne['Taux_maitrise']}, {ligne['Nb_questions']} questions "
            f"→ difficulté collective."
        )

    lignes += [
        "",
        f"## Les {config.NB_QUESTIONS_FAIBLES} questions les moins réussies",
        "",
        "| Question | Matière | Notion | Taux de réussite |",
        "|---|---|---|---|",
    ]
    for _, ligne in ref["par_question"].head(config.NB_QUESTIONS_FAIBLES).iterrows():
        lignes.append(
            f"| {ligne['Question_ID']} | {ligne['Matiere']} | {ligne['Notion']} | {ligne['Taux_reussite']} |"
        )
    lignes.append("")

    (DOSSIER_DATA / "README_dataset.md").write_text("\n".join(lignes), encoding="utf-8")


def main() -> None:
    """Génère tous les fichiers de démonstration."""
    np.random.seed(42)

    questions = build_questions()
    df = build_long_data(questions)
    ref = compute_reference(df)
    check_reference(ref)

    df.to_csv(DOSSIER_DATA / "sample_data.csv", index=False, encoding="utf-8")
    df.to_excel(DOSSIER_DATA / "sample_data.xlsx", index=False, engine="openpyxl")
    to_wide(df).to_excel(DOSSIER_DATA / "sample_data_large.xlsx", index=False, engine="openpyxl")
    questions.to_csv(DOSSIER_DATA / "correspondance_questions.csv", index=False, encoding="utf-8")
    write_readme(df, ref)

    print(f"{len(df)} lignes générées dans {DOSSIER_DATA}")
    print(ref["notions"].to_string())


if __name__ == "__main__":
    main()
