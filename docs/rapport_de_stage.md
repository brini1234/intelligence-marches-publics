# Page de garde

| | |
|---|---|
| **Titre** | Intelligence concurrentielle sur les marchés publics (France et Union européenne) |
| **Nom** | Chaima Brini |
| **Établissement** | Université SESAME — École supérieure privée des sciences appliquées et de management |
| **Formation** | 4e année cycle ingénieur en informatique (ING 4DS) |
| **Entreprise d'accueil** | BITS Tunisie (module satellite de la plateforme Tendsai) |
| **Encadrant** | Sami Nasfi |
| **Dates du stage** | du 20/07/2026 au 11/09/2026 (8 semaines) |

L'essentiel du sujet (ingestion, résolution d'identité, détection du sortant, les trois agents, porte anti-hallucination et harnais d'évaluation) a été réalisé pendant le stage, du 20/07 au 11/09/2026. Les sections 20 à 30 de l'annexe C décrivent la consolidation faite ensuite pour préparer la soutenance : migration sur un PC Windows, mise à jour des données, ajout de la pondération de l'acheteur, point d'entrée `briefing.py` et rapport détaillé, renforcement de la porte de vérification, démonstration et slides, note d'exploration et vérifications finales.

---

# Rapport de stage — Intelligence concurrentielle sur les marchés publics

## Synthèse finale (02/12/2026)

- **Métriques du sujet (section 8)** : affirmations sourcées **100 %** ; hallucination **0 %** (porte de vérification) ; résolution d'identité **92 %** (36/39, cible > 90 % atteinte) ; sortant **6/6** ; couverture **89 %** sur le cas riche ; coût **0,00 €**, latence médiane **75 à 384 ms** (avec un code CPV).
- **Contrôles** : `pytest` **110 tests : aucun échec, 4 à 5 ignorés quand un service externe (DuckDuckGo, BOAMP, clé Anthropic) ne répond pas ou n'est pas configuré** (105 réussis, 5 ignorés le 02/12/2026) ; harnais **11/11** ; SIRENE **8/8**.
- **Volumétrie finale** : bronze **2 047 058** marchés DECP distincts et **107 839** avis TED ; silver **1 225 934** marchés ; gold **33 195** marchés, **3 037** acheteurs, **6 360** entreprises.
- **Sources** : SIRENE, TED, DECP, BOAMP et web ouvert connectés ; seule **Pappers/Infogreffe** reste non connectée (API payante).
- **Limites principales** : périmètre **France seule** (choix fait en S1, alors que le titre du sujet dit « France et Union européenne ») ; **filiales et structure de groupe non modélisées** ; Pappers/Infogreffe non connecté ; pondération de l'acheteur disponible seulement via TED eForms ; homonymes stricts signalés sans être tranchés (section 7).
- **Lecture de ce rapport** : les sections 1 à 8 décrivent le système, ses résultats et ses limites, et la conclusion fait le bilan. L'annexe C est le journal daté de mes vérifications (sections 9 à 30, numéros conservés pour les renvois) : ses chiffres sont ceux de leur date. Chiffres finaux : cette synthèse, la section 6 et la section 30.

**Périmètre couvert :** S1 à S8. BOAMP est connecté (recoupement et détection, section 16), les 3 agents du sujet sont implémentés (sections 3, 10, 11 et 15), Pydantic et JSON Schema valident systématiquement les sorties (section 16), et une verbalisation par LLM existe en option (`scripts/verbaliser_llm.py`, section 17), sans être branchée par défaut sur le bloc de décision. Les écarts restants avec le sujet sont listés aux sections 7 et 8. Le projet tourne sur un PC Windows depuis la migration de septembre 2026 (section 20) ; l'environnement de base de données y a été réinstallé en mode portable le 04/11/2026 (section 23).

**Date de rédaction :** rapport commencé le 10/08/2026 et tenu à jour à chaque étape jusqu'au 02/12/2026 (détail daté en annexe C). Chaque chiffre a été obtenu en relançant la commande citée, à la date indiquée.

---

## 1. Contexte et objectif

Une équipe achats/veille concurrentielle qui répond à un marché public informatique manque aujourd'hui d'un moyen rapide de savoir : qui détient probablement le marché en cours, qui sont les concurrents habituels de cet acheteur sur ce type de prestation, et à quel niveau de prix ces marchés se sont historiquement conclus. Ces informations existent dans les données publiques (DECP, TED, SIRENE) mais sont dispersées, hétérogènes dans leurs identifiants, et jamais consolidées automatiquement.

L'objectif de ce stage est de construire un pipeline qui transforme ces sources publiques en un **bloc de décision court, sourcé et honnête sur ce qu'il ne sait pas** — plutôt qu'un texte qui a l'air complet mais invente ou masque ses trous. Le périmètre retenu est celui des services informatiques (CPV 72xxxxxx) en France, sur une fenêtre de données de 3 ans, avec un référentiel d'entreprises (SIRENE) chargé en totalité, national et tous secteurs, car un titulaire de marché informatique peut être immatriculé sous n'importe quel code NAF.

**Lien avec l'offre de stage.** L'offre signée portait sur le projet TENDSAI : gestion multi-agents, développement d'un orchestrateur, IA et RAG. Mon encadrant l'a précisée par un sujet détaillé, que ce rapport suit. Les deux notions de l'offre s'y retrouvent sous une forme contrainte :

