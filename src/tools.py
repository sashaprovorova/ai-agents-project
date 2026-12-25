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
                "required": required or []
            }
        }
    }


ORDER_ID = {
    "order_id": {
        "type": "string",
        "description": "Order ID, for example A-102"
    }
}


TOOLS = [
    make_tool(
        "get_courses",
        "Get the list of courses, prices and start dates"
    ),
    make_tool(
        "get_orders",
        "Get all orders belonging to the current customer"
    ),
    make_tool(
        "get_order",
        "Get details of a specific customer order",
        ORDER_ID,
        ["order_id"]
    ),
    make_tool(
        "check_refund",
        "Check whether a refund is allowed without processing it",
        ORDER_ID,
        ["order_id"]
    ),
    make_tool(
        "create_refund",
        "Process a refund only when explicitly requested by the customer",
        {
            **ORDER_ID,
            "reason": {"type": "string"}
        },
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

    try:
        if name == "get_courses":
            return get_courses(db_path=db_path)
        return FUNCTIONS[name](email=email, db_path=db_path, **arguments)

    except TypeError:
        return {"error": "invalid_arguments"}