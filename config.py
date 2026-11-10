"""Configuration commune du projet Class Analytics.

Toutes les constantes partagées par les modules sont définies ici :
aucune valeur ne doit être écrite en dur ailleurs dans le code.
"""

# ── Seuils de calcul
SEUIL_REUSSITE = 0.5            # réponse réussie si Taux >= 0.5
SEUIL_ADMIS = 10                # moyenne sur 20
SEUIL_MAITRISE = 0.5            # notion à revoir si Taux_maitrise < 0.5
MIN_QUESTIONS_DIFFICULTE = 2    # difficulté collective si >= 2 questions
NB_QUESTIONS_FAIBLES = 5

# ── Données
COLONNES_REQUISES = ["Etudiant_ID", "Matiere", "Question_ID", "Notion", "Note", "Note_Max"]
COLONNES_CORRESPONDANCE = ["Question_ID", "Matiere", "Notion", "Note_Max"]
EXTENSIONS_ACCEPTEES = [".csv", ".xlsx"]

# ── LLM (utilisé par Douaa, ne pas exploiter dans mes modules)
LLM_MODE = "local"
LOCAL_BASE_URL = "http://localhost:11434/v1"
LOCAL_MODEL = "qwen3"
API_BASE_URL = ""
API_MODEL = ""
LLM_TEMPERATURE = 0.2
LLM_TIMEOUT = 120
AGENT_MODE = "tools"
MAX_TOOL_ITERATIONS = 3