- **L'orchestrateur** coordonne le cœur déterministe et décide quand un agent intervient. Côté briefing, c'est `scripts/briefing.py` (point d'entrée : un acheteur, un objet de marché) avec `scripts/fiche_de_faits.py`, qui enchaîne détection du sortant, concurrents, prix et pondération, et n'appelle l'agent d'expansion que si la couverture est insuffisante. Côté identité, c'est `scripts/resolution_identite.py`, qui n'appelle l'agent d'investigation (niveau 4) puis l'agent d'enrichissement web (niveau 5) qu'après l'échec des niveaux déterministes. Les 3 agents ne sont donc jamais lancés par défaut, seulement quand une règle mesurable le justifie.
- **Le RAG** est une recherche puis une génération limitée. La recherche est d'abord SQL (marchés, attributions, montants, sur des identifiants officiels), et par embeddings seulement pour rapprocher des objets de marché quand le code CPV est absent ou mal saisi. La génération ne voit que la fiche de faits retrouvée, et la porte de vérification rejette tout nombre, nom ou date qui n'y figure pas (section 6).

Le sujet a volontairement limité les agents et la recherche sémantique. Une question comme « combien de marchés X a gagnés chez Y » a une réponse exacte en SQL : la confier à une recherche par similarité ou à un modèle de langage ajouterait de l'imprécision et un risque d'invention, alors que le produit doit être sourcé à 100 %. Les agents sont réservés aux trois cas où l'espace de recherche est réellement ouvert (couverture insuffisante, identité ambiguë, identité introuvable), parce qu'un comportement déterministe est plus facile à tester, à rejouer et à justifier devant un commercial qui décide GO ou No-Go.

## 2. Architecture générale

Le pipeline suit une architecture **bronze / silver / gold**, implémentée dans `db/schema.sql` et les scripts du dossier `scripts/`.

- **Bronze** (`bronze_decp_marches`, `bronze_ted_notices`, `bronze_ted_criteres`) : copie brute des sources, append-only. Une ré-exécution après mise à jour côté source ajoute des lignes sans jamais écraser les précédentes — c'est le mécanisme de versionnement.
- **Silver** (`silver_marches`, `silver_attributions`) : reconstruite en totalité à chaque exécution de `transformer_silver_marches.py`, à partir de la version la plus récente de chaque marché en bronze. Schéma unifié DECP/TED, identifiants résolus via `resolution_identite.py` (niveaux 2 à 5, cf. section 4), doublons inter-sources détectés et flagués sans être supprimés.
- **Gold** (`acheteurs`, `marches`, `entreprises`, `attributions`, `etablissements`, `criteres_attribution`) : tables métier peuplées par `construire_gold_marches.py` et `construire_gold_criteres.py` depuis silver et bronze, puis enrichies contre le référentiel SIRENE national par `enrichir_entreprises_depuis_sirene.py` et `enrichir_etablissements_depuis_sirene.py`. Le filtre CPV 72 n'est appliqué qu'ici.

```mermaid
flowchart TB
    subgraph Sources["Sources publiques"]
        DECP_SRC["Parquet DECP (data.gouv.fr)"]
        TED_SRC["API TED v3 (Search Notices)"]
        BOAMP_SRC["API BOAMP (avis d'attribution)"]
        SIRENE_SRC["API Sirene (INSEE)"]
        STOCK_SRC["Stock SIRENE national<br/>(fichiers .zip, data/sirene/)"]
        WEB_SRC["Web ouvert (DuckDuckGo HTML)"]
    end

    subgraph Connecteurs
        C_DECP["connectors/decp.py"]
        C_TED["connectors/ted.py"]
        C_BOAMP["connectors/boamp.py"]
        C_SIRENE["connectors/sirene.py"]
        C_WEB["connectors/web_ouvert.py"]
    end

    DECP_SRC --> C_DECP --> CBD["charger_bronze_decp.py"]
    TED_SRC --> C_TED --> CBT["charger_bronze_ted.py<br/>+ charger_criteres_ted.py"]
    BOAMP_SRC --> C_BOAMP --> CCB["charger_cache_boamp.py"]

    CBD --> BDM[("bronze_decp_marches")]
    CBT --> BTN[("bronze_ted_notices")]
    CBT --> BTC[("bronze_ted_criteres<br/>(critères eForms BT-539/541)")]

    STOCK_SRC --> ISSN["importer_stock_sirene_national.py"]
    ISSN --> SSUL[("sirene_stock_unite_legale")]
    ISSN --> SSE[("sirene_stock_etablissement")]
    SSUL --> NSS["nettoyer_stock_sirene.py<br/>(index trigram pg_trgm)"]
    SSE --> NSS

    subgraph Agents["Les 3 agents du sujet"]
        AII["agent_investigation_identite.py<br/>(niveau 4 : continuité, historique SIRENE)"]
        AEW["agent_enrichissement_web.py<br/>(niveau 5 : corroboration web)"]
        AEC["agent_expansion_couverture.py<br/>(CPV parent, acheteurs comparables)"]
    end

    BDM --> TSM["transformer_silver_marches.py<br/>+ resolution_identite.py (niv. 2 à 5)"]
    BTN --> TSM
    NSS -. "SIREN seul -> SIRET siège<br/>rapprochement flou" .-> TSM
    AII --> TSM
    SIRENE_SRC --> C_SIRENE --> AII
    C_WEB --> AEW --> TSM
    WEB_SRC --> C_WEB

    TSM --> SM[("silver_marches")]
    TSM --> SA[("silver_attributions")]

    SM --> CGM["construire_gold_marches.py"]
    SA --> CGM

    CGM --> ACH[("acheteurs")]
    CGM --> MAR[("marches")]
    CGM --> ENT[("entreprises")]
    CGM --> ATT[("attributions")]
    BTC --> CGC["construire_gold_criteres.py"] --> CRA[("criteres_attribution")]
    MAR --> CGC

    NSS --> EED["enrichir_entreprises_depuis_sirene.py"]
    ENT --> EED --> ENT
    NSS --> EES["enrichir_etablissements_depuis_sirene.py"]
    ATT --> EES --> ETB[("etablissements")]
    C_SIRENE --> CAS["completer_via_api_sirene.py"]
    ENT --> CAS --> ENT

    CCB --> DRB["detecter_recoupement_boamp.py<br/>(recoupement, lecture seule)"]
    MAR --> DRB

    MAR --> GEM["generer_embeddings_marches.py"]
    GEM --> MAR
    MAR --> MSI["marches_similaires.py"]
    ATT --> GCO["graphe_concurrentiel.py"]

    MAR --> DS["detecter_sortant.py"]
    ATT --> DS
    ENT --> DS
    DS --> FDF["fiche_de_faits.py"]
    AEC --> FDF
    CRA --> FDF
    FDF --> SCH["schemas.py<br/>(Pydantic / JSON Schema)"]
    FDF --> BDD["bloc_de_decision.py"]
    FDF --> VRB["verbaliser.py<br/>ou verbaliser_llm.py (option)"]
    VRB --> VME["verification_mecanique.py<br/>(porte de vérification)"]
    MSI --> BRF
    BDD --> BRF["briefing.py<br/>(point d'entrée : acheteur + objet)"]
    VME --> BRF
```

**Tech stack vérifiable** (`requirements.txt`) : PostgreSQL (extensions `pg_trgm` et `vector`/pgvector), SQLAlchemy + psycopg2, DuckDB (filtrage du Parquet DECP côté client), `sentence-transformers` (embeddings locaux), pytest. Depuis le 01/09/2026 (cf. section 17), le SDK `anthropic` est une dépendance déclarée pour `scripts/verbaliser_llm.py` (`claude-haiku-4-5`, puis `claude-haiku-5-5` depuis le 28/11/2026 — section 27 ; dégradation gracieuse sans clé) — mais le chemin de production mesuré en section 6 (`construire_bloc_de_decision()`) n'en dépend toujours pas : aucune dépendance LLM sur le chemin par défaut.

**Sources connectées vs sources du sujet** : le sujet (section 3) recense 6 sources — SIRENE, TED, DECP, BOAMP, Pappers/Infogreffe, web ouvert. J'en ai connecté 5 : SIRENE (`connectors/sirene.py` et stock national), TED (`connectors/ted.py`), DECP (`connectors/decp.py`), BOAMP (`connectors/boamp.py`, recoupement seulement, car BOAMP ne publie aucun SIRET) et le web ouvert (`connectors/web_ouvert.py`, agent de niveau 5). Seule Pappers/Infogreffe (API payante) n'est pas connectée, cf. section 8.

## 3. Frontière déterministe / agentique, et sa justification

Le cœur du projet (S1 à S8, détail par semaine en annexe B) est du **code déterministe** : requêtes SQL, règles de normalisation par expression régulière, seuils numériques fixes, gabarit de texte strict (`verbaliser.py` ne contient aucune génération libre, uniquement des f-strings sur des valeurs déjà validées). Rejouer le pipeline sur les mêmes données produit exactement le même résultat.

Le sujet (section 4) prévoit exactement **trois agents**, et je les ai implémentés tous les trois (expansion pilotée par la couverture le 16/08/2026, investigation d'identité le 18/08/2026, enrichissement web le 31/08/2026, cf. section 15), sans passerelle LLM : le « jugement » y est une procédure déterministe qui interroge la base et, pour l'investigation d'identité, l'API SIRENE — ce que demande littéralement le sujet, sans génération de texte libre. Les 5 pièges de la section 8 du sujet sont tous couverts par `scripts/harnais_evaluation.py` (la fonction `cas_non_implementes` ne liste plus rien).

1. **Investigation d'identité — implémentée** (`scripts/agent_investigation_identite.py`, cf. section 11). « quand le SIRET manque et que le rapprochement est ambigu, l'agent enquête (SIRENE, structure de groupe, site de l'entreprise) ». C'est le niveau 4 de la hiérarchie de résolution d'identité (section 4 de ce rapport, ci-dessous). Il ne couvre pas la « structure de groupe » citée par le sujet : aucun jeu de données de liens entre sociétés n'est chargé (limite, section 7). Le sujet le qualifie de *« le plus rentable des trois, car l'identité est le principal risque qualité »*. Deux mécanismes réels, sans recherche web générique (réservée au 3e agent, ci-dessous) : **4a — continuité de marché** (SQL pur : un acheteur qui a déjà attribué un marché à l'un de plusieurs candidats homonymes devient le signal de désambiguïsation) et **4b — historique de dénomination via l'API SIRENE** (opérateur `periode()` de l'API v3.11, couvre le piège « **changement de raison sociale** → résolution correcte OU doute signalé », vérifié sur un cas réel : France Télécom → Orange, 2013, même SIREN 380129866). En construisant ce mécanisme, un bug de fausse confiance a été découvert et corrigé dans le niveau 3 lui-même (cf. section 11) : en cas d'homonymie exacte, l'ancien code retournait un candidat arbitraire à confiance pleine plutôt que de signaler l'ambiguïté.
2. **Expansion pilotée par la couverture — implémentée** (`scripts/agent_expansion_couverture.py`). « si la couverture est insuffisante, l'agent décide comment élargir la recherche (acheteurs comparables, périmètre géographique, CPV parent, fenêtre temporelle), réévalue, et sait conclure que les données sont insuffisantes ». Axes couverts : CPV parent (seul axe pouvant changer le sortant retourné lui-même — les autres n'élargissent que les statistiques de prix/concurrents), acheteurs comparables même NAF (département puis national, via le référentiel SIRENE), fenêtre temporelle constatée comme un no-op à ce niveau (documenté en commentaire, pas simulée — `detecter_sortant()` n'applique déjà aucun filtre de date). Couvre le piège « **marché passé par une centrale d'achat** → limite de couverture signalée » : un marché notifié par une centrale d'achat est rattaché en base au SIRET de la centrale, pas à l'organisme réellement bénéficiaire ; ce cas est désormais détecté **avant** toute logique de couverture dans `fiche_de_faits.py` (cf. section 10, un bug de gating trouvé et corrigé le 16/08/2026), et testé automatiquement par le harnais.
3. **Enrichissement web — implémenté le 31/08/2026** (`scripts/agent_enrichissement_web.py`, `connectors/web_ouvert.py`, cf. section 15). Seul cas où une recherche sur corpus ouvert est justifiée selon le sujet, conçu en dégradation gracieuse (un échec ne dégrade jamais le briefing en dessous de ce que les sources structurées permettent déjà). Le déroulement du sujet (section 6) le rendait explicitement optionnel pour S6 (*« agent web si le temps le permet »*) ; il n'est associé à aucun piège spécifique de la section 8. Dernier recours après échec des niveaux 1-4 de résolution d'identité, corroboration ≥ 2 résultats + reconfirmation SIRENE obligatoire avant tout retour — réseau-dépendant par nature (scrape l'interface HTML de DuckDuckGo, faute d'API de recherche gratuite stable), dégradation gracieuse vérifiée en conditions réelles.

Les trois agents construits montrent qu'un agent au sens du sujet (une décision dans un espace de recherche ouvert, avec réévaluation) ne présuppose pas une passerelle LLM quand l'espace de décision reste énumérable (quel axe essayer, quand s'arrêter) ou ancré dans une source vérifiable (l'historique SIRENE, ou une corroboration croisée d'un corpus ouvert plutôt qu'une confiance aveugle en un seul résultat).

## 4. Résolution d'identité

Implémentée dans `scripts/resolution_identite.py`, appelée par `transformer_silver_marches.py` pour tout identifiant qui échoue au niveau 1 (SIRET exact 14 chiffres).

- **Niveau 2 — normalisation (déterministe)** : suppression des espaces internes, éclatement des champs multi-valeurs (plusieurs SIRET concaténés dans un même champ — co-traitance cachée), résolution d'un SIREN seul vers le SIRET du siège via `sirene_stock_etablissement`, extraction du SIREN depuis une TVA intracommunautaire française, détection d'une TVA étrangère (catégorisée `etranger`, jamais confondue avec un résultat français).
- **Niveau 3 — rapprochement flou (probabiliste)** : uniquement si le niveau 2 échoue et qu'un nom est disponible. `similarity()` (`pg_trgm`) contre `sirene_stock_unite_legale`, seuil 0.55, meilleur candidat retenu avec son score (`score_confiance`), jamais un résultat sans score. **Correctif du 18/08/2026** (cf. section 11) : en cas d'égalité au score maximum (homonymie exacte), l'ancien code retournait un candidat arbitraire à confiance pleine (1.0) — corrigé pour signaler explicitement l'ambiguïté plutôt que deviner.
- **Niveau 4 — investigation d'identité (agent, implémenté le 18/08/2026, `scripts/agent_investigation_identite.py`)** : cf. section 11 pour le détail. 4a, continuité de marché (SQL) ; 4b, historique de dénomination via l'API SIRENE.
- **Niveau 5 — enrichissement web (agent, implémenté le 31/08/2026, `scripts/agent_enrichissement_web.py`)** : dernier recours, corroboration par au moins 2 résultats web puis reconfirmation SIRENE (section 15).
- **Entrepreneurs individuels** : `resoudre_personne_physique()` cherche le nom de famille et les prénoms dans les champs nom/prénom du stock SIRENE, car leur dénomination y est vide (section 15).

**Méthodologie du jeu de test** : `tests/donnees/jeu_test_resolution_identite.csv`, 39 cas construits à partir de couples (nom, SIREN) réels vérifiés contre le référentiel SIRENE, complétés par des cas ciblant les pièges du sujet. Mesuré par `python scripts/mesurer_precision_resolution.py`, relancé le 02/12/2026 :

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
| `niveau3_flou_ambigu` (homonymie réelle) | 3/6 (50%) |
| `impossible_par_nom` (entrepreneur individuel) | 1/1 (100%) |
| `impossible` (entreprise inexistante) | 1/1 (100%) |
| **Niveau 2 (agrégé)** | **7/7 (100%)** |
| **Niveau 3 (agrégé, inclut `ambigu` et `impossible*`)** | **29/32 (91%)** |
| **Global** | **36/39 (92%)** |
| **Hors homonymie (`ambigu` exclus)** | **33/33 (100%)** |

**Analyse des échecs.** Les 3 échecs sont tous des homonymes stricts. Sur les 6 cas d'homonymie, 2 (`AYALINE`, `IDA CONCEPT`) sont résolus par le niveau 4b : la bonne entreprise a, d'après l'API SIRENE, une période *passée* portant exactement ce nom, que l'homonyme n'a pas. Un troisième est tranché parce qu'un seul candidat est encore actif (score dégradé à 0,65). Les 3 autres (dont `SMILE`, 113 candidats au score maximal) restent indécidables sans contexte acheteur : le système renvoie une liste vide et signale l'ambiguïté au lieu de choisir au hasard avec une confiance de 1,0. Avant mon correctif du 18/08/2026 (section 11), le niveau 3 renvoyait dans ce cas un candidat arbitraire à confiance pleine.

La cible du sujet (> 90 %, France) est atteinte sur le chiffre global (92 %) comme hors homonymie (100 %). Historique : 87 % (34/39) au 10/08/2026, 92 % depuis le 31/08/2026 (sections 11 et 15).

## 5. Détection du sortant et chaînes de renouvellement

Implémentée dans `scripts/detecter_sortant.py`. Pour un couple (acheteur, CPV), la fonction `detecter_sortant()` :

1. Regroupe les marchés au niveau `uid` (un accord-cadre à plusieurs titulaires ne compte qu'une fois dans la chaîne temporelle, même si `historique` conserve le détail par titulaire).
2. Pour chaque marché, calcule une date de fin **estimée** : `date_notification` + durée. La durée utilisée est soit la durée **réellement publiée** par la source (`duree_mois`, champ DECP — jamais disponible pour TED, cf. limites section 7), soit, si absente, la **durée médiane observée sur ce même code CPV** tous acheteurs confondus (`_duree_mediane_cpv`). Chaque résultat porte son `duree_source` (`"reelle"` ou `"inferee_famille_cpv"`) et **aucune durée n'est inventée** si ni l'une ni l'autre n'est disponible (`date_fin_estimee = None`).
3. Regroupe les marchés notifiés à moins de 30 jours d'intervalle (`FENETRE_GENERATION_JOURS`) en une même « vague » de notification (plusieurs lots d'un accord-cadre attribués ensemble ne doivent pas être lus comme une séquence de renouvellement).
4. Évalue la cohérence de la chaîne : une transition entre deux vagues est jugée cohérente si l'écart entre fin estimée et vague suivante reste sous 6 mois (`SEUIL_COHERENCE_MOIS`). Le niveau de confiance (`aucune`/`faible`/`moyenne`/`élevée`) dépend du nombre de vagues **et** du taux de cohérence de la chaîne, pas seulement du volume de marchés — un acheteur avec de nombreux marchés temporellement incohérents sur un CPV générique n'obtient jamais `élevée`.

Ce mécanisme se propage dans `fiche_de_faits.py`, qui dégrade explicitement la couverture d'un fait quand la donnée sous-jacente est estimée plutôt que publiée (`couverture_expiration` réduite de moitié si la durée est inférée par médiane CPV, nulle si aucune durée n'est disponible) — jamais un chiffre calculé présenté avec la même certitude qu'une donnée source.

## 6. Métriques

Le sujet (section 8) fixe 6 métriques et 5 pièges de démonstration. Le tableau ci-dessous les reprend tous : mesurés par un script quand c'est possible, garantis par construction du code sinon. Toutes les commandes ont été relancées le **02/12/2026** (PostgreSQL 16.15, machine au repos).

| Exigence (section 8 du sujet) | Cible | Résultat au 02/12/2026 | Commande |
|---|---|---|---|
| Précision résolution d'identité (France) | > 90 % | **92 %** (36/39) global, **100 %** (33/33) hors homonymie — cible atteinte | `mesurer_precision_resolution.py` |
| Précision de détection du sortant, sur cas connus | mesurée | **6/6 (100 %)** sur le SIREN, 1 cas exclu car indécidable ; confiance 7/7 | `mesurer_precision_sortant.py` |
| Taux d'affirmations sourcées | 100 % | **100 % par construction** : chaque fait porte une provenance non vide, imposée par le schéma Pydantic (note ci-dessous) | — |
| Taux d'hallucination | 0 | **0 %, garanti par la porte de vérification** : tout nombre, nom ou date absent de la fiche fait rejeter le texte (12 tests unitaires, démonstration `demo_porte_verification.py`) | `harnais_evaluation.py`, `demo_porte_verification.py` |
| Couverture | mesurée | **89 %** sur le cas riche (Cour des comptes, CPV 72220000), 0 % sur l'UGAP et l'acheteur inconnu | `mesurer_couverture_sections.py` |
| Coût et latence par briefing | mesurés | **0,00 €** (aucun LLM dans le chemin du bloc de décision) ; latence médiane **75 à 384 ms** selon le cas (75-80 ms cas riche et ambigu, 104-106 ms acheteur inconnu, 379-384 ms cas pauvre qui déclenche l'agent d'expansion ; deux exécutions de 5 répétitions) | `mesurer_cout_latence_briefing.py` |
| Piège « Acheteur sans historique » → données insuffisantes | déclenchement réel | **PASS** | `harnais_evaluation.py` |
| Piège « Concurrent hors France » → dégradé + déclaré | déclenchement réel | **PASS** — déclaré, couverture dégradée à 0,33, compté | `harnais_evaluation.py` |
| Piège « CPV mal saisi » → complété par similarité | déclenchement réel | **PASS** — cas réel découvert en base (CPV 72267100), 5 marchés à CPV différent retournés avec leur score, meilleur score 0,91 | `harnais_evaluation.py` |
| Piège « Changement de raison sociale » | résolution ou doute signalé | **PASS** — France Télécom → Orange (SIREN 380129866), via l'agent d'investigation (niveau 4b) | `harnais_evaluation.py` |
| Piège « Centrale d'achat » → limite de couverture signalée | déclenchement réel | **PASS** — UGAP, quel que soit le volume de marchés sous son SIRET | `harnais_evaluation.py` |
| Bloc de décision ≤ 10 lignes, couverture jamais à 100 % de façade | — | **PASS** — 8 lignes, couverture globale 0,89 | `harnais_evaluation.py` (11/11) |
| Cohérence du référentiel SIRENE | 8 contrôles | **8/8** (29,8 M unités légales, 43,7 M établissements, 98,4 % des SIRET titulaires couverts) | `verification_finale_sirene.py` |
| Suite de tests | — | **110 tests : aucun échec**, 4 à 5 ignorés quand un service externe (DuckDuckGo, BOAMP, clé Anthropic) ne répond pas ou n'est pas configuré — 105 réussis, 5 ignorés le 02/12/2026 | `pytest tests/` |

