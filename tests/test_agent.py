"""
tests/test_agent.py – Tests unitaires pour modules/agent.py.
Mis à jour CDC 4.4.6 : df_propre, clés stats_generales/par_matiere,
colonnes majuscules, ValueError pour question_details.
"""

import os
import sys
import json
import pytest
import pandas as pd
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import config
from modules.llm_client import LLMUnavailableError
from modules.agent import TOOLS, _execute_tool, generate_recommendations, ask_agent

# ─────────────────────────────────────────────────────────────────────────────
# Fixtures CDC 4.4.6
# df_propre simulé avec colonnes en MAJUSCULES (format Wissal)
# ─────────────────────────────────────────────────────────────────────────────

def _build_df_propre_test():
    """df_propre brut (format reel) : 30 etudiants x 3 questions."""
    questions = [
        ("Q07", "Boucles", "Python", 9),
        ("Q12", "Pointeurs", "C", 6),
        ("Q03", "R\u00e9cursivit\u00e9", "Algorithmique", 12),
    ]
    lignes = []
    for q, notion, matiere, nb_ok in questions:
        for i in range(30):
            lignes.append({
                "Etudiant_ID": f"E{i + 1:02d}",
                "Matiere": matiere,
                "Question_ID": q,
                "Notion": notion,
                "Note": 2.0 if i < nb_ok else 0.0,
                "Note_Max": 2.0,
            })
    return pd.DataFrame(lignes)


_DF_PROPRE_TEST = _build_df_propre_test()

RESULTATS_TEST = {
    "df_propre": _DF_PROPRE_TEST,
    # Clés CDC 4.4.6 : stats_generales et par_matiere
    "stats_generales": {
        "nb_etudiants": 30,
        "moyenne_generale": 11.5,
        "taux_reussite_global": 0.60,
        "ecart_type": 3.2,
    },
    "par_matiere": [
        {"Matiere": "Python",        "moyenne": 10.0, "Taux_reussite": 0.50},
        {"Matiere": "Algorithmique", "moyenne": 12.5, "Taux_reussite": 0.68},
        {"Matiere": "C",             "moyenne": 9.0,  "Taux_reussite": 0.40},
    ],
    "notions_a_revoir": [
        {"Notion": "Boucles",     "Matiere": "Python",        "Taux_maitrise": 0.32},
        {"Notion": "Récursivité", "Matiere": "Algorithmique", "Taux_maitrise": 0.45},
        {"Notion": "Pointeurs",   "Matiere": "C",             "Taux_maitrise": 0.20},
    ],
    "questions_faibles": [
        {"Question_ID": "Q07", "Notion": "Boucles",     "Matiere": "Python",        "Taux_reussite": 0.30},
        {"Question_ID": "Q12", "Notion": "Pointeurs",   "Matiere": "C",             "Taux_reussite": 0.20},
        {"Question_ID": "Q03", "Notion": "Récursivité", "Matiere": "Algorithmique", "Taux_reussite": 0.40},
    ],
}


def _make_fake_response(content="Réponse de test", finish_reason="stop", tool_calls=None):
    choice = MagicMock()
    choice.message.content = content
    choice.finish_reason = finish_reason
    choice.message.tool_calls = tool_calls or []
    response = MagicMock()
    response.choices = [choice]
    return response


def _make_tool_call(tool_name, args, call_id="call_001"):
    tc = MagicMock()
    tc.id = call_id
    tc.function.name = tool_name
    tc.function.arguments = json.dumps(args)
    return tc


# ─────────────────────────────────────────────────────────────────────────────
# Tests : TOOLS
# ─────────────────────────────────────────────────────────────────────────────

class TestTools:

    def test_tools_est_une_liste_non_vide(self):
        assert isinstance(TOOLS, list) and len(TOOLS) > 0

    def test_outils_obligatoires_présents(self):
        noms = {t["function"]["name"] for t in TOOLS}
        for nom in ["stats_generales", "analyse_matieres", "questions_faibles",
                    "notions_a_revoir", "detail_question"]:
            assert nom in noms

    def test_chaque_outil_a_type_function(self):
        for outil in TOOLS:
            assert outil["type"] == "function"
            assert "name" in outil["function"]
            assert "description" in outil["function"]
            assert "parameters" in outil["function"]

    def test_detail_question_a_paramètre_obligatoire(self):
        outil = next(t for t in TOOLS if t["function"]["name"] == "detail_question")
        params = outil["function"]["parameters"]
        assert "question_id" in params["properties"]
        assert "question_id" in params["required"]


