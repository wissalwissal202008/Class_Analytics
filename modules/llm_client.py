"""
modules/llm_client.py – Gestion de la communication avec les modèles de langage.

Responsable : Douaa – Couche 3 (Agent IA) du projet Class Analytics.

Ce module fournit :
    - get_client()   : crée le client LLM selon le mode configuré.
    - call_llm()     : fonction centrale pour tous les appels LLM.
    - check_llm()    : vérifie la disponibilité du LLM au démarrage.
    - LLMUnavailableError : exception personnalisée levée en cas d'indisponibilité.

Prérequis :
    pip install openai python-dotenv
"""

import os
import logging
from typing import Any

from openai import OpenAI
from openai import APIConnectionError, APIStatusError, APITimeoutError

import config

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Exception personnalisée
# ─────────────────────────────────────────────────────────────────────────────

class LLMUnavailableError(Exception):
    """
    Levée lorsque le LLM est inaccessible ou mal configuré.

    Attributs :
        mode   – "local" ou "api".
        reason – description textuelle de la cause.
    """

    def __init__(self, mode: str, reason: str) -> None:
        self.mode = mode
        self.reason = reason
        super().__init__(f"[LLM {mode.upper()}] Indisponible : {reason}")


# ─────────────────────────────────────────────────────────────────────────────
# Création du client
# ─────────────────────────────────────────────────────────────────────────────

def get_client() -> OpenAI:
    """
    Crée et retourne un client OpenAI selon la valeur de config.LLM_MODE.

    Mode "local" :
        - Pointe vers Ollama sur http://localhost:11434/v1.
        - Aucune clé API réelle n'est requise (la valeur "ollama" est utilisée).

    Mode "api" :
        - Pointe vers le fournisseur externe configuré dans config.py.
        - Lit la clé API depuis la variable d'environnement LLM_API_KEY.
        - Lève LLMUnavailableError si la clé est absente.

    Returns:
        openai.OpenAI – client prêt à l'emploi.

    Raises:
        LLMUnavailableError – si la clé API est manquante en mode "api".
        ValueError          – si LLM_MODE est inconnu.
    """
    mode = config.LLM_MODE.strip().lower()

    if mode == "local":
        logger.debug("Création du client Ollama sur %s (modèle : %s)",
                     config.LOCAL_BASE_URL, config.LOCAL_MODEL)
        return OpenAI(
            base_url=config.LOCAL_BASE_URL,
            api_key="ollama",          # Valeur factice acceptée par Ollama
            timeout=config.LLM_TIMEOUT,
        )

    elif mode == "api":
        api_key = os.getenv("LLM_API_KEY", "").strip()
        if not api_key:
            raise LLMUnavailableError(
                mode="api",
                reason="La variable d'environnement LLM_API_KEY est absente ou vide. "
                       "Vérifiez votre fichier .env.",
            )
        logger.debug("Création du client API sur %s (modèle : %s)",
                     config.API_BASE_URL, config.API_MODEL)
        return OpenAI(
            base_url=config.API_BASE_URL,
            api_key=api_key,
            timeout=config.LLM_TIMEOUT,
        )

    else:
        raise ValueError(
            f"LLM_MODE inconnu : '{mode}'. Valeurs acceptées : 'local', 'api'."
        )


# ─────────────────────────────────────────────────────────────────────────────
# Appel central au LLM
# ─────────────────────────────────────────────────────────────────────────────

def call_llm(
    messages: list[dict[str, str]],
    tools: list[dict[str, Any]] | None = None,
    response_format: dict[str, str] | None = None,
    client: OpenAI | None = None,
) -> Any:
    """
    Fonction centrale pour tous les appels au LLM dans Class Analytics.

    Paramètres :
        messages        – liste de messages au format OpenAI Chat.
        tools           – liste d'outils (function-calling) ; None si non utilisés.
        response_format – ex. {"type": "json_object"} pour forcer du JSON.
        client          – client OpenAI injecté (permet de tester sans réseau).
                          Si None, appelle get_client() automatiquement.

    Returns :
        openai.types.chat.ChatCompletion – objet de réponse OpenAI complet.

    Raises :
        LLMUnavailableError – si la connexion échoue ou si le timeout est dépassé.
        ValueError          – si la réponse reçue est vide ou inutilisable.
    """
    if client is None:
        client = get_client()

    # Choix du modèle selon le mode
    model = (
        config.LOCAL_MODEL
        if config.LLM_MODE.strip().lower() == "local"
        else config.API_MODEL
    )

    # Construction des arguments de l'appel
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": config.LLM_TEMPERATURE,
    }

    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = "auto"

    if response_format:
        kwargs["response_format"] = response_format

    logger.debug("Appel LLM – modèle : %s | messages : %d | outils : %s",
                 model, len(messages), bool(tools))

    try:
        response = client.chat.completions.create(**kwargs)
    except APITimeoutError as exc:
        raise LLMUnavailableError(
            mode=config.LLM_MODE,
            reason=f"Délai dépassé après {config.LLM_TIMEOUT}s : {exc}",
        ) from exc
    except APIConnectionError as exc:
        raise LLMUnavailableError(
            mode=config.LLM_MODE,
            reason=f"Connexion impossible : {exc}",
        ) from exc
    except APIStatusError as exc:
        raise LLMUnavailableError(
            mode=config.LLM_MODE,
            reason=f"Erreur HTTP {exc.status_code} : {exc.message}",
        ) from exc

    # Vérification de la réponse
    if not response.choices:
        raise ValueError("Le LLM a retourné une réponse sans choix (choices vide).")

    logger.debug("Réponse LLM reçue – finish_reason : %s",
                 response.choices[0].finish_reason)
    return response


# ─────────────────────────────────────────────────────────────────────────────
# Vérification de la disponibilité
# ─────────────────────────────────────────────────────────────────────────────

def check_llm(client: OpenAI | None = None) -> bool:
    """
    Vérifie que le LLM est disponible et correctement configuré.

    En mode "local" : envoie un message minimal à Ollama.
    En mode "api"   : vérifie la présence de la clé API, puis tente un appel.

    Returns :
        True si le LLM répond correctement.

    Raises :
        LLMUnavailableError – si le LLM est inaccessible ou mal configuré.
    """
    mode = config.LLM_MODE.strip().lower()

    # En mode API, la présence de la clé est vérifiée dans get_client()
    if client is None:
        client = get_client()

    test_messages = [
        {
            "role": "user",
            "content": "Réponds uniquement avec le mot : OK",
        }
    ]

    try:
        response = call_llm(messages=test_messages, client=client)
        content = response.choices[0].message.content or ""
        logger.info("[check_llm] LLM disponible en mode '%s'. Réponse : %s",
                    mode, content.strip()[:80])
        return True
    except LLMUnavailableError:
        raise
    except Exception as exc:
        raise LLMUnavailableError(
            mode=mode,
            reason=f"Erreur inattendue lors du test de disponibilité : {exc}",
        ) from exc
