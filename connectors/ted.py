"""
Connecteur TED (Tenders Electronic Daily) — API Search publique v3, sans clé.

Vérifié en conditions réelles le 2026-08-03 (comme le préconise le sujet S1,
"explorer TED à la main") contre https://api.ted.europa.eu/v3/notices/search :
    - POST, corps JSON {"query": ..., "fields": [...], "scope": "ALL",
      "paginationMode": "ITERATION"}, anonyme (aucune clé requise).
    - **`scope` : "ALL" (couvre l'archive complète), jamais "ACTIVE".**
      Bug trouvé le 01/09/2026 en vérifiant la profondeur historique
      réellement couverte (sujet, section 5 : *"documenter la profondeur
      historique réellement couverte"*) : `scope="ACTIVE"` ne renvoie que
      les avis encore "actifs" dans le système TED (non archivés) — vérifié
      en base, ~7 990 avis couvrant seulement avril-août 2026 (~4 mois),
      alors que le pipeline prétendait couvrir 3 ans partout dans la
      documentation. `scope="ALL"` sur la même requête (même fenêtre de 3
      ans, même filtre pays/type) renvoie 101 773 avis avec des dates
      remontant exactement au 1er jour de la fenêtre demandée (vérifié en
      direct : `publication-date>=20230901` renvoie des avis dès
      2023-09-01) — c'est la bonne valeur pour une analyse d'attributions
      passées, `ACTIVE` étant réservé à un usage différent (avis encore en
      cours de validité dans le système TED, non pertinent pour des
      marchés déjà attribués).
    - Champs eForms (kebab-case) confirmés utiles pour ce périmètre :
      notice-type, form-type (form-type="result" = avis d'attribution),
      publication-number, publication-date, buyer-name, buyer-country,
      buyer-identifier, winner-name, winner-country, winner-identifier,
      classification-cpv, total-value, notice-title, procedure-type.
    - buyer-identifier / winner-identifier renvoient, pour les entités
      françaises, un identifiant à 14 chiffres au format SIRET (ex.
      "93843503900012") — une vraie jointure est possible, pas seulement un
      nom. Absent sur une partie des avis (cf. limite déjà documentée pour
      DECP : jamais un SIRET inventé si absent).
    - Pagination par itérationNextToken (pas de page numérotée).
    - France, 3 ans, tous secteurs (périmètre d'import depuis le
      31/08/2026, cf. README) avec `scope="ALL"` : 101 773 avis
      d'attribution au 01/09/2026 (contre ~7 990 avec l'ancien bug de
      `scope="ACTIVE"`, et ~330 avec l'ancien filtre CPV72 en dur avant le
      31/08/2026) — toujours une insertion SQL directe (pas de COPY/staging
      nécessaire, contrairement à DECP dont le volume se compte en
      millions de lignes).
"""
import time
from datetime import date, timedelta

import requests

BASE_URL = "https://api.ted.europa.eu/v3/notices/search"

CHAMPS = [
    "publication-number", "notice-identifier", "notice-type", "form-type",
    "publication-date", "dispatch-date",
    "buyer-name", "buyer-country", "buyer-identifier",
    "winner-name", "winner-country", "winner-identifier",
    "classification-cpv", "total-value", "notice-title",
    "procedure-type",
    # Critères d'attribution eForms (ajout du 27/11/2026, cf.
    # db/migration_006_criteres_attribution.sql) : BT-539 type, BT-541
    # poids, BT-5421 nature du poids. Listes à plat, tous lots confondus.
    "award-criterion-type-lot", "award-criterion-number-lot",
    "award-criterion-number-weight-lot",
]

TAILLE_PAGE = 250
NB_ESSAIS_MAX = 8  # 429 constaté en conditions réelles (03/09/2026) sur une pagination
# complète ~410 pages (scope="ALL", sans filtre CPV, cf. exporter_perimetre_complet
# ci-dessous) : sans retry, une seule réponse 429 mi-parcours perdait toute la
# progression déjà récupérée (exporter_perimetre_complet accumule en mémoire et ne
# renvoie qu'à la fin). Même raisonnement que connectors/boamp.py::_requete_avec_retry.


def _valeur_ou_premier_element(valeur):
    """buyer-name/winner-name rendent une liste par langue (["NOM"]) ;
    notice-title rend une chaîne directe par langue. On gère les deux."""
    if isinstance(valeur, list):
        return valeur[0] if valeur else None
    return valeur


