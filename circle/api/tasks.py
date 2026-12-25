import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

logger = logging.getLogger(__name__)


@shared_task
def send_post_successful_email(post_id, user_email):
    subject = "Post Upload Successful"
    message = f"Your post with ID {post_id} has been successfully uploaded"
    try:
        return send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [user_email])
    except Exception:
        logger.exception("Failed to send post success email for post %s", post_id)
        return 0


def schedule_post_successful_email(post_id, user_email):
    """Queue the success email after the post commits.

    A mail failure is logged and does not fail post creation.
    """
    def _send():
        try:
            send_post_successful_email.delay(str(post_id), user_email)
        except Exception:
            logger.exception("Failed to queue post success email for post %s", post_id)

    transaction.on_commit(_send)
