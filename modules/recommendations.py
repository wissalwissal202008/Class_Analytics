"""
modules/recommendations.py – Recommandations pédagogiques de secours et validation.

Responsable : Douaa – Couche 3 (Agent IA) du projet Class Analytics.

Corrections CDC 4.4.6 :
    - Clés résultats : stats_generales (au lieu de statistiques_generales),
                       par_matiere (au lieu de matieres).
    - Colonnes DataFrames Wissal en majuscules : Notion, Matiere,
      Taux_maitrise, Question_ID, Taux_reussite.
    - Accès aux champs avec fallback majuscule/minuscule pour compatibilité.
"""

import logging
import re
from typing import Any

import config

logger = logging.getLogger(__name__)

REQUIRED_FIELDS: list[str] = [
    "notion", "matiere", "constat", "chiffre",
    "cause_possible", "action", "source",
]


# ─────────────────────────────────────────────────────────────────────────────
# Utilitaire interne : accès insensible à la casse
# ─────────────────────────────────────────────────────────────────────────────

def _get(d: dict, *keys: str, default: Any = None) -> Any:
    """
    Récupère une valeur dans un dict en essayant plusieurs variantes de clé.
    Gère les colonnes Wissal en majuscules ET les clés tests en minuscules.

    Exemple : _get(notion, "notion", "Notion") → fonctionne dans les deux cas.
    """
    for k in keys:
        if k in d:
            return d[k]
    return default


# ─────────────────────────────────────────────────────────────────────────────
# Recommandations de secours (sans LLM)
# ─────────────────────────────────────────────────────────────────────────────

