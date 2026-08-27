from django.urls import re_path

from .consumers import TeleconsultationConsumer

websocket_urlpatterns = [
    re_path(r"^ws/teleconsultation/(?P<room_token>[0-9a-f-]+)/$", TeleconsultationConsumer.as_asgi()),
]
