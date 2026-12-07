"""Composants Streamlit du tableau de bord (Aya).

Chaque fonction ``afficher_*`` reçoit des résultats déjà calculés (par
``pipeline.run_analysis`` ou par l'agent) et se contente de les afficher :
aucun calcul ici.

Les noms des clés du dictionnaire renvoyé par ``run_analysis`` sont regroupés
dans ``CLES`` : si le pipeline les renomme, il suffit de modifier ce dict.
"""

from __future__ import annotations

from typing import Callable

import pandas as pd
import streamlit as st

import config
from modules import visualizations as viz

# Clés du dict renvoyé par pipeline.run_analysis()
CLES = {
    "statut": "statut",
    "resume": "resume_import",
    "erreurs": "erreurs",
    "df": "df_propre",
    "stats": "stats_generales",
    "moyennes_etudiants": "moyennes_etudiants",
    "par_matiere": "par_matiere",
    "questions_faibles": "questions_faibles",
    "notions_a_revoir": "notions_a_revoir",
    # Facultatives : listes complètes pour les graphiques. Si le pipeline ne les
    # fournit pas, on affiche les questions faibles et les notions à revoir.
    "toutes_questions": "toutes_questions",
    "toutes_notions": "toutes_notions",
}

# (clé dans stats_generales, libellé, format, aide)
INDICATEURS = [
    ("nb_etudiants", "Étudiants", "entier", None),
    ("moyenne_classe", "Moyenne de la classe", "note",
     "Moyenne des moyennes des étudiants, sur 20."),
    ("mediane", "Médiane", "note", None),
    (("min", "max"), "Notes extrêmes", "intervalle",
     "Moyenne d'étudiant la plus basse – la plus haute, sur 20."),
    ("taux_reussite", "Taux de réussite", "pourcentage",
     f"Part des étudiants admis (moyenne ≥ {config.SEUIL_ADMIS}/20)."),
    ("taux_echec", "Taux d'échec", "pourcentage", None),
]

EXEMPLES_QUESTIONS = [
    "Quelle notion revoir en priorité ?",
    "Quelle est la question la moins réussie ?",
    "Quelle matière pose le plus de difficultés ?",
]

AVERTISSEMENT_RECOS = (
    "Ces recommandations sont des propositions rédigées à partir des chiffres du "
    "tableau de bord ; la décision pédagogique reste au professeur."
)


# --------------------------------------------------------------------------
# Fonctions utilitaires (pures, testées dans tests/test_dashboard.py)
# --------------------------------------------------------------------------
def obtenir(resultats: dict, role: str):
    """Renvoie la valeur du dict de résultats pour un rôle de ``CLES`` (ou None)."""
    return resultats.get(CLES[role])


def _decimal(valeur: float, chiffres: int = 1) -> str:
    """Formate un nombre à la française (virgule décimale)."""
    return f"{valeur:.{chiffres}f}".replace(".", ",")


def formater(valeur, style: str) -> str:
    """Formate un indicateur pour l'affichage.

    Args:
        valeur: nombre (ou tuple de deux nombres pour ``intervalle``).
        style: ``entier``, ``note``, ``pourcentage`` ou ``intervalle``.

    Returns:
        Chaîne prête à afficher, ou « — » si la valeur est absente.
    """
    if valeur is None or (isinstance(valeur, float) and pd.isna(valeur)):
        return "—"
    if style == "entier":
        return f"{int(valeur)}"
    if style == "note":
        return f"{_decimal(valeur, 2)} / 20"
    if style == "pourcentage":
        return f"{_decimal(viz.en_proportion(valeur) * 100, 0)} %"
    if style == "intervalle":
        bas, haut = valeur
        if bas is None or haut is None:
            return "—"
        return f"{_decimal(bas, 2)} – {_decimal(haut, 2)}"
    return str(valeur)


PREFIXE_AVERTISSEMENT = "avertissement :"


