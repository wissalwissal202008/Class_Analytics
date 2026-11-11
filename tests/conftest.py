"""
tests/conftest.py – Configuration globale de Pytest pour Class Analytics.

Ce fichier est chargé automatiquement par Pytest avant l'exécution des tests.
Il configure le path Python et les variables d'environnement de test.
"""

import os
import sys

# Ajoute la racine du projet au sys.path pour tous les tests
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Variables d'environnement de test (ne jamais utiliser de vraies clés ici)
os.environ.setdefault("LLM_MODE", "local")
os.environ.setdefault("LOCAL_BASE_URL", "http://localhost:11434/v1")
os.environ.setdefault("LOCAL_MODEL", "qwen3")
os.environ.setdefault("LLM_TEMPERATURE", "0.2")
os.environ.setdefault("LLM_TIMEOUT", "120")
os.environ.setdefault("AGENT_MODE", "tools")
os.environ.setdefault("MAX_TOOL_ITERATIONS", "3")
os.environ.setdefault("MAX_HISTORY_TURNS", "10")
os.environ.setdefault("SEUIL_MAITRISE", "0.60")
os.environ.setdefault("SEUIL_QUESTION_FAIBLE", "0.50")