**Note sur les métriques « affirmations sourcées » et « hallucination ».** Aucun script ne calcule pour elles un pourcentage sur un échantillon de briefings : ce sont des garanties de construction. Le schéma Pydantic `Fait` (`scripts/schemas.py`) rend le champ `provenance` obligatoire pour chaque fait, et chaque fiche est validée à sa construction ; `scripts/verification_mecanique.py` rejette tout texte contenant un nombre, un nom d'entreprise ou une date absents de la fiche (12 tests unitaires dans `tests/test_verification_mecanique.py`). C'est ce que demande le sujet (section 4 : rendre la publication d'un chiffre inventé « structurellement impossible, pas seulement improbable »). La formulation exacte est donc « garanti par construction et vérifié par des tests unitaires », et non « mesuré à 100 % sur un échantillon » : je n'ai pas fait tourner le pipeline sur un grand volume de briefings variés pour le confirmer statistiquement.

**Note sur la métrique « coût et latence ».** Le 0,00 € ne vient pas d'un appel LLM peu coûteux : le chemin du bloc de décision (`construire_bloc_de_decision()`) n'appelle aucun LLM et ne fait aucun appel réseau. `scripts/bloc_de_decision.py` n'appelle ni `verbaliser_llm.py` ni aucun SDK LLM, `scripts/verbaliser.py` est un gabarit texte pur, et aucune clé LLM n'est configurée dans `.env`. Le SDK `anthropic` figure dans `requirements.txt` pour la verbalisation optionnelle (`scripts/verbaliser_llm.py`, `briefing.py --llm`), qui reste hors de ce chemin. La métrique mesure donc un pipeline sans LLM dans la boucle, pas le coût d'un appel LLM maîtrisé : le sujet (section 9) prévoyait une passerelle LLM interne, et je n'en ai pas eu besoin pour le bloc de décision (section 3).

## 7. Limites assumées

Limites de périmètre et de données, revérifiées en base (chiffres du README et de la base au 27-29/11/2026) :

- **Périmètre France seule.** Le titre du sujet dit « France et Union européenne », et le sujet laissait le choix en S1 (« France seule ou France+UE »). J'ai choisi la France seule : TED est interrogé avec le filtre `buyer-country=FRA`, et les avis d'institutions européennes ou d'acheteurs hors France sont écartés après réception (section 9.1). Les titulaires étrangers d'un marché français restent pris en compte (16 entreprises `ETRANGER`, piège « concurrent hors France »). Étendre à l'UE demanderait des référentiels d'entreprises équivalents à SIRENE dans chaque pays.
- **Filiales et structure de groupe non modélisées.** Aucun jeu de données de liens entre sociétés (groupe, filiales, successions) n'est chargé : `graphe_concurrentiel.py` traite les groupements et chaînes d'acheteurs, pas les groupes de sociétés, et l'agent d'investigation d'identité n'utilise pas la « structure de groupe » citée par le sujet. Deux filiales d'un même groupe apparaissent comme deux concurrents distincts. Une heuristique par adresse ou préfixe de SIREN produirait des rapprochements non fiables : j'ai préféré la documenter comme limite.
- **Homonymes stricts.** Plus de 100 entreprises s'appellent « SMILE » (113 candidats au score maximal) : sans contexte acheteur ni historique de renommage, le système signale le doute au lieu de choisir (3 cas sur 6 restent indécidables dans le jeu de test, section 4).
- **Identifiants inexploitables.** 30 marchés (9 DECP + 21 TED) restent sans acheteur exploitable après les niveaux 2, 3 et 4a ; 406 marchés CPV 72 sont exclus de gold faute de SIRET acheteur valide.
- **Chevauchement DECP/TED.** 611 doublons inter-sources sont flagués dans le périmètre CPV 72 (`doublon_probable_de`), jamais supprimés silencieusement ; la ligne DECP est retenue comme référence en gold.
- **Entreprises non retrouvées.** 19 entreprises `INTROUVABLE_API` (404 sur l'API Sirene) et 129 SIRET titulaires sans établissement dans le stock national (7 692 / 7 821 couverts, 98,4 %).
- **Pondération de l'acheteur.** Publiée seulement par les avis TED eForms : chiffrée pour 654 acheteurs sur 3 037 (55 % des marchés gold), « non disponible » ailleurs, par exemple pour la Cour des comptes dont les marchés sont sous les seuils européens.
- **Montants.** Les montants DECP sont souvent égaux au plafond d'un accord-cadre : la fourchette de prix est la moitié centrale des montants, toujours affichée « indicative », et les montants sous 1 € sont écartés (section 28).
- **TED : dates simplifiées.** `date_notification` et `date_publication` prennent la même valeur ; `duree_mois` reste `NULL` pour tous les marchés TED (aucune durée inventée dans `marches` ; l'inférence par médiane CPV n'intervient qu'en aval, dans `detecter_sortant.py`, section 5).
- **Rapprochement flou coûteux** sur les noms courts (`similarity()` contre 29,8 M lignes, jusqu'à ~50 s pour un nom fréquent). Il est mis en cache par nom pendant une exécution (section 23), ce qui a ramené la reconstruction de silver à environ 1 h.
- **Bronze non purgé automatiquement** : chaque chargement ajoute des lignes (versionnement) ; une politique de rétention serait nécessaire en production.

## 8. Écarts techniques avec le sujet et pistes d'extension

**Écarts techniques assumés** (en plus des limites de la section 7) :

- **Pappers/Infogreffe non connecté** (sujet, section 3). C'est la seule des 6 sources que je n'ai pas branchée : l'API est payante, aucune clé n'était disponible, et je n'ai pas voulu écrire un connecteur que je n'aurais jamais pu tester contre le service réel. La santé financière des concurrents n'est donc pas couverte.
- **LangGraph non utilisé.** Les 3 agents sont écrits en Python simple (`scripts/agent_*.py`), comme le sujet l'autorise : leurs décisions (quel axe d'élargissement essayer, quand s'arrêter, quel candidat garder) forment un espace énumérable, qu'une boucle Python explicite rend plus facile à tester et à rejouer qu'un graphe d'agents.
- **LLM via l'API Anthropic, pas une passerelle interne.** Le sujet (section 9) prévoit une « passerelle interne » pour le modèle de langage. La verbalisation optionnelle (`scripts/verbaliser_llm.py`, modèle `claude-haiku-5-5`) passe par le SDK officiel d'Anthropic, et **elle n'a jamais été appelée pour de vrai** : aucune clé API n'était disponible pendant le projet. Son code est couvert par des tests sans réseau, et le repli sur le gabarit déterministe est vérifié ; les deux tests qui interrogent l'API réelle sont ignorés sans clé. Le bloc de décision n'en dépend pas.
- **Outillage d'ingestion différent.** Le sujet suggère `pandas` et un parsing XML ; j'utilise DuckDB pour filtrer le Parquet DECP directement en SQL (sans le charger en mémoire) et je consomme TED et BOAMP en JSON via leurs API REST, qui ne demandent aucun parsing XML.

**Pistes d'extension :**

- **France et Union européenne** : interroger TED sans le filtre `buyer-country=FRA` et brancher des référentiels d'entreprises étrangers (registres nationaux, numéros de TVA via VIES).
- **Structure de groupe** : charger un jeu de liens entre sociétés pour regrouper les filiales d'un même concurrent.
- **Pondération sous les seuils européens** : lire le règlement de consultation des marchés que DECP ne détaille pas.
- **Verbalisation LLM** : la tester avec une vraie clé (ou la passerelle interne de l'entreprise), puis décider s'il faut la brancher par défaut sur le rapport détaillé.
- **Pappers/Infogreffe** : à connecter si une clé est disponible, pour ajouter la santé financière des concurrents.

## Conclusion

**Bilan par rapport au sujet.** Le système prend en entrée un acheteur et un objet de marché, et produit un bloc de décision de 8 lignes, sourcé, en moins d'une demi-seconde quand le code CPV est connu. Les 8 semaines du déroulement prévu sont couvertes (annexe B) : ingestion DECP et TED en architecture bronze/silver/gold avec filtrage CPV 72 en fin de chaîne, référentiel SIRENE national complet, résolution d'identité en cinq niveaux, détection du sortant, statistiques de concurrents et de prix, pondération de l'acheteur quand TED la publie, les trois agents prévus, une porte de vérification anti-hallucination, un point d'entrée (`briefing.py`) avec rapport détaillé, un harnais d'évaluation et une démonstration. Cinq des six sources recensées sont connectées.

**Métriques.** Les six métriques de la section 8 du sujet sont mesurées ou garanties par construction (section 6) : 100 % d'affirmations sourcées, 0 % d'hallucination grâce à la porte de vérification, 92 % de précision en résolution d'identité (cible > 90 %), 6/6 sur la détection du sortant, 89 % de couverture sur le cas riche, 0,00 € et 75 à 384 ms par briefing. Les cinq pièges du sujet sont reproduits et réussis (harnais 11/11), et les 110 tests automatisés passent, en dehors de ceux qui dépendent d'un service externe indisponible.

**Limites.** Le périmètre est la France seule, alors que le titre du sujet mentionne aussi l'Union européenne ; les filiales et la structure de groupe ne sont pas modélisées ; Pappers/Infogreffe n'est pas connecté ; la pondération de l'acheteur n'est connue que pour les acheteurs qui publient sur TED eForms ; les homonymes stricts restent signalés comme tels ; la verbalisation par LLM n'a jamais été testée avec une vraie clé (sections 7 et 8).

**Ce que j'en retiens.** Les défauts les plus sérieux que j'ai trouvés (annexe C) n'étaient visibles ni dans les tests ni dans les métriques : un plantage sur le cas le plus courant, un axe d'agent qui ne servait à rien, un import complet qui n'avait jamais abouti. Je ne les ai trouvés qu'en relançant les commandes sur les données réelles et en relisant le code jusqu'au dernier consommateur de chaque donnée. J'ai aussi appris à afficher ce que le système ne sait pas (couverture, confiance, « données insuffisantes ») plutôt qu'un résultat qui a l'air complet.

**Perspectives.** Étendre le périmètre à l'Union européenne, charger des liens de groupe entre sociétés, lire les règlements de consultation pour la pondération sous les seuils européens, tester la verbalisation par LLM avec la passerelle interne de l'entreprise, et connecter Pappers/Infogreffe si une clé est disponible (section 8).

---

## Annexes

### A. Instructions de reproduction (Windows, PowerShell)

À lancer à la racine du dépôt. PostgreSQL 16 est installé en mode portable (pas de service Windows) : il faut le démarrer après chaque redémarrage du PC.

```powershell
# Préparer l'environnement
powershell -ExecutionPolicy Bypass -File scripts\windows\demarrer_postgres.ps1
$env:PYTHONIOENCODING = "utf-8"   # accents dans la console
$env:HF_HUB_OFFLINE = "1"         # modèle d'embeddings chargé depuis le cache local

# Installation (une seule fois)
py -3.11 -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
# copier .env.example vers .env, renseigner DATABASE_URL et SIRENE_API_KEY
# installer pgvector, puis : psql -U stage_user -d marches_publics -f db\schema.sql

# Vérifications citées dans ce rapport
venv\Scripts\python.exe -m pytest tests/ -q
venv\Scripts\python.exe scripts\harnais_evaluation.py
venv\Scripts\python.exe scripts\mesurer_precision_resolution.py    # plus de 10 minutes
venv\Scripts\python.exe scripts\mesurer_precision_sortant.py
venv\Scripts\python.exe scripts\verification_finale_sirene.py
venv\Scripts\python.exe scripts\mesurer_cout_latence_briefing.py
venv\Scripts\python.exe scripts\mesurer_couverture_sections.py
venv\Scripts\python.exe scripts\demo_porte_verification.py

# Briefings de la démonstration
venv\Scripts\python.exe scripts\briefing.py --acheteur "cour des comptes" --cpv 72220000
venv\Scripts\python.exe scripts\briefing.py --acheteur "cour des comptes" --objet "audit de la sécurité des systèmes d'information"
venv\Scripts\python.exe scripts\briefing.py --acheteur 77605646700587 --cpv 72000000
venv\Scripts\python.exe scripts\briefing.py --acheteur 00000000000000 --cpv 72220000
```

Détail du pipeline de données complet (ordre d'exécution des scripts de chargement et de construction) : `README.md`, section « Pipeline de données ».

### B. Tableau récapitulatif des 8 semaines du sujet

Tableau S1-S8 repris du sujet (section 6, tableau de déroulement).

| Semaine | Objectif et livrable (sujet, section 6) | État vérifié | Preuve |
|---|---|---|---|
| S1 | Cadrage (exploration TED/DECP/BOAMP, schéma unifié, France seule ou France+UE) → note d'exploration et schéma cible | ✅ | `docs/note_exploration.md` (rédigée a posteriori le 02/12/2026) : constats par source (datés par semaine de stage), décision « France seule » et schéma cible ; schéma implémenté dans `db/schema.sql` |
| S2 | Ingestion TED/DECP CPV restreint, bronze/silver/gold, déduplication, versionnement → base interrogeable, volumétrie documentée | ✅ | `pytest tests/test_bronze_silver_gold.py` passe (3 tests) ; volumétrie au README |
| S3 | SIRENE et résolution d'identité, jeu de test annoté → précision de résolution mesurée | ✅ | 92% global / 100% hors homonymie (historique : 87%/97% au 10/08/2026, cf. section 4 et section 15) |
| S4 | Embeddings d'objets de marché, couche graphe, requêtes récursives → marchés similaires et traversées fonctionnels | ✅ | `pytest tests/test_marches_similaires.py tests/test_graphe_concurrentiel.py` passe ; couverture embeddings 100% (cf. README) |
| S5 | Détection du sortant, fréquences, distributions de prix, profil acheteur, métriques de couverture → fiche de faits complète sur un vrai marché | ✅ | `detecter_sortant.py` + `fiche_de_faits.py`, `pytest tests/test_detecter_sortant.py` passe, cf. section 5 |
| S6 | Agents d'expansion et d'identité (agent web si le temps le permet) → couverture améliorée sur les cas pauvres | ✅ | Les 3 agents implémentés — expansion pilotée par la couverture, investigation d'identité (cf. sections 3, 10, 11), enrichissement web (agent optionnel selon le sujet, ajouté le 31/08/2026, cf. section 15) ; `harnais_evaluation.py` ne liste plus aucun piège `NON IMPLÉMENTÉ` |
| S7 | Verbalisation, porte de vérification, bloc de décision, rapport détaillé → briefing lisible en 30 secondes | ✅ | `verbaliser.py`, `verification_mecanique.py`, `bloc_de_decision.py`, `briefing.py` (point d'entrée + rapport détaillé, ajouté le 30/09/2026, cf. section 22) ; `pytest tests/test_verification_mecanique.py tests/test_bloc_de_decision.py tests/test_briefing.py` passe (22 tests) |
| S8 | Harnais d'évaluation, mesures, rapport, démonstration → rapport, démo et README | ✅ | Harnais fonctionnel (11/11 au 02/12/2026, `harnais_evaluation.py`), **les 6 métriques de la section 8 du sujet sont désormais toutes mesurées** (`mesurer_precision_resolution.py`, `mesurer_precision_sortant.py`, `mesurer_cout_latence_briefing.py`, `verification_finale_sirene.py`, cf. section 6 et 12) ; démonstration écrite et répétée (`docs/archives/script_demonstration_10min.md`, déroulé minuté ; `docs/archives/guide_demonstration.md`, référence technique ; `scripts/demo_porte_verification.py`) et slides de soutenance (`docs/slides/`, 13 slides, cf. section 23) ; ce rapport est soumis à la validation de l'encadrant |

---

## Annexe C — Journal de vérification

Journal daté de mes vérifications et correctifs, du 10/08/2026 au 02/12/2026. Les numéros de sections (9 à 30) sont conservés pour les renvois du corps du rapport. Les chiffres de chaque section sont ceux de sa date ; les chiffres finaux sont dans la synthèse, la section 6 et la section 30.

### 9. Vérification par ré-exécution des résultats (10/08/2026)

Le jour même de la première rédaction, j'ai revérifié les chiffres des sections 4 à 6 en **relançant** les commandes citées, et pas seulement en relisant le texte.

**Incident d'environnement corrigé au préalable** : PostgreSQL 16 était arrêté au moment de cette vérification (`brew services list` : statut `error`), bloqué par un fichier `postmaster.pid` périmé référençant un processus sans rapport avec la base (PID 562, en réalité un service audio macOS). Résolu par arrêt/nettoyage/redémarrage du service (`brew services stop/start postgresql@16`) — aucune table n'a été modifiée par cette opération, `git status` ne montre aucune modification avant et après.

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

**Bilan** : je n'ai trouvé aucun écart entre le rapport et l'état réel du code, des tests et de la base au 10/08/2026. Les écarts avec les cibles du sujet à cette date (précision de résolution 87 %, deux métriques non mesurées, S6 non commencé) étaient déjà déclarés.

#### 9.1 Audit du code source (au-delà des chiffres déjà publiés)

Le même jour, j'ai relu le code des scripts du chemin critique pour vérifier que la **logique**, et pas seulement le résultat numérique, respecte le texte du sujet. Fichiers audités : `connectors/decp.py`, `connectors/ted.py`, `connectors/sirene.py`, `scripts/resolution_identite.py`, `scripts/detecter_sortant.py`, `scripts/fiche_de_faits.py`, `scripts/verbaliser.py`, `scripts/verification_mecanique.py`, `scripts/bloc_de_decision.py`, `scripts/marches_similaires.py`, `scripts/graphe_concurrentiel.py`, `scripts/harnais_evaluation.py`, `tests/test_bloc_de_decision.py`.

Points de conformité vérifiés ligne à ligne :

- **Vocabulaire imposé (section 2, tableau)** : `fiche_de_faits.py` (fonction `construire_fiche_de_faits`, autour de la ligne 84) construit chaque concurrent sous la forme littérale *« X (N/M attribution(s)) »* — jamais un pourcentage de part de marché — et `verbaliser.py`/`bloc_de_decision.py` reprennent cette chaîne telle quelle, sans reformulation qui réintroduirait un pourcentage. La fourchette de prix (`fourchette_prix_min/max`) est systématiquement rendue avec taille d'échantillon et la mention « indicatif », jamais comme un prix de marché ponctuel ; absente, elle est explicitement dite « non disponible » plutôt qu'omise silencieusement (testé aussi par `tests/test_bloc_de_decision.py::test_bloc_de_decision_gere_famille_sans_aucun_montant_publie`, cas réel d'un marché TED sans montant).
- **Anti-hallucination (section 4)** : `verification_mecanique.py` extrait tous les nombres du texte généré et les compare à l'ensemble des valeurs (et couvertures, en %) réellement présentes dans la fiche de faits ; un nombre absent de cet ensemble fait échouer la vérification. La fiche de faits elle-même (`fiche_de_faits.py`) ne construit aucun fait sans son champ `provenance` renseigné — vérifié par lecture directe des 9 faits produits, aucune branche du code n'omet ce champ.
- **Détection du sortant (section 4)** : `detecter_sortant.py` calcule une date de fin *estimée* (jamais affichée avec la certitude d'une donnée source), regroupe les marchés en « vagues » de notification pour ne pas confondre plusieurs lots d'un même accord-cadre avec une séquence de renouvellement, et dégrade le niveau de confiance quand la chaîne est temporellement incohérente plutôt que de se fier au seul volume de marchés — exactement l'algorithme demandé par le sujet.
- **Hiérarchie de résolution d'identité (section 5)** : `resolution_identite.py::resoudre()` applique bien l'ordre normalisation (niveau 2, déterministe) puis rapprochement flou (niveau 3, `pg_trgm`, uniquement en dernier recours) — jamais l'inverse — et une TVA étrangère est catégorisée `etranger` avant toute tentative de rapprochement flou, pour ne jamais la confondre avec un résultat français incertain.
- **Frontière vecteurs/relationnel (section 4)** : `marches_similaires.py` n'est appelé que pour le rapprochement d'objets de marché (embeddings) ; `graphe_concurrentiel.py` traite groupements et chaînes d'acheteur par `WITH RECURSIVE` sur les tables relationnelles existantes, sans table de graphe séparée — conforme à la prescription du sujet de ne jamais indexer par modèle de langage ce qui a une réponse exacte par requête.
- **Robustesse aux données réelles** : `connectors/ted.py` corrige deux biais constatés en conditions réelles plutôt que de faire confiance aux filtres de l'API TED — un code CPV hors périmètre pouvait se glisser dans `code_cpv` malgré le filtre de requête (45/273 avis concernés, corrigé par `_code_cpv_du_perimetre`), et des institutions UE hors France passaient le filtre `buyer-country=FRA` (Commission européenne, Parlement européen), corrigé par une revérification systématique après réception.
- **Harnais d'évaluation** : `harnais_evaluation.py` découvre dynamiquement ses cas de test réels en base (concurrent hors France, CPV mal saisi) plutôt que de coder un exemple figé en dur — un choix qui garde le harnais vrai à chaque exécution future plutôt que dépendant d'un instantané des données. Seul point noté sans être un défaut : `test_cpv_mal_saisi_complete_par_similarite` retourne toujours `ok = True` par construction (le mécanisme est jugé sur le fait qu'il retourne toujours un score, pas sur le fait de trouver un cas ≥ 0.6 à chaque exécution) — documenté explicitement en commentaire dans le script, pas un test qui se fait passer pour plus strict qu'il ne l'est.

**Bilan de l'audit de code** : la logique implémentée respecte le texte du sujet sur les points relus ; la seule réserve (le test « CPV mal saisi » toujours vrai) est expliquée ci-dessus.

### 10. Vérification du 16/08/2026 : agent d'expansion, bug trouvé et corrigé

Après la vérification du 10/08 (section 9), j'ai écrit `scripts/agent_expansion_couverture.py` (le deuxième des trois agents du sujet, section 4), son branchement dans `scripts/fiche_de_faits.py` et 5 tests (`tests/test_agent_expansion_couverture.py`). Avant de le committer, je l'ai vérifié de bout en bout.

**Incident d'environnement (même famille qu'au 10/08, cause différente)** : PostgreSQL 16 était de nouveau arrêté (`brew services list` : statut `error`), bloqué par un `postmaster.pid` périmé référençant cette fois le PID 560 — en réalité `imklaunchagent` (clavier), sans rapport avec la base. Résolu par le même protocole (`brew services stop`, suppression du fichier de verrou, `brew services start`) ; `git status` confirme qu'aucune donnée n'a été touchée par cette opération.

**Bug que j'ai trouvé en testant à la main** : le piège « marché passé par une centrale d'achat » (sujet, section 8) n'était en réalité **pas déclenché** dans le cas le plus probable en démonstration. `agent_expansion_couverture()` (et sa détection `detecter_centrale_achat()`) n'était appelée par `fiche_de_faits.py` que lorsque `nb_marches_famille < SEUIL_COUVERTURE_SUFFISANTE` (2) — c'est-à-dire seulement quand la requête directe est déjà pauvre. Or une centrale d'achat réelle comme l'UGAP a *typiquement beaucoup* de marchés sous son propre SIRET : testé sur `construire_bloc_de_decision("77605646700587", "72000000", "UGAP")` (SIRET UGAP réel, CPV générique), le système retournait avant correction un bloc de décision normal — « Sortant probable : ORANGE CYBERDEFENSE FRANCE (couverture: 33%) » — au lieu de signaler la limite de couverture attendue par le sujet. Le test unitaire de `tests/test_agent_expansion_couverture.py` (`test_agent_signale_centrale_achat_sans_expansion`) ne l'avait pas détecté parce qu'il appelle `agent_expansion_couverture()` directement, en contournant le point d'entrée réel (`fiche_de_faits.py`) — un test de la fonction isolée, pas du chemin bout en bout emprunté par une vraie fiche de faits.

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

**Bilan** : sur du code neuf, cette vérification a trouvé un défaut réel dans le cas le plus probable en démonstration (une centrale d'achat connue). Je l'ai corrigé et testé ; le reste du dépôt est inchangé.

### 11. Vérification du 18/08/2026 : agent d'investigation d'identité, un bug de fausse confiance trouvé et corrigé

J'ai ensuite écrit et vérifié `scripts/agent_investigation_identite.py` (le dernier des deux agents priorisés, cf. section 3), son intégration dans `scripts/resolution_identite.py` et `scripts/transformer_silver_marches.py`, et 4 nouveaux tests (`tests/test_agent_investigation_identite.py` — 5 à l'écriture initiale, 2 fusionnés en 1 lors de la revue ci-dessous pour réduire un doublon d'appel API).

**Découverte principale, avant tout code d'agent** : en concevant le niveau 4, j'ai relu `resoudre_par_similarite()` (niveau 3) et constaté un bug de fausse confiance déjà présent dans le pipeline validé aux sections 9 et 10. `ORDER BY score DESC LIMIT 1` sur une requête `pg_trgm` : en cas d'égalité exacte entre plusieurs SIREN (homonymie réelle, ex. « SMILE », 112-113 cas selon la méthode de comptage — cf. section 11.1 pour la mesure exacte), Postgres ne garantit aucun ordre entre ex-aequo — le résultat retourné était donc arbitraire, mais présenté avec `score_confiance=1.0`, la même certitude qu'une correspondance unique. Ce n'est pas un défaut du niveau 4 : c'est un défaut préexistant du niveau 3, seulement rendu visible en construisant le mécanisme censé le compléter. Corrigé : une égalité au score maximum retourne désormais un signal `ambigu=True` explicite plutôt qu'un pick au hasard.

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

**Bilan** : en construisant le niveau 4, j'ai trouvé un défaut dans le niveau 3, pourtant validé aux deux passes précédentes. La précision globale reste de 87 %, mais sans fausse confiance ; la hausse du résidu acheteur (25 → 33) est assumée.

#### 11.1 Relecture de code à froid et deuxième correctif (18/08/2026)

J'ai ensuite fait une relecture de code à froid, en repartant du code seul plutôt que de mes notes de conception, sur `resoudre_par_similarite`, `resoudre_par_continuite_acheteur`, `investiguer_via_historique_sirene`, la jointure ajoutée dans `transformer_silver_marches.py`, et les tests — en vérifiant chaque point directement contre la base réelle et l'API SIRENE plutôt que par lecture seule.

**Bug confirmé et corrigé** : la requête de `resoudre_par_similarite` limitait la détection d'ex-aequo à `LIMIT 10`, alors que le docstring de la fonction citait lui-même des cas à 112-113 homonymes (« SMILE ») comme justification du mécanisme. Vérifié empiriquement : sur « SMILE », 113 candidats à `score=1.0`, dont seuls 10 étaient vus par `candidats_ambigus`, le reste tronqué arbitrairement (Postgres ne garantissant aucun ordre entre ex-aequo). Impact réel : `candidats_ambigus` alimente directement le niveau 4a (continuité), utilisé en production dans `transformer_silver_marches.py` — un faux négatif silencieux était possible dès que le bon SIREN ne figurait pas dans les 10 retenus.

**Correction et complication rencontrée** : remplacé par une requête SQL unique (CTE + sous-requête `MAX(score)`) calculant l'égalité entièrement côté serveur PostgreSQL. Une première tentative de correctif (deux requêtes séparées, le score maximum rebindé en paramètre Python pour la seconde) a en réalité **cassé la fonction** (`IndexError` reproduit sur le jeu de test réel) : `similarity()` retourne un type `real` (simple précision) côté PostgreSQL, et le comparer à un `float` Python rebindé en paramètre n'est pas fiable bit à bit sur toutes les valeurs. La version finale ne fait jamais transiter le score par Python avant la comparaison d'égalité — corrigé, revérifié (113 candidats SMILE, 42 BELHARRA, plus de plantage), `pytest tests/` et `harnais_evaluation.py` de nouveau au vert, rebuild bronze→gold relancé (chiffres du tableau ci-dessus déjà mis à jour avec ce correctif).

**Instabilité constatée en conditions réelles** : la relecture avait signalé que `tests/test_agent_investigation_identite.py` faisait plusieurs appels réseau réels vers la même requête ("FRANCE TELECOM") sans délai entre eux, contrairement à `agent_investigation_identite.py` qui respecte un délai de 2s. Ce risque s'est concrétisé le jour même : une exécution de `pytest tests/` a fait échouer `test_historique_sirene_ignore_les_homonymes_actuels` (`resultat is None`), alors qu'un ré-essai isolé, quelques secondes plus tard, passait sans modification de code — un aléa réseau/quota transitoire, absorbé silencieusement par la dégradation gracieuse de `investiguer_via_historique_sirene` (`except Exception: return None`), indiscernable d'un vrai échec de logique. Corrigé en fusionnant les deux tests qui répétaient exactement le même appel API (`test_historique_sirene_retrouve_orange_via_france_telecom` et `test_historique_sirene_ignore_les_homonymes_actuels`) en un seul, réduisant d'un tiers les appels réseau redondants dans la suite — pas une élimination totale du risque (cohérent avec la philosophie du projet de toujours utiliser des données réelles, jamais de mock), mais une réduction proportionnée de sa fréquence.

**Bilan** : la relecture a trouvé un bug à impact réel que ma première vérification avait manqué, et mon premier correctif a lui-même provoqué un plantage avant la version stable.

### 12. Vérification du 19/08/2026 : les 2 dernières métriques de la section 8 du sujet

Les 6 métriques de la section 8 avaient 4 lignes mesurées et 2 explicitement signalées comme non mesurées (précision de détection du sortant sur cas connus, coût et latence par briefing — cf. section 6). Cette section documente leur construction et leur mesure, sans agent ni modification du code de production (`detecter_sortant.py`, `fiche_de_faits.py`, `bloc_de_decision.py` sont inchangés) : uniquement deux nouveaux scripts de mesure et un jeu de test annoté, sur le même modèle méthodologique que `mesurer_precision_resolution.py`.

#### 12.1 Précision de détection du sortant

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

#### 12.2 Coût et latence par briefing

**Coût — vérifié par lecture directe des imports, pas une estimation** : `grep` sur `scripts/fiche_de_faits.py`, `scripts/detecter_sortant.py`, `scripts/bloc_de_decision.py`, `scripts/agent_expansion_couverture.py`, `scripts/verbaliser.py`, `scripts/verification_mecanique.py` — aucun de ces fichiers n'importe `requests` ni `connectors.sirene`. L'API SIRENE n'intervient que dans des scripts de pipeline hors ligne (`completer_via_api_sirene.py`, `agent_investigation_identite.py` en mode `__main__`), jamais dans le chemin de génération d'un briefing. **Coût par briefing : 0,00 EUR**, garantie structurelle du code (aucune passerelle LLM configurée, `verbaliser.py` est un gabarit texte), pas une estimation.

**Latence** : `python scripts/mesurer_cout_latence_briefing.py` chronomètre `construire_bloc_de_decision()` (le chemin complet réellement emprunté par un utilisateur) sur 3 cas représentatifs, 5 répétitions chacun — mesuré le 19/08/2026 sur cette machine :

| Cas | min | médiane | max |
|---|---|---|---|
| Cas riche (Cour des Comptes) | 29 ms | 37 ms | 106 ms |
| Cas pauvre/ambigu (Pyrénées-Orientales) | 29 ms | 30 ms | 36 ms |
| Données insuffisantes (acheteur inconnu) | 48 ms | 54 ms | 84 ms |

Latences de l'ordre de la dizaine à la centaine de millisecondes, cohérentes avec un chemin purement SQL sur une base locale (aucun appel réseau) — le cas « données insuffisantes » n'est pas le plus rapide malgré un résultat plus court, car il exécute quand même la détection de centrale d'achat et la tentative de l'agent d'expansion avant de conclure à l'absence de données (comportement voulu, cf. section 3).

**Bilan** : les 6 métriques du sujet sont mesurées à partir de cette date, sans modification du code de production.

### 13. Relecture de code du 20/08/2026 : 3 défauts trouvés dans les scripts de mesure de la section 12

Comme aux sections 9 à 11, j'ai relu à froid `scripts/mesurer_precision_sortant.py`, `scripts/mesurer_cout_latence_briefing.py` et `tests/donnees/jeu_test_detecter_sortant.csv`, en ré-exécutant chaque point contre la base réelle plutôt que par lecture seule. J'y ai trouvé trois défauts réels, tous corrigés.

**1. Division par zéro latente** (`mesurer_precision_sortant.py`) : si le jeu de test venait à contenir plus de cas exclus (ambigus) que de cas évaluables, `precision = nb_corrects / len(evaluees)` plante avec `ZeroDivisionError` — reproduit en isolant un jeu de test à un seul cas ambigu. Non déclenché par le jeu de test actuel (6 cas évaluables sur 7), mais un vrai bug latent. Corrigé : `precision` vaut désormais explicitement `None` avec un message clair si tous les cas sont exclus, plutôt qu'un plantage.

**2. Cas de latence mal étiqueté, chemin coûteux jamais testé** (`mesurer_cout_latence_briefing.py`) : le cas « Département des Pyrénées-Orientales », étiqueté `"pauvre/ambigu"`, a `nb_marches_famille = 6 ≥ 2` (`SEUIL_COUVERTURE_SUFFISANTE`, `scripts/agent_expansion_couverture.py`) — il ne déclenche donc **jamais** l'agent d'expansion (confirmé : `elargissement_applique` absent de sa fiche de faits). Sa confiance est faible à cause d'un accord-cadre multi-titulaires alternés, pas d'un manque de données — une propriété différente que l'étiquette conflatait. Conséquence : aucun des 3 cas testés n'exerçait les axes coûteux de l'agent d'expansion (CPV parent, jointures NAF/département). J'ai trouvé un cas réel qui le déclenche effectivement (SIRET `05750620600036`, CPV `72500000`, 1 seul marché en base) et mesuré l'écart : **~150 ms contre ~30 ms** pour les cas qui n'élargissent pas la recherche — un ordre de grandeur que le premier jet du script ne mesurait pas du tout. Corrigé : ce cas remplace l'ancien dans `CAS_TEST`, avec un commentaire expliquant pourquoi il diffère du cas ambigu (conservé séparément, correctement réétiqueté).

**3. Biais de premier appel non amorti** (`mesurer_cout_latence_briefing.py`) : j'ai mesuré, sur 10 appels individuels au cas riche, que le tout premier appel du script (`144 ms`) est ~4x plus lent que le régime stable qui suit (`~29-34 ms`) — coût de démarrage (connexion PostgreSQL, plan de requête froid), pas une propriété du cas testé. Avec seulement 5 répétitions et sans préchauffage, ce biais gonflait artificiellement le `max` rapporté pour le premier cas de la liste (`CAS_TEST`), visible dans les chiffres initiaux de la section 12.2 (`max=106 ms` sur le cas riche, contre `36 ms` après correctif). Corrigé : un appel de préchauffage (non chronométré) précède désormais chaque série de mesures.

**Chiffres corrigés, revérifiés après les 3 correctifs** (remplacent ceux de la section 12.2, qui restent visibles ci-dessus par transparence plutôt qu'édités rétroactivement) :

| Cas | min | médiane | max |
|---|---|---|---|
| Cas riche (Cour des Comptes) | 30 ms | 31 ms | 36 ms |
| Cas pauvre, déclenche l'agent d'expansion (SIRET 05750620600036) | 144 ms | 152 ms | 164 ms |
| Cas ambigu, n'élargit pas la recherche (Pyrénées-Orientales) | 31 ms | 34 ms | 37 ms |
| Données insuffisantes (acheteur inconnu) | 44 ms | 46 ms | 55 ms |

**Revérification globale après les 3 correctifs** : `pytest tests/` 42/42 (inchangé), `python scripts/mesurer_precision_sortant.py` toujours 6/6 (100%) sur le SIREN du sortant (les 3 défauts trouvés ne touchaient pas la logique de correction du SIREN elle-même, seulement l'agrégation du score et le choix des cas de latence).

**Bilan** : trois défauts réels dans mes scripts de mesure, visibles seulement en les relançant contre la base réelle.

### 14. Relecture de code du 20-21/08/2026 : premier bug critique du dépôt (plantage en production)

Cette fois, j'ai relu l'ensemble du code de production, et pas seulement les fichiers récemment modifiés. J'ai trouvé un **bug qui fait planter le chemin principal du produit**, `construire_bloc_de_decision()`, dans le cas le plus courant en pratique.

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

**Bilan** : c'est le bug le plus grave de toute la série — un plantage reproductible sur le chemin principal, que la suite de tests ne couvrait pas. Corrigé et couvert par un test de régression.

### 15. Vérification totale du 31/08/2026 : troisième agent, résolution des entrepreneurs individuels, et audit du dépôt entier

J'ai relancé toutes les commandes de mesure citées dans ce rapport, comme aux sections 9 à 14.

**Point de départ** : mon dernier commit (`e0a44f2`) contenait du code que je n'avais pas encore documenté dans ce rapport ni dans le README — l'agent d'enrichissement web (`scripts/agent_enrichissement_web.py`, `connectors/web_ouvert.py`, niveau 5 de la hiérarchie de résolution d'identité) et la résolution des entrepreneurs individuels (`resoudre_personne_physique`, niveau 3 étendu, `scripts/resolution_identite.py`). Le README et ce rapport décrivaient encore l'état d'avant ce commit (« seul l'agent web reste hors périmètre », précision 87%/97%) — un écart de documentation, pas de code, corrigé dans cette section et dans le README.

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

**Bug critique trouvé dans `.gitignore`** : mon commit du 31/08 avait remplacé l'entrée `data/` (tout le dossier ignoré) par `data/*.dump` (seuls les fichiers `.dump` *dans* `data/` ignorés) — une régression réelle, contraire à l'intention énoncée dans le message de commit (« Ajoute aussi `*.dump` au `.gitignore` »). Conséquence vérifiée par `git check-ignore` : les ~17 Go de fichiers stock SIRENE (`data/sirene/`), les ~233 Mo de Parquet DECP (`data/decp/`), et une sauvegarde de 1,7 Go à la racine du dépôt (`sauvegarde_projet.dump`, non couverte non plus car hors de `data/`) n'étaient **plus ignorés du tout** — exposés à un `git add -A` accidentel. Corrigé : `data/` (dossier entier, comme avant le 31/08) et `*.dump` (bare, couvre aussi la racine) ; revérifié par `git check-ignore -v` sur les trois chemins concernés, tous désormais correctement ignorés.

**Message de sortie de `harnais_evaluation.py` corrigé** : le message final affichait encore « Seul l'agent d'enrichissement web ... reste hors périmètre » alors que ce commit l'avait déjà rendu faux — corrigé pour refléter les 3 agents implémentés, avec la même réserve sur la fragilité réseau du niveau 5 que documentée ci-dessus.

**Documentation mise à jour en conséquence** : README (section « Résolution d'identité » — tableau, niveau 3 étendu, niveau 5, étape d'installation `migration_004` ; section « Prochaines étapes » — S6 complet), `docs/archives/guide_demonstration.md` et `docs/archives/script_demonstration_10min.md` (précision 87%→92%, nombre de tests, mention des 3 agents), ce rapport (scope en tête de document, section 6, section 8, annexe B).

**Écarts réels restants, confirmés inchangés par cette passe** (aucun n'est un oubli, tous documentés depuis les sections précédentes) :
- **Pydantic/JSON Schema non utilisés** (sujet, section 9) — reconfirmé par `grep` sur `requirements.txt` et l'ensemble de `scripts/`/`connectors/` le 31/08/2026 : toujours aucune occurrence.
- **BOAMP et Pappers/Infogreffe non connectés** (sujet, section 3) — reconfirmé par `grep` sur `connectors/` : toujours seulement `decp.py`, `sirene.py`, `ted.py`, `web_ouvert.py`.
- *Mise à jour du 04/11/2026 : deux de ces écarts sont depuis levés — Pydantic/JSON Schema sont utilisés (`scripts/schemas.py`, `schema/fiche_de_faits.schema.json`, `schema/bloc_de_decision.schema.json`, validation systématique de chaque fiche et de chaque bloc) et BOAMP est connecté (`connectors/boamp.py`, recoupement seul). Restent : Pappers/Infogreffe (API payante) et la pondération acheteur (aucune source ne la publie).*
- **Pondération acheteur** — toujours `"non disponible"` par construction, aucune source connectée ne la publie. *Levé le 27/11/2026 : calculée depuis les critères d'attribution TED eForms (section 26).*
- Ces trois écarts demandent soit une nouvelle source de données (BOAMP, Pappers, RC/CCTP), soit une refonte structurelle des sorties (Pydantic) — un travail de nature différente d'une vérification/correction, hors périmètre de cette passe.

**Bilan** : deux échecs de tests dus au réseau, un message devenu faux et une précision meilleure que ce que la documentation affichait (92 %, cible atteinte sans exclure l'homonymie).

### 16. Vérification totale du 01/09/2026 : import complet, BOAMP, Pydantic/JSON Schema, et correctifs post-migration

J'ai livré deux évolutions le 31/08/2026, après avoir rédigé la section 15 ; je les décris ici, avec la vérification complète du dépôt que j'ai menée le 01/09/2026.

**1. Passage à l'import complet, filtrage CPV en aval.** Consigne de mon encadrant : *la base doit importer toutes les données puis nettoyer, jamais une sélection manuelle à l'import.* Bronze et silver (`bronze_decp_marches`, `bronze_ted_notices`, `silver_marches`, `silver_attributions`) ne filtrent plus par CPV — France/3 ans, tous secteurs (~1,18M lignes DECP, ~8 600 avis TED). Le périmètre CPV 72xxxxxx du sujet (section 6) est appliqué **uniquement** dans `scripts/construire_gold_marches.py` (`WHERE code_cpv LIKE '72%'`), jamais à l'import — filtrer avant le chargement aurait écarté définitivement, sans trace, tout marché mal étiqueté à la source (le sujet documente lui-même, section 3, que les codes CPV DECP sont *« saisis approximativement »*). Migration d'index dédiée (`db/migration_005_index_cpv_silver.sql`, index de motif sur `silver_marches.code_cpv`) nécessaire à cette échelle (~40x plus de lignes qu'avant).

**2. Source BOAMP connectée** (`connectors/boamp.py`, sujet section 3 : *« BOAMP, France avis, Moyenne, Recoupement et détection »*). Exploration en conditions réelles (sujet, S1) : BOAMP ne publie aucun SIRET (ni côté titulaire ni côté acheteur, vérifié sur plusieurs avis réels), contrairement à DECP — utilisé donc strictement dans son rôle documenté par le sujet, jamais comme source d'identité ni d'ingestion gold. `scripts/charger_cache_boamp.py` met en cache les avis « Résultat de marché » (CPV72/France/3 ans) ; `scripts/detecter_recoupement_boamp.py` recoupe ce cache contre gold (acheteur normalisé + CPV4 + fenêtre de date) et rapporte les avis sans correspondance détectée, en lecture seule.

**3. Pydantic et JSON Schema** (sujet, section 9 : *« Sorties structurées : Pydantic et JSON Schéma, validation systématique »*, écart documenté aux sections 9 et 15 ci-dessus). `scripts/schemas.py` définit `FicheDeFaits`/`Fait` et `BlocDeDecision`, tous deux validés systématiquement en sortie (`scripts/fiche_de_faits.py`, `scripts/bloc_de_decision.py`) — une couverture hors [0,1], une provenance vide, ou un bloc de plus de 10 lignes (la contrainte du sujet, section 2, devient une validation structurelle) lèvent une erreur immédiate. `python scripts/schemas.py` régénère `schema/fiche_de_faits.schema.json` et `schema/bloc_de_decision.schema.json`, un fichier JSON Schema indépendant du code Python. Testé (`tests/test_schemas.py`, 6 cas).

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

**Bilan** : deux régressions dues au changement d'architecture (embeddings non régénérés, catégorisation SIRENE incomplète), corrigées. Le dépôt couvre alors 5 des 6 sources et les 3 agents.

### 17. Vérification totale du 02/09/2026 : verbalisation par LLM, et deux bugs réels trouvés et corrigés

J'ai livré deux évolutions le 01/09/2026 après la vérification du matin (section 16) ; je les décris ici, avec la relecture ligne à ligne des scripts restants que j'ai faite le 02/09/2026.

**1. Verbalisation par LLM ajoutée (`scripts/verbaliser_llm.py`), comblant un écart déclaré dans les sections précédentes.** Le sujet (section 4, "Mécanisme anti-hallucination" ; section 9, "Modèle de langage : passerelle interne") décrit un cycle génère → vérifie → régénère par un modèle de langage — jusqu'ici absent de ce dépôt (`scripts/verbaliser.py` restait un gabarit texte pur, sans aucun appel LLM, écart documenté sections 3, 8 et 16 ci-dessus). `verbaliser_via_llm()` ajoute ce cycle : SDK Anthropic officiel (`ANTHROPIC_API_KEY`), modèle `claude-haiku-4-5` (le moins cher de la gamme — tâche fermée de reformulation d'une fiche déjà validée, pas de raisonnement ouvert), vérification par `verification_mecanique.py` après chaque génération, régénération signalant explicitement les valeurs rejetées (`MAX_TENTATIVES=3`), puis repli sur le gabarit déterministe de `verbaliser.py` en cas d'échec répété, d'erreur réseau/authentification, de refus du modèle ou d'absence de clé — jamais de crash, jamais un texte non vérifié livré. **Ce n'est pas encore le chemin par défaut du produit** : `scripts/bloc_de_decision.py` (le bloc de décision, sortie principale du sujet section 2) ne construit ses lignes qu'à partir des faits de la fiche, sans jamais appeler `verbaliser.py` ni `verbaliser_llm.py` ; `verbaliser_via_llm()` reste une alternative disponible pour un futur rapport détaillé en prose (le "complément optionnel" du sujet, section 2), pas branchée sur le chemin de production mesuré en section 6. La mesure "coût et latence par briefing = 0,00 EUR" (section 6 ci-dessus) reste donc exacte et inchangée : elle porte sur `construire_bloc_de_decision()`, qui n'invoque toujours aucun LLM, que `verbaliser_via_llm()` existe par ailleurs ou non.

**2. Bugs trouvés en relisant tout le dépôt (`scripts/`, `connectors/`, `db/`), le 02/09/2026** : j'ai cherché les endroits où le code contredit sa propre documentation ou le texte du sujet.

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

**Bilan** : le bug B touchait le point d'entrée principal sur un cas réel. Il était passé inaperçu parce que le test censé le couvrir visait un cas dont les données avaient changé : un test qui interroge la base réelle peut cesser de tester ce qu'il prétend tester.

### 18. Vérification totale du 03/09/2026 : un bug réel supplémentaire trouvé et corrigé dans `detecter_sortant.py`

J'ai relu ligne à ligne `scripts/detecter_sortant.py` (pas relu en détail depuis la section 14), en cherchant deux calculs censés porter sur le même marché qui pourraient diverger — un type de bug déjà rencontré aux sections 11, 14 et 17.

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

**Bilan** : le bug touchait l'échéance, pas l'identité du sortant, ce qui le rendait invisible pour la métrique de précision ; je ne l'ai trouvé qu'en comparant directement les deux valeurs sur un cas réel.

### 19. Vérification totale du 03/09/2026 (suite) : l'axe « acheteurs comparables » de l'agent d'expansion ne servait à rien

Le même jour, en poursuivant ma relecture jusqu'à l'agent d'expansion (`scripts/agent_expansion_couverture.py`), j'ai trouvé un écart entre ce que le code **prétend** faire (docstring, README, ce rapport) et ce qu'il fait **réellement**.

**Constat** : le sujet (section 4) prévoit quatre axes d'expansion — « acheteurs comparables, périmètre géographique, CPV parent, fenêtre temporelle ». Les axes « acheteurs comparables » et « périmètre géographique » calculaient bien une liste d'acheteurs comparables (`_acheteurs_meme_naf`, même NAF, département puis national) et la traçaient dans `expansions_appliquees` (visible dans le fait `elargissement_applique` du bloc de décision). Mais cette liste n'était **jamais utilisée** ensuite : `scripts/fiche_de_faits.py` ne lisait jamais `expansion["acheteurs_comparables"]`, et `resultat["historique"]` (qui alimente `concurrents_observes` et `fourchette_prix_min/max`) provenait exclusivement de `detecter_sortant()` sur le seul acheteur d'origine. Le docstring du module et la documentation (README, ce rapport, section 3 et 8) affirmaient pourtant explicitement que cet axe servait à « élargir les statistiques de prix/concurrents » — une affirmation fausse en l'état, vérifiée par recherche exhaustive (`grep acheteurs_comparables scripts/ tests/`) : aucun appelant ne lisait ce champ, et aucun test n'exerçait son effet réel sur les chiffres affichés.

**Corrigé** (changement plus important que les correctifs précédents) :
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

**Bilan** : un axe entier de l'agent d'expansion ne servait à rien depuis son introduction, alors que la documentation affirmait le contraire. Depuis, je relis toujours la chaîne complète jusqu'au dernier consommateur d'une donnée.

### 20. Vérification totale du 16-17/09/2026 : le rebuild post-migration n'avait jamais abouti, optimisation de coût, et dérive gold

J'ai migré le projet du MacBook utilisé jusqu'à la section 19 vers un PC Windows 11 (MSI) : nouveau `venv` (Python 3.11.9), PostgreSQL 16, puis j'ai relancé l'ensemble du pipeline et des vérifications. C'est la seule migration de machine du projet.

**Point de départ** : mon dernier commit (`b6e587e`, section 19) décrivait un état — import complet, résolution d'identité niveau 4, agents des trois types — que la base réelle sur cette machine ne reflétait pas. `pytest tests/` échouait sur 2 tests, dont un ancré directement dans le principe de la section 16 (*« bronze et silver ne filtrent plus par CPV »*) : `test_silver_marches_contient_bien_du_hors_perimetre_cpv` trouvait `silver_marches` **entièrement** restreinte au périmètre CPV72 (0 ligne hors périmètre), alors que le README l'affirme non filtrée depuis le 31/08/2026. `silver_marches` comptait 26 896 lignes — l'échelle de gold, pas celle documentée pour silver (952 024 lignes). Cause trouvée par lecture des journaux locaux : deux tentatives de rebuild (`transformer_silver_20260907_121837.log`, `transformer_silver_20260909_104208_run2.log`) s'étaient arrêtées **immédiatement**, fichiers de log vides — un plantage au tout premier `print()` accentué du script, la console Windows par défaut n'étant pas en UTF-8. J'avais commencé à corriger ce point (garde `sys.stdout.reconfigure(encoding="utf-8")` sur 11 scripts) et à ajouter un retry/backoff sur les erreurs 429 de l'API TED (pagination complète sans filtre CPV, ~410 pages, 429 constaté le 03/09/2026), sans l'avoir testé ni committé : je l'ai terminé et vérifié ici.

**1. Rebuild naïf : coût prohibitif, jamais tenté jusqu'au bout avant cette passe.** En relançant `transformer_silver_marches.py` avec le correctif d'encodage, j'ai compris pourquoi le rebuild n'aboutissait pas : les niveaux 2/3 de résolution d'identité (`_resoudre_acheteurs_niveaux_2_3`, `_resoudre_titulaires_niveaux_2_3`) s'appliquaient à **tout** le périmètre non filtré. Mesuré par requête directe sur bronze avant d'attendre la fin du rebuild : **~47 000 identifiants distincts** à résoudre côté TED (acheteurs + titulaires confondus) contre ~300 documentés pour le seul périmètre CPV72 (sections 3-4) — l'import complet couvre désormais tous les secteurs, pas seulement les services informatiques. `resoudre_par_similarite()` (`pg_trgm` contre 29,8M lignes) coûtant jusqu'à plusieurs secondes par appel, une projection sur ce volume donnait plusieurs heures — j'ai interrompu cette première tentative une fois le problème confirmé.

**2. Correctif : borner le coût, jamais les données.** Les niveaux 2/3 restent appliqués sur `silver_marches`/`silver_attributions` complètes et non filtrées (aucune ligne perdue, le principe de la section 16 reste intact) — seule l'**étape d'enrichissement coûteuse** est restreinte au périmètre CPV72 (`PREFIXE_CPV_PERIMETRE`, même constante que `construire_gold_marches.py`), puisque `construire_gold_marches.py` exclut de toute façon tout le reste. Volume mesuré après correctif : ~2 000 identifiants distincts. Rebuild complet exécuté en ~12 minutes.

**3. Dérive gold découverte en resynchronisant la volumétrie du README.** En recalculant la volumétrie post-rebuild pour le README, l'arithmétique ne reconciliait pas : silver en périmètre (1 042 553 − 1 014 393 = 28 160) moins les exclusions documentées (391 sans acheteur + 470 doublons = 861) donnait 27 299 marchés attendus, mais `SELECT COUNT(*) FROM marches` en retournait 29 351 — 2 052 de trop. Cause : `construire_gold_marches.py` est **purement additif** (`ON CONFLICT DO NOTHING` partout, jamais de suppression) — correct pour un chargement incrémental normal, mais après un rebuild qui change l'ensemble des lignes valides de silver (nouvelle fenêtre de données, nouvelle résolution d'identité), les anciennes lignes gold qui ne correspondent plus à rien en silver restent en place indéfiniment. **Ce même défaut explique rétroactivement une incohérence jamais remarquée dans les rapports précédents** : le calcul équivalent à la section 16 (952 024 − 927 079 − 30 − 39 = 24 876) ne correspondait déjà pas au chiffre publié de 26 903 marchés — un écart de 2 027 lignes, de la même nature, resté invisible faute d'avoir jamais été recalculé explicitement.

**Correctif appliqué, conformément à la règle de sécurité des suppressions du README** : sauvegarde horodatée (`backup_marches_20260916`, `backup_attributions_20260916` — 2 052 et 2 488 lignes respectivement, comptées avant toute suppression), puis suppression (`DELETE FROM attributions` avant `DELETE FROM marches`, ordre imposé par la contrainte de clé étrangère). `construire_gold_marches.py` compte désormais ce type de dérive à chaque exécution et affiche un avertissement explicite si elle n'est pas nulle — jamais de suppression automatique, seulement un signal ; le nettoyage reste un geste manuel et supervisé, comme le reste des suppressions de ce dépôt.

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

**Bilan** : l'import complet n'avait jamais abouti sur cette machine, et gold accumulait des lignes obsolètes depuis l'origine. J'ai trouvé les deux en recalculant les chiffres publiés au lieu de les recopier.

### 21. Correctif du 26/09/2026 et vérification totale du 29/09/2026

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

### 22. Audit complet contre le sujet du 30/09/2026 : porte de vérification, point d'entrée et rapport détaillé

J'ai relu le sujet section par section en le comparant au code, puis tout relancé sur la base réelle. J'ai trouvé quatre défauts de la porte anti-hallucination et deux livrables manquants, que j'ai reproduits avant de les corriger.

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

**Non vérifié** : la verbalisation par un vrai appel LLM (`ANTHROPIC_API_KEY` absente du `.env` au moment de l'audit) ; la reconstruction de silver (`TRUNCATE` + repeuplement de 2,1 M de lignes, en une transaction) n'a pas été relancée pendant cet audit (plus de 3 h de traitement) ; le rechargement bronze n'a pas été relancé non plus : depuis le Parquet DECP en cache (03/08/2026), il n'ajouterait qu'une copie des mêmes lignes à une table append-only — une mise à jour réelle suppose de retélécharger les sources, décision de mise à jour des données plutôt que de vérification.

**Constat de périmètre** : la fenêtre « 3 ans » s'applique à la date de *publication* (première publication en gold : 03/08/2023), pas à la date de notification. 5 946 des 27 299 marchés gold (22 %) ont été notifiés avant cette date — marchés pluriannuels ou publiés tardivement, dont 31 seulement avant 2020 (le plus ancien : 28/11/2016). L'historique réellement couvert par les notifications est donc plutôt de 3 à 6 ans, cohérent avec les « 3 à 5 ans » du sujet ; documenté ici plutôt que filtré, puisque ces marchés alimentent légitimement les chaînes de renouvellement.

### 23. Réinstallation de l'environnement de base de données et vérification totale du 04/11/2026

**Contexte.** J'ai réinstallé l'environnement de base de données sur le même PC Windows 11 (MSI), utilisé depuis la migration de septembre (section 20) : PostgreSQL 16.15 en mode portable (`%USERPROFILE%\pgsql16` — l'installeur officiel exige une élévation UAC), à la place du service Windows configuré le 29/09 (section 21), pgvector 0.8.6 depuis un binaire précompilé, pg_trgm 1.6. Le dump de sauvegarde était tronqué dès sa création sur les deux tables du stock SIRENE : celles-ci ont été rechargées depuis les fichiers officiels INSEE (29 803 585 unités légales, 43 700 154 établissements — chiffres identiques au chargement précédent). Silver et gold ont ensuite été reconstruits (points 1 et 2).

**1. Silver jamais reconstruit après le chargement bronze du 30/09.** Le chargement DECP du 30/09/2026 publie un nouveau format d'uid (`acheteur||id||'_'||cpv`, correctif `0dcd124`), mais le rebuild silver lancé ce jour-là s'est interrompu après plus de 3 h : transaction unique, annulée en entier, silver restait au 26/09. Vérifié avant relance que la nouvelle clé ne crée pas de doublons : les 20 323 couples (acheteur, id) à plusieurs CPV sont de vrais marchés distincts (lots, ou acheteurs réutilisant un même id), que l'ancien format perdait. Le rapprochement flou (niveau 3) est désormais mis en cache par nom, partagé entre acheteurs et titulaires (il ne dépend pas de l'acheteur ; jusqu'à ~50 s par appel sur un nom courant), et le script affiche sa progression. Rebuild complet en 1 h 29 : `silver_marches` 1 146 879 lignes, `silver_attributions` 1 163 157.

**2. Gold reconstruit.** `construire_gold_marches.py` étant purement additif, le nouveau format d'uid rendait obsolètes 24 175 des 27 299 marchés gold (mêmes marchés sous un nouvel identifiant) : sans nettoyage, gold aurait compté environ 24 000 marchés deux fois. Sauvegarde horodatée des tables silver et gold (`backup_*_20261104`), suppression des 24 175 marchés et 26 459 attributions obsolètes, après sauvegarde, reconstruction, 13 acheteurs orphelins retirés, enrichissement SIRENE (dont le rattrapage par API pour 1 entreprise), embeddings régénérés. Gold : 31 078 marchés (+14 %), 30 256 attributions, 2 955 acheteurs, 7 560 entreprises.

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

- *Script minuté* (`docs/archives/script_demonstration_10min.md`), réécrit autour du point d'entrée `scripts/briefing.py` — l'entrée exacte du sujet, « un acheteur, un objet de marché » — à la place des commandes `python -c` multi-lignes, fragiles à taper en direct sous PowerShell. Quatre démonstrations en direct : bloc de décision de la Cour des comptes (moins d'une seconde) ; objet en texte libre sans CPV (CPV déduit par similarité, puis élargissement par l'agent d'expansion : 0 marché sur le CPV exact 72500000, 12 sur le parent « 72 », 20 acheteurs comparables de même NAF à Paris — axes vérifiés en base, pas supposés) ; pièges centrale d'achat et acheteur sans historique ; porte anti-hallucination. Toutes les commandes ont été répétées à blanc dans un terminal PowerShell neuf, sorties conformes au script.
- *Démonstration de la porte* (`scripts/demo_porte_verification.py`, nouveau) : construit la fiche réelle, soumet le texte du gabarit (accepté), puis le même texte augmenté d'une phrase inventée (« Sopra Steria a remporté un marché de 999 999 € le 2025-03-14 ») — rejeté, avec le détail des nombres, noms et date absents de la fiche. Le harnais montrait déjà ce contrôle, mais seulement en PASS/FAIL.
- *Slides* : 13 slides calées sur le minutage (problème, promesse et vocabulaire prudent, trois principes, pipeline bronze/silver/gold, démonstrations, cinq pièges, porte anti-hallucination, six métriques, limites, conclusion), chacune avec ses notes de présentateur ; les slides de démonstration reprennent les sorties réelles et servent de filet de sécurité. Dans le dépôt : `docs/slides/source/` (fichiers sources du deck) et `docs/slides/soutenance.html` (version autonome, consultable hors ligne, notes sous chaque slide). Tous les chiffres des slides sont ceux mesurés ce jour-là (point 5 ci-dessus).

**Non vérifié** : verbalisation par un vrai appel LLM (clé absente) ; démarrage de PostgreSQL par `scripts/windows/demarrer_postgres.ps1` sur un serveur arrêté — je n'ai pas pu arrêter le serveur en cours pour l'essai, faute de droits sur ce processus (le cas « serveur déjà démarré » est vérifié). Le serveur portable n'étant pas un service Windows, il doit être relancé après chaque redémarrage du PC (README, section Installation).

### 24. Vérification totale et nettoyage de la base du 27/11/2026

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

**2. Suppression des tables de sauvegarde.** Les 25 tables `backup_*` (créées du 03/08 au 04/11/2026 par la règle de sécurité des suppressions, README) occupaient 895 Mo. Avant suppression : aucune référence dans le code (`.py`, `.sql`, `.ps1`), aucune vue dépendante (`pg_depend`). Suppression en une seule transaction, puis `pytest` et harnais ré-exécutés : 97 passed / 4 skipped, 11/11. Conséquence assumée : seul `sauvegarde_projet.dump` (30/08/2026) subsiste comme sauvegarde ; les états du 16/09 et du 04/11 ne sont plus restaurables. Base restante : 11 tables, ~21 Go (bronze DECP 2,36 M lignes et stock SIRENE national 29,8 M unités légales / 43,7 M établissements pour l'essentiel).

**3. `VACUUM ANALYZE`** (1 min 46 s) : taille inchangée (21 Go), comme attendu — `DROP TABLE` restitue immédiatement l'espace disque, et les tables restantes ne comptaient que 14 lignes mortes (`acheteurs`, `entreprises`). Statistiques de l'optimiseur rafraîchies ; deux avertissements sur des catalogues système (`pg_shseclabel`, `pg_parameter_acl`), réservés au superutilisateur, sans incidence.

**Non vérifié** (*vérifié le 28/11/2026, section 27 : toujours servi ; remplacé par `claude-haiku-5-5`*) : toujours aucun vrai appel LLM (clé absente). Le modèle configuré, `claude-haiku-4-5` (`scripts/verbaliser_llm.py`), est d'une génération antérieure à la gamme Claude actuelle : vérifier sa disponibilité avant de configurer une clé.

### 25. Rafraîchissement complet du pipeline du 27/11/2026 : un défaut de l'agent d'expansion révélé par les nouvelles données

**Contexte.** Pipeline relancé de bout en bout sur les données du jour (README, section « Pipeline de données », étapes 1 à 4 et 7 à 12). Sauvegarde préalable : `pg_dump` des 7 tables silver et gold (`data/sauvegardes/silver_gold_avant_rebuild_20261127.dump`, 138 Mo, hors Git), les tables `backup_*` ayant été supprimées le matin même (section 24).

**1. Ingestion.** Le connecteur DECP ne retélécharge pas un Parquet déjà présent (`_download_parquet_if_needed`) : relancer tel quel aurait rechargé le fichier du 30/09 et ajouté 1,2 M lignes strictement identiques au bronze. L'ancien fichier a donc été archivé (`data/decp/decp_20260930.parquet`, comme `decp_20260803.parquet` avant lui) pour forcer le téléchargement du fichier du jour. Résultat : 1 228 262 lignes chargées, données publiées jusqu'au 25/11/2026, **+74 183 marchés distincts** (bronze : 3 587 847 lignes, 2 047 058 uid). TED : 99 856 avis récupérés par l'API, publiés jusqu'au 27/11/2026, **+4 924 avis distincts** (107 839). Cache BOAMP rafraîchi (178 avis CPV72, contre 162 ; ancien cache archivé). Le stock SIRENE national n'a pas été réimporté : fichiers locaux inchangés (`DROP` + `COPY` de 16 Go pour un résultat identique) ; les entreprises plus récentes passent par l'API (`completer_via_api_sirene.py`).

**2. Silver et gold.** Silver reconstruit en 1 h 07 (contre 1 h 29 le 04/11, grâce au cache du rapprochement flou) : 1 225 934 marchés, 1 238 804 attributions, 12 146 couples résolus par le niveau 2, 1 100 acheteurs et 932 couples titulaires résolus par les niveaux 2/3, 9 567 doublons inter-sources flagués. Gold : **33 195 marchés** (+2 117), 31 922 attributions, 3 037 acheteurs, 7 779 entreprises. `construire_gold_marches.py` a signalé 24 marchés obsolètes : tous des avis TED devenus doublons d'un marché DECP nouvellement publié (le même marché aurait été compté deux fois). Supprimés avec leurs 19 attributions, sauvegardés au préalable en CSV (`data/sauvegardes/*_obsoletes_20261127.csv`) ; aucun acheteur orphelin. Enrichissement SIRENE (NAF renseigné pour 7 743/7 779 entreprises), contrôle SIRENE 8/8, embeddings complétés (2 141 nouveaux, 33 167/33 195 = 100 % des objets non vides).

**3. Défaut réel trouvé et corrigé dans l'agent d'expansion.** Après le rebuild, `test_agent_elargit_reellement_les_statistiques_via_acheteurs_comparables` échouait : `historique_elargi` vide. Cause : l'axe « acheteurs comparables, même département » était considéré comme réussi dès qu'il trouvait au moins un acheteur, sans vérifier ce que cet acheteur apportait. Un nouvel acheteur de même NAF (36.00Z) dans les Bouches-du-Rhône était arrivé avec les données du jour — la Régie des eaux du Pays d'Aix, avec un unique avis TED du 09/10/2026 sans titulaire résolu et à montant nul : l'agent s'arrêtait sur lui et ne tentait jamais l'axe national, qui retrouve 20 acheteurs avec un historique réel. Contraire au sujet (section 4 : l'agent « réévalue »). Corrigé dans `scripts/agent_expansion_couverture.py` : l'apport réel de l'axe département est évalué ; s'il est vide, l'agent élargit au national, et la trace (`expansions_appliquees`) l'indique (« aucun historique exploitable — élargi au national ») au lieu d'afficher un élargissement sans effet. Le test existant, qui échoue sans le correctif, sert de non-régression.

**4. Test rendu indépendant de l'état de la base.** `test_bloc_de_decision_ne_plante_pas_sur_famille_reelle_sans_aucun_montant` reposait sur une famille figée (26750004902888 / 72250000) qui a reçu un marché à 3 400 000 € (notifié le 07/01/2026) : donnée réelle devenue plus riche, pas une régression — le bloc affichait correctement « n=1, montants extrêmes ». La famille testée est désormais découverte à chaque exécution (au moins 2 marchés sur le CPV exact, aucun montant publié), comme le piège « CPV mal saisi » du harnais.

**5. Jeu de test annoté endommagé hors pipeline, restauré.** `tests/donnees/jeu_test_resolution_identite.csv` a été modifié par erreur pendant la reconstruction silver (10 h 34), en dehors du pipeline : un saut de ligne inséré au milieu du dernier cas (« ENTREPRISE COMPLETEMENT INVENTEE XYZ123 ») faisait planter `mesurer_precision_resolution.py` (`type_cas` vide). Je l'ai restauré depuis Git ; précision inchangée.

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

Documentation et slides (`docs/slides/`) mises à jour avec les volumes et latences du jour.

**Constaté, puis corrigé le même jour (section 26, point 8)** : 1 419 entreprises gold sans aucune attribution (1 421 avant le rebuild — antérieur, non causé par celui-ci). `construire_gold_marches.py` ajoute sans jamais retirer, et sa détection d'obsolescence ne couvre que `marches` ; aucune de ces entreprises n'a de marché dans le périmètre gold actuel. Sans effet sur les briefings (les concurrents viennent d'une jointure sur `attributions`), mais à nettoyer avant toute statistique sur la table `entreprises` elle-même.

### 26. Pondération de l'acheteur depuis TED eForms, et démarrage de PostgreSQL vérifié (27/11/2026)

**Pourquoi ce chantier.** Après la section 25, deux points restaient prioritaires au regard du sujet et de la soutenance. (1) Le seul élément du bloc de décision jamais renseigné : la ligne 6 « Pondération de l'acheteur » affichait toujours « non disponible » (couverture 0 %), alors que le sujet (section 1) en fait une des quatre questions du commercial — « comment l'acheteur pondère ses critères (prix contre valeur technique) ». La documentation affirmait qu'« aucune source ouverte ne la publie » : c'était inexact. (2) Le risque le plus concret pour la démonstration : `scripts/windows/demarrer_postgres.ps1` n'avait jamais été exécuté sur un serveur arrêté (section 23, « non vérifié »), or c'est exactement la situation après un redémarrage du PC.

**1. Démarrage de PostgreSQL.** Je ne peux toujours pas arrêter le serveur réel (`pg_ctl stop` : « Operation not permitted », serveur lancé sous un autre compte Windows) ; je ne l'ai pas forcé. Le script ne testait que le port 5432 en dur : port rendu paramétrable (`PGPORT`, 5432 par défaut, usage normal inchangé), puis vérifié sur un cluster PostgreSQL 16.15 jetable (`initdb` dans un dossier temporaire, port 5433) : serveur arrêté → démarré, acceptant les connexions (`exit 0`) ; relance → « accepte déjà les connexions » (`exit 0`, idempotent) ; cluster arrêté et supprimé ensuite. Sur la vraie base, comportement inchangé. Reste non couvert : un `postmaster.pid` obsolète après arrêt brutal du PC (`pg_ctl` le gère normalement, non provoqué ici).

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

**8. Entreprises sans attribution retirées.** `construire_gold_marches.py` détecte désormais aussi les entreprises gold sans aucune attribution (comptage et alerte à chaque rebuild, jamais de suppression automatique), comme il le faisait déjà pour les marchés obsolètes. Les 1 419 constatées (1 368 actives, 50 cessées, 1 étrangère), titulaires de marchés sortis de gold lors des rebuilds successifs, ont été supprimées avec leurs 1 453 établissements (clé étrangère), sauvegardés au préalable en CSV (`data/sauvegardes/*sans_attribution_20261127.csv`). Aucun script ne lit `entreprises` autrement qu'à travers `attributions` : briefings inchangés (vérifié sur la démo n°1). Gold : 6 360 entreprises (au lieu de 7 779), 7 834 établissements ; 0 entreprise sans attribution, 0 attribution sans entreprise. Gardés : 142 établissements sans attribution d'entreprises toujours titulaires par un autre SIRET (anciens établissements d'entreprises valides). Ensuite : `pytest` 103 passed, harnais 11/11, contrôle SIRENE 8/8 (couverture établissements des titulaires réels inchangée, 98,4 %), sortant 6/6. Une première exécution a donné 2 échecs et 10/11 : panne passagère de l'API SIRENE de l'INSEE (aucune réponse, alors que TED et data.gouv.fr répondaient), sans rapport avec la suppression — tous au vert une fois l'API revenue.

Slides mises à jour le même jour : 5 (pipeline), 7 (lecture du bloc), 8 (démo n°2, notes), 11 (métriques) et 12 (limites).

### 27. Modèle de la verbalisation LLM vérifié et mis à jour, et un texte vide qui passait la porte (28/11/2026)

**Pourquoi.** `scripts/verbaliser_llm.py` utilisait `claude-haiku-4-5`, justifié comme « le moins cher de la gamme ». Les tests de ce chemin sont ignorés sans clé API : un modèle retiré ou un paramètre devenu invalide n'aurait été découvert qu'au premier vrai appel, le jour où une clé serait configurée.

**1. Vérification dans la documentation d'Anthropic.** `claude-haiku-4-5` est toujours servi (statut « Active »), mais il appartient à la génération précédente : le Haiku actuel, `claude-haiku-5-5`, coûte 0,10 $ / 0,50 $ par million de tokens (prompt de 100K tokens ou moins), contre 1 $ / 5 $ — la justification « le moins cher » était devenue fausse. La documentation de migration d'Anthropic liste cinq changements incompatibles pour du code écrit pour Haiku 4.5 (budget de réflexion manuel, paramètres d'échantillonnage, prefill, ancien outil « computer use », réécriture des tours précédents) : la requête du projet n'en utilise aucune (vérifié dans le code : ni `thinking`, ni `temperature`/`top_p`/`top_k`, conversation terminée par un tour utilisateur, aucun outil). Elle ne dépend pas non plus de la règle de la version d'API du 2026-10-21, qui rejette tout paramètre d'échantillonnage.

**2. Migration.** `MODELE_LLM = "claude-haiku-5-5"`. La réflexion est active par défaut sur ce modèle et compte dans `max_tokens` : `output_config={"effort": "low"}` la réduit au minimum pour une reformulation fermée, et `MAX_TOKENS_REPONSE` passe de 1 024 à 4 096. Le texte était déjà lu par type de bloc, pas par position : un bloc de réflexion en tête de réponse est ignoré (test ajouté).

**3. Défaut latent corrigé.** Une réponse sans aucun bloc texte (coupée par `max_tokens`, ou réduite à un bloc de réflexion) donnait un texte vide ; or un texte vide ne contient ni nombre ni nom, donc la porte de vérification l'acceptait, et le briefing aurait été livré vide. Ce défaut existait déjà avec Haiku 4.5 ; la réflexion par défaut le rendait plus probable. Un texte vide, ou `stop_reason == "max_tokens"`, déclenche désormais le repli sur le gabarit déterministe, comme tout autre échec de l'appel (test ajouté).

**4. Résultats.** `pytest` **105 passed, 4 skipped** (2 nouveaux tests ; le test du modèle vérifie aussi qu'aucun paramètre rejeté par Haiku 5.5 n'est envoyé) ; harnais 11/11 ; `briefing.py --llm` sans clé : repli sur le gabarit, bloc complet.

**Non vérifié** : toujours aucun vrai appel (clé absente). La compatibilité de la requête repose sur la documentation d'Anthropic et sur ma lecture du code, pas sur une réponse réelle de l'API ; les deux tests qui interrogent l'API (`test_modele_haiku_existe_reellement_sur_l_api_anthropic`, `test_llm_reel_produit_toujours_un_texte_valide_sur_plusieurs_cas`) le vérifieront dès qu'une clé sera configurée.

### 28. Vérification complète de bout en bout et montants sous 1 € écartés de la fourchette de prix (28-29/11/2026)

**Pourquoi.** Un vrai briefing affichait une fourchette « -6 027 € — 88 575 € » : un montant négatif (avenant en moins-value publié comme un écart) entrait dans le calcul du prix.

**1. Constat en base (29/11/2026).** Sur 33 195 marchés gold, 5 468 ont un montant sous 1 € : 3 négatifs, 3 189 nuls, 2 276 fictifs (entre 0 et 1 €). Aucun n'est un prix.

**2. Correctif.** `fiche_de_faits.MONTANT_MIN_PRIX = 1.0` : ces montants sont écartés de la fourchette (famille exacte et acheteurs comparables de l'agent d'expansion, filtre `montant >= 1` en SQL). Ils ne sont jamais remplacés par une valeur devinée. La provenance des faits de prix mentionne désormais ce filtre (« montants >= 1 € »). Quand une famille ne contient que des montants inexploitables, le bloc affiche « aucun montant exploitable publié » au lieu de « aucun montant publié », ce qui était faux. Le libellé est aligné dans `verbaliser.py`, `bloc_de_decision.py`, le gabarit du LLM et le vocabulaire de la porte. Un test de régression parcourt de vraies familles contenant un montant sous 1 € (`tests/test_fiche_de_faits.py`).

**3. Verbalisation LLM.** Quand un texte est rejeté par la porte, la régénération renvoie maintenant le contenu complet de la réponse (blocs de réflexion de Haiku 5.5 compris, forme attendue par l'API pour un tour assistant rejoué), et non plus le texte seul. Le message de correction cite aussi les dates rejetées, en plus des nombres et des noms.

**4. Vérification complète (29/11/2026, PostgreSQL 16.15, pgvector 0.8.6, pg_trgm 1.6).**

| Contrôle | Résultat |
|---|---|
| `pytest tests/` | **110 tests : 106 réussis, 4 ignorés** (2 réseau DuckDuckGo, 2 sans `ANTHROPIC_API_KEY`) |
| `harnais_evaluation.py` | 11/11 |
| `mesurer_precision_resolution.py` | 36/39 (92 %), 33/33 hors homonymie |
| `mesurer_precision_sortant.py` | 6/6 (1 cas exclu, documenté), confiance 7/7 |
| `verification_finale_sirene.py` | 8/8 |
| `demo_porte_verification.py` | texte fidèle accepté, phrase inventée rejetée (nombres, noms, date) |
| `mesurer_cout_latence_briefing.py` | 0,00 € ; latence médiane 75 à 384 ms (remesurée machine au repos le 02/12/2026, section 30) |
| `briefing.py` (riche, objet libre, sans historique, `--llm` sans clé) | blocs produits ; « données insuffisantes » sur l'acheteur inconnu ; repli déterministe sans clé |
| Intégrité gold | 0 attribution orpheline, 0 entreprise sans attribution, 0 marché hors CPV 72, embeddings présents pour tous les objets non vides |

**Non vérifié** : toujours aucun vrai appel LLM (clé absente).

### 29. Double format TED et profondeur historique couverte (29/11/2026)

Le sujet (section 5) recommande de se limiter à eForms et de documenter la profondeur historique réellement couverte.

- **Date de bascule.** eForms est obligatoire sur TED depuis le 25 octobre 2023 ; l'ancien schéma TED n'est plus accepté après cette date.
- **Fenêtre chargée.** Trois ans glissants, France, avec `scope="ALL"` (cf. `connectors/ted.py`). Mesuré en base le 29/11/2026 : premier avis du **8 septembre 2023** ; **4 446 avis sur 107 839 (4 %)** sont publiés avant le 25 octobre 2023 et peuvent donc être à l'ancien format. Tout le reste est eForms par obligation légale.
- **Traitement.** Le projet ne lit pas le XML : il passe par l'API Search v3 de TED, qui expose les mêmes champs (acheteur, titulaire, CPV, montant, date) pour les deux formats. Les critères d'attribution (BT-539, BT-541, pondération de l'acheteur) n'existent que dans les avis eForms : un avis à l'ancien format reste utilisable pour le sortant, les concurrents et le prix, jamais pour la pondération.
- **Volumétrie bronze précisée.** 3 587 847 lignes DECP pour 2 047 058 identifiants distincts (4 chargements gardés pour le versionnement) ; 302 785 lignes TED pour 107 839 avis distincts. Les « 3,6 millions de lignes » et « 300 000 » cités ailleurs comptent des lignes, pas des marchés distincts.
- **Démo hors ligne.** Le modèle d'embeddings est en cache local : `HF_HUB_OFFLINE=1` le charge sans réseau (vérifié le 29/11/2026 : chargement du modèle environ 2 s, commande complète environ 8 s hors ligne).

### 30. Vérification finale avant validation (02/12/2026)

**Pourquoi.** Avant de soumettre le rapport, j'ai relancé toutes les vérifications et comparé leurs résultats aux chiffres cités dans le rapport, les slides, le discours et les deux guides, sans modifier la base.

**1. Un test dépendant des données en ligne.** `tests/test_boamp.py::test_rechercher_resultats_marche_filtre_bien_le_cpv` a échoué : l'API BOAMP répondait normalement (106 077 avis d'attribution sur 3 ans), mais les 500 avis les plus récents qu'elle renvoyait ne contenaient aucun avis CPV 72. Le filtrage n'était pas en cause : c'est une propriété des données du jour. Le test se déclare désormais « ignoré » dans ce cas, avec un message explicite, comme ceux qui dépendent de DuckDuckGo.

**2. Résultats.**

| Contrôle | Résultat |
|---|---|
| `pytest tests/` | **110 tests : aucun échec** — 105 réussis, 5 ignorés (DuckDuckGo ×2, BOAMP ×1, `ANTHROPIC_API_KEY` absente ×2) |
| `harnais_evaluation.py` | **11/11** (piège « CPV mal saisi » : meilleur score 0,9073) |
| `mesurer_precision_resolution.py` | **36/39 (92 %)**, 33/33 hors homonymie |
| `mesurer_precision_sortant.py` | **6/6**, 1 cas exclu, confiance 7/7 |
| `verification_finale_sirene.py` | **8/8** (98,4 % des SIRET titulaires couverts) |
| `mesurer_couverture_sections.py` | 0,89 (Cour des comptes), 0,00 (UGAP, acheteur inconnu) |
| `demo_porte_verification.py` | texte fidèle accepté, phrase inventée rejetée |
| `mesurer_cout_latence_briefing.py` (2 exécutions, machine au repos) | 0,00 € ; médianes : cas riche 75-76 ms, ambigu 78-80 ms, acheteur inconnu 104-106 ms, cas pauvre avec agent d'expansion 379-384 ms, soit **75 à 384 ms** |
| Les 4 commandes de la démonstration | sorties identiques aux slides 6 à 9 (démo 2 : CPV déduit 72500000, confiance faible, couverture 33 %, fourchette 280 000 € — 3 750 000 €, n=309) |
| Volumétrie (requêtes `SELECT COUNT`) | gold 33 195 marchés, 31 922 attributions, 3 037 acheteurs, 6 360 entreprises, 7 834 établissements ; silver 1 225 934 ; bronze DECP 3 587 847 lignes (2 047 058 distincts) |

**3. Documentation.** J'ai aligné la latence (75 à 384 ms) et le nombre de tests dans le rapport, les slides, le discours et les deux guides, réorganisé ce rapport (corps, conclusion, annexes) et ajouté les limites de périmètre (France seule, structure de groupe) qui n'apparaissaient pas dans la synthèse.
