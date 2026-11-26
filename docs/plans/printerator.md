# Printerator — testeur de ft_printf

## Objectif

Un testeur de ft_printf (sujet version 12.1), dans son propre dépôt, avec la même interface que Pushterator et Linerator : plein écran avec le choix du dossier en direct, run en direct avec un panneau, rapport, `--plain`, `--json` (format 1), `--stream`, et le contrat `suites` pour que 42pal l'affiche à l'identique. Puis son entrée dans le menu Testers de 42pal, une fois testé par l'utilisateur.

## Décisions (2026-11-26)

- **Nom** : Printerator, `~/Desktop/printerator`, plus tard `Blaeste/Printerator`, paquet `pfmt`.
- **Extras** : comparateur visuel (ft_printf et printf côte à côte, conversion par conversion), bonus complet (toutes les combinaisons définies des flags `-0.# +` et de la largeur), formats au hasard (graine fixe), pannes injectées (`write` et chaque `malloc`).
- **La référence** est le vrai printf de la machine : chaque cas appelle ft_printf, puis `snprintf` avec les mêmes arguments. Donc `%p` de NULL donne `(nil)` sous Linux. Linux seulement (comme Linerator : `ld --wrap` pour `malloc`, `free`, `write`).
- **Chaque cas dans son processus** (fork) : un crash, une boucle ou une fuite ne touche que son cas.
- **Le sujet n'est jamais dans le dépôt** (`*.pdf` ignoré) ; aucun ft_printf complet publié : les tests utilisent un faux en `vsnprintf` (interdit, donc impossible à rendre).
- **Inspiration** : les cas de fsoares dans francinette (MIT, crédités) ; ft_printf_test (GPL v3) et printfTester, unit-test (sans licence) : idées seulement, rien de copié.

## Ce qui est vérifié

| Étape | Contrôles |
|---|---|
| Projet | Makefile (`NAME = libftprintf.a`, règles, `cc`, flags, pas de relink, clean/fclean/re), `ar` et pas `libtool`, `libftprintf.a` à la racine, `ft_printf.h` avec le prototype, la libft dans `libft/` construite par son Makefile, fonctions externes (`malloc`, `free`, `write`), README (dont l'algorithme et les structures de données), norme, règle bonus |
| Conversions | chaque conversion `cspdiuxX%` : valeurs limites, NULL pour `%s` et `%p`, le caractère nul, texte seul, mélanges, beaucoup d'arguments ; la sortie et la valeur de retour comparées à printf |
| Bonus | `-0.` et la largeur, `# +` : toutes les combinaisons définies par le C, sur chaque conversion ; les combinaisons indéfinies montrées sans être comptées |
| Au hasard | des centaines de formats tirés d'une graine |
| Pannes | `write` qui échoue (printf renvoie -1 ; un autre retour est un avertissement), chaque `malloc` qui échoue (ni crash ni fuite) |
| Mémoire | fuites, accès hors bloc, double free, à chaque cas |
| Cas indéfinis | `%` seul, conversion inconnue… : montrés, non comptés |

## Étapes

Chaque étape en TDD, puis les tests utilisateur.

1. **Squelette** : lanceur, paquet, `vendor/`, langues, `--version`.
2. **Le moteur C** : le harness (un processus par cas, `write` capturé, `snprintf` pour la référence, pannes), les cas écrits en C par Python. *Vérif* : tests avec de faux ft_printf en `vsnprintf`.
3. **La construction** : `make` sur une copie, puis le harness lié à `libftprintf.a`.
4. **Les cas et le jugement** : conversions, bonus, hasard, pannes.
5. **Le projet** : Makefile, archive, header, libft, fonctions externes, README, norme, bonus.
6. **Le moteur complet, le rapport, JSON, stream, suites.**
7. **Le plein écran** (accueil, run en direct avec le panneau, rapport).
8. **Le comparateur.**
9. **Français, README, captures.**
10. **Dans 42pal** : une fois Printerator testé par l'utilisateur, le dépôt créé et le tag poussé (avec son accord).

État au 2026-11-26 : étapes 1 à 9 faites (59 tests, Python 3.10 et 3.13). Sur le ft_printf de l'utilisateur (partie obligatoire) : 407/407 en 1,2 s ; `gcc` au lieu de `cc` relevé.
