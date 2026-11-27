"""
Pondération de l'acheteur depuis les critères d'attribution TED eForms
(ajout du 27/11/2026, cf. db/migration_006_criteres_attribution.sql).
"""
import sys

sys.path.append(".")

from sqlalchemy import text

from connectors.ted import _extraire_criteres
from db.connection import get_engine
from scripts.fiche_de_faits import _fait_ponderation, _ponderation_acheteur, construire_fiche_de_faits
from scripts.verbaliser import verbaliser
from scripts.verification_mecanique import verifier_texte


def test_extraire_criteres_listes_alignees():
    # Forme réelle de l'avis TED 999-2026 (vérifiée en direct le 27/11/2026).
    criteres = _extraire_criteres({
        "award-criterion-type-lot": ["quality", "price", "quality"],
        "award-criterion-number-lot": ["50", "30", "20"],
        "award-criterion-number-weight-lot": ["per-exa", "per-exa", "per-exa"],
    })
    assert [c["type_critere"] for c in criteres] == ["quality", "price", "quality"]
    assert [c["poids"] for c in criteres] == ["50", "30", "20"]
    assert [c["rang"] for c in criteres] == [0, 1, 2]


def test_extraire_criteres_ne_rapparie_jamais_des_listes_de_longueurs_differentes():
    # Cas réel (avis 1083-2026) : types publiés, poids seulement dans le
    # libellé libre. Apparier au hasard fabriquerait une pondération.
    criteres = _extraire_criteres({
        "award-criterion-type-lot": ["quality", "price", "quality", "quality"],
        "award-criterion-number-lot": ["50", "40"],
    })
    assert len(criteres) == 4
    assert all(c["poids"] is None and c["nature_poids"] is None for c in criteres)


def test_extraire_criteres_avis_sans_critere():
    assert _extraire_criteres({"publication-number": "634-2026"}) == []


def test_regles_d_exclusion_sur_avis_fictifs():
    # Avis fictifs insérés dans une transaction annulée : seuls les avis
    # entièrement pondérés, dans une seule nature exploitable, comptent.
    siret = "99999999999999"
    avis = {
        "TED-TEST-A": [("quality", 70, "per-exa"), ("price", 30, "per-exa")],    # retenu : 30 %
        "TED-TEST-B": [("quality", 40, "poi-exa"), ("cost", 60, "poi-exa")],     # retenu : 60 %
        "TED-TEST-C": [("quality", 60, "per-exa"), ("price", 40, "poi-exa")],    # natures mêlées : écarté
        "TED-TEST-D": [("quality", 80, "per-exa"), ("price", None, "per-exa")],  # poids manquant : écarté
        "TED-TEST-E": [("quality", 1, "ord-imp"), ("price", 2, "ord-imp")],      # ordre d'importance : écarté
    }
    engine = get_engine()
    with engine.connect() as connexion:
        transaction = connexion.begin()
        try:
            connexion.execute(text("INSERT INTO acheteurs (siret, nom) VALUES (:s, 'ACHETEUR TEST')"), {"s": siret})
            for uid, criteres in avis.items():
                connexion.execute(text(
                    "INSERT INTO marches (uid, siret_acheteur, source) VALUES (:u, :s, 'TED')"
                ), {"u": uid, "s": siret})
                for rang, (type_critere, poids, nature) in enumerate(criteres):
                    connexion.execute(text(
                        "INSERT INTO criteres_attribution (uid_marche, rang, type_critere, poids, nature_poids) "
                        "VALUES (:u, :r, :t, :p, :n)"
                    ), {"u": uid, "r": rang, "t": type_critere, "p": poids, "n": nature})

            resultat = _ponderation_acheteur(siret, connexion)
            fait = _fait_ponderation(siret, connexion)
        finally:
            transaction.rollback()

    assert resultat["uids"] == ["TED-TEST-A", "TED-TEST-B"]
    assert (resultat["min"], resultat["max"], resultat["mediane"]) == (30, 60, 45)
    assert fait["valeur"].startswith("prix/coût 45 % — qualité 55 %")
    assert fait["couverture"] == 0.4  # 2 avis / SEUIL_AVIS_PONDERATION (5)


def test_acheteur_sans_avis_pondere():
    with get_engine().connect() as connexion:
        assert _ponderation_acheteur("00000000000000", connexion) is None
        fait = _fait_ponderation("00000000000000", connexion)
    assert fait["valeur"] == "non disponible"
    assert fait["couverture"] == 0.0


def _acheteur_reel_avec_ponderation() -> tuple[str, str]:
    # Découverte dynamique (les données évoluent) : l'acheteur ayant le plus
    # d'avis pondérés, et son CPV le plus fréquent.
    with get_engine().connect() as connexion:
        siret = connexion.execute(text("""
            SELECT m.siret_acheteur FROM criteres_attribution c
            JOIN marches m ON m.uid = c.uid_marche
            WHERE c.nature_poids = 'per-exa' AND c.poids IS NOT NULL
            GROUP BY 1 ORDER BY COUNT(DISTINCT c.uid_marche) DESC, 1 LIMIT 1
        """)).scalar()
        assert siret is not None, "aucun critère d'attribution en base (scripts/charger_criteres_ted.py)"
        cpv = connexion.execute(text("""
            SELECT code_cpv FROM marches WHERE siret_acheteur = :s
            GROUP BY 1 ORDER BY COUNT(*) DESC, 1 LIMIT 1
        """), {"s": siret}).scalar()
    return siret, cpv


def test_ponderation_reelle_tracee_et_acceptee_par_la_porte():
    siret, cpv = _acheteur_reel_avec_ponderation()
    fiche = construire_fiche_de_faits(siret, cpv)
    fait = next(f for f in fiche["faits"] if f["cle"] == "ponderation_acheteur")
    assert fait["valeur"].startswith("prix/coût ")
    assert "TED-" in fait["provenance"]
    assert 0.0 < fait["couverture"] <= 1.0
    # Chaque nombre de la ligne est contrôlé par la porte anti-hallucination.
    texte = verbaliser(fiche)
    assert verifier_texte(texte, fiche, [siret, cpv])["valide"]
    # Un poids inventé est rejeté.
    texte_falsifie = texte.replace(fait["valeur"], "prix/coût 13 % — qualité 87 % (1 avis TED, indicatif)")
    assert not verifier_texte(texte_falsifie, fiche, [siret, cpv])["valide"]
