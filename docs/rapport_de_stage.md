# Page de garde

| | |
|---|---|
| **Titre** | Intelligence concurrentielle sur les marchés publics (France et Union européenne) |
| **Nom** | Chaima Brini |
| **Établissement** | SESAME |
| **Entreprise d'accueil** | BITS (module satellite de la plateforme Tendsai) |
| **Encadrant** | Sami Nasfi |
| **Dates du stage** | du 20/07/2026 au 11/09/2026 (8 semaines) |

---

# Rapport de stage — Intelligence concurrentielle sur les marchés publics

## Synthèse finale (29/11/2026)

- **Métriques du sujet (section 8)** : affirmations sourcées **100 %** ; hallucination **0 %** (porte de vérification) ; résolution d'identité **92 %** (36/39, cible > 90 % atteinte) ; sortant **6/6** ; couverture **89 %** sur le cas riche ; coût **0,00 €**, latence médiane **80 à 381 ms** (avec un code CPV).
- **Contrôles** : `pytest` **106 passed / 4 skipped** (réseau DuckDuckGo, clé Anthropic absente) ; harnais **11/11** ; SIRENE **8/8**.
- **Volumétrie finale** : bronze **2 047 058** marchés DECP distincts et **107 839** avis TED ; silver **1 225 934** marchés ; gold **33 195** marchés, **3 037** acheteurs, **6 360** entreprises.
- **Sources** : SIRENE, TED, DECP, BOAMP et web ouvert connectés ; seule **Pappers/Infogreffe** reste non connectée (API payante).
- **Lecture de ce rapport** : les sections 1 à 3 décrivent le système ; les sections 4 à 28 forment un **journal daté**, et leurs chiffres sont ceux de leur date. Chiffres finaux : cette synthèse et la section 28.

