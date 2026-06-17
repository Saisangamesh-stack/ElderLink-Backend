from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

api_v1 = [
    # Auth
    path("otp/", include("accounts.urls")),
    path("auth/", include("accounts.token_urls")),
    # Resources
    path("users/", include("accounts.user_urls")),
    path("elders/", include("profiles.urls")),
    path("services/", include("catalog.urls")),
    path("bookings/", include("bookings.urls")),
    path("payments/", include("payments.urls")),
    # OpenAPI
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
]
