# Note d'exploration et schéma cible

Livrable correspondant à la semaine 1 du sujet (section 6 : « Explorer TED, DECP et BOAMP à la main. Définir le schéma unifié. Trancher France seule ou France et UE »).

Note rédigée le 02/12/2026, a posteriori, à partir des constats que j'avais notés en tête de chaque connecteur (`connectors/*.py`) et dans le journal de vérification (rapport, annexe C). Les constats faits pendant le stage indiquent leur semaine (S1 à S8) ; ceux faits après le stage indiquent leur date.

## 1. Ce que j'ai cherché dans chaque source

Pour chaque source, trois questions : publie-t-elle un **identifiant officiel** (SIRET/SIREN) qui permet une jointure exacte, ou seulement un nom ? Peut-on **filtrer** par pays, date et code CPV côté serveur ? Quels **pièges** de qualité faut-il traiter avant d'affirmer quoi que ce soit ?

## 2. Constats par source

### DECP (data.gouv.fr) — volume et granularité

- **Accès** : fichier Parquet consolidé, publié chaque jour derrière une URL stable qui redirige vers le fichier du jour (une URL datée finit en 404). Je le filtre en SQL avec DuckDB, sans le charger en mémoire (constaté en S3).
- **Identifiants** : le SIRET de l'acheteur et celui du titulaire sont publiés. C'est l'atout décisif cité par le sujet : un rapprochement devient une jointure exacte. Mais ils sont parfois mal saisis (espaces, SIREN seul, plusieurs SIRET dans un même champ, TVA intracommunautaire), d'où le niveau 2 de résolution d'identité.
- **Pièges** : un même marché revient en plusieurs lignes (modifications successives), d'où un bronze versionné et une déduplication en silver ; les montants sont souvent le plafond d'un accord-cadre, d'où une fourchette toujours « indicative », calculée depuis le 04/11/2026 sur la moitié centrale des montants ; les codes CPV sont saisis approximativement, d'où le filtrage CPV appliqué seulement en fin de chaîne (gold) et la similarité par embeddings.
- **Volume** : environ 1,2 million de lignes par chargement pour la France, tous secteurs, sur 3 ans.

### TED (API Search v3) — colonne vertébrale des attributions au-dessus des seuils

- **Accès** : API publique sans clé, `POST /v3/notices/search`, pagination par jeton (constaté en S3). Les avis d'attribution se filtrent par `form-type = result`.
- **Identifiants** : pour les entités françaises, `buyer-identifier` et `winner-identifier` renvoient un SIRET à 14 chiffres. Ils manquent sur une partie des avis : jamais d'identifiant inventé dans ce cas.
- **Pièges vérifiés** : le filtre pays de l'API laisse passer des institutions européennes (Commission, Parlement), que je réécarte après réception ; un code CPV hors périmètre peut apparaître malgré le filtre de requête ; `scope = "ACTIVE"` ne renvoie que les avis encore actifs (4 mois au lieu de 3 ans), il faut `scope = "ALL"` (constaté en S7).
- **Double format** : eForms est obligatoire depuis le 25/10/2023, et l'API renvoie les mêmes champs (acheteur, titulaire, CPV, montant, date) pour les deux formats. Mesuré en base le 29/11/2026 : sur la fenêtre chargée (premier avis du 08/09/2023), 4 % des avis sont antérieurs à cette date et peuvent être à l'ancien format. Vérifié le 27/11/2026 : les critères d'attribution (pondération prix/qualité, BT-539 et BT-541) ne sont publiés que dans les avis eForms.

### BOAMP (open data DILA) — recoupement et détection