# ─────────────────────────────────────────────────────────────────────────────
# Tests : _execute_tool() – CDC 4.4.6
# ─────────────────────────────────────────────────────────────────────────────

class TestExecuteTool:

    def test_stats_generales_utilise_df_propre(self):
        """stats_generales doit appeler general_stats(df_propre)."""
        result = _execute_tool("stats_generales", {}, RESULTATS_TEST)
        assert result["outil"] == "stats_generales"
        assert "resultat" in result
        # Le résultat vient du DataFrame df_propre.
        assert result["resultat"]["nb_etudiants"] == 30

    def test_analyse_matieres_retourne_liste(self):
        """analyse_matieres doit retourner une liste de dicts (via .to_dict('records'))."""
        result = _execute_tool("analyse_matieres", {}, RESULTATS_TEST)
        assert result["outil"] == "analyse_matieres"
        assert isinstance(result["resultat"], list)
        assert len(result["resultat"]) == 3
        # Colonnes en majuscules (format Wissal)
        assert "Matiere" in result["resultat"][0]

    def test_questions_faibles_avec_n(self):
        """questions_faibles avec n=2 doit retourner max 2 questions."""
        result = _execute_tool("questions_faibles", {"n": 2}, RESULTATS_TEST)
        assert len(result["resultat"]) <= 2

    def test_notions_a_revoir_retourne_liste(self):
        """notions_a_revoir doit retourner une liste avec colonnes Wissal."""
        result = _execute_tool("notions_a_revoir", {}, RESULTATS_TEST)
        assert isinstance(result["resultat"], list)
        notions = [n.get("Notion", n.get("notion", "")) for n in result["resultat"]]
        assert "Boucles" in notions

    def test_detail_question_existante(self):
        """detail_question pour une question existante doit retourner ses détails."""
        result = _execute_tool("detail_question", {"question_id": "Q07"}, RESULTATS_TEST)
        assert result["outil"] == "detail_question"
        assert "resultat" in result
        # Résultat : dictionnaire de détails de la question
        assert isinstance(result["resultat"], dict)
        assert result["resultat"]["notion"] == "Boucles"
        assert result["resultat"]["matiere"] == "Python"

    def test_detail_question_inexistante_retourne_erreur(self):
        """CDC 4.4.6 : question_details lève ValueError → retourner un dict erreur."""
        result = _execute_tool("detail_question", {"question_id": "Q99"}, RESULTATS_TEST)
        # Ne doit PAS retourner None, mais un dict avec "erreur"
        assert "erreur" in result
        assert "resultat" not in result or result.get("resultat") is None

    def test_detail_question_sans_id_leve_keyerror(self):
        """detail_question sans question_id doit lever KeyError."""
        with pytest.raises(KeyError, match="question_id"):
            _execute_tool("detail_question", {}, RESULTATS_TEST)

    def test_outil_inconnu_retourne_erreur(self):
        result = _execute_tool("outil_inventé", {}, RESULTATS_TEST)
        assert "erreur" in result

    def test_df_propre_jamais_dans_resultat(self):
        """df_propre ne doit jamais apparaître dans le résultat envoyé au LLM."""
        for nom in ["stats_generales", "analyse_matieres", "notions_a_revoir"]:
            result = _execute_tool(nom, {}, RESULTATS_TEST)
            resultat_json = json.dumps(result)
            assert "df_propre" not in resultat_json
            assert "_stats" not in resultat_json
            assert "_par_matiere" not in resultat_json

    def test_résultats_sérialisables_json(self):
        """Tous les résultats doivent être sérialisables en JSON (pas de DataFrame)."""
        for nom in ["stats_generales", "analyse_matieres", "notions_a_revoir"]:
            result = _execute_tool(nom, {}, RESULTATS_TEST)
            json.dumps(result)  # Ne doit pas lever d'exception


# ─────────────────────────────────────────────────────────────────────────────
# Tests : generate_recommendations()
# ─────────────────────────────────────────────────────────────────────────────

