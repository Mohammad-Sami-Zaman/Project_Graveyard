
from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.views.static import serve


urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('Graveyard_App.urls')),
    
]


# booking_documents is private, so it is left out on purpose
urlpatterns += [
    re_path(
        rf'^media/{folder}/(?P<path>[^/]+)$',
        serve,
        {'document_root': settings.MEDIA_ROOT / folder},
    )
    for folder in ('deceased_photos', 'grave_qr_codes', 'maintenance_requests')
]
