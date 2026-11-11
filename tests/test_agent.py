"""
tests/test_agent.py – Tests unitaires pour modules/agent.py.

Responsable : Douaa – Couche 3 (Agent IA) du projet Class Analytics.

Tous les tests utilisent des mocks et fonctionnent SANS connexion réseau
et SANS Ollama démarré.
"""

import os
import sys
import json
import pytest
from unittest.mock import MagicMock, patch, call

# ── Ajout du dossier racine du projet au path ─────────────────────────────────
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import config  # noqa: E402
from modules.llm_client import LLMUnavailableError  # noqa: E402
from modules.agent import (  # noqa: E402
    TOOLS,
    _execute_tool,
    generate_recommendations,
    ask_agent,
)


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures et helpers
# ─────────────────────────────────────────────────────────────────────────────

RESULTATS_TEST = {
    "statistiques_generales": {
        "nb_etudiants": 30,
        "moyenne_generale": 11.5,
        "taux_reussite_global": 0.60,
        "ecart_type": 3.2,
    },
    "matieres": [
        {"matiere": "Python", "moyenne": 10.0, "taux_reussite": 0.50},
        {"matiere": "Algorithmique", "moyenne": 12.5, "taux_reussite": 0.68},
        {"matiere": "C", "moyenne": 9.0, "taux_reussite": 0.40},
    ],
    "notions_a_revoir": [
        {"notion": "Boucles", "matiere": "Python", "taux_maitrise": 0.32},
        {"notion": "Récursivité", "matiere": "Algorithmique", "taux_maitrise": 0.45},
        {"notion": "Pointeurs", "matiere": "C", "taux_maitrise": 0.20},
    ],
    "questions_faibles": [
        {"id": "Q07", "notion": "Boucles", "matiere": "Python", "taux_reussite": 0.30},
        {"id": "Q12", "notion": "Pointeurs", "matiere": "C", "taux_reussite": 0.20},
        {"id": "Q03", "notion": "Récursivité", "matiere": "Algorithmique", "taux_reussite": 0.40},
    ],
}


def _make_fake_response(
    content: str = "Réponse de test",
    finish_reason: str = "stop",
    tool_calls: list | None = None,
) -> MagicMock:
    """Crée une fausse réponse OpenAI Chat Completion."""
    choice = MagicMock()
    choice.message.content = content
    choice.finish_reason = finish_reason
    choice.message.tool_calls = tool_calls or []

    response = MagicMock()
    response.choices = [choice]
    return response


def _make_tool_call(tool_name: str, args: dict, call_id: str = "call_001") -> MagicMock:
    """Crée un faux appel d'outil (tool_call) OpenAI."""
    tc = MagicMock()
    tc.id = call_id
    tc.function.name = tool_name
    tc.function.arguments = json.dumps(args)
    return tc


# ─────────────────────────────────────────────────────────────────────────────
# Tests : TOOLS (schémas des outils)
# ─────────────────────────────────────────────────────────────────────────────

class TestTools:

    def test_tools_est_une_liste_non_vide(self):
        """TOOLS doit être une liste non vide."""
        assert isinstance(TOOLS, list)
        assert len(TOOLS) > 0

    def test_outils_obligatoires_présents(self):
        """Les 5 outils obligatoires doivent être définis."""
        noms = {t["function"]["name"] for t in TOOLS}
        assert "stats_generales" in noms
        assert "analyse_matieres" in noms
        assert "questions_faibles" in noms
        assert "notions_a_revoir" in noms
        assert "detail_question" in noms

    def test_chaque_outil_a_type_function(self):
        """Chaque outil doit avoir type='function'."""
        for outil in TOOLS:
            assert outil["type"] == "function"
            assert "function" in outil
            assert "name" in outil["function"]
            assert "description" in outil["function"]
            assert "parameters" in outil["function"]

    def test_detail_question_a_paramètre_obligatoire(self):
        """L'outil 'detail_question' doit avoir 'question_id' en paramètre requis."""
        outil = next(t for t in TOOLS if t["function"]["name"] == "detail_question")
        params = outil["function"]["parameters"]
        assert "question_id" in params["properties"]
        assert "question_id" in params["required"]


