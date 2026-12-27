# Évaluer la précision à chaque PR : analyse et reprise

État au 27 décembre 2026. Note de travail pour reprendre depuis un autre ordinateur.
Cette branche n'est pas destinée à être fusionnée ni proposée telle quelle à `nitocode/nitomatch`.

**Rien n'est codé, aucune issue n'est rédigée ni publiée sur ce sujet.**

## La question

Existe-t-il dans le dépôt un système d'évaluation : une vidéo de référence étiquetée (coups, points),
un résultat attendu, et un test qui garantit que chaque PR améliore la détection sans rien casser ?
Sinon, quelle forme lui donner, et comment le proposer au mainteneur ?

## Réponse courte

Non, pas sur de vraies vidéos. Mais la feuille de route le demande déjà.

## Ce qui existe

- `.github/workflows/ci.yml` : ruff, compilation, `pytest -q tests` sans modèles ni carte graphique,
  construction du frontend.
- `backend/tests/table_tennis/table_tennis_rally.py` : des échanges fabriqués, aux coups connus,
  filmés par une caméra simulée. Une baisse sur de vraies vidéos peut donc passer inaperçue.
- `ROADMAP.md`, section 2 : « More labelled test videos (singles, other halls and camera angles) and an
  accuracy report run on every engine change. »
- `docs/development.md`, principe 1 : la précision se mesure, avec des chiffres avant/après.
- `CONTRIBUTING.md` : les vidéos de test avec feuille de score sont bienvenues, si on a le droit de les
  partager et l'accord des personnes filmées.
- `docs/table-tennis.md`, « What was measured » : trois vidéos du mainteneur, mesurées à la main ; nous ne
  pouvons pas refaire ces mesures.
- Aucune issue ni PR trouvée sur le sujet dans `nitocode/nitomatch`.

## Forme proposée

### 1. Une vérité par vidéo, en fichier lisible

```yaml
rallies:
  - start: 46.5
    end: 50.2
    winner: far
    strokes:
      - {t: 47.25, player: near, side: backhand, kinds: [serve]}
      - {t: 47.87, player: far, side: backhand, kinds: [topspin, flick, drive]}
```

`kinds` est une liste : certains coups acceptent plusieurs noms. `side` peut être vide si on ne voit pas.

### 2. Une commande qui compare l'analyse à la vérité

Elle affiche, pour `main` et pour la PR : échanges trouvés, ratés et faux ; coups trouvés et inventés ;
côté, type et gagnant justes.

### 3. Deux niveaux

| | À chaque PR | Avant une fusion importante ou une version |
|---|---|---|
| Part de | balle et joueurs déjà détectés, enregistrés | la vraie vidéo, avec les modèles |
| Carte graphique | non | conseillée |
| Durée | environ 1 min par match (mesuré sur un PC, sur processeur) | bien plus long |
| Protège | échanges, coups, gagnants | toute la chaîne, détection comprise |

Le test échoue si un taux passe sous un **seuil**. Exiger un résultat identique bloquerait aussi les
améliorations.

Taille pour un match de 18 min : balle 0,8 Mo, joueurs 17 Mo, vidéo 330 Mo. Un extrait suffirait.

## Limites à dire au mainteneur

- Le niveau rapide ne voit pas les changements de la détection elle-même : il n'aurait pas mesuré les
  PR #91, #92 et #93.
- Une seule vidéo pousse à régler le programme pour elle. Il en faut plusieurs, de salles et de caméras
  différentes, dont une jamais utilisée pour les réglages.
- Le dépôt interdit d'y mettre vidéos, analyses et modèles. Piste : un téléchargement à part, avec somme
  de contrôle, comme `scripts/download_models.py`.
- Il faut l'accord des personnes filmées, et une licence compatible avec AGPL et l'usage commercial.

## Comment le proposer

1. Une issue courte, qui cite la ligne de la feuille de route et pose deux questions : où ranger les
   données de référence, quels seuils choisir.
