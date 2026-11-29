import sys
sys.path.append(".")

import statistics
from collections import Counter

from db.connection import get_engine
from scripts.detecter_sortant import detecter_sortant
from scripts.agent_expansion_couverture import (
    agent_expansion_couverture,
    construire_message_centrale_achat,
    detecter_centrale_achat,
    SEUIL_COUVERTURE_SUFFISANTE,
)
from scripts.schemas import FicheDeFaits

SCORES_COUVERTURE = {
    "élevée": 1.0,
    "moyenne": 0.66,
    "faible": 0.33,
    "aucune": 0.0,
}

# Piège du sujet (section 8) : "Concurrent hors France -> score de confiance
# dégradé et déclaré". Un concurrent hors France ne peut pas être vérifié via
# le référentiel SIRENE (identité, activité, existence légale) : sa présence
# dégrade donc la confiance qu'on peut avoir sur la liste des concurrents,
# même si le sortant lui-même reste bien identifié.
COUVERTURE_MAX_SI_CONCURRENT_ETRANGER = 0.33  # plafonnée à "faible", jamais mieux

# Correctif du 03/09/2026 : depuis que l'axe "acheteurs comparables" de
# l'agent d'expansion élargit réellement concurrents_observes (cf.
# historique_elargi ci-dessous), la liste peut atteindre plusieurs dizaines
# de noms (jusqu'à 80+ constaté en base, périmètre national) — contraire au
# sujet, section 2 : "bloc de décision ... lisible en 30 secondes". Les N
# plus fréquents restent affichés (le signal le plus actionnable pour une
# décision GO/No-Go), le reste compté explicitement plutôt que tronqué
# silencieusement (même principe que la couverture : jamais masquer un trou).
MAX_CONCURRENTS_AFFICHES = 10

# Fourchette de prix : à partir de ce nombre de marchés distincts à montant
# publié, la fourchette affichée est la moitié centrale (1er-3e quartile)
# plutôt que le min/max brut — cf. commentaire dans construire_fiche_de_faits.
SEUIL_FOURCHETTE_CENTRALE = 5
# Correctif du 28/11/2026 : un montant sous 1 € n'est jamais un prix. Constaté
# en gold : 3 montants négatifs (avenant en moins-value publié comme un écart :
# le silver retient la modification la plus récente, ex. -6 026,64 € au lieu
# de 230 130 €), 3 189 montants nuls (TED et DECP) et 2 273 montants fictifs
# (0,1 à 0,2 €). Un vrai briefing affichait « -6 027 € — 88 575 € ». Ils sont
# écartés de la fourchette, jamais remplacés par une valeur devinée.
MONTANT_MIN_PRIX = 1.0
CLES_METADONNEES_PRIX = {"fourchette_prix_nb_marches", "fourchette_prix_methode"}

# Pondération de l'acheteur (ajout du 27/11/2026) : critères d'attribution
# TED eForms (table criteres_attribution, cf.
# db/migration_006_criteres_attribution.sql). Seules les natures de poids
# chiffrées et proportionnelles sont exploitables : pourcentage, points et
# fraction décimale exacts (la part du prix est un rapport, indépendant de
# l'échelle). "ord-imp" (ordre d'importance) n'a pas de poids.
NATURES_POIDS_EXPLOITABLES = ("per-exa", "poi-exa", "dec-exa")
# eForms distingue "price" et "cost" (coût du cycle de vie) : tous deux
# relèvent du critère financier face à "quality" (sujet, section 1 : "prix
# contre valeur technique").
TYPES_CRITERE_FINANCIER = ("price", "cost")
# Couverture de la section : taille d'échantillon, même seuil que la
# fourchette de prix centrale — un seul avis ne donne jamais une certitude.
SEUIL_AVIS_PONDERATION = 5
MAX_UIDS_PROVENANCE = 5


