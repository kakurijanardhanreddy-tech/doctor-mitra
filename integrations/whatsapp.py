"""Official Meta WhatsApp Cloud API."""
import json
import urllib.error
import urllib.request

from django.conf import settings


class Rejected(Exception):
    """Meta refused the message, so it was not sent."""


class Uncertain(Exception):
    """We cannot tell whether the message was sent."""


def is_configured():
    config = settings.WHATSAPP
    return bool(config["enabled"] and config["token"] and config["phone_number_id"])


def send_template(recipient, parameters):
    """Sends the approved template and returns Meta's message ID."""
    config = settings.WHATSAPP
    url = f"https://graph.facebook.com/{config['api_version']}/{config['phone_number_id']}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient.lstrip("+"),
        "type": "template",
        "template": {
            "name": config["template"],
            "language": {"code": config["language"]},
            "components": [{
                "type": "body",
                "parameters": [{"type": "text", "text": value} for value in parameters],
            }],
        },
    }
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {config['token']}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)["messages"][0]["id"]
    except urllib.error.HTTPError as error:
        try:
            detail = json.load(error)["error"]
            text = f"{detail.get('code')}: {detail.get('message')}"
        except (ValueError, KeyError, TypeError):
            text = f"HTTP {error.code}"
        if error.code >= 500:
            raise Uncertain(text) from None
        raise Rejected(text) from None
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        raise Uncertain(f"No clear answer from Meta ({type(error).__name__}).") from None
