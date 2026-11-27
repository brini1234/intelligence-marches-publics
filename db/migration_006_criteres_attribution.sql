-- Migration 006 (27/11/2026) : critères d'attribution TED eForms.
--
-- Sujet, section 1 : le responsable commercial doit savoir "comment
-- l'acheteur pondère ses critères (prix contre valeur technique)". Jusqu'ici
-- la ligne "Pondération de l'acheteur" du bloc de décision affichait
-- toujours "non disponible" (couverture 0 %). Les avis TED au format eForms
-- publient pourtant les critères d'attribution et leur poids (BT-539 type de
-- critère, BT-541 poids, BT-5421 nature du poids), exposés par l'API Search
-- v3 sous award-criterion-type-lot / award-criterion-number-lot /
-- award-criterion-number-weight-lot. DECP ne les publie pas.
--
-- BRONZE dédié plutôt qu'une colonne dans bronze_ted_notices : les critères
-- sont chargés par un passage ciblé CPV 72 (scripts/charger_criteres_ted.py).
-- Réinsérer ces avis dans bronze_ted_notices en créerait une version plus
-- récente avec un code CPV choisi différemment (premier code "72" au lieu du
-- premier de la liste, cf. connectors/ted.py::_code_cpv_du_perimetre) : le
-- prochain rebuild silver ferait alors entrer ou sortir des marchés de gold
-- sans raison métier. Append-only, versionné par date_chargement, comme le
-- reste du bronze.
--
-- GOLD (criteres_attribution) : reconstruit entièrement à chaque exécution
-- de scripts/construire_gold_criteres.py depuis la version bronze la plus
-- récente de chaque avis, pour les seuls marchés présents dans `marches`.
-- Table dérivée (comme silver), donc hors de la règle de sauvegarde des
-- suppressions du README, qui vise les tables métier alimentées en ajout.
--
-- Idempotent.

CREATE TABLE IF NOT EXISTS bronze_ted_criteres (
    id                  BIGSERIAL PRIMARY KEY,
    publication_number  TEXT NOT NULL,
    rang                INTEGER NOT NULL,      -- position du critère dans l'avis (tous lots confondus)
    type_critere        TEXT,                  -- eForms : price, cost, quality
    poids               TEXT,                  -- brut : nombre publié (pourcentage, points, rang...)
    nature_poids        TEXT,                  -- eForms : per-exa (pourcentage), poi-exa (points), ord-imp...
    date_chargement     TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_bronze_ted_criteres_avis
    ON bronze_ted_criteres(publication_number, date_chargement DESC);

CREATE TABLE IF NOT EXISTS criteres_attribution (
    uid_marche      TEXT NOT NULL REFERENCES marches(uid),
    rang            INTEGER NOT NULL,
    type_critere    TEXT NOT NULL,
    poids           NUMERIC,
    nature_poids    TEXT,
    PRIMARY KEY (uid_marche, rang)
);
