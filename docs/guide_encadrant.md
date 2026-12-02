# Guide — faire tester le projet à l'encadrant

Mode d'emploi pour montrer, sur demande, que le projet fonctionne. Toutes les commandes et sorties ci-dessous ont été vérifiées le 02/12/2026 sur le PC Windows du projet (rapport de stage, annexe C, section 30). Pour une démonstration minutée, voir `docs/archives/script_demonstration_10min.md` ; pour un test exhaustif module par module, `docs/archives/guide_test_complet.md`.

## 1. Avant de commencer (2 minutes)

Dans PowerShell, à la racine du dépôt :

```powershell
cd "C:\Users\USER\Desktop\intelligence-marches-publics\intelligence-marches-publics"
powershell -ExecutionPolicy Bypass -File scripts\windows\demarrer_postgres.ps1
$env:PYTHONIOENCODING = "utf-8"
function py { & ".\venv\Scripts\python.exe" @args }
```

- Ligne 2 : démarre PostgreSQL. **Obligatoire après un redémarrage du PC** (installation portable, pas un service Windows).
- Ligne 3 : affichage correct des accents.
- Ligne 4 : raccourci `py` utilisé dans tout ce guide (sinon, remplacer `py` par `venv\Scripts\python.exe`).

## 2. « Montre-moi que tout fonctionne »

```powershell
py -m pytest tests/ -q
py scripts\harnais_evaluation.py
```

Attendu :

- **110 tests : aucun échec, 4 à 5 ignorés quand un service externe (DuckDuckGo, BOAMP, clé Anthropic) ne répond pas** (environ 1 minute ; le 02/12/2026 : `105 passed, 5 skipped`). Les `skipped` ne sont pas des échecs : 2 dépendent d'une vraie réponse de DuckDuckGo (qui répond parfois par un défi anti-robot), 1 d'un échantillon de l'API BOAMP qui ne contient parfois aucun avis CPV 72, 2 nécessitent une clé API Anthropic, non configurée.
- **`Résultat : 11/11`** (~2 s) : les 5 pièges imposés par le sujet (section 8) et 6 contrôles structurels.

## 3. « Montre-moi un vrai résultat »

```powershell
py scripts\briefing.py --acheteur "cour des comptes" --cpv 72220000
```

Lire le bloc comme un commercial : sortant probable Grant Thornton (confiance élevée), échéance estimée au 21/12/2026, concurrents CTF Conseil, EY, RSM, fourchette de prix 52 175 € — 66 300 € (n=11), couverture globale 89 %.

Options utiles : `--json sortie\fiche.json` (fiche de faits) et `--rapport sortie\rapport.md` (rapport détaillé : provenance de chaque fait, marchés sources).

**Acheteur proposé au hasard par l'encadrant** : taper son nom. S'il est ambigu, le système liste les candidats (code de sortie 2) au lieu de choisir arbitrairement ; recopier ensuite le SIRET voulu.

```powershell
py scripts\briefing.py --acheteur "region" --cpv 72000000
# -> 118 acheteurs correspondent à « region » — préciser le SIRET : (liste)
py scripts\briefing.py --acheteur 23750007900312 --objet "maintenance du système d'information"
```

Avec `--objet`, le besoin s'écrit en français, sans code CPV : le CPV est déduit par similarité et affiché comme indicatif (~10 s au lancement, 8 s hors ligne, chargement du modèle d'embeddings).

## 4. « Prouve que les données ne sont pas sélectionnées à la main »

Consigne de l'encadrant : importer toutes les données, puis nettoyer.

`psql` demande le mot de passe de `stage_user` (celui de `DATABASE_URL` dans le fichier local `.env`, jamais versionné) :

```powershell
psql -h localhost -U stage_user -d marches_publics -c "SELECT 'bronze' AS couche, count(*) AS total, count(*) FILTER (WHERE code_cpv LIKE '72%') AS cpv72 FROM bronze_decp_marches UNION ALL SELECT 'silver', count(*), count(*) FILTER (WHERE code_cpv LIKE '72%') FROM silver_marches UNION ALL SELECT 'gold', count(*), count(*) FILTER (WHERE code_cpv LIKE '72%') FROM marches;"
```

