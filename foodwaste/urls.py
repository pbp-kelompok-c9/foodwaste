
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve
from django.views.generic import TemplateView

from discovery_dashboard.views import discovery


urlpatterns = [
    path('api/events/', include('event_management.api_urls')),
    path('admin/', admin.site.urls),

    path('', discovery, name='main_landing'),
    path('api/management/', include('food_waste_management.api_urls')),

    path(
        'privacy/',
        TemplateView.as_view(template_name='privacy.html'),
        name='privacy'
    ),

    path(
        'terms/',
        TemplateView.as_view(template_name='terms.html'),
        name='terms'
    ),

    path('', include('authentication.urls')),
    path('api/auth/', include('authentication.api_urls')),
    path('management/', include('food_waste_management.urls')),
    path('events/', include('event_management.urls')),
    path('reporting/', include('food_waste_reporting.urls')),
    path('', include('discovery_dashboard.urls')),
    path("api/", include("food_waste_reporting.api_urls")),
]


if settings.GOOGLE_LOGIN_ENABLED:
    urlpatterns += [
        path('accounts/', include('allauth.urls'))
    ]


if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
elif not settings.USE_CLOUDINARY:
    # Cadangan di PWS bila Cloudinary belum diatur: tanpa ini /media/ selalu 404
    # karena static() hanya aktif saat DEBUG.
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    ]