def _motif(erreur) -> str:
    return str(erreur.get("motif", "")) if isinstance(erreur, dict) else str(erreur)


def est_avertissement(erreur) -> bool:
    """Vrai si l'élément de ``erreurs`` est un avertissement de l'import.

    Le pipeline place au début de ``erreurs`` les informations qu'il a dû
    estimer (barème, matière, notion) : motif « avertissement : … ». Ce ne
    sont pas des lignes rejetées.
    """
    return _motif(erreur).strip().lower().startswith(PREFIXE_AVERTISSEMENT)


def separer_erreurs(erreurs) -> tuple[list, list]:
    """Sépare ``erreurs`` en (avertissements, vraies erreurs), ordre conservé."""
    erreurs = list(erreurs or [])
    avertissements = [e for e in erreurs if est_avertissement(e)]
    rejets = [e for e in erreurs if not est_avertissement(e)]
    return avertissements, rejets


def texte_avertissement(erreur) -> str:
    """Motif d'un avertissement sans le préfixe, avec une majuscule."""
    texte = _motif(erreur).strip()[len(PREFIXE_AVERTISSEMENT):].strip()
    return texte[:1].upper() + texte[1:]


def texte_erreur(erreur) -> str:
    """Motif d'une erreur, précédé de sa ligne et de sa colonne si elles existent."""
    if not isinstance(erreur, dict):
        return str(erreur)
    lieu = []
    if erreur.get("ligne") is not None:
        lieu.append(f"ligne {erreur['ligne']}")
    if erreur.get("colonne") is not None:
        lieu.append(f"colonne {erreur['colonne']}")
    motif = _motif(erreur)
    if not lieu:
        return motif
    lieu = ", ".join(lieu)
    return f"{lieu[:1].upper()}{lieu[1:]} : {motif}"


def notions_absentes(resultats: dict | None) -> bool:
    """Vrai si le fichier n'indique pas les notions (avertissement sur la colonne Notion)."""
    avertissements, _ = separer_erreurs((resultats or {}).get(CLES["erreurs"]))
    return any(isinstance(a, dict) and a.get("colonne") == "Notion" for a in avertissements)


MESSAGE_NOTIONS_ABSENTES = (
    "**Notions non indiquées** : ajoutez un fichier de correspondance (ou une colonne "
    "« Notion » dans votre fichier) pour savoir quelles notions revoir."
)


def table_erreurs(erreurs) -> pd.DataFrame:
    """Met les erreurs d'import ``{ligne, colonne, motif}`` sous forme de table."""
    table = pd.DataFrame(list(erreurs or []), columns=["ligne", "colonne", "motif"])
    table = table.astype(object).where(table.notna(), "—")
    return table.rename(columns={"ligne": "Ligne", "colonne": "Colonne", "motif": "Motif"})


def normaliser_recommandation(rec) -> dict:
    """Ramène une recommandation de l'agent à un dict uniforme pour l'affichage.

    Format de ``agent.generate_recommendations`` : ``notion``, ``matiere``,
    ``constat``, ``chiffre``, ``cause_possible``, ``action``, ``source``
    (``"llm"`` ou ``"regles"`` pour les recommandations de secours).
    Une simple chaîne est aussi acceptée.
    """
    if isinstance(rec, str):
        rec = {"texte": rec}
    rec = dict(rec)
    chiffre = rec.get("chiffre")
    if isinstance(chiffre, (int, float)) and not isinstance(chiffre, bool):
        chiffre = formater(chiffre, "pourcentage") if chiffre <= 1 else _decimal(chiffre)
    return {
        "notion": rec.get("notion"),
        "matiere": rec.get("matiere"),
        "chiffre": chiffre,
        "constat": rec.get("constat"),
        "cause": rec.get("cause_possible") or rec.get("cause"),
        "action": rec.get("action"),
        "texte": rec.get("texte"),
        "source": rec.get("source"),
    }


