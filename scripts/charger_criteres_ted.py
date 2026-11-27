"""
Chargement ciblé des critères d'attribution TED eForms dans
bronze_ted_criteres (ajout du 27/11/2026, cf.
db/migration_006_criteres_attribution.sql).

Pourquoi un passage ciblé : les critères ne sont demandés à l'API que
depuis le 27/11/2026. Les avis déjà en bronze_ted_notices n'en ont donc
pas. Plutôt que de relancer le chargement TED complet (~410 pages, tous
secteurs) pour remplir le seul périmètre utile au produit, ce script
interroge l'API sur les avis d'attribution France / 3 ans / CPV 72 (le
périmètre gold) et n'écrit QUE dans bronze_ted_criteres — jamais dans
bronze_ted_notices (cf. la migration 006 pour la raison : une nouvelle
version des avis y changerait le code CPV retenu). Les prochains
chargements complets (scripts/charger_bronze_ted.py) remplissent la même
table pour tous les secteurs.

Append-only, comme tout le bronze : relancer ajoute une nouvelle version,
la plus récente l'emporte dans scripts/construire_gold_criteres.py.

Usage :
    python scripts/charger_criteres_ted.py
"""
import sys

sys.path.append(".")

from connectors.ted import exporter_perimetre_complet
from db.connection import get_engine
from scripts.charger_bronze_ted import inserer_criteres
from scripts.construire_gold_marches import PREFIXE_CPV_PERIMETRE


def charger_criteres_ted():
    print(f"Récupération des avis d'attribution TED France / 3 ans / CPV {PREFIXE_CPV_PERIMETRE}* (API) ...")
    notices = exporter_perimetre_complet(prefixe_cpv=PREFIXE_CPV_PERIMETRE)
    avec_criteres = [n for n in notices if n["criteres"]]
    avec_poids = [n for n in avec_criteres if any(c["poids"] is not None for c in n["criteres"])]
    print(f"  {len(notices)} avis récupéré(s), {len(avec_criteres)} avec critères publiés, "
          f"{len(avec_poids)} avec au moins un poids chiffré")

    engine = get_engine()
    nb_lignes = 0
    with engine.begin() as connexion:
        for notice in avec_criteres:
            nb_lignes += inserer_criteres(connexion, notice["publication_number"], notice["criteres"])

    print(f"\n✅ {nb_lignes} critère(s) ajouté(s) à bronze_ted_criteres "
          f"({len(avec_criteres)} avis).")


if __name__ == "__main__":
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    charger_criteres_ted()
