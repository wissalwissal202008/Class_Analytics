"""
modules/agent.py – Cœur de la Couche 3 : Agent IA de Class Analytics.

Responsable : Douaa – Couche 3 (Agent IA) du projet Class Analytics.

Corrections CDC 4.4.6 (alignement avec Wissal) :
    - Imports : from modules import statistics / performance_analysis
    - _execute_tool() passe resultats["df_propre"] aux fonctions de Wissal.
    - Les DataFrames retournés sont convertis via .to_dict("records") avant envoi au LLM.
    - question_details lève ValueError (jamais None).
    - Clés alignées : stats_generales, par_matiere.
    - SEUIL_MAITRISE lu depuis config.py (valeur CDC : 0.5).

Contraintes de sécurité :
    - Seules des données agrégées et anonymisées sont envoyées au LLM.
    - df_propre n'est JAMAIS transmis au LLM.
    - Aucun calcul statistique n'est effectué ici.
    - Aucun affichage Streamlit.
"""

import json
import logging
from typing import Any

from openai import OpenAI

import config
from modules.llm_client import call_llm, get_client, LLMUnavailableError
from modules.prompts import SYSTEM_PROMPT_RECO, SYSTEM_PROMPT_AGENT
from modules.recommendations import fallback_recommendations, validate_recommendation

# Modules de Wissal
from modules import statistics
from modules import performance_analysis

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Utilitaire interne : conversion DataFrame → liste de dicts
# ─────────────────────────────────────────────────────────────────────────────

def _to_records(obj: Any) -> Any:
    """
    Convertit un DataFrame (ou _StubDF) en liste de dicts pour le LLM.
    Si obj est déjà une liste ou un dict, le retourne tel quel.
    df_propre n'est JAMAIS passé à cette fonction.
    """
    if hasattr(obj, "to_dict"):
        return obj.to_dict("records")
    return obj


def _non_vide(valeur: Any) -> bool:
    """Vérifie qu'une valeur contient des données sans évaluer un DataFrame."""
    if valeur is None:
        return False

    est_vide = getattr(valeur, "empty", None)
    if est_vide is not None:
        return not est_vide

    try:
        return len(valeur) > 0
    except TypeError:
        return bool(valeur)


# ─────────────────────────────────────────────────────────────────────────────
# A. DÉFINITION DES OUTILS (function-calling)
# ─────────────────────────────────────────────────────────────────────────────

TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "stats_generales",
            "description": (
                "Retourne les indicateurs généraux de la classe : "
                "nombre d'étudiants, moyenne générale, taux de réussite global, "
                "écart-type, etc."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analyse_matieres",
            "description": (
                "Retourne les moyennes et taux de réussite par matière. "
                "Permet d'identifier les matières les plus difficiles."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "questions_faibles",
            "description": (
                "Retourne les questions ayant le plus faible taux de réussite. "
                "Utile pour identifier les points de blocage précis."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "n": {
                        "type": "integer",
                        "description": "Nombre de questions à retourner (défaut : 5).",
                        "default": 5,
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "notions_a_revoir",
            "description": (
                "Retourne les notions dont le taux de maîtrise est en dessous du seuil. "
                "Ces notions nécessitent une attention pédagogique particulière."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "detail_question",
            "description": (
                "Retourne les informations détaillées d'une question spécifique : "
                "intitulé, notion associée, matière, taux de réussite."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question_id": {
                        "type": "string",
                        "description": "Identifiant de la question (ex. 'Q07').",
                    }
                },
                "required": ["question_id"],
            },
        },
    },
]


# ─────────────────────────────────────────────────────────────────────────────
# B. EXÉCUTION D'UN OUTIL
# ─────────────────────────────────────────────────────────────────────────────

