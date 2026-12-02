# Discours de soutenance (10 minutes)

Texte à prononcer, slide par slide. Les passages en *italique entre crochets* sont des actions, pas du texte à dire. Chiffres vérifiés le 29/11/2026.

Conseil : ne lis pas mot à mot. Apprends les idées de chaque bloc et les chiffres en **gras**, puis parle naturellement.

---

## Slide 1 : couverture (0:00)

> Bonjour. Je m'appelle Chaima Brini, et je vais vous présenter mon projet de stage : un système d'intelligence concurrentielle sur les marchés publics, construit uniquement à partir des données ouvertes de la commande publique.

## Slide 2 : le problème (0:15)

> Répondre à un appel d'offres coûte **5 à 15 jours de travail**. Un responsable commercial doit donc décider : on y va ou pas ? C'est la décision GO / No-Go.
>
> Pour bien décider, il a besoin de quatre informations : qui détient le marché aujourd'hui, contre quels concurrents il va jouer, à quel prix les marchés similaires ont été attribués, et comment l'acheteur pondère le prix et la technique.
>
> Aujourd'hui, tout se cherche à la main. Or les marchés publics ont une particularité : **la concurrence y est publiée par la loi**. Donc, dans mon système, rien n'est inventé : tout sort d'une jointure sur les identifiants officiels des entreprises.

## Slide 3 : la promesse (0:35)

> Mon système livre des **signaux observés, pas une vérité de marché**. Le vocabulaire est donc prudent : je ne dis jamais « le sortant est X », mais « sortant probable : X ». Je ne donne jamais une part de marché, mais « X apparaît dans 3 attributions sur 11 ». Et chaque information affiche son taux de couverture.

## Slide 4 : l'architecture (0:45)

> Le système repose sur trois principes.
>
> **Un : les faits sont calculés, jamais générés.** Tous les chiffres viennent de requêtes SQL sur PostgreSQL. Un modèle de langage peut seulement les mettre en phrases.
>
> **Deux : un cœur déterministe, et seulement trois agents**, là où la recherche est vraiment ouverte : élargir quand les données sont pauvres, enquêter sur une identité ambiguë, et enrichir par le web. Le calcul du sortant, des concurrents ou des prix n'est pas un agent : son plan est connu d'avance.
>
> **Trois : la couverture est affichée partout.** Chaque ligne du briefing dit à quel point elle est complète. Un trou n'est jamais masqué.

## Slide 5 : le pipeline de données (1:20)

> Côté données, j'ai tout chargé, sans sélection manuelle : **plus de 2 millions de marchés DECP** et **108 000 avis TED** pour la France, tous secteurs, sur trois ans. C'est la couche bronze, qui garde chaque version chargée.
>
> Ensuite, la couche silver nettoie : **1,2 million de marchés** dédupliqués, et les entreprises identifiées grâce au registre officiel SIRENE, soit **73 millions de lignes**.
>
> C'est seulement à la fin, dans la couche gold, que j'applique le périmètre du produit : les services informatiques, codes CPV 72. Il reste **33 195 marchés**.

## Slide 6 : démo 1, le cas central (2:00)

> Passons à la démonstration. Je prends un acheteur réel et un objet réel : la Cour des comptes, pour du conseil en systèmes informatiques.

*[Alt+Tab vers PowerShell, lancer la commande A.]*

> Le résultat arrive en moins d'une seconde.

## Slide 7 : lecture du bloc (2:30)

> Je le lis comme le ferait le commercial. Le sortant probable est **Grant Thornton**, avec une confiance élevée. Son échéance est estimée au **21 décembre 2026** : une remise en concurrence est probable. Les concurrents observés sont **CTF Conseil, EY et RSM**. Et les marchés similaires se sont attribués entre **52 000 et 66 000 euros**, sur 11 marchés.
>
> Le vocabulaire reste prudent : « probable », « observés », « indicatif », et la pondération « non disponible » est affichée au lieu d'être cachée, d'où une couverture de **89 %** et pas de 100 %.

*[Alt+Tab vers sortie\rapport.md.]*

> En complément, le rapport détaillé donne la source de chaque chiffre, et la liste des 11 vrais marchés utilisés. On peut remonter chaque chiffre jusqu'à l'avis officiel.