def _table_lisible(df: pd.DataFrame) -> pd.DataFrame:
    """Copie d'un DataFrame de résultats avec les taux ramenés en proportion."""
    copie = df.copy()
    for col in copie.columns:
        if str(col).startswith("Taux") and pd.api.types.is_numeric_dtype(copie[col]):
            copie[col] = viz.en_proportion(copie[col])
    return copie


def _afficher_table(df: pd.DataFrame, index: bool = False) -> None:
    table = _table_lisible(df)
    colonnes = {
        col: st.column_config.NumberColumn(col.replace("_", " "), format="percent")
        for col in table.columns if str(col).startswith("Taux")
    }
    st.dataframe(table, hide_index=not index, width="stretch", column_config=colonnes)


# --------------------------------------------------------------------------
# Import
# --------------------------------------------------------------------------
def _afficher_avertissements(avertissements: list) -> None:
    """Informations estimées par l'import (barème, matière, notion) : bandeau bleu."""
    if not avertissements:
        return
    lignes = "\n".join(f"- {texte_avertissement(a)}" for a in avertissements)
    st.info(f"**À savoir sur ce fichier**\n\n{lignes}", icon="ℹ️")


def afficher_rejet(erreurs) -> None:
    """Fichier rejeté par le pipeline (statut « erreur ») : la vraie cause en premier.

    Les avertissements (au début de ``erreurs``) ne sont jamais présentés comme
    la cause du rejet.
    """
    avertissements, rejets = separer_erreurs(erreurs)
    cause = texte_erreur(rejets[0]) if rejets else "Le fichier n'a pas pu être analysé."
    st.error(f"**Le fichier a été rejeté.** {cause}", icon="🚫")
    if len(rejets) > 1:
        with st.expander(f"Voir les {len(rejets)} erreurs"):
            st.dataframe(table_erreurs(rejets), hide_index=True, width="stretch")
    _afficher_avertissements(avertissements)


def afficher_resume_import(resultats: dict) -> None:
    """Résumé de l'import : lignes acceptées, lignes rejetées et avertissements.

    Les avertissements ne sont pas des lignes rejetées : ils s'affichent à part,
    dans un bandeau d'information.
    """
    resume = obtenir(resultats, "resume") or {}
    avertissements, rejets = separer_erreurs(obtenir(resultats, "erreurs"))
    acceptees = resume.get("lignes_acceptees", "—")
    rejetees = resume.get("lignes_rejetees", len(rejets))

    message = f"**{acceptees}** lignes acceptées · **{rejetees}** lignes rejetées"
    if rejets:
        st.warning(message, icon="⚠️")
        with st.expander("Voir le détail des lignes rejetées"):
            st.dataframe(table_erreurs(rejets), hide_index=True, width="stretch")
    else:
        st.success(message, icon="✅")
    _afficher_avertissements(avertissements)


# --------------------------------------------------------------------------
# Tableau de bord
# --------------------------------------------------------------------------
def afficher_indicateurs(stats: dict | None) -> None:
    """Rangée de tuiles avec les indicateurs généraux de la classe."""
    stats = stats or {}
    colonnes = st.columns(len(INDICATEURS))
    for col, (cle, libelle, style, aide) in zip(colonnes, INDICATEURS):
        if isinstance(cle, tuple):
            valeur = tuple(stats.get(c) for c in cle)
        else:
            valeur = stats.get(cle)
        col.metric(libelle, formater(valeur, style), help=aide, border=True)


