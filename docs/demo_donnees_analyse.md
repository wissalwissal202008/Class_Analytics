# Démonstration – Bloc Données & Analyse (Wissal)

Durée : environ 5 minutes. Tous les fichiers utilisés sont fictifs.

## Avant la démo

```bash
pip install -r requirements.txt
python -m pytest            # 195 tests réussis
streamlit run app.py
```

Sans Ollama lancé, l'application affiche des recommandations de secours : c'est normal,
et ça montre le garde-fou n°5 du cahier des charges. Pour la partie de Douaa, lancer
Ollama avant.

---

## Étape 1 – Le jeu de démonstration (1 min)

**Action :** bouton « Utiliser le jeu de démonstration ».

**À montrer :**
- « **720** lignes acceptées · **0** lignes rejetées » ;
- les tuiles : 40 étudiants, moyenne **11,84 / 20**, médiane **12,02**, extrêmes
  **7,31 – 17,16**, taux de réussite **75 %** ;
- graphique des notions : **Boucles** est la seule notion sous le seuil de 50 %.

**À dire :** « Ces valeurs ont été calculées à la main dans `data/README_dataset.md` :
l'application retrouve exactement les mêmes. Boucles a été rendue faible exprès dans
les données pour vérifier que la détection fonctionne. »

## Étape 2 – Un fichier avec des erreurs (1 min)

**Action :** importer `data/test_files/manquants_doublons.csv`.

**À montrer :** « 8 lignes acceptées · 4 lignes rejetées », puis le détail :

| Ligne | Colonne | Motif |
|---|---|---|
| 4 | Note | valeur manquante dans la colonne Note |
| 7 | — | doublon : ligne identique à la ligne 5 |
| 9 | Matiere | valeur manquante dans la colonne Matiere |
| 12 | Note | doublon : même étudiant et même question avec une note différente (déjà présent ligne 11) |

**À dire :** « Le fichier n'est pas rejeté en entier : seules les lignes fautives sont
écartées, avec le numéro de ligne que le professeur voit dans son fichier. La note
écrite "2,5" avec une virgule est acceptée. »

Variante : `data/test_files/note_superieure_max.csv` (lignes 4 et 8 : note supérieure
au barème ; ligne 12 : note négative).

## Étape 3 – Le fichier du professeur tel qu'il est (2 min)

**Action :** importer `data/demo/controle_prof.xlsx`. L'ouvrir d'abord dans Excel pour
montrer qu'il n'a rien de spécial : un titre au-dessus du tableau, les colonnes
« N° anonymat », « Nom », « Prénom », « Total /16 », « Appréciation », le barème dans
l'en-tête (« Ex1 (/4) ») et des lignes « Matière » et « Notion ».

**À montrer :**
- « 39 lignes acceptées · 1 ligne rejetée » : l'élève absent (« abs ») à la **ligne 9** ;
- 10 étudiants, moyenne **12,31 / 20** ;
- questions les moins réussies : Ex2 (30 %) et Ex1 (33 %), toutes deux sur Boucles ;
- notion à revoir : **Boucles**, maîtrise **32 %**, 2 questions (difficulté collective).

**À dire :** « Le professeur n'a pas besoin de refaire son fichier. Le programme trouve
l'en-tête, reconnaît les colonnes par leur nom, ignore Nom, Total et Appréciation, et lit
le barème dans l'en-tête. »

Variante : importer `data/test_files/large_sans_correspondance.csv` seul. Montrer le
bandeau « À savoir sur ce fichier » : barème estimé, notions non indiquées. **À dire :**
« Quand une information n'est pas dans le fichier, on ne l'invente pas : on prévient le
professeur et on lui dit comment la donner. »

## Étape 4 – Même résultat quel que soit le format (30 s)

**Action :** importer `data/sample_data_large.xlsx` (une ligne par étudiant) avec
`data/correspondance_questions.csv` comme correspondance.

**À montrer :** exactement les mêmes chiffres qu'à l'étape 1 (11,84 ; Boucles 28,75 %).

## Étape 5 – Les tests (30 s)

**Action :** dans un terminal, `python -m pytest`.

**À dire :** « 195 tests, dont 94 pour l'import, le nettoyage et les calculs. Ils
vérifient notamment que le CSV, l'Excel et le format large donnent exactement les
mêmes résultats. »

---

## Questions possibles du jury

- **Pourquoi pas de LLM pour les calculs ?** Le LLM peut se tromper dans un calcul ; les
  chiffres viennent de pandas et sont vérifiables. Le LLM ne fait que rédiger.
- **Et si le fichier n'a pas de notions ?** Les questions faibles sont calculées, mais
  aucune notion n'est inventée : l'application demande un fichier de correspondance.
- **Et si le barème manque ?** Il est estimé d'après la meilleure note, avec un
  avertissement. Limite : si personne n'a eu la note maximale, le barème estimé est trop
  bas.
- **Les données personnelles ?** Les colonnes Nom et Prénom sont ignorées, et le tableau
  des notes n'est jamais envoyé au LLM : seulement des chiffres agrégés.
