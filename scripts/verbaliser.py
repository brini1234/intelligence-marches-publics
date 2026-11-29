def verbaliser(fiche: dict) -> str:
    """
    Transforme une fiche de faits en texte, selon un gabarit strict.
    Ne fait AUCUNE supposition : si un fait est absent, le dit explicitement.
    """
    if not fiche["faits"]:
        # rstrip : une raison qui finit déjà par un point (ex. message de
        # centrale d'achat) ne doit pas produire ".." en fin de phrase.
        raison = (fiche.get("raison") or "aucune information disponible").rstrip(". ")
        return f"Données insuffisantes : {raison}."

    valeurs = {f["cle"]: f["valeur"] for f in fiche["faits"]}
    couverture = fiche["couverture_globale"]

    concurrents = valeurs["concurrents_observes"]
    if isinstance(concurrents, list):
        # Liste vide (concurrent principal trouvé, aucun autre concurrent) :
        # une clause dédiée, jamais "Concurrents observés : . " (phrase
        # cassée, ", ".join([]) produisant une chaîne vide).
        concurrents_clause = (
            "Concurrents observés : " + ", ".join(concurrents) + "."
            if concurrents
            else "Aucun concurrent observé dans les données disponibles."
        )
    else:
        concurrents_clause = f"Concurrents observés : {concurrents}."

    # Formulation conforme au sujet (section 2) : jamais "Prix du marché : X EUR"
    # (faux, ponctuel), toujours une fourchette avec taille d'échantillon et la
    # mention "indicatif" — un prix constaté sur d'autres marchés n'est jamais
    # une prédiction du prix futur. Aucun montant publié sur la famille (ex.
    # marchés TED) -> dit explicitement, jamais un chiffre fabriqué.
    n = valeurs["nombre_marches_historique"]
    # Taille d'échantillon de la fourchette : marchés distincts à montant
    # publié (fait dédié de la fiche), pas le nombre de marchés de l'acheteur.
    n_prix = valeurs.get("fourchette_prix_nb_marches", n)
    methode = valeurs.get("fourchette_prix_methode")
    prix_min, prix_max = valeurs["fourchette_prix_min"], valeurs["fourchette_prix_max"]
    if prix_min is None or prix_max is None:
        fourchette_txt = f"non disponible (n={n_prix}, aucun montant exploitable publié sur cette famille)"
    else:
        methode_txt = f", {methode}" if methode else ""
        fourchette_txt = f"{prix_min:.0f} € à {prix_max:.0f} € (n={n_prix}{methode_txt}, indicatif)"

    texte = (
        f"Titulaire actuel probable : {valeurs['titulaire_actuel']} "
        f"(dernier marché notifié le {valeurs['date_dernier_marche']}, "
        f"échéance estimée : {valeurs['date_expiration_estimee']}). "
        f"{concurrents_clause} "
        f"Fourchette de prix constatée : {fourchette_txt}. "
        f"Pondération de l'acheteur : {valeurs['ponderation_acheteur']}. "
        f"Basé sur {n} marché(s) similaire(s) "
        f"(couverture globale : {couverture:.0%})."
    )
    return texte


if __name__ == "__main__":
    import sys
    sys.path.append(".")
    from scripts.fiche_de_faits import construire_fiche_de_faits

    fiche = construire_fiche_de_faits("11000028800016", "72220000")
    print(verbaliser(fiche))