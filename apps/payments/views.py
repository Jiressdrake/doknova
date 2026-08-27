import json

from django.http import HttpResponse, JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator


@method_decorator(csrf_exempt, name="dispatch")
class StubWebhookView(View):
    def post(self, request):
        return HttpResponse(status=200)


@method_decorator(csrf_exempt, name="dispatch")
class StripeWebhookView(View):
    def post(self, request):
        try:
            json.loads(request.body or b"{}")
        except ValueError:
            return JsonResponse({"error": "invalid payload"}, status=400)
        return HttpResponse(status=200)
