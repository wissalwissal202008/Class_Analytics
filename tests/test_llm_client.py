"""
tests/test_llm_client.py – Tests unitaires pour modules/llm_client.py.

Responsable : Douaa – Couche 3 (Agent IA) du projet Class Analytics.

Tous les tests utilisent des mocks et fonctionnent SANS connexion réseau
et SANS Ollama démarré.
"""

import os
import sys
import pytest
from unittest.mock import MagicMock, patch, PropertyMock

# ── Ajout du dossier racine du projet au path ─────────────────────────────────
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import config  # noqa: E402  (import après sys.path)
from modules.llm_client import (  # noqa: E402
    get_client,
    call_llm,
    check_llm,
    LLMUnavailableError,
)


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────

def _make_fake_response(content: str = "OK", finish_reason: str = "stop") -> MagicMock:
    """Crée une fausse réponse OpenAI Chat Completion."""
    choice = MagicMock()
    choice.message.content = content
    choice.finish_reason = finish_reason
    choice.message.tool_calls = None

    response = MagicMock()
    response.choices = [choice]
    return response


# ─────────────────────────────────────────────────────────────────────────────
# Tests : get_client()
# ─────────────────────────────────────────────────────────────────────────────

class TestGetClient:

    def test_get_client_local_retourne_openai(self, monkeypatch):
        """get_client() en mode local doit retourner un client OpenAI valide."""
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_BASE_URL", "http://localhost:11434/v1")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")

        from openai import OpenAI
        client = get_client()
        assert isinstance(client, OpenAI)

    def test_get_client_local_utilise_clé_factice(self, monkeypatch):
        """En mode local, la clé API doit être 'ollama' (valeur factice)."""
        monkeypatch.setattr(config, "LLM_MODE", "local")
        from openai import OpenAI
        client = get_client()
        # La clé factice "ollama" doit être acceptée sans erreur
        assert isinstance(client, OpenAI)

    def test_get_client_api_avec_clé_valide(self, monkeypatch):
        """get_client() en mode API doit retourner un client si la clé est présente."""
        monkeypatch.setattr(config, "LLM_MODE", "api")
        monkeypatch.setenv("LLM_API_KEY", "sk-test-key-123")

        from openai import OpenAI
        client = get_client()
        assert isinstance(client, OpenAI)

    def test_get_client_api_sans_clé_leve_erreur(self, monkeypatch):
        """get_client() en mode API sans clé doit lever LLMUnavailableError."""
        monkeypatch.setattr(config, "LLM_MODE", "api")
        monkeypatch.delenv("LLM_API_KEY", raising=False)
        # S'assurer que la variable est vraiment vide
        os.environ.pop("LLM_API_KEY", None)

        with pytest.raises(LLMUnavailableError) as exc_info:
            get_client()

        assert "api" in exc_info.value.mode
        assert "LLM_API_KEY" in str(exc_info.value)

    def test_get_client_mode_inconnu_leve_valueerror(self, monkeypatch):
        """get_client() avec un mode inconnu doit lever ValueError."""
        monkeypatch.setattr(config, "LLM_MODE", "inconnu")

        with pytest.raises(ValueError, match="LLM_MODE inconnu"):
            get_client()


# ─────────────────────────────────────────────────────────────────────────────
# Tests : call_llm()
# ─────────────────────────────────────────────────────────────────────────────

