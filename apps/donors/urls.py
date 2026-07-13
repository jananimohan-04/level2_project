from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"", views.DonorViewSet, basename="donor")

urlpatterns = [
    path("export/", views.export_csv, name="donor-export"),
    path("", include(router.urls)),
]
