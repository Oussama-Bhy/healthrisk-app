from django.test import TestCase
from django.urls import reverse

class AssistantTests(TestCase):
    def test_navigation_and_unknown(self):
        response = self.client.post(reverse('site_assistant'), {'message': 'Comment ajouter un rappel ?'}).json()
        self.assertIn('rappel', response['answer'].lower())
        self.assertTrue(response['url'])
        response = self.client.post(reverse('site_assistant'), {'message': 'xyzzqw'}).json()
        self.assertIn('ne trouve pas', response['answer'])

    def test_emergency_takes_priority(self):
        result = self.client.post(reverse('site_assistant'), {'message': 'diabète et douleur thoracique'}).json()
        self.assertIn('urgence', result['answer'])

    def test_requires_post_and_limits_input(self):
        self.assertEqual(self.client.get(reverse('site_assistant')).status_code, 405)
        self.assertEqual(self.client.post(reverse('site_assistant'), {'message': 'x' * 1001}).status_code, 400)

    def test_medical_question_cites_medlineplus(self):
        result = self.client.post(reverse('site_assistant'), {'message': 'What is hemoglobin A1C?'}).json()
        self.assertIn('MedlinePlus.gov', result['answer'])
        self.assertTrue(result['url'].startswith('https://medlineplus.gov/'))

    def test_french_term_is_retrieved(self):
        result = self.client.post(reverse('site_assistant'), {'message': 'glycémie'}).json()
        self.assertIn('MedlinePlus.gov', result['answer'])
