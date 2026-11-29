# Guide de démonstration — validation jalon mi-parcours (fin S5)

Ce guide sert à préparer et rejouer la présentation en direct. Toutes les commandes ci-dessous ont été exécutées et vérifiées le 31/08/2026, puis revérifiées le 02/09/2026 (`docs/rapport_de_stage.md`, section 17) et le 03/09/2026 (sections 18-19 — un bug réel trouvé et corrigé dans `detecter_sortant.py`, qui affectait précisément l'exemple central utilisé dans cette démo, et l'axe « acheteurs comparables » de l'agent d'expansion réellement branché) ; les sorties citées sont réelles, pas des exemples reconstruits.

**Pour la soutenance (sujet, section 7 : « démonstration de 10 minutes »)** : voir `docs/archives/script_demonstration_10min.md` — déroulé minuté minute par minute, à suivre en direct. Ce guide-ci reste la référence technique complète (checklist, Q&A, filet de sécurité) ; l'autre est le script précis à dérouler.

## Avant la présentation (à faire la veille ou le matin même)

**Machine Windows depuis le 16-17/09/2026** (migration documentée au rapport de stage, section 20) : PostgreSQL 16 est une installation portable, pas un service géré par `brew`. La checklist ci-dessous reflète cet environnement ; les commandes `brew`/`pg_isready` des vérifications antérieures (31/08-03/09/2026, sur Mac) ne s'appliquent plus telles quelles sur cette machine.

```bash
cd "C:\Users\USER\Desktop\intelligence-marches-publics\intelligence-marches-publics"
venv/Scripts/python.exe -c "import sys; sys.path.append('.'); from db.connection import get_engine; get_engine().connect().close(); print('OK')"
```

**Si la connexion échoue** (serveur arrêté — cette installation portable n'est pas un service qui démarre seul au boot, contrairement à `brew services` sur Mac) :

```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows\demarrer_postgres.ps1
```

(Idempotent ; équivaut à `pg_ctl start -D %USERPROFILE%\pgsql16\data -w`.)

Cette opération ne touche à aucune donnée ; en cas d'arrêt non propre précédent (redémarrage de la machine, coupure), PostgreSQL rejoue automatiquement ses journaux WAL au démarrage (quelques secondes, déjà observé sans perte de données sur cette machine).

```bash
# 2. Suite de tests complète (~1 min)
pytest tests/ -q
# attendu (29/11/2026) : 106 passed, 4 skipped (110 collectés) — 2 skipped
# dépendent d'une vraie réponse de DuckDuckGo, niveau 5 de résolution
# d'identité — aléa réseau, pas un échec (peut repasser "85 passed, 3
# skipped" selon la réponse de DuckDuckGo au moment de l'exécution) ;
# 2 skipped nécessitent ANTHROPIC_API_KEY, absente par défaut — tests réels
# de scripts/verbaliser_llm.py, cf. section 17 du rapport de stage

# 3. Harnais d'évaluation (pièges de démonstration du sujet)
python scripts/harnais_evaluation.py
# attendu : 11/11 automatisés réussis, 0 cas restant (tous les pièges du sujet couverts)

# 4. Contrôle SIRENE
python scripts/verification_finale_sirene.py
# attendu : 8/8
```

Si les quatre commandes passent, la base et le code sont dans l'état présenté dans les slides — pas besoin de rejouer tout le pipeline d'ingestion (plusieurs heures) avant une démo.

## Pendant la présentation — les commandes à montrer en direct

### A. L'exemple central : une fiche de faits complète, de bout en bout (jalon S5)

```bash
python -c "
import sys; sys.path.append('.')
from scripts.bloc_de_decision import construire_bloc_de_decision, afficher_bloc
lignes = construire_bloc_de_decision('11000028800016', '72220000', 'COUR DES COMPTES')
afficher_bloc(lignes)
"
```

Sortie attendue (8 lignes, ≤ 10 imposées par le sujet ; revérifiée le 04/11/2026 après la reconstruction silver/gold et le correctif de la fourchette de prix, rapport de stage section 23 — même résultat avec `python scripts/briefing.py --acheteur "cour des comptes" --cpv 72220000`) :

```
============================================================
1. Acheteur : COUR DES COMPTES | Objet CPV : 72220000
2. Sortant probable : GRANT THORNTON, confiance élevée (couverture: 100%)
3. Échéance estimée : 2026-12-21 (dernier marché: 2026-07-21) (couverture: 100%)
4. Concurrents observés : CTF CONSEIL (3/11 attribution(s)), ERNST ET YOUNG ADVISORY (EY CONSULTING-EY PARTHENON-EY FABERNOVEL) (2/11 attribution(s)), RSM FRANCE (1/11 attribution(s)), ALTERMES (1/11 attribution(s)), PRICEWATERHOUSECOOPERS ADVISORY (1/11 attribution(s)) (couverture: 100%)
5. Fourchette de prix : 52 175 € — 66 300 € (n=11, moitié centrale des montants, indicatif) (couverture: 100%)
6. Pondération de l'acheteur : non disponible (couverture: 0%)
7. Historique : 11 marché(s) similaire(s) observé(s) — marché du sortant : 110000288000161000197376_72220000 (sur 11 marché(s) en source)
8. COUVERTURE GLOBALE : 89%
============================================================
```

**Changements par rapport à une version antérieure de ce guide, tous attendus, pas des régressions** :
- Ligne 5 (04/11/2026) : `41 864 € — 95 840 € (n=11)` → `52 175 € — 66 300 € (n=11, moitié centrale des montants)` — à partir de 5 marchés, la fourchette est le 1er-3e quartile plutôt que le min/max brut (rapport, section 23).
- Ligne 7 (04/11/2026) : l'uid du marché porte désormais le suffixe `_72220000` (nouveau format d'uid DECP du 30/09/2026).
- Ligne 3 (échéance) : `2027-01-21` → `2026-12-21`. Ce couple acheteur/CPV a 3 marchés tiés exactement sur la même `date_notification` (2026-07-21, durées 6/9/5 mois) — cas réel qui a servi à découvrir et corriger le bug documenté en section 18 du rapport de stage (`detecter_sortant.py`, l'échéance provenait parfois d'un marché différent du sortant retourné). `2026-12-21` = 2026-07-21 + 5 mois, la durée réelle du marché du sortant retourné ; `2027-01-21` (ancienne valeur) provenait à tort du marché tié à 6 mois.
- Ligne 4 (concurrents) : triés par fréquence décroissante depuis le correctif de la section 19 du rapport (CTF CONSEIL, le plus fréquent, apparaît en premier), plutôt que par ordre d'apparition — même liste, ordre différent.

