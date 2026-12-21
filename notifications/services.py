from .models import Notification


def notify(*, recipient, actor, kind, target_url, message):
    if recipient is None or (actor is not None and recipient.pk == actor.pk):
        return None
    return Notification.objects.create(
        recipient=recipient,
        actor=actor,
        kind=kind,
        target_url=target_url[:255],
        message=message[:180],
    )
