"""
modules/statistics_stub.py – STUB du module statistics de Wissal.

⚠️  Ce fichier est un STUB d'interface uniquement.
    Il simule les fonctions que Wissal a développées afin de permettre
    à la partie Agent IA (Douaa) de fonctionner de manière autonome.

    Lorsque le vrai module de Wissal sera disponible, remplacer cet import :
        from modules.statistics_stub import general_stats
    par :
        from modules.statistics import general_stats
"""

from typing import Any


def general_stats(resultats: dict[str, Any]) -> dict[str, Any]:
    """
    Retourne les statistiques générales de la classe.
    Les données proviennent du dictionnaire retourné par run_analysis().
    """
    return resultats.get("statistiques_generales", {})
