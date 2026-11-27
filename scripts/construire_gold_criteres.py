"""
Construction de la table gold criteres_attribution depuis
bronze_ted_criteres (ajout du 27/11/2026, cf.
db/migration_006_criteres_attribution.sql).

Table dérivée, reconstruite entièrement à chaque exécution (TRUNCATE +
repeuplement, même principe que silver) : pour chaque avis TED, seule la
version bronze la plus récente compte (versionnement par date_chargement),
et seuls les avis présents dans `marches` (périmètre gold, uid
'TED-' || publication_number) sont retenus — un avis hors gold n'a rien à
apporter au briefing.

Le poids est converti en nombre seulement s'il est publié comme tel ;
sinon NULL (jamais deviné depuis le libellé libre du critère).

À lancer après scripts/construire_gold_marches.py (dépend de `marches`).

Usage :
    python scripts/construire_gold_criteres.py
"""
import sys

sys.path.append(".")

from sqlalchemy import text

from db.connection import get_engine


def construire_gold_criteres():
    engine = get_engine()
    with engine.begin() as connexion:
        connexion.execute(text("TRUNCATE TABLE criteres_attribution"))
        connexion.execute(text("""
            WITH derniere_version AS (
                SELECT publication_number, MAX(date_chargement) AS date_chargement
                FROM bronze_ted_criteres
                GROUP BY publication_number
            )
            INSERT INTO criteres_attribution (uid_marche, rang, type_critere, poids, nature_poids)
            SELECT m.uid, b.rang, b.type_critere,
                   CASE WHEN b.poids ~ '^[0-9]+(\\.[0-9]+)?$' THEN b.poids::numeric END,
                   b.nature_poids
            FROM bronze_ted_criteres b
            JOIN derniere_version d
              ON d.publication_number = b.publication_number
             AND d.date_chargement = b.date_chargement
            JOIN marches m ON m.uid = 'TED-' || b.publication_number
            WHERE b.type_critere IS NOT NULL
            ON CONFLICT (uid_marche, rang) DO NOTHING
        """))
        nb_criteres, nb_marches, nb_avec_poids = connexion.execute(text("""
            SELECT COUNT(*), COUNT(DISTINCT uid_marche),
                   COUNT(DISTINCT uid_marche) FILTER (WHERE poids IS NOT NULL
                       AND nature_poids IN ('per-exa', 'poi-exa'))
            FROM criteres_attribution
        """)).one()
        nb_ted_gold = connexion.execute(text(
            "SELECT COUNT(*) FROM marches WHERE source = 'TED'"
        )).scalar()
        repartition = connexion.execute(text(
            "SELECT type_critere, COUNT(*) FROM criteres_attribution GROUP BY 1 ORDER BY 2 DESC"
        )).fetchall()

    print("✅ criteres_attribution reconstruite.")
    print(f"  {nb_criteres} critère(s) sur {nb_marches} marché(s) TED gold "
          f"(sur {nb_ted_gold} marchés TED gold au total)")
    print(f"  {nb_avec_poids} marché(s) avec une pondération chiffrée exploitable "
          "(pourcentage ou points exacts)")
    print(f"  Types de critères : {dict(repartition)}")


if __name__ == "__main__":
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    construire_gold_criteres()
