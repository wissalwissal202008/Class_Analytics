"""Class Analytics — interface Streamlit (Aya).

Lancement : ``streamlit run app.py``

Parcours (cahier des charges, 2.2) : le professeur importe un fichier, le
pipeline le valide et l'analyse, le tableau de bord affiche indicateurs et
graphiques, l'agent rédige les recommandations et répond aux questions.
Cette page n'effectue aucun calcul : elle appelle ``pipeline.run_analysis``
et l'agent, puis affiche leurs résultats via ``modules.dashboard``.
"""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

import config
from modules import dashboard
from modules.pipeline import run_analysis

DATA = Path(__file__).parent / "data"
FICHIER_DEMO = DATA / "sample_data.csv"


def charger_agent():
    """Importe l'agent de Douaa, ou l'agent fictif s'il n'est pas disponible.

    Returns:
        (generate_recommendations, ask_agent, raison) où ``raison`` explique
        pourquoi l'agent fictif est utilisé (None si c'est le vrai agent).
    """
    from modules import fake_backend

    if os.getenv("CLASS_ANALYTICS_MAQUETTE") == "1":
        raison = "mode maquette activé (CLASS_ANALYTICS_MAQUETTE=1)"
    else:
        try:
            from modules.agent import ask_agent, generate_recommendations
            return generate_recommendations, ask_agent, None
        except ImportError as erreur:  # module pas encore fusionné, dépendance absente…
            raison = f"agent IA non disponible ({erreur})"
    return fake_backend.generate_recommendations, fake_backend.ask_agent, raison


def recommandations_de_secours(resultats: dict):
    """Recommandations par règles simples de Douaa, si son module est présent."""
    try:
        from modules.recommendations import fallback_recommendations
    except ImportError:
        return None
    return fallback_recommendations(resultats)


def lancer_analyse(source, correspondance, nom: str) -> None:
    """Exécute le pipeline sur une nouvelle source et réinitialise l'état de la page."""
    etat = st.session_state
    etat.update(
        resultats=None, erreurs_import=None, recommandations=None,
        erreur_recos=None, historique_agent=[], nom_source=nom,
    )
    try:
        with st.spinner("Validation et analyse du fichier…"):
            resultats = run_analysis(source, correspondance)
    except Exception as erreur:  # erreur inattendue du pipeline
        etat["erreurs_import"] = [{"motif": f"Erreur inattendue pendant l'analyse : {erreur}"}]
        return
    if resultats.get("statut") == "erreur":
        etat["erreurs_import"] = resultats.get("erreurs") or [{"motif": "Fichier invalide."}]
    else:
        etat["resultats"] = resultats


def preparer_recommandations(generate_recommendations, resultats: dict) -> None:
    """Demande les recommandations à l'agent une seule fois par analyse."""
    etat = st.session_state
    if etat.get("recommandations") is not None or etat.get("erreur_recos"):
        return
    try:
        with st.spinner("L'agent rédige les recommandations de remédiation…"):
            etat["recommandations"] = list(generate_recommendations(resultats) or [])
    except Exception as erreur:
        secours = recommandations_de_secours(resultats)
        if secours is None:
            etat["erreur_recos"] = str(erreur) or type(erreur).__name__
        else:
            etat["recommandations"] = secours


def barre_laterale() -> None:
    """Import du fichier (et de sa correspondance), démo, rappel des seuils."""
    etat = st.session_state
    with st.sidebar:
        st.title("📊 Class Analytics")
        fichier = st.file_uploader(
            "Fichier de notes (CSV ou Excel)", type=["csv", "xlsx"],
            help="Votre fichier tel qu'il est : une ligne par réponse, ou une ligne "
                 "par étudiant avec une colonne par question. Les colonnes sont "
                 "reconnues automatiquement.",
        )
        correspondance = st.file_uploader(
            "Correspondance des questions (facultatif)", type=["csv", "xlsx"],
            help="Une ligne par question avec sa matière, sa notion et/ou son "
                 "barème, si ces informations ne sont pas dans le fichier de notes.",
        )
        demo = st.button(
            "Utiliser le jeu de démonstration", width="stretch",
            disabled=not FICHIER_DEMO.exists(),
        )

        if demo:
            lancer_analyse(str(FICHIER_DEMO), None, "Jeu de démonstration")
        elif fichier is None:
            etat["dernier_upload"] = None
        else:
            cle = (fichier.name, fichier.size,
                   correspondance and (correspondance.name, correspondance.size))
            if etat.get("dernier_upload") != cle:  # nouveau fichier seulement
                etat["dernier_upload"] = cle
                lancer_analyse(fichier, correspondance, fichier.name)

        st.divider()
        st.caption("**Seuils utilisés** (config.py)")
        st.caption(
            f"Réponse réussie : taux ≥ {config.SEUIL_REUSSITE:.0%}  \n"
            f"Étudiant admis : moyenne ≥ {config.SEUIL_ADMIS}/20  \n"
            f"Notion à revoir : maîtrise < {config.SEUIL_MAITRISE:.0%}  \n"
            f"Difficulté collective : ≥ {config.MIN_QUESTIONS_DIFFICULTE} questions"
        )


def main() -> None:
    st.set_page_config(page_title="Class Analytics", page_icon="📊", layout="wide")
    generate_recommendations, ask_agent, raison_maquette = charger_agent()
    barre_laterale()
    etat = st.session_state

    if raison_maquette:
        st.info(
            f"**Agent fictif** : {raison_maquette}. Les recommandations et les "
            "réponses de l'agent sont des textes d'exemple.",
            icon="🧪",
        )
    if etat.get("erreurs_import"):
        dashboard.afficher_rejet(etat["erreurs_import"])

    resultats = etat.get("resultats")
    if not resultats:
        dashboard.afficher_accueil()
        return

    st.title("Tableau de bord de la classe")
    st.caption(f"Source : {etat.get('nom_source', '—')}")
    dashboard.afficher_resume_import(resultats)
    preparer_recommandations(generate_recommendations, resultats)

    recos = etat.get("recommandations") or []
    onglets = st.tabs([
        "📈 Tableau de bord",
        f"💡 Recommandations ({len(recos)})",
        "💬 Interroger l'agent",
        "🗂️ Données",
    ])
    with onglets[0]:
        dashboard.afficher_indicateurs(dashboard.obtenir(resultats, "stats"))
        dashboard.afficher_graphiques(resultats)
    with onglets[1]:
        dashboard.afficher_recommandations(
            recos, etat.get("erreur_recos"), dashboard.notions_absentes(resultats)
        )
        if st.button("Régénérer les recommandations"):
            etat.update(recommandations=None, erreur_recos=None)
            st.rerun()
    with onglets[2]:
        dashboard.afficher_agent(resultats, ask_agent)
    with onglets[3]:
        dashboard.afficher_donnees(resultats)


main()
