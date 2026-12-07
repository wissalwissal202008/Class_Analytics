"""Statistiques générales de la classe (couche 1 : Données).

Attention : ce module porte le nom d'un module standard de Python.
Toujours l'importer en absolu : from modules import statistics as stats

Règles :
    - moyenne d'un étudiant (/20) = somme de ses Note / somme de ses Note_Max × 20,
      arrondie à 2 décimales ;
    - étudiant admis si sa moyenne (arrondie) >= SEUIL_ADMIS ;
    - les statistiques de la classe sont calculées sur ces moyennes.
"""

import pandas as pd

import config


def student_averages(df: pd.DataFrame) -> pd.DataFrame:
    """Calcule la moyenne sur 20 de chaque étudiant.

    Paramètres :
        df : données propres (sortie de clean_data).

    Retour :
        DataFrame [Etudiant_ID, Moyenne, Admis], trié par Etudiant_ID.
    """
    sommes = df.groupby("Etudiant_ID", as_index=False)[["Note", "Note_Max"]].sum()
    sommes["Moyenne"] = (sommes["Note"] / sommes["Note_Max"] * 20).round(2)
    sommes["Admis"] = (sommes["Moyenne"] >= config.SEUIL_ADMIS).astype(bool)
    return sommes[["Etudiant_ID", "Moyenne", "Admis"]].sort_values("Etudiant_ID").reset_index(drop=True)


def general_stats(df: pd.DataFrame) -> dict:
    """Calcule les statistiques générales de la classe.

    Paramètres :
        df : données propres (sortie de clean_data).

    Retour :
        dict avec les clés nb_etudiants, moyenne_classe, mediane, min, max
        (sur 20, 2 décimales), taux_reussite (part des admis) et taux_echec
        (= 1 − taux_reussite), en fractions à 4 décimales.
    """
    moyennes = student_averages(df)
    notes = moyennes["Moyenne"]
    taux_reussite = round(float(moyennes["Admis"].mean()), 4)
    return {
        "nb_etudiants": int(len(moyennes)),
        "moyenne_classe": round(float(notes.mean()), 2),
        "mediane": round(float(notes.median()), 2),
        "min": float(notes.min()),
        "max": float(notes.max()),
        "taux_reussite": taux_reussite,
        "taux_echec": round(1 - taux_reussite, 4),
    }
