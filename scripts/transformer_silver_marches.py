"""
Transformation BRONZE -> SILVER (sujet, section 6, S2 : "déduplication" ;
section 5 : hiérarchie de résolution d'identité).

Reconstruit intégralement silver_marches et silver_attributions (TRUNCATE +
repeuplement) depuis bronze_decp_marches / bronze_ted_notices.

Deux tables distinctes, pas une seule :
    - silver_marches      : un marché = une ligne (attributs acheteur,
      objet, montant, dates, CPV). Dédupliquée par uid, en gardant la
      version la plus récente (modification_id le plus élevé d'abord —
      c'est le sens de ce champ côté DECP —, puis date_chargement la plus
      récente en cas d'égalité).
    - silver_attributions  : un couple (marché, titulaire) = une ligne.
      **Un accord-cadre peut avoir plusieurs titulaires** (constaté en
      bronze : un même uid avec jusqu'à 9 titulaire_id différents pour le
      même modification_id) — les fusionner dans une seule ligne comme
      silver_marches ferait disparaître des concurrents réels, exactement
      ce que ce projet doit éviter. Dédupliquée par (uid, siret_titulaire)
      sur tout l'historique bronze ; seuls les SIRET valides à 14 chiffres
      sont retenus (jamais un identifiant inventé), directement ou après
      normalisation déterministe (niveau 2, tous secteurs : espaces,
      SIREN seul, TVA FR -> SIRET du siège).

Détection de doublons inter-sources (limite documentée dans le README : un
même marché au-dessus des seuils UE peut apparaître à la fois dans DECP et
dans TED) : une ligne TED de silver_marches est flaguée doublon_probable_de
quand elle partage avec une ligne DECP le même siret_acheteur, un préfixe
CPV à 4 chiffres identique, un montant à moins de 1% et une date de
notification à moins de 30 jours. Jamais supprimée, seulement flaguée — la
ligne DECP est privilégiée comme référence (section 3 du sujet : DECP
publie le SIRET, "ce qui transforme une supposition en jointure exacte").

Usage :
    python scripts/transformer_silver_marches.py
"""
import sys

sys.path.append(".")

from sqlalchemy import text

from db.connection import get_engine
from scripts.resolution_identite import (
    resoudre,
    resoudre_par_normalisation,
    resoudre_siren_vers_siret_siege,
)

# Périmètre métier du produit (sujet, section 6 : "services informatiques,
# CPV 72xxxxxx"), même constante que scripts/construire_gold_marches.py.
# Utilisée ici UNIQUEMENT pour borner le coût des niveaux 2/3 (ci-dessous),
# jamais pour filtrer les données elles-mêmes : silver_marches/silver_
# attributions restent peuplées pour tout le périmètre France/3 ans, tous
# secteurs (bronze -> silver plus haut dans ce fichier, sans aucun filtre
# CPV) -- c'est en gold, et uniquement là, que le filtre exclut des lignes.
PREFIXE_CPV_PERIMETRE = "72"


