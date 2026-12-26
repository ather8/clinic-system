from django.conf import settings
from django.db.models import F
from django.utils import timezone

from .models import AIUsage


def _take(user, limit):
    day = timezone.now().date()
    row = AIUsage.objects.filter(user=user, day=day).first() or AIUsage.objects.create(user=user, day=day)
    return AIUsage.objects.filter(pk=row.pk, count__lt=limit).update(count=F('count') + 1) == 1


def allow_ai_request(user) -> bool:
    """Count one request against the user's and the site's daily limits."""
    return _take(user, settings.AI_DAILY_LIMIT) and _take(None, settings.AI_GLOBAL_DAILY_LIMIT)
