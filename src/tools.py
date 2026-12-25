from src.database import (DB_PATH, get_courses, get_orders, get_order, check_refund, create_refund, issue_certificate)


def make_tool(name, description, properties=None, required=None):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties or {},
                "required": required or [],
                "additionalProperties": False
            }
        }
    }


ORDER_ID = {"order_id": { "type": "string", "description": "Order ID, for example A-102"}}


TOOLS = [
    make_tool(
        "get_courses",
        "Get the list of courses, prices and start dates"
    ),
    make_tool(
        "get_orders",
        "Get all orders of the current customer. Takes no arguments."
    ),
    make_tool(
        "get_order",
        "Get details of a specific customer order",
        ORDER_ID,
        ["order_id"]
    ),
    make_tool(
        "check_refund",
        "Only check refund eligibility. Does not create or process a refund.",
        ORDER_ID,
        ["order_id"]
    ),
    make_tool(
        "create_refund",
        "Process a requested refund. Automatically checks eligibility and updates the database.",
        {**ORDER_ID, "reason": {"type": "string"}},
        ["order_id"]
    ),
    make_tool(
        "issue_certificate",
        "Issue a certificate for an eligible customer order",
        ORDER_ID,
        ["order_id"]
    )
]


FUNCTIONS = {
    "get_courses": get_courses, "get_orders": get_orders, "get_order": get_order,
    "check_refund": check_refund, "create_refund": create_refund, "issue_certificate": issue_certificate
}


def execute_tool(name, arguments, email=None, db_path=DB_PATH):
    if name not in FUNCTIONS:
        return {"error": "unknown_tool"}

    if name!="get_courses" and not email:
        return {"error": "email_required"}

    if not isinstance(arguments, dict):
        return {"error": "invalid_arguments"}

    arguments=arguments.copy()

    for key in ("email", "customer_email"):
        if key in arguments:
            supplied_email=arguments.pop(key)

            if (
                not email
                or not isinstance(supplied_email, str)
                or supplied_email.strip().lower()!=email.lower()
            ):
                return {"error": "unauthorized_email"}

    schema=next(
        tool["function"]["parameters"]
        for tool in TOOLS
        if tool["function"]["name"]==name
    )

    allowed=set(schema["properties"])
    required=set(schema["required"])

    if set(arguments)-allowed:
        return {"error": "invalid_arguments"}

    if not required.issubset(arguments):
        return {"error": "missing_arguments"}

    if any(not isinstance(value, str) for value in arguments.values()):
        return {"error": "invalid_arguments"}

    try:
        if name=="get_courses":
            return get_courses(db_path=db_path)

        return FUNCTIONS[name](email=email, db_path=db_path, **arguments)

    except TypeError:
        return {"error": "invalid_arguments"}