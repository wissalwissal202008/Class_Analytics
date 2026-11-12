"""
modules/performance_analysis_stub.py – STUB du module performance_analysis de Wissal.

⚠️  Ce fichier est un STUB d'interface uniquement.
    Il simule les fonctions que Wissal a développées.

    Lors de la fusion, remplacer :
        from modules import performance_analysis   (ce stub)
    par :
        from modules import performance_analysis   (vrai module de Wissal)

Interface réelle (CDC 4.4.6) :
    - Prend en entrée : df_propre (pandas.DataFrame)
    - Retourne       : pandas.DataFrame avec colonnes en MAJUSCULES :
        Notion, Matiere, Taux_maitrise, Question_ID, Taux_reussite
    - question_details lève ValueError si la question est introuvable.
    - Pour envoyer au LLM : df.to_dict("records")
"""

from typing import Any


# ─────────────────────────────────────────────────────────────────────────────
# Classe interne simulant un DataFrame pandas (interface minimale)
# ─────────────────────────────────────────────────────────────────────────────

class _StubDF:
    """
    Simule un pandas.DataFrame avec les méthodes utilisées par l'agent.
    Utilisé uniquement par les stubs – remplacé par un vrai DataFrame lors de la fusion.
    """

    def __init__(self, records: list[dict[str, Any]]) -> None:
        self._records = list(records)

    def to_dict(self, orient: str = "records") -> list[dict[str, Any]]:
        return list(self._records)

    def __len__(self) -> int:
        return len(self._records)

    def __repr__(self) -> str:
        return f"_StubDF({len(self._records)} lignes)"


# ─────────────────────────────────────────────────────────────────────────────
# Fonctions simulant les modules de Wissal
# ─────────────────────────────────────────────────────────────────────────────

def by_subject(df: Any) -> "_StubDF":
    """
    Simule performance_analysis.by_subject(df_propre).
    Retourne un DataFrame (simulé) avec les colonnes : Matiere, Taux_reussite.

    Paramètre :
        df – pandas.DataFrame ou dict (mode test) contenant la clé "_par_matiere".
    """
    if isinstance(df, dict):
        records = df.get("_par_matiere", [])
        return _StubDF(records)

    # Mode production : vrai DataFrame
    if hasattr(df, "to_dict"):
        return _StubDF([])

    return _StubDF([])


def weakest_questions(df: Any, n: int = 5) -> "_StubDF":
    """
    Simule performance_analysis.weakest_questions(df_propre, n).
    Retourne un DataFrame (simulé) avec les colonnes : Question_ID, Notion, Matiere, Taux_reussite.

    Paramètre :
        df – pandas.DataFrame ou dict (mode test) contenant la clé "_questions".
        n  – nombre de questions à retourner.
    """
    if isinstance(df, dict):
        records = df.get("_questions", [])[:n]
        return _StubDF(records)

    if hasattr(df, "to_dict"):
        return _StubDF([])

    return _StubDF([])


def notions_to_review(df: Any) -> "_StubDF":
    """
    Simule performance_analysis.notions_to_review(df_propre).
    Retourne un DataFrame (simulé) avec les colonnes : Notion, Matiere, Taux_maitrise.

    Paramètre :
        df – pandas.DataFrame ou dict (mode test) contenant la clé "_notions".
    """
    if isinstance(df, dict):
        records = df.get("_notions", [])
        return _StubDF(records)

    if hasattr(df, "to_dict"):
        return _StubDF([])

    return _StubDF([])


def question_details(df: Any, question_id: str) -> "_StubDF":
    """
    Simule performance_analysis.question_details(df_propre, question_id).
    Retourne un DataFrame (simulé) avec une seule ligne.

    Paramètre :
        df          – pandas.DataFrame ou dict (mode test) contenant la clé "_questions".
        question_id – identifiant de la question (ex. "Q07").

    Raises :
        ValueError – si la question n'existe pas dans les données.
                     (CDC 4.4.6 : ne retourne PAS None)
    """
    if isinstance(df, dict):
        questions = df.get("_questions", [])
        for q in questions:
            if str(q.get("Question_ID", "")) == str(question_id):
                return _StubDF([q])
        raise ValueError(
            f"Question '{question_id}' introuvable dans les données."
        )

    if hasattr(df, "to_dict"):
        raise ValueError(f"Question '{question_id}' introuvable dans les données.")

    raise ValueError(f"Question '{question_id}' introuvable dans les données.")