def _resoudre_acheteurs_niveaux_2_3(connexion, cache_flou: dict) -> int:
    """
    Niveaux 2/3 de la hiérarchie de résolution d'identité (sujet section 5),
    appliqués aux acheteurs dont l'identifiant brut a échoué au niveau 1
    (siret_acheteur encore NULL en silver_marches à ce stade). Ne touche
    jamais une ligne déjà résolue au niveau 1.

    Cache local (identifiant_brut, nom_brut) -> résultat, valable pour toute
    la durée de cet appel : `resoudre()` n'a ici aucun paramètre de contexte
    (siret_acheteur) susceptible de faire varier le résultat pour un même
    identifiant/nom, donc la mémoïsation est strictement sans risque de
    résultat périmé.

    Restreint à code_cpv LIKE '72%' (correctif du
    16/09/2026) : avec le passage à l'import complet (31/08/2026), le
    périmètre non filtré est ~40x plus gros qu'avant et couvre tous les
    secteurs, pas seulement les services informatiques -- vérifié en
    conditions réelles, ça produit ~47 000 identifiants distincts à
    résoudre côté TED (acheteurs + titulaires confondus), contre ~300
    documentés pour le seul périmètre CPV72. `resoudre_par_similarite()`
    (pg_trgm contre 29,8M lignes) coûte jusqu'à plusieurs secondes par
    appel : sur les ~47 000 lignes hors périmètre, ce travail ne sert à
    rien puisque `construire_gold_marches.py` les exclut de toute façon.
    Restreindre au périmètre CPV72 ramène le volume à ~2 000 identifiants
    distincts (mesuré le 16/09/2026), sans changer silver_marches elle-même
    (toujours peuplée pour tout le périmètre, non filtrée) : seule cette
    étape d'enrichissement coûteux devient sélective.
    """
    cache: dict[tuple[str | None, str | None], list[dict]] = {}
    lignes = connexion.execute(text(r"""
        SELECT uid, acheteur_id AS identifiant_brut, acheteur_nom AS nom_brut
        FROM bronze_decp_marches
        WHERE acheteur_id IS NOT NULL AND acheteur_id !~ '^\d{14}$'
          AND uid IN (
              SELECT uid FROM silver_marches
              WHERE source = 'DECP' AND siret_acheteur IS NULL AND code_cpv LIKE :prefixe_cpv
          )
        UNION
        SELECT 'TED-' || publication_number, buyer_identifier, buyer_name
        FROM bronze_ted_notices
        WHERE buyer_identifier IS NOT NULL AND buyer_identifier !~ '^\d{14}$'
          AND ('TED-' || publication_number) IN (
              SELECT uid FROM silver_marches
              WHERE source = 'TED' AND siret_acheteur IS NULL AND code_cpv LIKE :prefixe_cpv
          )
    """), {"prefixe_cpv": f"{PREFIXE_CPV_PERIMETRE}%"}).fetchall()

    nb_resolus = 0
    for i, (uid, identifiant_brut, nom_brut) in enumerate(lignes, start=1):
        if i % 100 == 0:
            print(f"    {i}/{len(lignes)} acheteur(s) traité(s) ...", flush=True)
        cle_cache = (identifiant_brut, nom_brut)
        if cle_cache in cache:
            resultats = cache[cle_cache]
        else:
            resultats = resoudre(identifiant_brut, nom_brut, connexion, cache_flou=cache_flou)
            cache[cle_cache] = resultats
        if not resultats:
            continue
        r = resultats[0]  # un seul acheteur par marché : premier résultat retenu
        resultat_maj = connexion.execute(text("""
            UPDATE silver_marches
            SET siret_acheteur = :siret, nom_acheteur = COALESCE(nom_acheteur, :nom),
                methode_resolution_acheteur = :methode, score_confiance_acheteur = :score
            WHERE uid = :uid AND siret_acheteur IS NULL
        """), {
            "siret": r["siret"], "nom": nom_brut, "methode": r["methode"],
            "score": r.get("score_confiance"), "uid": uid,
        })
        nb_resolus += resultat_maj.rowcount
    return nb_resolus