def afficher_graphiques(resultats: dict) -> None:
    """Les quatre graphiques du tableau de bord, chacun avec sa table de données."""
    gauche, droite = st.columns(2)
    with gauche:
        _graphique(viz.plot_distribution_moyennes,
                   obtenir(resultats, "moyennes_etudiants"), "histogramme")
    with droite:
        _graphique(viz.plot_moyenne_par_matiere, obtenir(resultats, "par_matiere"), "matieres")

    questions = obtenir(resultats, "toutes_questions")
    if questions is not None:
        titre = "Taux de réussite par question"
    else:
        questions = obtenir(resultats, "questions_faibles")
        nb = 0 if questions is None else len(questions)
        titre = f"Les {nb} questions les moins réussies"
    _graphique(viz.plot_taux_reussite_questions, questions, "questions", titre=titre)

    notions = obtenir(resultats, "toutes_notions")
    if notions is not None:
        _graphique(viz.plot_maitrise_notions, notions, "notions")
        return
    notions = obtenir(resultats, "notions_a_revoir")
    if (notions is None or len(notions) == 0) and notions_absentes(resultats):
        # Les notions ne sont pas « bonnes » : elles sont absentes du fichier.
        st.info(MESSAGE_NOTIONS_ABSENTES, icon="ℹ️")
        return
    if notions is None or len(notions) == 0:
        st.success(
            f"Aucune notion sous le seuil de maîtrise ({config.SEUIL_MAITRISE:.0%}).",
            icon="✅",
        )
        return
    _graphique(viz.plot_maitrise_notions, notions, "notions",
               titre="Notions sous le seuil de maîtrise")


def _graphique(fonction: Callable, df, cle: str, **options) -> None:
    """Affiche une figure et, dessous, la table qui la produit."""
    if df is not None and not isinstance(df, pd.DataFrame):
        df = pd.DataFrame(df)
    try:
        figure = fonction(df, **options)
    except ValueError as erreur:
        st.error(f"Graphique indisponible : {erreur}")
        return
    st.plotly_chart(figure, width="stretch", key=f"graphique_{cle}")
    if df is not None and not df.empty:
        with st.expander("Voir les données"):
            _afficher_table(df)


# --------------------------------------------------------------------------
# Recommandations
# --------------------------------------------------------------------------
def afficher_recommandations(
    recommandations: list | None,
    erreur: str | None = None,
    notions_inconnues: bool = False,
) -> None:
    """Une carte par notion à revoir : chiffre justificatif, constat, cause, action.

    ``notions_inconnues`` : le fichier n'indique pas les notions ; dans ce cas
    l'absence de recommandation ne veut pas dire que tout est maîtrisé.
    """
    st.caption(AVERTISSEMENT_RECOS)
    if erreur:
        st.error(f"Les recommandations n'ont pas pu être générées : {erreur}")
        return
    if notions_inconnues:
        st.info(MESSAGE_NOTIONS_ABSENTES, icon="ℹ️")
    if not recommandations and notions_inconnues:
        return
    if not recommandations:
        st.success(
            "Aucune notion n'est sous le seuil de maîtrise : pas de remédiation à proposer.",
            icon="✅",
        )
        return

    recos = [normaliser_recommandation(r) for r in recommandations]
    if any(r["source"] == "regles" for r in recos):
        st.info(
            "Le LLM est indisponible : recommandations de secours générées par des "
            "règles simples.",
            icon="ℹ️",
        )

    for debut in range(0, len(recos), 2):
        colonnes = st.columns(2)
        for col, rec in zip(colonnes, recos[debut:debut + 2]):
            with col.container(border=True):
                _carte_recommandation(rec)


def _carte_recommandation(rec: dict) -> None:
    if rec["notion"]:
        st.markdown(f"#### {rec['notion']}")
    if rec["matiere"]:
        st.caption(rec["matiere"])
    if rec["chiffre"]:
        st.markdown(f":red-background[**{rec['chiffre']}**]")
    for champ, libelle in (("constat", "Constat"), ("cause", "Cause possible"),
                           ("action", "Action proposée")):
        if rec.get(champ):
            st.markdown(f"**{libelle} :** {rec[champ]}")
    if rec["texte"]:
        st.markdown(rec["texte"])


