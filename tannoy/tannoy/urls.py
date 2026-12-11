"""
URL configuration for tannoy project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
import re

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from events import views as event_views

urlpatterns = [
    path('', event_views.dashboard, name='dashboard'),
    path('submissions/', event_views.submissions, name='submissions'),
    path('submissions/<int:talk_id>/', event_views.TalkDetailView.as_view(), name='talk-detail'),
    path('settings/', event_views.user_settings, name='user-settings'),
    path('events/', event_views.events, name='events'),
    path('events/<int:event_id>/', event_views.event_detail, name='event-detail'),
    path('events/<int:event_id>/programme/', event_views.programme_builder, name='programme-builder'),
    path('events/<int:event_id>/banners/', event_views.generate_event_banners, name='event-banners'),
    path('events/<int:event_id>/publish/', event_views.publish_event_talks, name='event-publish'),
    path('admin/', admin.site.urls),
    path('api/', include('events.urls')),
]

# Uploaded files are served from MEDIA_ROOT only when DEBUG is on and they are not stored in S3.
# Static assets are served by WhiteNoise.
if settings.DEBUG and not settings.S3_BUCKET:
    urlpatterns += [
        re_path(
            rf"^{re.escape(settings.MEDIA_URL.removeprefix(f'{settings.URL_PREFIX}/'))}(?P<path>.*)$",
            serve,
            {'document_root': settings.MEDIA_ROOT},
        ),
    ]
