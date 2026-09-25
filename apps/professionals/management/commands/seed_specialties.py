from django.core.management.base import BaseCommand
from django.db import transaction

from apps.professionals.models import Specialty, SpecialtyCategory

# Catalogue affiché sur la page d'accueil, organisé en deux catégories de
# premier niveau. `icon` référence un nom géré par templates/components/icon.html.
#
# Une catégorie qui ne contient qu'une seule spécialité (médecin généraliste)
# renvoie directement vers la recherche ; les autres déplient leur liste.
CATEGORIES = [
    {
        "name": "Médecin généraliste",
        "icon": "stethoscope",
        "description": "Premier recours pour vos symptômes, bilans et suivis de routine.",
        "specialties": [
            (
                "Médecin généraliste",
                "stethoscope",
                "Premier recours pour vos symptômes, bilans et suivis de routine.",
            ),
        ],
    },
    {
        "name": "Médecin spécialiste",
        "icon": "heart-pulse",
        "description": "Un praticien formé à un organe, une pathologie ou une tranche d'âge.",
        "specialties": [
            (
                "Allergologue",
                "syringe",
                "Allergies respiratoires, alimentaires et cutanées : tests et désensibilisation.",
            ),
            (
                "Anatomo-pathologiste",
                "microscope",
                "Analyse des prélèvements et biopsies pour établir un diagnostic.",
            ),
            (
                "Anesthésiste-réanimateur",
                "mask",
                "Anesthésie, prise en charge de la douleur et soins intensifs.",
            ),
            (
                "Angiologue",
                "vein",
                "Artères et circulation : varices, phlébite, insuffisance veineuse.",
            ),
            (
                "Cardiologue",
                "heart-pulse",
                "Cœur, tension et maladies cardiovasculaires.",
            ),
            (
                "Chirurgien général",
                "scalpel",
                "Interventions chirurgicales digestives, abdominales et générales.",
            ),
            (
                "Chirurgien plastique et esthétique",
                "scalpel",
                "Reconstruction après accident ou brûlure et chirurgie esthétique.",
            ),
            (
                "Dentiste",
                "tooth",
                "Soins dentaires, caries, détartrage et prothèses.",
            ),
            (
                "Dermatologue",
                "skin",
                "Peau, cheveux et ongles : acné, eczéma, allergies cutanées.",
            ),
            (
                "Diabétologue",
                "thyroid",
                "Diabète : équilibre glycémique, complications et éducation thérapeutique.",
            ),
            (
                "Endocrinologue",
                "thyroid",
                "Hormones, thyroïde et troubles métaboliques.",
            ),
            (
                "Gastro-entérologue",
                "stomach",
                "Appareil digestif : estomac, intestins, foie.",
            ),
            (
                "Généticien",
                "dna",
                "Maladies héréditaires, conseil génétique et dépistage familial.",
            ),
            (
                "Gériatre",
                "users",
                "Santé des personnes âgées : autonomie, mémoire, polypathologies.",
            ),
            (
                "Gynécologue",
                "gyneco",
                "Suivi gynécologique, grossesse et santé reproductive.",
            ),
            (
                "Hématologue",
                "blood-drop",
                "Sang et moelle osseuse : anémies, drépanocytose, coagulation.",
            ),
            (
                "Hépatologue",
                "stomach",
                "Foie et voies biliaires : hépatites, cirrhose, stéatose.",
            ),
            (
                "Immunologue",
                "shield",
                "Déficits immunitaires et maladies auto-immunes.",
            ),
            (
                "Infectiologue",
                "virus",
                "Infections bactériennes, virales et parasitaires : paludisme, VIH, tuberculose.",
            ),
            (
                "Médecin biologiste",
                "microscope",
                "Analyses de laboratoire et interprétation des bilans biologiques.",
            ),
            (
                "Médecin du sport",
                "activity",
                "Traumatismes sportifs, aptitude à l'effort et récupération.",
            ),
            (
                "Médecin du travail",
                "clipboard",
                "Aptitude au poste, prévention et santé au travail.",
            ),
            (
                "Médecin interniste",
                "stethoscope",
                "Maladies systémiques complexes et diagnostics difficiles.",
            ),
            (
                "Médecin urgentiste",
                "alert-circle",
                "Urgences vitales, traumatismes et détresses aiguës.",
            ),
            (
                "Néphrologue",
                "kidney",
                "Reins : insuffisance rénale, dialyse, hypertension rénale.",
            ),
            (
                "Neurochirurgien",
                "brain",
                "Chirurgie du cerveau, de la moelle épinière et des nerfs.",
            ),
            (
                "Neurologue",
                "nerve",
                "Cerveau et système nerveux : migraines, épilepsie, AVC.",
            ),
            (
                "Nutritionniste",
                "apple",
                "Équilibre alimentaire, surpoids, dénutrition et régimes médicaux.",
            ),
            (
                "Oncologue",
                "ribbon",
                "Dépistage, traitement et suivi des cancers.",
            ),
            (
                "Ophtalmologue",
                "eye",
                "Vision, correction optique et maladies des yeux.",
            ),
            (
                "Orthopédiste",
                "bone",
                "Os, articulations, fractures et traumatismes du sport.",
            ),
            (
                "Oto-rhino-laryngologiste",
                "ear",
                "Oreilles, nez et gorge : audition, sinus, voies respiratoires.",
            ),
            (
                "Pédiatre",
                "baby",
                "Santé et développement des nourrissons, enfants et adolescents.",
            ),
            (
                "Phlébologue",
                "vein",
                "Maladies des veines : varices, ulcères veineux, sclérothérapie.",
            ),
            (
                "Pneumologue",
                "lungs",
                "Poumons et respiration : asthme, toux chronique, apnées.",
            ),
            (
                "Psychiatre",
                "brain",
                "Santé mentale, anxiété, troubles du sommeil et de l'humeur.",
            ),
            (
                "Radiologue",
                "x-ray",
                "Imagerie médicale : radiographie, échographie, scanner, IRM.",
            ),
            (
                "Rhumatologue",
                "joint",
                "Articulations, dos, arthrose, arthrite et ostéoporose.",
            ),
            (
                "Sexologue",
                "heart",
                "Santé sexuelle, troubles du désir et de la fonction sexuelle.",
            ),
            (
                "Urologue",
                "kidney",
                "Voies urinaires et appareil génital masculin : prostate, calculs.",
            ),
        ],
    },
]


