import datetime
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Event, Speaker, Talk

IMMEDIATE_TASKS = {'default': {'BACKEND': 'django.tasks.backends.immediate.ImmediateBackend'}}


@override_settings(TASKS=IMMEDIATE_TASKS)
class GenerateEventBannersTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        override = override_settings(MEDIA_ROOT=self.media.name)
        override.enable()
        self.addCleanup(override.disable)

        self.event = Event.objects.create(
            name='Queue Summit', code='Q1',
            start_date=datetime.date(2026, 12, 1), end_date=datetime.date(2026, 12, 1),
        )
        speaker = Speaker.objects.create(name='Sam Ray', affiliation='Canonical')
        self.accepted = Talk.objects.create(
            title='Accepted talk', event=self.event, speaker=speaker, status='accepted',
        )
        self.pending = Talk.objects.create(
            title='Pending talk', event=self.event, speaker=speaker, status='pending',
        )
        self.url = reverse('event-banners', args=[self.event.pk])
        get_user_model().objects.create_superuser('admin', 'a@example.com', 'pw')
        self.client.force_login(get_user_model().objects.get(username='admin'))

    def test_ticked_accepted_talks_get_banners(self):
        response = self.client.post(self.url, {'talk_ids': [self.accepted.pk, self.pending.pk]})
        self.assertRedirects(response, reverse('event-detail', args=[self.event.pk]))
        self.accepted.refresh_from_db()
        self.pending.refresh_from_db()
        self.assertTrue(self.accepted.banner)
        self.assertFalse(self.pending.banner)
        self.assertTrue((Path(self.media.name) / 'banners' / f'talk-{self.accepted.pk}.png').exists())

    def test_nothing_ticked_shows_an_error(self):
        response = self.client.post(self.url, {}, follow=True)
        self.assertContains(response, 'Tick at least one accepted talk')
        self.accepted.refresh_from_db()
        self.assertFalse(self.accepted.banner)

    def test_talks_from_other_events_are_ignored(self):
        other = Event.objects.create(
            name='Other', code='O1', start_date=datetime.date(2026, 12, 9), end_date=datetime.date(2026, 12, 9),
        )
        foreign = Talk.objects.create(
            title='Foreign', event=other, speaker=self.accepted.speaker, status='accepted',
        )
        self.client.post(self.url, {'talk_ids': [foreign.pk]})
        foreign.refresh_from_db()
        self.assertFalse(foreign.banner)

    def test_endpoint_requires_staff_and_post(self):
        self.client.logout()
        self.assertEqual(self.client.post(self.url, {'talk_ids': [self.accepted.pk]}).status_code, 302)
        self.client.force_login(get_user_model().objects.get(username='admin'))
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_event_page_has_checkboxes_only_for_accepted_talks(self):
        html = self.client.get(reverse('event-detail', args=[self.event.pk])).content.decode()
        self.assertIn(f'name="talk_ids" value="{self.accepted.pk}"', html)
        pending_box = f'<input type="checkbox" name="talk_ids" value="{self.pending.pk}" aria-label="Select Pending talk" disabled>'
        self.assertIn(pending_box, html)
        self.assertIn('Generate speaker banners', html)


class TalkBannerImageTests(TestCase):
    def setUp(self):
        event = Event.objects.create(
            name='Image Summit', code='I1', start_date=datetime.date(2026, 12, 1), end_date=datetime.date(2026, 12, 1),
        )
        self.talk = Talk.objects.create(
            title='Imaged talk', event=event, speaker=Speaker.objects.create(name='Ivy Ng'), status='accepted',
        )
        get_user_model().objects.create_superuser('admin', 'a@example.com', 'pw')
        self.client.force_login(get_user_model().objects.get(username='admin'))
        self.url = reverse('talk-detail', args=[self.talk.pk])

    def test_banner_image_is_shown_below_the_scheduling_notice(self):
        self.talk.banner.name = 'banners/talk-test.png'
        self.talk.save()
        html = self.client.get(self.url).content.decode()
        self.assertIn('alt="Speaker banner for Imaged talk"', html)
        self.assertLess(html.index('Scheduled for Image Summit'), html.index('alt="Speaker banner for Imaged talk"'))

    def test_no_image_without_a_banner(self):
        html = self.client.get(self.url).content.decode()
        self.assertNotIn('Speaker banner for', html)


class BannerReplacementTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        override = override_settings(MEDIA_ROOT=self.media.name)
        override.enable()
        self.addCleanup(override.disable)
        event = Event.objects.create(
            name='Replace Summit', code='R1', start_date=datetime.date(2026, 12, 1), end_date=datetime.date(2026, 12, 1),
        )
        self.talk = Talk.objects.create(
            title='Replaced talk', event=event, speaker=Speaker.objects.create(name='Rae Quinn'), status='accepted',
        )
        self.banners = Path(self.media.name) / 'banners'
        self.banners.mkdir()

    def test_new_banner_replaces_all_earlier_files_for_the_talk(self):
        for leftover in (f'talk-{self.talk.pk}.png', f'talk-{self.talk.pk}_AbC123.png'):
            (self.banners / leftover).write_bytes(b'old')
        (self.banners / f'talk-{self.talk.pk}0.png').write_bytes(b'other talk')

        self.talk.store_banner()
        self.talk.refresh_from_db()

        self.assertEqual(self.talk.banner.name, f'banners/talk-{self.talk.pk}.png')
        remaining = sorted(path.name for path in self.banners.iterdir())
        self.assertEqual(remaining, sorted([f'talk-{self.talk.pk}.png', f'talk-{self.talk.pk}0.png']))
        self.assertNotEqual((self.banners / f'talk-{self.talk.pk}.png').read_bytes(), b'old')


class _FakePublishClient:
    def __init__(self):
        self.created = []

    def resolve_category(self, reference):
        return 5, 'ubuntu-summit'

    def get_topic(self, topic_id):
        return None

    def find_topic_by_title(self, slug, category_id, title):
        return None

    def create_topic(self, category_id, title, raw, author_username):
        self.created.append({'author': author_username, 'title': title})
        return 777

    def update_topic(self, topic_id, title, raw, author_username=None):
        pass


class PublishSelectedTalksTests(TestCase):
    def setUp(self):
        event = Event.objects.create(
            name='Publish Summit', code='P9', start_date=datetime.date(2026, 12, 1), end_date=datetime.date(2026, 12, 1),
        )
        self.speaker = Speaker.objects.create(name='Pia Vance', username='piavance')
        self.accepted = Talk.objects.create(title='Ready talk', event=event, speaker=self.speaker, status='accepted')
        self.pending = Talk.objects.create(title='Waiting talk', event=event, speaker=self.speaker, status='pending')
        self.url = reverse('event-publish', args=[event.pk])
        get_user_model().objects.create_superuser('admin', 'a@example.com', 'pw')
        self.client.force_login(get_user_model().objects.get(username='admin'))

    def test_selected_accepted_talks_are_published(self):
        from unittest import mock

        fake = _FakePublishClient()
        with override_settings(TASKS=IMMEDIATE_TASKS), mock.patch(
            'events.models.client_from_settings', return_value=(fake, 'ubuntu-summit'),
        ):
            self.client.post(self.url, {'talk_ids': [self.accepted.pk, self.pending.pk]})
        self.accepted.refresh_from_db()
        self.pending.refresh_from_db()
        self.assertTrue(self.accepted.published)
        self.assertIsNotNone(self.accepted.published_topic_id)
        self.assertFalse(self.pending.published)
        self.assertEqual(fake.created[0]['author'], 'piavance')

    def test_publish_button_is_on_the_event_page(self):
        html = self.client.get(reverse('event-detail', args=[self.accepted.event.pk])).content.decode()
        self.assertIn(f'formaction="{self.url}"', html)
