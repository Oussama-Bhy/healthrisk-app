"""Search MedlinePlus topic metadata. Results are in English and link to the source."""
import json
from functools import lru_cache
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ALIASES = {
    'glycémie': 'blood glucose', 'glycemie': 'blood glucose', 'glycémique': 'blood glucose',
    'diabète': 'diabetes', 'diabete': 'diabetes', 'tension': 'blood pressure',
    'hypertension': 'high blood pressure', 'cholestérol': 'cholesterol',
    'coeur': 'heart', 'cœur': 'heart', 'cardiaque': 'heart', 'rein': 'kidney',
    'rénale': 'kidney', 'alimentation': 'nutrition', 'activité': 'exercise',
    'insuline': 'insulin', 'symptômes': 'symptoms', 'symptomes': 'symptoms',
    'hémoglobine': 'hemoglobin', 'traitement': 'treatment',
}

@lru_cache(maxsize=1)
def _index():
    data = json.loads(Path(__file__).with_name('medlineplus_topics.json').read_text(encoding='utf-8'))
    topics = data['topics']
    vectorizer = TfidfVectorizer(strip_accents='unicode', lowercase=True, ngram_range=(1, 2), stop_words='english', sublinear_tf=True)
    corpus = [' '.join([t['title'], t['title'], *t['aliases'], t['description']]) for t in topics]
    return topics, vectorizer, vectorizer.fit_transform(corpus)

def search_medlineplus(message):
    query = message.lower()
    for word, replacement in ALIASES.items():
        query = query.replace(word, ' ' + replacement + ' ')
    topics, vectorizer, matrix = _index()
    scores = cosine_similarity(vectorizer.transform([query]), matrix).ravel()
    best = int(scores.argmax())
    # A generic diabetes query should cite the general topic, not a subtopic
    # such as pregnancy, unless the user asked about that subtopic.
    import re
    words = set(re.findall(r'[a-z0-9]+', query))
    qualifiers = {'pregnancy', 'pregnant', 'grossesse', 'kidney', 'rein', 'type', 'children', 'enfant', 'prevent', 'prevention', 'insipidus', 'medicine', 'medicament', 'complication'}
    if 'diabetes' in words and not (words & qualifiers):
        best = next((i for i, topic in enumerate(topics) if topic['title'].lower() == 'diabetes'), best)
    if scores[best] < .18 and not ('diabetes' in words and topics[best]['title'].lower() == 'diabetes'):
        return None
    topic = topics[best]
    return {'answer': 'MedlinePlus.gov — ' + topic['title'] + ': ' + topic['description'] + ' Discuss your situation with a health professional.', 'url': topic['url'], 'reference': 'MedlinePlus.gov — ' + topic['title'] + ': ' + (topic.get('summary') or topic['description'])}

