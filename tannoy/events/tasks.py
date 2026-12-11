import logging

from django.core.exceptions import ValidationError
from django.tasks import task

from .models import Status, Talk

logger = logging.getLogger(__name__)


@task
def generate_talk_banners(talk_ids):
    """Generate and store the speaker banner for each accepted talk. Safe to repeat."""
    generated = 0
    for talk in Talk.objects.filter(pk__in=talk_ids, status=Status.ACCEPTED):
        talk.store_banner()
        generated += 1
    return generated


@task
def publish_talks(talk_ids):
    """Publish each accepted talk to Discourse. A talk that fails is logged and skipped."""
    published, failed = 0, 0
    for talk in Talk.objects.filter(pk__in=talk_ids, status=Status.ACCEPTED).select_related('speaker'):
        try:
            talk.publish()
        except (ValueError, OSError, ValidationError) as error:
            failed += 1
            logger.warning('Could not publish talk %s to Discourse: %s', talk.pk, error)
        else:
            published += 1
    return {'published': published, 'failed': failed}
