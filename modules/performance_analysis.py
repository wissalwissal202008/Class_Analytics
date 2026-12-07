"""Analyse des performances par matière, question et notion (couche 2 : Analyse).

Règles :
    - une réponse est réussie si Taux = Note / Note_Max >= SEUIL_REUSSITE ;
    - taux de réussite d'une question = part des étudiants ayant réussi la question ;
    - taux de maîtrise d'une notion = part des réponses réussies sur ses questions ;
    - une notion est identifiée par le couple (Matiere, Notion).
Les taux sont des fractions entre 0 et 1 (4 décimales), les moyennes sur 20 (2 décimales).
"""

import pandas as pd

import config
from modules.import_data import VALEUR_NON_RENSEIGNEE

COLONNES_NOTIONS = ["Notion", "Matiere", "Taux_maitrise", "Nb_questions", "Difficulte_collective"]


def _with_success(df: pd.DataFrame) -> pd.DataFrame:
    """Ajoute la colonne Reussi (bool) ; calcule Taux s'il est absent."""
    taux = df["Taux"] if "Taux" in df.columns else df["Note"] / df["Note_Max"]
    return df.assign(Reussi=taux >= config.SEUIL_REUSSITE)


def by_subject(df: pd.DataFrame) -> pd.DataFrame:
    """Calcule la moyenne et le taux de réussite de chaque matière.

    La moyenne d'une matière est la moyenne des moyennes des étudiants
    calculées sur cette matière seule (sur 20, arrondies à 2 décimales).

    Paramètres :
        df : données propres (sortie de clean_data).

    Retour :
        DataFrame [Matiere, Moyenne, Taux_reussite], trié par Moyenne croissante.
    """
    sommes = df.groupby(["Matiere", "Etudiant_ID"], as_index=False)[["Note", "Note_Max"]].sum()
    sommes["Moyenne"] = (sommes["Note"] / sommes["Note_Max"] * 20).round(2)
    sommes["Admis"] = sommes["Moyenne"] >= config.SEUIL_ADMIS

    resultat = sommes.groupby("Matiere", as_index=False).agg(
        Moyenne=("Moyenne", "mean"), Taux_reussite=("Admis", "mean")
    )
    resultat = resultat.round({"Moyenne": 2, "Taux_reussite": 4})
    return resultat.sort_values(["Moyenne", "Matiere"]).reset_index(drop=True)


def weakest_questions(df: pd.DataFrame, n: int = config.NB_QUESTIONS_FAIBLES) -> pd.DataFrame:
    """Renvoie les questions les moins réussies.

    Paramètres :
        df : données propres (sortie de clean_data).
        n : nombre maximal de questions renvoyées.

    Retour :
        DataFrame [Question_ID, Matiere, Notion, Taux_reussite], trié par
        Taux_reussite croissant (puis Question_ID en cas d'égalité), n lignes au maximum.
    """
    questions = (
        _with_success(df)
        .groupby(["Question_ID", "Matiere", "Notion"], as_index=False)
        .agg(Taux_reussite=("Reussi", "mean"))
    )
    questions["Taux_reussite"] = questions["Taux_reussite"].round(4)
    questions = questions.sort_values(["Taux_reussite", "Question_ID"])
    return questions.head(n).reset_index(drop=True)


def notions_to_review(df: pd.DataFrame) -> pd.DataFrame:
    """Renvoie les notions à revoir (Taux_maitrise < SEUIL_MAITRISE).

    Difficulte_collective est vraie si la notion est à revoir et porte sur
    au moins MIN_QUESTIONS_DIFFICULTE questions.

    Paramètres :
        df : données propres (sortie de clean_data).

    Retour :
        DataFrame [Notion, Matiere, Taux_maitrise, Nb_questions,
        Difficulte_collective], trié par Taux_maitrise croissant ;
        vide (avec ces colonnes) si aucune notion n'est à revoir.
    """
    notions = (
        _with_success(df)
        .groupby(["Matiere", "Notion"], as_index=False)
        .agg(Taux_maitrise=("Reussi", "mean"), Nb_questions=("Question_ID", "nunique"))
    )
    # Le filtre utilise le taux exact, l'arrondi ne sert qu'à l'affichage
    # Une notion « Non renseignée » n'est pas une vraie notion : elle n'est jamais signalée
    connue = notions["Notion"] != VALEUR_NON_RENSEIGNEE
    a_revoir = notions[connue & (notions["Taux_maitrise"] < config.SEUIL_MAITRISE)].copy()
    a_revoir["Taux_maitrise"] = a_revoir["Taux_maitrise"].round(4)
    a_revoir["Nb_questions"] = a_revoir["Nb_questions"].astype(int)
    a_revoir["Difficulte_collective"] = (a_revoir["Nb_questions"] >= config.MIN_QUESTIONS_DIFFICULTE).astype(bool)
    a_revoir = a_revoir.sort_values(["Taux_maitrise", "Matiere", "Notion"])
    return a_revoir[COLONNES_NOTIONS].reset_index(drop=True)


def question_details(df: pd.DataFrame, question_id: str) -> dict:
    """Renvoie le détail d'une question.

    Paramètres :
        df : données propres (sortie de clean_data).
        question_id : identifiant de la question, ex. « Q04 ».

    Retour :
        dict avec les clés question_id, matiere, notion, note_max,
        taux_reussite, taux_moyen (moyenne des Taux) et nb_reponses.

    Exceptions :
        ValueError : la question n'existe pas dans les données.
    """
    reponses = _with_success(df[df["Question_ID"] == question_id])
    if reponses.empty:
        raise ValueError(f"La question « {question_id} » n'existe pas dans les données.")
    premiere = reponses.iloc[0]
    taux = reponses["Note"] / reponses["Note_Max"]
    return {
        "question_id": question_id,
        "matiere": premiere["Matiere"],
        "notion": premiere["Notion"],
        "note_max": float(premiere["Note_Max"]),
        "taux_reussite": round(float(reponses["Reussi"].mean()), 4),
        "taux_moyen": round(float(taux.mean()), 4),
        "nb_reponses": int(len(reponses)),
    }
