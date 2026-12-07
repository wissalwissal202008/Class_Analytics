"""Tests de l'interface Streamlit (app.py).

L'agent fictif est forcé (CLASS_ANALYTICS_MAQUETTE=1) pour ne jamais appeler
le LLM pendant les tests ; le pipeline, lui, est le vrai.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

try:
    from tests.fake_results import FAKE_RESULTS
except ModuleNotFoundError:
    from fake_results import FAKE_RESULTS

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture(autouse=True)
def agent_fictif(monkeypatch):
    monkeypatch.setenv("CLASS_ANALYTICS_MAQUETTE", "1")


def _app(**etat) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    for cle, valeur in etat.items():
        at.session_state[cle] = valeur
    return at.run()


def _app_avec_resultats() -> AppTest:
    return _app(resultats=FAKE_RESULTS, nom_source="test.csv")


def test_accueil_sans_fichier():
    at = _app()
    assert not at.exception
    assert at.title[0].value == "Class Analytics"
    assert not at.tabs  # pas de tableau de bord tant qu'aucun fichier n'est importé


def test_jeu_de_demonstration_avec_le_vrai_pipeline():
    at = _app()
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert at.title[0].value == "Tableau de bord de la classe"
    assert len(at.tabs) == 4
    assert "lignes acceptées" in (at.success or at.warning)[0].value


def test_indicateurs_et_resume_import():
    at = _app_avec_resultats()
    assert not at.exception
    tuiles = {m.label: m.value for m in at.metric}
    assert tuiles["Étudiants"] == "4"
    assert tuiles["Moyenne de la classe"] == "10,62 / 20"
    assert tuiles["Notes extrêmes"] == "7,00 – 15,00"
    assert tuiles["Taux de réussite"] == "50 %"
    assert "**20** lignes acceptées · **1** lignes rejetées" in at.warning[0].value


def test_une_carte_par_notion_a_revoir():
    at = _app_avec_resultats()
    titres = [m.value for m in at.markdown if m.value.startswith("#### ")]
    assert titres == ["#### Boucles"]
    assert at.tabs[1].label == "💡 Recommandations (1)"


def test_agent_repond_a_une_question():
    at = _app_avec_resultats()
    at.chat_input[0].set_value("Quelle notion revoir en priorité ?").run()
    assert not at.exception
    messages = list(at.chat_message)
    assert [m.name for m in messages] == ["user", "assistant"]
    assert "Boucles" in messages[1].markdown[0].value
    assert len(at.session_state["historique_agent"]) == 2


def test_fichier_rejete_affiche_le_motif():
    erreurs = [{"ligne": None, "colonne": None,
                "motif": "Colonne(s) obligatoire(s) manquante(s) : Note_Max."}]
    at = _app(erreurs_import=erreurs)
    assert not at.exception
    assert "Colonne(s) obligatoire(s) manquante(s) : Note_Max." in at.error[0].value
    assert not at.tabs


DATA = Path(__file__).resolve().parent.parent / "data"


def test_avertissements_separes_des_lignes_rejetees():
    """Fichier large sans correspondance : 3 avertissements, 0 ligne rejetée."""
    from modules.pipeline import run_analysis

    resultats = run_analysis(DATA / "test_files" / "large_sans_correspondance.csv")
    at = _app(resultats=resultats, nom_source="large.csv")
    assert not at.exception
    # Pas de bandeau orange ni de détail des lignes rejetées : rien n'a été rejeté
    assert not at.warning
    assert "**0** lignes rejetées" in at.success[0].value
    assert "Voir le détail des lignes rejetées" not in [e.label for e in at.expander]
    infos = " ".join(i.value for i in at.info)
    assert "Barème non indiqué" in infos
    # Notions absentes : on ne dit pas qu'aucune notion n'est sous le seuil
    assert "Notions non indiquées" in infos
    assert all("Aucune notion" not in s.value for s in at.success)


def test_rejet_affiche_la_vraie_cause_pas_l_avertissement():
    erreurs = [
        {"ligne": None, "colonne": "Note_Max",
         "motif": "avertissement : barème non indiqué, estimé d'après la meilleure note."},
        {"ligne": 3, "colonne": "Note", "motif": "valeur manquante dans la colonne Note"},
        {"ligne": None, "colonne": None, "motif": "Aucune ligne valide dans le fichier."},
    ]
    at = _app(erreurs_import=erreurs)
    assert not at.exception
    assert "Ligne 3, colonne Note : valeur manquante dans la colonne Note" in at.error[0].value
    assert "avertissement" not in at.error[0].value.lower()
    assert any("Barème non indiqué" in i.value for i in at.info)


def test_accueil_n_impose_plus_de_format():
    at = _app()
    texte = " ".join(m.value for m in at.markdown)
    assert "tel qu'il est" in texte
    assert "facultatif" in texte
    assert "Format attendu" not in texte