def _execute_tool(
    nom: str,
    args: dict[str, Any],
    resultats: dict[str, Any],
) -> dict[str, Any]:
    """
    Identifie, valide et exécute l'outil demandé par le LLM.

    Conformément au CDC 4.4.6 :
        - Les fonctions de Wissal reçoivent resultats["df_propre"].
        - Les DataFrames retournés sont convertis via .to_dict("records").
        - df_propre n'est JAMAIS transmis au LLM.
        - question_details lève ValueError si la question est introuvable.

    Paramètres :
        nom      – nom de l'outil.
        args     – arguments fournis par le LLM.
        resultats – dict retourné par run_analysis() de Wissal.

    Returns :
        Dict contenant uniquement des données agrégées anonymisées.
    """
    # Extraction de df_propre (jamais envoyé au LLM)
    df_propre = resultats.get("df_propre", resultats)

    logger.debug("Exécution de l'outil '%s' avec args=%s", nom, args)

    if nom == "stats_generales":
        data = statistics.general_stats(df_propre)
        return {"outil": nom, "resultat": _to_records(data)}

    elif nom == "analyse_matieres":
        data = performance_analysis.by_subject(df_propre)
        return {"outil": nom, "resultat": _to_records(data)}

    elif nom == "questions_faibles":
        n = int(args.get("n", 5))
        if n < 1:
            n = 5
        data = performance_analysis.weakest_questions(df_propre, n=n)
        return {"outil": nom, "resultat": _to_records(data)}

    elif nom == "notions_a_revoir":
        data = performance_analysis.notions_to_review(df_propre)
        return {"outil": nom, "resultat": _to_records(data)}

    elif nom == "detail_question":
        question_id = args.get("question_id")
        if not question_id:
            raise KeyError(
                "L'argument 'question_id' est obligatoire pour l'outil 'detail_question'."
            )
        try:
            data = performance_analysis.question_details(df_propre, str(question_id))
            return {"outil": nom, "resultat": _to_records(data)}
        except ValueError as exc:
            # CDC 4.4.6 : question_details lève ValueError, jamais None
            logger.warning("detail_question : %s", exc)
            return {
                "outil": nom,
                "erreur": str(exc),
            }

    else:
        logger.warning("Outil inconnu demandé par le LLM : '%s'", nom)
        return {
            "outil": nom,
            "erreur": f"Outil inconnu : '{nom}'. Outils disponibles : "
                      + ", ".join(t["function"]["name"] for t in TOOLS),
        }


# ─────────────────────────────────────────────────────────────────────────────
# C. GÉNÉRATION DES RECOMMANDATIONS PÉDAGOGIQUES
# ─────────────────────────────────────────────────────────────────────────────

