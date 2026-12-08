# Le parcours : session patient et session clinique

Ce module ne contient aucun modèle d'IA. Il relie les objectifs de l'équipe (1, 3, 4, 9, 10) en un seul parcours, avec **deux sessions** :
celle du **patient** et celle de la **clinique** (médecin, secrétaire). La page d'accueil `/espace/` change selon le rôle du compte.

## Le scénario (exemple : Amina)

| Étape | Qui | Page | Objectif |
|---|---|---|---|
| 1 | Amina (patiente) répond au questionnaire de symptômes | `/objectives/self-assessment/` | 3 |
| 2 | Le résultat est « modéré » ou « élevé » : bouton **Prendre rendez-vous** | `/objectives/no-show/book/` | 10 |
| 3 | Elle choisit un médecin et un jour. Le **risque d'absence** est calculé à la réservation, avec son historique lu **dans la base** (rendez-vous précédents, absences, autres rendez-vous à venir). Elle ne voit pas le score. | (même page) | 10 |
| 4 | Le rendez-vous arrive chez le médecin **et** chez la secrétaire, avec le risque, les facteurs et l'action de rappel conseillée | `/objectives/no-show/agenda/` | 10 |
| 5 | La secrétaire appelle les patients à risque (coche « rappel effectué »), puis note « venu » ou « absent ». Ce résultat entre dans l'historique du prochain rendez-vous d'Amina. | `/objectives/no-show/appointment/<id>/` | 10 |
| 6 | Le jour J, le médecin voit le dossier : auto-évaluation jointe, dépistage cœur et diabète | `/objectives/screening/` | 1 |
| 7 | Il suit Amina dans le temps : score, explication, conseils, simulation « et si… ? » | `/objectives/followup/` | 9 |
| 8 | Amina saisit ses mesures chez elle ; le médecin reçoit une alerte si son risque augmente | `/objectives/remote-monitoring/` | 4 |

## D'où viennent les entrées du modèle de l'objectif 10 ?

Le modèle prend 11 variables. Dans la session patient, rien n'est ressaisi à la main :

| Variable | Source |
|---|---|
| âge | date de naissance du profil patient (demandée une seule fois, à la première réservation) |
| délai, jour du rendez-vous, heure de réservation | le jour choisi et l'instant de la réservation |
| rendez-vous précédents, absences précédentes, autres rendez-vous à venir | table `Appointment` : rendez-vous passés dont le résultat est renseigné (`venu` / `absent`) ; rendez-vous ouverts à venir. Mêmes règles que `data.add_history` à l'entraînement (`obj10_no_show/history.py`). |
| hypertension, diabète, alcoolisme, handicap | non connus à la réservation : mis à 0. Leur poids est presque nul dans le modèle (voir le notebook d'analyse). |

Ainsi le secrétariat n'a plus à demander « combien de rendez-vous manqués ? » : c'est la base qui répond.

## Règles de confidentialité

- Le **patient ne voit jamais son risque d'absence** : le score sert à choisir qui rappeler, pas à juger le patient.
- Le **médecin** ne voit que ses rendez-vous ; la **secrétaire** voit toute la clinique mais **pas le contenu médical** (auto-évaluation).
- Réserver avec un médecin crée le lien patient-médecin : le médecin peut alors suivre ce patient (objectifs 4 et 9).

## Comptes de démonstration

`python manage.py setup_demo` crée `docteur_demo`, `patient_demo` et `secretaire_demo`, un historique de rendez-vous pour `patient_demo`
et trois autres patients sans mot de passe (Amina, Karim, Sonia) pour remplir l'agenda avec des risques variés.