def _resoudre_titulaires_niveau_2_tous_secteurs(connexion) -> int:
    """
    Niveau 2 seul (normalisation déterministe, cf. resoudre_par_normalisation)
    appliqué aux titulaires de TOUS les secteurs, pas seulement au périmètre
    CPV72 de _resoudre_titulaires_niveaux_2_3 ci-dessous.

    Correctif du 26/09/2026 : la restriction CPV72 de l'étape niveaux 2/3
    vise le coût du niveau 3 (pg_trgm, plusieurs secondes par appel), mais
    embarquait aussi le niveau 2, qui ne coûte presque rien (regex + au plus
    une lecture indexée de sirene_stock_etablissement par SIREN). Mesuré en
    base le 26/09/2026, côté TED hors CPV72 : 6 044 SIRET avec espaces,
    2 187 SIREN seuls et 65 TVA FR n'arrivaient jamais en silver_attributions
    — silver n'était donc pas réellement "non filtrée" côté titulaires.

    Le résultat 'etranger' (pseudo-SIRET dérivé d'une TVA étrangère) est
    volontairement exclu ici : ce n'est pas un SIRET réel, il reste limité
    au périmètre CPV72 via resoudre(), comme avant ce correctif.

    Retourne le nombre de couples (marché, titulaire) réellement ajoutés
    (les couples déjà présents au niveau 1 sont ignorés, ON CONFLICT).
    """
    lignes = connexion.execute(text(r"""
        SELECT bdm.uid, bdm.titulaire_id, bdm.titulaire_nom, 'DECP'
        FROM bronze_decp_marches bdm
        JOIN silver_marches sm ON sm.uid = bdm.uid AND sm.source = 'DECP'
        WHERE bdm.titulaire_id IS NOT NULL AND bdm.titulaire_id !~ '^\d{14}$'
        UNION
        SELECT 'TED-' || btn.publication_number, btn.winner_identifier, btn.winner_name, 'TED'
        FROM bronze_ted_notices btn
        JOIN silver_marches sm ON sm.uid = 'TED-' || btn.publication_number AND sm.source = 'TED'
        WHERE btn.winner_identifier IS NOT NULL AND btn.winner_identifier !~ '^\d{14}$'
    """)).fetchall()

    # SIREN -> SIRET du siège : un même titulaire revient sur de nombreux
    # marchés, une seule lecture SIRENE par SIREN suffit.
    cache_siege: dict[str, str | None] = {}
    a_inserer = []
    for uid, identifiant_brut, nom_brut, source in lignes:
        for r in resoudre_par_normalisation(identifiant_brut):
            if r["methode"] == "etranger":
                continue
            siret = r["siret"]
            if siret is None and r["siren"] is not None:
                if r["siren"] not in cache_siege:
                    cache_siege[r["siren"]] = resoudre_siren_vers_siret_siege(r["siren"], connexion)
                siret = cache_siege[r["siren"]]
            if siret is not None:
                a_inserer.append({
                    "uid": uid, "siret": siret, "nom": nom_brut,
                    "source": source, "methode": r["methode"],
                })

    if not a_inserer:
        return 0
    # rowcount n'est pas fiable en executemany (dépend du driver) : on
    # mesure l'écart de COUNT(*) avant/après.
    nb_avant = connexion.execute(text("SELECT COUNT(*) FROM silver_attributions")).scalar()
    connexion.execute(text("""
        INSERT INTO silver_attributions (uid, siret_titulaire, nom_titulaire, source, methode_resolution)
        VALUES (:uid, :siret, :nom, :source, :methode)
        ON CONFLICT (uid, siret_titulaire) DO NOTHING
    """), a_inserer)
    nb_apres = connexion.execute(text("SELECT COUNT(*) FROM silver_attributions")).scalar()
    return nb_apres - nb_avant