def _premiere_valeur_multilingue(champ) -> str | None:
    """
    Les champs texte TED (buyer-name, winner-name, notice-title...) sont
    rendus par langue : {"fra": [...] ou "...", "eng": [...] ou "...", ...}.
    On préfère le français quand il existe, sinon la première langue
    disponible.
    """
    if not champ:
        return None
    if isinstance(champ, str):
        return champ
    if "fra" in champ and champ["fra"]:
        return _valeur_ou_premier_element(champ["fra"])
    for valeurs in champ.values():
        resultat = _valeur_ou_premier_element(valeurs)
        if resultat:
            return resultat
    return None


def _premiere_date(valeur: str | None) -> str | None:
    """Les dates TED sont au format ISO avec fuseau ("2026-04-28+02:00" ou
    "2026-04-27Z") : les 10 premiers caractères suffisent pour une DATE SQL."""
    if not valeur or len(valeur) < 10:
        return None
    return valeur[:10]


def _rechercher_page(query: str, iteration_token: str | None = None) -> dict:
    """POST avec retry/backoff sur 429 (honore Retry-After si présent, sinon
    backoff exponentiel plafonné à 60s) et sur toute autre erreur réseau ou
    HTTP transitoire — cf. NB_ESSAIS_MAX ci-dessus. Lève RuntimeError après
    épuisement des essais, jamais un plantage sans contexte."""
    corps = {
        "query": query,
        "fields": CHAMPS,
        "limit": TAILLE_PAGE,
        "scope": "ALL",
        "paginationMode": "ITERATION",
    }
    if iteration_token:
        corps["iterationNextToken"] = iteration_token

    derniere_erreur = None
    for essai in range(NB_ESSAIS_MAX):
        try:
            reponse = requests.post(BASE_URL, json=corps, timeout=30)
            if reponse.status_code == 429:
                attente = reponse.headers.get("Retry-After")
                attente = int(attente) if attente and attente.isdigit() else 2 ** essai
                time.sleep(min(attente, 60))
                continue
            reponse.raise_for_status()
            return reponse.json()
        except requests.exceptions.RequestException as e:
            derniere_erreur = e
            if essai < NB_ESSAIS_MAX - 1:
                time.sleep(min(2 ** essai, 60))
    raise RuntimeError(
        f"TED : échec persistant après {NB_ESSAIS_MAX} essais (429 ou erreur réseau)"
    ) from derniere_erreur


def _code_cpv_du_perimetre(identifiants_cpv: list[str], prefixe_cpv: str | None) -> str | None:
    """
    Un avis TED porte souvent plusieurs codes CPV (classification-cpv est une
    liste). Quand la requête filtre sur "au moins un code commence par
    prefixe_cpv" (prefixe_cpv non None), le premier élément de la liste
    n'est pas forcément celui qui a fait matcher le filtre — le stocker tel
    quel pouvait silencieusement placer un marché hors périmètre 72xxxxxx
    dans `marches.code_cpv` (bug trouvé en vérifiant la base : 45/273
    marchés TED concernés). On préfère donc le code qui appartient
    réellement au périmètre demandé ; à défaut, on retombe sur le premier
    élément plutôt que de perdre le CPV.

    prefixe_cpv=None (défaut depuis le 31/08/2026, cf. exporter_perimetre_complet
    ci-dessous) : aucun filtre de périmètre n'est appliqué à la requête —
    on retient simplement le premier code CPV de la liste, représentatif,
    sans supposer d'appartenance à un périmètre particulier.
    """
    if not identifiants_cpv:
        return None
    if prefixe_cpv is None:
        return identifiants_cpv[0]
    return next((c for c in identifiants_cpv if c.startswith(prefixe_cpv)), identifiants_cpv[0])


def _extraire_criteres(brute: dict) -> list[dict]:
    """
    Critères d'attribution d'un avis eForms, dans l'ordre publié.

    Vérifié en direct le 27/11/2026 sur des avis CPV 72 France : les trois
    champs sont des listes parallèles à plat (un élément par critère, lots
    répétés à la suite), ex. avis 308-2026 : types ["quality", "price",
    "quality", "price"], poids ["70", "30", "70", "30"], nature ["poi-exa",
    ...]. Elles ne sont pas toujours de même longueur : certains avis
    publient les types sans aucun poids (le poids n'est alors que dans le
    libellé libre, jamais interprété ici). Un poids n'est associé à un type
    que si les listes ont la même longueur — sinon le type est gardé sans
    poids plutôt que d'apparier au hasard.
    """
    types = brute.get("award-criterion-type-lot") or []
    poids = brute.get("award-criterion-number-lot") or []
    natures = brute.get("award-criterion-number-weight-lot") or []
    poids_alignes = len(poids) == len(types)
    natures_alignees = len(natures) == len(types)
    return [
        {
            "rang": i,
            "type_critere": type_critere,
            "poids": poids[i] if poids_alignes else None,
            "nature_poids": natures[i] if natures_alignees else None,
        }
        for i, type_critere in enumerate(types)
    ]


