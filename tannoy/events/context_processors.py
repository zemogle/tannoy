from .models import UserProfile


def theme(request):
    """Vanilla dark theme unless the signed-in user has chosen light."""
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated:
        profile = UserProfile.objects.filter(user=user).only('theme').first()
        if profile is not None and profile.theme == UserProfile.Theme.LIGHT:
            return {'theme_class': 'is-light'}
    return {'theme_class': 'is-dark'}
