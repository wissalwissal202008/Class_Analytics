"""
modules/recommendations.py – Recommandations pédagogiques de secours et validation.

Responsable : Douaa – Couche 3 (Agent IA) du projet Class Analytics.

Ce module fournit :
    - fallback_recommendations() : génère des recommandations sans LLM, à partir
      de règles Python simples et des seuils définis dans config.py.
    - validate_recommendation()  : vérifie qu'une recommandation ne contient pas
      d'information inventée (garde-fou anti-hallucination).

Dépendances :
    - config.py     : seuils SEUIL_MAITRISE et SEUIL_QUESTION_FAIBLE.
    - Aucun LLM n'est utilisé dans ce module.
"""

import logging
from typing import Any

import config

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Schéma attendu pour une recommandation
# ─────────────────────────────────────────────────────────────────────────────

REQUIRED_FIELDS: list[str] = [
    "notion",
    "matiere",
    "constat",
    "chiffre",
    "cause_possible",
    "action",
    "source",
]


# ─────────────────────────────────────────────────────────────────────────────
# Recommandations de secours (sans LLM)
# ─────────────────────────────────────────────────────────────────────────────

def fallback_recommendations(resultats: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Génère des recommandations pédagogiques sans utiliser de LLM.

    Utilise des règles Python simples basées sur :
        - Les notions dont le taux de maîtrise < config.SEUIL_MAITRISE.
        - Les questions dont le taux de réussite < config.SEUIL_QUESTION_FAIBLE.

    Les seuils sont lus depuis config.py (jamais redéfinis ici).

    Paramètre :
        resultats – dictionnaire retourné par run_analysis().

    Returns :
        Liste de recommandations au format dict, avec "source": "regles".
    """
    recommandations: list[dict[str, Any]] = []

    # ── 1. Notions à revoir ──────────────────────────────────────────────────
    notions = resultats.get("notions_a_revoir", [])
    for notion in notions:
        taux_brut = notion.get("taux_maitrise", 1.0)
        # Accepte un taux entre 0 et 1 ou entre 0 et 100
        taux = taux_brut if taux_brut <= 1.0 else taux_brut / 100.0

        if taux >= config.SEUIL_MAITRISE:
            # La notion est suffisamment maîtrisée : on ne génère pas de reco
            continue

        taux_pct = round(taux * 100, 1)
        nom_notion = notion.get("notion", "notion inconnue")
        matiere = notion.get("matiere", "matière inconnue")

        # Choix de l'action selon le niveau de maîtrise
        if taux < 0.30:
            action = (
                f"Organiser une séance de remédiation complète sur « {nom_notion} » "
                f"avec des exercices progressifs et une évaluation formative."
            )
        elif taux < 0.50:
            action = (
                f"Proposer un atelier pratique ciblé sur « {nom_notion} » "
                f"et mettre à disposition des ressources complémentaires."
            )
        else:
            action = (
                f"Prévoir une révision rapide de « {nom_notion} » "
                f"et des exercices d'entraînement supplémentaires."
            )

        reco: dict[str, Any] = {
            "notion": nom_notion,
            "matiere": matiere,
            "constat": (
                f"Le taux de maîtrise de la notion « {nom_notion} » en {matiere} "
                f"est de {taux_pct} %, ce qui est en dessous du seuil de "
                f"{round(config.SEUIL_MAITRISE * 100)} %."
            ),
            "chiffre": f"{taux_pct} %",
            "cause_possible": (
                f"Les étudiants pourraient rencontrer des difficultés à comprendre "
                f"les concepts fondamentaux de « {nom_notion} ». "
                f"Des lacunes dans les prérequis sont possibles."
            ),
            "action": action,
            "source": "regles",
        }
        recommandations.append(reco)
        logger.debug("Reco (règles) générée : notion=%s, taux=%.1f%%", nom_notion, taux_pct)

    # ── 2. Questions particulièrement faibles ────────────────────────────────
    questions = resultats.get("questions_faibles", [])
    # On collecte les notions déjà traitées pour éviter les doublons
    notions_deja_traitees: set[str] = {r["notion"] for r in recommandations}

    for question in questions:
        taux_brut = question.get("taux_reussite", 1.0)
        taux = taux_brut if taux_brut <= 1.0 else taux_brut / 100.0

        if taux >= config.SEUIL_QUESTION_FAIBLE:
            continue

        question_id = question.get("id", "?")
        nom_notion = question.get("notion", "")
        matiere = question.get("matiere", "matière inconnue")
        taux_pct = round(taux * 100, 1)

        # Si la notion est déjà couverte par une reco "notion", on ajoute juste
        # une note spécifique à la question sans dupliquer.
        reco_question: dict[str, Any] = {
            "notion": nom_notion if nom_notion else f"Question {question_id}",
            "matiere": matiere,
            "constat": (
                f"La question {question_id} présente un taux de réussite de {taux_pct} %, "
                f"nettement en dessous du seuil attendu de "
                f"{round(config.SEUIL_QUESTION_FAIBLE * 100)} %."
            ),
            "chiffre": f"{taux_pct} %",
            "cause_possible": (
                f"Les étudiants pourraient avoir du mal à mobiliser les connaissances "
                f"nécessaires pour répondre à ce type de question."
            ),
            "action": (
                f"Proposer des exercices ciblés similaires à la question {question_id} "
                f"et revoir la notion associée en cours."
            ),
            "source": "regles",
        }

        # N'ajouter que si la notion n'est pas déjà couverte
        cle_notion = reco_question["notion"]
        if cle_notion not in notions_deja_traitees:
            recommandations.append(reco_question)
            notions_deja_traitees.add(cle_notion)
            logger.debug("Reco (règles) générée pour question : id=%s, taux=%.1f%%",
                         question_id, taux_pct)

    if not recommandations:
        logger.info("Aucune recommandation de secours générée : tous les taux sont au-dessus des seuils.")

    return recommandations


# ─────────────────────────────────────────────────────────────────────────────
# Validation d'une recommandation (garde-fou anti-hallucination)
# ─────────────────────────────────────────────────────────────────────────────

def validate_recommendation(
    reco: dict[str, Any],
    resultats: dict[str, Any],
) -> bool:
    """
    Vérifie qu'une recommandation est valide et ne contient pas d'information inventée.

    Contrôles effectués :
        1. Présence de tous les champs obligatoires.
        2. Aucun champ obligatoire n'est vide ou None.
        3. La notion citée existe dans les résultats (notions_a_revoir OU questions_faibles).
        4. La matière citée correspond aux données disponibles.
        5. Le chiffre annoncé se retrouve dans les données numériques des résultats.

    Paramètres :
        reco      – dict représentant une recommandation à valider.
        resultats – dict retourné par run_analysis().

    Returns :
        True  si la recommandation est valide.
        False si un contrôle échoue (un log WARNING est émis pour chaque échec).
    """

    # ── Contrôle 1 : champs obligatoires présents ────────────────────────────
    for field in REQUIRED_FIELDS:
        if field not in reco:
            logger.warning("validate_recommendation : champ manquant '%s'.", field)
            return False
        if reco[field] is None or str(reco[field]).strip() == "":
            logger.warning("validate_recommendation : champ vide '%s'.", field)
            return False

    notion_citee = str(reco["notion"]).strip()
    matiere_citee = str(reco["matiere"]).strip()
    chiffre_cite = str(reco["chiffre"]).strip()

    # ── Construction des index à partir des résultats ────────────────────────
    notions_connues: list[dict[str, Any]] = resultats.get("notions_a_revoir", [])
    questions_connues: list[dict[str, Any]] = resultats.get("questions_faibles", [])
    matieres_connues: list[dict[str, Any]] = resultats.get("matieres", [])

    # Ensemble des notions valides (insensible à la casse)
    notions_valides: set[str] = {
        str(n.get("notion", "")).strip().lower()
        for n in notions_connues
        if n.get("notion")
    }
    # On ajoute aussi les notions associées aux questions faibles
    notions_valides |= {
        str(q.get("notion", "")).strip().lower()
        for q in questions_connues
        if q.get("notion")
    }

    # Ensemble des matières valides
    matieres_valides: set[str] = {
        str(m.get("matiere", "")).strip().lower()
        for m in matieres_connues
        if m.get("matiere")
    }
    # On enrichit avec les matières présentes dans les notions et questions
    matieres_valides |= {
        str(n.get("matiere", "")).strip().lower()
        for n in notions_connues
        if n.get("matiere")
    }
    matieres_valides |= {
        str(q.get("matiere", "")).strip().lower()
        for q in questions_connues
        if q.get("matiere")
    }

    # ── Contrôle 2 : la notion existe dans les données ───────────────────────
    if notions_valides and notion_citee.lower() not in notions_valides:
        logger.warning(
            "validate_recommendation : notion '%s' absente des résultats. "
            "Notions disponibles : %s",
            notion_citee,
            notions_valides,
        )
        return False

    # ── Contrôle 3 : la matière correspond aux données ───────────────────────
    if matieres_valides and matiere_citee.lower() not in matieres_valides:
        logger.warning(
            "validate_recommendation : matière '%s' absente des résultats. "
            "Matières disponibles : %s",
            matiere_citee,
            matieres_valides,
        )
        return False

    # ── Contrôle 4 : le chiffre se retrouve dans les données numériques ──────
    # On extrait le nombre du chiffre cité (ex. "32 %" → 32.0)
    chiffre_num = _extraire_nombre(chiffre_cite)
    if chiffre_num is not None:
        if not _chiffre_dans_resultats(chiffre_num, resultats):
            logger.warning(
                "validate_recommendation : le chiffre '%s' (%.1f) ne se retrouve "
                "pas dans les résultats disponibles.",
                chiffre_cite,
                chiffre_num,
            )
            return False

    logger.debug("validate_recommendation : recommandation valide pour notion='%s'.", notion_citee)
    return True


# ─────────────────────────────────────────────────────────────────────────────
# Fonctions utilitaires internes
# ─────────────────────────────────────────────────────────────────────────────

def _extraire_nombre(chaine: str) -> float | None:
    """
    Extrait la première valeur numérique d'une chaîne.
    Exemple : "32 %" → 32.0,  "0.32" → 0.32
    Retourne None si aucun nombre n'est trouvé.
    """
    import re
    # Cherche un nombre décimal ou entier dans la chaîne
    match = re.search(r"(\d+(?:[.,]\d+)?)", chaine.replace(",", "."))
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


def _chiffre_dans_resultats(valeur: float, resultats: dict[str, Any]) -> bool:
    """
    Vérifie qu'une valeur numérique se retrouve (approximativement) dans les
    données agrégées des résultats.

    La comparaison est arrondie à ±0.6 pour tolérer les conversions
    de format (ex. 0.32 ↔ 32 %).
    """
    TOLERANCE = 0.6

    def _valeurs_numeriques(obj: Any) -> list[float]:
        """Parcourt récursivement un objet et collecte toutes les valeurs numériques."""
        nums: list[float] = []
        if isinstance(obj, (int, float)):
            nums.append(float(obj))
        elif isinstance(obj, dict):
            for v in obj.values():
                nums.extend(_valeurs_numeriques(v))
        elif isinstance(obj, (list, tuple)):
            for item in obj:
                nums.extend(_valeurs_numeriques(item))
        return nums

    toutes_valeurs = _valeurs_numeriques(resultats)

    for v in toutes_valeurs:
        # Comparaison directe
        if abs(v - valeur) <= TOLERANCE:
            return True
        # Comparaison après conversion pourcentage ↔ décimal
        if abs(v * 100 - valeur) <= TOLERANCE:
            return True
        if abs(v / 100 - valeur) <= TOLERANCE:
            return True

    return False