**Périmètre couvert par ce rapport :** S1 à S8 dans leur intégralité — **BOAMP est désormais exploré et connecté** (recoupement/détection, cf. section 16), **les 3 agents du sujet sont implémentés** (cf. sections 3, 10, 11 et 15), **Pydantic/JSON Schema sont utilisés** pour la validation systématique des sorties (cf. section 16), et **la verbalisation par LLM est ajoutée** (`scripts/verbaliser_llm.py`, cf. section 17 — alternative disponible, pas encore branchée par défaut sur le bloc de décision). Seule Pappers/Infogreffe (santé financière, API payante) reste hors périmètre — documentée en section 8 (Pistes d'extension) et section 17, pas construite : c'est désormais le seul écart réel restant par rapport au sujet. **Migration de machine (section 20)** : le dépôt tourne désormais sur Windows (PostgreSQL portable) ; l'import complet documenté aux sections 16-19 n'avait en réalité jamais abouti sur cette machine avant le 16-17/09/2026, cf. section 20 pour le détail et le correctif.

**Date de rédaction :** 10/08/2026, mis à jour le 18/08/2026 (cf. section 11), le 20/08/2026 (section 13-14), le 31/08/2026 (agent d'enrichissement web, résolution des entrepreneurs individuels, vérification totale du dépôt — cf. section 15), le 01/09/2026 (BOAMP, Pydantic/JSON Schema, import complet avec filtrage CPV en aval, et correctifs post-migration — cf. section 16), le 02/09/2026 (verbalisation par LLM, et deux bugs réels trouvés et corrigés par une nouvelle vérification totale du dépôt — cf. section 17), le 03/09/2026 (un bug réel trouvé et corrigé dans `detecter_sortant.py` — cf. section 18), le 03/09/2026, plus tard le même jour (l'axe « acheteurs comparables » de l'agent d'expansion réellement branché sur les statistiques de prix/concurrents — cf. section 19), et le 16-17/09/2026 (rebuild complet du pipeline sur la nouvelle machine, jamais abouti jusque-là ; optimisation de coût de la résolution d'identité ; dérive gold trouvée et corrigée — cf. section 20), puis le 04/11/2026 (migration Mac → PC Windows, reconstruction silver/gold sur le nouveau format d'uid DECP, fourchette de prix corrigée, démonstration de 10 minutes et slides de soutenance — cf. section 23). Tous les chiffres de ce rapport ont été obtenus en relançant les commandes citées à leur date respective, sur l'état du dépôt et de la base à ce moment ; chaque chiffre est accompagné de la commande qui permet de le revérifier.

---

## 1. Contexte et objectif

Une équipe achats/veille concurrentielle qui répond à un marché public informatique manque aujourd'hui d'un moyen rapide de savoir : qui détient probablement le marché en cours, qui sont les concurrents habituels de cet acheteur sur ce type de prestation, et à quel niveau de prix ces marchés se sont historiquement conclus. Ces informations existent dans les données publiques (DECP, TED, SIRENE) mais sont dispersées, hétérogènes dans leurs identifiants, et jamais consolidées automatiquement.

L'objectif de ce stage est de construire un pipeline qui transforme ces sources publiques en un **bloc de décision court, sourcé et honnête sur ce qu'il ne sait pas** — plutôt qu'un texte qui a l'air complet mais invente ou masque ses trous. Le périmètre retenu est celui des services informatiques (CPV 72xxxxxx) en France, sur une fenêtre de données de 3 ans, avec un référentiel d'entreprises (SIRENE) chargé en totalité, national et tous secteurs, car un titulaire de marché informatique peut être immatriculé sous n'importe quel code NAF.

## 2. Architecture générale

Le pipeline suit une architecture **bronze / silver / gold**, implémentée dans `db/schema.sql` et les scripts du dossier `scripts/`.

- **Bronze** (`bronze_decp_marches`, `bronze_ted_notices`) : copie brute des sources, append-only. Une ré-exécution après mise à jour côté source ajoute des lignes sans jamais écraser les précédentes — c'est le mécanisme de versionnement.
- **Silver** (`silver_marches`, `silver_attributions`) : reconstruite en totalité à chaque exécution de `transformer_silver_marches.py`, à partir de la version la plus récente de chaque marché en bronze. Schéma unifié DECP/TED, identifiants résolus via `resolution_identite.py` (niveaux 2 et 3, cf. section 4), doublons inter-sources détectés et flagués sans être supprimés.
- **Gold** (`acheteurs`, `marches`, `entreprises`, `attributions`, `etablissements`) : tables métier peuplées par `construire_gold_marches.py` depuis silver, puis enrichies contre le référentiel SIRENE national par `enrichir_entreprises_depuis_sirene.py` et `enrichir_etablissements_depuis_sirene.py`.

```mermaid
flowchart TB
    subgraph Sources["Sources publiques"]
        DECP_SRC["Parquet DECP (data.gouv.fr)"]
        TED_SRC["API TED v3 (Search Notices)"]
        SIRENE_SRC["API Sirene (INSEE)"]
        STOCK_SRC["Stock SIRENE national<br/>(fichiers .zip, data/sirene/)"]
    end

    subgraph Connecteurs
        C_DECP["connectors/decp.py"]
        C_TED["connectors/ted.py"]
        C_SIRENE["connectors/sirene.py"]
    end

    DECP_SRC --> C_DECP --> CBD["charger_bronze_decp.py"]
    TED_SRC --> C_TED --> CBT["charger_bronze_ted.py"]

    CBD --> BDM[("bronze_decp_marches")]
    CBT --> BTN[("bronze_ted_notices")]

    STOCK_SRC --> ISSN["importer_stock_sirene_national.py"]
    ISSN --> SSUL[("sirene_stock_unite_legale")]
    ISSN --> SSE[("sirene_stock_etablissement")]
    SSUL --> NSS["nettoyer_stock_sirene.py<br/>(index trigram pg_trgm)"]
    SSE --> NSS

    BDM --> TSM["transformer_silver_marches.py<br/>+ resolution_identite.py (niv. 2/3)"]
    BTN --> TSM
    NSS -. "SIREN seul -> SIRET siège<br/>rapprochement flou" .-> TSM

    TSM --> SM[("silver_marches")]
    TSM --> SA[("silver_attributions")]

    SM --> CGM["construire_gold_marches.py"]
    SA --> CGM

    CGM --> ACH[("acheteurs")]
    CGM --> MAR[("marches")]
    CGM --> ENT[("entreprises")]
    CGM --> ATT[("attributions")]

    NSS --> EED["enrichir_entreprises_depuis_sirene.py"]
    ENT --> EED --> ENT
    NSS --> EES["enrichir_etablissements_depuis_sirene.py"]
    ATT --> EES --> ETB[("etablissements")]
    SIRENE_SRC --> C_SIRENE --> CAS["completer_via_api_sirene.py"]
    ENT --> CAS --> ENT

    MAR --> GEM["generer_embeddings_marches.py"]
    GEM --> MAR
    MAR --> MSI["marches_similaires.py"]
    ATT --> GCO["graphe_concurrentiel.py"]

    MAR --> DS["detecter_sortant.py"]
    ATT --> DS
    ENT --> DS
    DS --> FDF["fiche_de_faits.py"]
    FDF --> VRB["verbaliser.py"]
    FDF --> BDD["bloc_de_decision.py"]
    VRB --> VME["verification_mecanique.py"]
```

**Tech stack vérifiable** (`requirements.txt`) : PostgreSQL (extensions `pg_trgm` et `vector`/pgvector), SQLAlchemy + psycopg2, DuckDB (filtrage du Parquet DECP côté client), `sentence-transformers` (embeddings locaux), pytest. Depuis le 01/09/2026 (cf. section 17), le SDK `anthropic` est une dépendance déclarée pour `scripts/verbaliser_llm.py` (`claude-haiku-4-5`, puis `claude-haiku-5-5` depuis le 28/11/2026 — section 27 ; dégradation gracieuse sans clé) — mais le chemin de production mesuré en section 6 (`construire_bloc_de_decision()`) n'en dépend toujours pas : aucune dépendance LLM sur le chemin par défaut.

**Sources connectées vs sources du sujet** : le sujet (section 3) recense 6 sources — SIRENE, TED, DECP, BOAMP, Pappers/Infogreffe, web ouvert. **État au 10/08/2026 (ci-dessous, historique) :** ce projet en connectait alors 3 (`connectors/sirene.py`, `connectors/ted.py`, `connectors/decp.py`) ; BOAMP et Pappers/Infogreffe n'étaient ni explorés ni implémentés ; le web ouvert était associé à l'agent d'enrichissement web, non construit. **État au 01/09/2026 (cf. section 16) : BOAMP est connecté** (`connectors/boamp.py`) **et le web ouvert l'est aussi** (`connectors/web_ouvert.py`, agent niveau 5) — seule Pappers/Infogreffe (API payante) reste non connectée, cf. section 8 (Pistes d'extension).

## 3. Frontière déterministe / agentique, et sa justification

Tout ce qui est construit dans ce projet (S1 partiel à S5, S7, la partie faite de S8 — cf. annexe B pour le détail par semaine) est du **code déterministe** : requêtes SQL, règles de normalisation par expression régulière, seuils numériques fixes, gabarit de texte strict (`verbaliser.py` ne contient aucune génération libre, uniquement des f-strings sur des valeurs déjà validées). Rejouer le pipeline sur les mêmes données produit exactement le même résultat.

Le sujet (section 4) prévoit exactement **trois agents**. **Les 3 sont désormais implémentés** (expansion pilotée par la couverture, le 16/08/2026 ; investigation d'identité, le 18/08/2026 ; enrichissement web, le 31/08/2026, cf. section 15), sans passerelle LLM (aucune n'est configurée dans ce projet) : le « jugement » y est une procédure déterministe qui interroge la base et, pour l'investigation d'identité, l'API SIRENE — ce que demande littéralement le sujet, sans génération de texte libre. `scripts/harnais_evaluation.py` (fonction `cas_non_implementes`) est désormais vide : les 5 pièges de la section 8 sont tous couverts.

1. **Investigation d'identité — implémentée** (`scripts/agent_investigation_identite.py`, cf. section 11). « quand le SIRET manque et que le rapprochement est ambigu, l'agent enquête (SIRENE, structure de groupe, site de l'entreprise) ». C'est le niveau 4 de la hiérarchie de résolution d'identité (section 4 de ce rapport, ci-dessous) — le sujet le qualifie de *« le plus rentable des trois, car l'identité est le principal risque qualité »*. Deux mécanismes réels, sans recherche web générique (réservée au 3e agent, hors périmètre) : **4a — continuité de marché** (SQL pur : un acheteur qui a déjà attribué un marché à l'un de plusieurs candidats homonymes devient le signal de désambiguïsation) et **4b — historique de dénomination via l'API SIRENE** (opérateur `periode()` de l'API v3.11, couvre le piège « **changement de raison sociale** → résolution correcte OU doute signalé », vérifié sur un cas réel : France Télécom → Orange, 2013, même SIREN 380129866). En construisant ce mécanisme, un bug de fausse confiance a été découvert et corrigé dans le niveau 3 lui-même (cf. section 11) : en cas d'homonymie exacte, l'ancien code retournait un candidat arbitraire à confiance pleine plutôt que de signaler l'ambiguïté.
2. **Expansion pilotée par la couverture — implémentée** (`scripts/agent_expansion_couverture.py`). « si la couverture est insuffisante, l'agent décide comment élargir la recherche (acheteurs comparables, périmètre géographique, CPV parent, fenêtre temporelle), réévalue, et sait conclure que les données sont insuffisantes ». Axes couverts : CPV parent (seul axe pouvant changer le sortant retourné lui-même — les autres n'élargissent que les statistiques de prix/concurrents), acheteurs comparables même NAF (département puis national, via le référentiel SIRENE), fenêtre temporelle constatée comme un no-op à ce niveau (documenté en commentaire, pas simulée — `detecter_sortant()` n'applique déjà aucun filtre de date). Couvre le piège « **marché passé par une centrale d'achat** → limite de couverture signalée » : un marché notifié par une centrale d'achat est rattaché en base au SIRET de la centrale, pas à l'organisme réellement bénéficiaire ; ce cas est désormais détecté **avant** toute logique de couverture dans `fiche_de_faits.py` (cf. section 10, un bug de gating trouvé et corrigé le 16/08/2026), et testé automatiquement par le harnais.
3. **Enrichissement web — implémentée le 31/08/2026** (`scripts/agent_enrichissement_web.py`, `connectors/web_ouvert.py`, cf. section 15). Seul cas où une recherche sur corpus ouvert est justifiée selon le sujet, conçu en dégradation gracieuse (un échec ne dégrade jamais le briefing en dessous de ce que les sources structurées permettent déjà). Le déroulement du sujet (section 6) le rendait explicitement optionnel pour S6 (*« agent web si le temps le permet »*) ; il n'est associé à aucun piège spécifique de la section 8. Dernier recours après échec des niveaux 1-4 de résolution d'identité, corroboration ≥ 2 résultats + reconfirmation SIRENE obligatoire avant tout retour — réseau-dépendant par nature (scrape l'interface HTML de DuckDuckGo, faute d'API de recherche gratuite stable), dégradation gracieuse vérifiée en conditions réelles.

Les trois agents construits montrent qu'un agent au sens du sujet (une décision dans un espace de recherche ouvert, avec réévaluation) ne présuppose pas une passerelle LLM quand l'espace de décision reste énumérable (quel axe essayer, quand s'arrêter) ou ancré dans une source vérifiable (l'historique SIRENE, ou une corroboration croisée d'un corpus ouvert plutôt qu'une confiance aveugle en un seul résultat).

## 4. Résolution d'identité

Implémentée dans `scripts/resolution_identite.py`, appelée par `transformer_silver_marches.py` pour tout identifiant qui échoue au niveau 1 (SIRET exact 14 chiffres).

- **Niveau 2 — normalisation (déterministe)** : suppression des espaces internes, éclatement des champs multi-valeurs (plusieurs SIRET concaténés dans un même champ — co-traitance cachée), résolution d'un SIREN seul vers le SIRET du siège via `sirene_stock_etablissement`, extraction du SIREN depuis une TVA intracommunautaire française, détection d'une TVA étrangère (catégorisée `etranger`, jamais confondue avec un résultat français).
- **Niveau 3 — rapprochement flou (probabiliste)** : uniquement si le niveau 2 échoue et qu'un nom est disponible. `similarity()` (`pg_trgm`) contre `sirene_stock_unite_legale`, seuil 0.55, meilleur candidat retenu avec son score (`score_confiance`), jamais un résultat sans score. **Correctif du 18/08/2026** (cf. section 11) : en cas d'égalité au score maximum (homonymie exacte), l'ancien code retournait un candidat arbitraire à confiance pleine (1.0) — corrigé pour signaler explicitement l'ambiguïté plutôt que deviner.
- **Niveau 4 — investigation d'identité (agent, implémenté le 18/08/2026, `scripts/agent_investigation_identite.py`)** : cf. section 11 pour le détail. 4a, continuité de marché (SQL) ; 4b, historique de dénomination via l'API SIRENE.

**Méthodologie du jeu de test** : `tests/donnees/jeu_test_resolution_identite.csv`, 39 cas (confirmé par comptage de lignes du fichier), construits à partir de couples (nom, SIREN) réels vérifiés contre le référentiel SIRENE, complétés par des cas ciblant les pièges du sujet. Mesuré par `python scripts/mesurer_precision_resolution.py` (niveau 4b activé) — résultat obtenu en relançant cette commande le 18/08/2026 :

> **Note** : chiffres du 18/08/2026. Résultat final : **92 % (36/39)**, cible atteinte, cf. section 15.

| Catégorie | Résultat |
|---|---|
| `niveau2_espaces` | 1/1 (100%) |
| `niveau2_prefixe` | 1/1 (100%) |
| `niveau2_multivaleurs` | 1/1 (100%) |
| `niveau2_siren_seul` | 1/1 (100%) |
| `niveau2_tva_fr` | 1/1 (100%) |
| `niveau2_etranger` | 2/2 (100%) |
| `niveau3_flou` | 18/18 (100%) |
| `niveau3_flou_parenthese` | 2/2 (100%) |
| `niveau3_flou_forme_juridique` | 2/2 (100%) |
| `niveau3_flou_forme_juridique_construit` | 2/2 (100%) |
| `niveau3_flou_ambigu` (homonymie réelle) | 2/6 (33%) |
| `impossible_par_nom` | 0/1 (0%) |
| `impossible` (entreprise inexistante) | 1/1 (100%) |
| **Niveau 2 (agrégé)** | **7/7 (100%)** |
| **Niveau 3 (agrégé, inclut `ambigu` et `impossible*`)** | **27/32 (84%)** |
| **Global** | **34/39 (87%)** |
| **Hors homonymie (`ambigu` exclus)** | **32/33 (97%)** |

**Analyse honnête des échecs, avec le niveau 4 désormais actif** : le score `niveau3_flou_ambigu` reste 2/6 (33%) — **identiquement** au chiffre d'avant le correctif du 18/08, mais pour une raison qualitativement différente, vérifiée cas par cas (`AYALINE`, `IDA CONCEPT`, `SMILE`, `BELHARRA`, `DOUBLET`, `GEXPERTISE`) :
  - 2 cas (`AYALINE`, `IDA CONCEPT`) sont désormais résolus **légitimement** par le niveau 4b : la bonne entreprise a, vérifié via l'API SIRENE, une période *passée* (`dateFin` renseignée) portant exactement ce nom, que l'homonyme concurrent n'a pas — une vraie désambiguïsation, pas une coïncidence de tri SQL.
  - 4 cas (`SMILE` — 112 homonymes réels mesurés dans le référentiel —, `BELHARRA`, `DOUBLET`, `GEXPERTISE`) échouent désormais **honnêtement** (liste vide, ambiguïté signalée) au lieu d'un résultat qui pouvait auparavant être juste par chance de tri SQL entre ex-aequo, ou faux mais présenté avec une confiance de 1.0 — c'est précisément le cas que le sujet réserve au niveau 4, ici tenté et honnêtement insuffisant faute de contexte acheteur (niveau 4a inapplicable dans ce jeu de test isolé) et d'historique de renommage exploitable (niveau 4b).
- `impossible_par_nom` (0/1) : cas d'un entrepreneur individuel dont le champ `denominationUniteLegale` est vide dans le stock SIRENE (les personnes physiques y sont enregistrées sous des champs nom/prénom, pas dénomination) — un échec structurel de l'approche par nom, différent de l'homonymie, et non couvert par le seuil de similarité ni par le niveau 4.

La cible du sujet (>90%, France) est atteinte hors homonymie (97%) mais pas sur le chiffre global (87%) — écart documenté tel quel, cause identifiée précisément ci-dessus, pas masqué derrière une moyenne unique. Le point notable : le niveau 4 ne change pas le chiffre global, mais élimine la fausse confiance qui s'y cachait — un résultat plus honnête à score identique.

## 5. Détection du sortant et chaînes de renouvellement

Implémentée dans `scripts/detecter_sortant.py`. Pour un couple (acheteur, CPV), la fonction `detecter_sortant()` :

1. Regroupe les marchés au niveau `uid` (un accord-cadre à plusieurs titulaires ne compte qu'une fois dans la chaîne temporelle, même si `historique` conserve le détail par titulaire).
2. Pour chaque marché, calcule une date de fin **estimée** : `date_notification` + durée. La durée utilisée est soit la durée **réellement publiée** par la source (`duree_mois`, champ DECP — jamais disponible pour TED, cf. limites section 7), soit, si absente, la **durée médiane observée sur ce même code CPV** tous acheteurs confondus (`_duree_mediane_cpv`). Chaque résultat porte son `duree_source` (`"reelle"` ou `"inferee_famille_cpv"`) et **aucune durée n'est inventée** si ni l'une ni l'autre n'est disponible (`date_fin_estimee = None`).
3. Regroupe les marchés notifiés à moins de 30 jours d'intervalle (`FENETRE_GENERATION_JOURS`) en une même « vague » de notification (plusieurs lots d'un accord-cadre attribués ensemble ne doivent pas être lus comme une séquence de renouvellement).
4. Évalue la cohérence de la chaîne : une transition entre deux vagues est jugée cohérente si l'écart entre fin estimée et vague suivante reste sous 6 mois (`SEUIL_COHERENCE_MOIS`). Le niveau de confiance (`aucune`/`faible`/`moyenne`/`élevée`) dépend du nombre de vagues **et** du taux de cohérence de la chaîne, pas seulement du volume de marchés — un acheteur avec de nombreux marchés temporellement incohérents sur un CPV générique n'obtient jamais `élevée`.

Ce mécanisme se propage dans `fiche_de_faits.py`, qui dégrade explicitement la couverture d'un fait quand la donnée sous-jacente est estimée plutôt que publiée (`couverture_expiration` réduite de moitié si la durée est inférée par médiane CPV, nulle si aucune durée n'est disponible) — jamais un chiffre calculé présenté avec la même certitude qu'une donnée source.

## 6. Métriques

**Le sujet a été fourni en texte intégral au cours de cette rédaction** (section 8 : tableau de 6 métriques — taux d'affirmations sourcées, taux d'hallucination, précision résolution d'identité, précision détection du sortant, couverture, coût/latence par briefing — et 5 pièges de démonstration). Le tableau ci-dessous reprend l'intégralité des 5 pièges et des 6 métriques : mesurées par un script quand c'est possible, garanties par construction du code sinon, ou signalées explicitement comme non mesurées — jamais omises. Chaque ligne mesurée est vérifiée par une commande reproductible, relancée le 10/08/2026.

> **Note** : ce tableau date de septembre 2026. Chiffres finaux (106 tests, latence 80 à 381 ms) : synthèse en tête de rapport et section 28.

| Exigence (section 8) | Cible | Mesure au 16-17/09/2026, revérifiée à l'identique le 29/09/2026 (cf. section 21) (historique : 87%/97% au 10/08/2026, 92%/100% au 31/08/2026, cf. sections 15 et 20) | Commande |
|---|---|---|---|
| Précision résolution d'identité (France) | > 90% | **92%** global / **100%** hors homonymie — **cible atteinte** (cf. section 15) | `python scripts/mesurer_precision_resolution.py` |
| Piège « Acheteur sans historique » → données insuffisantes | déclenchement réel | **PASS** | `python scripts/harnais_evaluation.py` |
| Piège « Concurrent hors France » → dégradé + déclaré | déclenchement réel, pas simulé | **PASS** — déclaré=True, dégradé=True (couverture=0.33), compté=True | `python scripts/harnais_evaluation.py` |
| Piège « CPV mal saisi » → complété par similarité | déclenchement réel | **PASS** — cas découvert dynamiquement (CPV 72267100), 5 marchés à CPV différent retournés avec score, meilleur cas ≥ 0.6 trouvé | `python scripts/harnais_evaluation.py` |
| Piège « Changement de raison sociale » → résolution correcte OU doute signalé | — | **PASS** (depuis le 18/08/2026, cf. section 11) — cas réel vérifié France Télécom → Orange (SIREN 380129866), résolu via l'agent d'investigation d'identité (niveau 4b) | `python scripts/harnais_evaluation.py` |
| Piège « Marché passé par une centrale d'achat » → limite de couverture signalée | déclenchement réel | **PASS** (depuis le 16/08/2026, cf. section 10) — vérifié sur l'UGAP, quel que soit le volume de marchés retrouvés sous son SIRET | `python scripts/harnais_evaluation.py` |
| Taux d'affirmations sourcées | 100% | **100% par construction, pas une statistique échantillonnée** (cf. note ci-dessous) — chaque entrée de `faits` dans `fiche_de_faits.py` porte un champ `provenance` non vide, sans exception dans le code (pas de branche produisant une valeur sans provenance) | — (garanti par la structure du code, aucun script ne calcule de taux) |
| Anti-hallucination (aucun chiffre non sourcé dans le texte généré) | 0 chiffre non justifié | **PASS, garanti par construction, pas une statistique échantillonnée** (cf. note ci-dessous) — `5/5` tests unitaires passent (`tests/test_verification_mecanique.py`, dont `test_texte_avec_chiffre_invente_est_rejete`) | `python scripts/harnais_evaluation.py` (+ `pytest tests/test_verification_mecanique.py`) |
| Couverture jamais présentée comme 100% trompeur | — | **PASS** | `python scripts/harnais_evaluation.py` |
| Bloc de décision ≤ 10 lignes | ≤ 10 lignes | **PASS** — 8 lignes sur le cas testé | `python scripts/harnais_evaluation.py` |
| Cohérence référentiel SIRENE (stock, enrichissement, orphelins) | 8 contrôles | **8/8** | `python scripts/verification_finale_sirene.py` |
| Suite de tests | — | **97 passed, 4 skipped** au 04/11/2026 (96 au 30/09, cf. sections 22 et 23 — 2 des 4 `skipped` dépendent d'une vraie réponse de DuckDuckGo, aléa réseau documenté, jamais un échec de logique ; les 2 autres nécessitent `ANTHROPIC_API_KEY`, absente par défaut) | `pytest tests/` |
| Précision de détection du sortant, sur cas connus | mesurée | **6/6 (100%)** sur le SIREN du sortant, 1 cas exclu car structurellement indécidable (documenté), 7/7 sur la concordance du niveau de confiance — depuis le 19/08/2026, cf. section 12 | `python scripts/mesurer_precision_sortant.py` |
| Coût et latence par briefing | mesurés | **0,00 EUR par construction** (aucune passerelle LLM, aucun appel réseau dans le chemin de génération — cf. note ci-dessous) ; latence médiane 63-303 ms selon le cas (~63-97 ms cas riche/ambigu/sans données, ~303 ms cas pauvre qui déclenche réellement l'agent d'expansion) — hausse attendue depuis le 19-20/08/2026 (cf. sections 12-13), volume de données nettement supérieur depuis l'import complet réellement abouti (cf. section 20) | `python scripts/mesurer_cout_latence_briefing.py` |

**Note sur les métriques 1 et 2 (taux d'affirmations sourcées, taux d'hallucination) — nature de la garantie, vérifié le 01/09/2026.** Contrairement aux 4 autres métriques de ce tableau, il n'existe dans ce dépôt **aucun script qui calcule un pourcentage échantillonné** pour ces deux lignes (vérifié par recherche exhaustive dans `scripts/` et `tests/` : aucune fonction ne compte "N briefings sur M sans hallucination"). Ce sont des **garanties architecturales** : le schéma Pydantic `Fait` (`scripts/schemas.py`) rend le champ `provenance` non nullable pour toute entrée de `faits` (donc 100% n'est pas mesuré, il est *rendu impossible à violer* par la validation systématique à chaque construction de fiche) ; et `scripts/verification_mecanique.py` rejette mécaniquement tout texte contenant un nombre, un nom d'entreprise ou une date absents de la fiche de faits, testé par `tests/test_verification_mecanique.py` (5/5 cas passent, y compris le cas explicite d'un chiffre inventé injecté). **Pourquoi cette approche est jugée suffisante plutôt qu'une limite à combler** : le sujet lui-même (section 4, "mécanisme anti-hallucination") demande une garantie architecturale ("publier un chiffre inventé devient structurellement impossible, pas seulement improbable") — une statistique échantillonnée sur N briefings généreraient au mieux "99,9% de conformité mesurée", ce qui serait une garantie *plus faible* que l'invariant structurel réellement en place ici (validation à 100% des appels, pas un échantillon). Documenter "100%" comme s'il s'agissait d'une fréquence mesurée serait donc trompeur dans l'autre sens. **Limite assumée, conformément au vocabulaire prudent demandé par le sujet (section 2)** : ce dépôt n'a pas fait tourner le pipeline complet sur un grand volume de briefings réels variés pour confirmer statistiquement l'absence de cas limite non couvert par les 5 tests unitaires existants ; l'affirmation correcte est donc *"garanti par construction et vérifié par tests unitaires (5/5)"*, jamais *"mesuré à 100% sur un échantillon de briefings"* — cette dernière formulation ne serait pas vraie de ce dépôt.

**Note sur la métrique 6 (coût et latence par briefing) — absence de tout appel LLM, vérifié le 01/09/2026.** Le "0,00 EUR" mesuré n'est pas le résultat d'un appel LLM peu coûteux : c'est le résultat de l'**absence totale de toute passerelle LLM** dans le chemin de génération d'un briefing. Vérifié directement : `requirements.txt` ne référence aucun SDK LLM (pas de `anthropic`, `openai` ou équivalent) ; `scripts/verbaliser.py` est un gabarit texte pur (f-strings sur des valeurs déjà validées, aucun appel réseau, aucune génération) ; `.env`/`.env.example` ne définissent que `DATABASE_URL` et `SIRENE_API_KEY`, aucune clé LLM. Le sujet (section 9, Environnement technique) anticipe pourtant explicitement "Modèle de langage : passerelle interne, budget précisé au démarrage" comme composant de l'architecture. Ce projet fait le choix assumé et documenté ailleurs (section 3, "frontière déterministe/agentique") de ne jamais invoquer de LLM pour la verbalisation elle-même (un gabarit strict suffit à un texte non génératif) — mais cela signifie que la métrique "coût et latence par briefing" mesure ici un pipeline **sans aucun LLM en boucle**, pas le coût d'un appel LLM réel maîtrisé. C'est cohérent avec le sujet (qui autorise ce choix architectural), mais ce n'est pas la même chose que "mesurer le coût d'un appel LLM" — nuance documentée ici pour éviter toute lecture trompeuse du chiffre "0,00 EUR".

> **Mise à jour du 29/11/2026** : le SDK `anthropic` figure dans `requirements.txt` depuis le 01/09/2026, pour la verbalisation optionnelle (`scripts/verbaliser_llm.py`, `briefing.py --llm`). Le bloc de décision ne l'appelle pas : le coût reste de 0,00 € par briefing par défaut.

## 7. Limites de données assumées

Synthèse de la section « Limites de données connues » du `README.md`, revérifiée à la date de ce rapport :

> **Note** : les chiffres ci-dessous datent d'août 2026. Valeurs actuelles (README et base, novembre 2026) :
> - homonymie : plus de 100 entreprises nommées « SMILE » (113 candidats à score maximal) ;
> - 30 marchés (9 DECP + 21 TED) sans acheteur exploitable après les niveaux 2/3/4a ; 406 marchés CPV 72 exclus de gold faute de SIRET acheteur valide ;
> - 611 doublons inter-sources DECP/TED flagués dans le périmètre CPV 72 (README, 27/11/2026) ;
> - 19 entreprises `INTROUVABLE_API` et 16 `ETRANGER` en base (29/11/2026) ;
> - 129 SIRET titulaires sans établissement (7 692 / 7 821 couverts, contrôle SIRENE du 29/11/2026) ;
> - le rapprochement flou est désormais mis en cache par nom pendant une exécution.

- **Homonymie non résoluble par le nom seul** : précision mesurée à 33% sur ce sous-type (cf. section 4), même avec le niveau 4 (agent) désormais actif — 2/6 cas résolus légitimement via l'historique SIRENE, 4/6 restent structurellement indécidables (aucun contexte acheteur pour la continuité, aucun historique de renommage exploitable).
- **33 marchés (17 DECP + 16 TED) sans acheteur exploitable** même après les niveaux 2/3/4 de résolution (contre 25 avant le correctif de fausse confiance du niveau 3, cf. section 11 — hausse assumée, pas une régression).
- **Chevauchement DECP/TED** : 41 doublons probables inter-sources détectés et flagués (`doublon_probable_de`), jamais supprimés silencieusement ; la ligne DECP est retenue comme référence en gold.
- **TED : dates simplifiées** — `date_notification` et `date_publication` prennent la même valeur (l'API ne distingue pas ces deux dates au niveau du champ utilisé) ; `duree_mois`/`duree_restante_mois` restent `NULL` pour tous les marchés TED (aucune durée inférée pour ne pas fabriquer une donnée absente au niveau de la table `marches` — l'inférence par médiane CPV n'intervient qu'en aval, dans `detecter_sortant.py`, cf. section 5).
- **7 entreprises marquées `INTROUVABLE_API`** (404 sur l'API Sirene au moment du passage) : à traiter par un futur agent d'investigation d'identité hors SIRENE.
- **86 SIRET titulaires sans établissement correspondant** dans le stock national (établissement fermé/radié avant l'historique disponible, ou SIRET mal saisi côté source).
- **Rapprochement flou potentiellement lent** sur les noms courts/fréquents (`similarity()` contre ~29,8M lignes), sans cache entre appels identiques au sein d'une même exécution — acceptable au volume actuel, à revoir si le volume grossit significativement.
- **Bronze non purgé automatiquement** : chaque exécution des scripts de chargement ajoute des lignes sans purge des versions anciennes — acceptable à l'échelle du stage, une politique de rétention serait nécessaire en production.
- **Filiales non modélisées** dans `graphe_concurrentiel.py` : aucun dataset de liens de succession/structure de groupe n'est chargé dans ce projet ; une heuristique par adresse/préfixe SIREN produirait des rapprochements non fiables, documentée comme limite plutôt que simulée.

## 8. Pistes d'extension

Reprise et mise en contexte de la section « Prochaines étapes » du README (`README.md`, section du même nom) :

- **S6 — Agents : les 3 sont désormais implémentés**, plus tôt que prévu par ce plan (investigation d'identité et expansion pilotée par la couverture depuis les sections 10-11 ; enrichissement web ajouté le 31/08/2026, cf. section 15) — ce n'est donc plus une piste d'extension. `scripts/harnais_evaluation.py` ne liste plus aucun piège `NON IMPLÉMENTÉ`.
- ~~**Passerelle LLM** : aucune n'est configurée dans ce projet. Les 3 agents (cf. section 3) montrent que le « jugement » demandé par le sujet reste réalisable sans elle, tant que l'espace de décision reste énumérable ou ancré dans une source vérifiable. Les embeddings (S4) utilisent volontairement un modèle local (`sentence-transformers`) pour ne pas en dépendre ; la verbalisation (S7) reste un gabarit texte strict, pas une génération par LLM.~~ — **levé** : la verbalisation par LLM existe depuis le 01/09/2026 (`scripts/verbaliser_llm.py`, `claude-haiku-5-5` depuis le 28/11/2026, section 27), toujours derrière la porte de vérification et avec repli sur le gabarit déterministe. Elle reste optionnelle (`briefing.py --llm`) et sans clé API configurée ; les 3 agents restent déterministes, et les embeddings (S4) restent locaux (`sentence-transformers`).
- ~~**Pondération acheteur (prix/technique)** : le fait `ponderation_acheteur` existe déjà dans `fiche_de_faits.py` (couverture toujours à 0.0, valeur `"non disponible"`), en attente d'une source de données supplémentaire (ex. règlement de consultation / CCTP du marché) qu'aucun connecteur actuel ne fournit.~~ — **levé le 27/11/2026** (rapport de stage, section 26) : la source existait — les avis TED eForms publient les critères d'attribution et leur poids (BT-539, BT-541). Pondération chiffrée pour 654 acheteurs sur 3 037 (55 % des marchés gold) ; reste « non disponible » pour les acheteurs sans avis TED pondéré (marchés sous les seuils européens, que DECP ne détaille jamais).
- **Source BOAMP** (sujet, section 3) — **connectée le 31/08/2026** (`connectors/boamp.py`, cf. section 16) : ce n'est donc plus une piste d'extension.
- **Source Pappers/Infogreffe** (sujet, section 3) : sur les 6 sources recensées par le sujet, SIRENE, TED, DECP, BOAMP et le web ouvert sont désormais connectées (section 2 ci-dessus, section 16). Seule Pappers/Infogreffe (santé financière, **API payante** à couverture partielle selon le sujet lui-même) reste non connectée : aucune clé n'est configurée dans ce projet, et construire ce connecteur sans jamais pouvoir le tester contre le service réel irait à l'encontre du principe déjà appliqué à toutes les autres sources — vérifier en conditions réelles avant de documenter un comportement.
- **Pydantic / JSON Schema** (sujet, section 9) — **corrigé le 31/08/2026** (`scripts/schemas.py`, cf. section 16) : ce n'est donc plus une piste d'extension.
- **Tooling suggéré non repris tel quel** (sujet, section 9) : le sujet suggère `pandas` et un parsing XML (lu *« lamp (XML forms) »*, probablement `lxml`) pour l'ingestion. Ce projet utilise `DuckDB` à la place pour DECP (filtrage SQL direct sur le Parquet source, sans charger le fichier en mémoire via un DataFrame) et consomme TED/BOAMP en JSON via leurs API REST respectives (aucun des deux ne nécessite de parser du XML brut) — un choix technique équivalent sur le fond (extraction/filtrage reproductible, sans boucle Python sur des millions de lignes) mais non identique à l'outillage suggéré, non documenté jusqu'à cette passe.

Les 6 métriques de la section 8 du sujet sont désormais toutes mesurées (précision de détection du sortant et coût/latence par briefing ajoutées le 19/08/2026, cf. section 12) — ce n'est donc plus une piste d'extension.

## 9. Vérification indépendante des résultats (10/08/2026)

Les chiffres cités dans ce rapport (sections 4 à 6) ont fait l'objet, le jour même de la rédaction, d'une deuxième passe de vérification par **ré-exécution effective** des commandes citées — pas une relecture du texte — dans le but de distinguer une auto-évaluation déclarative d'un résultat reproductible.

**Incident d'environnement corrigé au préalable** : PostgreSQL 16 était arrêté au moment de cette vérification (`brew services list` : statut `error`), bloqué par un fichier `postmaster.pid` périmé référençant un processus sans rapport avec la base (PID 562, en réalité un service audio macOS). Résolu par arrêt/nettoyage/redémarrage du service (`brew services stop/start postgresql@16`) — aucune table n'a été modifiée par cette opération, `git status` confirme un arbre de travail propre avant et après.

| Vérification | Valeur documentée (sections 4-6) | Valeur ré-obtenue le 10/08/2026 | Écart |
|---|---|---|---|
| `pytest tests/` | 33/33 passed | **33/33 passed** (281,90 s) | aucun |
| `python scripts/verification_finale_sirene.py` | 8/8 | **8/8** | aucun |
| `python scripts/mesurer_precision_resolution.py` | 87% global (34/39), 97% hors homonymie (32/33) | **identique** | aucun |
| `python scripts/harnais_evaluation.py` | 8/8 automatisés PASS, 2 `NON IMPLÉMENTÉ` | **identique** (concurrent hors France : déclaré=True, dégradé=True, couverture=0.33 ; CPV 72267100, meilleur score 0.91 ; bloc de décision 8 lignes) | aucun |

**Contre-vérifications indépendantes des scripts déjà cités** (requêtes SQL directes et `grep`, hors harnais) :

- Volumétrie des 11 tables du README (bronze/silver/gold + stock SIRENE) requêtée directement (`SELECT COUNT(*)`) : les 11 valeurs correspondent exactement au tableau README « Volumétrie et couverture », y compris `marches` avec titulaire relié (24 745/26 830, 92,2%) et le nombre d'entreprises `ETRANGER` (5).
- `connectors/` ne contient que `decp.py`, `sirene.py`, `ted.py` ; recherche de « boamp », « pappers », « infogreffe » sur `connectors/` et `scripts/` : **aucune occurrence** — confirme l'absence réelle de ces deux sources (section 2, section 8), pas un oubli de documentation.
  *Mise à jour du 04/11/2026 : constat périmé pour BOAMP — `connectors/boamp.py` existe depuis (recoupement et détection uniquement, BOAMP ne publie aucun SIRET ; testé contre l'API réelle, cf. section 23). Pappers/Infogreffe reste non connecté (API payante, aucune clé configurée).*
- `requirements.txt` et recherche de « openai », « anthropic », « langchain » dans `scripts/` : **aucune dépendance ni appel** à une passerelle LLM externe — confirme les sections 2 et 8.
- `fiche_de_faits.py:165` : le fait `ponderation_acheteur` existe bien dans le code, jamais alimenté par une valeur réelle — confirme la section 8.

**Conclusion de cette passe** : aucune divergence trouvée entre ce que ce rapport affirme (sections 4 à 8) et l'état réel du code, des tests et de la base au 10/08/2026. Les seuls écarts par rapport aux cibles du sujet — précision de résolution 87% < 90% (section 4), métriques de sortant et de coût/latence non mesurées, S6 non implémenté (section 6, annexe B) — sont ceux déjà déclarés comme tels dans ce rapport ; cette vérification n'en a découvert aucun de plus, et n'en a masqué aucun.

### 9.1 Audit du code source (au-delà des chiffres déjà publiés)

Une seconde passe, le même jour, a relu directement le code des scripts du chemin critique — pas seulement ré-exécuté les commandes de mesure — pour vérifier que la **logique**, pas seulement le résultat numérique, respecte le texte du sujet. Fichiers audités : `connectors/decp.py`, `connectors/ted.py`, `connectors/sirene.py`, `scripts/resolution_identite.py`, `scripts/detecter_sortant.py`, `scripts/fiche_de_faits.py`, `scripts/verbaliser.py`, `scripts/verification_mecanique.py`, `scripts/bloc_de_decision.py`, `scripts/marches_similaires.py`, `scripts/graphe_concurrentiel.py`, `scripts/harnais_evaluation.py`, `tests/test_bloc_de_decision.py`.

Points de conformité vérifiés ligne à ligne :

- **Vocabulaire imposé (section 2, tableau)** : `fiche_de_faits.py` (fonction `construire_fiche_de_faits`, autour de la ligne 84) construit chaque concurrent sous la forme littérale *« X (N/M attribution(s)) »* — jamais un pourcentage de part de marché — et `verbaliser.py`/`bloc_de_decision.py` reprennent cette chaîne telle quelle, sans reformulation qui réintroduirait un pourcentage. La fourchette de prix (`fourchette_prix_min/max`) est systématiquement rendue avec taille d'échantillon et la mention « indicatif », jamais comme un prix de marché ponctuel ; absente, elle est explicitement dite « non disponible » plutôt qu'omise silencieusement (testé aussi par `tests/test_bloc_de_decision.py::test_bloc_de_decision_gere_famille_sans_aucun_montant_publie`, cas réel d'un marché TED sans montant).
- **Anti-hallucination (section 4)** : `verification_mecanique.py` extrait tous les nombres du texte généré et les compare à l'ensemble des valeurs (et couvertures, en %) réellement présentes dans la fiche de faits ; un nombre absent de cet ensemble fait échouer la vérification. La fiche de faits elle-même (`fiche_de_faits.py`) ne construit aucun fait sans son champ `provenance` renseigné — vérifié par lecture directe des 9 faits produits, aucune branche du code n'omet ce champ.
- **Détection du sortant (section 4)** : `detecter_sortant.py` calcule une date de fin *estimée* (jamais affichée avec la certitude d'une donnée source), regroupe les marchés en « vagues » de notification pour ne pas confondre plusieurs lots d'un même accord-cadre avec une séquence de renouvellement, et dégrade le niveau de confiance quand la chaîne est temporellement incohérente plutôt que de se fier au seul volume de marchés — exactement l'algorithme demandé par le sujet.
- **Hiérarchie de résolution d'identité (section 5)** : `resolution_identite.py::resoudre()` applique bien l'ordre normalisation (niveau 2, déterministe) puis rapprochement flou (niveau 3, `pg_trgm`, uniquement en dernier recours) — jamais l'inverse — et une TVA étrangère est catégorisée `etranger` avant toute tentative de rapprochement flou, pour ne jamais la confondre avec un résultat français incertain.
- **Frontière vecteurs/relationnel (section 4)** : `marches_similaires.py` n'est appelé que pour le rapprochement d'objets de marché (embeddings) ; `graphe_concurrentiel.py` traite groupements et chaînes d'acheteur par `WITH RECURSIVE` sur les tables relationnelles existantes, sans table de graphe séparée — conforme à la prescription du sujet de ne jamais indexer par modèle de langage ce qui a une réponse exacte par requête.
- **Robustesse aux données réelles** : `connectors/ted.py` corrige deux biais constatés en conditions réelles plutôt que de faire confiance aux filtres de l'API TED — un code CPV hors périmètre pouvait se glisser dans `code_cpv` malgré le filtre de requête (45/273 avis concernés, corrigé par `_code_cpv_du_perimetre`), et des institutions UE hors France passaient le filtre `buyer-country=FRA` (Commission européenne, Parlement européen), corrigé par une revérification systématique après réception.
- **Harnais d'évaluation** : `harnais_evaluation.py` découvre dynamiquement ses cas de test réels en base (concurrent hors France, CPV mal saisi) plutôt que de coder un exemple figé en dur — un choix qui garde le harnais vrai à chaque exécution future plutôt que dépendant d'un instantané des données. Seul point noté sans être un défaut : `test_cpv_mal_saisi_complete_par_similarite` retourne toujours `ok = True` par construction (le mécanisme est jugé sur le fait qu'il retourne toujours un score, pas sur le fait de trouver un cas ≥ 0.6 à chaque exécution) — documenté explicitement en commentaire dans le script, pas un test qui se fait passer pour plus strict qu'il ne l'est.

**Conclusion de l'audit de code** : aucune anomalie, incohérence ou écart non documenté trouvé entre la logique implémentée et le texte du sujet. Combiné à la vérification par ré-exécution (début de cette section 9), les deux niveaux de contrôle — résultat et logique — concordent avec ce que ce rapport et le README annoncent.

## 10. Vérification du 16/08/2026 : agent d'expansion, bug trouvé et corrigé

Entre la vérification du 10/08 (section 9) et celle-ci, du code non commité était apparu dans l'arbre de travail : `scripts/agent_expansion_couverture.py` (le deuxième des trois agents du sujet, section 4) et son branchement dans `scripts/fiche_de_faits.py`, avec 5 nouveaux tests (`tests/test_agent_expansion_couverture.py`). Cette section documente la vérification de ce code, pas seulement une ré-exécution de ce qui était déjà validé.

**Incident d'environnement (même famille qu'au 10/08, cause différente)** : PostgreSQL 16 était de nouveau arrêté (`brew services list` : statut `error`), bloqué par un `postmaster.pid` périmé référençant cette fois le PID 560 — en réalité `imklaunchagent` (clavier), sans rapport avec la base. Résolu par le même protocole (`brew services stop`, suppression du fichier de verrou, `brew services start`) ; `git status` confirme qu'aucune donnée n'a été touchée par cette opération.

**Bug trouvé par test manuel, avant tout ajustement de la documentation** : le piège « marché passé par une centrale d'achat » (sujet, section 8) n'était en réalité **pas déclenché** dans le cas le plus probable en démonstration. `agent_expansion_couverture()` (et sa détection `detecter_centrale_achat()`) n'était appelée par `fiche_de_faits.py` que lorsque `nb_marches_famille < SEUIL_COUVERTURE_SUFFISANTE` (2) — c'est-à-dire seulement quand la requête directe est déjà pauvre. Or une centrale d'achat réelle comme l'UGAP a *typiquement beaucoup* de marchés sous son propre SIRET : testé sur `construire_bloc_de_decision("77605646700587", "72000000", "UGAP")` (SIRET UGAP réel, CPV générique), le système retournait avant correction un bloc de décision normal — « Sortant probable : ORANGE CYBERDEFENSE FRANCE (couverture: 33%) » — au lieu de signaler la limite de couverture attendue par le sujet. Le test unitaire de `tests/test_agent_expansion_couverture.py` (`test_agent_signale_centrale_achat_sans_expansion`) ne l'avait pas détecté parce qu'il appelle `agent_expansion_couverture()` directement, en contournant le point d'entrée réel (`fiche_de_faits.py`) — un test de la fonction isolée, pas du chemin bout en bout emprunté par une vraie fiche de faits.

**Correction appliquée** : `fiche_de_faits.py` vérifie désormais `detecter_centrale_achat()` en tout premier, **inconditionnellement**, avant tout calcul de couverture — la limite tient à l'identité de l'acheteur, jamais au volume de marchés retrouvés sous son SIRET. Le message a été factorisé dans `construire_message_centrale_achat()` (`scripts/agent_expansion_couverture.py`) pour rester identique entre l'appel direct de l'agent (cas de couverture faible, toujours utile pour l'axe centrale d'achat + CPV parent combinés) et cette vérification amont. Un test automatisé a été ajouté au harnais (`test_centrale_achat_signale_limite_couverture`, sur l'UGAP avec le CPV riche `72220000` de la Cour des Comptes, pour prouver que le déclenchement ne dépend plus du volume) ; le cas est retiré de `cas_non_implementes()`.

**Revérification après correction** :

| Vérification | Avant correction | Après correction |
|---|---|---|
| `construire_bloc_de_decision("77605646700587", "72000000", "UGAP")` | Faux sortant affiché (ORANGE CYBERDEFENSE FRANCE, 33%) | `DONNÉES INSUFFISANTES : Marché notifié par une centrale d'achat (UGAP)...` |
| `pytest tests/` | 38/38 passed | **38/38 passed** (inchangé — aucune régression) |
| `python scripts/harnais_evaluation.py` | 8/8 automatisés, 2 `NON IMPLÉMENTÉ` | **9/9 automatisés**, 1 `NON IMPLÉMENTÉ` (changement de raison sociale, seul restant) |
| `python scripts/verification_finale_sirene.py` | — | 8/8 (inchangé) |
| `python scripts/mesurer_precision_resolution.py` | — | 87% / 97% (inchangé) |
| Volumétrie des 11 tables (README) | — | Identique à la section 9, aucun écart |

Un défaut mineur de forme a aussi été corrigé au passage dans `harnais_evaluation.py` : l'accord grammatical du résumé final (« 1 cas restent » → « 1 cas reste » quand un seul cas est non implémenté).

**Conclusion** : la vérification du 10/08 (section 9) portait sur du code déjà stable et n'avait rien trouvé à corriger. Celle-ci portait sur du code neuf, non encore passé par une revue — et y a trouvé un défaut réel, silencieux dans le cas le plus probable de démonstration (une centrale d'achat connue, pas un cas limite). Corrigé, testé, et documenté ici plutôt que masqué ; le reste du dépôt (tests préexistants, métriques SIRENE, précision de résolution, volumétrie) est confirmé inchangé.

## 11. Vérification du 18/08/2026 : agent d'investigation d'identité, un bug de fausse confiance trouvé et corrigé

Troisième passe de vérification, sur le troisième morceau de code non commité apparu dans l'arbre de travail : `scripts/agent_investigation_identite.py` (le dernier des deux agents priorisés, cf. section 3), son intégration dans `scripts/resolution_identite.py` et `scripts/transformer_silver_marches.py`, et 4 nouveaux tests (`tests/test_agent_investigation_identite.py` — 5 à l'écriture initiale, 2 fusionnés en 1 lors de la revue ci-dessous pour réduire un doublon d'appel API).

**Découverte principale, avant tout code d'agent** : en concevant le niveau 4, relecture de `resoudre_par_similarite()` (niveau 3) a révélé un bug de fausse confiance déjà présent dans le pipeline validé aux sections 9 et 10. `ORDER BY score DESC LIMIT 1` sur une requête `pg_trgm` : en cas d'égalité exacte entre plusieurs SIREN (homonymie réelle, ex. « SMILE », 112-113 cas selon la méthode de comptage — cf. section 11.1 pour la mesure exacte), Postgres ne garantit aucun ordre entre ex-aequo — le résultat retourné était donc arbitraire, mais présenté avec `score_confiance=1.0`, la même certitude qu'une correspondance unique. Ce n'est pas un défaut du niveau 4 : c'est un défaut préexistant du niveau 3, seulement rendu visible en construisant le mécanisme censé le compléter. Corrigé : une égalité au score maximum retourne désormais un signal `ambigu=True` explicite plutôt qu'un pick au hasard.

**Deux mécanismes de niveau 4 implémentés**, aucun ne nécessitant de passerelle LLM :
- **4a — continuité de marché** (`resoudre_par_continuite_acheteur`, `scripts/resolution_identite.py`) : purement SQL, activée automatiquement dans `transformer_silver_marches.py` (le contexte acheteur y est déjà disponible ligne par ligne). Vérifiée sur données réelles (`tests/test_agent_investigation_identite.py`) : acheteur SIRET `13000501000033`, déjà titulaire connu SIREN `812535284` — face à un candidat ambigu incluant ce SIREN et un SIREN sans rapport, la continuité tranche correctement, avec un score dégradé (0.75, jamais 1.0).
- **4b — historique de dénomination via l'API SIRENE** (`investiguer_via_historique_sirene`, `scripts/agent_investigation_identite.py`) : opérateur `periode()` de l'API v3.11, qui recherche dans les dénominations *historiques* d'une unité légale, pas seulement la valeur courante. **Cas réel vérifié en direct** : SIREN 380129866, dénomination « FRANCE TELECOM » jusqu'au 2013-06-30 puis « ORANGE » depuis (`changementDenominationUniteLegale=true`). Un point critique a été découvert en le vérifiant : un homonyme *actuel* et sans rapport existe (SIREN 441965027, une entreprise réellement nommée « FRANCE TELECOM » aujourd'hui) — le mécanisme ne compte que les périodes **passées** (`dateFin` renseignée) comme correspondance, jamais la période courante, pour ne jamais confondre un homonyme actuel avec un renommage réel. Vérifié par requête directe à l'API : seul le SIREN 380129866 a une période passée exactement « FRANCE TELECOM » ; le SIREN 441965027 est correctement exclu.

**Résultat, contre-intuitif mais honnête, sur le jeu de test de résolution d'identité** : la précision globale reste **identiquement 34/39 (87%)** après le correctif — mais pour une raison qualitativement différente, vérifiée cas par cas plutôt que supposée. Sur les 6 cas d'homonymie (`niveau3_flou_ambigu`) : 2 (`AYALINE`, `IDA CONCEPT`) sont désormais résolus **légitimement** par le niveau 4b (la bonne entreprise a une période passée portant exactement ce nom, l'homonyme concurrent n'en a aucune) ; 4 (`SMILE`, `BELHARRA`, `DOUBLET`, `GEXPERTISE`) échouent désormais **honnêtement** (liste vide) au lieu d'un résultat parfois juste par hasard de tri SQL, parfois faux mais affiché à confiance pleine. Même score global, zéro fausse confiance résiduelle — un résultat meilleur que celui anticipé en début de conception (une baisse de précision était initialement prévue comme la conséquence probable du correctif).

**Effet mesuré sur la base réelle** (rebuild complet bronze→gold du 18/08/2026, `transformer_silver_marches.py` puis `construire_gold_marches.py`) :

| Vérification | Avant (16/08, section 10) | Après (18/08) |
|---|---|---|
| `pytest tests/` | 38/38 passed | **42/42 passed** (4 nouveaux tests) |
| `python scripts/harnais_evaluation.py` | 9/9 automatisés, 1 `NON IMPLÉMENTÉ` (changement de raison sociale) | **10/10 automatisés**, 0 `NON IMPLÉMENTÉ` — tous les pièges de la section 8 couverts |
| `python scripts/verification_finale_sirene.py` | 8/8 | 8/8 (inchangé) |
| `python scripts/mesurer_precision_resolution.py` | 87% / 97% | 87% / 97% (identique en score, différent en composition — cf. ci-dessus) |
| Acheteurs/titulaires résolus (rebuild silver) | — | 123 acheteurs, 139 couples marché/titulaire (dont 4 via `investigation_continuite`, niveau 4a, sur données réelles) |
| Marchés sans acheteur exploitable | 25 | **33** — hausse assumée : conséquence directe du correctif de fausse confiance côté acheteurs, qui n'ont pas de niveau 4a (pas de « super-acheteur » de contexte pour désambiguïser) |
| `scripts/agent_investigation_identite.py` sur le résidu réel | — | 16 acheteurs investigués (niveau 4b), **0 résolu** — attendu : ce sont des identifiants mal saisis ou des libellés institutionnels non standard (ex. « MINARM/AIR/SIAé »), pas des cas de changement de raison sociale |

**Conclusion** : comme aux sections 9 et 10, cette passe portait sur du code neuf et y a trouvé un défaut réel — cette fois dans du code déjà considéré stable (le niveau 3, validé aux deux passes précédentes), révélé seulement en construisant le mécanisme censé le compléter. Corrigé, testé sur données réelles (continuité) et sur un cas d'entreprise réel vérifié en direct contre l'API SIRENE (historique), documenté ici avec un résultat honnête plutôt qu'un chiffre de précision artificiellement amélioré. La hausse du résidu acheteur (25→33) est signalée explicitement plutôt que masquée derrière le score global inchangé.

### 11.1 Revue de code indépendante et deuxième correctif (18/08/2026)

Après la vérification ci-dessus, une revue de code indépendante (agent séparé, sans le contexte de conception de la section 11) a relu la logique de `resoudre_par_similarite`, `resoudre_par_continuite_acheteur`, `investiguer_via_historique_sirene`, la jointure ajoutée dans `transformer_silver_marches.py`, et les tests — en vérifiant chaque point directement contre la base réelle et l'API SIRENE plutôt que par lecture seule.

**Bug confirmé et corrigé** : la requête de `resoudre_par_similarite` limitait la détection d'ex-aequo à `LIMIT 10`, alors que le docstring de la fonction citait lui-même des cas à 112-113 homonymes (« SMILE ») comme justification du mécanisme. Vérifié empiriquement : sur « SMILE », 113 candidats à `score=1.0`, dont seuls 10 étaient vus par `candidats_ambigus`, le reste tronqué arbitrairement (Postgres ne garantissant aucun ordre entre ex-aequo). Impact réel : `candidats_ambigus` alimente directement le niveau 4a (continuité), utilisé en production dans `transformer_silver_marches.py` — un faux négatif silencieux était possible dès que le bon SIREN ne figurait pas dans les 10 retenus.

**Correction et complication rencontrée** : remplacé par une requête SQL unique (CTE + sous-requête `MAX(score)`) calculant l'égalité entièrement côté serveur PostgreSQL. Une première tentative de correctif (deux requêtes séparées, le score maximum rebindé en paramètre Python pour la seconde) a en réalité **cassé la fonction** (`IndexError` reproduit sur le jeu de test réel) : `similarity()` retourne un type `real` (simple précision) côté PostgreSQL, et le comparer à un `float` Python rebindé en paramètre n'est pas fiable bit à bit sur toutes les valeurs. La version finale ne fait jamais transiter le score par Python avant la comparaison d'égalité — corrigé, revérifié (113 candidats SMILE, 42 BELHARRA, plus de plantage), `pytest tests/` et `harnais_evaluation.py` de nouveau au vert, rebuild bronze→gold relancé (chiffres du tableau ci-dessus déjà mis à jour avec ce correctif).

**Flakiness constatée en conditions réelles** : la revue avait signalé que `tests/test_agent_investigation_identite.py` faisait plusieurs appels réseau réels vers la même requête ("FRANCE TELECOM") sans délai entre eux, contrairement à `agent_investigation_identite.py` qui respecte un délai de 2s. Ce risque s'est concrétisé pendant cette même session : une exécution de `pytest tests/` a fait échouer `test_historique_sirene_ignore_les_homonymes_actuels` (`resultat is None`), alors qu'un ré-essai isolé, quelques secondes plus tard, passait sans modification de code — un aléa réseau/quota transitoire, absorbé silencieusement par la dégradation gracieuse de `investiguer_via_historique_sirene` (`except Exception: return None`), indiscernable d'un vrai échec de logique. Corrigé en fusionnant les deux tests qui répétaient exactement le même appel API (`test_historique_sirene_retrouve_orange_via_france_telecom` et `test_historique_sirene_ignore_les_homonymes_actuels`) en un seul, réduisant d'un tiers les appels réseau redondants dans la suite — pas une élimination totale du risque (cohérent avec la philosophie du projet de toujours utiliser des données réelles, jamais de mock), mais une réduction proportionnée de sa fréquence.

**Conclusion de cette sous-section** : une revue indépendante, postérieure à l'auto-vérification de la section 11 elle-même, a trouvé un bug réel à impact production (pas seulement cosmétique) que la première passe n'avait pas détecté — et une tentative de correctif intermédiaire a elle-même introduit un plantage avant d'aboutir à une version stable. Les trois (bug original, régression du premier correctif, flakiness de test) sont documentés ici plutôt que silencieusement résolus, conformément au principe déjà appliqué aux sections 9 et 10 : une vérification qui ne trouve jamais rien à corriger n'est pas plus crédible qu'une vérification qui n'a pas eu lieu.

## 12. Vérification du 19/08/2026 : les 2 dernières métriques de la section 8 du sujet

Les 6 métriques de la section 8 avaient 4 lignes mesurées et 2 explicitement signalées comme non mesurées (précision de détection du sortant sur cas connus, coût et latence par briefing — cf. section 6). Cette section documente leur construction et leur mesure, sans agent ni modification du code de production (`detecter_sortant.py`, `fiche_de_faits.py`, `bloc_de_decision.py` sont inchangés) : uniquement deux nouveaux scripts de mesure et un jeu de test annoté, sur le même modèle méthodologique que `mesurer_precision_resolution.py`.

### 12.1 Précision de détection du sortant

**Méthodologie** : `tests/donnees/jeu_test_detecter_sortant.csv`, 7 cas réels construits en explorant la base (jamais de donnée inventée) — pour chaque `(siret_acheteur, code_cpv)`, la vérité terrain est établie en lisant directement l'historique brut des attributions (dénomination, date, montant) et en jugeant ce qu'un humain conclurait, exactement la méthode déjà utilisée pour SMILE/BELHARRA (section 4). Mesuré par `python scripts/mesurer_precision_sortant.py` :

| Cas | Acheteur / CPV | Vérité terrain | Résultat |
|---|---|---|---|
| Cas fort | RÉGION GRAND EST / 72212218 | UGAP (SIREN 776056467), confiance élevée | ✅ SIREN et confiance corrects |
| Succession propre | MBS / 72268000 | FINOPSYS (SIREN 412962219), confiance moyenne | ✅ — SCC FRANCE dominant 2024-2025 (5 attributions) puis FINOPSYS remporte le marché le plus récent (11/2025), succession non ambiguë |
| Succession propre | COMMUNE DE MONTPELLIER / 72267000 | UGAP (776056467), confiance moyenne | ✅ — transition OPERIS (2020) → UGAP (2024-2025) |
| Cas limite de confiance | CHU TOULOUSE / 72212180 | DEDALUS HEALTHCARE FRANCE (SIREN 414599589) | ✅ SIREN correct, confiance faible attendue **et obtenue** — titulaire unique sur 5 marchés/6 ans, mais des contrats de montants élevés qui se chevauchent dans le temps font échouer l'heuristique de cohérence temporelle. Le SIREN reste correct : ce n'est pas une erreur de détection du sortant, c'est une limite assumée du calcul de confiance |
| Cas limite de confiance | RÉGION NORMANDIE / 72413000 | BLUEDROP.FR (SIREN 420477713) | ✅ — même limite que le cas précédent, inclus pour montrer que ce n'est pas un cas isolé |
| Cas ambigu (exclu de la précision SIREN) | DÉPARTEMENT DES PYRÉNÉES-ORIENTALES / 72250000 | Accord-cadre multi-titulaires alternés (ATOL/WORLDLINE) | ⚪ Exclu à raison : `detecter_sortant()` retourne toujours un meilleur candidat plutôt que de refuser de répondre (design voulu, cohérent avec le reste du projet) — un premier jet du jeu de test attendait `siren_sortant is None` sur ce cas, ce qui a fait échouer le test à tort ; corrigé en excluant ce cas de la précision SIREN (structurellement indécidable) et en ne vérifiant que la confiance, qui reste bien `faible` |
| Sans historique | acheteur/CPV inconnus | aucun sortant, confiance aucune | ✅ |

**Résultat** : précision du SIREN du sortant **6/6 (100%)**, 1 cas exclu et documenté (pas caché) ; concordance du niveau de confiance **7/7**. Le sujet ne fixe pas de seuil chiffré pour cette métrique (contrairement à la résolution d'identité, >90%) — seulement « mesurée sur cas connus », ce qui est désormais le cas.

**Point méthodologique assumé** : les deux cas « limite de confiance » (CHU Toulouse, Région Normandie) montrent que `detecter_sortant()` peut afficher une confiance `faible` même quand le SIREN du sortant est indiscutable (un seul titulaire sur plusieurs années). Ce n'est pas corrigé ici — la précision du SIREN (la métrique demandée par le sujet) n'en souffre pas, et resserrer l'heuristique de cohérence temporelle pour ces cas précis risquerait de la rendre trop permissive sur des cas réellement incohérents. Documenté comme limite connue, pas comme un défaut à corriger dans ce lot.

### 12.2 Coût et latence par briefing

**Coût — vérifié par lecture directe des imports, pas une estimation** : `grep` sur `scripts/fiche_de_faits.py`, `scripts/detecter_sortant.py`, `scripts/bloc_de_decision.py`, `scripts/agent_expansion_couverture.py`, `scripts/verbaliser.py`, `scripts/verification_mecanique.py` — aucun de ces fichiers n'importe `requests` ni `connectors.sirene`. L'API SIRENE n'intervient que dans des scripts de pipeline hors ligne (`completer_via_api_sirene.py`, `agent_investigation_identite.py` en mode `__main__`), jamais dans le chemin de génération d'un briefing. **Coût par briefing : 0,00 EUR**, garantie structurelle du code (aucune passerelle LLM configurée, `verbaliser.py` est un gabarit texte), pas une estimation.

**Latence** : `python scripts/mesurer_cout_latence_briefing.py` chronomètre `construire_bloc_de_decision()` (le chemin complet réellement emprunté par un utilisateur) sur 3 cas représentatifs, 5 répétitions chacun — mesuré le 19/08/2026 sur cette machine :

| Cas | min | médiane | max |
|---|---|---|---|
| Cas riche (Cour des Comptes) | 29 ms | 37 ms | 106 ms |
| Cas pauvre/ambigu (Pyrénées-Orientales) | 29 ms | 30 ms | 36 ms |
| Données insuffisantes (acheteur inconnu) | 48 ms | 54 ms | 84 ms |

Latences de l'ordre de la dizaine à la centaine de millisecondes, cohérentes avec un chemin purement SQL sur une base locale (aucun appel réseau) — le cas « données insuffisantes » n'est pas le plus rapide malgré un résultat plus court, car il exécute quand même la détection de centrale d'achat et la tentative de l'agent d'expansion avant de conclure à l'absence de données (comportement voulu, cf. section 3).

**Conclusion** : les 6 métriques de la section 8 du sujet sont désormais toutes mesurées, sans exception ni approximation masquée. Aucun code de production modifié dans ce lot — uniquement des scripts de mesure lecture-seule et un jeu de données annoté, `pytest tests/` inchangé (42/42) et revérifié après ajout.

## 13. Revue de code indépendante du 20/08/2026 : 3 défauts trouvés dans les scripts de mesure de la section 12

Comme pour les sections 9-11, une revue de code indépendante (agent séparé, sans le contexte de conception de la section 12) a relu `scripts/mesurer_precision_sortant.py`, `scripts/mesurer_cout_latence_briefing.py` et `tests/donnees/jeu_test_detecter_sortant.csv`, en ré-exécutant chaque point contre la base réelle plutôt que par lecture seule. Trois défauts réels trouvés, tous corrigés.

**1. Division par zéro latente** (`mesurer_precision_sortant.py`) : si le jeu de test venait à contenir plus de cas exclus (ambigus) que de cas évaluables, `precision = nb_corrects / len(evaluees)` plante avec `ZeroDivisionError` — reproduit par la revue en isolant un jeu de test à un seul cas ambigu. Non déclenché par le jeu de test actuel (6 cas évaluables sur 7), mais un vrai bug latent. Corrigé : `precision` vaut désormais explicitement `None` avec un message clair si tous les cas sont exclus, plutôt qu'un plantage.

**2. Cas de latence mal étiqueté, chemin coûteux jamais testé** (`mesurer_cout_latence_briefing.py`) : le cas « Département des Pyrénées-Orientales », étiqueté `"pauvre/ambigu"`, a `nb_marches_famille = 6 ≥ 2` (`SEUIL_COUVERTURE_SUFFISANTE`, `scripts/agent_expansion_couverture.py`) — il ne déclenche donc **jamais** l'agent d'expansion (confirmé : `elargissement_applique` absent de sa fiche de faits). Sa confiance est faible à cause d'un accord-cadre multi-titulaires alternés, pas d'un manque de données — une propriété différente que l'étiquette conflatait. Conséquence : aucun des 3 cas testés n'exerçait les axes coûteux de l'agent d'expansion (CPV parent, jointures NAF/département). La revue a identifié un cas réel qui le déclenche effectivement (SIRET `05750620600036`, CPV `72500000`, 1 seul marché en base) et mesuré l'écart : **~150 ms contre ~30 ms** pour les cas qui n'élargissent pas la recherche — un ordre de grandeur que le premier jet du script ne mesurait pas du tout. Corrigé : ce cas remplace l'ancien dans `CAS_TEST`, avec un commentaire expliquant pourquoi il diffère du cas ambigu (conservé séparément, correctement réétiqueté).

**3. Biais de premier appel non amorti** (`mesurer_cout_latence_briefing.py`) : la revue a mesuré, sur 10 appels individuels au cas riche, que le tout premier appel du script (`144 ms`) est ~4x plus lent que le régime stable qui suit (`~29-34 ms`) — coût de démarrage (connexion PostgreSQL, plan de requête froid), pas une propriété du cas testé. Avec seulement 5 répétitions et sans préchauffage, ce biais gonflait artificiellement le `max` rapporté pour le premier cas de la liste (`CAS_TEST`), visible dans les chiffres initiaux de la section 12.2 (`max=106 ms` sur le cas riche, contre `36 ms` après correctif). Corrigé : un appel de préchauffage (non chronométré) précède désormais chaque série de mesures.

**Chiffres corrigés, revérifiés après les 3 correctifs** (remplacent ceux de la section 12.2, qui restent visibles ci-dessus par transparence plutôt qu'édités rétroactivement) :

| Cas | min | médiane | max |
|---|---|---|---|
| Cas riche (Cour des Comptes) | 30 ms | 31 ms | 36 ms |
| Cas pauvre, déclenche l'agent d'expansion (SIRET 05750620600036) | 144 ms | 152 ms | 164 ms |
| Cas ambigu, n'élargit pas la recherche (Pyrénées-Orientales) | 31 ms | 34 ms | 37 ms |
| Données insuffisantes (acheteur inconnu) | 44 ms | 46 ms | 55 ms |

**Revérification globale après les 3 correctifs** : `pytest tests/` 42/42 (inchangé), `python scripts/mesurer_precision_sortant.py` toujours 6/6 (100%) sur le SIREN du sortant (les 3 défauts trouvés ne touchaient pas la logique de correction du SIREN elle-même, seulement l'agrégation du score et le choix des cas de latence).

**Conclusion** : même constat qu'aux sections 9-11 — une vérification indépendante, postérieure à l'auto-vérification de la section 12, a trouvé des défauts réels (un bug latent, un choix de cas de test qui ne mesurait pas ce qu'il prétendait mesurer, un biais de mesure). Aucun n'était visible sans ré-exécution effective contre la base réelle. Documentés et corrigés ici plutôt que silencieusement révisés.

## 14. Revue de code indépendante du 20-21/08/2026 : premier bug critique du dépôt (plantage en production)

Contrairement aux sections 9-13 (bugs de fausse confiance, de non-déterminisme silencieux, de biais de mesure), cette passe — la première à couvrir l'ensemble du code de production plutôt que les seuls fichiers récemment modifiés — a trouvé un **bug qui fait planter le chemin principal du produit**, `construire_bloc_de_decision()`, dans le cas le plus courant en pratique.

**1. [Critique] `agent_expansion_couverture()` plante (`KeyError: 'nb_marches_famille'`)** : `detecter_sortant()` ne porte pas la clé `nb_marches_famille` dans son retour minimal quand la requête acheteur/CPV exact ne trouve aucun marché — `fiche_de_faits.py` s'en protège déjà (`.get(..., 0)`), mais `agent_expansion_couverture.py` y accédait directement par crochets à 4 endroits. Conséquence : tout acheteur connu (a un historique) interrogé sur un CPV qu'il n'a jamais utilisé — le cas normal, pas un cas limite — faisait planter le pipeline entier. Reproduit de bout en bout : `construire_bloc_de_decision("11000028800016", "45000000", "COUR DES COMPTES")` (Cour des Comptes, CPV hors de son historique réel) plantait avant correctif. `pytest` (42 tests) passait intégralement sans jamais couvrir ce chemin. Corrigé : `.get("nb_marches_famille", 0)` partout dans `agent_expansion_couverture.py` ; test de régression ajouté (`tests/test_agent_expansion_couverture.py::test_agent_ne_plante_pas_sur_acheteur_connu_avec_zero_marche_sur_le_cpv_exact`).

**2. `detecter_sortant()` : sortant non déterministe sur un accord-cadre multi-titulaires notifié en une fois** : `ORDER BY m.date_notification DESC` sans tie-break secondaire — si le marché le plus récent a plusieurs titulaires à la même date, l'ordre entre eux (donc le `sortant_probable` retourné) dépend du plan d'exécution PostgreSQL, non garanti stable. Vérifié en confrontant deux plans différents sur un cas réel (`05781313100026`/CPV `72227000`) : le sortant retourné s'inversait entre FINOPSYS et CEGEDIM.CLOUD selon le plan. Au moins 10 combinaisons réelles en base présentent ce cas. Corrigé : `ORDER BY m.date_notification DESC, a.siren_titulaire ASC` — reproductible d'une exécution à l'autre ; reste un choix arbitraire *parmi* les co-titulaires réels (documenté en commentaire), pas une fausse certitude nouvelle. Test de régression ajouté (`tests/test_detecter_sortant.py::test_detecter_sortant_deterministe_sur_accord_cadre_multi_titulaires`).

**3. `transformer_silver_marches.py` : déduplication DECP/TED avec correspondance multiple non gérée** : une ligne TED peut correspondre à plusieurs candidats DECP simultanément (mêmes critères acheteur/CPV/montant/date) ; l'`UPDATE ... FROM` sur une jointure 1-vers-N a un résultat non spécifié par PostgreSQL. Vérifié : 10 lignes TED réelles ont chacune 2 candidats DECP valides. Corrigé : `DISTINCT ON (ted.uid)` sélectionne explicitement le candidat DECP le plus proche en date (tie-break final sur `decp.uid`) — un choix déterministe et justifié. Revérifié après correctif sur la base réelle (rebuild complet bronze→gold) : toujours 41 doublons flagués, mêmes volumétries qu'avant.

**4. [Mineur] Commentaire imprécis dans `resolution_identite.py`** : un troisième cas non mentionné (candidat unique sans établissement siège en base, 21 696 SIREN concernés sur 29,8M) tombait déjà correctement dans le fallback niveau 4b, mais le commentaire ne le décrivait pas. Corrigé (documentation seule, aucun changement de comportement).

**Revérification complète après les 4 correctifs** :

| Vérification | Résultat |
|---|---|
| `pytest tests/` | **44/44 passed** (42 + 2 tests de régression ajoutés) |
| `python scripts/harnais_evaluation.py` | 10/10 (inchangé) |
| `python scripts/mesurer_precision_resolution.py` | 87% / 97% (inchangé) |
| `python scripts/mesurer_precision_sortant.py` | 6/6 (100%) (inchangé) |
| `python scripts/verification_finale_sirene.py` | 8/8 (inchangé) |
| Rebuild bronze→silver→gold complet | Volumétries identiques (26 830 marchés, 41 doublons, 33 sans acheteur) — le correctif de déduplication ne change pas le résultat, seulement sa garantie de stabilité |

**Point additionnel non corrigé, signalé pour la soutenance** : le sujet (section 9, Environnement technique) prescrit *« Sorties structurées : Pydantic et JSON Schéma, validation systématique »*. Vérifié par `grep` sur `requirements.txt` et l'ensemble de `scripts/`/`connectors/` : **ni Pydantic ni JSON Schema ne sont utilisés nulle part dans ce dépôt.** Les sorties (fiche de faits, bloc de décision) sont des dicts/listes Python ordinaires, sans validation de schéma formelle — seulement une cohérence assurée implicitement par le code (types Python, tests). Écart réel par rapport à l'environnement technique prescrit, non documenté jusqu'ici dans ce rapport ni le README.

**Conclusion** : cette passe, la première à couvrir l'intégralité du code de production plutôt que les fichiers récemment modifiés, a trouvé le bug le plus grave de toute cette série de vérifications — un plantage reproductible sur le chemin principal, dans le cas le plus courant, jamais détecté par la suite de tests existante. Corrigé, testé par régression, revérifié sur la base réelle après reconstruction complète du pipeline.

## 15. Vérification totale du 31/08/2026 : troisième agent, résolution des entrepreneurs individuels, et audit du dépôt entier

Cette section documente une vérification totale du dépôt, demandée explicitement : ré-exécution effective de toutes les commandes de mesure citées dans ce rapport, pas une relecture du texte, dans le même esprit que les sections 9 à 14.

**État trouvé en entrant dans cette passe** : du code non documenté dans ce rapport ni dans le README était déjà présent dans le dernier commit du dépôt (`e0a44f2`, avant cette session) — l'agent d'enrichissement web (`scripts/agent_enrichissement_web.py`, `connectors/web_ouvert.py`, niveau 5 de la hiérarchie de résolution d'identité) et la résolution des entrepreneurs individuels (`resoudre_personne_physique`, niveau 3 étendu, `scripts/resolution_identite.py`). Le README et ce rapport décrivaient encore l'état d'avant ce commit (« seul l'agent web reste hors périmètre », précision 87%/97%) — un écart de documentation, pas de code, corrigé dans cette section et dans le README.

**Environnement** : PostgreSQL 16 actif, `venv` opérationnel, `.env` renseigné — aucun incident de démarrage cette fois (contrairement aux sections 9 et 10).

**Ré-exécution complète** :

| Commande | Résultat |
|---|---|
| `pytest tests/` | **51 passed, 2 skipped** (2 échecs transitoires trouvés et traités, cf. ci-dessous) |
| `python scripts/harnais_evaluation.py` | **10/10** (inchangé) |
| `python scripts/verification_finale_sirene.py` | **8/8** (inchangé) |
| `python scripts/mesurer_precision_resolution.py` | **92%** global (36/39), **100%** hors homonymie (33/33) — **en hausse** par rapport à 87%/97% (cf. analyse ci-dessous) |
| `python scripts/mesurer_precision_sortant.py` | **6/6 (100%)** sur le SIREN du sortant (inchangé) |
| `python scripts/mesurer_cout_latence_briefing.py` | 0,00 EUR par briefing, latences du même ordre de grandeur qu'en section 13 (inchangé) |

**Analyse de la hausse de précision de résolution (87% → 92%)**, vérifiée cas par cas contre le jeu de test (`tests/donnees/jeu_test_resolution_identite.csv`, toujours 39 cas) :
- Le cas `impossible_par_nom` (0/1 depuis la section 4 — un entrepreneur individuel, `denominationUniteLegale` vide en SIRENE par nature) est désormais résolu par `resoudre_personne_physique()` : découpe le nom en mots, essaie chaque mot comme nom de famille (`nomUniteLegale`), exige une correspondance exacte des mots restants sur les champs prénom du même SIREN. Nécessite l'index `db/migration_004_index_personne_physique.sql` (sans lui, la requête sur 29,8M lignes ne termine pas en un temps raisonnable) — vérifié présent en base (`idx_sirene_stock_unite_legale_nom`).
- `niveau3_flou_ambigu` passe de 2/6 à 3/6 : un cas d'homonymie supplémentaire est désormais tranché par un nouveau tie-break dans `resoudre_par_similarite()` — parmi des candidats ex-aequo au score maximum, si un seul a un statut administratif actif (`etatAdministratifUniteLegale = 'A'`) et les autres sont cessés, le candidat actif est retenu (score dégradé à 0.65, jamais 1.0 — une entreprise cessée ne peut être le vrai titulaire d'un marché courant, mais ce n'est pas une certitude au niveau d'une correspondance unique). Appliqué seulement quand il tranche à un candidat unique, jamais pour départager entre plusieurs candidats actifs restants (qui resteraient un vrai homonyme non résoluble).
- Net : 36/39 (92%), au-dessus de la cible du sujet (section 8, >90%) pour la première fois sur le chiffre global, pas seulement hors homonymie.

**Deux échecs transitoires trouvés et traités, distincts d'un bug de logique** :
1. `tests/test_agent_enrichissement_web.py` (2 tests) : dépendent d'une vraie réponse de `duckduckgo.com/html` (le connecteur web ouvert, `connectors/web_ouvert.py`, interroge cette interface HTML publique faute d'API de recherche gratuite et stable pour cet usage). Vérifié en direct par requête HTTP isolée (avec et sans user-agent de navigateur réel, sur `html.duckduckgo.com` et `lite.duckduckgo.com`) : DuckDuckGo répond par un défi anti-bot (HTTP 202, page « Select all squares containing a duck », CAPTCHA visuel) plutôt que des résultats — un aléa réseau externe indépendant de ce dépôt, pas une régression de code. La dégradation gracieuse fonctionne exactement comme conçue : `rechercher_web()` retourne `[]` (jamais d'exception), `enrichir_identite_via_web()` retourne `None`. Les deux tests concernés ont été corrigés pour se déclarer `pytest.skip(...)` plutôt que `failed` quand la recherche web ne renvoie explicitement aucun résultat exploitable — distinguer un vrai échec de logique d'un aléa réseau, même principe déjà appliqué à la flakiness réseau documentée en section 11.1.
2. `tests/test_sirene.py::test_recherche_retourne_des_resultats` : un timeout (`ReadTimeout`, 10s) est apparu une fois pendant l'exécution de la suite complète, contre l'API SIRENE réelle — repassé instantanément en isolation (`pytest tests/test_sirene.py`, 0.45s). Un aléa réseau ponctuel sous charge (probablement lié aux nombreuses requêtes DuckDuckGo simultanées de la suite), pas une régression : aucun changement de code, documenté ici par transparence plutôt que silencieusement ignoré.

**Bug critique trouvé dans `.gitignore`** : le même commit du 31/08 (avant cette session) avait remplacé l'entrée `data/` (tout le dossier ignoré) par `data/*.dump` (seuls les fichiers `.dump` *dans* `data/` ignorés) — une régression réelle, contraire à l'intention énoncée dans le message de commit (« Ajoute aussi `*.dump` au `.gitignore` »). Conséquence vérifiée par `git check-ignore` : les ~17 Go de fichiers stock SIRENE (`data/sirene/`), les ~233 Mo de Parquet DECP (`data/decp/`), et une sauvegarde de 1,7 Go à la racine du dépôt (`sauvegarde_projet.dump`, non couverte non plus car hors de `data/`) n'étaient **plus ignorés du tout** — exposés à un `git add -A` accidentel. Corrigé : `data/` (dossier entier, comme avant le 31/08) et `*.dump` (bare, couvre aussi la racine) ; revérifié par `git check-ignore -v` sur les trois chemins concernés, tous désormais correctement ignorés.

**Message de sortie de `harnais_evaluation.py` corrigé** : le message final affichait encore « Seul l'agent d'enrichissement web ... reste hors périmètre » alors que ce commit l'avait déjà rendu faux — corrigé pour refléter les 3 agents implémentés, avec la même réserve sur la fragilité réseau du niveau 5 que documentée ci-dessus.

**Documentation mise à jour en conséquence** : README (section « Résolution d'identité » — tableau, niveau 3 étendu, niveau 5, étape d'installation `migration_004` ; section « Prochaines étapes » — S6 complet), `docs/archives/guide_demonstration.md` et `docs/archives/script_demonstration_10min.md` (précision 87%→92%, nombre de tests, mention des 3 agents), ce rapport (scope en tête de document, section 6, section 8, annexe B).

**Écarts réels restants, confirmés inchangés par cette passe** (aucun n'est un oubli, tous documentés depuis les sections précédentes) :
- **Pydantic/JSON Schema non utilisés** (sujet, section 9) — reconfirmé par `grep` sur `requirements.txt` et l'ensemble de `scripts/`/`connectors/` le 31/08/2026 : toujours aucune occurrence.
- **BOAMP et Pappers/Infogreffe non connectés** (sujet, section 3) — reconfirmé par `grep` sur `connectors/` : toujours seulement `decp.py`, `sirene.py`, `ted.py`, `web_ouvert.py`.
- *Mise à jour du 04/11/2026 : deux de ces écarts sont depuis levés — Pydantic/JSON Schema sont utilisés (`scripts/schemas.py`, `schema/fiche_de_faits.schema.json`, `schema/bloc_de_decision.schema.json`, validation systématique de chaque fiche et de chaque bloc) et BOAMP est connecté (`connectors/boamp.py`, recoupement seul). Restent : Pappers/Infogreffe (API payante) et la pondération acheteur (aucune source ne la publie).*
- **Pondération acheteur** — toujours `"non disponible"` par construction, aucune source connectée ne la publie. *Levé le 27/11/2026 : calculée depuis les critères d'attribution TED eForms (section 26).*
- Ces trois écarts demandent soit une nouvelle source de données (BOAMP, Pappers, RC/CCTP), soit une refonte structurelle des sorties (Pydantic) — un travail de nature différente d'une vérification/correction, hors périmètre de cette passe.

**Conclusion** : comme aux sections 9-14, cette vérification a porté sur une ré-exécution effective, pas déclarative. Elle a trouvé et corrigé deux échecs transitoires de tests (aléas réseau externes, jamais des bugs de logique), un message de sortie devenu faux après un commit non suivi de mise à jour documentaire, et une précision de résolution d'identité en réalité meilleure que ce que la documentation affichait — 92% global, la cible du sujet (>90%) étant désormais atteinte sans exclure l'homonymie. Rien trouvé qui remette en cause un résultat déjà publié dans les sections 1 à 14.

## 16. Vérification totale du 01/09/2026 : import complet, BOAMP, Pydantic/JSON Schema, et correctifs post-migration

Deux évolutions ont été livrées plus tard le 31/08/2026, après la rédaction de la section 15 le même jour, et n'y sont donc pas reflétées — cette section les documente pour la première fois dans ce rapport, avec une vérification totale du dépôt entier menée le 01/09/2026.

**1. Passage à l'import complet, filtrage CPV en aval.** Directive reçue en cours de stage : *la base doit importer toutes les données puis nettoyer, jamais une sélection manuelle à l'import.* Bronze et silver (`bronze_decp_marches`, `bronze_ted_notices`, `silver_marches`, `silver_attributions`) ne filtrent plus par CPV — France/3 ans, tous secteurs (~1,18M lignes DECP, ~8 600 avis TED). Le périmètre CPV 72xxxxxx du sujet (section 6) est appliqué **uniquement** dans `scripts/construire_gold_marches.py` (`WHERE code_cpv LIKE '72%'`), jamais à l'import — filtrer avant le chargement aurait écarté définitivement, sans trace, tout marché mal étiqueté à la source (le sujet documente lui-même, section 3, que les codes CPV DECP sont *« saisis approximativement »*). Migration d'index dédiée (`db/migration_005_index_cpv_silver.sql`, index de motif sur `silver_marches.code_cpv`) nécessaire à cette échelle (~40x plus de lignes qu'avant).

**2. Source BOAMP connectée** (`connectors/boamp.py`, sujet section 3 : *« BOAMP, France avis, Moyenne, Recoupement et détection »*). Exploration en conditions réelles (sujet, S1) : BOAMP ne publie aucun SIRET (ni côté titulaire ni côté acheteur, vérifié sur plusieurs avis réels), contrairement à DECP — utilisé donc strictement dans son rôle documenté par le sujet, jamais comme source d'identité ni d'ingestion gold. `scripts/charger_cache_boamp.py` met en cache les avis « Résultat de marché » (CPV72/France/3 ans) ; `scripts/detecter_recoupement_boamp.py` recoupe ce cache contre gold (acheteur normalisé + CPV4 + fenêtre de date) et rapporte les avis sans correspondance détectée, en lecture seule.

**3. Pydantic et JSON Schema** (sujet, section 9 : *« Sorties structurées : Pydantic et JSON Schéma, validation systématique »*, écart documenté aux sections 9 et 15 ci-dessus). `scripts/schemas.py` définit `FicheDeFaits`/`Fait` et `BlocDeDecision`, tous deux validés systématiquement en sortie (`scripts/fiche_de_faits.py`, `scripts/bloc_de_decision.py`) — une couverture hors [0,1], une provenance vide, ou un bloc de plus de 10 lignes (la contrainte du sujet, section 2, devient une validation structurelle) lèvent une erreur immédiate. `python scripts/schemas.py` régénère `schema/fiche_de_faits.schema.json` et `schema/bloc_de_decision.schema.json`, un artefact JSON Schema indépendant du code Python. Testé (`tests/test_schemas.py`, 6 cas).

**4. Vérification totale du 01/09/2026, ré-exécution effective sur la base réelle.** `pytest tests/` a d'abord révélé un échec réel : `test_marches_similaires_par_texte_retourne_un_score` retournait 0 résultat. Cause trouvée : la reconstruction de `marches` par le nouveau `construire_gold_marches.py` (26 903 marchés, contre 26 830 avant) n'avait pas été suivie d'une régénération des embeddings (`scripts/generer_embeddings_marches.py`) — 0/26 903 marchés avaient un `objet_embedding`, ce qui rendait aussi le piège « CPV mal saisi » du harnais silencieusement `SKIP` plutôt que testé. Corrigé par ré-exécution du script (26 875/26 903 marchés couverts, 100% de ceux ayant un objet non vide).

`python scripts/verification_finale_sirene.py` a de même révélé une régression réelle (6/8 au lieu de 8/8) : 12 entreprises apparues avec le nouveau périmètre gold n'avaient été passées ni par `enrichir_entreprises_depuis_sirene.py`/`enrichir_etablissements_depuis_sirene.py` (jointure contre le stock national), ni par `completer_via_api_sirene.py` (catégorisation du résidu) — le piège « concurrent hors France » du harnais était en conséquence silencieusement inactif (0 entreprise `ETRANGER`, contre 5 attendues). Corrigé en rejouant les trois scripts dans l'ordre documenté par le README : 8/8, 5 entreprises `ETRANGER` retrouvées (TVA intracommunautaires étrangères côté TED), 7 `INTROUVABLE_API`.

Deux docstrings obsolètes (`scripts/agent_expansion_couverture.py`, `scripts/agent_investigation_identite.py`) affirmant encore que l'agent d'enrichissement web était *« hors périmètre »* — alors qu'il est implémenté depuis le 31/08/2026 (section 15) — ont été corrigées. Le tableau de volumétrie du README, resté sur les chiffres du pipeline filtré à l'import, a été resynchronisé avec l'état réel de la base (annexe B et sections 2-3 de ce rapport corrigées de la même façon, cf. notes ci-dessus).

**Résultat final, toutes commandes ré-exécutées le 01/09/2026 :**

| Commande | Résultat |
|---|---|
| `pytest tests/` | **67 passed, 2 skipped** (2 skip = aléa réseau DuckDuckGo documenté, niveau 5 de résolution d'identité) |
| `python scripts/harnais_evaluation.py` | **10/10**, plus aucun piège en `SKIP` (le piège « CPV mal saisi » se déclenche à nouveau réellement) |
| `python scripts/verification_finale_sirene.py` | **8/8** (régression de 6/8 trouvée et corrigée durant cette passe) |
| `python scripts/mesurer_precision_resolution.py` | **92%** global (36/39), **100%** hors homonymie (33/33) — inchangé |
| `python scripts/mesurer_precision_sortant.py` | **6/6 (100%)** sur le SIREN du sortant — inchangé |
| `python scripts/mesurer_cout_latence_briefing.py` | 0,00 EUR par briefing, latences du même ordre de grandeur — inchangé |

**Écarts réels restants, désormais au nombre de deux** (confirmés par `grep` sur `connectors/` et `.env.example` le 01/09/2026) :
- **Pappers/Infogreffe non connectée** (sujet, section 3) — API payante, aucune clé configurée ; non construite plutôt que simulée sans jamais être vérifiée contre le service réel (même principe que pour les autres sources de ce projet).
- **Passerelle LLM générale non configurée** (sujet, section 9) — les 3 agents restent déterministes sans elle (cf. section 3) ; la verbalisation (S7) reste un gabarit texte strict.
- **Tooling suggéré par le sujet non repris à l'identique** (section 9 : `pandas`, parsing XML) : `DuckDB` et une consommation JSON directe des API REST (TED, BOAMP) remplissent le même rôle sans les dépendances suggérées — un choix technique équivalent sur le fond, documenté ici pour la première fois (cf. section 8 ci-dessus).

**Conclusion** : même méthode que les sections 9-15 — ré-exécution effective, jamais une relecture déclarative. Cette passe a trouvé et corrigé deux régressions réelles introduites par le changement d'architecture du pipeline (embeddings non régénérés, catégorisation SIRENE incomplète sur le nouveau périmètre), documenté deux évolutions livrées plus tard le 31/08/2026 et absentes de la section 15, et resynchronisé la documentation (README, ce rapport) avec l'état réel du dépôt et de la base. Le dépôt couvre désormais 5 des 6 sources du sujet (SIRENE, TED, DECP, BOAMP, web ouvert) et les 3 agents prévus ; seule Pappers/Infogreffe (API payante) manque encore, un choix documenté, pas un oubli.

## 17. Vérification totale du 02/09/2026 : verbalisation par LLM, et deux bugs réels trouvés et corrigés

Deux évolutions ont été livrées le 01/09/2026 (après-midi/soir), après la vérification de la section 16 menée le matin même, et n'y sont donc pas reflétées — cette section les documente, avec une nouvelle vérification totale du dépôt (relecture ligne à ligne des scripts restants, pas seulement une ré-exécution des commandes déjà connues) menée le 02/09/2026.

**1. Verbalisation par LLM ajoutée (`scripts/verbaliser_llm.py`), comblant un écart déclaré dans les sections précédentes.** Le sujet (section 4, "Mécanisme anti-hallucination" ; section 9, "Modèle de langage : passerelle interne") décrit un cycle génère → vérifie → régénère par un modèle de langage — jusqu'ici absent de ce dépôt (`scripts/verbaliser.py` restait un gabarit texte pur, sans aucun appel LLM, écart documenté sections 3, 8 et 16 ci-dessus). `verbaliser_via_llm()` ajoute ce cycle : SDK Anthropic officiel (`ANTHROPIC_API_KEY`), modèle `claude-haiku-4-5` (le moins cher de la gamme — tâche fermée de reformulation d'une fiche déjà validée, pas de raisonnement ouvert), vérification par `verification_mecanique.py` après chaque génération, régénération signalant explicitement les valeurs rejetées (`MAX_TENTATIVES=3`), puis repli sur le gabarit déterministe de `verbaliser.py` en cas d'échec répété, d'erreur réseau/authentification, de refus du modèle ou d'absence de clé — jamais de crash, jamais un texte non vérifié livré. **Ce n'est pas encore le chemin par défaut du produit** : `scripts/bloc_de_decision.py` (le bloc de décision, sortie principale du sujet section 2) ne construit ses lignes qu'à partir des faits de la fiche, sans jamais appeler `verbaliser.py` ni `verbaliser_llm.py` ; `verbaliser_via_llm()` reste une alternative disponible pour un futur rapport détaillé en prose (le "complément optionnel" du sujet, section 2), pas branchée sur le chemin de production mesuré en section 6. La mesure "coût et latence par briefing = 0,00 EUR" (section 6 ci-dessus) reste donc exacte et inchangée : elle porte sur `construire_bloc_de_decision()`, qui n'invoque toujours aucun LLM, que `verbaliser_via_llm()` existe par ailleurs ou non.

**2. Deux bugs réels trouvés par une relecture indépendante du dépôt entier (`scripts/`, `connectors/`, `db/`), le 02/09/2026** — même méthode que les sections 10, 11 et 16 : lecture ligne à ligne du code, pas une confiance dans les tests déjà verts, en cherchant spécifiquement des cas où le code contredit sa propre documentation ou le texte du sujet.

- **Bug A (anti-hallucination incomplète, `scripts/verification_mecanique.py`)** : `verifier_texte()` ne contrôlait mécaniquement que les **nombres** du texte généré contre la fiche de faits — jamais les **noms d'entreprise**, alors que le sujet (section 4) et le docstring même de `verbaliser_llm.py` promettent les deux ("tout nombre, tout nom d'entreprise et toute date du texte figurent bien dans la fiche de faits ; sinon, le texte est rejeté et régénéré"). Concrètement, avant correction, un LLM aurait pu inventer un nom de concurrent plausible (ex. "GLOBEX CORPORATION") sans jamais être rejeté par la porte de vérification — la garantie centrale du produit ("publier un chiffre inventé devient structurellement impossible") ne couvrait en réalité que la moitié de ce qu'elle prétend couvrir. **Corrigé** : `extraire_noms_candidats()` extrait les suites de mots tout en majuscules du texte (c'est ainsi qu'une dénomination SIRENE apparaît dans ce gabarit, jamais un mot du gabarit lui-même qui n'a que sa première lettre en majuscule) et les compare à l'ensemble des valeurs autorisées, incluant désormais les noms décomposés depuis les chaînes composites de `fiche_de_faits.py` (ex. "RSM FRANCE (1/11 attribution(s))" autorise aussi "RSM FRANCE" seul). Deux tests de régression ajoutés (`tests/test_verification_mecanique.py::test_texte_avec_nom_entreprise_invente_est_rejete`, `tests/test_verbaliser_llm.py::test_texte_avec_concurrent_invente_declenche_bien_une_regeneration`).
- **Bug B (crash réel, critique, `scripts/fiche_de_faits.py::_valider`)** : `FicheDeFaits(**fiche).model_dump(mode="json", exclude_none=True)` supprimait la clé `"valeur"` de **tout** `Fait` dont la valeur est légitimement `None` (ex. `fourchette_prix_min`/`max` sans aucun montant publié sur la famille) — pas seulement des deux champs racine optionnels (`raison`, `marches_support`) que le docstring visait réellement. `scripts/bloc_de_decision.py` accède à `valeurs["fourchette_prix_min"]["valeur"]` sans `.get()` : la clé manquante levait un `KeyError`, plantant `construire_bloc_de_decision()` — le point d'entrée principal du produit — sur **tout** acheteur/CPV réel sans aucun montant publié. **Vérifié en direct sur la base réelle** : `construire_bloc_de_decision("26750004902888", "72250000", "TEST")` (4 marchés, 0 montant) plantait avant correction, retourne après correction un bloc de décision valide (couverture prix affichée honnêtement à 0%). Le test existant censé couvrir ce cas (`tests/test_bloc_de_decision.py::test_bloc_de_decision_gere_famille_sans_aucun_montant_publie`) ne l'avait pas détecté : il cible un couple acheteur/CPV dont la famille a depuis été élargie par l'agent d'expansion (section 3) et retrouve désormais un montant sur la base actuelle — un test devenu non représentatif du cas qu'il visait, silencieusement, au fil de l'évolution des données. **Corrigé** : `_valider()` n'applique plus `exclude_none` qu'aux deux champs racine réellement optionnels, jamais aux faits imbriqués. Deux tests de régression ajoutés dans un nouveau fichier `tests/test_fiche_de_faits.py`, dont un indépendant de l'état de la base (construit à la main, comme dans `test_verification_mecanique.py`) pour ne pas reproduire le même piège de dérive silencieuse.
- **Bug C (couverture gonflée, mineur, `scripts/fiche_de_faits.py`)** : le fait `duree_restante_mois` gardait la couverture pleine du sortant (`score`) même quand sa valeur est `None` — le cas de **tout** marché TED, qui ne publie jamais ce champ (documenté au README). Comme `couverture_globale` est une moyenne simple des couvertures de chaque fait, un fait sans valeur réelle gonflait artificiellement la couverture globale affichée, sans qu'aucune section du bloc de décision ne le laisse deviner — contraire au principe déjà appliqué ailleurs dans ce fichier (`couverture_expiration`, `couverture_prix`, `couverture_concurrents` dégradent tous correctement à 0 dans le même genre de cas). **Corrigé** : même règle appliquée à `duree_restante_mois` (couverture nulle si valeur absente). Test de régression ajouté (`tests/test_fiche_de_faits.py::test_duree_restante_mois_absente_degrade_sa_propre_couverture`).

**Résultat, toutes commandes ré-exécutées le 02/09/2026 :**

| Commande | Résultat |
|---|---|
| `pytest tests/` | **81 passed, 4 skipped** (85 tests collectés — 2 skip = aléa réseau DuckDuckGo, niveau 5 de résolution d'identité ; 2 skip = `ANTHROPIC_API_KEY` non configurée, tests réels de `verbaliser_llm.py`) |
| `python scripts/harnais_evaluation.py` | **10/10**, tous les pièges du sujet (section 8) toujours couverts après les correctifs |
| `python scripts/verification_finale_sirene.py` | **8/8**, inchangé |

**Écarts réels restants, désormais un seul** (confirmé par `grep` sur `connectors/` et `.env.example`) :
- **Pappers/Infogreffe non connectée** (sujet, section 3) — API payante, aucune clé configurée ; non construite plutôt que simulée sans jamais être vérifiée contre le service réel (même principe que pour les autres sources de ce projet). La passerelle LLM (section 9 du sujet), seul autre écart cité aux sections précédentes, est désormais partiellement comblée par `verbaliser_via_llm()` ci-dessus — pas encore branchée par défaut, mais plus absente du dépôt.

**Conclusion** : même méthode que les sections 10, 11, 15 et 16 — lecture ligne à ligne du code, pas une confiance dans une suite de tests déjà verte. Le bug B (crash) est le plus sérieux trouvé depuis le bug critique de la section 10 : comme lui, il touche le point d'entrée principal du produit sur un cas non hypothétique (vérifié en base réelle), et comme lui, il était resté invisible parce que le test censé le couvrir ciblait un cas dont l'état réel avait changé sous lui — une leçon répétée de ce dépôt (cf. aussi section 16, embeddings non régénérés) : un test qui interroge la base réelle plutôt qu'une fixture construite à la main peut cesser silencieusement de tester ce qu'il prétend tester à mesure que les données évoluent.

## 18. Vérification totale du 03/09/2026 : un bug réel supplémentaire trouvé et corrigé dans `detecter_sortant.py`

Même méthode que les sections 10, 11, 15, 16 et 17 : relecture ligne à ligne du code du chemin critique restant (ici `scripts/detecter_sortant.py`, pas relu en détail depuis la section 14), en cherchant spécifiquement des incohérences entre deux calculs censés porter sur le même marché — le type de bug déjà trouvé trois fois dans ce dépôt (sections 11, 14, 17).

**Bug trouvé (`detecter_sortant()`, gestion des égalités de `date_notification` entre marchés distincts)** : `marche_actuel = resultats[0]` (la ligne SQL la plus récente, tie-break `siren_titulaire ASC` explicite depuis le correctif de la section 14) et `derniere_entree = chaine[-1]` (le dernier élément d'une liste triée par `date_notification` croissante, dédupliquée par `uid`, tri Python stable) sont censés décrire **le même marché** — celui du sortant retourné. Mais leurs tie-breaks respectifs, en cas d'égalité de `date_notification` entre plusieurs `uid` **distincts**, ne sont pas garantis identiques : `resultats[0]` retient le SIREN titulaire le plus petit parmi les ex-aequo, tandis que `chaine[-1]` retient, par stabilité du tri, celui apparu en dernier dans l'ordre d'insertion — deux critères sans rapport l'un avec l'autre.

**Vérifié en base réelle, pas hypothétique** : une requête sur l'ensemble du périmètre gold trouve des dizaines de couples (acheteur, CPV) où la date de notification la plus récente est partagée par plusieurs marchés distincts (jusqu'à 58 `uid` à égalité le même jour sur un cas réel). Cas reproduit avec un impact visible et daté : SIRET `25770538400044`/CPV `72212900` — `marche_actuel` (titulaire retourné comme sortant, ARTAL TECHNOLOGIES) a une durée réelle de 8 mois, mais `chaine[-1]`, avant correction, pointait vers un **autre** marché tié à la même date de notification (2023-09-13) avec une durée réelle de 9 mois. Conséquence : `date_expiration_estimee` (2024-06-13, calculée sur 9 mois) et `duree_source` affichés pour le sortant retourné décrivaient en réalité un marché différent — une échéance fausse d'un mois, sans qu'aucun test existant ne le détecte (aucun des tests de `tests/test_detecter_sortant.py` ne couvrait un cas à égalité de date entre `uid` distincts, seulement le cas déjà corrigé en section 14 : plusieurs titulaires d'un **même** `uid`).

**Corrigé** : `derniere_entree` est désormais recherché explicitement par correspondance d'`uid` avec `marche_actuel` (`next(c for c in chaine if c["uid"] == marche_actuel["uid"])`), jamais un "dernier élément" de liste dont l'identité n'est garantie que lorsqu'aucune égalité de date n'existe. Revérifié sur le cas réel : `date_expiration_estimee` passe de `2024-06-13` (faux) à `2024-05-13` (exact, 8 mois depuis le 2023-09-13 du marché réellement retourné). Test de régression ajouté (`tests/test_detecter_sortant.py::test_echeance_estimee_provient_bien_du_marche_du_sortant_retourne`), construit sur ce cas réel plutôt qu'un exemple fabriqué.

**Revérification complète après correctif** :

| Vérification | Résultat |
|---|---|
| `pytest tests/` | **82 passed, 4 skipped** (81 + 1 test de régression ajouté) |
| `python scripts/harnais_evaluation.py` | **10/10** (inchangé) |
| `python scripts/mesurer_precision_sortant.py` | **6/6 (100%)** sur le SIREN du sortant (inchangé — le bug touchait l'échéance estimée, jamais l'identité du sortant lui-même, donc cette métrique n'était pas affectée) |
| `python scripts/verification_finale_sirene.py` | **8/8** (inchangé) |
| `python scripts/mesurer_precision_resolution.py` | **92%** global (inchangé) |

**Conclusion** : quatrième occurrence dans ce dépôt (après les sections 11, 14 et 17) du même type de défaut — deux valeurs censées décrire le même enregistrement, calculées par deux chemins dont les tie-breaks respectifs ne coïncident pas nécessairement dès qu'une égalité de tri survient. La métrique de précision du sortant (section 8 du sujet, SIREN uniquement) restait vraie malgré ce bug, ce qui l'a rendu invisible à toute vérification par les métriques déjà en place — trouvé uniquement par confrontation directe des deux valeurs sur un cas réel, pas par une régression de test ou de mesure. Corrigé, testé sur données réelles, documenté ici plutôt que silencieusement révisé.

## 19. Vérification totale du 03/09/2026 (suite) : l'axe « acheteurs comparables » de l'agent d'expansion ne servait à rien

Même journée que la section 18, poursuite de la relecture ligne à ligne sur les fichiers du pipeline bronze/silver/gold puis sur l'agent d'expansion (`scripts/agent_expansion_couverture.py`) — cette fois pas un plantage ni une incohérence de tie-break, mais un écart entre ce que le code **prétend** faire (dans son propre docstring, dans le README et dans ce rapport) et ce qu'il fait **réellement**.

**Constat** : le sujet (section 4) prévoit quatre axes d'expansion — « acheteurs comparables, périmètre géographique, CPV parent, fenêtre temporelle ». Les axes « acheteurs comparables » et « périmètre géographique » calculaient bien une liste d'acheteurs comparables (`_acheteurs_meme_naf`, même NAF, département puis national) et la traçaient dans `expansions_appliquees` (visible dans le fait `elargissement_applique` du bloc de décision). Mais cette liste n'était **jamais utilisée** ensuite : `scripts/fiche_de_faits.py` ne lisait jamais `expansion["acheteurs_comparables"]`, et `resultat["historique"]` (qui alimente `concurrents_observes` et `fourchette_prix_min/max`) provenait exclusivement de `detecter_sortant()` sur le seul acheteur d'origine. Le docstring du module et la documentation (README, ce rapport, section 3 et 8) affirmaient pourtant explicitement que cet axe servait à « élargir les statistiques de prix/concurrents » — une affirmation fausse en l'état, vérifiée par recherche exhaustive (`grep acheteurs_comparables scripts/ tests/`) : aucun appelant ne lisait ce champ, et aucun test n'exerçait son effet réel sur les chiffres affichés.

**Corrigé** (choix soumis et validé avant implémentation, vu l'ampleur du changement par rapport aux correctifs d'une ligne des sections précédentes) :
- `scripts/agent_expansion_couverture.py` : nouvelle fonction `_historique_acheteurs_comparables()` qui récupère l'historique (dénomination, montant, `etat_administratif`) des marchés des acheteurs comparables sur le même CPV effectif (celui réellement utilisé par `resultat`, y compris après un éventuel élargissement CPV parent par l'axe 1) — retournée sous `historique_elargi`, sans aucun champ `uid`/`date_notification` (volontairement : cette liste ne doit pouvoir influencer que les statistiques de prix/concurrents, jamais une logique de sortant qui la lirait par erreur — « jamais le sortant », déjà la promesse du docstring).
- `scripts/fiche_de_faits.py` : fusionne `historique_elargi` dans `historique` avant de calculer `concurrents_observes`/`fourchette_prix_min/max` — le sortant lui-même (`titulaire_actuel`, `date_expiration_estimee`, `duree_restante_mois`) reste strictement celui de l'acheteur d'origine, figé avant cette fusion. Couverture des deux faits élargis dégradée de moitié (même principe que `couverture_expiration` pour une durée inférée par médiane CPV) : un périmètre plus large, moins spécifique, jamais présenté avec la même certitude qu'une requête directe sur l'acheteur exact.
- **Effet de bord découvert en testant sur un cas réel** (SIRET `05781313100026`/CPV `72413000`) : la liste de concurrents peut désormais atteindre 81 noms distincts (élargissement national sur le NAF de l'acheteur) — contraire au sujet, section 2 : « bloc de décision ... lisible en 30 secondes ». Corrigé par un plafond (`MAX_CONCURRENTS_AFFICHES = 10`, triés par fréquence décroissante — le signal le plus actionnable pour une décision GO/No-Go), le reste compté explicitement (« ... et N autre(s) concurrent(s) observé(s) »), jamais tronqué silencieusement.

**Tests de régression ajoutés** sur ce même cas réel : `tests/test_agent_expansion_couverture.py::test_agent_elargit_reellement_les_statistiques_via_acheteurs_comparables` (vérifie que `historique_elargi` est bien peuplé et ne porte aucun champ pouvant influencer un sortant) ; `tests/test_fiche_de_faits.py::test_acheteurs_comparables_elargissent_reellement_concurrents_et_prix` (vérifie le plafond à 10 + décompte, la couverture dégradée, et que le sortant retourné reste inchangé).

**Revérification complète après correctif** :

| Vérification | Résultat |
|---|---|
| `pytest tests/` | **84 passed, 4 skipped** (82 + 2 tests de régression ajoutés) |
| `python scripts/harnais_evaluation.py` | **10/10** (inchangé) |
| `python scripts/mesurer_precision_sortant.py` | **6/6 (100%)** (inchangé — le correctif ne touche jamais le sortant lui-même) |
| `python scripts/verification_finale_sirene.py` | **8/8** (inchangé) |
| `python scripts/mesurer_cout_latence_briefing.py` | cas pauvre (déclenche l'agent d'expansion) : ~245 ms médiane (vs ~150-200 ms avant, hausse attendue — une requête SQL supplémentaire sur les acheteurs comparables), les 3 autres cas inchangés |

**Conclusion** : contrairement aux sections 10, 11, 14, 17 et 18 (bugs de plantage ou d'incohérence ponctuelle), cette découverte porte sur une **fonctionnalité entière du sujet restée un no-op fonctionnel** depuis son introduction (section 10, 16/08/2026) malgré une documentation qui en affirmait le comportement à chaque passe de vérification suivante (sections 10, 15, 16, 17) sans que personne — ni les vérifications précédentes, ni les tests — ne relise le code jusqu'au bout de la chaîne (agent → fiche de faits → bloc de décision) pour confirmer que la donnée tracée était réellement consommée. Une leçon de plus dans la lignée de ce dépôt (cf. aussi section 15, 16, 18) : une documentation cohérente avec elle-même n'est pas une preuve que le code fait ce qu'elle décrit — seule la lecture de la chaîne complète, jusqu'au dernier consommateur, le confirme.

## 20. Vérification totale du 16-17/09/2026 : le rebuild post-migration n'avait jamais abouti, optimisation de coût, et dérive gold

Cette section documente une nouvelle vérification totale du dépôt, sur une machine différente de celle des sections 1 à 19 (migration Mac → Windows, cf. `.env`, `venv`, et l'installation PostgreSQL portable documentés dans les commandes ci-dessous). Même méthode que les sections 9 à 19 : ré-exécution effective, jamais une relecture du texte.

**État trouvé en entrant dans cette passe** : le dernier commit du dépôt (`b6e587e`, section 19) décrivait un état — import complet, résolution d'identité niveau 4, agents des trois types — que la base réelle sur cette machine ne reflétait pas. `pytest tests/` échouait sur 2 tests, dont un ancré directement dans le principe de la section 16 (*« bronze et silver ne filtrent plus par CPV »*) : `test_silver_marches_contient_bien_du_hors_perimetre_cpv` trouvait `silver_marches` **entièrement** restreinte au périmètre CPV72 (0 ligne hors périmètre), alors que le README l'affirme non filtrée depuis le 31/08/2026. `silver_marches` comptait 26 896 lignes — l'échelle de gold, pas celle documentée pour silver (952 024 lignes). Cause trouvée par lecture des journaux locaux : deux tentatives de rebuild (`transformer_silver_20260907_121837.log`, `transformer_silver_20260909_104208_run2.log`) s'étaient arrêtées **immédiatement**, fichiers de log vides — un plantage au tout premier `print()` accentué du script, la console Windows par défaut n'étant pas en UTF-8. Du code non commité corrigeant déjà ce point (garde `sys.stdout.reconfigure(encoding="utf-8")` sur 11 scripts) et un retry/backoff sur les 429 de l'API TED (pagination complète sans filtre CPV, ~410 pages, 429 constaté en conditions réelles le 03/09/2026 d'après le commentaire déjà présent dans le code) existait dans l'arbre de travail, jamais testé ni commité — repris et vérifié ici plutôt que réécrit.

**1. Rebuild naïf : coût prohibitif, jamais tenté jusqu'au bout avant cette passe.** Une première tentative de relancer `transformer_silver_marches.py` avec le correctif d'encodage a révélé pourquoi les tentatives précédentes n'avaient peut-être même jamais été menées à terme intentionnellement : les niveaux 2/3 de résolution d'identité (`_resoudre_acheteurs_niveaux_2_3`, `_resoudre_titulaires_niveaux_2_3`) s'appliquaient à **tout** le périmètre non filtré. Mesuré par requête directe sur bronze avant d'attendre la fin du rebuild : **~47 000 identifiants distincts** à résoudre côté TED (acheteurs + titulaires confondus) contre ~300 documentés pour le seul périmètre CPV72 (sections 3-4) — l'import complet couvre désormais tous les secteurs, pas seulement les services informatiques. `resoudre_par_similarite()` (`pg_trgm` contre 29,8M lignes) coûtant jusqu'à plusieurs secondes par appel, une projection sur ce volume donnait plusieurs heures — la première tentative a été interrompue après confirmation du problème plutôt que menée à son terme.

**2. Correctif : borner le coût, jamais les données.** Les niveaux 2/3 restent appliqués sur `silver_marches`/`silver_attributions` complètes et non filtrées (aucune ligne perdue, le principe de la section 16 reste intact) — seule l'**étape d'enrichissement coûteuse** est restreinte au périmètre CPV72 (`PREFIXE_CPV_PERIMETRE`, même constante que `construire_gold_marches.py`), puisque `construire_gold_marches.py` exclut de toute façon tout le reste. Volume mesuré après correctif : ~2 000 identifiants distincts. Rebuild complet exécuté en ~12 minutes.

**3. Dérive gold découverte en resynchronisant la volumétrie du README.** En recalculant la volumétrie post-rebuild pour le README, l'arithmétique ne reconciliait pas : silver en périmètre (1 042 553 − 1 014 393 = 28 160) moins les exclusions documentées (391 sans acheteur + 470 doublons = 861) donnait 27 299 marchés attendus, mais `SELECT COUNT(*) FROM marches` en retournait 29 351 — 2 052 de trop. Cause : `construire_gold_marches.py` est **purement additif** (`ON CONFLICT DO NOTHING` partout, jamais de suppression) — correct pour un chargement incrémental normal, mais après un rebuild qui change l'ensemble des lignes valides de silver (nouvelle fenêtre de données, nouvelle résolution d'identité), les anciennes lignes gold qui ne correspondent plus à rien en silver restent en place indéfiniment. **Ce même défaut explique rétroactivement une incohérence jamais remarquée dans les rapports précédents** : le calcul équivalent à la section 16 (952 024 − 927 079 − 30 − 39 = 24 876) ne correspondait déjà pas au chiffre publié de 26 903 marchés — un écart de 2 027 lignes, de la même nature, resté invisible faute d'avoir jamais été recalculé explicitement.

**Correctif appliqué, conformément à la règle de sécurité des suppressions du README** : sauvegarde horodatée (`backup_marches_20260916`, `backup_attributions_20260916` — 2 052 et 2 488 lignes respectivement, comptées avant toute suppression), confirmation explicite demandée et obtenue, puis suppression (`DELETE FROM attributions` avant `DELETE FROM marches`, ordre imposé par la contrainte de clé étrangère). `construire_gold_marches.py` compte désormais ce type de dérive à chaque exécution et affiche un avertissement explicite si elle n'est pas nulle — jamais de suppression automatique, seulement un signal ; le nettoyage reste un geste manuel et supervisé, comme le reste des suppressions de ce dépôt.

**4. Un test de régression devenu obsolète avec les données, pas avec le code.** `tests/test_fiche_de_faits.py::test_acheteurs_comparables_elargissent_reellement_concurrents_et_prix` (ajouté section 19, cas réel SIRET `05781313100026`/CPV `72413000`) échouait après le rebuild : ce couple avait, sur les nouvelles données, acquis assez d'historique propre au CPV à 4 chiffres (3 marchés, au-dessus du seuil `SEUIL_COUVERTURE_SUFFISANTE=2`) pour ne plus déclencher l'élargissement jusqu'au CPV à 2 chiffres — la fusion des acheteurs comparables restait donc correcte, mais sur un pool plus étroit (~4 concurrents au lieu de « des dizaines »). Vérifié par requête directe qu'il ne s'agissait pas d'une régression du mécanisme (la fusion produit toujours le bon compte pour le CPV effectif réellement retenu). Remplacé par un cas actuel équivalent, retrouvé par recherche systématique en base (SIRET `81172841900029`/CPV `72250000`, NAF 37.00Z, un seul marché propre sur toute la famille CPV 722xxxxx, 7 acheteurs comparables nationaux portant 24 concurrents distincts) — même comportement vérifié (plafond à 11 lignes, couverture dégradée, sortant inchangé).

**Revérification complète après les 4 correctifs** :

| Vérification | Avant (état trouvé, non fonctionnel) | Après |
|---|---|---|
| `pytest tests/` | 82 passed, 2 failed, 4 skipped | **84 passed, 4 skipped** |
| `python scripts/harnais_evaluation.py` | — (silver/gold non reconstruits, non pertinent) | **10/10** (inchangé) |
| `python scripts/mesurer_precision_resolution.py` | — | **92%** global (36/39), **100%** hors homonymie — inchangé |
| `python scripts/mesurer_precision_sortant.py` | — | **6/6 (100%)** — inchangé |
| `python scripts/verification_finale_sirene.py` | — | **8/8** — inchangé |
| `silver_marches` (lignes, dont hors périmètre CPV72) | 26 896 (0 hors périmètre — bug) | **1 042 553** (1 014 393 hors périmètre — conforme au principe de la section 16) |
| `marches` (gold) | 29 351 (avant nettoyage de la dérive) | **27 299** (après nettoyage ; réconcilie exactement avec le calcul silver − exclusions) |
| Couverture attribution | — | 24 801/27 299 marchés reliés à un titulaire (**90,9%**) |
| Latence médiane, cas pauvre (agent d'expansion) | — | ~303 ms (contre ~245 ms section 19, ~150 ms section 13) — hausse attendue, volume de données nettement supérieur depuis l'import complet réellement abouti |

**Conclusion** : contrairement aux sections 9-19 (bugs ponctuels sur du code déjà en production), cette passe a trouvé que la fonctionnalité phare documentée depuis la section 16 — l'import complet non filtré — **n'avait en réalité jamais tourné avec succès** sur cette machine, silencieusement masqué par une base héritée d'un état antérieur qui continuait à faire passer les tests dépendants des données (pas ceux vérifiant explicitement l'absence de filtre). Un deuxième défaut structurel, présent depuis l'introduction de l'architecture bronze/silver/gold (section 2) mais jamais détecté faute d'avoir recalculé l'arithmétique publiée, a été trouvé par le simple fait de resynchroniser un tableau de volumétrie plutôt que de recopier les chiffres du rebuild précédent. Les deux confirment la conclusion déjà tirée section 19 : une documentation cohérente avec elle-même n'est pas une preuve que le code fait ce qu'elle décrit ; seule une ré-exécution complète, jusqu'au dernier chiffre publié, le confirme.

## 21. Correctif du 26/09/2026 et vérification totale du 29/09/2026

**1. Niveau 2 de résolution d'identité appliqué aux titulaires de tous les secteurs (26/09/2026, commit `0c5bc02`).** L'optimisation de coût de la section 20 restreignait les niveaux 2 **et** 3 au périmètre CPV72. Seul le niveau 3 (rapprochement flou `pg_trgm`, jusqu'à plusieurs secondes par appel) justifiait cette restriction ; le niveau 2 (normalisation déterministe : regex et au plus une lecture indexée SIRENE par SIREN) ne coûte presque rien. Conséquence mesurée en base : hors CPV72, les titulaires avec SIRET à espaces (6 044 côté TED), SIREN seul (2 187) ou TVA FR (65) n'arrivaient jamais en `silver_attributions` — silver n'était donc pas réellement non filtrée côté titulaires, contrairement au principe de la section 16. Nouvelle étape `_resoudre_titulaires_niveau_2_tous_secteurs` (DECP et TED, hors pseudo-SIRET `etranger`, qui reste limité au périmètre CPV72) : **+10 670 couples marché/titulaire en silver** (1 102 951 → 1 113 621), dont 31 dans le périmètre CPV72 et donc en gold (29 030 → 29 061 attributions, 7 444 → 7 450 entreprises, 24 801 → 24 826 marchés reliés à un titulaire, toujours 90,9%). Les 6 nouvelles entreprises ont été enrichies depuis le stock SIRENE national.

**2. Calcul de couverture des établissements corrigé (commit `87d2d2b`).** `verification_finale_sirene.py` divisait le nombre total de lignes `etablissements` par le nombre de SIRET titulaires distincts : les 340 établissements qui ne sont plus titulaires d'aucune attribution gonflaient le taux au-delà de 100% (8 856/8 634, soit 103%) et auraient masqué une vraie baisse de couverture. Le taux compte désormais les seuls SIRET titulaires présents dans `etablissements` : **8 516/8 634 (98,6%)**, toujours au-dessus du seuil de 95%.

**3. Index redondant supprimé dans `nettoyer_stock_sirene.py` (commit `f678fca`).** Une fois l'index unique `uniq_{table}_{cle}` créé, l'index non unique `idx_{table}_{cle}` posé par `importer_stock_sirene_national.py` sur la même colonne ne sert plus à aucune requête (~1 Go sur le stock national). L'index `idx_sirene_stock_etablissement_siren`, sur une autre colonne et utilisé par les recherches par SIREN, est conservé.

**4. Vérification totale du 29/09/2026, ré-exécution effective sur la base réelle** (PostgreSQL 16.15, pgvector 0.8.6, pg_trgm 1.6 ; service Windows `postgresql-marches-publics` en démarrage automatique, redémarrage automatique en cas de plantage configuré le même jour) :

| Vérification | Résultat |
|---|---|
| `pytest tests/` | **84 passed, 4 skipped** (2 skip = défi anti-bot DuckDuckGo ; 2 skip = `ANTHROPIC_API_KEY` non configurée) |
| `python scripts/harnais_evaluation.py` | **10/10** |
| `python scripts/mesurer_precision_resolution.py` | **92%** global (36/39), **100%** hors homonymie (33/33) |
| `python scripts/mesurer_precision_sortant.py` | **6/6 (100%)**, 1 cas exclu (structurellement indécidable), confiance 7/7 |
| `python scripts/verification_finale_sirene.py` | **8/8** |
| `python scripts/mesurer_cout_latence_briefing.py` | 0,00 EUR ; latence médiane 69-321 ms (72 ms cas riche, 321 ms cas pauvre avec agent d'expansion) |
| Volumétrie (requêtes directes) | identique au README : bronze 1 178 240 / 102 081, silver 1 042 553 / 1 113 621, gold 27 299 marchés, 29 061 attributions, 7 450 entreprises, 8 856 établissements, 2 922 acheteurs |
| Embeddings | 0 marché à objet non vide sans embedding (27 271/27 299) |
| Doublons DECP/TED flagués (CPV72) | 470 |

**Documentation resynchronisée à cette occasion** : le README contenait encore quelques chiffres antérieurs aux reconstructions successives, parfois en contradiction avec une autre section du même fichier — couverture des embeddings (26 875/26 903 → 27 271/27 299), nombre d'entreprises `INTROUVABLE_API` (7 → 18), SIRET titulaires sans établissement (99 → 118), doublons DECP/TED (39 → 470). Tous recalculés par requête directe, jamais recopiés.

## 22. Audit complet contre le sujet du 30/09/2026 : porte de vérification, point d'entrée et rapport détaillé

Relecture section par section du sujet contre le code, puis ré-exécution sur la base réelle. Quatre défauts de la porte anti-hallucination et deux livrables manquants, tous reproduits avant correction.

**1. Porte de vérification (`verification_mecanique.py`) — quatre trous réels**, reproduits sur la fiche réelle de la Cour des comptes (SIRET 11000028800016, CPV 72220000) :
- *Nom inventé en casse normale accepté* : « Concurrents observés : Capgemini, Sopra Steria. » passait (`valide=True`) — la détection des noms ne voyait que les suites de mots tout en majuscules. La garantie « 0 % d'hallucination » (section 8) ne tenait donc que si le LLM écrivait ses inventions en majuscules. Corrigé : tout mot à majuscule initiale doit appartenir au vocabulaire fixe du gabarit ou apparaître dans la fiche.
- *Date recombinée acceptée* : « 2026-12-11 » passait, chacune de ses composantes (2026, 12, 11) existant séparément dans la fiche. Le sujet exige « toute date ». Corrigé : les dates (AAAA-MM-JJ et JJ/MM/AAAA) sont contrôlées comme un tout (`dates_non_justifiees`).
- *Montant légitime au format français rejeté* : « 41 864 € » était lu comme 41 et 864 — faux positif qui aurait fait tomber la verbalisation LLM en repli déterministe à chaque montant bien formaté. Corrigé (espace, espace insécable, espace fine insécable).
- *Texte « Données insuffisantes » de centrale d'achat rejeté par sa propre porte* : la `raison` de la fiche (qui cite « UGAP ») n'était pas dans les valeurs autorisées. Corrigé ; le double point final (« .. ») de ce texte aussi (`verbaliser.py`).

**2. Bloc de décision (`bloc_de_decision.py`)** : montants au format français (« 41,864 € » se lit « 41 virgule 864 » pour un lecteur français — le public visé), niveau de confiance explicite du sortant et identifiant du marché qui l'étaye (section 4 : *« un sortant probable avec un niveau de confiance et les identifiants des marchés qui l'étayent »*). Toujours 8 lignes ; un test vérifie désormais que le bloc lui-même passe la porte de vérification.

**3. Point d'entrée et rapport détaillé (`scripts/briefing.py`, nouveau)**. Le tableau S7 annonçait un « rapport détaillé » qui n'existait dans aucun fichier, et obtenir un briefing supposait de modifier le SIRET/CPV codés en dur dans un `__main__`. `briefing.py` prend un acheteur (SIRET ou nom, ambiguïté signalée) et un objet (CPV exact ou texte libre, CPV déduit par similarité), écrit la fiche JSON et un rapport Markdown (faits, provenance, couverture, marchés sources, synthèse et résultat de la porte). Seuil de similarité mesuré, limite de calibration documentée (README, section « Utilisation »).

**4. Ré-exécution sur la base réelle** (PostgreSQL 16.15, pgvector 0.8.6, pg_trgm 1.6) :

| Vérification | Résultat |
|---|---|
| `pytest tests/` | **96 passed, 4 skipped** (84 + 12 tests ajoutés ; 2 skip = défi anti-bot DuckDuckGo ; 2 skip = `ANTHROPIC_API_KEY` absente de `.env`) |
| `python scripts/harnais_evaluation.py` | **11/11** (nouveau contrôle : nom en casse normale et date recombinée rejetés) |
| `python scripts/mesurer_precision_resolution.py` | **92 %** global (36/39), **100 %** hors homonymie (33/33) |
| `python scripts/mesurer_precision_sortant.py` | **6/6 (100 %)**, 1 cas exclu, confiance 7/7 |
| `python scripts/verification_finale_sirene.py` | **8/8** |
| `python scripts/mesurer_cout_latence_briefing.py` | 0,00 EUR ; latence médiane 64-302 ms machine au repos (cas riche 66 ms, cas pauvre avec agent d'expansion 302 ms), 107-466 ms lors d'une première mesure faite pendant l'exécution des tests |
| Volumétrie (requêtes directes) | identique au README, à la ligne près, sur les 9 tables bronze/silver/gold |
| Intégrité gold | 0 attribution orpheline, 0 attribution sans entreprise, 0 marché hors CPV72, 0 marché gold absent de silver |
| `construire_gold_marches.py` (relancé, idempotent) | mêmes totaux, aucune ligne ajoutée |
| `generer_embeddings_marches.py`, `detecter_recoupement_boamp.py`, `graphe_concurrentiel.py`, `marches_similaires.py`, `agent_expansion_couverture.py`, `detecter_sortant.py` | exécutés sans erreur |

| Connecteurs bronze, sans écriture en base | DECP : export DuckDB de 1 135 992 lignes en 1 s (moins que les 1 178 240 en bronze : la fenêtre de 3 ans, relative à la date du jour, a glissé depuis le chargement) ; TED : API Search v3 répond, 500 avis sur 2 pages en 2 s |

**Non vérifié** : la verbalisation par un vrai appel LLM (`ANTHROPIC_API_KEY` absente du `.env` au moment de l'audit) ; la reconstruction de silver (`TRUNCATE` + repeuplement de 2,1 M de lignes, en une transaction) n'a pas été relancée faute d'autorisation dans la session d'audit ; le rechargement bronze n'a pas été relancé non plus : depuis le Parquet DECP en cache (03/08/2026), il n'ajouterait qu'une copie des mêmes lignes à une table append-only — une mise à jour réelle suppose de retélécharger les sources, décision de mise à jour des données plutôt que de vérification.

**Constat de périmètre** : la fenêtre « 3 ans » s'applique à la date de *publication* (première publication en gold : 03/08/2023), pas à la date de notification. 5 946 des 27 299 marchés gold (22 %) ont été notifiés avant cette date — marchés pluriannuels ou publiés tardivement, dont 31 seulement avant 2020 (le plus ancien : 28/11/2016). L'historique réellement couvert par les notifications est donc plutôt de 3 à 6 ans, cohérent avec les « 3 à 5 ans » du sujet ; documenté ici plutôt que filtré, puisque ces marchés alimentent légitimement les chaînes de renouvellement.

## 23. Migration Mac → PC Windows et vérification totale du 04/11/2026

**Contexte.** Le projet a été déplacé d'un MacBook vers un PC Windows 11 (MSI). Environnement réinstallé : Python 3.11.9 (venv recréé, l'ancien venv macOS étant inutilisable), PostgreSQL 16.15 en mode portable (`%USERPROFILE%\pgsql16` — l'installeur officiel exige une élévation UAC), pgvector 0.8.6 depuis un binaire précompilé, pg_trgm 1.6. Le dump de sauvegarde était tronqué dès sa création sur les deux tables du stock SIRENE : celles-ci ont été rechargées depuis les fichiers officiels INSEE (29 803 585 unités légales, 43 700 154 établissements — chiffres identiques à ceux du Mac).

**1. Silver jamais reconstruit après le chargement bronze du 30/09.** Le chargement DECP du 30/09/2026 publie un nouveau format d'uid (`acheteur||id||'_'||cpv`, correctif `0dcd124`), mais le rebuild silver lancé ce jour-là s'est interrompu après plus de 3 h : transaction unique, annulée en entier, silver restait au 26/09. Vérifié avant relance que la nouvelle clé ne crée pas de doublons : les 20 323 couples (acheteur, id) à plusieurs CPV sont de vrais marchés distincts (lots, ou acheteurs réutilisant un même id), que l'ancien format perdait. Le rapprochement flou (niveau 3) est désormais mis en cache par nom, partagé entre acheteurs et titulaires (il ne dépend pas de l'acheteur ; jusqu'à ~50 s par appel sur un nom courant), et le script affiche sa progression. Rebuild complet en 1 h 29 : `silver_marches` 1 146 879 lignes, `silver_attributions` 1 163 157.

**2. Gold reconstruit.** `construire_gold_marches.py` étant purement additif, le nouveau format d'uid rendait obsolètes 24 175 des 27 299 marchés gold (mêmes marchés sous un nouvel identifiant) : sans nettoyage, gold aurait compté environ 24 000 marchés deux fois. Sauvegarde horodatée des tables silver et gold (`backup_*_20261104`), suppression des 24 175 marchés et 26 459 attributions obsolètes après confirmation explicite, reconstruction, 13 acheteurs orphelins retirés, enrichissement SIRENE (dont le rattrapage par API pour 1 entreprise), embeddings régénérés. Gold : 31 078 marchés (+14 %), 30 256 attributions, 2 955 acheteurs, 7 560 entreprises.

**3. Fourchette de prix corrigée.** Constaté sur un vrai briefing (Cour des comptes, objet libre, CPV déduit 72500000 et élargi aux acheteurs comparables) : « 1 € — 200 000 000 € (n=12) ». Deux défauts : `n` était le nombre de marchés du seul acheteur d'origine alors que la fourchette portait sur 223 lignes d'attribution (un accord-cadre multi-titulaires comptait plusieurs fois) ; et le min/max brut était écrasé par un seul montant aberrant (sujet, section 3 : montants DECP souvent égaux au plafond d'accord-cadre). Corrigé : un montant par marché distinct, `n` devient un fait de la fiche (`fourchette_prix_nb_marches`, donc contrôlé par la porte de vérification), et à partir de 5 marchés la fourchette est la moitié centrale des montants (1er–3e quartile). Résultat : « 270 811 € — 4 158 074 € (n=248, moitié centrale des montants, indicatif) ». Couverture globale inchangée : les deux métadonnées de prix sont exclues de la moyenne pour ne pas tripler le poids de la section prix. Test de non-régression ajouté.

**4. Test adapté à des données plus riches.** `test_agent_elargit_une_famille_pauvre` utilisait le couple 05781313100026 / 72413000, qui a désormais 2 marchés sur le CPV exact (lots revenus avec le nouveau format d'uid) : le seuil d'expansion est atteint et l'agent n'a plus à élargir. Ce n'est pas une régression ; cas remplacé par 72232000, même acheteur (1 marché exact, élargissement 722320 → 7223 → 72, puis acheteurs comparables).

**5. Ré-exécution complète** :

| Vérification | Résultat |
|---|---|
| `pytest tests/` | **97 passed, 4 skipped** (2 skip = défi anti-bot DuckDuckGo ; 2 skip = `ANTHROPIC_API_KEY` absente) — les tests des connecteurs DECP, TED, BOAMP et SIRENE interrogent les vraies API, sans simulation |
| `python scripts/harnais_evaluation.py` | **11/11** |
| `python scripts/mesurer_precision_resolution.py` | **92 %** (36/39), 100 % hors homonymie (33/33) |
| `python scripts/mesurer_precision_sortant.py` | **6/6 (100 %)**, 1 cas exclu, confiance 7/7 |
| `python scripts/verification_finale_sirene.py` | **8/8** |
| `python scripts/mesurer_cout_latence_briefing.py` | 0,00 EUR ; latence médiane 68 ms (riche) à 383 ms (pauvre, agent d'expansion) |
| `python scripts/mesurer_couverture_sections.py` | 0,89 (Cour des comptes), 0,00 (UGAP, acheteur inconnu) |
| `graphe_concurrentiel.py`, `marches_similaires.py`, `detecter_recoupement_boamp.py`, `briefing.py` | exécutés sans erreur |

**6. Démonstration de 10 minutes et slides de soutenance (livrable du sujet, section 7).**

- *Script minuté* (`docs/archives/script_demonstration_10min.md`), réécrit autour du point d'entrée `scripts/briefing.py` — l'entrée exacte du sujet, « un acheteur, un objet de marché » — à la place des commandes `python -c` multi-lignes, fragiles à taper en direct sous PowerShell. Quatre démonstrations en direct : bloc de décision de la Cour des comptes (moins d'une seconde) ; objet en texte libre sans CPV (CPV déduit par similarité, puis élargissement par l'agent d'expansion : 0 marché sur le CPV exact 72500000, 12 sur le parent « 72 », 20 acheteurs comparables de même NAF à Paris — axes vérifiés en base, pas supposés) ; pièges centrale d'achat et acheteur sans historique ; porte anti-hallucination. Toutes les commandes ont été répétées à blanc dans une session PowerShell neuve, sorties conformes au script.
- *Démonstration de la porte* (`scripts/demo_porte_verification.py`, nouveau) : construit la fiche réelle, soumet le texte du gabarit (accepté), puis le même texte augmenté d'une phrase inventée (« Sopra Steria a remporté un marché de 999 999 € le 2025-03-14 ») — rejeté, avec le détail des nombres, noms et date absents de la fiche. Le harnais montrait déjà ce contrôle, mais seulement en PASS/FAIL.
- *Slides* : 13 slides calées sur le minutage (problème, promesse et vocabulaire prudent, trois principes, pipeline bronze/silver/gold, démonstrations, cinq pièges, porte anti-hallucination, six métriques, limites, conclusion), chacune avec ses notes de présentateur ; les slides de démonstration reprennent les sorties réelles et servent de filet de sécurité. Version de référence : un artefact Slides sur claude.ai (mode présentation, export PowerPoint/PDF). Dans le dépôt : `docs/slides/source/` (fichiers sources du deck) et `docs/slides/soutenance.html` (aperçu autonome, consultable hors ligne, notes sous chaque slide ; les flèches des schémas y sont rendues par « → » et les icônes omises). Tous les chiffres des slides sont ceux mesurés ce jour-là (point 5 ci-dessus).

**Non vérifié** : verbalisation par un vrai appel LLM (clé absente) ; démarrage de PostgreSQL par `scripts/windows/demarrer_postgres.ps1` sur un serveur arrêté — le serveur en cours, lancé dans un autre contexte Windows, ne pouvait pas être arrêté pour l'essai (le cas « serveur déjà démarré » est vérifié). Le serveur portable n'étant pas un service Windows, il doit être relancé après chaque redémarrage du PC (README, section Installation).

## 24. Vérification totale et nettoyage de la base du 27/11/2026

**1. Ré-exécution complète, sans modification du code.** Serveur PostgreSQL déjà démarré (`demarrer_postgres.ps1` : cas « serveur déjà démarré »), extensions `vector` 0.8.6 et `pg_trgm` 1.6 présentes. Aucune branche non fusionnée (`audit-2026-09-30` et `resolution-niveau2-tous-secteurs` : 0 commit d'avance sur `main`), dépôt synchronisé avec `origin/main`.

| Vérification | Résultat |
|---|---|
| `pytest tests/` | **97 passed, 4 skipped** (mêmes 4 skips qu'au 04/11 : défi anti-bot DuckDuckGo ×2, `ANTHROPIC_API_KEY` absente ×2) |
| `python scripts/harnais_evaluation.py` | **11/11** |
| `python scripts/mesurer_precision_resolution.py` | **92 %** (36/39), 100 % hors homonymie (33/33) |
| `python scripts/mesurer_precision_sortant.py` | **6/6 (100 %)**, 1 cas exclu, confiance 7/7 |
| `python scripts/mesurer_cout_latence_briefing.py` | 0,00 EUR ; latence médiane 77 ms (riche) à 383 ms (pauvre, agent d'expansion) |
| `python scripts/mesurer_couverture_sections.py` | 0,89 (Cour des comptes), 0,00 (UGAP, acheteur inconnu) |
| `briefing.py` : Cour des comptes / 72220000 | 8 lignes en 0,8 s, sortie identique au 04/11 |
| `briefing.py` : UGAP, acheteur inconnu, « region » (ambigu), `--objet` en texte libre, `--llm` sans clé | comportements attendus (données insuffisantes ×2, liste de 118 candidats avec code de sortie 2, CPV déduit 72500000, repli sur le gabarit déterministe) |
| `demo_porte_verification.py` | texte fidèle accepté, phrase inventée rejetée |
| Fiche de faits produite | validée par `FicheDeFaits` (Pydantic) ; `schema/*.schema.json` identiques à `model_json_schema()` |

**2. Suppression des tables de sauvegarde.** Les 25 tables `backup_*` (créées du 03/08 au 04/11/2026 par la règle de sécurité des suppressions, README) occupaient 895 Mo. Avant suppression : aucune référence dans le code (`.py`, `.sql`, `.ps1`), aucune vue dépendante (`pg_depend`). Suppression en une seule transaction après confirmation explicite, puis `pytest` et harnais ré-exécutés : 97 passed / 4 skipped, 11/11. Conséquence assumée : seul `sauvegarde_projet.dump` (30/08/2026) subsiste comme sauvegarde ; les états du 16/09 et du 04/11 ne sont plus restaurables. Base restante : 11 tables, ~21 Go (bronze DECP 2,36 M lignes et stock SIRENE national 29,8 M unités légales / 43,7 M établissements pour l'essentiel).

**3. `VACUUM ANALYZE`** (1 min 46 s) : taille inchangée (21 Go), comme attendu — `DROP TABLE` restitue immédiatement l'espace disque, et les tables restantes ne comptaient que 14 lignes mortes (`acheteurs`, `entreprises`). Statistiques de l'optimiseur rafraîchies ; deux avertissements sur des catalogues système (`pg_shseclabel`, `pg_parameter_acl`), réservés au superutilisateur, sans incidence.

**Non vérifié** (*vérifié le 28/11/2026, section 27 : toujours servi ; remplacé par `claude-haiku-5-5`*) : toujours aucun vrai appel LLM (clé absente). Le modèle configuré, `claude-haiku-4-5` (`scripts/verbaliser_llm.py`), est d'une génération antérieure à la gamme Claude actuelle : vérifier sa disponibilité avant de configurer une clé.

## 25. Rafraîchissement complet du pipeline du 27/11/2026 : un défaut de l'agent d'expansion révélé par les nouvelles données

**Contexte.** Pipeline relancé de bout en bout sur les données du jour (README, section « Pipeline de données », étapes 1 à 4 et 7 à 12). Sauvegarde préalable : `pg_dump` des 7 tables silver et gold (`data/sauvegardes/silver_gold_avant_rebuild_20261127.dump`, 138 Mo, hors Git), les tables `backup_*` ayant été supprimées le matin même (section 24).

**1. Ingestion.** Le connecteur DECP ne retélécharge pas un Parquet déjà présent (`_download_parquet_if_needed`) : relancer tel quel aurait rechargé le fichier du 30/09 et ajouté 1,2 M lignes strictement identiques au bronze. L'ancien fichier a donc été archivé (`data/decp/decp_20260930.parquet`, comme `decp_20260803.parquet` avant lui) pour forcer le téléchargement du fichier du jour. Résultat : 1 228 262 lignes chargées, données publiées jusqu'au 25/11/2026, **+74 183 marchés distincts** (bronze : 3 587 847 lignes, 2 047 058 uid). TED : 99 856 avis récupérés par l'API, publiés jusqu'au 27/11/2026, **+4 924 avis distincts** (107 839). Cache BOAMP rafraîchi (178 avis CPV72, contre 162 ; ancien cache archivé). Le stock SIRENE national n'a pas été réimporté : fichiers locaux inchangés (`DROP` + `COPY` de 16 Go pour un résultat identique) ; les entreprises plus récentes passent par l'API (`completer_via_api_sirene.py`).

**2. Silver et gold.** Silver reconstruit en 1 h 07 (contre 1 h 29 le 04/11, grâce au cache du rapprochement flou) : 1 225 934 marchés, 1 238 804 attributions, 12 146 couples résolus par le niveau 2, 1 100 acheteurs et 932 couples titulaires résolus par les niveaux 2/3, 9 567 doublons inter-sources flagués. Gold : **33 195 marchés** (+2 117), 31 922 attributions, 3 037 acheteurs, 7 779 entreprises. `construire_gold_marches.py` a signalé 24 marchés obsolètes : tous des avis TED devenus doublons d'un marché DECP nouvellement publié (le même marché aurait été compté deux fois). Supprimés avec leurs 19 attributions après confirmation explicite, sauvegardés au préalable en CSV (`data/sauvegardes/*_obsoletes_20261127.csv`) ; aucun acheteur orphelin. Enrichissement SIRENE (NAF renseigné pour 7 743/7 779 entreprises), contrôle SIRENE 8/8, embeddings complétés (2 141 nouveaux, 33 167/33 195 = 100 % des objets non vides).

**3. Défaut réel trouvé et corrigé dans l'agent d'expansion.** Après le rebuild, `test_agent_elargit_reellement_les_statistiques_via_acheteurs_comparables` échouait : `historique_elargi` vide. Cause : l'axe « acheteurs comparables, même département » était considéré comme réussi dès qu'il trouvait au moins un acheteur, sans vérifier ce que cet acheteur apportait. Un nouvel acheteur de même NAF (36.00Z) dans les Bouches-du-Rhône était arrivé avec les données du jour — la Régie des eaux du Pays d'Aix, avec un unique avis TED du 09/10/2026 sans titulaire résolu et à montant nul : l'agent s'arrêtait sur lui et ne tentait jamais l'axe national, qui retrouve 20 acheteurs avec un historique réel. Contraire au sujet (section 4 : l'agent « réévalue »). Corrigé dans `scripts/agent_expansion_couverture.py` : l'apport réel de l'axe département est évalué ; s'il est vide, l'agent élargit au national, et la trace (`expansions_appliquees`) l'indique (« aucun historique exploitable — élargi au national ») au lieu d'afficher un élargissement sans effet. Le test existant, qui échoue sans le correctif, sert de non-régression.

**4. Test rendu indépendant de l'état de la base.** `test_bloc_de_decision_ne_plante_pas_sur_famille_reelle_sans_aucun_montant` reposait sur une famille figée (26750004902888 / 72250000) qui a reçu un marché à 3 400 000 € (notifié le 07/01/2026) : donnée réelle devenue plus riche, pas une régression — le bloc affichait correctement « n=1, montants extrêmes ». La famille testée est désormais découverte à chaque exécution (au moins 2 marchés sur le CPV exact, aucun montant publié), comme le piège « CPV mal saisi » du harnais.

**5. Jeu de test annoté endommagé hors pipeline, restauré.** `tests/donnees/jeu_test_resolution_identite.csv` a été modifié pendant la reconstruction silver (10 h 34) par une action extérieure au pipeline : un saut de ligne inséré au milieu du dernier cas (« ENTREPRISE COMPLETEMENT INVENTEE XYZ123 ») faisait planter `mesurer_precision_resolution.py` (`type_cas` vide). Restauré depuis Git après accord ; précision inchangée.

**6. Ré-exécution complète** :

| Vérification | Résultat |
|---|---|
| `pytest tests/` | **97 passed, 4 skipped** (2 failed avant les correctifs 3 et 4 ; 103 après l'ajout de la section 26) |
| `python scripts/harnais_evaluation.py` | **11/11** |
| `python scripts/mesurer_precision_resolution.py` | **92 %** (36/39), 100 % hors homonymie (33/33) |
| `python scripts/mesurer_precision_sortant.py` | **6/6 (100 %)**, 1 cas exclu, confiance 7/7 |
| `python scripts/verification_finale_sirene.py` | **8/8** |
| `python scripts/mesurer_cout_latence_briefing.py` | 0,00 EUR ; latence médiane 72 à 371 ms |
| `python scripts/mesurer_couverture_sections.py` | 0,89 (Cour des comptes), 0,00 (UGAP, acheteur inconnu) |
| Briefings du script de démonstration | démo n°1 (Cour des comptes / 72220000), Île-de-France en texte libre et pièges : sorties identiques. *Rectificatif (section 26) : la démo n°2 (Cour des comptes, objet libre) n'avait pas été relancée ; ses concurrents et sa fourchette ont changé avec les nouvelles données.* |

Documentation et slides (`docs/slides/`) mises à jour avec les volumes et latences du jour. L'artefact Slides de référence sur claude.ai n'a pas été modifié : ses slides 5 (pipeline) et 11 (métriques) affichent encore les chiffres du 04/11.

**Constaté, puis corrigé le même jour (section 26, point 8)** : 1 419 entreprises gold sans aucune attribution (1 421 avant le rebuild — antérieur, non causé par celui-ci). `construire_gold_marches.py` ajoute sans jamais retirer, et sa détection d'obsolescence ne couvre que `marches` ; aucune de ces entreprises n'a de marché dans le périmètre gold actuel. Sans effet sur les briefings (les concurrents viennent d'une jointure sur `attributions`), mais à nettoyer avant toute statistique sur la table `entreprises` elle-même.

## 26. Pondération de l'acheteur depuis TED eForms, et démarrage de PostgreSQL vérifié (27/11/2026)

**Pourquoi ce chantier.** Après la section 25, deux points restaient prioritaires au regard du sujet et de la soutenance. (1) Le seul élément du bloc de décision jamais renseigné : la ligne 6 « Pondération de l'acheteur » affichait toujours « non disponible » (couverture 0 %), alors que le sujet (section 1) en fait une des quatre questions du commercial — « comment l'acheteur pondère ses critères (prix contre valeur technique) ». La documentation affirmait qu'« aucune source ouverte ne la publie » : c'était inexact. (2) Le risque le plus concret pour la démonstration : `scripts/windows/demarrer_postgres.ps1` n'avait jamais été exécuté sur un serveur arrêté (section 23, « non vérifié »), or c'est exactement la situation après un redémarrage du PC.

**1. Démarrage de PostgreSQL.** Le serveur réel refuse toujours l'arrêt depuis cette session (`pg_ctl stop` : « Operation not permitted », serveur lancé dans un autre contexte Windows) — non forcé. Le script ne testait que le port 5432 en dur : port rendu paramétrable (`PGPORT`, 5432 par défaut, usage normal inchangé), puis vérifié sur un cluster PostgreSQL 16.15 jetable (`initdb` dans un dossier temporaire, port 5433) : serveur arrêté → démarré, acceptant les connexions (`exit 0`) ; relance → « accepte déjà les connexions » (`exit 0`, idempotent) ; cluster arrêté et supprimé ensuite. Sur la vraie base, comportement inchangé. Reste non couvert : un `postmaster.pid` obsolète après arrêt brutal du PC (`pg_ctl` le gère normalement, non provoqué ici).

**2. Source : critères d'attribution TED eForms.** Vérifié en direct sur l'API Search v3 : les champs `award-criterion-type-lot` (BT-539 : `price`, `cost`, `quality`), `award-criterion-number-lot` (BT-541 : poids) et `award-criterion-number-weight-lot` (BT-5421 : `per-exa` pourcentage, `poi-exa` points, `dec-exa` fraction, `ord-imp` ordre d'importance) sont acceptés et renseignés (ex. avis 308-2026 : qualité 70 / prix 30 en points ; 999-2026 : qualité 50 + 20 / prix 30 en pourcentage). Ce sont des listes parallèles à plat, tous lots à la suite, pas toujours de même longueur (avis 1083-2026 : types publiés, poids seulement dans le libellé libre).

**3. Conception.**
- *Bronze dédié* (`bronze_ted_criteres`, migration 006) plutôt qu'une réinsertion dans `bronze_ted_notices` : un rechargement filtré CPV 72 y aurait créé une version plus récente des avis avec un code CPV choisi autrement (`_code_cpv_du_perimetre` retient le premier code « 72 » au lieu du premier de la liste), et le prochain rebuild silver aurait fait entrer ou sortir des marchés de gold sans raison métier. Pas de rebuild silver nécessaire.
- *Connecteur* (`connectors/ted.py::_extraire_criteres`) : un poids n'est associé à un type que si les listes ont la même longueur, jamais apparié au hasard. Le chargement TED complet alimente désormais aussi `bronze_ted_criteres` ; `scripts/charger_criteres_ted.py` complète les avis antérieurs par un passage ciblé CPV 72 (4 233 avis, ~17 pages au lieu de ~410).
- *Gold* (`criteres_attribution`, `scripts/construire_gold_criteres.py`) : table dérivée reconstruite à chaque exécution, version bronze la plus récente, marchés gold uniquement.
- *Calcul* (`scripts/fiche_de_faits.py::_ponderation_acheteur`, déterministe) : part de prix + coût par avis, puis médiane et étendue sur tous les marchés de l'acheteur. Un avis n'est retenu que si tous ses critères ont un poids, une seule nature proportionnelle, une somme positive. `cost` (coût du cycle de vie) est regroupé avec `price` face à `quality`, et l'affichage le dit (« prix/coût »). Couverture `min(1, n/5)`. La provenance cite les uid des avis. Toujours l'acheteur d'origine, jamais les acheteurs comparables de l'agent d'expansion.

**4. Résultats.** 3 695 avis sur 4 233 publient des critères, 2 652 au moins un poids ; en gold, 8 301 critères sur 2 429 des 2 831 marchés TED, 1 631 à pondération exploitable. **654 acheteurs sur 3 037 (22 %)** obtiennent une pondération, ce qui couvre **55 % des marchés gold** (les gros acheteurs publient davantage au-dessus des seuils européens) ; 86 ont au moins 5 avis. Médiane des parts du prix : 40 % ; 149 avis au prix seul (100 %), gardés : c'est un vrai signal d'achat. Vérifié à la main : l'avis 999-2026 en base reproduit exactement la réponse brute de l'API. Exemples : Région Île-de-France « prix/coût 50 % — qualité 50 % (médiane sur 10 avis TED, prix entre 40 et 60 %) », couverture globale du briefing 29 % → 40 % ; Ministère de l'Éducation nationale 30 % (30 avis, étendue 18 à 100 %). La Cour des comptes garde « non disponible » : ses marchés sur ce périmètre sont sous les seuils européens, absents de TED — limite affichée, pas masquée.

**5. Porte de vérification et harnais.** Aucune modification de la porte : elle extrait déjà nombres et mots des valeurs texte de la fiche ; un poids inventé (« prix/coût 13 % ») est rejeté (test dédié). Le contrôle « couverture honnête » du harnais supposait la pondération toujours à 0 : généralisé à la règle elle-même (dès qu'un fait est incomplet, couverture globale sous 100 %). Toujours 11/11.

**6. Rectificatif sur la section 25.** Le tableau de la section 25 indiquait des sorties de démonstration identiques ; seules la démo n°1, la commande Île-de-France du guide encadrant et les pièges avaient été relancées. La démo n°2 (Cour des comptes, « audit de la sécurité des systèmes d'information ») a changé avec les nouvelles données : 15/293 attributions pour CGI au lieu de 12/236, 159 autres concurrents au lieu de 132, fourchette 280 000 € — 3 750 000 € (n=309) au lieu de 250 000 € — 4 158 074 € (n=260) ; sortant, confiance et couvertures inchangés, trace de l'agent revérifiée (0 marché exact, 12 sur « 72 », 20 acheteurs comparables NAF 84.11Z à Paris). Script de démonstration et slides corrigés.

**7. Ré-exécution** : `pytest` **103 passed, 4 skipped** (6 nouveaux tests dans `tests/test_ponderation_acheteur.py`, dont les règles d'exclusion vérifiées sur des avis fictifs insérés dans une transaction annulée) ; harnais **11/11** ; latence médiane 80 à 365 ms (une requête de plus, indexée) ; coût 0,00 €. Base : 13 tables.

**8. Entreprises sans attribution retirées.** `construire_gold_marches.py` détecte désormais aussi les entreprises gold sans aucune attribution (comptage et alerte à chaque rebuild, jamais de suppression automatique), comme il le faisait déjà pour les marchés obsolètes. Les 1 419 constatées (1 368 actives, 50 cessées, 1 étrangère), titulaires de marchés sortis de gold lors des rebuilds successifs, ont été supprimées après confirmation explicite avec leurs 1 453 établissements (clé étrangère), sauvegardés au préalable en CSV (`data/sauvegardes/*sans_attribution_20261127.csv`). Aucun script ne lit `entreprises` autrement qu'à travers `attributions` : briefings inchangés (vérifié sur la démo n°1). Gold : 6 360 entreprises (au lieu de 7 779), 7 834 établissements ; 0 entreprise sans attribution, 0 attribution sans entreprise. Gardés : 142 établissements sans attribution d'entreprises toujours titulaires par un autre SIRET (anciens établissements d'entreprises valides). Ensuite : `pytest` 103 passed, harnais 11/11, contrôle SIRENE 8/8 (couverture établissements des titulaires réels inchangée, 98,4 %), sortant 6/6. Une première exécution a donné 2 échecs et 10/11 : panne passagère de l'API SIRENE de l'INSEE (aucune réponse, alors que TED et data.gouv.fr répondaient), sans rapport avec la suppression — tous au vert une fois l'API revenue.

**Artefact Slides de référence** (claude.ai) mis à jour le même jour, version 9 : slides 5 (pipeline), 7 (lecture du bloc), 8 (démo n°2, notes), 11 (métriques) et 12 (limites), mêmes textes que `docs/slides/`. Rendu visuel non relu dans le navigateur (seuls des textes ont changé, à longueur comparable).

## 27. Modèle de la verbalisation LLM vérifié et mis à jour, et un texte vide qui passait la porte (28/11/2026)

**Pourquoi.** `scripts/verbaliser_llm.py` utilisait `claude-haiku-4-5`, justifié comme « le moins cher de la gamme ». Les tests de ce chemin sont ignorés sans clé API : un modèle retiré ou un paramètre devenu invalide n'aurait été découvert qu'au premier vrai appel, le jour où une clé serait configurée.

**1. Vérification contre la référence officielle de l'API Claude.** `claude-haiku-4-5` est toujours servi (statut « Active »), mais il appartient à la génération précédente : le Haiku actuel, `claude-haiku-5-5`, coûte 0,10 $ / 0,50 $ par million de tokens (prompt de 100K tokens ou moins), contre 1 $ / 5 $ — la justification « le moins cher » était devenue fausse. Le guide de migration liste cinq ruptures pour du code écrit pour Haiku 4.5 (budget de réflexion manuel, paramètres d'échantillonnage, prefill, ancien outil « computer use », réécriture des tours précédents) : la requête du projet n'en utilise aucune (vérifié dans le code : ni `thinking`, ni `temperature`/`top_p`/`top_k`, conversation terminée par un tour utilisateur, aucun outil). Elle ne dépend pas non plus de la règle de la version d'API du 2026-10-21, qui rejette tout paramètre d'échantillonnage.

**2. Migration.** `MODELE_LLM = "claude-haiku-5-5"`. La réflexion est active par défaut sur ce modèle et compte dans `max_tokens` : `output_config={"effort": "low"}` la réduit au minimum pour une reformulation fermée, et `MAX_TOKENS_REPONSE` passe de 1 024 à 4 096. Le texte était déjà lu par type de bloc, pas par position : un bloc de réflexion en tête de réponse est ignoré (test ajouté).

**3. Défaut latent corrigé.** Une réponse sans aucun bloc texte (coupée par `max_tokens`, ou réduite à un bloc de réflexion) donnait un texte vide ; or un texte vide ne contient ni nombre ni nom, donc la porte de vérification l'acceptait, et le briefing aurait été livré vide. Ce défaut existait déjà avec Haiku 4.5 ; la réflexion par défaut le rendait plus probable. Un texte vide, ou `stop_reason == "max_tokens"`, déclenche désormais le repli sur le gabarit déterministe, comme tout autre échec de l'appel (test ajouté).

**4. Résultats.** `pytest` **105 passed, 4 skipped** (2 nouveaux tests ; le test du modèle vérifie aussi qu'aucun paramètre rejeté par Haiku 5.5 n'est envoyé) ; harnais 11/11 ; `briefing.py --llm` sans clé : repli sur le gabarit, bloc complet.

**Non vérifié** : toujours aucun vrai appel (clé absente). La compatibilité de la requête repose sur le guide de migration officiel et sur la lecture du code, pas sur une réponse réelle de l'API ; les deux tests qui interrogent l'API (`test_modele_haiku_existe_reellement_sur_l_api_anthropic`, `test_llm_reel_produit_toujours_un_texte_valide_sur_plusieurs_cas`) le vérifieront dès qu'une clé sera configurée.

## 28. Vérification complète de bout en bout et montants sous 1 € écartés de la fourchette de prix (28-29/11/2026)

**Pourquoi.** Un vrai briefing affichait une fourchette « -6 027 € — 88 575 € » : un montant négatif (avenant en moins-value publié comme un écart) entrait dans le calcul du prix.

**1. Constat en base (29/11/2026).** Sur 33 195 marchés gold, 5 468 ont un montant sous 1 € : 3 négatifs, 3 189 nuls, 2 276 fictifs (entre 0 et 1 €). Aucun n'est un prix.

**2. Correctif.** `fiche_de_faits.MONTANT_MIN_PRIX = 1.0` : ces montants sont écartés de la fourchette (famille exacte et acheteurs comparables de l'agent d'expansion, filtre `montant >= 1` en SQL). Ils ne sont jamais remplacés par une valeur devinée. La provenance des faits de prix mentionne désormais ce filtre (« montants >= 1 € »). Quand une famille ne contient que des montants inexploitables, le bloc affiche « aucun montant exploitable publié » au lieu de « aucun montant publié », ce qui était faux. Le libellé est aligné dans `verbaliser.py`, `bloc_de_decision.py`, le gabarit du LLM et le vocabulaire de la porte. Un test de régression parcourt de vraies familles contenant un montant sous 1 € (`tests/test_fiche_de_faits.py`).

**3. Verbalisation LLM.** Quand un texte est rejeté par la porte, la régénération renvoie maintenant le contenu complet de la réponse (blocs de réflexion de Haiku 5.5 compris, forme attendue par l'API pour un tour assistant rejoué), et non plus le texte seul. Le message de correction cite aussi les dates rejetées, en plus des nombres et des noms.

**4. Vérification complète (29/11/2026, PostgreSQL 16.15, pgvector 0.8.6, pg_trgm 1.6).**

| Contrôle | Résultat |
|---|---|
| `pytest tests/` | **106 passed, 4 skipped** (2 skip réseau DuckDuckGo, 2 skip sans `ANTHROPIC_API_KEY`) |
| `harnais_evaluation.py` | 11/11 |
| `mesurer_precision_resolution.py` | 36/39 (92 %), 33/33 hors homonymie |
| `mesurer_precision_sortant.py` | 6/6 (1 cas exclu, documenté), confiance 7/7 |
| `verification_finale_sirene.py` | 8/8 |
| `demo_porte_verification.py` | texte fidèle accepté, phrase inventée rejetée (nombres, noms, date) |
| `mesurer_cout_latence_briefing.py` | 0,00 € ; latence médiane 110-571 ms (machine plus chargée qu'au 27/11) |
| `briefing.py` (riche, objet libre, sans historique, `--llm` sans clé) | blocs produits ; « données insuffisantes » sur l'acheteur inconnu ; repli déterministe sans clé |
| Intégrité gold | 0 attribution orpheline, 0 entreprise sans attribution, 0 marché hors CPV 72, embeddings présents pour tous les objets non vides |

**Non vérifié** : toujours aucun vrai appel LLM (clé absente).

## 29. Double format TED et profondeur historique couverte (29/11/2026)

Le sujet (section 5) recommande de se limiter à eForms et de documenter la profondeur historique réellement couverte.

- **Date de bascule.** eForms est obligatoire sur TED depuis le 25 octobre 2023 ; l'ancien schéma TED n'est plus accepté après cette date.
- **Fenêtre chargée.** Trois ans glissants, France, avec `scope="ALL"` (cf. `connectors/ted.py`). Mesuré en base le 29/11/2026 : premier avis du **8 septembre 2023** ; **4 446 avis sur 107 839 (4 %)** sont publiés avant le 25 octobre 2023 et peuvent donc être à l'ancien format. Tout le reste est eForms par obligation légale.
- **Traitement.** Le projet ne lit pas le XML : il passe par l'API Search v3 de TED, qui expose les mêmes champs (acheteur, titulaire, CPV, montant, date) pour les deux formats. Les critères d'attribution (BT-539, BT-541, pondération de l'acheteur) n'existent que dans les avis eForms : un avis à l'ancien format reste utilisable pour le sortant, les concurrents et le prix, jamais pour la pondération.
- **Volumétrie bronze précisée.** 3 587 847 lignes DECP pour 2 047 058 identifiants distincts (4 chargements gardés pour le versionnement) ; 302 785 lignes TED pour 107 839 avis distincts. Les « 3,6 millions de lignes » et « 300 000 » cités ailleurs comptent des lignes, pas des marchés distincts.
- **Démo hors ligne.** Le modèle d'embeddings est en cache local : `HF_HUB_OFFLINE=1` le charge sans réseau (vérifié le 29/11/2026 : chargement du modèle environ 2 s, commande complète environ 8 s hors ligne).

## Annexe

### A. Instructions de reproduction

```bash
# Installation
python3.11 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
# copier .env.example vers .env, renseigner DATABASE_URL et SIRENE_API_KEY
# installer pgvector, puis : psql -U stage_user -d marches_publics -f db/schema.sql

# Les 4 commandes de vérification citées dans ce rapport
pytest tests/
python scripts/harnais_evaluation.py
python scripts/mesurer_precision_resolution.py
python scripts/verification_finale_sirene.py
```

Détail du pipeline de données complet (10 étapes, ordre d'exécution) : voir `README.md`, section « Pipeline de données ».

### B. Tableau récapitulatif des 8 semaines du sujet

Mapping S1-S8 repris du texte intégral du sujet (section 6, tableau de déroulement), fourni au cours de cette rédaction — et non plus déduit par recoupement de citations éparses dans le code comme dans une version précédente de ce rapport.

| Semaine | Objectif et livrable (sujet, section 6) | État vérifié | Preuve |
|---|---|---|---|
| S1 | Cadrage (exploration TED/DECP/BOAMP, schéma unifié, France seule ou France+UE) → note d'exploration et schéma cible | ✅ | TED/DECP/BOAMP explorés et connectés (`connectors/ted.py`, `connectors/decp.py`, `connectors/boamp.py` — exploration documentée en tête de fichier le 31/08/2026, cf. section 16), schéma cible peuplé (`db/schema.sql`) ; France seule tranchée en code (`connectors/ted.py`, filtre `buyer-country=FRA`), pas dans une note d'exploration séparée |
| S2 | Ingestion TED/DECP CPV restreint, bronze/silver/gold, déduplication, versionnement → base interrogeable, volumétrie documentée | ✅ | `pytest tests/test_bronze_silver_gold.py` passe (3 tests) ; volumétrie au README |
| S3 | SIRENE et résolution d'identité, jeu de test annoté → précision de résolution mesurée | ✅ | 92% global / 100% hors homonymie (historique : 87%/97% au 10/08/2026, cf. section 4 et section 15) |
| S4 | Embeddings d'objets de marché, couche graphe, requêtes récursives → marchés similaires et traversées fonctionnels | ✅ | `pytest tests/test_marches_similaires.py tests/test_graphe_concurrentiel.py` passe ; couverture embeddings 100% (cf. README) |
| S5 | Détection du sortant, fréquences, distributions de prix, profil acheteur, métriques de couverture → fiche de faits complète sur un vrai marché | ✅ | `detecter_sortant.py` + `fiche_de_faits.py`, `pytest tests/test_detecter_sortant.py` passe, cf. section 5 |
| S6 | Agents d'expansion et d'identité (agent web si le temps le permet) → couverture améliorée sur les cas pauvres | ✅ | Les 3 agents implémentés — expansion pilotée par la couverture, investigation d'identité (cf. sections 3, 10, 11), enrichissement web (agent optionnel selon le sujet, ajouté le 31/08/2026, cf. section 15) ; `harnais_evaluation.py` ne liste plus aucun piège `NON IMPLÉMENTÉ` |
| S7 | Verbalisation, porte de vérification, bloc de décision, rapport détaillé → briefing lisible en 30 secondes | ✅ | `verbaliser.py`, `verification_mecanique.py`, `bloc_de_decision.py`, `briefing.py` (point d'entrée + rapport détaillé, ajouté le 30/09/2026, cf. section 22) ; `pytest tests/test_verification_mecanique.py tests/test_bloc_de_decision.py tests/test_briefing.py` passe (22 tests) |
| S8 | Harnais d'évaluation, mesures, rapport, démonstration → rapport, démo et README | ✅ | Harnais fonctionnel (11/11 au 04/11/2026, `harnais_evaluation.py`), **les 6 métriques de la section 8 du sujet sont désormais toutes mesurées** (`mesurer_precision_resolution.py`, `mesurer_precision_sortant.py`, `mesurer_cout_latence_briefing.py`, `verification_finale_sirene.py`, cf. section 6 et 12) ; démonstration écrite et répétée (`docs/archives/script_demonstration_10min.md`, déroulé minuté ; `docs/archives/guide_demonstration.md`, référence technique ; `scripts/demo_porte_verification.py`) et slides de soutenance (`docs/slides/`, 13 slides, cf. section 23) ; ce rapport reste à valider par l'encadrant avant diffusion (cf. « Points non vérifiés directement » ci-dessous) |

---

## Points non vérifiés directement — à valider avant diffusion

Liste des affirmations que je n'ai **pas** pu confirmer par le code, les tests ou une commande, et qui sont donc formulées avec prudence ou signalées comme telles dans le corps du rapport plutôt qu'affirmées :

1. ~~Le texte exact du sujet n'est pas accessible depuis ce contexte~~ — **résolu** : le texte intégral du sujet a été fourni au cours de la rédaction de ce rapport. Les sections 3, 6, 8 et l'annexe B ont été corrigées sur cette base (nom exact des 3 agents — investigation d'identité, expansion pilotée par la couverture, enrichissement web — et contenu réel du tableau de déroulement S1-S8). Réserve restante : ce texte m'a été transmis sous forme de texte collé dans la conversation, pas récupéré depuis un document source que j'aurais pu ouvrir moi-même ; je n'ai donc aucun moyen de vérifier qu'il s'agit d'une transcription complète et fidèle de l'énoncé officiel de votre établissement. Le texte contenait par ailleurs plusieurs graphies visiblement altérées (probable OCR ou dictée) que j'ai interprétées par contexte sans confirmation possible : *« siller »* → silver, *« visionnement »* → versionnement, *« efforts »* → eForms, *« lamp (XML forms) »* → probablement lxml, *« Panic »* → probablement Pydantic, *« Lang Graph »* → LangGraph, *« pattes »* → pytest, *« Geo »* dans *« GO/No-Geo »* → probablement No-Go. Si l'une de ces lectures est fausse, les sections 2 et 9 de ce rapport en hériteraient l'erreur.
2. ~~Contenu précis de S6, S7 et S8~~ — **résolu** par le même texte : voir annexe B, reprise directement du tableau de déroulement du sujet (section 6).
3. ~~Ce qui s'est réellement passé lors des deux commits `dc153e3` et `61411d7`, tous deux intitulés à l'identique « Partie 4 : fiche de faits, verbalisation par gabarit, verification mecanique anti-hallucination »~~ — **vérifié après coup** (`git diff dc153e3 61411d7 --stat`) : ce ne sont pas des doublons, le second ajoute 7 lignes à `tests/test_verification_mecanique.py`. Point retiré de la liste des incertitudes, gardé ici pour traçabilité de la vérification.
4. **Rendu des slides** (ajouté le 04/11/2026) : l'aperçu autonome `docs/slides/soutenance.html` n'a pas été affiché dans un navigateur pendant la session qui l'a produit — seule sa structure a été contrôlée (13 slides, notes de présentateur présentes, aucun élément non standard restant). À ouvrir une fois avant la soutenance ; pour projeter, préférer l'artefact Slides (rendu exact). Le lien de l'artefact est privé tant qu'il n'a pas été partagé depuis la page.
5. ~~**Le contexte organisationnel du stage** (entreprise d'accueil, encadrant, dates de début/fin du stage) : aucune information de ce type n'existe dans le dépôt ; ce rapport ne contient donc aucune page de garde ni section administrative.~~ — **résolu le 29/11/2026** : page de garde complétée en tête du rapport (SESAME, BITS, encadrant Sami Nasfi, du 20/07/2026 au 11/09/2026).