2. Après sa réponse, une petite PR limitée au tennis de table : format, commande, premier extrait.
3. Plus tard : d'autres vidéos, puis les autres sports.

## Ce qu'on a déjà mesuré

Trois matchs, 211 points comptés sur le tableau de l'arbitre visible à l'image.
Mêmes détections de balle pour toutes les lignes ; seul le lecteur d'échanges change.

| Lecteur | Points trouvés | Faux échanges |
|---|---|---|
| `main` au moment de la mesure | 119 (56 %) | 54 sur 173 (31 %) |
| + #94 | 137 (65 %) | 11 sur 148 (7 %) |
| + #95 | 178 (84 %) | 13 sur 191 (7 %) |
| + #96 | 197 (93 %) | 17 sur 214 (8 %) |

Coups, sur 204 étiquetés (PR 9 du fork) : trouvés 89 → 90 %, inventés 20 → 12, bon côté 87 → 98 %,
bon type 53 → 85 %.

Le lecteur d'échanges se rejoue sans vidéo avec `events.follow_ball` puis `events.rallies`
(`nitomatch.sports.table_tennis`), à partir de `cache.load(dossier)` et de `ball.npz`.
C'est la base du niveau rapide.

## Récupérer les vidéos et les données

Elles sont dans la release publique et **temporaire** `test-data-v1` du fork (1,7 Go), à supprimer une fois
le travail terminé. Il faut GitHub CLI connecté (`gh auth login`), puis, depuis ce dépôt :

```powershell
powershell -ExecutionPolicy Bypass -File handoff\restaurer.ps1
```

Le script télécharge, vérifie et range sans rien écraser :

- `~/nitomatch/data/table_tennis` : les trois matchs, vidéo et analyse ;
- `~/nitomatch-rapide/labo` : annotations (`verite-gagnants.json`, `verite-coups.json`), détections
  enregistrées (`ev/`), scripts de mesure, dossiers `coups` et `gagnants` ;
- `~/nitomatch-rapide/pr` et `issues` : textes et visuels.

| Match | Dossier | Nom dans les scripts |
|---|---|---|
| 1 | `32838f1f99c8` | `m14` |
| 2 | `e27af07377f4` | `m11` |
| 3 | `49ffa71c5385` | `m13` |

Non fournis, car recalculables : vidéos produites par l'application, images extraites, tableaux `.npy`.
Noms de fichiers, prénom et dates de tournage ont été retirés. Ne jamais mettre ces données dans un commit.

## État des autres travaux

- `nitocode/nitomatch` : PR #90 à #96 ouvertes (#95 et #96 en brouillon). Issue #97 (replay 3D) en attente
  de réponse. #98 fermée, ouverte trop tôt.
- Fork `yluom/nitomatch` : brouillons 1 à 9. Le 9 (`fix/table-tennis-strokes`) attend une relecture et un
  essai dans l'application.
- Gagnant des points : le modèle qui lit le tableau est dans la release `table-tennis-board-v1` du fork.
  Son code est sur `feat/table-tennis-score-board`, avec sa propre note `HANDOVER.md`. Reste à remesurer
  les trois matchs sur cette branche, puis à ouvrir un brouillon sur le fork.
- Textes des PR #92 à #96 mettant les taux en premier : dans `~/nitomatch-rapide/pr/taux/nito`, pas en ligne
  chez le mainteneur, en attente d'accord.

## Règles de travail

- Toute PR d'abord sur le fork. Rien chez le mainteneur (PR, issue, modification) sans accord explicite
  après relecture.
- PR génériques, sans réglage pour une vidéo ; taux de détection, de ratés et de réussite en premier ;
  preuve visuelle avant/après simple ; personnes non reconnaissables.
- Commits signés (`git commit -s`), titres Conventional Commits, sans mention d'outil d'IA.
- Jamais de vidéo, d'analyse, de modèle ni d'information personnelle dans un commit.

## Prochaine étape

Au choix : rédiger l'issue (à valider avant publication), ou faire d'abord un prototype de la commande.
