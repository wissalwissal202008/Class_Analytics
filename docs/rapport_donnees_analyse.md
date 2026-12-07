# Rapport – Bloc Données & Analyse

Projet 6 : Class Analytics · BTS Développement de l'Intelligence Artificielle
Responsable du bloc : Wissal · Équipe : Wissal, Aya, Douaa

---

## 1. Rôle et périmètre

Le sujet demande à l'agent d'importer un fichier de résultats, d'identifier les questions
les moins réussies et les notions à revoir, puis de produire des graphiques et des
recommandations. Les deux premières exigences relèvent du bloc Données & Analyse :
tous les calculs du projet sont faits ici, l'agent (Douaa) et l'interface (Aya) ne font
qu'utiliser les résultats.

| Fonctionnalité du cahier des charges | Module |
|---|---|
| F01 Importation (CSV, Excel) | `modules/import_data.py` |
| F02 Validation, F03 Nettoyage | `modules/data_cleaning.py` |
| F04 Statistiques générales | `modules/statistics.py` |
| F05 Analyse par matière, F06 Questions les moins réussies, F07 Notions à revoir | `modules/performance_analysis.py` |
| Pipeline : enchaînement des étapes, un seul dictionnaire de résultats | `modules/pipeline.py` |
| Jeu de démonstration et fichiers de test invalides | `data/` |
| Faux résultats pour l'équipe (semaine 1) | `tests/fake_results.py` |

Aucun de ces modules n'utilise Streamlit ni le LLM : la plateforme du professeur peut
les réutiliser seuls, avec un unique appel à `run_analysis(fichier)`.

## 2. Fonctionnement

1. **Import** : le fichier est lu tel que le professeur l'a créé. Le programme repère la
   ligne d'en-tête, reconnaît le rôle de chaque colonne d'après son nom (« Élève »,
   « N° anonymat », « Matière », « Compétence », « Barème »…), ignore les colonnes
   inutiles (Nom, Prénom, Total, Moyenne, Appréciation…) et accepte une ligne par
   réponse ou une ligne par étudiant avec une colonne par question. Le barème peut être
   écrit dans l'en-tête (« Ex1 (/4) ») et les notions dans une ligne « Notion ».
2. **Validation et nettoyage** : chaque réponse est contrôlée (valeur manquante, note
   non numérique, note négative, note supérieure au barème, doublon, incohérence).
   Une ligne fautive est écartée avec un message qui indique le numéro de ligne tel que
   le professeur le voit dans son fichier, la colonne et le motif ; le reste du fichier
   est analysé.
3. **Calculs** (règles de la section 3 du cahier des charges, seuils dans `config.py`) :
   moyenne de chaque étudiant sur 20, statistiques de la classe, résultats par matière,
   taux de réussite de chaque question, taux de maîtrise de chaque notion, notions à
   revoir et difficultés collectives.
4. **Résultat** : `run_analysis()` renvoie un dictionnaire unique, contrat commun avec
   l'agent et l'interface. Le tableau complet des notes (`df_propre`) n'est jamais
   transmis au LLM.

## 3. Résultats et vérification

### Tests automatiques

| Module | Tests |
|---|---|
| Import | 45 |
| Validation et nettoyage | 19 |
| Statistiques | 4 |
| Analyse des performances | 10 |
| Pipeline | 16 |
| **Total du bloc** | **94** |

Sur `main`, après fusion des trois parties, les **195 tests du projet** passent.

### Vérification des calculs à la main

Le jeu de démonstration (40 étudiants, 3 matières, 18 questions, 720 réponses) est généré
par `data/generate_dataset.py` avec une graine fixe. Les valeurs attendues ont été
calculées indépendamment et écrites dans `data/README_dataset.md` ; l'application
retrouve exactement les mêmes :

| Indicateur | Valeur attendue | Valeur affichée |
|---|---|---|
| Moyenne de la classe | 11,84 / 20 | 11,84 / 20 |
| Médiane | 12,02 | 12,02 |
| Notes extrêmes | 7,31 – 17,16 | 7,31 – 17,16 |
| Taux de réussite | 75 % | 75 % |
| Notion à revoir | Boucles (Python), 28,75 %, 2 questions | Boucles, 28,75 %, difficulté collective |

### Critères de validation du cahier des charges (section 8.2) pour ce bloc

