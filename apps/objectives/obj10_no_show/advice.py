"""Texts shown on the screen: levels, suggested actions, limits. No Django import."""

DISCLAIMER = ("Outil d'aide à la décision pour le secrétariat. Il sert à choisir qui rappeler en priorité, "
              "jamais à refuser ou à déplacer un patient.")

LEVELS = {
    "high": {
        "title": "Risque élevé d'absence",
        "summary": "Ce profil fait partie des 20 % de rendez-vous les plus à risque.",
        "actions": [
            "Appeler le patient 2 jours avant le rendez-vous pour le confirmer.",
            "Proposer un autre créneau tout de suite si le jour ne convient pas.",
            "Si le patient ne répond pas, envoyer un SMS et prévoir de rappeler la veille.",
        ],
    },
    "moderate": {
        "title": "Risque moyen d'absence",
        "summary": "Le risque est un peu au-dessus de la moyenne des rendez-vous.",
        "actions": [
            "Envoyer un SMS de rappel la veille du rendez-vous.",
            "Demander une confirmation par réponse au SMS.",
        ],
    },
    "low": {
        "title": "Risque faible d'absence",
        "summary": "Ce profil se présente le plus souvent à son rendez-vous.",
        "actions": ["Rappel standard prévu par la clinique, rien de plus."],
    },
}

LIMITS = [
    "Le modèle reste modeste : il repère deux fois plus d'absences qu'un tirage au hasard, pas davantage. Beaucoup d'absences restent imprévisibles.",
    "Les données viennent d'un seul réseau de cliniques du Brésil (2016). Il faut le réentraîner sur les données de votre clinique avant tout usage réel.",
    "Le quartier, la situation sociale (bourse) et le sexe ne sont pas utilisés, pour ne pas pénaliser des patients à cause de leur milieu.",
    "L'historique du patient est calculé sur six semaines seulement dans ce fichier ; une vraie clinique aurait un historique plus long.",
    "Le score sert à ordonner les rappels, pas à décider du sort d'un rendez-vous.",
]

NOT_TRAINED = ("Aucun modèle entraîné n'est disponible. Lancez « python manage.py train_no_show » "
               "(voir le README du module).")