def _ponderation_acheteur(siret_acheteur: str, connexion) -> dict | None:
    """
    Part du critère financier (prix + coût) dans la pondération publiée par
    l'acheteur, calculée avis par avis puis résumée (médiane, étendue).

    Périmètre : tous les marchés gold de l'acheteur (habitude décisionnelle
    de l'acheteur, sujet section 2), pas seulement la famille CPV du
    sortant, trop étroite pour ce signal. Un avis n'est retenu que si tous
    ses critères ont un poids, dans une seule nature exploitable, de somme
    positive — un avis mêlant points et pourcentages (lots hétérogènes)
    est écarté plutôt que mal additionné. Retourne None sans avis
    exploitable.
    """
    from sqlalchemy import text
    lignes = connexion.execute(text("""
        SELECT c.uid_marche,
               100 * SUM(c.poids) FILTER (WHERE c.type_critere = ANY(:financiers)) / SUM(c.poids)
        FROM criteres_attribution c
        JOIN marches m ON m.uid = c.uid_marche
        WHERE m.siret_acheteur = :siret
        GROUP BY c.uid_marche
        HAVING COUNT(c.poids) = COUNT(*)
           AND COUNT(DISTINCT c.nature_poids) = 1
           AND bool_and(c.nature_poids = ANY(:natures))
           AND SUM(c.poids) > 0
        ORDER BY c.uid_marche
    """), {
        "siret": siret_acheteur,
        "financiers": list(TYPES_CRITERE_FINANCIER),
        "natures": list(NATURES_POIDS_EXPLOITABLES),
    }).fetchall()
    if not lignes:
        return None
    parts = [float(part or 0) for _, part in lignes]
    return {
        "uids": [uid for uid, _ in lignes],
        "mediane": round(statistics.median(parts)),
        "min": round(min(parts)),
        "max": round(max(parts)),
    }


def _fait_ponderation(siret_acheteur: str, connexion) -> dict:
    ponderation = _ponderation_acheteur(siret_acheteur, connexion)
    if ponderation is None:
        return {
            "cle": "ponderation_acheteur",
            "valeur": "non disponible",
            "provenance": (
                "aucun avis TED eForms de cet acheteur ne publie de pondération chiffrée "
                "(DECP ne publie jamais les critères)"
            ),
            "couverture": 0.0,
        }
    n = len(ponderation["uids"])
    prix = ponderation["mediane"]
    if n == 1:
        detail = "1 avis TED, indicatif"
    elif ponderation["min"] == ponderation["max"]:
        detail = f"identique sur {n} avis TED, indicatif"
    else:
        detail = (f"médiane sur {n} avis TED, prix entre {ponderation['min']} "
                  f"et {ponderation['max']} %, indicatif")
    uids_cites = ponderation["uids"][:MAX_UIDS_PROVENANCE]
    reste = n - len(uids_cites)
    return {
        "cle": "ponderation_acheteur",
        "valeur": f"prix/coût {prix} % — qualité {100 - prix} % ({detail})",
        "provenance": (
            "critères d'attribution TED eForms (BT-539 type, BT-541 poids), tous marchés "
            f"de l'acheteur : {', '.join(uids_cites)}" + (f" et {reste} autre(s)" if reste else "")
        ),
        "couverture": round(min(1.0, n / SEUIL_AVIS_PONDERATION), 2),
    }


def _valider(fiche: dict) -> dict:
    """
    Sortie structurée, validation systématique (sujet, section 9 :
    "Pydantic et JSON Schéma, validation systématique") : chaque fiche de
    faits produite par construire_fiche_de_faits() passe par
    scripts.schemas.FicheDeFaits avant d'être renvoyée à l'appelant — une
    valeur de type inattendu, une couverture hors [0,1] ou une provenance
    vide lève une erreur de validation ici, immédiatement, plutôt que de se
    propager silencieusement jusqu'au texte verbalisé.

    Correctif du 02/09/2026 : `exclude_none=True` sur le dump global
    supprimait aussi la clé "valeur" de tout `Fait` dont la valeur est
    légitimement `None` (ex. `fourchette_prix_min`/`max` sans montant
    publié sur la famille) — pas seulement "raison"/"marches_support" au
    niveau racine. `scripts/bloc_de_decision.py` accède à
    `valeurs["fourchette_prix_min"]["valeur"]` sans `.get()` : la clé
    manquante levait un `KeyError` en production sur tout acheteur/CPV
    réel sans aucun montant publié (cas vérifié en base, ex.
    siret_acheteur="26750004902888", code_cpv="72250000") — un plantage du
    point d'entrée principal du produit. `exclude_none` ne s'applique donc
    plus qu'aux deux champs racine réellement optionnels.
    """
    dump = FicheDeFaits(**fiche).model_dump(mode="json")
    for cle in ("raison", "marches_support"):
        if dump.get(cle) is None:
            dump.pop(cle, None)
    return dump


