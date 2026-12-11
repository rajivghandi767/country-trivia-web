from django.urls import path, include
from django.conf.urls.static import static
from django.conf import settings
from django.http import JsonResponse, HttpRequest
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import cache_control
from rest_framework import routers

from trivia.views import (
    AIQuizViewSet,
    CountryViewSet,
    ReportedIssueViewSet,
    TriviaSessionViewSet,
)

# Import health check views
from health_check.views import health_detailed, health_simple


@require_http_methods(["GET"])
@cache_control(max_age=300)
def api_root(request: HttpRequest) -> JsonResponse:
    """
    API Endpoint List
    """
    base_url = request.build_absolute_uri("/")

    return JsonResponse(
        {
            "message": "Country Trivia API",
            "status": "running",
            "version": "1.0",
            "api_url": f"{base_url}api/",
            "endpoints": {
                "api": f"{base_url}api/",
                "health": f"{base_url}health/",
            },
        }
    )


router = routers.DefaultRouter()
router.register("session", TriviaSessionViewSet, basename="session")
router.register("trivia", CountryViewSet, basename="trivia")
router.register("ai-quiz", AIQuizViewSet, basename="ai-quiz")
router.register(r"report-issue", ReportedIssueViewSet, basename="report-issue")

urlpatterns = [
    # Root API Endpoint
    path("", api_root, name="api-root"),
    # API Routes
    path("api/", include(router.urls)),
    # Health Check Endpoints
    path("health/", health_simple, name="health_simple"),
    path("health/detailed/", health_detailed, name="health_detailed"),
    # Third-Party App URLs
    path("", include("django_prometheus.urls")),  # Prometheus Monitoring
]

# Static file serving fallback for development
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