def _resoudre_titulaires_niveaux_2_3(connexion, cache_flou: dict) -> int:
    """Même principe que ci-dessus, côté titulaires. Un identifiant brut
    peut produire plusieurs résultats (champ multi-valeurs : co-traitance
    concaténée dans une seule chaîne) -> plusieurs lignes silver_attributions.

    Jointure sur silver_marches pour récupérer le siret_acheteur déjà résolu
    (étape précédente, ci-dessus) : ce contexte active gratuitement le
    niveau 4a (continuité de marché, scripts/resolution_identite.py) en cas
    d'homonymie ambiguë au niveau 3 — purement SQL, aucun appel réseau.

    Cache local (identifiant_brut, nom_brut, siret_acheteur) -> résultats,
    même principe et même raison que _resoudre_acheteurs_niveaux_2_3
    ci-dessus. Le siret_acheteur fait partie de la clé (contrairement au
    cache acheteurs) car il peut réellement changer le résultat ici, via le
    niveau 4a — un même titulaire ambigu peut être désambiguïsé différemment
    selon l'acheteur contextuel. Un même (titulaire, acheteur) revient très
    fréquemment (plusieurs marchés/lots attribués au même titulaire par le
    même acheteur), donc le gain reste substantiel malgré la clé plus fine.

    Restreint à code_cpv LIKE '72%' (correctif du
    16/09/2026, même raison que _resoudre_acheteurs_niveaux_2_3 ci-dessus) :
    non filtré, ce volume atteint ~42 000 identifiants distincts côté
    titulaires TED (import complet, tous secteurs) contre ~1 500 dans le
    seul périmètre CPV72.
    """
    cache: dict[tuple[str | None, str | None, str | None], list[dict]] = {}
    lignes = connexion.execute(text(r"""
        SELECT DISTINCT bdm.uid, bdm.titulaire_id AS identifiant_brut, bdm.titulaire_nom AS nom_brut,
               'DECP' AS source, sm.siret_acheteur
        FROM bronze_decp_marches bdm
        JOIN silver_marches sm ON sm.uid = bdm.uid
        WHERE bdm.titulaire_id IS NOT NULL AND bdm.titulaire_id !~ '^\d{14}$'
          AND bdm.titulaire_nom IS NOT NULL AND bdm.titulaire_nom <> ''
          AND sm.source = 'DECP' AND sm.code_cpv LIKE :prefixe_cpv
        UNION
        SELECT DISTINCT 'TED-' || btn.publication_number, btn.winner_identifier, btn.winner_name,
               'TED', sm.siret_acheteur
        FROM bronze_ted_notices btn
        JOIN silver_marches sm ON sm.uid = 'TED-' || btn.publication_number
        WHERE btn.winner_identifier IS NOT NULL AND btn.winner_identifier !~ '^\d{14}$'
          AND btn.winner_name IS NOT NULL
          AND sm.source = 'TED' AND sm.code_cpv LIKE :prefixe_cpv
    """), {"prefixe_cpv": f"{PREFIXE_CPV_PERIMETRE}%"}).fetchall()

    nb_resolus = 0
    for i, (uid, identifiant_brut, nom_brut, source, siret_acheteur) in enumerate(lignes, start=1):
        if i % 100 == 0:
            print(f"    {i}/{len(lignes)} titulaire(s) traité(s) ...", flush=True)
        cle_cache = (identifiant_brut, nom_brut, siret_acheteur)
        if cle_cache in cache:
            resultats = cache[cle_cache]
        else:
            resultats = resoudre(
                identifiant_brut, nom_brut, connexion,
                siret_acheteur=siret_acheteur, cache_flou=cache_flou,
            )
            cache[cle_cache] = resultats
        for r in resultats:
            resultat = connexion.execute(text("""
                INSERT INTO silver_attributions (uid, siret_titulaire, nom_titulaire, source, methode_resolution, score_confiance)
                VALUES (:uid, :siret, :nom, :source, :methode, :score)
                ON CONFLICT (uid, siret_titulaire) DO NOTHING
            """), {
                "uid": uid, "siret": r["siret"], "nom": nom_brut, "source": source,
                "methode": r["methode"], "score": r.get("score_confiance"),
            })
            nb_resolus += resultat.rowcount
    return nb_resolus


