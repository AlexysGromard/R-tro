# Contribuer à Rétro

Après avoir cloné le dépôt, activer la vérification des messages de commit :

```sh
git config core.hooksPath .githooks
```

Les messages suivent [Conventional Commits](https://www.conventionalcommits.org/fr/v1.0.0/) : `type(portée facultative): description`.

| Type | Usage |
|---|---|
| `feat` | Nouvelle fonctionnalité |
| `fix` | Correction de bug |
| `docs` | Documentation |
| `style` | Mise en forme du code, sans effet sur son comportement |
| `refactor` | Réorganisation du code, sans nouvelle fonction ni correction |
| `perf` | Amélioration des performances |
| `test` | Tests |
| `build` | Dépendances, construction du projet |
| `ci` | Intégration continue |
| `chore` | Autre tâche d'entretien |
| `revert` | Annulation d'un commit |

Un `!` avant les deux-points signale un changement incompatible : `feat!: change le format d'export`.

## Parcours d'une évolution

| Branche | Rôle |
|---|---|
| `main` | Version stable, protégée : modifiable uniquement par pull request |
| `dev` | Branche par défaut, où se rassemblent les évolutions |
| `type/numéro-sujet` | Branche de travail liée à un ticket, par exemple `feat/12-carte-trajets` |

1. Créer un ticket qui décrit le besoin.
2. Créer la branche depuis le ticket, à partir de `dev` :

   ```sh
   gh issue develop 12 --base dev --name feat/12-carte-trajets --checkout
   ```

3. Ouvrir une pull request vers `dev`, avec un titre au format Conventional Commits et `Closes #12` dans la description.
4. Une fois le contrôle réussi, fusionner en **squash** et supprimer la branche. Le ticket se ferme automatiquement.
5. Quand `dev` est stable, ouvrir une pull request de `dev` vers `main` et la fusionner avec un **merge commit**, sans supprimer `dev`.
