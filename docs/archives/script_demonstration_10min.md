# Script de démonstration — 10 minutes (sujet, section 7)

*« Démonstration de 10 minutes : acheteur et objet de marché vers un bloc de décision sourcé »* (sujet, section 7).

Déroulé minuté pour la soutenance. **Toutes les commandes et sorties ci-dessous ont été rejouées le 04/11/2026** sur le PC Windows, contre la base reconstruite ce jour-là (rapport de stage, section 23) — ce sont des sorties réelles, pas des exemples reconstruits. Le guide `docs/archives/guide_demonstration.md` reste la référence technique (Q&A, commandes complémentaires) ; ce document-ci est le script à suivre minute par minute.

**Slides** : `docs/slides/soutenance.html` (aperçu autonome, notes du présentateur sous chaque slide ; sources éditables dans `docs/slides/source/`). La version de référence, exportable en PowerPoint/PDF, est l'artefact Slides sur claude.ai.

**Fil conducteur** : un commercial arrive avec *un acheteur et un objet de marché* ; en moins d'une seconde il obtient un bloc de décision de 8 lignes, sourcé, qui dit aussi ce qu'il ne sait pas.

---

## La veille ou le matin même (5 min, hors chrono)

Dans PowerShell, à la racine du dépôt :

```powershell
cd "C:\Users\USER\Desktop\intelligence-marches-publics\intelligence-marches-publics"
powershell -ExecutionPolicy Bypass -File scripts\windows\demarrer_postgres.ps1
# attendu : "PostgreSQL accepte déjà les connexions sur localhost:5432." (ou démarrage)
$env:PYTHONIOENCODING = "utf-8"
venv\Scripts\python.exe -m pytest tests/ -q
# attendu : 106 passed, 4 skipped (2 skip = défi anti-bot DuckDuckGo, 2 skip = pas de clé Anthropic)
venv\Scripts\python.exe scripts\harnais_evaluation.py
# attendu : Résultat : 11/11
```

**Indispensable après tout redémarrage du PC** : PostgreSQL est une installation portable, pas un service Windows — sans la deuxième ligne, toutes les commandes de la démo échouent à la connexion.

**Préparer l'écran** : un terminal PowerShell en grande police (≥ 16 pt), ouvert à la racine du dépôt, `$env:PYTHONIOENCODING = "utf-8"` déjà tapé (sinon accents illisibles). Préparer aussi `sortie\rapport.md` ouvert dans un éditeur (généré par la commande de la démo n°1, à lancer une fois la veille).

**Raccourci de frappe** (à taper une fois avant la démo) :

```powershell
function py { & ".\venv\Scripts\python.exe" @args }
```

Les commandes ci-dessous l'utilisent (`py scripts\...`). Sans lui, remplacer `py` par `venv\Scripts\python.exe`.

---

## 0:00 – 0:45 — Le problème (45 s, sans terminal)

**À dire** : *« Avant d'investir 5 à 15 jours-homme dans une réponse à un appel d'offres, un commercial doit décider GO ou No-Go. Il a besoin de savoir qui détient le marché aujourd'hui, contre qui il joue, à quel prix les marchés similaires ont été attribués, et comment l'acheteur pondère ses critères. Aujourd'hui, ça se cherche à la main dans des archives publiques. Particularité du domaine : la concurrence est publiée par la loi — donc ici rien n'est inventé, tout sort d'une jointure sur des identifiants d'entreprise officiels (SIRET, SIREN). »*

## 0:45 – 2:00 — Architecture en 3 principes (75 s, sans terminal)

**À dire** : *« Trois principes, tirés du sujet. Un : les faits sont calculés, jamais générés — tous les chiffres viennent de requêtes SQL sur PostgreSQL. Deux : cœur déterministe, périphérie agentique — trois agents seulement, là où la recherche est vraiment ouverte : élargir quand les données sont pauvres, enquêter sur une identité ambiguë, enrichir par le web. Trois : la couverture est un citoyen de première classe — chaque ligne affiche son taux de complétude. »*

*« Côté données : DECP et TED chargés en entier, sans sélection manuelle — plus de 2 millions de marchés DECP et 108 000 avis TED, tous secteurs, sur trois ans. Nettoyés en couche silver — 1,2 million de marchés dédupliqués, identités résolues contre les 73 millions de lignes du référentiel SIRENE. Le périmètre du produit — services informatiques, CPV 72 — n'est appliqué qu'à la fin, en gold : 33 195 marchés. »*

