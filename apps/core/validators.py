import os

from django.core.exceptions import ValidationError

ALLOWED_DOCUMENT_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".docx"}


def validate_document_extension(value):
    ext = os.path.splitext(value.name)[1].lower()
    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise ValidationError(
            "Format de fichier non autorisé. Formats acceptés : PDF, JPG, PNG, DOCX."
        )


def validate_document_size(value, max_mb=10):
    limit = max_mb * 1024 * 1024
    if value.size > limit:
        raise ValidationError(f"Le fichier dépasse la taille maximale autorisée ({max_mb} Mo).")
