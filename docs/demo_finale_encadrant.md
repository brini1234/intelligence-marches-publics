# Guide de démonstration à l'encadrant, pas à pas

Ce guide explique, étape par étape, comment montrer le projet à ton encadrant. Il ne suppose aucune connaissance technique : copie chaque commande, colle-la dans PowerShell (clic droit), puis appuie sur **Entrée**.

- **Durée** : 10 minutes de démonstration, puis les questions.
- **Discours complet à prononcer** : `docs/speech_soutenance.md`.
- **Slides** : la présentation sur claude.ai (« Soutenance — Intelligence concurrentielle marchés publics »), ou l'aperçu local `docs/slides/soutenance.html`.
- **Chiffres vérifiés le 02/12/2026** sur la vraie base.

---

## 1. La veille : vérifier que tout marche (10 min)

Redémarre le PC, puis fais exactement ceci.

**1.1 Ouvrir PowerShell** : touche Windows, tape `powershell`, clique sur « Windows PowerShell ».

**1.2 Aller dans le dossier du projet :**
```powershell
cd "C:\Users\USER\Desktop\intelligence-marches-publics\intelligence-marches-publics"
```

**1.3 Démarrer la base de données** (obligatoire après chaque redémarrage du PC) :
```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows\demarrer_postgres.ps1
```
✅ Attendu : `PostgreSQL accepte déjà les connexions sur localhost:5432.` (ou un message de démarrage).

**1.4 Afficher correctement les accents :**
```powershell
$env:PYTHONIOENCODING = "utf-8"
```

**1.5 Lancer tous les tests (environ 1 minute) :**
```powershell
venv\Scripts\python.exe -m pytest tests/ -q
```
✅ Attendu : aucun échec, par exemple `105 passed, 5 skipped` (110 tests). Les 4 à 5 « skipped » ne sont pas des erreurs : 2 dépendent de DuckDuckGo (qui bloque parfois les robots), 1 de l'API BOAMP (son échantillon du jour ne contient parfois aucun avis CPV 72), 2 demandent une clé Anthropic, non configurée.

**1.6 Lancer le harnais d'évaluation (2 secondes) :**
```powershell
venv\Scripts\python.exe scripts\harnais_evaluation.py
```
✅ Attendu : `Résultat : 11/11 vérifications automatisées réussies`.

**1.7 Préparer le rapport détaillé :**
```powershell
venv\Scripts\python.exe scripts\briefing.py --acheteur "cour des comptes" --cpv 72220000 --json sortie\fiche.json --rapport sortie\rapport.md
```
Cette commande crée `sortie\rapport.md` et `sortie\fiche.json`, que tu montreras pendant la démo.

Si tout est ✅, tu es prête.

---

## 2. Juste avant la démo : préparer l'écran (5 min)

1. Refais les étapes **1.1 à 1.4** (dossier, PostgreSQL, accents).
2. Pour que la démo 2 ne cherche pas internet (Wi-Fi de la salle incertain), tape aussi :
   ```powershell
   $env:HF_HUB_OFFLINE = "1"
   ```
   Le modèle d'embeddings est déjà sur ton PC ; cette ligne lui dit de ne pas vérifier en ligne.
3. Agrandis le texte de PowerShell : `Ctrl` + molette de la souris vers le haut. Vise une taille lisible depuis le fond de la salle.
4. Ouvre les slides en plein écran (touche `F11` dans le navigateur).
5. Ouvre `sortie\rapport.md` dans VS Code ou le Bloc-notes, et laisse-le en arrière-plan.
6. Garde ce guide ouvert sur ton téléphone ou imprimé.

Pour passer d'une fenêtre à l'autre : `Alt` + `Tab`.

---

## 3. La démonstration, minute par minute

