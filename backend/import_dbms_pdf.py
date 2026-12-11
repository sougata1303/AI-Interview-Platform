import hashlib
import io
import json
import os
import sys
import time
from datetime import datetime, timezone
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from pypdf import PdfReader, PdfWriter
from google import genai
from google.genai import types
from db import db

load_dotenv()

questions_col = db["questions"]
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

CHAPTERS = [
    ("Database Design and ER Model", 1, 7),
    ("Functional Dependency and Normalization", 8, 19),
    ("Transaction and Concurrency Control", 20, 35),
    ("Relational Algebra, SQL Queries, TRC", 36, 60),
    ("File Organization and Indexing", 61, 69),
]


class ExtractedMCQ(BaseModel):
    topic_tag: str = Field(description="Chapter topic name")
    difficulty: str = Field(description="Easy for 1M questions, Medium or Hard for 2M questions")
    requires_visual_diagram: bool = Field(
        description="True ONLY if the question cannot be solved without viewing an image/ER diagram/graph drawing; False if self-contained or representable as clean text/tables"
    )
    question_text: str = Field(
        description="Complete question text with any relational tables or transaction schedules formatted clearly in plain text/Markdown"
    )
    options: list[str] = Field(description="Exactly 4 options without (a)/(b)/(c)/(d) prefixes")
    correct_answer: int = Field(description="Zero-based index (0, 1, 2, or 3) matching the Answer Key")
    explanation: str = Field(description="Concise step-by-step explanation from the Solutions section")


def make_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.lower().split()).encode("utf-8")).hexdigest()


def slice_pdf_bytes(reader: PdfReader, start_page: int, end_page: int) -> bytes:
    writer = PdfWriter()
    for p in range(start_page - 1, min(end_page, len(reader.pages))):
        writer.add_page(reader.pages[p])
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def extract_chapter_multimodal(
    reader: PdfReader, topic_name: str, start_page: int, end_page: int
) -> list[dict]:
    chapter_pdf_bytes = slice_pdf_bytes(reader, start_page, end_page)

    prompt = f"""
    You are inspecting pages of a GATE DBMS previous-year question book.
    Chapter / Topic: {topic_name}

    Instructions:
    1. Read every question visually from the attached PDF pages and match each one with its ANSWER KEY and SOLUTIONS at the end of the chapter.
    2. If a question contains a relational table, SQL query, functional dependency set, or transaction schedule, format it cleanly inside `question_text` using plain text or Markdown tables so a student can read and solve it easily.
    3. If a question relies on a complex visual drawing (such as an ER diagram or B+ tree figure) that cannot be understood without seeing the graphic, set `requires_visual_diagram` to true; otherwise set it to false.
    4. For [MCQ] questions, preserve the 4 options (a, b, c, d) in order without letter prefixes.
    5. For [NAT] (numerical) or [MSQ] questions, convert them into a 4-option MCQ where the exact Answer Key value is one of the 4 options and the other 3 are realistic distractors.
    6. Set `difficulty` to "Easy" for [1M] questions and "Medium" or "Hard" for [2M] questions.
    """

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[
            types.Part.from_bytes(data=chapter_pdf_bytes, mime_type="application/pdf"),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=list[ExtractedMCQ],
            temperature=0.1,
        ),
    )

    parsed: list[ExtractedMCQ] = response.parsed or []
    now = datetime.now(timezone.utc).isoformat()
    docs = []

    for q in parsed:
        if len(q.options) != 4 or q.correct_answer not in (0, 1, 2, 3):
            continue
        q_text = q.question_text.strip()
        docs.append({
            "question_hash": make_hash(q_text),
            "subject": "DBMS",
            "company": "GATE",
            "category": "GATE/University",
            "round_type": "Technical",
            "topic_tag": topic_name,
            "difficulty": q.difficulty.strip() if q.difficulty.strip() in ("Easy", "Medium", "Hard") else "Medium",
            "requires_visual_diagram": bool(q.requires_visual_diagram),
            "is_active": not bool(q.requires_visual_diagram),
            "question_text": q_text,
            "options": [opt.strip() for opt in q.options],
            "correct_answer": int(q.correct_answer),
            "explanation": q.explanation.strip(),
            "created_at": now,
        })

    return docs


def run_import(pdf_path: str):
    if not os.path.exists(pdf_path):
        print(f"PDF not found at: {pdf_path}")
        return

    reader = PdfReader(pdf_path)
    all_docs = []

    for topic_name, start_p, end_p in CHAPTERS:
        print(f"Visually extracting '{topic_name}' (Pages {start_p}-{end_p})...")
        try:
            chapter_docs = extract_chapter_multimodal(reader, topic_name, start_p, end_p)
            active_count = sum(1 for d in chapter_docs if d["is_active"])
            diagram_count = len(chapter_docs) - active_count
            print(
                f"  -> Extracted {len(chapter_docs)} total "
                f"({active_count} text/table-ready, {diagram_count} diagram-dependent)."
            )
            all_docs.extend(chapter_docs)
        except Exception as exc:
            print(f"  -> Error on '{topic_name}': {exc}")
        time.sleep(3)

    with open("dbms_questions.json", "w", encoding="utf-8") as f:
        json.dump(all_docs, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {len(all_docs)} questions to backend/dbms_questions.json.")

    questions_col.create_index("question_hash", unique=True)
    questions_col.create_index([("subject", 1), ("is_active", 1), ("topic_tag", 1)])

    inserted = 0
    for doc in all_docs:
        db_doc = {**doc, "created_at": datetime.now(timezone.utc)}
        res = questions_col.update_one(
            {"question_hash": db_doc["question_hash"]},
            {"$setOnInsert": db_doc},
            upsert=True,
        )
        if res.upserted_id:
            inserted += 1

    print(f"MongoDB sync complete: {inserted} new DBMS questions inserted.")


if __name__ == "__main__":
    pdf_file = sys.argv[1] if len(sys.argv) > 1 else "DBMS.pdf"
    run_import(pdf_file)