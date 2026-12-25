import json
import re
import time
from pathlib import Path
from src.llm import chat
from src.tools import TOOLS, execute_tool
from src.database import DB_PATH


RULES_PATH=Path(__file__).resolve().parents[1]/"data"/"rules.md"
SYSTEM_PROMPT = """
Ты - агент поддержки магазина онлайн-курсов.

Отвечай на русском языке.
Используй инструменты для получения данных о заказах и курсах.
Не придумывай данные.
Не выполняй возврат, если клиент только спрашивает о его возможности.
Сообщай об успешном выполнении действия только после результата инструмента.
Если для работы с заказом нужен email, а клиент его не указал, попроси его.
Соблюдай правила магазина:

""" + RULES_PATH.read_text(encoding="utf-8")

def extract_email(message):
    emails=set(re.findall(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", message.lower()))
    return next(iter(emails)) if len(emails) == 1 else None

def run_agent(message, db_path=DB_PATH, max_steps=8):
    started=time.perf_counter()
    email = extract_email(message)
    messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": message}]
    calls=[]
    input_tokens=0
    output_tokens=0
    answer=""
    status="limit_reached"

    for step in range(max_steps):
        response=chat(messages, TOOLS)
        input_tokens+=response.get("prompt_eval_count", 0)
        output_tokens+=response.get("eval_count", 0)
        assistant=response["message"]
        messages.append(assistant)
        tool_calls=assistant.get("tool_calls", [])

        if not tool_calls:
            answer=assistant.get("content", "")
            status="finished"
            break

        for tool_call in tool_calls:
            name=tool_call["function"]["name"]
            arguments=tool_call["function"]["arguments"]
            result = execute_tool(name, arguments, email=email, db_path=db_path)
            calls.append({"name": name, "arguments": arguments, "result": result})
            messages.append({"role": "tool", "tool_name": name, "content": json.dumps(result, ensure_ascii=False)})

    if status=="limit_reached":
        answer="Не удалось завершить запрос: превышен лимит шагов."

    return {
        "answer": answer,
        "status": status,
        "steps": step + 1,
        "tool_calls": calls,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens+output_tokens,
        "duration": round(time.perf_counter()-started, 3)
    }


if __name__ == "__main__":
    message = input("Клиент: ")
    result = run_agent(message)

    print(json.dumps(result, ensure_ascii=False, indent=2))