| Temps | Slide | Ce que tu fais |
|---|---|---|
| 0:00 – 0:45 | 1-3 (couverture, problème, promesse) | Tu parles, sans terminal |
| 0:45 – 2:00 | 4-5 (architecture, pipeline) | Tu parles, sans terminal |
| 2:00 – 4:30 | 6-7 (démo 1, lecture) | **Commande A**, puis tu montres le rapport |
| 4:30 – 5:45 | 8 (démo 2) | **Commande B** |
| 5:45 – 7:00 | 9 (pièges) | **Commandes C et D** |
| 7:00 – 8:00 | 10 (porte) | **Commande E** |
| 8:00 – 9:15 | 11 (métriques) | **Commande F** |
| 9:15 – 10:00 | 12-13 (limites, conclusion) | Tu parles, puis les questions |

### Commande A : le cas central (démo 1)
```powershell
venv\Scripts\python.exe scripts\briefing.py --acheteur "cour des comptes" --cpv 72220000
```
**Ce que tu dois voir :**
```
2. Sortant probable : GRANT THORNTON, confiance élevée (couverture: 100%)
3. Échéance estimée : 2026-12-21 (dernier marché: 2026-07-21)
4. Concurrents observés : CTF CONSEIL (3/11 attribution(s)), ERNST ET YOUNG ADVISORY (...) (2/11), RSM FRANCE (1/11), ...
5. Fourchette de prix : 52 175 € — 66 300 € (n=11, moitié centrale des montants, indicatif)
6. Pondération de l'acheteur : non disponible (couverture: 0%)
8. COUVERTURE GLOBALE : 89%
```
**Ensuite :** `Alt` + `Tab` vers `sortie\rapport.md`. Montre le tableau « Faits, provenance et couverture » (la source de chaque chiffre), puis le tableau « Marchés sources » (les 11 vrais marchés).

### Commande B : objet en texte libre (démo 2)
⚠️ Elle met environ 8 secondes hors ligne (12 avec internet), le temps de charger le modèle d'embeddings : **continue à parler pendant ce temps**.
```powershell
venv\Scripts\python.exe scripts\briefing.py --acheteur "cour des comptes" --objet "audit de la sécurité des systèmes d'information"
```
**Ce que tu dois voir :** `CPV déduit de l'objet par similarité : 72500000`, puis `confiance faible` et `COUVERTURE GLOBALE : 33%`.

### Commande C : piège de la centrale d'achat
```powershell
venv\Scripts\python.exe scripts\briefing.py --acheteur 77605646700587 --cpv 72000000
```
**Ce que tu dois voir :** `DONNÉES INSUFFISANTES : Marché notifié par une centrale d'achat (UGAP)...`

### Commande D : piège de l'acheteur sans historique
```powershell
venv\Scripts\python.exe scripts\briefing.py --acheteur 00000000000000 --cpv 72220000
```
**Ce que tu dois voir :** `DONNÉES INSUFFISANTES : Aucun marché trouvé pour cet acheteur`

### Commande E : la porte anti-hallucination
```powershell
venv\Scripts\python.exe scripts\demo_porte_verification.py
```
**Ce que tu dois voir :** d'abord `ACCEPTÉ`, puis `REJETÉ`, avec la liste de ce qui a été inventé : `999999`, `Sopra Steria`, `2025-03-14`.

### Commande F : le harnais d'évaluation
```powershell
venv\Scripts\python.exe scripts\harnais_evaluation.py
```
**Ce que tu dois voir :** 11 lignes `✅ PASS`, puis `Résultat : 11/11`.

---

## 4. Les chiffres à connaître par cœur

| Ce que demande le sujet (section 8) | Cible | Résultat mesuré |
|---|---|---|
| Affirmations sourcées | 100 % | **100 %** : chaque fait porte sa provenance |
| Hallucination | 0 % | **0 %** : garanti par la porte de vérification |
| Précision de résolution d'identité | > 90 % | **92 %** (36/39), 100 % hors homonymes stricts |
| Précision de détection du sortant | mesurée | **6/6** sur cas connus |
| Couverture | mesurée | **89 %** sur le cas riche, 0 % sur les pièges |
| Coût et latence | mesurés | **0,00 €** par briefing, **75 à 384 ms** |

