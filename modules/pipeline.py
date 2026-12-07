"""Pipeline d'analyse (couche 4) : enchaîne les couches Données et Analyse.

run_analysis() est le point d'entrée unique pour l'interface (Aya) et
l'agent (Douaa). Il ne lève jamais d'exception pour un fichier rejeté :
il renvoie alors un résultat avec "statut": "erreur".
"""

import pandas as pd

from modules import performance_analysis as perf
from modules import statistics as stats
from modules.data_cleaning import clean_data
from modules.import_data import load_file

CLES_ANALYSE = ["df_propre", "stats_generales", "moyennes_etudiants", "par_matiere",
                "questions_faibles", "notions_a_revoir"]


def _error_result(erreurs: list[dict], lignes_rejetees: int) -> dict:
    """Construit le résultat renvoyé quand aucune analyse n'est possible."""
    resultat = {
        "statut": "erreur",
        "resume_import": {"lignes_acceptees": 0, "lignes_rejetees": lignes_rejetees},
        "erreurs": erreurs,
    }
    resultat.update({cle: None for cle in CLES_ANALYSE})
    return resultat


def run_analysis(fichier, fichier_correspondance=None) -> dict:
    """Importe, nettoie et analyse un fichier de notes.

    Paramètres :
        fichier : fichier de notes (chemin str/Path ou UploadedFile Streamlit).
        fichier_correspondance : fichier de correspondance des questions
            (optionnel : matière, notion et/ou barème de chaque question).

    Retour :
        dict avec les clés statut, resume_import, erreurs, df_propre,
        stats_generales, moyennes_etudiants, par_matiere, questions_faibles,
        notions_a_revoir. Si le fichier est rejeté ou si aucune ligne n'est
        valide : statut = "erreur" et les clés d'analyse valent None.
        "erreurs" commence par les avertissements de l'import (ligne = None,
        motif commençant par « avertissement : »), puis une erreur par ligne
        rejetée ; lignes_rejetees ne compte que ces dernières.
        df_propre ne doit jamais être envoyé au LLM.
    """
    try:
        df_brut = load_file(fichier, fichier_correspondance)
        avertissements = df_brut.attrs.get("avertissements", [])
        df_propre, erreurs = clean_data(df_brut)
    except ValueError as erreur:
        return _error_result([{"ligne": None, "colonne": None, "motif": str(erreur)}], lignes_rejetees=0)

    if df_propre.empty:
        message = {"ligne": None, "colonne": None, "motif": "Aucune ligne valide dans le fichier."}
        return _error_result(avertissements + erreurs + [message], lignes_rejetees=len(erreurs))

    return {
        "statut": "ok",
        "resume_import": {"lignes_acceptees": len(df_propre), "lignes_rejetees": len(erreurs)},
        "erreurs": avertissements + erreurs,
        "df_propre": df_propre,
        "stats_generales": stats.general_stats(df_propre),
        "moyennes_etudiants": stats.student_averages(df_propre),
        "par_matiere": perf.by_subject(df_propre),
        "questions_faibles": perf.weakest_questions(df_propre),
        "notions_a_revoir": perf.notions_to_review(df_propre),
    }
