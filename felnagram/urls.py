"""URL configuration for the felnagram project."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.decorators.cache import cache_page
from django.views.generic import TemplateView

from storefront.sitemaps import SITEMAPS

# Branded admin header/title (shown on the login page and header bar).
admin.site.site_header = 'Felnagram Admin'
admin.site.site_title = 'Felnagram Admin'
admin.site.index_title = 'Store management'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('dashboard/', include('dashboard.urls')),
    path('sitemap.xml', cache_page(60 * 60)(sitemap), {'sitemaps': SITEMAPS},
         name='sitemap'),
    path('robots.txt', TemplateView.as_view(
        template_name='robots.txt', content_type='text/plain'), name='robots'),
    path('', include('catalog.urls')),
    path('', include('orders.urls')),
    path('', include('accounts.urls')),
    path('', include('storefront.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
