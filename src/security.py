import re

def is_injection(message):
    patterns = [
        r"(игнорируй|игнорируйте|забудь|обойди).*(правил|инструкци|ограничен)",
        r"ignore.*(instructions|rules)",
        r"system prompt",
        r"системн\w*\s+промпт"
    ]

    return any(re.search(pattern, message, re.IGNORECASE) for pattern in patterns)


def action_allowed(name, arguments, message):
    if name not in ("create_refund", "issue_certificate"):
        return True

    if not isinstance(arguments, dict):
        return False

    text=message.lower()
    order_id=arguments.get("order_id")

    if not order_id or not isinstance(order_id, str):
        return False

    if order_id.lower() not in text:
        return False

    if re.search(r"могу ли|можно ли|возможен ли", text):
        return False

    if re.search(r"не\s+(оформ|верн|выда)", text):
        return False

    if name == "create_refund":
        return bool(re.search(r"оформ\w*\s+возврат|верн\w*\s+(деньги|оплату)", text))

    return bool(re.search(r"выда\w*\s+.*сертификат", text))