## 2:00 – 4:30 — Démo n°1 : le cas central (2 min 30)

**À dire en lançant** : *« Un acheteur réel, un objet réel : la Cour des comptes, conseil en systèmes informatiques. »*

```powershell
py scripts\briefing.py --acheteur "cour des comptes" --cpv 72220000 --json sortie\fiche.json --rapport sortie\rapport.md
```

Sortie (moins d'une seconde) :

```
============================================================
1. Acheteur : COUR DES COMPTES | Objet CPV : 72220000
2. Sortant probable : GRANT THORNTON, confiance élevée (couverture: 100%)
3. Échéance estimée : 2026-12-21 (dernier marché: 2026-07-21) (couverture: 100%)
4. Concurrents observés : CTF CONSEIL (3/11 attribution(s)), ERNST ET YOUNG ADVISORY (EY CONSULTING-EY PARTHENON-EY FABERNOVEL) (2/11 attribution(s)), RSM FRANCE (1/11 attribution(s)), ALTERMES (1/11 attribution(s)), PRICEWATERHOUSECOOPERS ADVISORY (1/11 attribution(s)) (couverture: 100%)
5. Fourchette de prix : 52 175 € — 66 300 € (n=11, moitié centrale des montants, indicatif) (couverture: 100%)
6. Pondération de l'acheteur : non disponible (couverture: 0%)
7. Historique : 11 marché(s) similaire(s) observé(s) — marché du sortant : 110000288000161000197376_72220000 (sur 11 marché(s) en source)
8. COUVERTURE GLOBALE : 89%
============================================================
Fiche de faits : sortie/fiche.json
Rapport détaillé : sortie/rapport.md
```

**Lire le bloc comme le commercial (45 s)** : *« Le sortant probable est Grant Thornton, avec une confiance élevée ; son échéance est estimée fin décembre — une remise en concurrence approche. Les concurrents observés : CTF Conseil, EY, RSM. Les marchés similaires se sont attribués autour de 52 à 66 k€. »*

**Points à commenter (45 s)** — le vocabulaire imposé par le sujet (section 2) :
- ligne 2 : *« sortant probable »* avec une confiance, jamais *« le sortant est »* ;
- ligne 4 : *« 3 attributions sur 11 »*, jamais une part de marché en % ;
- ligne 5 : une fourchette, avec `n` et « indicatif », jamais un « prix du marché ». C'est la moitié centrale des montants : les DECP publient souvent le plafond d'un accord-cadre plutôt que la dépense réelle, un seul montant aberrant suffirait à fausser un min/max ;
- ligne 6 : « non disponible », pas masqué — la pondération n'est publiée que par les avis européens TED eForms, et la Cour des comptes n'en a aucun sur ce périmètre. Pour un acheteur qui en publie, la ligne la chiffre (ex. Région Île-de-France : « prix/coût 50 % — qualité 50 % (médiane sur 10 avis TED) ») ;
- ligne 8 : 89 %, pas 100 % — tiré vers le bas par la ligne 6, jamais caché.

**Montrer `sortie\rapport.md` dans l'éditeur (30 s)** : *« Le rapport détaillé, en complément : chaque fait avec sa provenance et sa couverture, la liste des marchés sources — on peut remonter chaque chiffre jusqu'à l'avis officiel. »*

## 4:30 – 5:45 — Démo n°2 : entrée en texte libre, CPV mal saisi (1 min 15)

**À dire en lançant (la commande met ~10 s, 8 s hors ligne : chargement du modèle d'embeddings — parler pendant)** : *« Le commercial ne connaît pas toujours le code CPV, et le sujet rappelle que les CPV sont mal saisis à la source. Ici je donne juste l'objet en français. C'est le seul endroit où le projet utilise des vecteurs : rapprocher des objets de marché similaires. »*

```powershell
py scripts\briefing.py --acheteur "cour des comptes" --objet "audit de la sécurité des systèmes d'information"
```

Sortie :

```
CPV déduit de l'objet par similarité : 72500000 (5/20 marchés voisins, similarité max 0.92) — indicatif
============================================================
1. Acheteur : COUR DES COMPTES | Objet CPV : 72500000
2. Sortant probable : GRANT THORNTON, confiance faible (couverture: 33%)
3. Échéance estimée : 2026-12-21 (dernier marché: 2026-07-21) (couverture: 33%)
4. Concurrents observés : CGI FRANCE (15/293 attribution(s)), ACTIMAGE CONSULTING SAS (8/293 attribution(s)), ATOS FRANCE (8/293 attribution(s)), [...] ... et 159 autre(s) concurrent(s) observé(s) (couverture: 17%)
5. Fourchette de prix : 280 000 € — 3 750 000 € (n=309, moitié centrale des montants, indicatif) (couverture: 17%)
6. Pondération de l'acheteur : non disponible (couverture: 0%)
7. Historique : 12 marché(s) similaire(s) observé(s) — [...]
8. COUVERTURE GLOBALE : 33%
============================================================
```

**À dire** : *« Le CPV est déduit par vote sur les marchés les plus proches, affiché comme indicatif. Sur ce code, la Cour des comptes a peu d'historique : l'agent d'expansion a élargi tout seul — CPV parent, puis acheteurs comparables. Et le système le dit : confiance faible, couverture tombée à 33 % et à 17 % sur les concurrents. Il élargit pour donner du contexte, mais il ne prétend jamais savoir. »*

## 5:45 – 7:00 — Démo n°3 : deux pièges du sujet (1 min 15)

**À dire** : *« Le sujet impose des pièges de comportement. Premier : une centrale d'achat. »*

```powershell
py scripts\briefing.py --acheteur 77605646700587 --cpv 72000000
```

```
1. Acheteur : UNION DES GROUPEMENTS D'ACHATS PUBLICS (UGAP) | Objet CPV : 72000000
2. DONNÉES INSUFFISANTES : Marché notifié par une centrale d'achat (UNION DES GROUPEMENTS D'ACHATS PUBLICS (UGAP), détectée via le nom 'UGAP'). L'organisme bénéficiaire réel n'est pas identifiable dans les données disponibles : DECP/TED rattachent le marché au SIRET de la centrale, jamais à l'établissement final.
3. COUVERTURE GLOBALE : 0%
```

*« L'UGAP a des milliers de marchés sous son propre SIRET : un système naïf afficherait un faux sortant avec assurance. Ici la limite est détectée et déclarée avant tout calcul. »*

**Second : un acheteur sans historique.**

```powershell
py scripts\briefing.py --acheteur 00000000000000 --cpv 72220000
```

```
2. DONNÉES INSUFFISANTES : Aucun marché trouvé pour cet acheteur, sur aucun CPV — acheteur sans historique.
3. COUVERTURE GLOBALE : 0%
```

*« Pas de données, pas de réponse inventée. »* (Les trois autres pièges — CPV mal saisi, déjà vu en démo n°2, changement de raison sociale, concurrent hors France — sont couverts par le harnais, cf. 8:00.)

## 7:00 – 8:00 — Démo n°4 : la porte anti-hallucination (1 min)

**À dire** : *« Dernier point, le plus important : un modèle de langage inventera des noms d'entreprises plausibles s'il n'a pas de données. La réponse du projet n'est pas une consigne dans un prompt, c'est une porte mécanique : tout nombre, tout nom et toute date du texte doit figurer dans la fiche de faits. Je simule un LLM qui glisse une phrase inventée. »*

```powershell
py scripts\demo_porte_verification.py
```

Sortie (texte de synthèse abrégé ici) :

```
--- Texte fidèle à la fiche ---
Titulaire actuel probable : GRANT THORNTON (dernier marché notifié le 2026-07-21, [...]) [...]
=> ACCEPTÉ : chaque nombre, nom et date figure dans la fiche de faits.

--- Même texte + une phrase inventée ---
[...] Sopra Steria a remporté un marché de 999 999 € le 2025-03-14.
=> REJETÉ par la porte de vérification :
   nombres absents de la fiche : ['999999', '2025', '03', '14']
   noms absents de la fiche : ['Sopra', 'Steria']
   dates absentes de la fiche : ['2025-03-14']
```

*« Le texte est rejeté et régénéré — avec, au pire, un repli sur le gabarit déterministe. Publier un chiffre inventé devient structurellement impossible, pas seulement improbable. »*

## 8:00 – 9:15 — Les chiffres mesurés (1 min 15)

```powershell
py scripts\harnais_evaluation.py
```

(~2 s, termine par `Résultat : 11/11 vérifications automatisées réussies` — les 5 pièges du sujet + 6 contrôles structurels.)

**À dire** — les 6 métriques du sujet (section 8), mesurées le 29/11/2026 :
- Taux d'affirmations sourcées : **100 %**, par construction — chaque fait porte sa provenance ;
- Taux d'hallucination : **0 %**, garanti par la porte qu'on vient de voir ;
- Précision de résolution d'identité : **92 %** (36/39 cas annotés à la main) — **cible du sujet > 90 % atteinte** ; 100 % hors homonymes stricts ;
- Précision de détection du sortant : **6/6** sur cas connus ;
- Couverture : mesurée et affichée par section (89 % sur le cas riche, 0 % sur les pièges) ;
- Coût : **0,00 €** par briefing (le bloc n'appelle aucun LLM) ; latence médiane **80 à 381 ms** selon le cas.
- Et **106 tests automatisés** au vert.

## 9:15 – 10:00 — Limites assumées et conclusion (45 s)

**À dire** : *« Les limites sont documentées, pas découvertes en soutenance. Une source sur six n'est pas connectée : Pappers/Infogreffe, la santé financière — API payante. La pondération acheteur n'est publiée que par les avis européens TED : on la chiffre pour 654 acheteurs sur 3 037, et on affiche 0 % ailleurs plutôt que de la deviner. Et un résidu d'homonymie — plus de 100 entreprises françaises s'appellent « SMILE » — que le nom seul ne peut pas trancher : le système signale le doute au lieu de choisir. »*

*« En résumé : un acheteur et un objet en entrée, un bloc de décision de 8 lignes en moins d'une seconde, chaque chiffre traçable jusqu'à sa source, et un système qui sait dire « je ne sais pas ». »*

---

## Si le temps déborde (priorités de coupe)

1. Le rapport Markdown de la démo n°1 — une phrase sans l'ouvrir.
2. Le second piège (acheteur sans historique) — le citer oralement.
3. La démo n°2 (texte libre) — la résumer : *« si le CPV est inconnu, il est déduit par similarité, et l'agent d'expansion élargit en le déclarant »*.
4. **Ne jamais couper** : le bloc central (démo n°1), la porte anti-hallucination (démo n°4) et les chiffres mesurés.

## Questions probables

| Question | Réponse courte |
|---|---|
| Pourquoi pas une recherche sémantique sur tout ? | Une attribution est un enregistrement structuré : « combien de marchés X a gagnés chez Y » a une réponse exacte en SQL, pas une similarité. Les vecteurs ne servent qu'à rapprocher des objets de marché (CPV mal saisis). |
| D'où viennent les concurrents ? | D'une jointure attributions ↔ entreprises sur le SIREN officiel, jamais d'un modèle de langage. |
| Les données ont-elles été sélectionnées à la main ? | Non : DECP et TED chargés en entier (bronze), nettoyés (silver), filtre CPV 72 appliqué seulement en gold, comme règle métier explicite. |
| Et les filiales / groupes ? | Non modélisées : aucun jeu de données de structure de groupe chargé — limite assumée plutôt qu'une heuristique non fiable. Le graphe de co-traitance existe (`scripts\graphe_concurrentiel.py`, requête récursive). |
| La fourchette 52-66 k€ ne masque-t-elle pas des extrêmes ? | Si : c'est voulu et affiché (« moitié centrale des montants », la provenance de la fiche dit « 1er quartile » / « 3e quartile »). Sur les DECP, un plafond d'accord-cadre ou un montant symbolique à 1 € rendrait un min/max inutilisable — constaté sur un vrai briefing : « 1 € — 200 000 000 € » avant correction. En dessous de 5 marchés, trop peu de points pour des quartiles : le min/max est affiché. |
| Que se passe-t-il si le web ou une API tombe ? | Le bloc de décision n'appelle aucun réseau : il ne lit que la base. L'agent web est en dégradation gracieuse. |

## Filet de sécurité

- Si la base ne répond pas : relancer `scripts\windows\demarrer_postgres.ps1`.
- Si une commande échoue en direct : les sorties de ce document sont réelles (rejouées le 04/11/2026) — les montrer telles quelles plutôt que d'improviser.
- Preuve rapide que le dépôt est sain : `py scripts\harnais_evaluation.py` (~2 s).
