"""Tests des fonctions utilitaires du tableau de bord (modules/dashboard.py)."""

import math

from modules import dashboard

try:
    from tests.fake_results import FAKE_RESULTS
except ModuleNotFoundError:
    from fake_results import FAKE_RESULTS


def test_formater_indicateurs():
    assert dashboard.formater(12.456, "note") == "12,46 / 20"
    assert dashboard.formater(0.64, "pourcentage") == "64 %"
    assert dashboard.formater(64, "pourcentage") == "64 %"  # déjà en %
    assert dashboard.formater(40, "entier") == "40"
    assert dashboard.formater((4.2, 18.0), "intervalle") == "4,20 – 18,00"


def test_formater_valeur_absente():
    assert dashboard.formater(None, "note") == "—"
    assert dashboard.formater(math.nan, "pourcentage") == "—"
    assert dashboard.formater((None, 18.0), "intervalle") == "—"


def test_cles_correspondent_au_pipeline():
    """Toutes les clés obligatoires de CLES existent dans le format de run_analysis."""
    facultatives = {"toutes_questions", "toutes_notions"}
    for role, cle in dashboard.CLES.items():
        if role not in facultatives:
            assert cle in FAKE_RESULTS, cle
    for cle, *_ in dashboard.INDICATEURS:
        for c in cle if isinstance(cle, tuple) else (cle,):
            assert c in FAKE_RESULTS["stats_generales"], c


def test_table_erreurs():
    table = dashboard.table_erreurs(
        [{"ligne": 22, "colonne": "Note", "motif": "Note supérieure à Note_Max (6.0 > 5.0)"},
         {"ligne": None, "colonne": None, "motif": "Fichier vide."}]
    )
    assert list(table.columns) == ["Ligne", "Colonne", "Motif"]
    assert table.iloc[0]["Ligne"] == 22
    assert table.iloc[1]["Ligne"] == "—"


def test_normaliser_recommandation_format_agent():
    rec = dashboard.normaliser_recommandation(
        {"notion": "Boucles", "matiere": "Python", "constat": "25 % de maîtrise.",
         "chiffre": "25.0 %", "cause_possible": "Notion abstraite.",
         "action": "Atelier ciblé.", "source": "regles"}
    )
    assert rec["notion"] == "Boucles"
    assert rec["matiere"] == "Python"
    assert rec["cause"] == "Notion abstraite."
    assert rec["chiffre"] == "25.0 %"
    assert rec["source"] == "regles"


def test_normaliser_recommandation_chiffre_numerique_ou_texte_seul():
    assert dashboard.normaliser_recommandation({"chiffre": 0.3})["chiffre"] == "30 %"
    rec = dashboard.normaliser_recommandation("Revoir les jointures (42 %).")
    assert rec["texte"] == "Revoir les jointures (42 %)."
    assert rec["notion"] is None


AVERT_NOTION = {"ligne": None, "colonne": "Notion",
                "motif": "avertissement : notions non indiquées : les notions à revoir "
                         "ne peuvent pas être calculées."}
ERREUR_LIGNE = {"ligne": 4, "colonne": "Note",
                "motif": "Note supérieure à Note_Max (6.0 > 5.0)"}


def test_separer_avertissements_et_lignes_rejetees():
    avertissements, rejets = dashboard.separer_erreurs([AVERT_NOTION, ERREUR_LIGNE])
    assert avertissements == [AVERT_NOTION]
    assert rejets == [ERREUR_LIGNE]
    assert dashboard.separer_erreurs(None) == ([], [])


def test_textes_des_messages():
    assert dashboard.texte_avertissement(AVERT_NOTION).startswith("Notions non indiquées")
    assert dashboard.texte_erreur(ERREUR_LIGNE) == (
        "Ligne 4, colonne Note : Note supérieure à Note_Max (6.0 > 5.0)"
    )
    assert dashboard.texte_erreur({"ligne": None, "colonne": None, "motif": "Fichier vide."}) \
        == "Fichier vide."


def test_notions_absentes():
    assert dashboard.notions_absentes({"erreurs": [AVERT_NOTION, ERREUR_LIGNE]})
    assert not dashboard.notions_absentes({"erreurs": [ERREUR_LIGNE]})
    assert not dashboard.notions_absentes(FAKE_RESULTS)
