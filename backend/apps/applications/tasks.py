from celery import shared_task

from .services import reject_stale_revisions


@shared_task
def reject_stale_revisions_task() -> int:
    return reject_stale_revisions()
