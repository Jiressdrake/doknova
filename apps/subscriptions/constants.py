FEATURES = {
    "agenda": "Agenda",
    "appointments": "Prise de rendez-vous",
    "email_notifications": "Notifications email",
    "availability_management": "Gestion des disponibilités",
    "sms_reminders": "Rappels SMS",
    "teleconsultation": "Téléconsultation audio/vidéo",
    "advanced_stats": "Statistiques avancées",
    "advanced_calendar": "Calendrier avancé",
    "multiple_clinics": "Plusieurs cabinets",
    "assistants": "Assistants / personnel",
    "detailed_reports": "Rapports détaillés",
    "data_export": "Export de données",
    "customization": "Personnalisation du profil",
    "priority_support": "Support prioritaire",
}

FALLBACK_FEATURES = frozenset(
    ["agenda", "appointments", "email_notifications"]
)

PROFESSIONAL_PLAN_FEATURES = {
    "starter-pro": ["agenda", "appointments", "email_notifications", "availability_management"],
    "professional-pro": [
        "agenda", "appointments", "email_notifications", "availability_management",
        "sms_reminders", "teleconsultation", "advanced_stats", "advanced_calendar",
    ],
    "premium-pro": [
        "agenda", "appointments", "email_notifications", "availability_management",
        "sms_reminders", "teleconsultation", "advanced_stats", "advanced_calendar",
        "multiple_clinics", "assistants", "detailed_reports", "data_export",
        "customization", "priority_support",
    ],
}

CLINIC_PLAN_FEATURES = {
    "starter-clinic": ["agenda", "appointments", "email_notifications", "availability_management"],
    "professional-clinic": [
        "agenda", "appointments", "email_notifications", "availability_management",
        "sms_reminders", "teleconsultation", "advanced_stats", "advanced_calendar",
    ],
    "premium-clinic": [
        "agenda", "appointments", "email_notifications", "availability_management",
        "sms_reminders", "teleconsultation", "advanced_stats", "advanced_calendar",
        "multiple_clinics", "assistants", "detailed_reports", "data_export",
        "customization", "priority_support",
    ],
}

TRIAL_PLAN_SLUG_PROFESSIONAL = "professional-pro"
TRIAL_PLAN_SLUG_CLINIC = "professional-clinic"
TRIAL_DURATION_DAYS = 14

PLAN_DEFINITIONS = [
    {
        "slug": "starter-pro",
        "target": "PROFESSIONAL",
        "name": "Starter",
        "description": "L'essentiel pour démarrer : agenda, rendez-vous et profil en ligne.",
        "monthly_price": 5000,
        "sort_order": 1,
    },
    {
        "slug": "professional-pro",
        "target": "PROFESSIONAL",
        "name": "Professional",
        "description": "Tout Starter + téléconsultation, rappels SMS et statistiques.",
        "monthly_price": 15000,
        "sort_order": 2,
    },
    {
        "slug": "premium-pro",
        "target": "PROFESSIONAL",
        "name": "Premium",
        "description": "Suite complète : rapports, export, support prioritaire et personnalisation.",
        "monthly_price": 30000,
        "sort_order": 3,
    },
    {
        "slug": "starter-clinic",
        "target": "CLINIC",
        "name": "Starter Établissement",
        "description": "Planning d'équipe et agenda central pour votre structure.",
        "monthly_price": 20000,
        "sort_order": 4,
    },
    {
        "slug": "professional-clinic",
        "target": "CLINIC",
        "name": "Professional Établissement",
        "description": "Tout Starter + téléconsultation, SMS et statistiques pour votre équipe.",
        "monthly_price": 50000,
        "sort_order": 5,
    },
    {
        "slug": "premium-clinic",
        "target": "CLINIC",
        "name": "Premium Établissement",
        "description": "Suite intégrale pour hôpitaux et grandes structures.",
        "monthly_price": 100000,
        "sort_order": 6,
    },
]