Résultat au 27/11/2026 (données DECP jusqu'au 25/11/2026) :

| Couche | Total | dont CPV 72 |
|---|---|---|
| bronze (DECP) | 3 587 847 | 119 752 |
| silver | 1 225 934 | 34 212 |
| gold | 33 195 | 33 195 |

À expliquer : le bronze contient tout (tous secteurs, téléchargé automatiquement par `scripts\charger_bronze_decp.py` et `scripts\charger_bronze_ted.py`) ; le silver nettoie et déduplique, toujours sans filtre ; le filtre « services informatiques » (CPV 72) n'est appliqué qu'à la fin, en gold, par une seule condition SQL (`WHERE code_cpv LIKE '72%'` dans `scripts\construire_gold_marches.py`), changeable sans recharger les données.

## 5. « Et si l'IA invente des chiffres ? »

```powershell
py scripts\demo_porte_verification.py
```

Le texte fidèle à la fiche de faits est **accepté** ; le même texte augmenté d'une phrase inventée (« Sopra Steria a remporté un marché de 999 999 € le 2025-03-14 ») est **rejeté**, avec la liste des nombres, noms et date absents de la fiche.

## 6. Les pièges du sujet en direct

```powershell
py scripts\briefing.py --acheteur 77605646700587 --cpv 72000000
py scripts\briefing.py --acheteur 00000000000000 --cpv 72220000
```

- UGAP (centrale d'achat) : « DONNÉES INSUFFISANTES », la limite de couverture est signalée — l'organisme bénéficiaire réel n'est pas identifiable.
- Acheteur inconnu : « DONNÉES INSUFFISANTES », acheteur sans historique, jamais un sortant inventé.

## 7. Questions probables

| Question | Réponse |
|---|---|
| Pourquoi la couverture n'est-elle pas à 100 % ? | La pondération prix/technique n'est publiée que par les avis européens TED eForms : chiffrée pour 654 acheteurs sur 3 037 (55 % des marchés), affichée à 0 % ailleurs plutôt que cachée. La Cour des comptes n'en publie aucune sur ce périmètre. |
| Cette échéance est déjà passée (ex. Région Île-de-France : 2026-07-15) | C'est une estimation (date de notification + durée). Passée, elle signale un marché renouvelé dont l'attribution n'est pas encore publiée, ou en cours de relance. Le système affiche d'ailleurs une confiance faible. |
| Pourquoi la fourchette n'est-elle pas un min–max ? | Les DECP publient souvent le plafond d'un accord-cadre, ou un montant symbolique à 1 € : à partir de 5 marchés, la moitié centrale des montants (1er–3e quartile) est plus représentative. Avant ce correctif, un vrai briefing affichait « 1 € — 200 000 000 € ». |
| D'où viennent les concurrents ? | D'une jointure SQL sur le SIREN officiel (attributions ↔ entreprises), jamais d'un modèle de langage. |
| Quelle précision ? | Résolution d'identité 92 % (36/39, cible > 90 %) : `py scripts\mesurer_precision_resolution.py`. Sortant 6/6 : `py scripts\mesurer_precision_sortant.py`. Coût 0,00 €, latence médiane 75 à 384 ms : `py scripts\mesurer_cout_latence_briefing.py`. |
| Le référentiel SIRENE est-il complet ? | 29,8 M unités légales et 43,7 M établissements, contrôle 8/8 : `py scripts\verification_finale_sirene.py`. |

## 8. Si quelque chose ne marche pas

| Symptôme | Action |
|---|---|
| `connection refused` / connexion impossible | La base est arrêtée : relancer `scripts\windows\demarrer_postgres.ps1`. |
| Accents illisibles | Retaper `$env:PYTHONIOENCODING = "utf-8"`. |
| `py` non reconnu | Retaper la ligne `function py { ... }` (elle ne vaut que pour la fenêtre PowerShell ouverte). |
| Toute autre erreur | Ne pas improviser : montrer les sorties réelles de `docs\archives\script_demonstration_10min.md`, puis `py scripts\harnais_evaluation.py` (~2 s) pour prouver que le projet est sain. |
