"""
config.py – Configuration centrale du projet Class Analytics.

Ce fichier est partagé par tous les modules.
Il est lu par load_dotenv() au démarrage de l'application.
NE JAMAIS inscrire de clé API directement ici.
"""

import os
from dotenv import load_dotenv

# Charge les variables d'environnement depuis .env (s'il existe)
load_dotenv()

# ─────────────────────────────────────────
# MODE LLM
# "local"  → Ollama (aucune clé API requise)
# "api"    → Fournisseur externe (clé API dans .env)
# ─────────────────────────────────────────
LLM_MODE: str = os.getenv("LLM_MODE", "local")

# ─────────────────────────────────────────
# CONFIGURATION LOCALE (Ollama)
# ─────────────────────────────────────────
LOCAL_BASE_URL: str = os.getenv("LOCAL_BASE_URL", "http://localhost:11434/v1")
LOCAL_MODEL: str = os.getenv("LOCAL_MODEL", "qwen3")

# ─────────────────────────────────────────
# CONFIGURATION API EXTERNE
# ─────────────────────────────────────────
API_BASE_URL: str = os.getenv("API_BASE_URL", "https://api.openai.com/v1")
API_MODEL: str = os.getenv("API_MODEL", "gpt-4o-mini")

# ─────────────────────────────────────────
# PARAMÈTRES DU LLM
# ─────────────────────────────────────────
LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.2"))
LLM_TIMEOUT: int = int(os.getenv("LLM_TIMEOUT", "120"))

# ─────────────────────────────────────────
# PARAMÈTRES DE L'AGENT
# ─────────────────────────────────────────
# "tools"   → L'agent utilise les function-calls
# "context" → L'agent reçoit les données directement dans le prompt
AGENT_MODE: str = os.getenv("AGENT_MODE", "tools")
MAX_TOOL_ITERATIONS: int = int(os.getenv("MAX_TOOL_ITERATIONS", "3"))

# Nombre maximum de tours de conversation conservés dans l'historique
MAX_HISTORY_TURNS: int = int(os.getenv("MAX_HISTORY_TURNS", "10"))

# ─────────────────────────────────────────
# SEUILS PÉDAGOGIQUES
# (utilisés par recommendations.py)
# ─────────────────────────────────────────
# En dessous de ce taux, une notion est considérée comme non maîtrisée
SEUIL_MAITRISE: float = float(os.getenv("SEUIL_MAITRISE", "0.5"))   # CDC : 0.5

# En dessous de ce taux, une question est considérée comme "faible"
SEUIL_QUESTION_FAIBLE: float = float(os.getenv("SEUIL_QUESTION_FAIBLE", "0.50"))

# --- Constantes partagees avec data-analysis ---
SEUIL_REUSSITE = 0.5
SEUIL_ADMIS = 10
MIN_QUESTIONS_DIFFICULTE = 2
NB_QUESTIONS_FAIBLES = 5
COLONNES_REQUISES = ["Etudiant_ID", "Matiere", "Question_ID", "Notion", "Note", "Note_Max"]
COLONNES_CORRESPONDANCE = ["Question_ID", "Matiere", "Notion", "Note_Max"]
EXTENSIONS_ACCEPTEES = [".csv", ".xlsx"]
