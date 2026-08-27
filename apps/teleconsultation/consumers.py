from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.utils import timezone


class TeleconsultationConsumer(AsyncJsonWebsocketConsumer):
    """Signalisation WebRTC (offer/answer/ICE) + chat texte pour une session
    de téléconsultation. Un groupe Channels par room_token."""

    async def connect(self):
        user = self.scope["user"]
        self.room_token = self.scope["url_route"]["kwargs"]["room_token"]

        if not user.is_authenticated:
            await self.close(code=4401)
            return

        self.session = await self._get_session(self.room_token)
        if self.session is None or not await self._is_participant(self.session, user):
            await self.close(code=4403)
            return

        self.group_name = f"teleconsultation_{self.room_token}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self._mark_joined(self.session, user)

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        message_type = content.get("type")
        user = self.scope["user"]

        if message_type in {"webrtc.offer", "webrtc.answer", "webrtc.ice_candidate"}:
            await self.channel_layer.group_send(
                self.group_name,
                {"type": message_type.replace(".", "_"), "payload": content.get("payload"), "sender_id": str(user.id)},
            )
        elif message_type == "chat.message":
            text = (content.get("payload") or {}).get("content", "").strip()
            if text:
                message = await self._save_message(self.session, user, text)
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
        elif message_type == "session.ready":
            await self._mark_active(self.session)
            await self.channel_layer.group_send(self.group_name, {"type": "session_ready", "payload": {}})
        elif message_type == "session.end":
            await self._mark_ended(self.session)
            await self.channel_layer.group_send(self.group_name, {"type": "session_end", "payload": {}})

    async def webrtc_offer(self, event):
        if event["sender_id"] != str(self.scope["user"].id):
            await self.send_json({"type": "webrtc.offer", "payload": event["payload"]})

    async def webrtc_answer(self, event):
        if event["sender_id"] != str(self.scope["user"].id):
            await self.send_json({"type": "webrtc.answer", "payload": event["payload"]})

    async def webrtc_ice_candidate(self, event):
        if event["sender_id"] != str(self.scope["user"].id):
            await self.send_json({"type": "webrtc.ice_candidate", "payload": event["payload"]})

    async def chat_message(self, event):
        await self.send_json({"type": "chat.message", "payload": event["payload"]})

    async def session_ready(self, event):
        await self.send_json({"type": "session.ready", "payload": {}})

    async def session_end(self, event):
        await self.send_json({"type": "session.end", "payload": {}})

    @database_sync_to_async
    def _get_session(self, room_token):
        from .models import TeleconsultationSession

        return (
            TeleconsultationSession.objects.select_related("appointment__patient__user", "appointment__professional__user")
            .filter(room_token=room_token)
            .first()
        )

    @database_sync_to_async
    def _is_participant(self, session, user):
        return session.is_participant(user) or user.is_platform_admin

    @database_sync_to_async
    def _save_message(self, session, user, content):
        from .models import TeleconsultationMessage

        return TeleconsultationMessage.objects.create(session=session, sender=user, content=content)

    @database_sync_to_async
    def _mark_joined(self, session, user):
        from .models import TeleconsultationSession

        if user.id == session.appointment.patient.user_id and not session.patient_joined_at:
            session.patient_joined_at = timezone.now()
        elif user.id == session.appointment.professional.user_id and not session.professional_joined_at:
            session.professional_joined_at = timezone.now()
        if session.status == TeleconsultationSession.Status.SCHEDULED:
            session.status = TeleconsultationSession.Status.WAITING
        session.save()

    @database_sync_to_async
    def _mark_active(self, session):
        from .models import TeleconsultationSession

        session.status = TeleconsultationSession.Status.ACTIVE
        if not session.started_at:
            session.started_at = timezone.now()
        session.save(update_fields=["status", "started_at"])

    @database_sync_to_async
    def _mark_ended(self, session):
        from .models import TeleconsultationSession

        session.status = TeleconsultationSession.Status.ENDED
        session.ended_at = timezone.now()
        session.save(update_fields=["status", "ended_at"])
