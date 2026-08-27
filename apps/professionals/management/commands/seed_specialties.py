from django.core.management.base import BaseCommand
from django.db import transaction

from apps.professionals.models import Specialty

# Catalogue de départ affiché sur la page d'accueil.
# `icon` référence un nom géré par templates/components/icon.html.
SPECIALTIES = [
    (
        "Médecin généraliste",
        "stethoscope",
        "Premier recours pour vos symptômes, bilans et suivis de routine.",
    ),
    (
        "Gynécologue",
        "gyneco",
        "Suivi gynécologique, grossesse et santé reproductive.",
    ),
    (
        "Cardiologue",
        "heart-pulse",
        "Cœur, tension et maladies cardiovasculaires.",
    ),
    (
        "Pédiatre",
        "baby",
        "Santé et développement des nourrissons, enfants et adolescents.",
    ),
    (
        "Dermatologue",
        "skin",
        "Peau, cheveux et ongles : acné, eczéma, allergies cutanées.",
    ),
    (
        "Ophtalmologue",
        "eye",
        "Vision, correction optique et maladies des yeux.",
    ),
    (
        "Dentiste",
        "tooth",
        "Soins dentaires, caries, détartrage et prothèses.",
    ),
    (
        "Oto-rhino-laryngologiste",
        "ear",
        "Oreilles, nez et gorge : audition, sinus, voies respiratoires.",
    ),
    (
        "Psychiatre",
        "brain",
        "Santé mentale, anxiété, troubles du sommeil et de l'humeur.",
    ),
    (
        "Orthopédiste",
        "bone",
        "Os, articulations, fractures et traumatismes du sport.",
    ),
    (
        "Pneumologue",
        "lungs",
        "Poumons et respiration : asthme, toux chronique, apnées.",
    ),
    (
        "Gastro-entérologue",
        "stomach",
        "Appareil digestif : estomac, intestins, foie.",
    ),
]


class Command(BaseCommand):
    help = "Crée ou met à jour le catalogue des spécialités médicales."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-icons",
            action="store_true",
            help="Réécrit l'icône et la description des spécialités déjà existantes.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        updated_count = 0

        for order, (name, icon, description) in enumerate(SPECIALTIES, start=1):
            specialty, created = Specialty.objects.get_or_create(
                name=name,
                defaults={"icon": icon, "description": description, "sort_order": order},
            )
            if created:
                created_count += 1
                continue

            fields = []
            # On ne réécrit pas un contenu saisi à la main, sauf demande explicite.
            if options["reset_icons"] or not specialty.icon:
                specialty.icon = icon
                fields.append("icon")
            if options["reset_icons"] or not specialty.description:
                specialty.description = description
                fields.append("description")
            if specialty.sort_order != order:
                specialty.sort_order = order
                fields.append("sort_order")
            if fields:
                specialty.save(update_fields=fields)
                updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"{created_count} spécialité(s) créée(s), {updated_count} mise(s) à jour "
                f"({Specialty.objects.count()} au total)."
            )
        )