# ─────────────────────────────────────────────────────────────────────────────
# Tests : _execute_tool()
# ─────────────────────────────────────────────────────────────────────────────

class TestExecuteTool:

    def test_stats_generales(self):
        """stats_generales doit retourner les statistiques générales."""
        result = _execute_tool("stats_generales", {}, RESULTATS_TEST)
        assert result["outil"] == "stats_generales"
        assert "resultat" in result
        assert result["resultat"]["nb_etudiants"] == 30

    def test_analyse_matieres(self):
        """analyse_matieres doit retourner la liste des matières."""
        result = _execute_tool("analyse_matieres", {}, RESULTATS_TEST)
        assert result["outil"] == "analyse_matieres"
        assert isinstance(result["resultat"], list)
        assert len(result["resultat"]) == 3

    def test_questions_faibles_sans_paramètre(self):
        """questions_faibles sans n doit retourner 5 questions max."""
        result = _execute_tool("questions_faibles", {}, RESULTATS_TEST)
        assert result["outil"] == "questions_faibles"
        assert isinstance(result["resultat"], list)

    def test_questions_faibles_avec_n(self):
        """questions_faibles avec n=2 doit retourner 2 questions max."""
        result = _execute_tool("questions_faibles", {"n": 2}, RESULTATS_TEST)
        assert len(result["resultat"]) <= 2

    def test_notions_a_revoir(self):
        """notions_a_revoir doit retourner la liste des notions sous le seuil."""
        result = _execute_tool("notions_a_revoir", {}, RESULTATS_TEST)
        assert result["outil"] == "notions_a_revoir"
        assert isinstance(result["resultat"], list)
        notions = [n["notion"] for n in result["resultat"]]
        assert "Boucles" in notions

    def test_detail_question_existante(self):
        """detail_question pour une question existante doit retourner ses détails."""
        result = _execute_tool("detail_question", {"question_id": "Q07"}, RESULTATS_TEST)
        assert result["outil"] == "detail_question"
        assert result["resultat"] is not None
        assert result["resultat"]["id"] == "Q07"

    def test_detail_question_inexistante(self):
        """detail_question pour une question inconnue doit retourner resultat=None."""
        result = _execute_tool("detail_question", {"question_id": "Q99"}, RESULTATS_TEST)
        assert result["resultat"] is None
        assert "message" in result

    def test_detail_question_sans_id_leve_keyerror(self):
        """detail_question sans question_id doit lever KeyError."""
        with pytest.raises(KeyError, match="question_id"):
            _execute_tool("detail_question", {}, RESULTATS_TEST)

    def test_outil_inconnu_retourne_erreur(self):
        """Un outil inconnu doit retourner un dict avec la clé 'erreur'."""
        result = _execute_tool("outil_inventé", {}, RESULTATS_TEST)
        assert "erreur" in result
        assert "outil_inventé" in result["erreur"]

    def test_résultats_ne_contiennent_pas_de_df(self):
        """Les résultats retournés ne doivent pas contenir de DataFrame."""
        # S'assurer qu'aucun outil ne retourne des données individuelles
        for nom in ["stats_generales", "analyse_matieres", "notions_a_revoir"]:
            result = _execute_tool(nom, {}, RESULTATS_TEST)
            # Le résultat doit être un dict ou une liste, jamais un objet complexe non-sérialisable
            assert isinstance(result, dict)
            # Doit être sérialisable en JSON (données agrégées uniquement)
            json.dumps(result)  # Ne doit pas lever d'exception


# ─────────────────────────────────────────────────────────────────────────────
# Tests : generate_recommendations()
# ─────────────────────────────────────────────────────────────────────────────