## Slide 8 : démo 2, texte libre (4:30)

> Deuxième cas : le commercial ne connaît pas toujours le code CPV. Je donne simplement l'objet en français : « audit de la sécurité des systèmes d'information ».

*[Lancer la commande B, et continuer à parler pendant la dizaine de secondes de chargement.]*

> Le système cherche les marchés dont l'objet ressemble le plus, et en déduit le code le plus probable, ici 72500000. C'est le seul endroit où j'utilise des vecteurs.
>
> La Cour des comptes n'a aucun marché sur ce code exact. L'agent d'expansion a donc élargi la recherche tout seul : d'abord au code parent, puis à des acheteurs comparables. Et surtout, le système le dit : **confiance faible, couverture 33 %**. Il élargit pour donner du contexte, mais il ne prétend jamais savoir.

## Slide 9 : les pièges (5:45)

> Le sujet impose des pièges. Premier piège : une centrale d'achat.

*[Lancer la commande C.]*

> L'UGAP achète pour le compte d'autres organismes. Ici, la limite est détectée et annoncée avant tout calcul.
>
> Deuxième piège : un acheteur sans aucun historique.

*[Lancer la commande D.]*

> Pas de données, donc pas de réponse inventée : « données insuffisantes ».
>
> Les trois autres pièges du sujet sont vérifiés automatiquement par le harnais : le CPV mal saisi, qui utilise le même mécanisme de similarité, le changement de raison sociale, et le concurrent étranger.

## Slide 10 : la porte anti-hallucination (7:00)

> Dernier point, le plus important. Un modèle de langage inventera des noms d'entreprises plausibles s'il n'a pas de données. Ma réponse n'est pas une consigne dans un prompt : c'est une **porte mécanique**. Tout nombre, tout nom et toute date du texte doit figurer dans la fiche de faits. Je simule un modèle qui glisse une phrase inventée.

*[Lancer la commande E.]*

> Le texte fidèle est accepté. Le texte avec « Sopra Steria a remporté un marché de 999 999 euros » est rejeté : le nom, le montant et la date sont détectés. Le texte est régénéré, ou remplacé par le texte standard. **Publier un chiffre inventé devient structurellement impossible**, pas seulement improbable.

## Slide 11 : les résultats mesurés (8:00)

*[Lancer la commande F : 11/11.]*

> Voici les six métriques demandées par le sujet.
> - **100 %** d'affirmations sourcées, par construction.
> - **0 %** d'hallucination, garanti par la porte.
> - **92 %** de précision sur la résolution d'identité, pour une cible supérieure à 90 %, et 100 % hors homonymes stricts.
> - **6 sur 6** pour la détection du sortant sur des cas connus.
> - Une couverture mesurée et affichée : **89 %** sur le cas riche.
> - Un coût de **0 euro** par briefing, et une latence de **75 à 384 millisecondes** avec un code CPV ; en texte libre, une dizaine de secondes pour charger le modèle.
>
> Le tout est vérifié par **110 tests automatisés**, sans aucun échec ; quatre ou cinq sont ignorés quand un service externe ne répond pas.

## Slide 12 : les limites (9:15)

> Mes limites sont documentées, pas découvertes aujourd'hui. Une source sur six n'est pas connectée : Pappers, pour la santé financière, car l'API est payante. La pondération de l'acheteur n'est publiée que par les avis européens TED : je la chiffre pour **654 acheteurs sur 3 037**, et j'affiche « non disponible » ailleurs plutôt que de deviner. Quand deux entreprises portent exactement le même nom, le système signale le doute au lieu de choisir. Le périmètre est la France seule : c'est un choix fait dès la première semaine, alors que le titre du sujet parle aussi de l'Union européenne. Enfin, les filiales et la structure de groupe ne sont pas modélisées : deux filiales d'un même groupe apparaissent comme deux concurrents.

## Slide 13 : conclusion (9:40)

> Pour conclure : un acheteur et un objet en entrée, un bloc de décision de 8 lignes en moins d'une seconde, chaque chiffre traçable jusqu'à sa source, et **un système qui sait dire « je ne sais pas »**.
>
> Merci de votre attention. Je suis prête pour vos questions.

---

Réponses aux questions probables : `docs/demo_finale_encadrant.md`, section 5.
