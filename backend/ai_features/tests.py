from unittest.mock import patch

from django.test import override_settings
from rest_framework.test import APITestCase

from accounts.models import User


@override_settings(FREEMODEL_API_KEY='test', AI_DAILY_LIMIT=1)
class AILimitTests(APITestCase):
    def test_daily_limit(self):
        self.client.force_authenticate(User.objects.create_user(username='u', password='x'))
        with patch('ai_features.views.generate_summary', return_value='ok'):
            first = self.client.post('/api/ai/summary/', {'report_text': 'report'})
            second = self.client.post('/api/ai/summary/', {'report_text': 'report'})
        self.assertEqual((first.status_code, second.status_code), (200, 429))
