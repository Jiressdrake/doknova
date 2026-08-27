from apps.messaging.routing import websocket_urlpatterns as messaging_ws
from apps.notifications.routing import websocket_urlpatterns as notifications_ws
from apps.teleconsultation.routing import websocket_urlpatterns as teleconsultation_ws

websocket_urlpatterns = notifications_ws + teleconsultation_ws + messaging_ws