def construire_fiche_de_faits(siret_acheteur: str, code_cpv: str) -> dict:
    """
    Transforme un résultat de détection du sortant en fiche de faits JSON,
    conforme au bloc de décision exigé : sortant, concurrents, fourchette de
    prix, pondération de l'acheteur (critères TED eForms, quand publiés),
    couverture globale.
    """
    # Piège du sujet (section 8) : "marché passé par une centrale d'achat ->
    # limite de couverture signalée". Vérifié EN PREMIER et INCONDITIONNELLEMENT
    # (pas seulement quand la couverture est faible) : la limite tient à
    # l'identité de l'acheteur (le SIRET en base est celui de la centrale,
    # jamais de l'organisme bénéficiaire réel), pas au volume de marchés
    # retrouvés sous ce SIRET. Une centrale comme l'UGAP a typiquement BEAUCOUP
    # de marchés — la gater derrière un seuil de couverture faible la aurait
    # rendue muette sur le cas courant et ne se serait déclenchée que par
    # coïncidence, jamais correctement pour ce piège précis.
    engine = get_engine()
    with engine.connect() as connexion:
        centrale = detecter_centrale_achat(siret_acheteur, connexion)
    if centrale is not None:
        return _valider({
            "faits": [],
            "couverture_globale": 0.0,
            "raison": construire_message_centrale_achat(centrale),
        })

    resultat = detecter_sortant(siret_acheteur, code_cpv)
    expansions_appliquees: list[dict] = []
    historique_elargi: list[dict] = []
    montants_elargis: dict = {}

    # Agent "Expansion pilotée par la couverture" (sujet, section 4 et 6, S6 :
    # scripts/agent_expansion_couverture.py) : déclenché uniquement quand la
    # requête directe est pauvre (couverture insuffisante) — jamais sur un
    # résultat déjà satisfaisant, pour ne pas alourdir le cas courant.
    if resultat.get("nb_marches_famille", 0) < SEUIL_COUVERTURE_SUFFISANTE:
        expansion = agent_expansion_couverture(siret_acheteur, code_cpv)

        if expansion["type"] == "donnees_insuffisantes":
            return _valider({
                "faits": [],
                "couverture_globale": 0.0,
                "raison": expansion["message"],
            })

        resultat = expansion["resultat_sortant"]
        expansions_appliquees = expansion["expansions_appliquees"]
        # Correctif du 03/09/2026 : l'axe "acheteurs comparables" de l'agent
        # d'expansion (scripts/agent_expansion_couverture.py) calculait une
        # liste d'acheteurs comparables mais elle n'était jamais utilisée
        # jusqu'ici — les concurrents/prix restaient strictement ceux du
        # seul acheteur d'origine, malgré la documentation ("statistiques de
        # prix/concurrents élargies"). Récupérée ici et fusionnée ci-dessous
        # (jamais utilisée pour le sortant lui-même, qui reste résultat["..."]
        # du seul acheteur d'origine).
        historique_elargi = expansion.get("historique_elargi", [])
        montants_elargis = expansion.get("montants_elargis", {})

    score = SCORES_COUVERTURE.get(resultat["confiance"], 0.0)

    if resultat["sortant_probable"] is None:
        return _valider({
            "faits": [],
            "couverture_globale": 0.0,
            "raison": resultat["raison"],
        })

    # Fusion avec l'historique des acheteurs comparables (si l'agent
    # d'expansion en a trouvé, cf. ci-dessus) : élargit uniquement les
    # statistiques ci-dessous (concurrents, prix), jamais le sortant
    # (resultat["sortant_probable"]/"siren_sortant" restent ceux du seul
    # acheteur d'origine, déjà figés avant cette fusion).
    historique = resultat["historique"] + historique_elargi

    # Couverture de l'échéance estimée (sujet section 4 : "estimer la date
    # d'expiration à partir de la date d'attribution et de la durée
    # (inférée par famille de marché quand elle manque)") : une durée
    # réellement publiée par la source garde la couverture normale du
    # sortant ; une durée inférée par médiane CPV dégrade la couverture
    # (c'est une estimation, jamais aussi certaine qu'une donnée source) ;
    # aucune durée disponible nulle part sur ce CPV -> couverture nulle,
    # jamais un chiffre fabriqué.
    duree_source = resultat.get("duree_source")
    if duree_source == "reelle":
        couverture_expiration = score
    elif duree_source == "inferee_famille_cpv":
        couverture_expiration = round(score * 0.5, 2)
    else:
        couverture_expiration = 0.0

    # Concurrents observés : les autres entreprises de la même famille de
    # marchés, hors le sortant actuel, sans doublon, dans l'ordre d'apparition.
    # Chaque concurrent porte sa fréquence d'apparition sur l'ensemble des
    # attributions retrouvées pour cet acheteur/CPV — formulation exigée par
    # le sujet (section 2) : jamais une "part de marché" en %, toujours un
    # compte brut ("X apparaît dans N des M attributions retrouvées"), qui
    # ne prétend pas être une part de marché faute d'univers exhaustif connu.
    # Les concurrents hors France sont explicitement étiquetés dans leur nom
    # (déclaration visible dans le texte final, pas seulement dans un champ
    # technique que personne ne lit).
    total_attributions = len(historique)
    occurrences = Counter()
    hors_france = set()
    ordre_apparition = []
    for h in historique:
        nom = h["denomination"]
        if nom is None or nom == resultat["sortant_probable"]:
            continue
        if nom not in occurrences:
            ordre_apparition.append(nom)
        occurrences[nom] += 1
        if h.get("etat_administratif") == "ETRANGER":
            hors_france.add(nom)

    # Triés par fréquence décroissante (le signal le plus actionnable pour
    # une décision GO/No-Go) puis plafonnés à MAX_CONCURRENTS_AFFICHES — cf.
    # commentaire de la constante. nb_concurrents_hors_france reste compté
    # sur la liste COMPLÈTE (avant troncature), jamais sous-estimé.
    noms_tries = sorted(ordre_apparition, key=lambda n: occurrences[n], reverse=True)

    concurrents = []
    nb_concurrents_hors_france = 0
    for nom in noms_tries:
        if nom in hors_france:
            nb_concurrents_hors_france += 1

    for nom in noms_tries[:MAX_CONCURRENTS_AFFICHES]:
        frequence = f"{occurrences[nom]}/{total_attributions} attribution(s)"
        if nom in hors_france:
            concurrents.append(f"{nom} [hors France] ({frequence})")
        else:
            concurrents.append(f"{nom} ({frequence})")
    if len(noms_tries) > MAX_CONCURRENTS_AFFICHES:
        concurrents.append(
            f"... et {len(noms_tries) - MAX_CONCURRENTS_AFFICHES} autre(s) concurrent(s) observé(s)"
        )

    # Fourchette de prix observée sur toute la famille de marchés. Aucun
    # montant publié sur toute la famille (ex. marchés TED sans montant
    # renseigné) -> couverture nulle, jamais un chiffre fabriqué ni une
    # couverture non nulle sur une valeur absente (même principe que
    # couverture_expiration ci-dessus).
    #
    # Correctif du 04/11/2026, deux défauts constatés en base sur le cas
    # Cour des comptes / objet libre (CPV déduit 72500000, élargi aux
    # acheteurs comparables) : "1 € — 200 000 000 € (n=12)".
    # - Un montant par marché DISTINCT (uid), jamais par ligne d'attribution :
    #   un accord-cadre à 9 titulaires comptait 9 fois, et n affichait le
    #   nombre de marchés du seul acheteur d'origine (12) alors que la
    #   fourchette portait sur 223 lignes élargies. n est désormais un fait
    #   de la fiche (fourchette_prix_nb_marches), donc vérifiable par la porte.
    # - Min/max brut inutilisable dès qu'un seul montant est aberrant (sujet,
    #   section 3 : montants DECP "souvent égaux au plafond d'accord-cadre",
    #   montants symboliques à 1 €). À partir de SEUIL_FOURCHETTE_CENTRALE
    #   marchés, la fourchette est la moitié centrale des montants (1er au
    #   3e quartile) ; en dessous, trop peu de points pour des quartiles, le
    #   min/max reste affiché tel quel.
    montants_par_marche = {
        h["uid"]: h["montant"] for h in resultat["historique"]
        if h["montant"] is not None and h["montant"] >= MONTANT_MIN_PRIX
    }
    montants_par_marche.update(
        {uid: m for uid, m in montants_elargis.items() if m >= MONTANT_MIN_PRIX}
    )
    montants = sorted(montants_par_marche.values())
    nb_marches_prix = len(montants)
    fourchette_centrale = nb_marches_prix >= SEUIL_FOURCHETTE_CENTRALE
    if fourchette_centrale:
        q1, _, q3 = statistics.quantiles(montants, n=4, method="inclusive")
        prix_min, prix_max = float(round(q1)), float(round(q3))
    else:
        prix_min = min(montants) if montants else None
        prix_max = max(montants) if montants else None
    couverture_prix = score if montants else 0.0

    # Couverture du fait "concurrents_observes" : dégradée si au moins un
    # concurrent hors France est présent, car son identité/activité n'a pas
    # pu être vérifiée via SIRENE (référentiel France uniquement). Le seuil
    # se base sur total_attributions (post-fusion avec historique_elargi),
    # pas sur resultat["nb_marches_famille"] seul (qui ne compte que les
    # marchés du seul acheteur d'origine) : des concurrents apportés par
    # l'agent d'expansion (acheteurs comparables) sont un signal réel, même
    # quand l'acheteur d'origine lui-même n'a qu'un seul marché sur ce CPV.
    couverture_concurrents = score if total_attributions > 1 else 0.0
    if nb_concurrents_hors_france > 0:
        couverture_concurrents = min(couverture_concurrents, COUVERTURE_MAX_SI_CONCURRENT_ETRANGER)

    # Dégradation supplémentaire quand les statistiques proviennent en
    # partie d'acheteurs comparables plutôt que du seul acheteur d'origine
    # (même principe que couverture_expiration ci-dessus pour une durée
    # inférée : une estimation sur un périmètre plus large, moins
    # spécifique, jamais présentée avec la même certitude qu'une requête
    # directe sur l'acheteur exact).
    if historique_elargi:
        couverture_prix = round(couverture_prix * 0.5, 2)
        couverture_concurrents = round(couverture_concurrents * 0.5, 2)

    # Toujours l'acheteur d'origine, jamais les acheteurs comparables de
    # l'agent d'expansion : c'est l'habitude de CET acheteur qui est décrite.
    with engine.connect() as connexion:
        fait_ponderation = _fait_ponderation(siret_acheteur, connexion)

    faits = [
        {
            "cle": "titulaire_actuel",
            "valeur": resultat["sortant_probable"],
            "provenance": "table entreprises, via jointure attributions/marches",
            "couverture": score,
        },
        {
            "cle": "duree_restante_mois",
            "valeur": resultat["duree_restante_mois"],
            "provenance": "table marches, champ duree_restante_mois (source DECP)",
            # Champ absent par construction pour tout marché TED (jamais
            # publié à ce niveau, cf. README) : couverture nulle plutôt que
            # `score`, même principe que couverture_expiration ci-dessous —
            # sinon un fait sans valeur gonflerait couverture_globale
            # (moyenne des couvertures) sans qu'aucune section affichée ne
            # le laisse deviner. Correctif du 02/09/2026.
            "couverture": score if resultat.get("duree_restante_mois") is not None else 0.0,
        },
        {
            "cle": "date_expiration_estimee",
            "valeur": resultat.get("date_expiration_estimee") or "inconnue",
            "provenance": (
                "calculé : date_notification + durée réelle (table marches)"
                if duree_source == "reelle"
                else "calculé : date_notification + durée médiane observée sur ce CPV "
                     "(durée réelle absente de la source, notamment tous les marchés TED)"
                if duree_source == "inferee_famille_cpv"
                else "non calculable : aucune durée, réelle ou inférable, disponible pour ce CPV"
            ),
            "couverture": couverture_expiration,
        },
        {
            "cle": "date_dernier_marche",
            "valeur": resultat["date_notification"],
            "provenance": "table marches, champ date_notification",
            "couverture": score,
        },
        {
            "cle": "nombre_marches_historique",
            "valeur": resultat["nb_marches_famille"],
            "provenance": "COUNT sur marches filtré par acheteur et code_cpv",
            "couverture": score,
        },
        {
            "cle": "concurrents_observes",
            "valeur": concurrents if concurrents else "aucun autre concurrent observé",
            "provenance": "table attributions, entreprises distinctes hors sortant sur la même famille CPV",
            "couverture": couverture_concurrents,
        },
        {
            "cle": "fourchette_prix_min",
            "valeur": prix_min,
            "provenance": (
                "1er quartile des montants >= 1 €, un par marché distinct de la même famille"
                if fourchette_centrale
                else "MIN(montant) parmi les montants >= 1 €, un par marché distinct de la même famille"
            ),
            "couverture": couverture_prix,
        },
        {
            "cle": "fourchette_prix_max",
            "valeur": prix_max,
            "provenance": (
                "3e quartile des montants >= 1 €, un par marché distinct de la même famille"
                if fourchette_centrale
                else "MAX(montant) parmi les montants >= 1 €, un par marché distinct de la même famille"
            ),
            "couverture": couverture_prix,
        },
        {
            "cle": "fourchette_prix_nb_marches",
            "valeur": nb_marches_prix,
            "provenance": "nombre de marchés distincts à montant publié >= 1 € utilisés pour la fourchette",
            "couverture": couverture_prix,
        },
        {
            "cle": "fourchette_prix_methode",
            "valeur": "moitié centrale des montants" if fourchette_centrale else "montants extrêmes",
            "provenance": f"quartiles à partir de {SEUIL_FOURCHETTE_CENTRALE} marchés, min/max en dessous",
            "couverture": couverture_prix,
        },
        fait_ponderation,
    ]

    # Trace de l'agent d'expansion (sujet, section 8 : le harnais doit pouvoir
    # vérifier que l'élargissement a bien eu lieu sans parser le texte final).
    # Couverture volontairement dégradée (0.5, même principe que
    # couverture_expiration inférée par médiane CPV) : le résultat repose sur
    # un périmètre plus large que l'acheteur/CPV exact demandé, donc moins
    # spécifique, jamais présenté avec la même certitude qu'une requête directe.
    if expansions_appliquees:
        faits.append({
            "cle": "elargissement_applique",
            "valeur": "; ".join(f"{e['axe']}: {e['valeur']}" for e in expansions_appliquees),
            "provenance": "agent d'expansion pilotée par la couverture (scripts/agent_expansion_couverture.py)",
            "couverture": 0.5,
        })

    # Fait explicite (compté, jamais approximé) pour la déclaration exigée par
    # le sujet et pour que le harnais puisse vérifier automatiquement que le
    # piège est bien couvert, sans avoir à parser le texte du concurrent.
    if nb_concurrents_hors_france > 0:
        faits.append({
            "cle": "nb_concurrents_hors_france",
            "valeur": nb_concurrents_hors_france,
            "provenance": "table entreprises, champ etat_administratif = 'ETRANGER'",
            "couverture": 1.0,  # fait certain : soit on l'a compté, soit il n'existe pas
        })

    # Couverture globale : moyenne des couvertures de tous les faits (honnête,
    # pas juste le meilleur cas). Les métadonnées de la fourchette de prix
    # (taille d'échantillon, méthode) décrivent la même section que
    # fourchette_prix_min/max : les compter en plus donnerait trois fois le
    # poids de la section prix dans la moyenne.
    faits_sections = [f for f in faits if f["cle"] not in CLES_METADONNEES_PRIX]
    couverture_globale = sum(f["couverture"] for f in faits_sections) / len(faits_sections)

    return _valider({
        "faits": faits,
        "couverture_globale": round(couverture_globale, 2),
        "marches_support": resultat["marches_support"],
    })


if __name__ == "__main__":
    import json
    fiche = construire_fiche_de_faits("11000028800016", "72220000")
    print(json.dumps(fiche, indent=2, ensure_ascii=False, default=str))
