"""Agent fictif pour l'interface (Aya).

Imite ``agent.generate_recommendations`` et ``agent.ask_agent`` (branche
``douaa/agent-ia``) avec leurs signatures et leur format de sortie, sans
appeler de LLM.

``app.py`` l'utilise :
    - tant que ``modules/agent.py`` n'est pas fusionné ou ne peut pas être importé ;
    - si la variable d'environnement ``CLASS_ANALYTICS_MAQUETTE=1`` est définie
      (tests de l'interface : aucun appel au LLM pendant les tests).
"""

from __future__ import annotations

import pandas as pd


def _notions(resultats: dict) -> list[dict]:
    notions = resultats.get("notions_a_revoir")
    if isinstance(notions, pd.DataFrame):
        return notions.to_dict("records")
    return list(notions or [])


def generate_recommendations(resultats: dict, client=None) -> list[dict]:
    """Une recommandation fictive par notion à revoir, au format de Douaa."""
    recommandations = []
    for notion in _notions(resultats):
        taux = round(notion["Taux_maitrise"] * 100, 1)
        recommandations.append(
            {
                "notion": notion["Notion"],
                "matiere": notion.get("Matiere", ""),
                "constat": (
                    f"Le taux de maîtrise de la notion « {notion['Notion']} » est de "
                    f"{taux} %."
                ),
                "chiffre": f"{taux} %",
                "cause_possible": "(Texte fictif : l'agent n'est pas encore branché.)",
                "action": "(Texte fictif) Séance de révision ciblée et exercices courts.",
                "source": "maquette",
            }
        )
    return recommandations


def ask_agent(question: str, resultats: dict, historique=None, client=None) -> str:
    """Réponse fictive qui cite uniquement des chiffres présents dans les résultats."""
    notions = _notions(resultats)
    if not notions:
        return "(Réponse fictive) Aucune notion n'est sous le seuil de maîtrise."
    plus_faible = min(notions, key=lambda n: n["Taux_maitrise"])
    return (
        "(Réponse fictive : l'agent n'est pas encore branché.) "
        f"La notion la plus faible est « {plus_faible['Notion']} » avec "
        f"{plus_faible['Taux_maitrise']:.0%} de maîtrise."
    )