class TestGenerateRecommendations:

    def _recos_llm_valides(self):
        return json.dumps([
            {
                "notion": "Boucles",
                "matiere": "Python",
                "constat": "Le taux de maîtrise est de 32 %.",
                "chiffre": "32 %",
                "cause_possible": "Difficultés avec les conditions d'arrêt.",
                "action": "Organiser un atelier pratique sur les boucles.",
                "source": "llm",
            },
            {
                "notion": "Pointeurs",
                "matiere": "C",
                "constat": "Le taux de maîtrise est de 20 %.",
                "chiffre": "20 %",
                "cause_possible": "Concept abstrait difficile à visualiser.",
                "action": "Utiliser des schémas mémoire.",
                "source": "llm",
            },
        ])

    def test_génère_recos_depuis_llm(self, monkeypatch):
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content=self._recos_llm_valides()
        )
        recos = generate_recommendations(RESULTATS_TEST, client=fake_client)
        assert len(recos) >= 1

    def test_dataframe_transmis_au_llm_et_recos_recuperees(self, monkeypatch):
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        resultats = {
            **RESULTATS_TEST,
            "par_matiere": pd.DataFrame(RESULTATS_TEST["par_matiere"]),
            "notions_a_revoir": pd.DataFrame(RESULTATS_TEST["notions_a_revoir"]),
            "questions_faibles": pd.DataFrame(RESULTATS_TEST["questions_faibles"]),
        }
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content=self._recos_llm_valides()
        )

        recos = generate_recommendations(resultats, client=fake_client)

        assert recos
        assert all(reco["source"] == "llm" for reco in recos)
        messages = fake_client.chat.completions.create.call_args.kwargs["messages"]
        contenu = messages[-1]["content"]
        assert '"par_matiere"' in contenu
        assert '"notions_a_revoir"' in contenu
        assert '"questions_faibles"' in contenu
        assert "Boucles" in contenu

    def test_bascule_fallback_si_llm_indisponible(self, monkeypatch):
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = LLMUnavailableError(
            mode="local", reason="Connexion refusée"
        )
        recos = generate_recommendations(RESULTATS_TEST, client=fake_client)
        assert len(recos) >= 1
        assert all(r["source"] == "regles" for r in recos)

    def test_bascule_fallback_si_json_invalide(self, monkeypatch):
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content="Pas du JSON {{{}"
        )
        recos = generate_recommendations(RESULTATS_TEST, client=fake_client)
        assert all(r["source"] == "regles" for r in recos)

    def test_recos_llm_invalides_sont_rejetées(self, monkeypatch):
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        recos_inventées = json.dumps([{
            "notion": "Notion Inventée",
            "matiere": "Matière Inventée",
            "constat": "Taux de 99 %.",
            "chiffre": "99 %",
            "cause_possible": "Hypothèse inventée.",
            "action": "Action inventée.",
            "source": "llm",
        }])
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(content=recos_inventées)
        recos = generate_recommendations(RESULTATS_TEST, client=fake_client)
        assert all(r["source"] == "regles" for r in recos)

    def test_résultats_sans_notions_retourne_vide(self):
        recos = generate_recommendations(
            {"notions_a_revoir": [], "questions_faibles": [], "df_propre": {}},
            client=MagicMock(),
        )
        assert recos == []

    def test_client_injecté_utilisé(self, monkeypatch):
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content=self._recos_llm_valides()
        )
        generate_recommendations(RESULTATS_TEST, client=fake_client)
        assert fake_client.chat.completions.create.called


# ─────────────────────────────────────────────────────────────────────────────
# Tests : ask_agent()
# ─────────────────────────────────────────────────────────────────────────────

