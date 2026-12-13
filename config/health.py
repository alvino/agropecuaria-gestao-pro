
from django.db import connection
from django.db.utils import DatabaseError

from django.http import JsonResponse

from django.views.decorators.http import require_GET

from django.views.decorators.cache import never_cache


@require_GET
@never_cache
def health(request):

    try:

        with connection.cursor() as cursor:

            cursor.execute("SELECT 1")

            cursor.fetchone()

    except DatabaseError:

        return JsonResponse(
            {"status": "indisponivel"},
            status=503,
        )

    return JsonResponse(
        {"status": "ok"},
        status=200,
    )

