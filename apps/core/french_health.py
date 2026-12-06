"""French summaries for a small set of health topics, with source links."""
from .medical_search import search_medlineplus

FR_TOPICS = [
    (('glycemie', 'glucose', 'sucre dans le sang'), 'La glycémie est la concentration de glucose dans le sang. Un professionnel de santé peut expliquer les mesures et leur signification selon votre situation.', 'https://medlineplus.gov/languages/french.html'),
    (('diabete', 'diabetes'), 'Le diabète est une maladie chronique caractérisée par une glycémie élevée. Son suivi et son traitement dépendent de la situation de chaque personne.', 'https://www.who.int/fr/news-room/fact-sheets/detail/diabetes'),
    (('hypertension', 'tension', 'pression arterielle', 'blood pressure'), 'L’hypertension correspond à une pression artérielle élevée. Discutez de vos mesures et de leur suivi avec un professionnel de santé.', 'https://www.who.int/fr/news-room/fact-sheets/detail/hypertension'),
    (('coeur', 'cardiaque', 'cardiovasculaire', 'heart'), 'Les maladies cardiovasculaires concernent le cœur et les vaisseaux sanguins. Votre professionnel de santé peut interpréter vos facteurs de risque.', 'https://www.who.int/fr/news-room/fact-sheets/detail/cardiovascular-diseases-(cvds)'),
    (('a1c', 'hba1c', 'hemoglobine glyquee'), 'L’HbA1c est une analyse sanguine qui reflète la glycémie moyenne sur environ trois mois. Discutez du résultat et de son interprétation avec votre médecin.', 'https://medlineplus.gov/languages/french.html'),
]

def french_health(text, original):
    for terms, response, url in FR_TOPICS:
        if any(term in text for term in terms):
            return {'answer': response, 'url': url}
    medical = search_medlineplus(original)
    if medical:
        return {'answer': 'Je n’ai pas encore de réponse en français pour ce sujet. Voici une page MedlinePlus en anglais ; demandez à un professionnel de santé de vous aider à l’interpréter.', 'url': medical['url']}
    return None
