from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.utils import timezone


class ConversationConsumer(AsyncJsonWebsocketConsumer):
    """Chat texte + signalisation WebRTC audio (appel vocal, sans vidéo) pour
    une conversation patient↔professionnel. Même patron que
    apps.teleconsultation.consumers.TeleconsultationConsumer, mais la
    conversation n'est pas liée à un rendez-vous précis."""

    async def connect(self):
        user = self.scope["user"]
        self.conversation_id = self.scope["url_route"]["kwargs"]["conversation_id"]

        if not user.is_authenticated:
            await self.close(code=4401)
            return

        self.conversation = await self._get_conversation(self.conversation_id)
        if self.conversation is None or not await self._is_participant(self.conversation, user):
            await self.close(code=4403)
            return

        self.group_name = f"conversation_{self.conversation_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        message_type = content.get("type")
        user = self.scope["user"]

        if message_type == "chat.message":
            text = (content.get("payload") or {}).get("content", "").strip()
            if text:
                message = await self._save_message(self.conversation, user, text)
                await self.channel_layer.group_send(
                    self.group_name,
                    {
                        "type": "chat_message",
                        "payload": {
                            "content": message.content,
                            "sender_id": str(user.id),
                            "sender_name": user.get_full_name() or user.email,
                            "created_at": message.created_at.isoformat(),
                        },
                    },
                )
        elif message_type in {"webrtc.offer", "webrtc.answer", "webrtc.ice_candidate"}:
            await self.channel_layer.group_send(
                self.group_name,
                {"type": message_type.replace(".", "_"), "payload": content.get("payload"), "sender_id": str(user.id)},
            )
        elif message_type == "call.ring":
            room_token = await self._start_call(self.conversation, user)
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "call_ring",
                    "payload": {
                        "room_token": str(room_token),
                        "caller_id": str(user.id),
                        "caller_name": user.get_full_name() or user.email,
                    },
                    "sender_id": str(user.id),
                },
            )
        elif message_type in {"call.accept", "call.decline", "call.end"}:
            event_type = message_type.replace(".", "_")
            room_token = (content.get("payload") or {}).get("room_token")
            if message_type == "call.accept":
                await self._update_call_status(room_token, "ACTIVE")
            elif message_type == "call.decline":
                await self._update_call_status(room_token, "MISSED")
            elif message_type == "call.end":
                await self._update_call_status(room_token, "ENDED")
            await self.channel_layer.group_send(
                self.group_name,
                {"type": event_type, "payload": content.get("payload"), "sender_id": str(user.id)},
            )

    async def chat_message(self, event):
        await self.send_json({"type": "chat.message", "payload": event["payload"]})

    async def webrtc_offer(self, event):
        if event["sender_id"] != str(self.scope["user"].id):
            await self.send_json({"type": "webrtc.offer", "payload": event["payload"]})

    async def webrtc_answer(self, event):
        if event["sender_id"] != str(self.scope["user"].id):
            await self.send_json({"type": "webrtc.answer", "payload": event["payload"]})

    async def webrtc_ice_candidate(self, event):
        if event["sender_id"] != str(self.scope["user"].id):
            await self.send_json({"type": "webrtc.ice_candidate", "payload": event["payload"]})

    async def call_ring(self, event):
        # Contrairement aux autres relais, on n'exclut PAS l'émetteur : l'appelant
        # a lui aussi besoin du room_token généré côté serveur pour pouvoir
        # démarrer sa connexion WebRTC une fois l'appel accepté. Le JS distingue
        # "mon propre appel sortant" d'un "appel entrant" via caller_id.
        await self.send_json({"type": "call.ring", "payload": event["payload"]})

    async def call_accept(self, event):
        if event["sender_id"] != str(self.scope["user"].id):
            await self.send_json({"type": "call.accept", "payload": event["payload"]})

    async def call_decline(self, event):
        if event["sender_id"] != str(self.scope["user"].id):
            await self.send_json({"type": "call.decline", "payload": event["payload"]})

    async def call_end(self, event):
        await self.send_json({"type": "call.end", "payload": event["payload"]})

    @database_sync_to_async
    def _get_conversation(self, conversation_id):
        from .models import Conversation

        return (
            Conversation.objects.select_related("patient__user", "professional__user")
            .filter(id=conversation_id)
            .first()
        )

    @database_sync_to_async
    def _is_participant(self, conversation, user):
        return conversation.is_participant(user) or user.is_platform_admin

    @database_sync_to_async
    def _save_message(self, conversation, user, content):
        from .services import send_message

        return send_message(conversation, user, content)

    @database_sync_to_async
    def _start_call(self, conversation, user):
        from .models import CallSession

        call = CallSession.objects.create(conversation=conversation, initiator=user)
        return call.room_token

    @database_sync_to_async
    def _update_call_status(self, room_token, status):
        from .models import CallSession

        if not room_token:
            return
        update_fields = {"status": status}
        if status == "ACTIVE":
            update_fields["started_at"] = timezone.now()
        elif status in {"ENDED", "MISSED"}:
            update_fields["ended_at"] = timezone.now()
        CallSession.objects.filter(room_token=room_token).update(**update_fields)