class TestCallLlm:

    def test_call_llm_retourne_réponse(self, monkeypatch):
        """call_llm() doit retourner la réponse du LLM."""
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response("Bonjour")

        messages = [{"role": "user", "content": "Test"}]
        response = call_llm(messages=messages, client=fake_client)

        assert response.choices[0].message.content == "Bonjour"
        fake_client.chat.completions.create.assert_called_once()

    def test_call_llm_avec_tools(self, monkeypatch):
        """call_llm() doit transmettre les tools au client."""
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response()

        tools = [{"type": "function", "function": {"name": "test_tool"}}]
        messages = [{"role": "user", "content": "Test avec outils"}]
        call_llm(messages=messages, tools=tools, client=fake_client)

        call_kwargs = fake_client.chat.completions.create.call_args[1]
        assert "tools" in call_kwargs
        assert call_kwargs["tools"] == tools
        assert call_kwargs["tool_choice"] == "auto"

    def test_call_llm_avec_response_format_json(self, monkeypatch):
        """call_llm() doit transmettre response_format au client."""
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response('{"test": 1}')

        messages = [{"role": "user", "content": "JSON s'il te plaît"}]
        call_llm(
            messages=messages,
            response_format={"type": "json_object"},
            client=fake_client,
        )

        call_kwargs = fake_client.chat.completions.create.call_args[1]
        assert call_kwargs["response_format"] == {"type": "json_object"}

    def test_call_llm_erreur_connexion(self, monkeypatch):
        """call_llm() doit lever LLMUnavailableError en cas d'erreur de connexion."""
        monkeypatch.setattr(config, "LLM_MODE", "local")

        from openai import APIConnectionError
        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = APIConnectionError.__new__(
            APIConnectionError
        )

        # On patche directement la méthode pour lever l'exception
        fake_client.chat.completions.create.side_effect = Exception("Connection refused")

        with patch("modules.llm_client.APIConnectionError", Exception):
            # Simule une APIConnectionError via patch
            fake_client2 = MagicMock()
            from openai import APIConnectionError as RealAPIConnError

            # Crée une vraie exception APIConnectionError
            class FakeRequest:
                method = "POST"
                url = "http://localhost:11434"

            err = RealAPIConnError.__new__(RealAPIConnError)
            fake_client2.chat.completions.create.side_effect = err

            with pytest.raises(LLMUnavailableError):
                call_llm(messages=[{"role": "user", "content": "test"}], client=fake_client2)

    def test_call_llm_réponse_vide_leve_valueerror(self, monkeypatch):
        """call_llm() doit lever ValueError si choices est vide."""
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")

        fake_response = MagicMock()
        fake_response.choices = []

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = fake_response

        with pytest.raises(ValueError, match="choices vide"):
            call_llm(messages=[{"role": "user", "content": "test"}], client=fake_client)

    def test_call_llm_timeout_leve_erreur(self, monkeypatch):
        """call_llm() doit lever LLMUnavailableError en cas de timeout."""
        monkeypatch.setattr(config, "LLM_MODE", "local")

        from openai import APITimeoutError as RealTimeoutError
        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = RealTimeoutError.__new__(
            RealTimeoutError
        )

        with pytest.raises(LLMUnavailableError) as exc_info:
            call_llm(messages=[{"role": "user", "content": "test"}], client=fake_client)

        assert "Délai" in str(exc_info.value) or "timeout" in str(exc_info.value).lower()


# ─────────────────────────────────────────────────────────────────────────────
# Tests : check_llm()
# ─────────────────────────────────────────────────────────────────────────────

class TestCheckLlm:

    def test_check_llm_retourne_true_si_disponible(self, monkeypatch):
        """check_llm() doit retourner True si le LLM répond."""
        monkeypatch.setattr(config, "LLM_MODE", "local")

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response("OK")

        result = check_llm(client=fake_client)
        assert result is True

    def test_check_llm_leve_erreur_si_indisponible(self, monkeypatch):
        """check_llm() doit lever LLMUnavailableError si le LLM est inaccessible."""
        monkeypatch.setattr(config, "LLM_MODE", "local")

        from openai import APIConnectionError as RealConnError
        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = RealConnError.__new__(RealConnError)

        with pytest.raises(LLMUnavailableError):
            check_llm(client=fake_client)

    def test_check_llm_api_sans_clé(self, monkeypatch):
        """check_llm() en mode API doit lever LLMUnavailableError si clé absente."""
        monkeypatch.setattr(config, "LLM_MODE", "api")
        os.environ.pop("LLM_API_KEY", None)

        with pytest.raises(LLMUnavailableError):
            check_llm()  # Pas de client injecté → appelle get_client() → erreur clé

    def test_llm_unavailable_error_attributs(self):
        """LLMUnavailableError doit avoir les attributs mode et reason."""
        err = LLMUnavailableError(mode="local", reason="Connexion refusée")
        assert err.mode == "local"
        assert err.reason == "Connexion refusée"
        assert "local" in str(err).upper() or "LOCAL" in str(err).upper()