def generate_recommendations(
    resultats: dict[str, Any],
    client: OpenAI | None = None,
) -> list[dict[str, Any]]:
    """
    Génère automatiquement les recommandations pédagogiques via le LLM.

    Paramètres :
        resultats – dict retourné par run_analysis() de Wissal.
        client    – client OpenAI injecté (None → appel à get_client()).

    Returns :
        Liste de recommandations validées au format dict.
    """
    # Extraction des données (CDC 4.4.6 : clés stats_generales et par_matiere)
    notions_raw = resultats.get("notions_a_revoir", [])
    questions_raw = resultats.get("questions_faibles", [])

    # Conversion DataFrame → liste si nécessaire
    notions = _to_records(notions_raw) if not isinstance(notions_raw, list) else notions_raw
    questions = _to_records(questions_raw) if not isinstance(questions_raw, list) else questions_raw

    if not _non_vide(notions) and not _non_vide(questions):
        logger.info("generate_recommendations : aucune donnée à analyser, retour vide.")
        return []

    # Construction du prompt avec les données agrégées uniquement
    donnees_prompt: dict[str, Any] = {
        "notions_a_revoir": notions,
        "questions_faibles": questions,
    }
    # Ajout des statistiques générales (clé CDC : stats_generales)
    stats_generales = resultats.get("stats_generales")
    if _non_vide(stats_generales):
        donnees_prompt["stats_generales"] = _to_records(stats_generales)
    # Ajout des matières (clé CDC : par_matiere)
    par_mat = resultats.get("par_matiere")
    if _non_vide(par_mat):
        donnees_prompt["par_matiere"] = _to_records(par_mat)

    contenu_prompt = (
        "Voici les résultats agrégés de l'analyse de la classe. "
        "Génère une liste de recommandations pédagogiques au format JSON.\n\n"
        f"```json\n{json.dumps(donnees_prompt, ensure_ascii=False, indent=2)}\n```"
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT_RECO},
        {"role": "user", "content": contenu_prompt},
    ]

    try:
        if client is None:
            client = get_client()

        response = call_llm(
            messages=messages,
            response_format={"type": "json_object"},
            client=client,
        )
        contenu = response.choices[0].message.content or ""

        try:
            parsed = json.loads(contenu)
        except json.JSONDecodeError as exc:
            logger.warning("generate_recommendations : JSON invalide reçu du LLM : %s", exc)
            return fallback_recommendations(resultats)

        if isinstance(parsed, list):
            recos_brutes = parsed
        elif isinstance(parsed, dict):
            recos_brutes = next(
                (v for v in parsed.values() if isinstance(v, list)), []
            )
        else:
            return fallback_recommendations(resultats)

        recos_valides: list[dict[str, Any]] = []
        for reco in recos_brutes:
            if not isinstance(reco, dict):
                continue
            reco.setdefault("source", "llm")
            if validate_recommendation(reco, resultats):
                recos_valides.append(reco)
            else:
                logger.warning("Recommandation rejetée : notion='%s'", reco.get("notion", "?"))

        if not recos_valides:
            return fallback_recommendations(resultats)

        return recos_valides

    except LLMUnavailableError as exc:
        logger.warning("generate_recommendations : LLM indisponible (%s).", exc)
        return fallback_recommendations(resultats)
    except Exception as exc:
        logger.error("generate_recommendations : erreur inattendue (%s).", exc)
        return fallback_recommendations(resultats)


# ─────────────────────────────────────────────────────────────────────────────
# D. AGENT CONVERSATIONNEL
# ─────────────────────────────────────────────────────────────────────────────

def ask_agent(
    question: str,
    resultats: dict[str, Any],
    historique: list[dict[str, str]] | None = None,
    client: OpenAI | None = None,
) -> str:
    """
    Permet au professeur de discuter avec l'agent en langage naturel.

    Paramètres :
        question   – question du professeur.
        resultats  – dict retourné par run_analysis() de Wissal.
        historique – messages précédents (format OpenAI Chat).
        client     – client OpenAI injecté.

    Returns :
        Réponse textuelle de l'agent en français.
    """
    if not question or not question.strip():
        return "Veuillez poser une question pour que je puisse vous aider."

    if client is None:
        try:
            client = get_client()
        except LLMUnavailableError as exc:
            logger.error("ask_agent : LLM indisponible : %s", exc)
            return (
                "Je suis désolé, le service LLM est momentanément indisponible. "
                "Veuillez réessayer ultérieurement."
            )
        except Exception as exc:
            logger.error("ask_agent : erreur lors de l'initialisation du LLM : %s", exc)
            return "Une erreur inattendue s'est produite. Veuillez réessayer."

    mode = config.AGENT_MODE.strip().lower()
    if mode == "contexte":
        mode = "context"

    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT_AGENT}
    ]

    if historique:
        tours_max = config.MAX_HISTORY_TURNS * 2
        messages.extend(historique[-tours_max:])

    if mode == "tools":
        return _ask_agent_tools(question, resultats, messages, client)
    elif mode == "context":
        return _ask_agent_context(question, resultats, messages, client)
    else:
        logger.warning("AGENT_MODE inconnu : '%s'. Basculement sur 'context'.", mode)
        return _ask_agent_context(question, resultats, messages, client)


