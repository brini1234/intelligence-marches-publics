"""
Démonstration de la porte de vérification anti-hallucination (sujet,
section 4 : "tout nombre, tout nom d'entreprise et toute date du texte
figurent bien dans la fiche de faits ; sinon, le texte est rejeté").

Construit la fiche de faits réelle d'un acheteur/CPV, puis soumet à la porte :
    1. le texte produit par le gabarit déterministe (verbaliser.py) -> accepté ;
    2. le même texte où un "LLM" aurait glissé un concurrent, un montant et
       une date absents de la fiche -> rejeté, avec la liste de ce qui a été
       inventé.

Usage :
    python scripts/demo_porte_verification.py
    python scripts/demo_porte_verification.py --acheteur 11000028800016 --cpv 72220000
"""
import argparse
import sys

sys.path.append(".")

from scripts.fiche_de_faits import construire_fiche_de_faits
from scripts.verbaliser import verbaliser
from scripts.verification_mecanique import verifier_texte

AJOUT_INVENTE = (
    " Sopra Steria a remporté un marché de 999 999 € le 2025-03-14."
)


def _afficher(titre: str, texte: str, resultat: dict) -> None:
    print(f"--- {titre} ---")
    print(texte)
    if resultat["valide"]:
        print("=> ACCEPTÉ : chaque nombre, nom et date figure dans la fiche de faits.\n")
    else:
        print("=> REJETÉ par la porte de vérification :")
        for cle, libelle in (
            ("nombres_non_justifies", "nombres absents de la fiche"),
            ("noms_non_justifies", "noms absents de la fiche"),
            ("dates_non_justifiees", "dates absentes de la fiche"),
        ):
            if resultat[cle]:
                print(f"   {libelle} : {resultat[cle]}")
        print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Démonstration de la porte anti-hallucination.")
    parser.add_argument("--acheteur", default="11000028800016", help="SIRET de l'acheteur")
    parser.add_argument("--cpv", default="72220000", help="code CPV exact")
    args = parser.parse_args()

    fiche = construire_fiche_de_faits(args.acheteur, args.cpv)
    texte_fidele = verbaliser(fiche)
    _afficher("Texte fidèle à la fiche", texte_fidele, verifier_texte(texte_fidele, fiche))

    texte_invente = texte_fidele + AJOUT_INVENTE
    _afficher("Même texte + une phrase inventée", texte_invente, verifier_texte(texte_invente, fiche))


if __name__ == "__main__":
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    main()
