"""Texts shown on the screen. No Django import."""

DISCLAIMER = ("Outil d'aide au dépistage pour le médecin généraliste. Il aide à décider qui orienter vers des examens en priorité ; "
              "il ne pose pas de diagnostic et ne remplace pas le jugement clinique.")

KIND_TITLES = {"heart": "Risque cardiaque à 10 ans", "diabetes": "Risque de diabète"}

LEVELS = {
    "high": {"title": "À explorer", "summary": "Score au-dessus du seuil de dépistage : ce profil mérite des examens.",
             "actions": {"heart": ["Calculer le risque cardiovasculaire complet et contrôler la tension sur plusieurs mesures.",
                                   "Prescrire un bilan lipidique et une glycémie à jeun si absents.",
                                   "Discuter tabac, activité physique et traitement."],
                         "diabetes": ["Prescrire une glycémie à jeun ou une HbA1c.",
                                      "Discuter poids, alimentation et activité physique.",
                                      "Programmer un suivi à 3 mois."]}},
    "moderate": {"title": "À surveiller", "summary": "Score proche du seuil de dépistage (au moins les trois quarts du seuil), sans l'atteindre.",
                 "actions": {"heart": ["Contrôler la tension et le bilan lipidique lors de la prochaine consultation.", "Conseils sur le tabac et l'activité physique."],
                             "diabetes": ["Refaire le point à la prochaine consultation annuelle.", "Conseils sur le poids et l'activité physique."]}},
    "low": {"title": "Faible", "summary": "Score nettement sous le seuil de dépistage.",
            "actions": {"heart": ["Suivi habituel."], "diabetes": ["Suivi habituel."]}},
}

LIMITS = [
    "Le seuil est réglé pour repérer environ 80 % des futurs malades. Conséquence : beaucoup de patients repérés ne seront jamais malades (précision faible, voir le bloc « À propos »).",
    "Cœur : le modèle (stacking) fait à peine mieux que quelques variables classiques (âge, sexe, tension, cholestérol, tabac, diabète, IMC). Il aide à ordonner les patients, pas à les trier avec certitude.",
    "Cœur : il repère mal les patients de moins de 45 ans (peu de cas dans les données). Un score faible chez un patient jeune ne rassure pas.",
    "Diabète : les données viennent d'une enquête américaine déclarative (CDC, 2015) : elles montrent qui a déjà un diabète, pas qui en aura un. Aucune glycémie n'est utilisée.",
    "Les données Framingham sont celles d'une seule ville américaine, de patients de 32 à 70 ans. Il faut revalider sur votre patientèle avant tout usage réel.",
    "Le rein (objectif de départ) n'est pas traité : aucune donnée de créatinine dans les jeux retenus.",
]

NOT_TRAINED = ("Aucun modèle entraîné. Lancez « python manage.py train_screening » (voir le README du module).")

DECISION_HELP = "Votre décision et le rappel sont enregistrés pour vous seul. Aucun nom de patient n'est conservé."
