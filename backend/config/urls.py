from django.contrib import admin
from django.urls import path, include

api_patterns = [
    path("api/accounts/", include("apps.accounts.urls")),
    path("api/households/", include("apps.households.urls")),
    path("api/expenses/", include("apps.expenses.urls")),
    path("api/receipts/", include("apps.receipts.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
] + api_patterns

# Uploaded receipts are not served from MEDIA_URL. They are downloaded through
# the authenticated /api/receipts/<id>/file/ endpoint, which checks household membership.