# --------------------------------------------------------------------------
# Agent
# --------------------------------------------------------------------------
def afficher_agent(resultats: dict, ask_agent: Callable) -> None:
    """Zone de discussion : le professeur interroge l'agent sur sa classe.

    L'historique est conservé au format attendu par ``agent.ask_agent``
    (liste de ``{"role", "content"}``) pour que l'agent suive la conversation.
    """
    historique = st.session_state.setdefault("historique_agent", [])

    st.caption(
        "L'agent répond uniquement à partir des résultats agrégés de l'analyse ; "
        "le fichier complet ne lui est jamais envoyé."
    )
    zone = st.container(height=420)

    question = None
    colonnes = st.columns(len(EXEMPLES_QUESTIONS))
    for i, (col, exemple) in enumerate(zip(colonnes, EXEMPLES_QUESTIONS)):
        if col.button(exemple, key=f"exemple_{i}", width="stretch"):
            question = exemple
    saisie = st.chat_input("Posez une question sur la classe…", key="saisie_agent")
    question = saisie or question

    with zone:
        if not historique and not question:
            st.markdown(
                "_Exemples : « Quelle notion revoir en priorité en Python ? », "
                "« Pourquoi Q07 est-elle mal réussie ? »_"
            )
        for message in historique:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        if question:
            with st.chat_message("user"):
                st.markdown(question)
            with st.chat_message("assistant"):
                with st.spinner("L'agent analyse les résultats…"):
                    try:
                        reponse = ask_agent(question, resultats, historique=list(historique))
                    except Exception as erreur:  # LLM indisponible, clé absente…
                        reponse = f"L'agent est indisponible pour le moment ({erreur})."
                st.markdown(reponse)
            historique.append({"role": "user", "content": question})
            historique.append({"role": "assistant", "content": reponse})

    if historique and st.button("Effacer la conversation", type="tertiary"):
        st.session_state["historique_agent"] = []
        st.rerun()


# --------------------------------------------------------------------------
# Données et accueil
# --------------------------------------------------------------------------
def afficher_donnees(resultats: dict) -> None:
    """Table des données nettoyées (avec le n° de ligne du fichier) pour vérification."""
    df = obtenir(resultats, "df")
    if df is None or len(df) == 0:
        st.info("Aucune donnée nettoyée à afficher.")
        return
    st.caption(
        f"{len(df)} lignes après validation et nettoyage. "
        "La première colonne est le numéro de ligne dans votre fichier."
    )
    _afficher_table(df, index=True)


def afficher_accueil() -> None:
    """Écran d'accueil tant qu'aucun fichier n'a été importé."""
    st.title("Class Analytics")
    st.markdown(
        "Importez le fichier de notes de votre classe **tel qu'il est** (CSV ou Excel) "
        "dans la barre latérale. L'application le valide, calcule les indicateurs de "
        "la classe, repère les questions et les notions les moins réussies, puis "
        "l'agent propose des recommandations de remédiation."
    )
    st.markdown("##### Votre fichier n'a pas besoin d'un format particulier")
    st.markdown(
        "- **Une ligne par réponse**, ou **une ligne par étudiant** avec une colonne "
        "par question (Q1, Ex 2…).\n"
        "- Les colonnes sont reconnues d'après leur nom : *Élève*, *N° anonymat*, "
        "*Question*, *Exercice*, *Notion*, *Compétence*, *Note*, *Barème*…\n"
        "- Les colonnes inutiles (*Nom*, *Total*, *Moyenne*, *Rang*…) sont ignorées.\n"
        "- Le barème peut être dans l'en-tête, par exemple « Q1 (/4) »."
    )
    st.markdown("##### Fichier de correspondance (facultatif)")
    st.markdown(
        "Une ligne par question avec sa matière, sa notion et/ou son barème. "
        "Ajoutez-le seulement si ces informations ne sont pas dans votre fichier : "
        "l'application vous dira ce qui manque."
    )
    st.caption("Utilisez uniquement des résultats anonymisés.")
