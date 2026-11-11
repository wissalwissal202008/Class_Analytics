"""
modules/performance_analysis_stub.py – STUB du module performance_analysis de Wissal.

⚠️  Ce fichier est un STUB d'interface uniquement.
    Il simule les fonctions que Wissal a développées afin de permettre
    à la partie Agent IA (Douaa) de fonctionner de manière autonome.

    Lorsque le vrai module de Wissal sera disponible, remplacer cet import :
        from modules.performance_analysis_stub import by_subject
    par :
        from modules.performance_analysis import by_subject
"""

from typing import Any


def by_subject(resultats: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Retourne les moyennes et taux de réussite par matière.
    Les données proviennent du dictionnaire retourné par run_analysis().
    """
    return resultats.get("matieres", [])


def weakest_questions(resultats: dict[str, Any], n: int = 5) -> list[dict[str, Any]]:
    """
    Retourne les n questions les moins réussies.
    Les données proviennent du dictionnaire retourné par run_analysis().
    """
    questions = resultats.get("questions_faibles", [])
    return questions[:n]


def notions_to_review(resultats: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Retourne les notions dont le taux de maîtrise est sous le seuil.
    Les données proviennent du dictionnaire retourné par run_analysis().
    """
    return resultats.get("notions_a_revoir", [])


def question_details(resultats: dict[str, Any], question_id: str) -> dict[str, Any] | None:
    """
    Retourne les informations détaillées d'une question spécifique.
    Les données proviennent du dictionnaire retourné par run_analysis().
    """
    questions = resultats.get("questions_faibles", [])
    for q in questions:
        if str(q.get("id", "")) == str(question_id):
            return q
    return None