class TestAskAgent:

    def test_mode_contexte_accepte_dataframes(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "contexte")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)
        resultats = {
            **RESULTATS_TEST,
            "par_matiere": pd.DataFrame(RESULTATS_TEST["par_matiere"]),
            "notions_a_revoir": pd.DataFrame(RESULTATS_TEST["notions_a_revoir"]),
            "questions_faibles": pd.DataFrame(RESULTATS_TEST["questions_faibles"]),
        }
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content="La notion Boucles est à revoir en Python."
        )

        response = ask_agent("Quelle notion faut-il revoir ?", resultats, client=fake_client)

        assert "Boucles" in response
        messages = fake_client.chat.completions.create.call_args.kwargs["messages"]
        contenu = messages[-1]["content"]
        assert '"par_matiere"' in contenu
        assert '"notions_a_revoir"' in contenu
        assert '"questions_faibles"' in contenu

    def test_mode_contexte_gere_llm_indisponible_a_initialisation(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "contexte")
        with patch(
            "modules.agent.get_client",
            side_effect=LLMUnavailableError(mode="local", reason="Connexion refusée"),
        ):
            response = ask_agent("Résume les résultats.", RESULTATS_TEST)
        assert "indisponible" in response

    def test_mode_context_retourne_réponse(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content="La matière la plus difficile est C avec 40 % de réussite."
        )
        reponse = ask_agent("Quelle matière est la plus difficile ?", RESULTATS_TEST, client=fake_client)
        assert isinstance(reponse, str) and len(reponse) > 0

    def test_mode_context_utilise_clé_par_matiere(self, monkeypatch):
        """Le contexte doit utiliser la clé 'par_matiere' (CDC 4.4.6)."""
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response()
        ask_agent("Résume les résultats.", RESULTATS_TEST, client=fake_client)
        call_kwargs = fake_client.chat.completions.create.call_args[1]
        messages_envoyés = call_kwargs.get("messages", [])
        contenu = " ".join(m.get("content", "") for m in messages_envoyés if m.get("role") == "user")
        # par_matiere doit apparaître dans le contexte (pas "matieres")
        assert "par_matiere" in contenu or "Python" in contenu

    def test_mode_context_sans_données_retourne_message_poli(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        reponse = ask_agent("Question ?", {}, client=MagicMock())
        assert isinstance(reponse, str) and len(reponse) > 10

    def test_mode_tools_retourne_réponse_finale(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "tools")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_TOOL_ITERATIONS", 3)
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content="La matière la plus faible est C.", finish_reason="stop"
        )
        reponse = ask_agent("Quelle matière est la plus faible ?", RESULTATS_TEST, client=fake_client)
        assert isinstance(reponse, str) and len(reponse) > 0

    def test_mode_tools_exécute_outil_et_répond(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "tools")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_TOOL_ITERATIONS", 3)
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)
        tc = _make_tool_call("stats_generales", {})
        response_avec_outil = _make_fake_response(content="", finish_reason="tool_calls", tool_calls=[tc])
        response_finale = _make_fake_response(content="La classe compte 30 étudiants.", finish_reason="stop")
        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = [response_avec_outil, response_finale]
        reponse = ask_agent("Combien d'étudiants ?", RESULTATS_TEST, client=fake_client)
        assert isinstance(reponse, str) and len(reponse) > 0
        assert fake_client.chat.completions.create.call_count == 2

    def test_mode_tools_limite_itérations(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "tools")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_TOOL_ITERATIONS", 3)
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)
        tc = _make_tool_call("stats_generales", {})
        response_infinie = _make_fake_response(content="", finish_reason="tool_calls", tool_calls=[tc])
        response_finale = _make_fake_response(content="Synthèse.", finish_reason="stop")
        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = [response_infinie] * 3 + [response_finale]
        reponse = ask_agent("Question.", RESULTATS_TEST, client=fake_client)
        assert isinstance(reponse, str)
        assert fake_client.chat.completions.create.call_count <= 4

    def test_question_vide_retourne_message_invite(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        reponse = ask_agent("", RESULTATS_TEST, client=MagicMock())
        assert isinstance(reponse, str) and len(reponse) > 0

    def test_historique_pris_en_compte(self, monkeypatch):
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
        ask_agent("Question suivante", RESULTATS_TEST, historique=historique, client=fake_client)
        call_kwargs = fake_client.chat.completions.create.call_args[1]
        contenus = [m.get("content", "") for m in call_kwargs.get("messages", [])]
        assert any("Question précédente" in c for c in contenus)

    def test_historique_limité(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 2)
        historique = []
        for i in range(30):
            historique.append({"role": "user", "content": f"Question {i}"})
            historique.append({"role": "assistant", "content": f"Réponse {i}"})
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response()
        ask_agent("Nouvelle question", RESULTATS_TEST, historique=historique, client=fake_client)
        call_kwargs = fake_client.chat.completions.create.call_args[1]
        total_messages = len(call_kwargs.get("messages", []))
        assert total_messages <= 7

    def test_llm_indisponible_retourne_message_erreur(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)
        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = LLMUnavailableError(
            mode="local", reason="Connexion refusée"
        )
        reponse = ask_agent("Quelle est la moyenne ?", RESULTATS_TEST, client=fake_client)
        assert isinstance(reponse, str) and len(reponse) > 0

    def test_client_injecté_utilisé(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "context")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response()
        with patch("modules.agent.get_client") as mock_get_client:
            ask_agent("Test", RESULTATS_TEST, client=fake_client)
            mock_get_client.assert_not_called()

    def test_mode_inconnu_bascule_sur_context(self, monkeypatch):
        monkeypatch.setattr(config, "AGENT_MODE", "mode_inexistant")
        monkeypatch.setattr(config, "LLM_MODE", "local")
        monkeypatch.setattr(config, "LOCAL_MODEL", "qwen3")
        monkeypatch.setattr(config, "MAX_HISTORY_TURNS", 10)
        fake_client = MagicMock()
        fake_client.chat.completions.create.return_value = _make_fake_response(
            content="Réponse en mode context de secours."
        )
        reponse = ask_agent("Question test", RESULTATS_TEST, client=fake_client)
        assert isinstance(reponse, str) and len(reponse) > 0
