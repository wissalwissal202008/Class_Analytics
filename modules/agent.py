"""
modules/agent.py – Cœur de la Couche 3 : Agent IA de Class Analytics.

Responsable : Douaa – Couche 3 (Agent IA) du projet Class Analytics.

Ce module fournit :
    - TOOLS                    : schémas des outils disponibles pour le LLM.
    - _execute_tool()          : exécute un outil et retourne des données agrégées.
    - generate_recommendations(): génère les recommandations pédagogiques via LLM.
    - ask_agent()              : point d'entrée conversationnel pour le professeur.

Contraintes de sécurité :
    - Seules des données agrégées et anonymisées sont envoyées au LLM.
    - Aucun calcul statistique n'est effectué ici (c'est la responsabilité de Wissal).
    - Aucun affichage Streamlit n'est présent dans ce module.
"""

import json
import logging
from typing import Any

from openai import OpenAI

import config
from modules.llm_client import call_llm, get_client, LLMUnavailableError
from modules.prompts import SYSTEM_PROMPT_RECO, SYSTEM_PROMPT_AGENT
from modules.recommendations import fallback_recommendations, validate_recommendation

# Stubs des modules de Wissal (à remplacer par les vrais modules lors de la fusion)
import modules.statistics_stub as statistics
import modules.performance_analysis_stub as performance_analysis