| Critère | Résultat |
|---|---|
| Fichiers CSV et Excel acceptés, au format long et au format large | ✅ |
| Le même jeu de données donne exactement les mêmes résultats en long et en large | ✅ (CSV, Excel long et Excel large identiques, vérifié par un test) |
| Fichier invalide rejeté avec un message clair | ✅ (extension, fichier vide, aucune colonne de notes) |
| Ligne fautive rejetée avec la ligne et le motif | ✅ ex. « ligne 4, colonne Note : Note supérieure à Note_Max (6.0 > 5.0) » |
| Indicateurs conformes au calcul à la main | ✅ (tableau ci-dessus) |
| Notion volontairement faible détectée « à revoir » | ✅ Boucles, seule notion à revoir |

### Fichier « réel » non formaté

Un fichier Excel imitant un vrai fichier de professeur (`data/demo/controle_prof.xlsx` :
titre au-dessus du tableau, colonnes Nom, Prénom, Total et Appréciation, barème dans
l'en-tête, lignes « Matière » et « Notion », une absence) est analysé sans aucune
préparation : 39 réponses acceptées, l'absence signalée à la ligne 9, et la notion
Boucles détectée à revoir (31,58 %, 2 questions).

## 4. Décisions techniques

Les choix que le cahier des charges ne fixait pas sont détaillés dans
`docs/hypotheses_donnees_analyse.md`. Les principaux :

- **Reconnaissance automatique des colonnes.** Le cahier des charges prévoyait des noms
  de colonnes exacts. Nous avons jugé que le professeur ne devait pas adapter son
  fichier à l'application : les colonnes sont reconnues d'après leur nom et leur contenu.
  Conséquence assumée (écart avec les sections 4.3 et 8.2) : un fichier sans
  correspondance n'est plus rejeté, il est analysé avec des avertissements.
- **Information absente, jamais inventée.** Si le barème manque, il est estimé d'après la
  meilleure note obtenue, avec un avertissement. Si les notions manquent, aucune notion
  n'est signalée « à revoir » : l'application demande le fichier de correspondance.
- **Arrondis.** La moyenne de chaque étudiant est arrondie à 2 décimales avant de décider
  s'il est admis ; le seuil des notions s'applique au taux exact.
- **Un message par ligne rejetée**, en français et prêt à afficher.

## 5. Limites

- **Ce qui n'est pas dans le fichier ne peut pas être deviné.** Sans notion de chaque
  question, les notions à revoir ne sont pas calculées ; seules les questions faibles le sont.
- **Barème estimé.** Quand aucun étudiant n'obtient la note maximale, le barème estimé est
  trop bas : les taux de réussite sont alors surestimés et une difficulté peut être sous-estimée.
- **Reconnaissance par liste de noms.** Une colonne au nom inconnu qui contient des nombres
  (par exemple « Bonus » ou « Coef ») est prise pour une question. Sans colonne d'identifiant
  reconnue, la première colonne sert d'identifiant.
- **Formats.** Seule la première feuille d'un classeur Excel est lue ; les formats `.xls`
  et `.ods` ne sont pas acceptés.
- **Calculs.** Les questions pèsent selon leur barème ; les coefficients d'épreuve ne sont
  pas gérés. Sur une petite classe, un seul étudiant fait varier fortement les taux.
- **Validation.** Les tests ont été faits sur des données fictives : aucun fichier réel de
  professeur n'a encore été testé. Le développement s'est fait en Python 3.12, le projet
  vise Python 3.11 (bibliothèques compatibles avec les deux).

## 6. Risques et mesures

| Risque | Mesure prise |
|---|---|
| Données personnelles dans le fichier | Colonnes Nom et Prénom ignorées ; le tableau des notes n'est jamais envoyé au LLM ; l'application rappelle d'utiliser des résultats anonymisés |
| Colonne mal reconnue sans que le professeur le voie | Avertissements affichés à l'import ; onglet « Données » qui montre les réponses telles qu'elles ont été comprises |
| Barème estimé faux | Avertissement qui liste chaque barème estimé et indique comment donner le vrai |
| Écart avec le cahier des charges sur les fichiers sans correspondance | Décision documentée, à valider par l'équipe et le professeur |
| Changement de version de pandas | Versions fixées dans `requirements.txt` |
| Module `statistics.py` homonyme d'un module standard de Python | Import toujours absolu (`from modules import statistics`), documenté |
| Conflits entre les branches de l'équipe | Fusion simulée et tests complets avant chaque intégration |

## 7. Pistes d'amélioration

- Tester l'import sur un vrai fichier anonymisé fourni par le professeur et compléter la
  liste des noms de colonnes reconnus.
- Permettre au professeur de corriger le rôle d'une colonne dans l'interface quand la
  reconnaissance se trompe.
- Lire toutes les feuilles d'un classeur (une feuille par matière ou par contrôle).
- Gérer les coefficients et suivre l'évolution d'une classe sur plusieurs contrôles.
