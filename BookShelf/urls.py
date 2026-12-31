"""BookShelf URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/3.0/topics/http/urls/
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
from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView

from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),

    # JSON API for the Flutter app
    path('api/', include('api.urls', namespace='api')),

    # The web app for desktop browsers (phones and tablets use the Flutter app).
    path('', include('web.urls', namespace='web')),

    # Old website pages now open their new web-app equivalents.
    path('home/', RedirectView.as_view(pattern_name='web:dashboard')),
    path('profile/<int:pid>/home/', RedirectView.as_view(url='/library/')),
    path('profile/<int:pid>/Ppaperhome/', RedirectView.as_view(url='/library/papers/')),
    path('profile/<int:pid>/search/', RedirectView.as_view(url='/library/', query_string=True)),
    path('myshelf/<int:pid>/', RedirectView.as_view(url='/library/shelf/')),
    path('books/<str:grade>/<int:pid>/', RedirectView.as_view(url='/library/?grade=%(grade)s')),
    path('book/<int:pid>/<int:item_id>/', RedirectView.as_view(url='/library/books/%(item_id)s/')),
    path('user/sign-in/', RedirectView.as_view(pattern_name='web:signin', query_string=True)),
    path('user/sign-up/', RedirectView.as_view(pattern_name='web:signup')),
    path('user/sign-out/', RedirectView.as_view(pattern_name='web:signout')),
    path('user/userauths/profilelist/', RedirectView.as_view(pattern_name='web:profiles')),
    path('user/profile/create/', RedirectView.as_view(pattern_name='web:profile_new')),
    path('payments/subscription-plans/', RedirectView.as_view(pattern_name='web:plans')),
    path('payments/select-plans/', RedirectView.as_view(pattern_name='web:plans')),

    path('user/', RedirectView.as_view(pattern_name='web:profiles')),
    path('payments/', RedirectView.as_view(pattern_name='web:plans')),

    # Social sign-in (Google, Microsoft, Apple).
    path('accounts/password/reset/', RedirectView.as_view(pattern_name='web:password_forgot')),
    # every new account goes through our sign-up page, where the terms are accepted
    # the only password sign-in page is ours, which limits wrong tries
    path('accounts/login/', RedirectView.as_view(pattern_name='web:signin', query_string=True)),
    path('accounts/signup/', RedirectView.as_view(pattern_name='web:signup')),
    path('accounts/social/signup/', RedirectView.as_view(pattern_name='web:signup')),
    path('accounts/', include('allauth.urls')),

    # The old library, settings, payments and chat pages were replaced by the web app
    # and are no longer served: some skipped the subscription and ownership checks.
]
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)