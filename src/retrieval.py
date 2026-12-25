import re

from pathlib import Path


DATA_PATH=Path(__file__).resolve().parents[1]/"data"
DOCUMENTS=["rules.md", "courses.md"]
STOP_WORDS={
    "и", "в", "на", "за", "по", "для", "с",
    "ли", "о", "у", "как", "что", "это",
    "мне", "мой", "можно", "какой"
}


def tokenize(text):
    return set(re.findall(r"\w+", text.lower()))-STOP_WORDS


def load_chunks():
    chunks = []

    for filename in DOCUMENTS:
        text=(DATA_PATH/filename).read_text(encoding="utf-8")
        sections=re.split(r"^## ", text, flags=re.MULTILINE)

        for section in sections[1:]:
            title, _, content = section.partition("\n")
            chunks.append({"source": filename, "title": title.strip(), "content": content.strip()})

    return chunks


CHUNKS = load_chunks()


def retrieve(query, top_k=2):
    query_tokens = tokenize(query)
    scored = []

    for chunk in CHUNKS:
        title_tokens=tokenize(chunk["title"])
        content_tokens=tokenize(chunk["content"])
        score=(3*len(query_tokens & title_tokens)+ len(query_tokens & content_tokens))

        if chunk["title"].lower() in query.lower():
            score+=15

        if score>0:
            scored.append((score, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)

    return [{**chunk, "score": score} for score, chunk in scored[:top_k]]