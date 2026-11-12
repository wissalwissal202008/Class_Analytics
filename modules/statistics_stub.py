"""
modules/statistics_stub.py – STUB du module statistics de Wissal.

⚠️  Ce fichier est un STUB d'interface uniquement.
    Il simule les fonctions que Wissal a développées.

    Lors de la fusion, remplacer :
        from modules import statistics          (ce stub)
    par :
        from modules import statistics          (vrai module de Wissal)

Interface réelle (CDC 4.4.6) :
    - Prend en entrée : df_propre (pandas.DataFrame)
    - Retourne       : dict de statistiques générales
    - Colonnes DF    : Notion, Matiere, Taux_maitrise, Question_ID, Taux_reussite
"""

from typing import Any


def general_stats(df: Any) -> dict[str, Any]:
    """
    Simule statistics.general_stats(df_propre).

    Paramètre :
        df – pandas.DataFrame (ou dict en mode test contenant la clé "_stats").

    Retourne :
        dict de statistiques générales (nb_etudiants, moyenne_generale, etc.)
    """
    # Mode test : df est un dict avec une clé "_stats"
    if isinstance(df, dict):
        return df.get("_stats", {})

    # Mode production : df est un vrai pandas.DataFrame
    # Le vrai module de Wissal calcule ici les statistiques
    if hasattr(df, "to_dict"):
        # Simulé – retourner un dict minimal
        return {}

    return {}