class Command(BaseCommand):
    help = "Crée ou met à jour le catalogue des catégories et spécialités médicales."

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

        for category_order, group in enumerate(CATEGORIES, start=1):
            category, _ = SpecialtyCategory.objects.get_or_create(
                name=group["name"],
                defaults={
                    "icon": group["icon"],
                    "description": group["description"],
                    "sort_order": category_order,
                },
            )
            fields = []
            if options["reset_icons"] or not category.icon:
                category.icon = group["icon"]
                fields.append("icon")
            if options["reset_icons"] or not category.description:
                category.description = group["description"]
                fields.append("description")
            if category.sort_order != category_order:
                category.sort_order = category_order
                fields.append("sort_order")
            if fields:
                category.save(update_fields=fields)

            for order, (name, icon, description) in enumerate(group["specialties"], start=1):
                specialty, created = Specialty.objects.get_or_create(
                    name=name,
                    defaults={
                        "icon": icon,
                        "description": description,
                        "sort_order": order,
                        "category": category,
                    },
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
                # Le rattachement est structurel : il est toujours réaligné sur
                # le catalogue, contrairement à l'icône et à la description.
                if specialty.category_id != category.pk:
                    specialty.category = category
                    fields.append("category")
                if fields:
                    specialty.save(update_fields=fields)
                    updated_count += 1

        orphans = Specialty.objects.filter(category__isnull=True).count()

        self.stdout.write(
            self.style.SUCCESS(
                f"{created_count} spécialité(s) créée(s), {updated_count} mise(s) à jour "
                f"({Specialty.objects.count()} au total, "
                f"{SpecialtyCategory.objects.count()} catégorie(s))."
            )
        )
        if orphans:
            self.stdout.write(
                self.style.WARNING(
                    f"{orphans} spécialité(s) hors catalogue sans catégorie : "
                    "elles s'affichent dans « Autres spécialités » sur l'accueil."
                )
            )
