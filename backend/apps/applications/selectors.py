from .models import Application


def visible_applications(user):
    queryset = Application.objects.select_related(
        "applicant", "organization", "operator"
    ).prefetch_related("history", "documents")
    if user.role == "applicant":
        return queryset.filter(applicant=user)
    return queryset.exclude(status=Application.Status.DRAFT)
