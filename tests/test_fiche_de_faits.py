import sys
sys.path.append(".")
from scripts.fiche_de_faits import _valider, construire_fiche_de_faits, MAX_CONCURRENTS_AFFICHES
from scripts.bloc_de_decision import construire_bloc_de_decision


def test_valider_conserve_la_cle_valeur_quand_elle_est_none():
    # Bug trouvé en revue (02/09/2026) : model_dump(..., exclude_none=True)
    # supprimait la clé "valeur" de tout Fait dont la valeur est
    # légitimement None (ex. fourchette de prix sans montant publié),
    # provoquant un KeyError dans scripts/bloc_de_decision.py qui y accède
    # sans .get(). La clé doit rester présente, avec la valeur null.
    fiche = _valider({
        "faits": [
            {"cle": "fourchette_prix_min", "valeur": None, "provenance": "test", "couverture": 0.0},
        ],
        "couverture_globale": 0.0,
        "marches_support": ["uid_test"],
    })
    assert "valeur" in fiche["faits"][0]
    assert fiche["faits"][0]["valeur"] is None
    assert "raison" not in fiche  # champ racine réellement absent, toujours omis


def _famille_reelle_sans_aucun_montant() -> tuple[str, str]:
    # Découverte dynamique (même principe que le piège "CPV mal saisi" de
    # scripts/harnais_evaluation.py) : le cas figé d'origine
    # (26750004902888 / 72250000) a reçu un marché à 3 400 000 € avec le
    # chargement DECP du 27/11/2026 — donnée réelle devenue plus riche, pas
    # une régression. Au moins 2 marchés sur le CPV exact : le seuil
    # d'expansion (SEUIL_COUVERTURE_SUFFISANTE) est atteint, aucun
    # élargissement ne peut donc ramener un montant d'ailleurs.
    from sqlalchemy import text
    from db.connection import get_engine
    with get_engine().connect() as connexion:
        ligne = connexion.execute(text("""
            SELECT siret_acheteur, code_cpv FROM marches
            GROUP BY siret_acheteur, code_cpv
            HAVING COUNT(*) >= 2 AND COUNT(montant) = 0
            ORDER BY COUNT(*) DESC, siret_acheteur, code_cpv
            LIMIT 1
        """)).fetchone()
    assert ligne is not None, "aucune famille réelle sans montant en base"
    return ligne[0], ligne[1]


def test_bloc_de_decision_ne_plante_pas_sur_famille_reelle_sans_aucun_montant():
    # Famille réelle (acheteur/CPV, aucun montant publié sur aucun marché) :
    # reproduisait le KeyError ci-dessus avant correction, indépendamment
    # de tout élargissement par l'agent d'expansion (contrairement au cas
    # déjà couvert dans test_bloc_de_decision.py, qui peut être élargi et
    # retrouver un montant selon l'état de la base).
    siret, cpv = _famille_reelle_sans_aucun_montant()
    lignes = construire_bloc_de_decision(siret, cpv, "TEST")
    assert len(lignes) <= 10
    ligne_prix = next(l for l in lignes if l.startswith("Fourchette de prix"))
    assert "non disponible" in ligne_prix


def test_duree_restante_mois_absente_degrade_sa_propre_couverture():
    # Bug trouvé en revue (02/09/2026) : le fait duree_restante_mois
    # gardait la couverture pleine du sortant (`score`) même quand sa
    # valeur est None (cas de tout marché TED, qui ne publie jamais ce
    # champ) — gonflant couverture_globale sans qu'aucune section
    # affichée ne le laisse deviner, contrairement à couverture_expiration
    # qui dégrade déjà correctement dans le même cas.
    fiche = construire_fiche_de_faits("22910228000018", "72000000")
    valeurs = {f["cle"]: f for f in fiche["faits"]}
    fait_duree = valeurs["duree_restante_mois"]
    if fait_duree["valeur"] is None:
        assert fait_duree["couverture"] == 0.0