def _ask_agent_tools(
    question: str,
    resultats: dict[str, Any],
    messages: list[dict[str, str]],
    client: OpenAI,
) -> str:
    """Mode tools : le LLM choisit les outils, max MAX_TOOL_ITERATIONS itérations."""
    messages_tools = list(messages)
    messages_tools.append({"role": "user", "content": question})

    iterations = 0

    while iterations < config.MAX_TOOL_ITERATIONS:
        iterations += 1
        logger.debug("ask_agent [tools] itération %d/%d", iterations, config.MAX_TOOL_ITERATIONS)

        try:
            response = call_llm(messages=messages_tools, tools=TOOLS, client=client)
        except LLMUnavailableError as exc:
            logger.error("ask_agent [tools] : LLM indisponible : %s", exc)
            return (
                "Je suis désolé, le service LLM est momentanément indisponible. "
                "Veuillez réessayer ultérieurement."
            )

        choice = response.choices[0]
        finish_reason = choice.finish_reason
        message = choice.message

        if finish_reason == "stop":
            content = message.content or ""
            return content.strip() or (
                "Je n'ai pas pu formuler une réponse. Pourriez-vous reformuler ?"
            )

        if finish_reason == "tool_calls" and message.tool_calls:
            messages_tools.append({
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in message.tool_calls
                ],
            })

            for tool_call in message.tool_calls:
                nom_outil = tool_call.function.name
                try:
                    args = json.loads(tool_call.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}

                try:
                    resultat_outil = _execute_tool(nom_outil, args, resultats)
                except (KeyError, ValueError) as exc:
                    resultat_outil = {"erreur": str(exc)}

                messages_tools.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(resultat_outil, ensure_ascii=False),
                })
                logger.debug("Outil '%s' exécuté.", nom_outil)
        else:
            logger.warning(
                "ask_agent [tools] : finish_reason inattendu '%s'.", finish_reason
            )
            break

    logger.warning("ask_agent [tools] : limite de %d itérations atteinte.", config.MAX_TOOL_ITERATIONS)
    try:
        response_finale = call_llm(
            messages=messages_tools + [
                {
                    "role": "user",
                    "content": (
                        "Sur la base des informations déjà collectées, "
                        "donne une réponse synthétique à ma question initiale."
                    ),
                }
            ],
            client=client,
        )
        content = response_finale.choices[0].message.content or ""
        return content.strip() or "Je n'ai pas pu formuler une réponse complète."
    except LLMUnavailableError:
        return "Je suis désolé, le service est momentanément indisponible."


def _ask_agent_context(
    question: str,
    resultats: dict[str, Any],
    messages: list[dict[str, str]],
    client: OpenAI,
) -> str:
    """Mode context : données agrégées injectées directement dans le prompt."""
    # CDC 4.4.6 : clés stats_generales et par_matiere
    contexte: dict[str, Any] = {}
    for cle in (
        "stats_generales",
        "par_matiere",
        "notions_a_revoir",
        "questions_faibles",
    ):
        valeur = resultats.get(cle)
        if _non_vide(valeur):
            contexte[cle] = _to_records(valeur)

    if not contexte:
        return (
            "Je suis désolé, je n'ai pas accès aux données d'analyse actuelles. "
            "Veuillez lancer une analyse avant de poser des questions."
        )

    contenu_contexte = (
        "Voici les résultats agrégés et anonymisés de l'analyse de la classe :\n\n"
        f"```json\n{json.dumps(contexte, ensure_ascii=False, indent=2)}\n```\n\n"
        f"Question du professeur : {question}"
    )

    messages_context = list(messages)
    messages_context.append({"role": "user", "content": contenu_contexte})

    try:
        response = call_llm(messages=messages_context, client=client)
        content = response.choices[0].message.content or ""
        return content.strip() or (
            "Je n'ai pas pu formuler une réponse. Pourriez-vous reformuler ?"
        )
    except LLMUnavailableError as exc:
        logger.error("ask_agent [context] : LLM indisponible : %s", exc)
        return (
            "Je suis désolé, le service LLM est momentanément indisponible. "
            "Veuillez réessayer ultérieurement."
        )
    except Exception as exc:
        logger.error("ask_agent [context] : erreur inattendue : %s", exc)
        return "Une erreur inattendue s'est produite. Veuillez réessayer."
