"""Small, source-grounded site assistant. No patient data is queried or sent elsewhere."""
import re
import unicodedata
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.urls import reverse
from .medical_search import search_medlineplus

TOPICS = [
 ('suivi consultation médecin score facteurs conseils historique risque', 'Le suivi personnalisé rassemble les consultations, les facteurs du score, les conseils validés et les rappels. Un médecin associé au patient peut ajouter une consultation.', 'obj09_followup:index'),
 ('diabète symptômes questionnaire dépistage soif glycémie sucre auto évaluation', 'Le questionnaire d’auto-évaluation concerne les symptômes du diabète. Il ne pose pas de diagnostic ; discutez du résultat avec un professionnel de santé.', 'obj03_self_assessment:index'),
 ('historique mes résultats consultations anciennes', 'Votre historique affiche les consultations enregistrées pour votre compte. Le suivi personnalisé permet également de consulter les conseils et rappels.', 'history'),
 ('rappel médicaments mesure activité suivi ajouter terminer', 'Dans le suivi personnalisé, ouvrez votre dossier pour ajouter un rappel et le marquer terminé. Les rappels sont affichés dans le site.', 'obj09_followup:index'),
 ('simulation et si changer imc glycémie tension score', 'Dans une consultation de suivi, utilisez « et si » pour comparer le score du modèle avec une autre valeur. Cette simulation ne prédit pas un effet réel et ne remplace pas un avis médical.', 'obj09_followup:index'),
 ('objectifs fonctionnalités modules dépistage urgence peau prévention', 'Le catalogue présente les objectifs du projet. Certains modules sont encore en développement.', 'objectives_index'),
 ('connexion compte inscription créer mot de passe', 'Connectez-vous ou créez un compte pour accéder à votre tableau de bord et à votre suivi.', 'login'),
 ('tableau bord accueil navigation patient médecin', 'Le tableau de bord rassemble les liens vers les fonctionnalités disponibles pour votre compte.', 'dashboard'),
 ('diabète prévention maladie santé alimentation activité', 'Le diabète nécessite un suivi adapté. Une alimentation équilibrée et une activité physique peuvent faire partie de la prévention ; discutez de votre situation avec votre professionnel de santé.', 'who'),
 ('coeur cardiaque cholestérol hypertension tension maladie', 'La tension et le cholestérol font partie des facteurs étudiés pour la santé cardiovasculaire. Un professionnel de santé peut interpréter vos résultats dans leur contexte.', 'who_heart'),
 ('données confidentialité chatbot stockage information personnelle', 'Cet assistant recherche dans une petite base de réponses du site ; il ne lit pas votre dossier médical. Évitez de saisir des données personnelles ou des informations médicales sensibles.', None),
]

def normalize(text):
    text = ''.join(c for c in unicodedata.normalize('NFKD', text.lower()) if not unicodedata.combining(c))
    return re.findall(r'[a-z0-9]+', text)

def answer(message):
    words = set(normalize(message))
    text = ' '.join(normalize(message))
    urgent = ('douleur thoracique', 'douleur poitrine', 'difficulte respirer', 'difficultes respiratoires', 'perte connaissance', 'chest pain', 'shortness of breath')
    if any(term in text for term in urgent):
        return {'answer': 'Ces symptômes peuvent nécessiter une aide urgente. Contactez immédiatement les services d’urgence locaux ou un professionnel de santé ; ne vous fiez pas au chatbot.', 'url': ''}
    best = None
    for keywords, response, destination in TOPICS:
        terms = set(normalize(keywords))
        score = len(words & terms)
        if score and (best is None or score > best[0]):
            best = (score, response, destination)
    # Site-navigation questions stay local; health questions use source-linked topic retrieval.
    navigation = ('rappel', 'historique', 'consultation', 'compte', 'connecter', 'objectif', 'tableau', 'simulation', 'questionnaire', 'site', 'données', 'confidentialité')
    if not any(term in text for term in navigation):
        medical = search_medlineplus(message)
        if medical:
            return medical
    if not best:
        return {'answer': 'Je ne trouve pas de réponse fiable à cette question. Essayez de demander comment utiliser le suivi, les rappels ou le questionnaire, ou contactez un professionnel de santé.', 'url': ''}
    _, response, destination = best
    links = {'who': 'https://www.who.int/fr/news-room/fact-sheets/detail/diabetes', 'who_heart': 'https://www.who.int/fr/news-room/fact-sheets/detail/cardiovascular-diseases-(cvds)'}
    return {'answer': response, 'url': links.get(destination, '') if destination in links or destination is None else reverse(destination)}

@require_POST
def chat(request):
    message = request.POST.get('message', '').strip()
    if not message or len(message) > 1000:
        return JsonResponse({'error': 'Saisissez une question de 1 à 1000 caractères.'}, status=400)
    return JsonResponse(answer(message))