def _normaliser_notice(brute: dict, prefixe_cpv: str) -> dict:
    identifiants_cpv = brute.get("classification-cpv") or []
    return {
        "publication_number": brute.get("publication-number"),
        "notice_identifier": brute.get("notice-identifier"),
        "publication_date": _premiere_date(brute.get("publication-date")),
        "buyer_name": _premiere_valeur_multilingue(brute.get("buyer-name")) or "Acheteur inconnu",
        "buyer_country": (brute.get("buyer-country") or [None])[0],
        "buyer_identifier": (brute.get("buyer-identifier") or [None])[0],
        "winner_name": _premiere_valeur_multilingue(brute.get("winner-name")),
        "winner_country": (brute.get("winner-country") or [None])[0],
        "winner_identifier": (brute.get("winner-identifier") or [None])[0],
        "code_cpv": _code_cpv_du_perimetre(identifiants_cpv, prefixe_cpv),
        "montant": brute.get("total-value"),
        "objet": _premiere_valeur_multilingue(brute.get("notice-title")),
        "procedure_type": brute.get("procedure-type"),
        "criteres": _extraire_criteres(brute),
    }


def exporter_perimetre_complet(
    prefixe_cpv: str | None = None,
    pays: str = "FRA",
    annees_historique: int = 3,
    max_pages: int | None = None,
) -> list[dict]:
    """
    Récupère l'intégralité des avis d'attribution (form-type=result) France/
    3 ans — tous secteurs, tous acheteurs, aucune sélection manuelle — via
    pagination complète par itérationNextToken jusqu'à épuisement des
    résultats.

    prefixe_cpv=None (défaut depuis le 31/08/2026) : aucun filtre CPV à la
    requête — 101 773 avis au 01/09/2026 (`scope="ALL"`, cf. docstring
    module ; contre ~7 990 avec l'ancien bug `scope="ACTIVE"`, et ~330 avec
    l'ancien filtre CPV 72xxxxxx en dur avant le 31/08/2026). Même
    raisonnement que connectors/decp.py : filtrer par CPV à la source
    écarterait définitivement tout marché mal étiqueté. Le périmètre CPV
    72xxxxxx du sujet (section 6) est appliqué en aval, dans
    scripts/construire_gold_marches.py. Passer prefixe_cpv="72" reste
    possible pour un export ponctuel restreint (ancien comportement).

    max_pages : borne le nombre de pages récupérées (même principe que
    connectors/boamp.py::rechercher_resultats_marche) — ajouté le
    01/09/2026 en conséquence directe du passage à `scope="ALL"` : sans
    filtre CPV, une récupération complète est ~410 pages (101 773 avis /
    250 par page), inadapté à un test unitaire qui n'a besoin que de
    vérifier un comportement, pas le volume exact. None (défaut) récupère
    l'intégralité, comme avant.
    """
    date_min = date.today() - timedelta(days=365 * annees_historique)
    query = f"buyer-country={pays} AND publication-date>={date_min:%Y%m%d} AND form-type=result"
    if prefixe_cpv:
        query = f"classification-cpv={prefixe_cpv}* AND {query}"

    notices: list[dict] = []
    token = None
    page_num = 0
    while True:
        page = _rechercher_page(query, iteration_token=token)
        lot = page.get("notices", [])
        notices_normalisees = (_normaliser_notice(n, prefixe_cpv) for n in lot)
        # Le filtre buyer-country de la requête n'est pas fiable côté API :
        # constaté en base (bronze_ted_notices), des institutions UE hors
        # France (Commission européenne à Bruxelles/BEL, Parlement européen
        # à Luxembourg/LUX) sont renvoyées malgré buyer-country=FRA. Même
        # principe que _code_cpv_du_perimetre : ne jamais faire confiance
        # au seul filtre de requête, revérifier sur la valeur réellement
        # portée par chaque notice avant de la garder.
        notices.extend(n for n in notices_normalisees if n["buyer_country"] == pays)
        token = page.get("iterationNextToken")
        total = page.get("totalNoticeCount", 0)
        page_num += 1
        if not lot or not token or len(notices) >= total:
            break
        if max_pages is not None and page_num >= max_pages:
            break

    return notices


if __name__ == "__main__":
    # Test manuel rapide : à lancer avec `python connectors/ted.py`
    resultats = exporter_perimetre_complet()
    print(f"{len(resultats)} avis d'attribution récupéré(s)")
    for r in resultats[:3]:
        print(r)
