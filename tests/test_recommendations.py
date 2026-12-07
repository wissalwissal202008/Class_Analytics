"""
tests/test_recommendations.py – Tests unitaires pour modules/recommendations.py.
Mis à jour CDC 4.4.6 : colonnes Wissal en majuscules, clés stats_generales/par_matiere,
SEUIL_MAITRISE = 0.5.
"""

import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import config
from modules.recommendations import (
    fallback_recommendations,
    validate_recommendation,
    REQUIRED_FIELDS,
)

# ─────────────────────────────────────────────────────────────────────────────
# Fixtures CDC 4.4.6 – colonnes en majuscules (format Wissal)
# ─────────────────────────────────────────────────────────────────────────────

RESULTATS_COMPLETS = {
    "stats_generales": {
        "nb_etudiants": 30,
        "moyenne_generale": 11.5,
        "taux_reussite_global": 0.60,
    },
    "par_matiere": [
        {"Matiere": "Python",        "moyenne": 10.0, "Taux_reussite": 0.50},
        {"Matiere": "Algorithmique", "moyenne": 12.0, "Taux_reussite": 0.65},
    ],
    "notions_a_revoir": [
        {"Notion": "Boucles",     "Matiere": "Python",        "Taux_maitrise": 0.32},
        {"Notion": "Récursivité", "Matiere": "Algorithmique", "Taux_maitrise": 0.45},
    ],
    "questions_faibles": [
        {"Question_ID": "Q07", "Notion": "Boucles",   "Matiere": "Python", "Taux_reussite": 0.30},
        {"Question_ID": "Q12", "Notion": "Pointeurs", "Matiere": "C",      "Taux_reussite": 0.20},
    ],
}

RESULTATS_VIDES = {
    "stats_generales": {},
    "par_matiere": [],
    "notions_a_revoir": [],
    "questions_faibles": [],
}


# ─────────────────────────────────────────────────────────────────────────────
# Tests : fallback_recommendations()
# ─────────────────────────────────────────────────────────────────────────────

class TestFallbackRecommendations:

    def test_génère_recos_pour_notions_faibles(self, monkeypatch):
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        recos = fallback_recommendations(RESULTATS_COMPLETS)
        assert len(recos) >= 2
        notions = [r["notion"] for r in recos]
        assert "Boucles" in notions
        assert "Récursivité" in notions

    def test_chaque_reco_a_les_champs_requis(self, monkeypatch):
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        recos = fallback_recommendations(RESULTATS_COMPLETS)
        for reco in recos:
            for field in REQUIRED_FIELDS:
                assert field in reco, f"Champ manquant : {field}"
                assert reco[field] is not None
                assert str(reco[field]).strip() != ""

    def test_source_est_regles(self, monkeypatch):
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        recos = fallback_recommendations(RESULTATS_COMPLETS)
        assert all(r["source"] == "regles" for r in recos)

    def test_résultats_vides_retourne_liste_vide(self, monkeypatch):
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        recos = fallback_recommendations(RESULTATS_VIDES)
        assert recos == []

    def test_notion_au_dessus_du_seuil_ignorée(self, monkeypatch):
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        resultats = {
            "notions_a_revoir": [
                # Taux_maitrise > SEUIL_MAITRISE (0.5) → ignoré
                {"Notion": "Fonctions", "Matiere": "Python", "Taux_maitrise": 0.75},
            ],
            "questions_faibles": [],
            "par_matiere": [],
        }
        recos = fallback_recommendations(resultats)
        assert recos == []

    def test_taux_en_pourcentage_géré(self, monkeypatch):
        """Taux exprimé en % (ex. 32) doit être converti (32 → 0.32)."""
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        resultats = {
            "notions_a_revoir": [
                {"Notion": "Héritage", "Matiere": "POO", "Taux_maitrise": 32},  # 32% = 0.32
            ],
            "questions_faibles": [],
            "par_matiere": [],
        }
        recos = fallback_recommendations(resultats)
        assert len(recos) == 1
        assert recos[0]["notion"] == "Héritage"

    def test_chiffre_contient_le_taux(self, monkeypatch):
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        resultats = {
            "notions_a_revoir": [
                {"Notion": "Boucles", "Matiere": "Python", "Taux_maitrise": 0.32},
            ],
            "questions_faibles": [],
            "par_matiere": [],
        }
        recos = fallback_recommendations(resultats)
        assert len(recos) == 1
        assert "32" in recos[0]["chiffre"]

    def test_pas_de_doublons_de_notions(self, monkeypatch):
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        # "Boucles" dans notions_a_revoir ET questions_faibles
        recos = fallback_recommendations(RESULTATS_COMPLETS)
        notions = [r["notion"] for r in recos]
        assert notions.count("Boucles") == 1

    def test_colonnes_minuscules_aussi_supportées(self, monkeypatch):
        """Rétrocompatibilité : colonnes minuscules (ancien format) doivent fonctionner."""
        monkeypatch.setattr(config, "SEUIL_MAITRISE", 0.5)
        monkeypatch.setattr(config, "SEUIL_QUESTION_FAIBLE", 0.50)
        resultats = {
            "notions_a_revoir": [
                {"notion": "Variables", "matiere": "Python", "taux_maitrise": 0.35},
            ],
            "questions_faibles": [],
            "par_matiere": [],
        }
        recos = fallback_recommendations(resultats)
        assert len(recos) == 1
        assert recos[0]["notion"] == "Variables"


