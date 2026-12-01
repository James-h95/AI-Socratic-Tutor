from django.contrib import admin
from django.urls import path, re_path

from tutor.api import api
from tutor.views import spa_index

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
    # Everything else is a React route: return index.html and let React handle it.
    re_path(r"^(?!api/|admin/|static/).*$", spa_index),
]