- **Accès** : API opendatasoft v2.1. Les dates se filtrent côté serveur, mais la pagination est plafonnée à 10 000 lignes ; l'export JSON complet n'a pas ce plafond (constaté en S7).
- **Identifiants** : aucun SIRET, ni pour l'acheteur ni pour le titulaire, seulement des noms et adresses. Aucune jointure exacte n'est possible.
- **Conséquence** : BOAMP sert uniquement au recoupement (repérer des avis absents de la base), jamais d'ingestion en gold ni de source d'identité, conformément à sa fiabilité « Moyenne » dans le sujet. Le CPV n'est pas filtrable côté serveur : filtrage après récupération.

### SIRENE (INSEE) — ancre d'identité

- **Accès** : API Sirene v3.11 (clé gratuite, environ 30 requêtes par minute) et stock national en fichiers (29,8 millions d'unités légales, 43,7 millions d'établissements), chargé en totalité parce qu'un titulaire de marché informatique peut avoir n'importe quel code NAF.
- **Ce qu'elle permet** : passer d'un SIREN au SIRET du siège, retrouver une entreprise par son nom (rapprochement flou `pg_trgm`), et retrouver un ancien nom grâce à l'historique des dénominations (France Télécom → Orange, même SIREN).
- **Pièges** : homonymes stricts (plus de 100 entreprises « SMILE ») ; les entrepreneurs individuels n'ont pas de dénomination, seulement des champs nom et prénom.

## 3. Décision : France seule

Le sujet laissait le choix entre « France seule » et « France et UE ». J'ai retenu **la France seule** :

- la résolution d'identité, présentée par le sujet comme le principal risque qualité, repose sur SIRENE, qui ne couvre que les entreprises françaises ; aucun équivalent gratuit et complet n'existe pour l'ensemble des pays de l'UE ;
- DECP, la seule source qui couvre les marchés sous les seuils européens avec un SIRET, est française ;
- le sujet recommande de réduire le périmètre plutôt que de décaler le planning (section 6), et propose lui-même « services informatiques, France ».

En pratique : TED est interrogé avec `buyer-country = FRA`. Les titulaires étrangers de marchés français restent pris en compte et signalés (piège « concurrent hors France »). L'extension à l'UE est la première piste d'extension du rapport (section 8).

## 4. Schéma cible

Architecture en trois couches, dans PostgreSQL (`db/schema.sql`, migrations `db/migration_00*.sql`) :

| Couche | Tables | Rôle |
|---|---|---|
| **Bronze** | `bronze_decp_marches`, `bronze_ted_notices`, et `bronze_ted_criteres` depuis le 27/11/2026 | Copie brute des sources, en ajout seul : chaque chargement est conservé (versionnement). |
| **Silver** | `silver_marches`, `silver_attributions` | Schéma unifié DECP/TED, une ligne par marché et une par couple marché/titulaire, identités résolues, doublons inter-sources signalés. Tous secteurs, sans filtre CPV. |
| **Gold** | `acheteurs`, `marches`, `attributions`, `entreprises`, `etablissements`, et `criteres_attribution` depuis le 27/11/2026 (pondération de l'acheteur) | Tables métier du produit, limitées aux services informatiques (CPV 72). |
| **Référentiel** | `sirene_stock_unite_legale`, `sirene_stock_etablissement` | Stock SIRENE national, index trigram pour le rapprochement flou. |

Champs pivots du schéma unifié :

- **marché** : identifiant unique (`uid`), source (DECP ou TED), acheteur (SIRET), objet, code CPV, montant, date de notification, durée en mois, et l'embedding de l'objet (pgvector) pour retrouver des marchés similaires ;
- **attribution** : marché, titulaire (SIRET et SIREN), méthode de résolution d'identité et score de confiance, pour que le doute reste visible jusqu'au briefing ;
- **entreprise / établissement** : SIREN, SIRET, dénomination, code NAF, état administratif, enrichis depuis SIRENE.

Les relations (groupements, chaînes de renouvellement d'un acheteur) se calculent par requêtes récursives sur ces tables, sans base de graphe séparée, comme le recommande le sujet (section 4). Les filiales ne sont pas modélisées : aucune source chargée ne publie les liens entre sociétés (limite assumée, rapport section 7).