Autres chiffres utiles :
- **110** tests automatisés : aucun échec, 4 à 5 ignorés quand un service externe (DuckDuckGo, BOAMP, clé Anthropic) ne répond pas ; harnais **11/11**, contrôles SIRENE **8/8**.
- Données brutes (bronze, France, 3 ans, tous secteurs) : **plus de 2 millions** de marchés DECP distincts (3,6 millions de lignes sur 4 chargements) et **107 839** avis TED distincts (302 785 lignes).
- Après nettoyage (silver) : **1,2 million** de marchés.
- Référentiel SIRENE : **73 millions** de lignes (29,8 M entreprises + 43,7 M établissements).
- Base finale (gold, CPV 72) : **33 195** marchés, **3 037** acheteurs, **6 360** entreprises.

---

## 5. Les questions probables et quoi répondre

| Question | Réponse simple |
|---|---|
| D'où viennent les concurrents ? | D'une jointure SQL sur le SIREN officiel des entreprises, jamais d'un modèle de langage. |
| Trois marchés notifiés le même jour (RSM, Grant Thornton, Altermes) : pourquoi Grant Thornton ? | Ce sont des lots attribués le même jour (21/07/2026). Le départage est reproductible : le plus petit SIREN passe en premier (Grant Thornton 632013843, avant RSM 800709891 et Altermes 883701609). C'est un choix arbitraire entre co-titulaires réels, limite documentée dans `scripts\detecter_sortant.py`. La « confiance élevée » porte sur la régularité des renouvellements de la chaîne, pas sur ce départage. Et les trois titulaires apparaissent dans le bloc : Grant Thornton en sortant, RSM et Altermes en concurrents observés. |
| Pourquoi pas une recherche sémantique (vecteurs) partout ? | « Combien de marchés X a gagnés chez Y » a une réponse exacte en SQL. Les vecteurs servent à un seul endroit : rapprocher des objets de marché quand le code CPV est mal saisi. |
| Avez-vous choisi les données à la main ? | Non : DECP et TED sont chargés en entier, nettoyés, et le filtre CPV 72 n'est appliqué qu'à la fin (couche gold). |
| Pourquoi la fourchette est « la moitié centrale » ? | Dans DECP, un montant est souvent le plafond d'un accord-cadre, ou un montant symbolique. Prendre le min et le max serait trompeur. On affiche du 1er au 3e quartile, avec « indicatif ». Les montants sous 1 € sont écartés. |
| Pourquoi « non disponible » sur la pondération ? | Seuls les avis européens TED publient les critères prix/technique. La Cour des comptes n'en a pas sur ce périmètre : on l'affiche au lieu de deviner. |
| Où sont les 3 agents ? | Expansion pilotée par la couverture (on l'a vue en démo 2), investigation d'identité, enrichissement web. Les requêtes du briefing ne sont pas des agents : leur plan est connu d'avance. |
| Et les filiales et groupes ? | Non modélisés : aucune donnée fiable de structure de groupe n'est chargée. C'est une limite assumée. Le graphe de co-traitance existe (`scripts\graphe_concurrentiel.py`, requête récursive). |
| Si internet ou une API tombe ? | Le bloc de décision ne lit que la base locale et le modèle d'embeddings déjà téléchargé : il fonctionne sans réseau. Seuls le chargement des données (pipeline) et l'agent web ont besoin d'internet. |
| La démo 2 a pris une dizaine de secondes, pas 75 à 384 ms ? | La latence mesurée porte sur le briefing avec un code CPV (`--cpv`). Avec `--objet`, il faut d'abord charger le modèle d'embeddings en mémoire (environ 10 s, une fois par lancement) ; la recherche elle-même reste rapide. |
| 3,6 millions de lignes DECP, ce sont 3,6 millions de marchés ? | Non : ce sont les lignes brutes de 4 chargements successifs, gardées pour le versionnement (2 047 058 identifiants distincts). Côté TED, 302 785 lignes pour 107 839 avis distincts. Après déduplication (silver) : 1,2 million de marchés. |
| Et l'ancien format TED, d'avant eForms ? | eForms est obligatoire depuis le 25 octobre 2023. Le premier avis chargé date du 8 septembre 2023 : 4 446 avis sur 107 839 (4 %) sont antérieurs à la bascule, tout le reste est eForms. Le projet passe par l'API Search v3 de TED, qui renvoie les mêmes champs pour les deux formats ; la pondération n'est lue que dans les avis eForms. |
| Le test « CPV mal saisi » du harnais peut-il échouer ? | Non, et c'est volontaire : il vérifie le mécanisme (retrouver des marchés à CPV différent, chacun avec son score de similarité), pas le fait de trouver un voisin très proche à chaque exécution, qui dépend des données du jour. Le détail affiché indique si un voisin à 0,6 ou plus a été trouvé : oui le 02/12/2026, avec un score de 0,91. Ce choix est écrit dans le script et dans le rapport (annexe C, section 9.1). Le rendre strict (exiger 0,6) le rendrait dépendant des données, comme l'était le test BOAMP. |
| Pourquoi seulement la France, alors que le sujet parle aussi de l'UE ? | Le sujet laissait le choix en première semaine (« France seule ou France+UE »). J'ai choisi la France pour disposer d'un référentiel d'entreprises complet (SIRENE) ; les titulaires étrangers de marchés français sont quand même détectés. L'extension à l'UE est la première piste du rapport (section 8). |
| Pourquoi Pappers n'est pas connecté ? | API payante, aucune clé disponible. Construire un connecteur sans pouvoir le tester irait contre le principe du projet. |
| L'offre parlait d'orchestrateur multi-agents et de RAG : où sont-ils ? | Le sujet détaillé de mon encadrant a précisé l'offre. L'orchestrateur, c'est `scripts\briefing.py` et `scripts\fiche_de_faits.py`, qui enchaînent les calculs et n'appellent l'agent d'expansion que si la couverture est trop faible ; pour l'identité, `scripts\resolution_identite.py` n'appelle les agents d'investigation et web qu'après l'échec des règles déterministes. Le RAG, c'est une recherche SQL (et par embeddings pour l'objet du marché), puis une génération limitée aux faits retrouvés, contrôlée par la porte de vérification. Le sujet a limité les agents et la recherche sémantique parce qu'une question qui a une réponse exacte en SQL ne doit pas passer par une approximation : c'est ce qui garantit 100 % d'affirmations sourcées. Détail : rapport, section 1. |
| Le LLM est-il utilisé ? | Le bloc par défaut n'en utilise aucun (0 €). Une verbalisation par Claude Haiku existe en option (`--llm`), toujours contrôlée par la porte, avec retour au texte standard en cas d'échec. |

Si tu ne connais pas une réponse, dis : « C'est documenté dans le rapport de stage, je peux vous montrer la section. » Le rapport est `docs\rapport_de_stage.md`.

---

## 6. Si quelque chose se passe mal

| Problème | Solution |
|---|---|
| Erreur de connexion à la base | Relance la commande **1.3** (PostgreSQL) |
| `introuvable` / `cannot find path` | Tu n'es pas dans le bon dossier : relance **1.2** |
| Accents bizarres (`Ã©`) | Relance **1.4** |
| La démo 2 semble bloquée | C'est normal pendant environ 10 secondes : continue à parler |
| Une commande échoue en direct | Pas de panique : les slides 6 et 8 montrent les vraies sorties. Montre-les et continue |

Preuve rapide que tout est sain : `venv\Scripts\python.exe scripts\harnais_evaluation.py` (2 secondes).
