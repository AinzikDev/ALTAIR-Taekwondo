import logging
import re

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def notify_trainer_of_application(application):
    token = getattr(settings, "WHATSAPP_ACCESS_TOKEN", "")
    phone_number_id = getattr(settings, "WHATSAPP_PHONE_NUMBER_ID", "")
    recipient = re.sub(r"\D", "", getattr(settings, "WHATSAPP_TRAINER_TO", ""))
    version = getattr(settings, "WHATSAPP_GRAPH_API_VERSION", "")
    template_name = getattr(settings, "WHATSAPP_TEMPLATE_NAME", "")
    template_language = getattr(settings, "WHATSAPP_TEMPLATE_LANGUAGE", "ru")
    if not (token and phone_number_id and recipient and version and template_name and template_language):
        return False

    site_url = getattr(settings, "PUBLIC_SITE_URL", "http://localhost:5173").rstrip("/")
    created = application.created_at.strftime("%d.%m.%Y %H:%M UTC")
    try:
        response = requests.post(
            f"https://graph.facebook.com/{version}/{phone_number_id}/messages",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": recipient,
                "type": "template",
                "template": {
                    "name": template_name,
                    "language": {"code": template_language},
                    "components": [{
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": f"{application.user.first_name} {application.user.last_name}"},
                            {"type": "text", "text": created},
                            {"type": "text", "text": f"{site_url}/coach/dashboard/"},
                        ],
                    }],
                },
            },
            timeout=5,
        )
        response.raise_for_status()
        return True
    except requests.RequestException:
        logger.exception("WhatsApp registration notification failed", extra={"application_id": application.pk})
        return False