logger = logging.getLogger(__name__)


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

    Paramètres :
        nom      – nom de l'outil (correspond à la clé "name" dans TOOLS).
        args     – arguments fournis par le LLM (dict JSON parsé).
        resultats – dict retourné par run_analysis() de Wissal.

    Returns :
        Dict contenant uniquement des données agrégées anonymisées.

    Raises :
        KeyError si l'argument obligatoire est manquant.
        ValueError si le nom de l'outil est inconnu.
    """
    logger.debug("Exécution de l'outil '%s' avec args=%s", nom, args)

    if nom == "stats_generales":
        data = statistics.general_stats(resultats)
        return {"outil": nom, "resultat": data}

    elif nom == "analyse_matieres":
        data = performance_analysis.by_subject(resultats)
        return {"outil": nom, "resultat": data}

    elif nom == "questions_faibles":
        n = int(args.get("n", 5))
        if n < 1:
            n = 5
        data = performance_analysis.weakest_questions(resultats, n=n)
        return {"outil": nom, "resultat": data}

    elif nom == "notions_a_revoir":
        data = performance_analysis.notions_to_review(resultats)
        return {"outil": nom, "resultat": data}

    elif nom == "detail_question":
        question_id = args.get("question_id")
        if not question_id:
            raise KeyError("L'argument 'question_id' est obligatoire pour l'outil 'detail_question'.")
        data = performance_analysis.question_details(resultats, question_id=str(question_id))
        if data is None:
            return {
                "outil": nom,
                "resultat": None,
                "message": f"Aucune donnée trouvée pour la question '{question_id}'.",
            }
        return {"outil": nom, "resultat": data}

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

    Fonctionnement :
        1. Extrait les notions à revoir et les questions faibles de `resultats`.
        2. Construit un prompt avec ces données agrégées.
        3. Envoie le prompt au LLM avec la contrainte JSON.
        4. Parse et valide chaque recommandation avec validate_recommendation().
        5. En cas d'échec du LLM, bascule sur fallback_recommendations().

    Paramètres :
        resultats – dict retourné par run_analysis() de Wissal.
        client    – client OpenAI injecté (None → appel à get_client()).

    Returns :
        Liste de recommandations validées au format dict.
    """
    # ── Extraction des données pertinentes ───────────────────────────────────
    notions = resultats.get("notions_a_revoir", [])
    questions = resultats.get("questions_faibles", [])

    if not notions and not questions:
        logger.info("generate_recommendations : aucune donnée à analyser, retour vide.")
        return []

    # ── Construction du prompt utilisateur ───────────────────────────────────
    donnees_prompt = {
        "notions_a_revoir": notions,
        "questions_faibles": questions,
    }
    # On ajoute les statistiques générales et les matières si disponibles
    if resultats.get("statistiques_generales"):
        donnees_prompt["statistiques_generales"] = resultats["statistiques_generales"]
    if resultats.get("matieres"):
        donnees_prompt["matieres"] = resultats["matieres"]

    contenu_prompt = (
        "Voici les résultats agrégés de l'analyse de la classe. "
        "Génère une liste de recommandations pédagogiques au format JSON.\n\n"
        f"```json\n{json.dumps(donnees_prompt, ensure_ascii=False, indent=2)}\n```"
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT_RECO},
        {"role": "user", "content": contenu_prompt},
    ]

    # ── Appel au LLM ─────────────────────────────────────────────────────────
    try:
        if client is None:
            client = get_client()

        response = call_llm(
            messages=messages,
            response_format={"type": "json_object"},
            client=client,
        )
        contenu = response.choices[0].message.content or ""

        # ── Parse JSON ────────────────────────────────────────────────────────
        try:
            parsed = json.loads(contenu)
        except json.JSONDecodeError as exc:
            logger.warning("generate_recommendations : JSON invalide reçu du LLM : %s", exc)
            logger.debug("Contenu brut : %s", contenu[:500])
            return fallback_recommendations(resultats)

        # Le LLM peut retourner soit un tableau, soit {"recommandations": [...]}
        if isinstance(parsed, list):
            recos_brutes = parsed
        elif isinstance(parsed, dict):
            # Cherche le premier champ contenant une liste
            recos_brutes = next(
                (v for v in parsed.values() if isinstance(v, list)),
                [],
            )
        else:
            logger.warning("generate_recommendations : format de réponse inattendu.")
            return fallback_recommendations(resultats)

        # ── Validation de chaque recommandation ───────────────────────────────
        recos_valides: list[dict[str, Any]] = []
        for reco in recos_brutes:
            if not isinstance(reco, dict):
                continue
            # Assure la présence du champ source
            reco.setdefault("source", "llm")
            if validate_recommendation(reco, resultats):
                recos_valides.append(reco)
            else:
                logger.warning(
                    "Recommandation rejetée (invalide) : notion='%s'",
                    reco.get("notion", "?"),
                )

        if not recos_valides:
            logger.warning(
                "generate_recommendations : toutes les recommandations LLM ont été "
                "rejetées. Basculement sur les recommandations de secours."
            )
            return fallback_recommendations(resultats)

        logger.info(
            "generate_recommendations : %d recommandation(s) validée(s) sur %d reçue(s).",
            len(recos_valides),
            len(recos_brutes),
        )
        return recos_valides

    except LLMUnavailableError as exc:
        logger.warning(
            "generate_recommendations : LLM indisponible (%s). "
            "Basculement sur les recommandations de secours.", exc
        )
        return fallback_recommendations(resultats)

    except Exception as exc:
        logger.error(
            "generate_recommendations : erreur inattendue (%s). "
            "Basculement sur les recommandations de secours.", exc
        )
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

    Deux modes selon config.AGENT_MODE :

    Mode "tools" :
        - Le LLM décide quels outils appeler.
        - L'agent exécute les outils et renvoie les résultats agrégés au LLM.
        - Maximum config.MAX_TOOL_ITERATIONS itérations pour éviter les boucles.

    Mode "context" :
        - Les données agrégées disponibles sont injectées directement dans le prompt.
        - Aucun function-calling n'est utilisé.

    Paramètres :
        question   – question du professeur en langage naturel.
        resultats  – dict retourné par run_analysis() de Wissal.
        historique – liste de messages précédents (format OpenAI Chat).
                     None → nouvelle conversation.
        client     – client OpenAI injecté (None → appel à get_client()).

    Returns :
        Réponse textuelle de l'agent en français.
    """
    if not question or not question.strip():
        return "Veuillez poser une question pour que je puisse vous aider."

    if client is None:
        client = get_client()

    mode = config.AGENT_MODE.strip().lower()

    # ── Construction des messages de base ────────────────────────────────────
    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT_AGENT}
    ]

    # Ajout de l'historique (limité pour éviter des prompts trop volumineux)
    if historique:
        tours_max = config.MAX_HISTORY_TURNS * 2  # 2 messages par tour (user + assistant)
        messages.extend(historique[-tours_max:])

    # ── MODE 1 : Tools (function-calling) ────────────────────────────────────
    if mode == "tools":
        return _ask_agent_tools(question, resultats, messages, client)

    # ── MODE 2 : Context (injection directe des données) ─────────────────────
    elif mode == "context":
        return _ask_agent_context(question, resultats, messages, client)

    else:
        logger.warning("AGENT_MODE inconnu : '%s'. Basculement sur le mode 'context'.", mode)
        return _ask_agent_context(question, resultats, messages, client)


def _ask_agent_tools(
    question: str,
    resultats: dict[str, Any],
    messages: list[dict[str, str]],
    client: OpenAI,
) -> str:
    """
    Mode "tools" : le LLM choisit lui-même les outils à appeler.
    Maximum MAX_TOOL_ITERATIONS itérations.
    """
    # Ajout de la question du professeur
    messages_tools = list(messages)  # copie pour ne pas modifier l'original
    messages_tools.append({"role": "user", "content": question})

    iterations = 0

    while iterations < config.MAX_TOOL_ITERATIONS:
        iterations += 1
        logger.debug("ask_agent [tools] itération %d/%d", iterations, config.MAX_TOOL_ITERATIONS)

        try:
            response = call_llm(
                messages=messages_tools,
                tools=TOOLS,
                client=client,
            )
        except LLMUnavailableError as exc:
            logger.error("ask_agent [tools] : LLM indisponible : %s", exc)
            return (
                "Je suis désolé, le service LLM est momentanément indisponible. "
                "Veuillez réessayer ultérieurement."
            )

        choice = response.choices[0]
        finish_reason = choice.finish_reason
        message = choice.message

        # ── Fin normale : le LLM a formulé une réponse ───────────────────────
        if finish_reason == "stop":
            content = message.content or ""
            if not content.strip():
                return (
                    "Je n'ai pas pu formuler une réponse à partir des données disponibles. "
                    "Pourriez-vous reformuler votre question ?"
                )
            return content.strip()

        # ── Le LLM demande des outils ─────────────────────────────────────────
        if finish_reason == "tool_calls" and message.tool_calls:
            # Ajout du message assistant avec les appels d'outils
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

            # Exécution de chaque outil demandé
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

                # Ajout du résultat de l'outil dans les messages
                messages_tools.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(resultat_outil, ensure_ascii=False),
                })
                logger.debug("Outil '%s' exécuté, résultat injecté.", nom_outil)

        else:
            # finish_reason inattendu
            logger.warning(
                "ask_agent [tools] : finish_reason inattendu '%s' à l'itération %d.",
                finish_reason, iterations,
            )
            break

    # Limite d'itérations atteinte
    logger.warning(
        "ask_agent [tools] : limite de %d itérations atteinte.",
        config.MAX_TOOL_ITERATIONS,
    )
    # Dernière tentative sans outils pour obtenir une réponse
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
    """
    Mode "context" : les données agrégées sont injectées directement dans le prompt.
    Aucun function-calling n'est utilisé.
    """
    # Construction du contexte avec les données agrégées disponibles
    contexte: dict[str, Any] = {}
    if resultats.get("statistiques_generales"):
        contexte["statistiques_generales"] = resultats["statistiques_generales"]
    if resultats.get("matieres"):
        contexte["matieres"] = resultats["matieres"]
    if resultats.get("notions_a_revoir"):
        contexte["notions_a_revoir"] = resultats["notions_a_revoir"]
    if resultats.get("questions_faibles"):
        contexte["questions_faibles"] = resultats["questions_faibles"]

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
        if not content.strip():
            return (
                "Je n'ai pas pu formuler une réponse à partir des données disponibles. "
                "Pourriez-vous reformuler votre question ?"
            )
        return content.strip()

    except LLMUnavailableError as exc:
        logger.error("ask_agent [context] : LLM indisponible : %s", exc)
        return (
            "Je suis désolé, le service LLM est momentanément indisponible. "
            "Veuillez réessayer ultérieurement."
        )
    except Exception as exc:
        logger.error("ask_agent [context] : erreur inattendue : %s", exc)
        return "Une erreur inattendue s'est produite. Veuillez réessayer."
