from django.core.management.base import BaseCommand

from apps.subscriptions.constants import CLINIC_PLAN_FEATURES, PLAN_DEFINITIONS, PROFESSIONAL_PLAN_FEATURES


class Command(BaseCommand):
    help = "Crée ou met à jour les plans d'abonnement par défaut de DokNova (3 plans professionnels + 3 plans établissements)."

    def handle(self, *args, **options):
        from apps.subscriptions.models import SubscriptionPlan

        all_features = {**PROFESSIONAL_PLAN_FEATURES, **CLINIC_PLAN_FEATURES}

        for definition in PLAN_DEFINITIONS:
            features = all_features.get(definition["slug"], [])
            plan, created = SubscriptionPlan.objects.update_or_create(
                slug=definition["slug"],
                defaults={
                    "target": definition["target"],
                    "name": definition["name"],
                    "description": definition["description"],
                    "monthly_price": definition["monthly_price"],
                    "features": features,
                    "is_active": True,
                    "sort_order": definition["sort_order"],
                },
            )
            status = "créé" if created else "mis à jour"
            self.stdout.write(
                self.style.SUCCESS(f"Plan {status} : {plan.name} ({plan.monthly_price} XAF/mois)")
            )

        self.stdout.write(self.style.SUCCESS(f"\n{len(PLAN_DEFINITIONS)} plans d'abonnement configurés avec succès."))