def fallback_recommendations(resultats: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Génère des recommandations pédagogiques sans utiliser de LLM.

    Compatible avec les colonnes Wissal (majuscules) et les tests (minuscules).
    Seuils lus depuis config.py (SEUIL_MAITRISE = 0.5 selon CDC).

    Paramètre :
        resultats – dict retourné par run_analysis().

    Returns :
        Liste de recommandations avec "source": "regles".
    """
    recommandations: list[dict[str, Any]] = []

    # ── 1. Notions à revoir ──────────────────────────────────────────────────
    notions_raw = resultats.get("notions_a_revoir", [])
    # Convertir DataFrame si nécessaire
    notions = notions_raw.to_dict("records") if hasattr(notions_raw, "to_dict") else notions_raw

    for notion in notions:
        # Accès insensible à la casse (Wissal = majuscules, tests = minuscules)
        taux_brut = _get(notion, "Taux_maitrise", "taux_maitrise", default=1.0)
        taux = taux_brut if taux_brut <= 1.0 else taux_brut / 100.0

        if taux >= config.SEUIL_MAITRISE:
            continue

        taux_pct = round(taux * 100)
        nom_notion = _get(notion, "Notion", "notion", default="notion inconnue")
        matiere = _get(notion, "Matiere", "matiere", default="matière inconnue")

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
                f"Le taux de maîtrise de la notion « {nom_notion} »"
                f" en {matiere}" if matiere != "Non renseignée" else
                f"Le taux de maîtrise de la notion « {nom_notion} »"
            ) + (
                f" est de {taux_pct} %, en dessous du seuil de "
                f"{round(config.SEUIL_MAITRISE * 100)} %."
            ),
            "chiffre": f"{taux_pct} %",
            "cause_possible": (
                f"Les étudiants pourraient rencontrer des difficultés à comprendre "
                f"les concepts fondamentaux de « {nom_notion} »."
            ),
            "action": action,
            "source": "regles",
        }
        recommandations.append(reco)
        logger.debug("Reco (règles) : notion=%s, taux=%.1f%%", nom_notion, taux_pct)

    # ── 2. Questions particulièrement faibles ────────────────────────────────
    questions_raw = resultats.get("questions_faibles", [])
    questions = questions_raw.to_dict("records") if hasattr(questions_raw, "to_dict") else questions_raw

    notions_deja_traitees: set[str] = {r["notion"] for r in recommandations}

    for question in questions:
        taux_brut = _get(question, "Taux_reussite", "taux_reussite", default=1.0)
        taux = taux_brut if taux_brut <= 1.0 else taux_brut / 100.0

        if taux >= config.SEUIL_QUESTION_FAIBLE:
            continue

        question_id = _get(question, "Question_ID", "id", default="?")
        nom_notion = _get(question, "Notion", "notion", default="")
        matiere = _get(question, "Matiere", "matiere", default="matière inconnue")
        taux_pct = round(taux * 100)
        if nom_notion == "Non renseignée":
            nom_notion = ""

        reco_question: dict[str, Any] = {
            "notion": nom_notion if nom_notion else f"Question {question_id}",
            "matiere": matiere,
            "constat": (
                f"La question {question_id} présente un taux de réussite de {taux_pct} %, "
                f"en dessous du seuil de {round(config.SEUIL_QUESTION_FAIBLE * 100)} %."
            ),
            "chiffre": f"{taux_pct} %",
            "cause_possible": (
                "Les étudiants pourraient avoir du mal à mobiliser les connaissances "
                "nécessaires pour ce type de question."
            ),
            "action": (
                f"Proposer des exercices ciblés similaires à la question {question_id} "
                f"et revoir la notion associée en cours."
            ),
            "source": "regles",
        }

        cle_notion = reco_question["notion"]
        if cle_notion not in notions_deja_traitees:
            recommandations.append(reco_question)
            notions_deja_traitees.add(cle_notion)

    return recommandations


# ─────────────────────────────────────────────────────────────────────────────
# Validation d'une recommandation (garde-fou anti-hallucination)
# ─────────────────────────────────────────────────────────────────────────────

def validate_recommendation(
    reco: dict[str, Any],
    resultats: dict[str, Any],
) -> bool:
    """
    Vérifie qu'une recommandation est valide et sans information inventée.

    Compatible avec les colonnes Wissal (majuscules) et tests (minuscules).
    """

    # ── Contrôle 1 : champs obligatoires ────────────────────────────────────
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

    # ── Construction des index valides (majuscules ET minuscules) ────────────
    def _extract_set(lst: list, *keys: str) -> set[str]:
        result = set()
        raw = lst.to_dict("records") if hasattr(lst, "to_dict") else lst
        for item in raw:
            for k in keys:
                val = item.get(k)
                if val:
                    result.add(str(val).strip().lower())
        return result

    notions_connues = resultats.get("notions_a_revoir", [])
    questions_connues = resultats.get("questions_faibles", [])
    matieres_connues = resultats.get("par_matiere", resultats.get("matieres", []))

    notions_valides = (
        _extract_set(notions_connues, "Notion", "notion")
        | _extract_set(questions_connues, "Notion", "notion")
    )
    question_ids_valides = _extract_set(questions_connues, "Question_ID", "question_id", "id")
    matieres_valides = (
        _extract_set(matieres_connues, "Matiere", "matiere")
        | _extract_set(notions_connues, "Matiere", "matiere")
        | _extract_set(questions_connues, "Matiere", "matiere")
    )

    # ── Contrôle 2 : notion existe dans les données ──────────────────────────
    question_sans_notion = re.fullmatch(r"Question\s+(Q\w+)", notion_citee, re.IGNORECASE)
    if question_sans_notion:
        if question_sans_notion.group(1).lower() not in question_ids_valides:
            logger.warning(
                "validate_recommendation : question '%s' absente des questions faibles.",
                question_sans_notion.group(1),
            )
            return False
    elif notions_valides and notion_citee.lower() not in notions_valides:
        logger.warning(
            "validate_recommendation : notion '%s' absente. Connues : %s",
            notion_citee, notions_valides,
        )
        return False

    # ── Contrôle 3 : matière correspond aux données ──────────────────────────
    if matieres_valides and matiere_citee.lower() not in matieres_valides:
        logger.warning(
            "validate_recommendation : matière '%s' absente. Connues : %s",
            matiere_citee, matieres_valides,
        )
        return False

    # ── Contrôle 4 : chiffre vérifiable dans les résultats ──────────────────
    chiffre_num = _extraire_nombre(chiffre_cite)
    if chiffre_num is not None:
        if not _chiffre_dans_resultats(chiffre_num, resultats):
            logger.warning(
                "validate_recommendation : chiffre '%s' introuvable dans les données.",
                chiffre_cite,
            )
            return False

    return True


# ─────────────────────────────────────────────────────────────────────────────
# Fonctions utilitaires internes
# ─────────────────────────────────────────────────────────────────────────────

def _extraire_nombre(chaine: str) -> float | None:
    import re
    match = re.search(r"(\d+(?:[.,]\d+)?)", chaine.replace(",", "."))
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


def _chiffre_dans_resultats(valeur: float, resultats: dict[str, Any]) -> bool:
    TOLERANCE = 0.6

    def _valeurs_numeriques(obj: Any) -> list[float]:
        nums: list[float] = []
        if isinstance(obj, (int, float)):
            nums.append(float(obj))
        elif isinstance(obj, dict):
            for v in obj.values():
                nums.extend(_valeurs_numeriques(v))
        elif isinstance(obj, (list, tuple)):
            for item in obj:
                nums.extend(_valeurs_numeriques(item))
        elif hasattr(obj, "to_dict"):
            for item in obj.to_dict("records"):
                nums.extend(_valeurs_numeriques(item))
        return nums

    for v in _valeurs_numeriques(resultats):
        if abs(v - valeur) <= TOLERANCE:
            return True
        if abs(v * 100 - valeur) <= TOLERANCE:
            return True
        if abs(v / 100 - valeur) <= TOLERANCE:
            return True

    return False
