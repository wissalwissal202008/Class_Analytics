"""Graphiques Plotly du tableau de bord (Aya).

Chaque fonction ``plot_*`` reçoit un DataFrame de résultats déjà calculé par le
pipeline et renvoie une figure Plotly, sans l'afficher. Ce module ne calcule
aucun indicateur : il ne fait que de la mise en forme (tri pour l'affichage,
couleurs, seuils tracés depuis ``config.py``).
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

import config

# Couleurs lisibles en thème clair comme en thème sombre.
BLEU = "#2a78d6"  # série principale
ROUGE = "#d03b3b"  # statut « à revoir » (toujours accompagné d'un libellé)
GRIS = "#898781"  # lignes de seuil et annotations

POLICE = 'system-ui, -apple-system, "Segoe UI", sans-serif'


# --------------------------------------------------------------------------
# Outils internes
# --------------------------------------------------------------------------
def en_proportion(valeurs):
    """Ramène des taux exprimés en % (0-100) à une proportion (0-1).

    Le cahier des charges exprime les taux en proportion (seuil 0,5) mais
    certains modules peuvent renvoyer des pourcentages : on accepte les deux.
    Fonctionne sur un nombre comme sur une Series.
    """
    if isinstance(valeurs, pd.Series):
        if valeurs.dropna().gt(1).any():
            return valeurs / 100
        return valeurs
    if valeurs is not None and valeurs > 1:
        return valeurs / 100
    return valeurs


def _verifier_colonnes(df: pd.DataFrame, colonnes: list[str], nom: str) -> None:
    """Lève une ValueError claire si une colonne attendue manque."""
    manquantes = [c for c in colonnes if c not in df.columns]
    if manquantes:
        raise ValueError(
            f"{nom} : colonne(s) manquante(s) {manquantes}. "
            f"Colonnes reçues : {list(df.columns)}"
        )


def _mise_en_page(fig: go.Figure, titre: str, hauteur: int = 380) -> go.Figure:
    """Applique le style commun à toutes les figures."""
    fig.update_layout(
        title=dict(text=titre, x=0, xanchor="left", font=dict(size=16)),
        template="plotly_white",
        font=dict(family=POLICE, size=13),
        separators=", ",  # virgule décimale, espace pour les milliers
        height=hauteur,
        margin=dict(l=8, r=24, t=56, b=8),
        bargap=0.35,
        barcornerradius=4,
        hoverlabel=dict(font=dict(family=POLICE, size=13)),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1,
            title_text="",
        ),
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(gridwidth=1, zeroline=False)
    return fig


def figure_vide(titre: str, message: str = "Aucune donnée à afficher") -> go.Figure:
    """Figure de remplacement quand un DataFrame est vide."""
    fig = go.Figure()
    fig.add_annotation(
        text=message, showarrow=False, x=0.5, y=0.5,
        xref="paper", yref="paper", font=dict(color=GRIS, size=14),
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _mise_en_page(fig, titre, hauteur=260)


# --------------------------------------------------------------------------
# Graphiques du tableau de bord (cahier des charges, section 2.3)
# --------------------------------------------------------------------------
def plot_distribution_moyennes(
    df: pd.DataFrame, seuil_admis: float = config.SEUIL_ADMIS
) -> go.Figure:
    """Histogramme de la répartition des moyennes des étudiants (sur 20).

    Args:
        df: DataFrame avec au moins la colonne ``Moyenne`` (une ligne par
            étudiant, moyenne sur 20).
        seuil_admis: note d'admission tracée en ligne verticale.

    Returns:
        Figure Plotly (non affichée).
    """
    titre = "Répartition des moyennes"
    if df is None or df.empty:
        return figure_vide(titre)
    _verifier_colonnes(df, ["Moyenne"], "plot_distribution_moyennes")

    fig = go.Figure(
        go.Histogram(
            x=df["Moyenne"],
            xbins=dict(start=0, end=21, size=1),
            marker=dict(color=BLEU, line=dict(width=0)),
            hovertemplate="Moyenne %{x}<br>%{y} étudiant(s)<extra></extra>",
            name="Étudiants",
        )
    )
    fig.add_vline(
        x=seuil_admis, line_width=1.5, line_color=GRIS,
        annotation_text=f"Admis ≥ {seuil_admis:g}/20",
        annotation_position="top right",
        annotation_font_color=GRIS,
    )
    fig.update_xaxes(title_text="Moyenne sur 20", range=[0, 21], dtick=2)
    fig.update_yaxes(title_text="Nombre d'étudiants", rangemode="tozero")
    _mise_en_page(fig, titre)
    fig.update_layout(bargap=0.08, showlegend=False)
    return fig


def plot_moyenne_par_matiere(
    df: pd.DataFrame, seuil_admis: float = config.SEUIL_ADMIS
) -> go.Figure:
    """Barres de la moyenne de la classe par matière (sur 20).

    Args:
        df: sortie de ``performance_analysis.by_subject`` avec les colonnes
            ``Matiere``, ``Moyenne`` et, si disponible, ``Taux_reussite``.
        seuil_admis: note d'admission tracée en ligne horizontale.

    Returns:
        Figure Plotly (non affichée).
    """
    titre = "Moyenne par matière (sur 20)"
    if df is None or df.empty:
        return figure_vide(titre)
    _verifier_colonnes(df, ["Matiere", "Moyenne"], "plot_moyenne_par_matiere")

    donnees = df.sort_values("Moyenne", ascending=False)
    hover = "<b>%{x}</b><br>Moyenne : %{y:.2f}/20"
    custom = None
    if "Taux_reussite" in donnees.columns:
        custom = en_proportion(donnees["Taux_reussite"])
        hover += "<br>Taux de réussite : %{customdata:.0%}"

    fig = go.Figure(
        go.Bar(
            x=donnees["Matiere"],
            y=donnees["Moyenne"],
            customdata=custom,
            text=donnees["Moyenne"].map(lambda v: f"{v:.2f}".replace(".", ",")),
            # Valeur à l'intérieur, en haut de la barre : la ligne du seuil ne la barre pas.
            textposition="inside",
            insidetextanchor="end",
            textfont=dict(color="#ffffff"),
            marker_color=BLEU,
            hovertemplate=hover + "<extra></extra>",
            name="Moyenne",
        )
    )
    fig.add_hline(
        y=seuil_admis, line_width=1.5, line_color=GRIS, layer="below",
        annotation_text=f"{seuil_admis:g}/20", annotation_position="top left",
        annotation_font_color=GRIS,
    )
    fig.update_yaxes(title_text="Moyenne sur 20", range=[0, 20.5], dtick=5)
    fig.update_xaxes(title_text=None)
    _mise_en_page(fig, titre)
    fig.update_layout(bargap=0.65, showlegend=False)
    return fig


def plot_taux_reussite_questions(
    df: pd.DataFrame, titre: str = "Taux de réussite par question"
) -> go.Figure:
    """Barres triées du taux de réussite par question (la plus faible à gauche).

    Args:
        df: sortie de ``performance_analysis.weakest_questions`` avec les
            colonnes ``Question_ID``, ``Taux_reussite`` et si possible
            ``Notion`` et ``Matiere`` (affichées au survol).
        titre: titre de la figure.

    Returns:
        Figure Plotly (non affichée).
    """
    if df is None or df.empty:
        return figure_vide(titre)
    _verifier_colonnes(
        df, ["Question_ID", "Taux_reussite"], "plot_taux_reussite_questions"
    )

    donnees = df.copy()
    donnees["Taux_reussite"] = en_proportion(donnees["Taux_reussite"])
    donnees = donnees.sort_values("Taux_reussite", kind="stable")

    # Si un même identifiant existe dans plusieurs matières, on les distingue.
    etiquettes = donnees["Question_ID"].astype(str)
    if etiquettes.duplicated().any() and "Matiere" in donnees.columns:
        etiquettes = etiquettes + " · " + donnees["Matiere"].astype(str)

    infos = [c for c in ("Notion", "Matiere") if c in donnees.columns]
    hover = "<b>%{x}</b><br>Taux de réussite : %{y:.0%}"
    for i, col in enumerate(infos):
        libelle = "Notion" if col == "Notion" else "Matière"
        hover += f"<br>{libelle} : %{{customdata[{i}]}}"

    fig = go.Figure(
        go.Bar(
            x=etiquettes,
            y=donnees["Taux_reussite"],
            customdata=donnees[infos].to_numpy() if infos else None,
            marker_color=BLEU,
            hovertemplate=hover + "<extra></extra>",
            name="Taux de réussite",
        )
    )
    fig.update_xaxes(
        title_text=None, type="category",
        categoryorder="array", categoryarray=list(etiquettes),
    )
    fig.update_yaxes(
        title_text="Taux de réussite", range=[0, 1.05], tickformat=".0%", dtick=0.25
    )
    _mise_en_page(fig, titre)
    fig.update_layout(showlegend=False)
    return fig


def plot_maitrise_notions(
    df: pd.DataFrame,
    seuil: float = config.SEUIL_MAITRISE,
    titre: str = "Taux de maîtrise par notion",
) -> go.Figure:
    """Barres horizontales du taux de maîtrise par notion, avec la ligne du seuil.

    Les notions sous le seuil sont mises en évidence (« À revoir ») et la plus
    faible apparaît en haut.

    Args:
        df: sortie de ``performance_analysis.notions_to_review`` : colonnes
            ``Notion``, ``Taux_maitrise`` et si possible ``Matiere``,
            ``Nb_questions`` et ``Difficulte_collective`` (affichées au survol).
        seuil: seuil de maîtrise tracé en ligne verticale.
        titre: titre de la figure.

    Returns:
        Figure Plotly (non affichée).
    """
    if df is None or df.empty:
        return figure_vide(titre)
    _verifier_colonnes(df, ["Notion", "Taux_maitrise"], "plot_maitrise_notions")

    seuil = en_proportion(seuil)
    donnees = df.copy()
    donnees["Taux_maitrise"] = en_proportion(donnees["Taux_maitrise"])
    # Une notion est identifiée par (Matiere, Notion) : si un même nom de notion
    # existe dans deux matières, on ajoute la matière à l'étiquette.
    donnees["Etiquette"] = donnees["Notion"].astype(str)
    if donnees["Etiquette"].duplicated(keep=False).any() and "Matiere" in donnees.columns:
        donnees["Etiquette"] += " (" + donnees["Matiere"].astype(str) + ")"
    # Ordre d'affichage : la notion la plus faible en haut du graphique.
    donnees = donnees.sort_values("Taux_maitrise", ascending=False, kind="stable")
    ordre = list(donnees["Etiquette"])

    a_revoir = donnees["Taux_maitrise"] < seuil
    # Avec peu de notions, on garde des barres fines au lieu d'un gros bloc.
    epaisseur = 0.7 * min(1.0, len(donnees) / 4)
    fig = go.Figure()
    for masque, nom, couleur in (
        (a_revoir, "À revoir", ROUGE),
        (~a_revoir, "Maîtrisée", BLEU),
    ):
        groupe = donnees[masque]
        if groupe.empty:
            continue
        hover = "<b>%{y}</b><br>Taux de maîtrise : %{x:.0%}"
        infos = []
        if "Matiere" in groupe.columns:
            infos.append(groupe["Matiere"].astype(str))
            hover += f"<br>Matière : %{{customdata[{len(infos) - 1}]}}"
        if "Nb_questions" in groupe.columns:
            infos.append(groupe["Nb_questions"].astype(str))
            hover += f"<br>Évaluée par %{{customdata[{len(infos) - 1}]}} question(s)"
        if "Difficulte_collective" in groupe.columns:
            infos.append(groupe["Difficulte_collective"].map(
                {True: "<br><b>Difficulté collective</b>", False: ""}).fillna(""))
            hover += f"%{{customdata[{len(infos) - 1}]}}"
        custom = pd.concat(infos, axis=1).to_numpy() if infos else None
        fig.add_trace(
            go.Bar(
                y=groupe["Etiquette"],
                x=groupe["Taux_maitrise"],
                orientation="h",
                width=epaisseur,
                name=nom,
                marker_color=couleur,
                customdata=custom,
                text=groupe["Taux_maitrise"].map(lambda v: f"{v:.0%}"),
                textposition="outside",
                cliponaxis=False,
                hovertemplate=hover + f"<br>{nom}<extra></extra>",
            )
        )

    fig.add_vline(
        x=seuil, line_width=1.5, line_color=GRIS,
        annotation_text=f"Seuil de maîtrise {seuil:.0%}",
        annotation_position="top", annotation_font_color=GRIS,
    )
    fig.update_xaxes(
        title_text="Taux de maîtrise", range=[0, 1.1], tickformat=".0%",
        dtick=0.25, showgrid=True, gridwidth=1,
    )
    fig.update_yaxes(
        title_text=None, type="category", showgrid=False,
        categoryorder="array", categoryarray=ordre,
    )
    _mise_en_page(fig, titre, hauteur=130 + 40 * max(len(donnees), 3))
    fig.update_layout(barmode="overlay")
    return fig
