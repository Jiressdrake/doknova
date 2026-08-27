from django.core.management.base import BaseCommand
from django_celery_beat.models import IntervalSchedule, PeriodicTask

PERIODIC_TASKS = [
    {
        "name": "Rappels de rendez-vous — J-1",
        "task": "apps.appointments.tasks.send_due_reminders_24h",
        "every": 15,
        "period": IntervalSchedule.MINUTES,
    },
    {
        "name": "Rappels de rendez-vous — H-1",
        "task": "apps.appointments.tasks.send_due_reminders_1h",
        "every": 5,
        "period": IntervalSchedule.MINUTES,
    },
    {
        "name": "Marquage des absences (no-show)",
        "task": "apps.appointments.tasks.mark_no_shows",
        "every": 1,
        "period": IntervalSchedule.HOURS,
    },
    {
        "name": "Nettoyage des rendez-vous en attente expirés",
        "task": "apps.appointments.tasks.cleanup_expired_pending_appointments",
        "every": 10,
        "period": IntervalSchedule.MINUTES,
    },
    {
        "name": "Envoi des notifications programmées",
        "task": "apps.notifications.tasks.dispatch_due_scheduled_notifications",
        "every": 5,
        "period": IntervalSchedule.MINUTES,
    },
    {
        "name": "Notification d'expiration d'abonnement (7 jours avant)",
        "task": "apps.subscriptions.tasks.notify_expiring_subscriptions",
        "every": 1,
        "period": IntervalSchedule.HOURS,
    },
    {
        "name": "Désactivation des abonnements expirés",
        "task": "apps.subscriptions.tasks.deactivate_expired_subscriptions",
        "every": 1,
        "period": IntervalSchedule.HOURS,
    },
]


class Command(BaseCommand):
    help = "Crée ou met à jour les tâches planifiées Celery beat (django-celery-beat) nécessaires à la plateforme."

    def handle(self, *args, **options):
        for entry in PERIODIC_TASKS:
            schedule, _ = IntervalSchedule.objects.get_or_create(every=entry["every"], period=entry["period"])
            task, created = PeriodicTask.objects.update_or_create(
                name=entry["name"],
                defaults={"task": entry["task"], "interval": schedule, "enabled": True},
            )
            status = "créée" if created else "mise à jour"
            self.stdout.write(self.style.SUCCESS(f"Tâche {status} : {entry['name']}"))