class TestGenerateRecommendations:

    def _recos_llm_valides(self) -> str:
        """Réponse JSON valide simulée par le LLM."""
        recos = [
            {
                "notion": "Boucles",
                "matiere": "Python",
                "constat": "Le taux de maîtrise est de 32 %.",
                "chiffre": "32 %",
                "cause_possible": "Difficultés possibles avec les conditions d'arrêt.",
                "action": "Organiser un atelier pratique sur les boucles for et while.",
                "source": "llm",
            },
            {
                "notion": "Pointeurs",
                "matiere": "C",
                "constat": "Le taux de maîtrise est de 20 %.",
                "chiffre": "20 %",
                "cause_possible": "Concept abstrait difficile à visualiser.",
                "action": "Utiliser des schémas mémoire pour illustrer les pointeurs.",
                "source": "llm",
            },
        ]
        return json.dumps(recos)

    def test_génère_recos_depuis_llm(self, monkeypatch):
        """generate_recommendations() doit retourner des recos validées du LLM."""
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content=self._recos_llm_valides()
        )

        recos = generate_recommendations(RESULTATS_TEST, client=fake_client)
        assert len(recos) >= 1
        for reco in recos:
            assert reco["source"] == "llm"

    def test_bascule_fallback_si_llm_indisponible(self, monkeypatch):
        """Si le LLM est indisponible, les recos de secours doivent être retournées."""
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.60)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)

        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = LLMUnavailableError(
            mode="local", reason="Connexion refusée"
        )

        recos = generate_recommendations(RESULTATS_TEST, client=fake_client)
        assert len(recos) >= 1
        for reco in recos:
            assert reco["source"] == "regles"

    def test_bascule_fallback_si_json_invalide(self, monkeypatch):
        """Si le LLM retourne du JSON invalide, les recos de secours doivent être utilisées."""
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.60)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content="Ceci n'est pas du JSON valide !!! {{{}"
        )

        recos = generate_recommendations(RESULTATS_TEST, client=fake_client)
        assert all(r["source"] == "regles" for r in recos)

    def test_recos_llm_invalides_sont_rejetées(self, monkeypatch):
        """Les recos LLM contenant des notions inventées doivent être rejetées."""
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.60)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)

        recos_inventées = json.dumps([
            {
                "notion": "Notion Inventée",
                "matiere": "Matière Inventée",
                "constat": "Taux de 99 %.",
                "chiffre": "99 %",
                "cause_possible": "Hypothèse inventée.",
                "action": "Action inventée.",
                "source": "llm",
            }
        ])

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content=recos_inventées
        )

        recos = generate_recommendations(RESULTATS_TEST, client=fake_client)
        # Toutes les recos LLM invalides → basculement sur fallback
        assert all(r["source"] == "regles" for r in recos)

    def test_résultats_sans_notions_retourne_vide(self, monkeypatch):
        """Sans notions à revoir ni questions faibles, retourne une liste vide."""
        recos = generate_recommendations(
            {"notions_a_revoir": [], "questions_faibles": []},
            client=MagicMock(),
        )
        assert recos == []

    def test_client_injecté_utilisé(self, monkeypatch):
        """generate_recommendations() doit utiliser le client injecté."""
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content=self._recos_llm_valides()
        )

        generate_recommendations(RESULTATS_TEST, client=fake_client)
        # Le client injecté doit avoir été appelé
        assert fake_client.chat.completions.create.called


# ─────────────────────────────────────────────────────────────────────────────
# Tests : ask_agent()
# ─────────────────────────────────────────────────────────────────────────────