Points à commenter en le montrant :
- ligne 5 : jamais "prix du marché : X €", toujours une fourchette + n + "indicatif" (vocabulaire imposé, sujet section 2) ;
- ligne 6 : "non disponible" plutôt que masqué — la pondération n'est publiée que par les avis européens TED eForms, et la Cour des comptes n'en a aucun sur ce périmètre (chiffrée quand l'acheteur la publie, ex. Région Île-de-France : prix/coût 50 % — qualité 50 %) ;
- couverture affichée à chaque ligne, jamais un 100% de façade sur l'ensemble (89% global, tiré vers le bas par la pondération à 0%).

### B. La fiche de faits JSON sous-jacente (chaque chiffre tracé à sa source)

```bash
python -c "
import sys, json; sys.path.append('.')
from scripts.fiche_de_faits import construire_fiche_de_faits
print(json.dumps(construire_fiche_de_faits('11000028800016', '72220000'), indent=2, ensure_ascii=False, default=str))
"
```

À montrer : chaque fait porte `provenance` et `couverture` — c'est cet objet, et uniquement lui, que recevrait un modèle de langage pour verbaliser (S7).

### C. Résolution d'identité — précision mesurée

```bash
python scripts/mesurer_precision_resolution.py
```

Attendu : 92% global / 100% hors homonymie (cible sujet : >90%, **désormais atteinte sur le chiffre global** — cf. rapport de stage, section 15, pour l'historique 87%/97% et l'analyse de la hausse).

### D. Embeddings — CPV mal saisi retrouvé par similarité (S4)

```bash
python -c "
import sys; sys.path.append('.')
from scripts.marches_similaires import trouver_marches_similaires
from db.connection import get_engine
from sqlalchemy import text
engine = get_engine()
with engine.connect() as c:
    m = c.execute(text(\"SELECT uid, objet, code_cpv FROM marches WHERE objet_embedding IS NOT NULL ORDER BY date_notification DESC LIMIT 1\")).fetchone()
print('Référence :', m.code_cpv, '-', m.objet[:70])
for r in trouver_marches_similaires(uid=m.uid, limite=5, exclure_meme_cpv=True):
    print(f\"  score={r['similarite']:.2f}  cpv={r.get('code_cpv')}  {r.get('objet','')[:60]}\")
"
```

Résultat vérifié le 16/08 : marché de référence en CPV 72267100 ("Maintenance Logiciel Isilog"), meilleur rapprochement à score 0.91 sur un CPV différent (72267000) — au-dessus du seuil de 0.6 retenu.

### E. Graphe concurrentiel — co-traitance transitive (S4)

```bash
python scripts/graphe_concurrentiel.py
```

Exemple réel obtenu le 16/08 (SIREN 378615363) : 19 co-traitants retrouvés à profondeur 1-2, dont Wavestone, BearingPoint, CGI, Talan, MC2I, Orange Business Services — via `WITH RECURSIVE` sur les tables existantes, aucune table de graphe séparée.

### F. Agent d'investigation d'identité — changement de raison sociale (S6, niveau 4)

```bash
python -c "
import sys; sys.path.append('.')
from db.connection import get_engine
from scripts.agent_investigation_identite import investiguer_via_historique_sirene
engine = get_engine()
with engine.connect() as c:
    print(investiguer_via_historique_sirene('FRANCE TELECOM', c))
"
```

Résultat vérifié : `{'siret': '38012986600...', 'siren': '380129866', 'methode': 'investigation_historique_denomination', 'score_confiance': 0.8}` — France Télécom a changé de raison sociale pour Orange en 2013 (même SIREN, vérifié en direct sur l'API SIRENE). Point à commenter : un homonyme *actuel* sans rapport existe aussi (SIREN 441965027) — le mécanisme ne le confond jamais avec un renommage car seules les périodes *passées* comptent.

### G. Filet de sécurité si le réseau/la base a un problème pendant la démo

- Les captures d'écran/sorties ci-dessus sont déjà dans ce document et dans les slides — en cas de souci technique en direct, les montrer telles quelles plutôt que d'improviser.
- `pytest tests/ -q` et `python scripts/harnais_evaluation.py` sont les deux commandes de repli les plus rapides (~1-2 min) pour prouver que l'état du dépôt est sain sans dérouler d'exemple métier.

## Questions probables et où trouver la réponse

| Question | Réponse courte | Détail |
|---|---|---|
| La résolution d'identité atteint-elle la cible du sujet (>90%) ? | Oui, depuis le 31/08/2026 : 92% global (contre 87% avant l'ajout de la résolution des entrepreneurs individuels et d'un tie-break sur le statut administratif). Hors homonymie non résoluble par le nom seul : 100%. | `docs/rapport_de_stage.md`, sections 4, 11 et 15 |
| Le sortant est-il fiable ? | Confiance calculée (aucune/faible/moyenne/élevée) selon le nombre de vagues de marchés ET leur cohérence temporelle, jamais juste le volume. | `scripts/detecter_sortant.py` |
| Que se passe-t-il si l'acheteur n'a aucun historique ? | `DONNÉES INSUFFISANTES`, jamais un sortant inventé — testé dans le harnais. | `python scripts/harnais_evaluation.py` |
| Et les filiales ? | Non modélisées volontairement (aucun dataset de structure de groupe chargé) ; documenté comme limite assumée plutôt que simulé par heuristique non fiable. | `scripts/graphe_concurrentiel.py`, docstring |
| Qu'est-ce qui reste à faire ? | Les 3 agents S6 sont désormais implémentés, BOAMP est connecté, Pydantic/JSON Schema sont utilisés, et une verbalisation par LLM existe (`scripts/verbaliser_llm.py`, `claude-haiku-5-5` depuis le 28/11/2026, cf. sections 17 et 27 du rapport) — pas encore branchée par défaut sur le bloc de décision. Reste hors périmètre : Pappers/Infogreffe (1 des 6 sources du sujet, API payante), seul écart réel restant. | `docs/rapport_de_stage.md`, sections 8, 15, 16 et 17 |
| Précision du sortant et coût/latence sont-ils mesurés ? | Oui : 6/6 (100%) sur le SIREN du sortant (1 cas exclu et documenté, structurellement indécidable) ; coût 0,00 EUR par briefing (`construire_bloc_de_decision()` n'invoque aucun LLM). Latence mesurée le 16-17/09/2026 (revue à la hausse par rapport aux passes précédentes — volume de données nettement supérieur depuis l'import complet réellement abouti, cf. rapport de stage section 20), 5 répétitions par cas, préchauffage exclu du chronométrage : cas ambigu (Pyrénées-Orientales) médiane **63 ms** ; cas riche (Cour des Comptes) médiane **75 ms** ; données insuffisantes (acheteur inconnu) médiane **97 ms** ; cas pauvre qui déclenche réellement l'agent d'expansion médiane **303 ms**. | `python scripts/mesurer_precision_sortant.py` et `python scripts/mesurer_cout_latence_briefing.py` |
| L'agent d'enrichissement web est-il fiable ? | Implémenté (niveau 5, dernier recours), mais réseau-dépendant par nature : le connecteur scrape l'interface HTML de DuckDuckGo (aucune API gratuite stable n'existe pour cet usage), qui peut répondre par un défi anti-bot plutôt que des résultats. Dégradation gracieuse vérifiée : le briefing reste valide, simplement sans ce candidat. | `scripts/agent_enrichissement_web.py`, `connectors/web_ouvert.py` |
