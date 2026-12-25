import json
import re
import time
from pathlib import Path
from src.llm import chat
from src.tools import TOOLS, execute_tool
from src.database import DB_PATH
from src.retrieval import retrieve


RULES_PATH=Path(__file__).resolve().parents[1]/"data"/"rules.md"
SYSTEM_PROMPT = """
Ты — агент поддержки магазина онлайн-курсов.
Отвечай кратко, на русском языке.

Правила работы с инструментами:
- Используй только параметры, указанные в описании инструмента.
- Email клиента уже определяется программой.
- Не передавай email или customer_email в аргументах инструментов.
- Для получения всех заказов используй get_orders без аргументов.
- Для статуса конкретного заказа используй get_order.
- Для проверки возможности возврата используй check_refund.
- Если клиент просит оформить возврат, используй create_refund.
- create_refund самостоятельно проверяет возможность возврата.
- Для выдачи сертификата используй issue_certificate.


Различай вопрос и действие:
- "Могу ли я вернуть деньги?" — check_refund.
- "Оформи возврат" — create_refund.

Правила ответа:
- Отвечай только на заданный вопрос.
- Не добавляй непроверенные сведения.
- Не делай выводов о возможности возврата или выдачи сертификата,
  если клиент об этом не спрашивал.
- Не сообщай об успешном выполнении действия без подтверждения инструмента.
- Если заказ не найден, сообщи об этом.
- Если результат инструмента содержит ошибку, не придумывай данные.
- При отсутствии email попроси клиента указать его.
- Для вопросов о цене курса используй get_courses. ID курса не нужен.
- Запросы "верни деньги" и "верните оплату" означают create_refund.
- Используй найденные разделы документов для вопросов о преподавателях,
  программах курсов, нагрузке и условиях обучения.
- Не придумывай сведения, которых нет в документах или результатах инструментов.

Правила магазина:

""" + RULES_PATH.read_text(encoding="utf-8")

def extract_email(message):
    emails=set(re.findall(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", message.lower()))
    return next(iter(emails)) if len(emails) == 1 else None

def run_agent(message, db_path=DB_PATH, max_steps=8, use_rag=True):
    started=time.perf_counter()
    email=extract_email(message)
    retrieved=retrieve(message) if use_rag else []

    context = "\n\n".join(
        f"[{chunk['source']}: {chunk['title']}]\n"
        f"{chunk['content']}"
        for chunk in retrieved
    )

    prompt=SYSTEM_PROMPT

    if context:
        prompt+="\n\nНайденные разделы документов:\n"+context

    messages = [{"role": "system", "content": prompt},{"role": "user", "content": message}]

    calls = []
    input_tokens = 0
    output_tokens = 0
    answer = ""
    status = "limit_reached"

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
        "duration": round(time.perf_counter()-started, 3),
        "retrieved_sources": [
            {"source": chunk["source"], "title": chunk["title"], "score": chunk["score"]}
            for chunk in retrieved
        ],
    }


if __name__ == "__main__":
    message = input("Клиент: ")
    result = run_agent(message)

    print(json.dumps(result, ensure_ascii=False, indent=2))