class TestAskAgent:

    # ── Mode context ──────────────────────────────────────────────────────────

    def test_mode_context_retourne_réponse(self, monkeypatch):
        """En mode context, ask_agent() doit retourner une réponse textuelle."""
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content="La matière la plus difficile est C avec 40 % de réussite."
        )

        reponse = ask_agent(
            question="Quelle matière est la plus difficile ?",
            resultats=RESULTATS_TEST,
            client=fake_client,
        )
        assert isinstance(reponse, str)
        assert len(reponse) > 0

    def test_mode_context_injecte_données_dans_prompt(self, monkeypatch):
        """En mode context, les données doivent être incluses dans le prompt."""
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response()

        ask_agent(
            question="Résume les résultats.",
            resultats=RESULTATS_TEST,
            client=fake_client,
        )

        call_kwargs = fake_client.chat.completions.create.call_args[1]
        messages_envoyés = call_kwargs.get("messages", [])
        # Le contenu du message utilisateur doit contenir des données JSON
        contenu_user = " ".join(
            m.get("content", "") for m in messages_envoyés if m.get("role") == "user"
        )
        assert "Python" in contenu_user or "matieres" in contenu_user

    def test_mode_context_sans_données_retourne_message_poli(self, monkeypatch):
        """En mode context sans données, retourne un message d'excuse."""
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")

        reponse = ask_agent(
            question="Quelle est la moyenne générale ?",
            resultats={},  # Résultats vides
            client=MagicMock(),
        )
        assert isinstance(reponse, str)
        assert len(reponse) > 10  # Doit contenir un message d'excuse

    # ── Mode tools ────────────────────────────────────────────────────────────

    def test_mode_tools_retourne_réponse_finale(self, monkeypatch):
        """En mode tools avec réponse directe (stop), retourne la réponse."""
        monkeypatch.setattr(config, "AGENT_MODE", "tools")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_TOOL_ITERATIONS", 3)
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content="La matière la plus faible est C.",
            finish_reason="stop",
        )

        reponse = ask_agent(
            question="Quelle matière présente les résultats les plus faibles ?",
            resultats=RESULTATS_TEST,
            client=fake_client,
        )
        assert isinstance(reponse, str)
        assert len(reponse) > 0

    def test_mode_tools_exécute_outil_et_répond(self, monkeypatch):
        """En mode tools, l'agent doit exécuter l'outil demandé puis formuler une réponse."""
        monkeypatch.setattr(config, "AGENT_MODE", "tools")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_TOOL_ITERATIONS", 3)
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)

        # Premier appel : le LLM demande l'outil "stats_generales"
        tc = _make_tool_call("stats_generales", {})
        response_avec_outil = _make_fake_response(
            content="",
            finish_reason="tool_calls",
            tool_calls=[tc],
        )
        # Deuxième appel : le LLM formule la réponse finale
        response_finale = _make_fake_response(
            content="La classe compte 30 étudiants avec une moyenne de 11.5.",
            finish_reason="stop",
        )

        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = [
            response_avec_outil,
            response_finale,
        ]

        reponse = ask_agent(
            question="Combien d'étudiants sont dans la classe ?",
            resultats=RESULTATS_TEST,
            client=fake_client,
        )
        assert isinstance(reponse, str)
        assert len(reponse) > 0
        # Le client doit avoir été appelé 2 fois (1 pour l'outil + 1 pour la réponse)
        assert fake_client.chat.completions.create.call_count == 2

    def test_mode_tools_limite_itérations(self, monkeypatch):
        """En mode tools, les appels doivent être limités à MAX_TOOL_ITERATIONS."""
        monkeypatch.setattr(config, "AGENT_MODE", "tools")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_TOOL_ITERATIONS", 3)
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)

        # Le LLM demande des outils indéfiniment
        tc = _make_tool_call("stats_generales", {})
        response_infinie = _make_fake_response(
            content="",
            finish_reason="tool_calls",
            tool_calls=[tc],
        )
        # Après la limite, retourne une réponse finale
        response_finale = _make_fake_response(
            content="Voici ce que j'ai trouvé.",
            finish_reason="stop",
        )

        # 3 itérations tool_calls + 1 appel final de synthèse = 4 appels max
        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = (
            [response_infinie] * 3 + [response_finale]
        )

        reponse = ask_agent(
            question="Question de test.",
            resultats=RESULTATS_TEST,
            client=fake_client,
        )
        assert isinstance(reponse, str)
        # Le nombre d'appels doit être <= MAX_TOOL_ITERATIONS + 1 (synthèse finale)
        assert fake_client.chat.completions.create.call_count <= 4

    # ── Cas particuliers ──────────────────────────────────────────────────────

    def test_question_vide_retourne_message_invite(self, monkeypatch):
        """Une question vide doit retourner un message invitant à poser une question."""
        monkeypatch.setattr(config, "AGENT_MODE", "context")

        reponse = ask_agent(
            question="",
            resultats=RESULTATS_TEST,
            client=MagicMock(),
        )
        assert isinstance(reponse, str)
        assert len(reponse) > 0

    def test_historique_pris_en_compte(self, monkeypatch):
        """L'historique fourni doit être inclus dans les messages envoyés au LLM."""
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)

        historique = [
            {"role": "user", "content": "Question précédente"},
            {"role": "assistant", "content": "Réponse précédente"},
        ]

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response()

        ask_agent(
            question="Question suivante",
            resultats=RESULTATS_TEST,
            historique=historique,
            client=fake_client,
        )

        call_kwargs = fake_client.chat.completions.create.call_args[1]
        messages_envoyés = call_kwargs.get("messages", [])
        # L'historique doit être présent dans les messages
        contenus = [m.get("content", "") for m in messages_envoyés]
        assert any("Question précédente" in c for c in contenus)

    def test_historique_limité(self, monkeypatch):
        """L'historique doit être tronqué selon MAX_HISTORY_TURNS."""
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 2)  # Très petit

        # Historique de 10 tours (20 messages)
        historique = []
        for i in range(10):
            historique.append({"role": "user", "content": f"Question {i}"})
            historique.append({"role": "assistant", "content": f"Réponse {i}"})

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response()

        ask_agent(
            question="Nouvelle question",
            resultats=RESULTATS_TEST,
            historique=historique,
            client=fake_client,
        )

        call_kwargs = fake_client.chat.completions.create.call_args[1]
        messages_envoyés = call_kwargs.get("messages", [])
        # Avec MAX_HISTORY_TURNS=2, max 4 messages d'historique + system + user
        total_messages = len(messages_envoyés)
        # System(1) + historique tronqué(4 max) + user(1) = 6 max
        assert total_messages <= 6 + 1  # Marge d'un message pour le contexte injecté

    def test_llm_indisponible_retourne_message_erreur(self, monkeypatch):
        """Si le LLM est indisponible, ask_agent() doit retourner un message d'erreur."""
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)

        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = LLMUnavailableError(
            mode="local", reason="Connexion refusée"
        )

        reponse = ask_agent(
            question="Quelle est la moyenne ?",
            resultats=RESULTATS_TEST,
            client=fake_client,
        )
        assert isinstance(reponse, str)
        assert len(reponse) > 0  # Doit retourner un message d'excuse

    def test_client_injecté_utilisé(self, monkeypatch):
        """ask_agent() doit utiliser le client injecté et non en créer un nouveau."""
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response()

        with patch("modules.agent.get_client") as mock_get_client:
            ask_agent(
                question="Test",
                resultats=RESULTATS_TEST,
                client=fake_client,
            )
            # get_client() ne doit PAS être appelé car un client est injecté
            mock_get_client.assert_not_called()

    def test_mode_inconnu_bascule_sur_context(self, monkeypatch):
        """Un AGENT_MODE inconnu doit basculer sur le mode context."""
        monkeypatch.setattr(config, "AGENT_MODE", "mode_inexistant")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)

        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content="Réponse en mode context de secours."
        )

        reponse = ask_agent(
            question="Question test",
            resultats=RESULTATS_TEST,
            client=fake_client,
        )
        assert isinstance(reponse, str)
        assert len(reponse) > 0
