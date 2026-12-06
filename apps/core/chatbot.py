"""Small, source-grounded site assistant. No patient data is queried or sent elsewhere."""
import json
import re
import unicodedata
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.urls import reverse
from .medical_search import search_medlineplus
from .french_health import french_health
from .local_assistant import generate_answer, retrieve_reference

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

def answer(message, language='fr'):
    text = ' '.join(normalize(message))
    if language == 'en':
        translations = {'reminders': 'rappel', 'reminder': 'rappel', 'history': 'historique', 'account': 'compte', 'login': 'connexion', 'sign in': 'connexion', 'dashboard': 'tableau', 'self assessment': 'questionnaire', 'follow up': 'suivi', 'website': 'site'}
        for english, french in translations.items():
            text = text.replace(english, french)
    words = set(text.split())
    urgent = ('douleur thoracique', 'douleur poitrine', 'difficulte respirer', 'difficultes respiratoires', 'perte connaissance', 'chest pain', 'shortness of breath')
    if any(term in text for term in urgent):
        message = ('These symptoms may require urgent help. Contact local emergency services or a healthcare professional immediately; do not rely on the chatbot.' if language == 'en' else 'Ces symptômes peuvent nécessiter une aide urgente. Contactez immédiatement les services d’urgence locaux ou un professionnel de santé ; ne vous fiez pas au chatbot.')
        return {'answer': message, 'url': ''}
    best = None
    for keywords, response, destination in TOPICS:
        terms = set(normalize(keywords))
        score = len(words & terms)
        if score and (best is None or score > best[0]):
            best = (score, response, destination)
    # Site-navigation questions stay local; health questions use source-linked topic retrieval.
    navigation = ('rappel', 'historique', 'consultation', 'compte', 'connecter', 'objectif', 'tableau', 'simulation', 'questionnaire', 'site', 'données', 'confidentialité')
    if not any(term in text for term in navigation):
        medical = search_medlineplus(message) if language == 'en' else french_health(text, message)
        if medical:
            return medical
    if not best:
        return {'answer': ('I cannot find a reliable answer. Try a question about the site, or contact a health professional.' if language == 'en' else 'Je ne trouve pas de réponse fiable à cette question. Essayez de demander comment utiliser le suivi, les rappels ou le questionnaire, ou contactez un professionnel de santé.'), 'url': ''}
    _, response, destination = best
    if language == 'en':
        english = {'obj09_followup:index': 'Personalized follow-up contains consultations, reviewed advice and reminders.', 'obj03_self_assessment:index': 'The self-assessment asks about diabetes symptoms. It is not a diagnosis.', 'history': 'Your history shows the consultations saved to your account.', 'objectives_index': 'The objectives catalog describes the project modules.', 'login': 'Sign in or create an account to access your dashboard.', 'dashboard': 'The dashboard links to the features available for your account.', 'who': 'Diabetes needs individualized follow-up. Discuss your situation with a health professional.', 'who_heart': 'A health professional can interpret cardiovascular risk factors in context.', None: 'The assistant does not read your medical record. Avoid entering sensitive health information.'}
        response = english.get(destination, 'Explore this section of the site for more information.')
    links = {'who': 'https://www.who.int/fr/news-room/fact-sheets/detail/diabetes', 'who_heart': 'https://www.who.int/fr/news-room/fact-sheets/detail/cardiovascular-diseases-(cvds)'}
    return {'answer': response, 'url': links.get(destination, '') if destination in links or destination is None else reverse(destination)}

def detect_language(message, history):
    text = set(normalize(message))
    english = {'what', 'how', 'why', 'the', 'is', 'are', 'can', 'does', 'and', 'please', 'hello', 'blood', 'heart', 'diabetes', 'chest', 'pain', 'shortness'}
    french = {'quel', 'quelle', 'comment', 'pourquoi', 'est', 'les', 'des', 'une', 'bonjour', 'merci', 'diabete', 'glycemie', 'sante', 'coeur', 'symptomes'}
    en, fr = len(text & english), len(text & french)
    if en != fr:
        return 'en' if en > fr else 'fr'
    previous = next((m['content'] for m in reversed(history) if m['role'] == 'user'), '')
    if previous and previous != message:
        return detect_language(previous, [])
    return 'fr'

@require_POST
def chat(request):
    message = request.POST.get('message', '').strip()
    if not message or len(message) > 1000:
        return JsonResponse({'error': 'Saisissez une question de 1 à 1000 caractères.'}, status=400)
    try:
        history = json.loads(request.POST.get('history', '[]'))
        if not isinstance(history, list) or len(history) > 6:
            raise ValueError
        if any(not isinstance(item, dict) or item.get('role') not in ('user', 'assistant') or not isinstance(item.get('content'), str) or len(item['content']) > 3000 for item in history):
            raise ValueError
        history = [{'role': item['role'], 'content': item['content']} for item in history]
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({'error': 'Historique invalide.'}, status=400)
    language = detect_language(message, history)
    # Emergency routing always takes precedence over generated responses.
    normalized = ' '.join(normalize(message))
    urgent = ('douleur thoracique', 'douleur poitrine', 'difficulte respirer', 'difficultes respiratoires', 'perte connaissance', 'chest pain', 'shortness of breath')
    if any(term in normalized for term in urgent):
        return JsonResponse(answer(message, language))
    if normalized in ('bonjour', 'salut', 'bonsoir', 'hello', 'hi', 'hey'):
        greeting = ('Hello! Ask me about health information or how to use the site.' if language == 'en' else 'Bonjour ! Posez-moi une question sur la santé ou sur le fonctionnement du site.')
        return JsonResponse({'answer': greeting, 'url': '', 'language': language, 'mode': 'greeting'})
    fallback = answer(message, language)
    site_terms = ('site', 'website', 'rappel', 'reminder', 'account', 'compte', 'dashboard', 'tableau', 'history', 'historique', 'follow', 'suivi', 'questionnaire', 'objectifs', 'objectives')
    is_site_question = any(term in normalized for term in site_terms)
    reference = None if is_site_question else retrieve_reference(message, history)
    if reference:
        context, url = reference.get('reference', reference['answer']), reference['url']
    else:
        context, url = fallback['answer'], fallback.get('url', '')
        if not is_site_question:
            fallback['mode'] = 'fallback'
            fallback['language'] = language
            return JsonResponse(fallback)
    generated = generate_answer(message, history, context)
    if generated:
        return JsonResponse({'answer': generated, 'url': url, 'mode': 'local_model', 'language': language})
    fallback['mode'] = 'fallback'
    fallback['language'] = language
    fallback['answer'] = (('Local AI is unavailable; showing a limited source-based answer. ' if language == 'en' else 'IA locale indisponible ; réponse limitée issue des sources. ') + fallback['answer'])
    return JsonResponse(fallback)