def transformer_silver_marches():
    engine = get_engine()

    with engine.begin() as connexion:
        print("Reconstruction de silver_marches / silver_attributions (TRUNCATE + repeuplement) ...")
        connexion.execute(text("TRUNCATE TABLE silver_attributions, silver_marches"))

        # Changement de format de l'uid côté source, constaté au chargement du
        # 30/09/2026 : l'ancien fichier consolidé DECP publiait
        # uid = acheteur_id || id_marche (un seul uid par couple — les autres
        # lignes du couple étaient perdues), le nouveau publie
        # uid = acheteur_id || id_marche || '_' || code_cpv (vérifié sur 100 %
        # des 1 181 345 lignes chargées). Aucun uid commun entre les deux :
        # sans ce filtre, 928 911 marchés présents sous les deux formats
        # seraient comptés deux fois. Une ligne à l'ancien format est donc
        # écartée dès qu'une ligne au nouveau format existe pour le même
        # couple ; les anciens uid sans successeur (hors de la nouvelle
        # fenêtre, ou retirés de la source) restent, comme tout l'historique
        # bronze. Le format se reconnaît à l'égalité avec acheteur_id ||
        # id_marche, jamais à la seule présence d'un "_" (48 009 anciens
        # id_marche en contiennent un).
        print("  Anciens uid DECP remplacés par le nouveau format (acheteur||id||'_'||cpv) ...")
        connexion.execute(text(r"""
            CREATE TEMP TABLE uid_decp_remplaces ON COMMIT DROP AS
            SELECT DISTINCT COALESCE(acheteur_id, '') || COALESCE(id_marche, '') AS uid
            FROM bronze_decp_marches
            WHERE uid = COALESCE(acheteur_id, '') || COALESCE(id_marche, '') || '_' || COALESCE(code_cpv, '')
        """))
        connexion.execute(text("CREATE INDEX ON uid_decp_remplaces (uid)"))

        print("  silver_marches <- bronze_decp_marches (dernière version par uid) ...")
        connexion.execute(text(r"""
            INSERT INTO silver_marches (
                uid, source, siret_acheteur, nom_acheteur,
                objet, montant, code_cpv,
                date_notification, date_publication, duree_mois,
                duree_restante_mois, modification_id
            )
            SELECT DISTINCT ON (uid)
                uid,
                'DECP',
                CASE WHEN acheteur_id ~ '^\d{14}$' THEN acheteur_id ELSE NULL END,
                NULLIF(acheteur_nom, ''),
                NULLIF(objet, ''),
                NULLIF(montant, '')::numeric,
                NULLIF(code_cpv, ''),
                NULLIF(date_notification, '')::date,
                NULLIF(date_publication, '')::date,
                NULLIF(duree_mois, '')::numeric,
                NULLIF(duree_restante_mois, '')::numeric,
                COALESCE(NULLIF(modification_id, '')::int, 0)
            FROM bronze_decp_marches b
            WHERE uid IS NOT NULL
              AND NOT (
                  uid = COALESCE(acheteur_id, '') || COALESCE(id_marche, '')
                  AND EXISTS (SELECT 1 FROM uid_decp_remplaces r WHERE r.uid = b.uid)
              )
            ORDER BY uid, COALESCE(NULLIF(modification_id, '')::int, 0) DESC, date_chargement DESC
        """))

        print("  silver_marches <- bronze_ted_notices (dernière version par avis) ...")
        connexion.execute(text(r"""
            INSERT INTO silver_marches (
                uid, source, siret_acheteur, nom_acheteur,
                objet, montant, code_cpv,
                date_notification, date_publication, duree_mois,
                duree_restante_mois, modification_id
            )
            SELECT DISTINCT ON (publication_number)
                'TED-' || publication_number,
                'TED',
                CASE WHEN buyer_identifier ~ '^\d{14}$' THEN buyer_identifier ELSE NULL END,
                NULLIF(buyer_name, ''),
                NULLIF(objet, ''),
                NULLIF(montant, '')::numeric,
                NULLIF(code_cpv, ''),
                NULLIF(publication_date, '')::date,
                NULLIF(publication_date, '')::date,
                NULL,
                NULL,
                NULL
            FROM bronze_ted_notices
            WHERE publication_number IS NOT NULL
            ORDER BY publication_number, date_chargement DESC
        """))

        print("  silver_attributions <- bronze_decp_marches (tous les titulaires distincts par marché) ...")
        connexion.execute(text(r"""
            INSERT INTO silver_attributions (uid, siret_titulaire, nom_titulaire, source)
            SELECT DISTINCT uid, titulaire_id, titulaire_nom, 'DECP'
            FROM bronze_decp_marches
            WHERE titulaire_id ~ '^\d{14}$'
              AND uid IN (SELECT uid FROM silver_marches WHERE source = 'DECP')
            ON CONFLICT (uid, siret_titulaire) DO NOTHING
        """))

        print("  silver_attributions <- bronze_ted_notices ...")
        connexion.execute(text(r"""
            INSERT INTO silver_attributions (uid, siret_titulaire, nom_titulaire, source)
            SELECT DISTINCT 'TED-' || publication_number, winner_identifier, winner_name, 'TED'
            FROM bronze_ted_notices
            WHERE winner_identifier ~ '^\d{14}$'
              AND ('TED-' || publication_number) IN (SELECT uid FROM silver_marches WHERE source = 'TED')
            ON CONFLICT (uid, siret_titulaire) DO NOTHING
        """))

        print("  Résolution d'identité niveau 2 (titulaires, tous secteurs) — normalisation déterministe ...")
        nb_titulaires_normalises = _resoudre_titulaires_niveau_2_tous_secteurs(connexion)
        print(f"    {nb_titulaires_normalises} couple(s) marché/titulaire supplémentaire(s) résolu(s)")

        print("  Résolution d'identité niveaux 2/3 (acheteurs) — normalisation puis rapprochement flou ...")
        # Cache du niveau 3 (nom -> rapprochement flou) partagé entre
        # acheteurs et titulaires : cf. resoudre(), paramètre cache_flou.
        cache_flou: dict = {}
        nb_acheteurs_resolus = _resoudre_acheteurs_niveaux_2_3(connexion, cache_flou)
        print(f"    {nb_acheteurs_resolus} acheteur(s) supplémentaire(s) résolu(s)")

        print("  Résolution d'identité niveaux 2/3 (titulaires) — normalisation puis rapprochement flou ...")
        nb_titulaires_resolus = _resoudre_titulaires_niveaux_2_3(connexion, cache_flou)
        print(f"    {nb_titulaires_resolus} couple(s) marché/titulaire supplémentaire(s) résolu(s)")

        # Validation de plausibilité des dates (sujet, section 6 : silver
        # "validée"). Une erreur de saisie côté source peut produire une
        # date syntaxiquement valide mais absurde (ex. constaté en base :
        # '0206-06-23') : ::date l'accepte silencieusement, contrairement
        # au SIRET déjà validé par regex. Bornes larges (pas un jugement sur
        # la fenaître de 3-5 ans du périmètre, seulement un filtre anti-
        # corruption) : jamais une date fabriquée en remplacement, seulement
        # NULL — même principe que le reste de la couche silver.
        print("  Validation de plausibilité des dates (bornes 2000-01-01 .. aujourd'hui+2 ans) ...")
        resultat_dates_notif = connexion.execute(text("""
            UPDATE silver_marches
            SET date_notification = NULL
            WHERE date_notification IS NOT NULL
              AND date_notification NOT BETWEEN DATE '2000-01-01' AND (CURRENT_DATE + INTERVAL '2 years')::date
        """))
        resultat_dates_publi = connexion.execute(text("""
            UPDATE silver_marches
            SET date_publication = NULL
            WHERE date_publication IS NOT NULL
              AND date_publication NOT BETWEEN DATE '2000-01-01' AND (CURRENT_DATE + INTERVAL '2 years')::date
        """))
        nb_dates_invalidees = resultat_dates_notif.rowcount + resultat_dates_publi.rowcount

        # Détection des doublons probables inter-sources (DECP/TED). Une
        # ligne TED peut correspondre à PLUSIEURS candidats DECP à la fois
        # (ex. plusieurs lots du même marché aux montants/dates très
        # proches) : un simple UPDATE...FROM sur une jointure 1-vers-N a un
        # résultat non spécifié par PostgreSQL (dépend du plan d'exécution,
        # non garanti stable d'une exécution à l'autre) — trouvé par revue
        # de code indépendante le 20/08/2026, vérifié sur 10 cas réels en
        # base. Corrigé : DISTINCT ON (ted.uid) sélectionne explicitement,
        # pour chaque ligne TED, le candidat DECP le plus proche en date
        # (puis decp.uid comme tie-break final pour une reproductibilité
        # totale en cas d'égalité parfaite) — un choix déterministe et
        # justifié, jamais un pick arbitraire.
        print("  Détection des doublons probables inter-sources (DECP/TED) ...")
        resultat_doublons = connexion.execute(text("""
            UPDATE silver_marches ted
            SET doublon_probable_de = candidats.decp_uid
            FROM (
                SELECT DISTINCT ON (t.uid) t.uid AS ted_uid, d.uid AS decp_uid
                FROM silver_marches t
                JOIN silver_marches d ON d.source = 'DECP'
                WHERE t.source = 'TED'
                  AND t.doublon_probable_de IS NULL
                  AND t.siret_acheteur IS NOT NULL
                  AND t.siret_acheteur = d.siret_acheteur
                  AND t.code_cpv IS NOT NULL AND d.code_cpv IS NOT NULL
                  AND LEFT(t.code_cpv, 4) = LEFT(d.code_cpv, 4)
                  AND t.montant IS NOT NULL AND d.montant IS NOT NULL
                  AND ABS(t.montant - d.montant) <= 0.01 * GREATEST(d.montant, 1)
                  AND t.date_notification IS NOT NULL AND d.date_notification IS NOT NULL
                  AND ABS(t.date_notification - d.date_notification) <= 30
                ORDER BY t.uid, ABS(t.date_notification - d.date_notification), d.uid
            ) AS candidats
            WHERE ted.uid = candidats.ted_uid
        """))

        nb_total = connexion.execute(text("SELECT COUNT(*) FROM silver_marches")).scalar()
        nb_uid_distincts = connexion.execute(text("SELECT COUNT(DISTINCT uid) FROM silver_marches")).scalar()
        nb_decp = connexion.execute(text("SELECT COUNT(*) FROM silver_marches WHERE source = 'DECP'")).scalar()
        nb_ted = connexion.execute(text("SELECT COUNT(*) FROM silver_marches WHERE source = 'TED'")).scalar()
        nb_sans_acheteur = connexion.execute(text(
            "SELECT COUNT(*) FROM silver_marches WHERE siret_acheteur IS NULL"
        )).scalar()
        nb_attributions = connexion.execute(text("SELECT COUNT(*) FROM silver_attributions")).scalar()
        repartition_methode_acheteur = connexion.execute(text("""
            SELECT COALESCE(methode_resolution_acheteur, 'siret_exact'), COUNT(*)
            FROM silver_marches WHERE siret_acheteur IS NOT NULL
            GROUP BY 1 ORDER BY 2 DESC
        """)).fetchall()
        repartition_methode_titulaire = connexion.execute(text("""
            SELECT methode_resolution, COUNT(*) FROM silver_attributions GROUP BY 1 ORDER BY 2 DESC
        """)).fetchall()

    print("\n✅ Transformation silver terminée.")
    print(f"  silver_marches : {nb_total} ligne(s) ({nb_decp} DECP, {nb_ted} TED), "
          f"{nb_uid_distincts} uid distinct(s)")
    print(f"  silver_attributions : {nb_attributions} couple(s) marché/titulaire distinct(s)")
    print(f"  {resultat_doublons.rowcount} doublon(s) probable(s) inter-sources flagué(s) "
          f"(non supprimés, exclus de gold uniquement)")
    print(f"  {nb_dates_invalidees} date(s) implausible(s) détectée(s) et mise(s) à NULL "
          f"(hors 2000-01-01 .. aujourd'hui+2 ans, jamais une date fabriquée en remplacement)")
    print(f"  {nb_sans_acheteur} marché(s) toujours sans SIRET acheteur valide "
          f"(conservé(s) en silver pour audit, exclu(s) de gold)")
    print(f"  Méthode de résolution acheteurs : {dict(repartition_methode_acheteur)}")
    print(f"  Méthode de résolution titulaires : {dict(repartition_methode_titulaire)}")


if __name__ == "__main__":
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    transformer_silver_marches()