def test_acheteurs_comparables_elargissent_reellement_concurrents_et_prix():
    # Régression (bug trouvé par revue de code indépendante le 03/09/2026) :
    # l'agent d'expansion (scripts/agent_expansion_couverture.py) calculait
    # une liste d'acheteurs comparables mais elle n'était jamais utilisée --
    # concurrents_observes/fourchette_prix restaient strictement ceux du
    # seul acheteur d'origine, contrairement à ce que le docstring du module
    # et la documentation affirmaient.
    #
    # Cas réel remplacé le 16/09/2026 : le passage à l'import complet (tous
    # secteurs, France/3 ans, cf. README "Pipeline de données") a changé en
    # profondeur le volume et le contenu de silver/gold -- l'ancien cas
    # (05781313100026 / 72413000, "22 marchés en propre") avait entre-temps
    # acquis assez d'historique propre (3 marchés dès le préfixe CPV à 4
    # chiffres) pour ne plus déclencher l'élargissement CPV parent jusqu'au
    # code à 2 chiffres, et ne fusionnait donc plus que ~4 concurrents
    # comparables au lieu de "des dizaines" -- pas une régression du
    # mécanisme lui-même (vérifié manuellement : la fusion reste correcte,
    # simplement sur un pool plus étroit), seulement une donnée réelle
    # devenue moins démonstrative avec le temps. Nouveau cas vérifié
    # directement contre la base reconstruite du 16/09/2026 : un seul
    # marché propre sur toute la famille CPV 722xxxxx (donc élargissement
    # jusqu'au code à 2 chiffres, 72xxxxxx), acheteur de NAF 37.00Z
    # (assainissement) ayant 7 comparables nationaux au même NAF portant à
    # eux seuls 24 concurrents distincts sur le périmètre CPV72.
    fiche = construire_fiche_de_faits("81172841900029", "72250000")
    valeurs = {f["cle"]: f for f in fiche["faits"]}

    fait_concurrents = valeurs["concurrents_observes"]
    # Plafonné à MAX_CONCURRENTS_AFFICHES + 1 ligne de décompte (sujet,
    # section 2 : bloc de décision lisible en 30 secondes) -- jamais un mur
    # de dizaines de noms, jamais non plus une troncature silencieuse.
    assert len(fait_concurrents["valeur"]) == MAX_CONCURRENTS_AFFICHES + 1
    assert fait_concurrents["valeur"][-1].startswith("... et ")

    # Couverture dégradée (moitié de la couverture normale) car les
    # statistiques proviennent en partie d'acheteurs comparables, pas
    # seulement de l'acheteur exact demandé -- jamais présentée avec la
    # même certitude qu'une requête directe.
    assert 0.0 < fait_concurrents["couverture"] < 0.33
    assert 0.0 < valeurs["fourchette_prix_min"]["couverture"] < 0.33

    # Le sortant lui-même reste celui de l'acheteur d'origine uniquement --
    # jamais influencé par les acheteurs comparables (docstring de
    # agent_expansion_couverture.py : "jamais le sortant").
    assert valeurs["titulaire_actuel"]["valeur"] == "LABSOFT"


def test_fourchette_de_prix_compte_les_marches_distincts_et_resiste_aux_montants_aberrants():
    # Régression du 04/11/2026 (cas réel Cour des comptes, CPV 72500000
    # élargi aux acheteurs comparables) : "1 € — 200 000 000 € (n=12)" --
    # min/max brut écrasé par deux montants aberrants, et n = marchés du seul
    # acheteur d'origine alors que la fourchette portait sur des centaines
    # de lignes d'attribution (un accord-cadre multi-titulaires comptait
    # plusieurs fois).
    from scripts.fiche_de_faits import SEUIL_FOURCHETTE_CENTRALE

    fiche = construire_fiche_de_faits("11000028800016", "72500000")
    valeurs = {f["cle"]: f for f in fiche["faits"]}
    n = valeurs["fourchette_prix_nb_marches"]["valeur"]
    prix_min = valeurs["fourchette_prix_min"]["valeur"]
    prix_max = valeurs["fourchette_prix_max"]["valeur"]

    assert n >= SEUIL_FOURCHETTE_CENTRALE
    assert valeurs["fourchette_prix_methode"]["valeur"] == "moitié centrale des montants"
    assert 1 < prix_min <= prix_max < 200_000_000

    # Cas direct (sans élargissement) : n = marchés distincts de la famille.
    fiche = construire_fiche_de_faits("11000028800016", "72220000")
    valeurs = {f["cle"]: f for f in fiche["faits"]}
    assert valeurs["fourchette_prix_nb_marches"]["valeur"] <= len(fiche["marches_support"])


def test_fourchette_de_prix_n_affiche_jamais_un_montant_sous_un_euro():
    # Correctif du 28/11/2026 : montants négatifs (avenant en moins-value),
    # nuls ou fictifs (0,1 €) entraient dans la fourchette — un vrai briefing
    # affichait « -6 027 € — 88 575 € ». Familles réelles découvertes à chaque
    # exécution : celles qui contiennent au moins un montant sous 1 €, dont le
    # cas d'origine (Grand Chalon, montant négatif) tant qu'il est en base.
    from sqlalchemy import text
    from db.connection import get_engine
    from scripts.fiche_de_faits import MONTANT_MIN_PRIX
    with get_engine().connect() as connexion:
        familles = connexion.execute(text("""
            (SELECT siret_acheteur, code_cpv FROM marches WHERE montant < 0
             ORDER BY montant LIMIT 3)
            UNION
            (SELECT siret_acheteur, code_cpv FROM marches
             GROUP BY 1, 2 HAVING COUNT(*) >= 2 AND MIN(montant) < 1 AND MAX(montant) >= 1
             ORDER BY COUNT(*) DESC, 1, 2 LIMIT 3)
        """)).fetchall()
    assert familles, "aucune famille réelle avec un montant sous 1 € en base"
    for siret, cpv in familles:
        fiche = construire_fiche_de_faits(siret, cpv)
        valeurs = {f["cle"]: f["valeur"] for f in fiche["faits"]}
        prix_min = valeurs.get("fourchette_prix_min")
        if prix_min is not None:
            assert prix_min >= MONTANT_MIN_PRIX, (siret, cpv, prix_min)
