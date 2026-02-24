"""
Root URL configuration for Multi-Tenant SaaS Platform.
API is versioned under /api/v1/.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/', include([
        path('auth/', include('apps.accounts.urls')),
        path('organizations/', include('apps.organizations.urls')),
        path('projects/', include('apps.projects.urls')),
        path('tasks/', include('apps.tasks.urls')),
    ])),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
