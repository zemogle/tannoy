from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import UserProfile


class UserSettingsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser('admin', 'a@example.com', 'pw')
        self.client.force_login(self.user)
        self.url = reverse('user-settings')

    def test_default_theme_is_dark(self):
        html = self.client.get(reverse('events')).content.decode()
        self.assertIn('<body class="is-dark">', html)

    def test_light_theme_is_applied_after_saving(self):
        self.client.post(self.url, {'theme': 'light', 'discourse_username': 'zemogle', 'discourse_token': ''})
        html = self.client.get(reverse('events')).content.decode()
        self.assertIn('<body class="is-light">', html)

    def test_settings_are_saved_to_the_profile(self):
        self.client.post(self.url, {'theme': 'light', 'discourse_username': 'zemogle', 'discourse_token': 'tok-123'})
        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(profile.theme, 'light')
        self.assertEqual(profile.discourse_username, 'zemogle')
        self.assertEqual(profile.discourse_token, 'tok-123')

    def test_blank_token_keeps_the_existing_token(self):
        UserProfile.objects.create(user=self.user, discourse_token='original')
        self.client.post(self.url, {'theme': 'dark', 'discourse_username': 'zemogle', 'discourse_token': ''})
        self.assertEqual(UserProfile.objects.get(user=self.user).discourse_token, 'original')

    def test_token_is_not_shown_on_the_page(self):
        UserProfile.objects.create(user=self.user, discourse_token='secret-value')
        html = self.client.get(self.url).content.decode()
        self.assertNotIn('secret-value', html)

    def test_settings_page_requires_staff(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_theme_is_per_user(self):
        UserProfile.objects.create(user=self.user, theme='light')
        other = get_user_model().objects.create_superuser('other', 'o@example.com', 'pw')
        self.client.force_login(other)
        html = self.client.get(reverse('events')).content.decode()
        self.assertIn('<body class="is-dark">', html)


class MediaRouteTests(TestCase):
    def test_media_urls_are_not_served_without_debug(self):
        from django.urls import Resolver404, resolve

        with self.assertRaises(Resolver404):
            resolve('/media/speakers/a.png')
