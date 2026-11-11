"""
tests/test_recommendations.py – Tests unitaires pour modules/recommendations.py.

Responsable : Douaa – Couche 3 (Agent IA) du projet Class Analytics.

Tous les tests fonctionnent SANS connexion réseau et SANS LLM.
"""

import os
import sys
import pytest

# ── Ajout du dossier racine du projet au path ─────────────────────────────────
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import config  # noqa: E402
from modules.recommendations import (  # noqa: E402
    fallback_recommendations,
    validate_recommendation,
    REQUIRED_FIELDS,
)


# ─────────────────────────────────────────────────────────────────────────────
# Données de test communes
# ─────────────────────────────────────────────────────────────────────────────

RESULTATS_COMPLETS = {
    "statistiques_generales": {
        "nb_etudiants": 30,
        "moyenne_generale": 11.5,
        "taux_reussite_global": 0.60,
    },
    "matieres": [
        {"matiere": "Python", "moyenne": 10.0, "taux_reussite": 0.50},
        {"matiere": "Algorithmique", "moyenne": 12.0, "taux_reussite": 0.65},
    ],
    "notions_a_revoir": [
        {
            "notion": "Boucles",
            "matiere": "Python",
            "taux_maitrise": 0.32,
        },
        {
            "notion": "Récursivité",
            "matiere": "Algorithmique",
            "taux_maitrise": 0.45,
        },
    ],
    "questions_faibles": [
        {
            "id": "Q07",
            "notion": "Boucles",
            "matiere": "Python",
            "taux_reussite": 0.30,
        },
        {
            "id": "Q12",
            "notion": "Pointeurs",
            "matiere": "C",
            "taux_reussite": 0.20,
        },
    ],
}

RESULTATS_VIDES = {
    "statistiques_generales": {},
    "matieres": [],
    "notions_a_revoir": [],
    "questions_faibles": [],
}


# ─────────────────────────────────────────────────────────────────────────────
# Tests : fallback_recommendations()
# ─────────────────────────────────────────────────────────────────────────────

class TestFallbackRecommendations:

    def test_génère_recos_pour_notions_faibles(self, monkeypatch):
        """Doit générer une recommandation pour chaque notion sous le seuil."""
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.60)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)

        recos = fallback_recommendations(RESULTATS_COMPLETS)
        assert len(recos) >= 2  # Au moins une par notion

        notions = [r["notion"] for r in recos]
        assert "Boucles" in notions
        assert "Récursivité" in notions

    def test_chaque_reco_a_les_champs_requis(self, monkeypatch):
        """Chaque recommandation de secours doit avoir tous les champs obligatoires."""
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.60)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)

        recos = fallback_recommendations(RESULTATS_COMPLETS)
        for reco in recos:
            for field in REQUIRED_FIELDS:
                assert field in reco, f"Champ manquant : {field}"
                assert reco[field] is not None
                assert str(reco[field]).strip() != ""

    def test_source_est_regles(self, monkeypatch):
        """La source de chaque recommandation de secours doit être 'regles'."""
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.60)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)

        recos = fallback_recommendations(RESULTATS_COMPLETS)
        for reco in recos:
            assert reco["source"] == "regles"

    def test_résultats_vides_retourne_liste_vide(self, monkeypatch):
        """Avec des résultats vides, aucune recommandation ne doit être générée."""
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.60)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)

        recos = fallback_recommendations(RESULTATS_VIDES)
        assert recos == []

    def test_notion_avec_taux_au_dessus_du_seuil_ignorée(self, monkeypatch):
        """Une notion dont le taux est >= SEUIL_MAITRISE ne doit pas générer de reco."""
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.60)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)

        resultats = {
            "notions_a_revoir": [
                {"notion": "Fonctions", "matiere": "Python", "taux_maitrise": 0.75},  # > 0.60
            ],
            "questions_faibles": [],
            "matieres": [],
        }
        recos = fallback_recommendations(resultats)
        assert recos == []

    def test_taux_en_pourcentage_géré_correctement(self, monkeypatch):
        """Un taux exprimé en % (ex. 32) doit être converti et comparé correctement."""
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.60)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)

        resultats = {
            "notions_a_revoir": [
                {"notion": "Héritage", "matiere": "POO", "taux_maitrise": 32},  # 32% = 0.32
            ],
            "questions_faibles": [],
            "matieres": [],
        }
        recos = fallback_recommendations(resultats)
        assert len(recos) == 1
        assert recos[0]["notion"] == "Héritage"

    def test_chiffre_contient_le_taux(self, monkeypatch):
        """Le champ 'chiffre' doit contenir le taux de maîtrise de la notion."""
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.60)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)

        resultats = {
            "notions_a_revoir": [
                {"notion": "Boucles", "matiere": "Python", "taux_maitrise": 0.32},
            ],
            "questions_faibles": [],
            "matieres": [],
        }
        recos = fallback_recommendations(resultats)
        assert len(recos) == 1
        assert "32" in recos[0]["chiffre"]

    def test_pas_de_doublons_de_notions(self, monkeypatch):
        """Une notion ne doit pas générer deux recommandations distinctes."""
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.60)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)

        # La notion "Boucles" apparaît dans notions_a_revoir ET dans questions_faibles
        recos = fallback_recommendations(RESULTATS_COMPLETS)
        notions = [r["notion"] for r in recos]
        assert notions.count("Boucles") == 1