# ─────────────────────────────────────────────────────────────────────────────
# Tests : validate_recommendation()
# ─────────────────────────────────────────────────────────────────────────────

class TestValidateRecommendation:

    def _reco_valide(self):
        return {
            "notion": "Boucles",
            "matiere": "Python",
            "constat": "Le taux de maîtrise est de 32 %.",
            "chiffre": "32 %",
            "cause_possible": "Difficultés possibles.",
            "action": "Organiser un atelier.",
            "source": "llm",
        }

    def test_recommandation_valide_acceptée(self):
        assert validate_recommendation(self._reco_valide(), RESULTATS_COMPLETS) is True

    def test_champ_manquant_rejeté(self):
        reco = self._reco_valide()
        del reco["action"]
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_champ_vide_rejeté(self):
        reco = self._reco_valide()
        reco["constat"] = ""
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_champ_none_rejeté(self):
        reco = self._reco_valide()
        reco["matiere"] = None
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_notion_inventée_rejetée(self):
        reco = self._reco_valide()
        reco["notion"] = "Notion Inventée Inexistante"
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_question_sans_notion_et_id_existant_acceptée(self):
        resultats = {
            **RESULTATS_COMPLETS,
            "questions_faibles": [
                {"Question_ID": "Q1", "Notion": "Non renseignée", "Matiere": "Python", "Taux_reussite": 0.30},
            ],
        }
        reco = {
            **self._reco_valide(),
            "notion": "Question Q1",
            "chiffre": "30 %",
        }
        assert validate_recommendation(reco, resultats) is True

    def test_question_sans_notion_et_id_inexistant_rejetée(self):
        resultats = {
            **RESULTATS_COMPLETS,
            "questions_faibles": [
                {"Question_ID": "Q1", "Notion": "Non renseignée", "Matiere": "Python", "Taux_reussite": 0.30},
            ],
        }
        reco = {
            **self._reco_valide(),
            "notion": "Question Q2",
            "chiffre": "30 %",
        }
        assert validate_recommendation(reco, resultats) is False

    def test_libelle_question_mal_formé_rejeté(self):
        reco = {**self._reco_valide(), "notion": "Question Q inconnue"}
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_matière_inventée_rejetée(self):
        reco = self._reco_valide()
        reco["matiere"] = "Matière Inventée"
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_chiffre_inventé_rejeté(self):
        reco = self._reco_valide()
        reco["chiffre"] = "99 %"
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is False

    def test_résultats_vides_acceptent_sans_contrainte(self):
        reco = self._reco_valide()
        result = validate_recommendation(reco, RESULTATS_VIDES)
        assert isinstance(result, bool)

    def test_notion_insensible_à_la_casse(self):
        reco = self._reco_valide()
        reco["notion"] = "boucles"
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is True

    def test_matière_insensible_à_la_casse(self):
        reco = self._reco_valide()
        reco["matiere"] = "python"
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is True

    def test_chiffre_décimal_accepté(self):
        reco = self._reco_valide()
        reco["chiffre"] = "0.32"
        assert validate_recommendation(reco, RESULTATS_COMPLETS) is True