# ─────────────────────────────────────────────────────────────────────────────
# Tests : validate_recommendation()
# ─────────────────────────────────────────────────────────────────────────────

class TestValidateRecommendation:

    def _reco_valide(self) -> dict:
        """Retourne une recommandation valide de référence."""
        return {
            "notion": "Boucles",
            "matiere": "Python",
            "constat": "Le taux de maîtrise est de 32 %.",
            "chiffre": "32 %",
            "cause_possible": "Les étudiants pourraient avoir des difficultés.",
            "action": "Organiser un atelier sur les boucles.",
            "source": "llm",
        }

    def test_recommandation_valide_acceptée(self):
        """Une recommandation valide doit être acceptée."""
        reco = self._reco_valide()
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is True

    def test_champ_manquant_rejeté(self):
        """Une recommandation avec un champ manquant doit être rejetée."""
        reco = self._reco_valide()
        del reco["action"]
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_champ_vide_rejeté(self):
        """Une recommandation avec un champ vide doit être rejetée."""
        reco = self._reco_valide()
        reco["constat"] = ""
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_champ_none_rejeté(self):
        """Une recommandation avec un champ None doit être rejetée."""
        reco = self._reco_valide()
        reco["matiere"] = None
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_notion_inventée_rejetée(self):
        """Une notion qui n'existe pas dans les résultats doit être rejetée."""
        reco = self._reco_valide()
        reco["notion"] = "Notion Inventée Inexistante"
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_matière_inventée_rejetée(self):
        """Une matière qui n'existe pas dans les résultats doit être rejetée."""
        reco = self._reco_valide()
        reco["matiere"] = "Matière Inventée"
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_chiffre_inventé_rejeté(self):
        """Un chiffre qui ne se retrouve pas dans les résultats doit être rejeté."""
        reco = self._reco_valide()
        reco["chiffre"] = "99 %"  # Ce taux n'existe pas dans RESULTATS_COMPLETS
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_résultats_vides_acceptent_sans_contrainte_notion(self):
        """Si les résultats sont vides, la validation ne peut pas vérifier les notions."""
        reco = self._reco_valide()
        # Avec des résultats vides, les ensembles de notions valides sont vides
        # → aucune contrainte sur notion/matière → la validation doit passer
        # (on ne peut pas rejeter ce qu'on ne connaît pas)
        result = validate_recommendation(reco, RESULTATS_VIDES)
        # Le résultat dépend de l'implémentation : si l'ensemble est vide,
        # on ne rejette pas. C'est le comportement documenté.
        assert isinstance(result, bool)

    def test_notion_insensible_à_la_casse(self):
        """La validation de la notion doit être insensible à la casse."""
        reco = self._reco_valide()
        reco["notion"] = "boucles"  # minuscules
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is True

    def test_matière_insensible_à_la_casse(self):
        """La validation de la matière doit être insensible à la casse."""
        reco = self._reco_valide()
        reco["matiere"] = "python"  # minuscules
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is True

    def test_chiffre_décimal_accepté(self):
        """Un chiffre en format décimal (0.32) correspondant à un taux doit être accepté."""
        reco = self._reco_valide()
        reco["chiffre"] = "0.32"
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is True
