import hashlib
import io
import os
import re
import sys
import time
from datetime import datetime, timezone
from typing import List, Optional

import pymupdf
from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel, Field
from pymongo import UpdateOne

load_dotenv()

from db import db

questions_col = db["questions"]
client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(api_version="v1beta"),
)

STATIC_IMG_DIR = os.path.join(os.path.dirname(__file__), "static", "question_images")
os.makedirs(STATIC_IMG_DIR, exist_ok=True)

VISUAL_KEYWORDS = re.compile(
    r"(given figures?|shown below|transparent sheet|mirror image|water image|"
    r"unfolded form|positions?\s+[x-z]|consider the given graph|different from the rest)",
    re.IGNORECASE,
)


def needs_diagram(question_text: str, options: List[str]) -> bool:
    if any("figure (" in opt.lower() or "figure(" in opt.lower() for opt in options):
        return True
    return bool(VISUAL_KEYWORDS.search(question_text or ""))


class ExtractedAptitudeQuestion(BaseModel):
    q_num: int = Field(description="Question number inside this DPP (e.g. 1, 2, 3)")
    topic_tag: str = Field(
        description=(
            "Clean chapter name, e.g., 'Clocks & Calendars', 'Percentages', 'Profit & Loss', "
            "'Mixtures & Alligation', 'Number System', 'Time & Work', 'Time, Speed & Distance', "
            "'Data Interpretation', 'Blood Relations', 'Direction Sense & Coding', "
            "'Seating & Ranking', 'Puzzles & Scheduling', 'Dice & Cubes', 'Venn Diagrams', "
            "'Spatial Reasoning (Paper Folding)', 'Spatial Reasoning (Mirror & Odd Figure)'"
        )
    )
    difficulty: str = Field(description="Easy, Medium, or Hard")
    question_text: str = Field(
        description=(
            "Complete self-contained question text including any shared Directions paragraph. "
            "If the question uses a table (such as a train timetable), include the full Markdown pipe table here."
        )
    )
    options: List[str] = Field(
        description=(
            "List of 4 or 5 option texts without '(A)' prefixes. "
            "If the options in the PDF are purely visual figures, set options to "
            "['Figure (A)', 'Figure (B)', 'Figure (C)', 'Figure (D)'] (or 5 items if (E) exists)."
        )
    )
    correct_answer: int = Field(
        description="0-based index of the correct option from the Answer Key page (A=0, B=1, C=2, D=3, E=4)"
    )
    explanation: str = Field(description="Clear step-by-step mathematical or logical solution")
    has_diagram: bool = Field(
        description="MUST be True whenever the question or its (A)-(E) options contain any figure, dice, chart, or visual pattern"
    )
    diagram_page_offset: Optional[int] = Field(
        default=None,
        description="0-based index of the image in this batch that contains the diagram for this question",
    )
    diagram_bbox: Optional[List[int]] = Field(
        default=None,
        description=(
            "Normalized [ymin, xmin, ymax, xmax] bounding box (0 to 1000) covering the diagram/chart. "
            "If options are visual figures (like dice, folded sheets, or mirror images), include BOTH the question figure AND all labeled (A)-(D)/(E) option figures."
        ),
    )


class DPPBatchResult(BaseModel):
    dpp_title: str
    questions: List[ExtractedAptitudeQuestion]


def group_pages_by_dpp(doc: pymupdf.Document) -> List[List[int]]:
    batches: List[List[int]] = []
    current: List[int] = []
    skip_next_hints = False

    for page_idx in range(len(doc)):
        txt = doc[page_idx].get_text("text") or ""
        if skip_next_hints and "Hints & Solutions" in txt and len(txt.strip()) < 450:
            skip_next_hints = False
            continue

        skip_next_hints = False
        current.append(page_idx)

        if "Answer Key" in txt:
            batches.append(current)
            current = []
            skip_next_hints = True

    if current:
        batches.append(current)
    return batches


def render_page_png(doc: pymupdf.Document, page_idx: int, zoom: float = 1.9) -> bytes:
    pix = doc[page_idx].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    return pix.tobytes("png")


def crop_and_save_diagram(png_bytes: bytes, bbox: List[int], out_filename: str) -> Optional[str]:
    if not bbox or len(bbox) != 4:
        return None
    ymin, xmin, ymax, xmax = [max(0, min(1000, int(v))) for v in bbox]
    if ymax <= ymin + 15 or xmax <= xmin + 15:
        return None

    img = Image.open(io.BytesIO(png_bytes))
    w, h = img.size

    pad_x = int(0.012 * w)
    pad_y = int(0.012 * h)
    left = max(0, int((xmin / 1000.0) * w) - pad_x)
    top = max(0, int((ymin / 1000.0) * h) - pad_y)
    right = min(w, int((xmax / 1000.0) * w) + pad_x)
    bottom = min(h, int((ymax / 1000.0) * h) + pad_y)

    cropped = img.crop((left, top, right, bottom))
    out_path = os.path.join(STATIC_IMG_DIR, out_filename)
    cropped.save(out_path, format="PNG", optimize=True)
    return f"/static/question_images/{out_filename}"


def is_batch_complete(batch_num: int) -> bool:
    docs = list(questions_col.find({"subject": "Aptitude", "batch_num": batch_num}))
    if len(docs) < 7:
        return False
    for d in docs:
        if needs_diagram(d.get("question_text", ""), d.get("options", [])):
            img_url = d.get("image_url") or ""
            if not img_url:
                return False
            filename = os.path.basename(img_url)
            if not os.path.exists(os.path.join(STATIC_IMG_DIR, filename)):
                return False
    return True


def generate_with_retry(contents: List, max_attempts: int = 6) -> Optional[DPPBatchResult]:
    models_to_try = [
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
    ]
    for attempt in range(max_attempts):
        model_name = models_to_try[min(attempt, len(models_to_try) - 1)]
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=DPPBatchResult,
                    temperature=0.1,
                ),
            )
            return response.parsed
        except Exception as exc:
            err_str = str(exc)
            is_retryable = any(
                code in err_str
                for code in ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "DEADLINE_EXCEEDED")
            )
            if is_retryable and attempt < max_attempts - 1:
                wait_sec = min(25, 3 * (2 ** attempt))
                print(f"    Temporary API busy ({model_name}), retrying in {wait_sec}s...")
                time.sleep(wait_sec)
            else:
                raise
    return None


def import_aptitude_pdf(pdf_path: str):
    if not os.path.exists(pdf_path):
        print(f"File not found: {pdf_path}")
        sys.exit(1)

    questions_col.delete_many({"subject": "Aptitude", "question_hash": None})
    dbms_count = questions_col.count_documents({"subject": "DBMS"})
    existing_apt = questions_col.count_documents({"subject": "Aptitude"})
    print(f"DBMS questions preserved: {dbms_count} | Existing Aptitude questions: {existing_apt}")

    doc = pymupdf.open(pdf_path)
    batches = group_pages_by_dpp(doc)
    print(f"Found {len(batches)} DPP sections across {len(doc)} pages.")

    total_diagrams = 0

    for b_idx, page_indices in enumerate(batches, start=1):
        if is_batch_complete(b_idx):
            cnt = questions_col.count_documents({"subject": "Aptitude", "batch_num": b_idx})
            print(f"[Batch {b_idx}/{len(batches)}] Verified complete ({cnt} questions) — skipping.")
            continue

        # Clear incomplete batch before re-importing
        questions_col.delete_many({"subject": "Aptitude", "batch_num": b_idx})

        page_pngs = [render_page_png(doc, p_idx, zoom=1.9) for p_idx in page_indices]
        contents: List = [
            types.Part.from_bytes(data=png, mime_type="image/png") for png in page_pngs
        ]

        prompt = f"""
        Extract ALL multiple-choice questions from this Aptitude DPP batch (Pages {[p + 1 for p in page_indices]}).
        The final image in this batch contains the official Answer Key.

        RULES:
        1. Match each question's correct_answer (0-based index: A=0, B=1, C=2, D=3, E=4) strictly against the Answer Key page.
        2. Write a clear, step-by-step explanation showing how to arrive at the answer.
        3. Common Data / Directions: If a passage, graph, or table applies to multiple questions (e.g. 'Directions (1 to 3)' or 'Study the following Time table'), copy that full context into EVERY linked question so each question stands on its own.
        4. Tables: Format any tabular data (such as train timetables) as a clean Markdown pipe table inside question_text.
        5. Diagrams & Visual Figures (CRITICAL):
           - Every single question that shows a dice, block, chart, line graph, folded paper sheet, mirror image, or figure options (A)-(D)/(E) MUST have has_diagram=True, a valid diagram_page_offset, and diagram_bbox=[ymin, xmin, ymax, xmax] (0-1000 scale).
           - When options (A), (B), (C), (D) [or (E)] are visual figures (e.g. "Among the given figures, find the figure which is of STANDARD Dice?"), set options to ["Figure (A)", "Figure (B)", "Figure (C)", "Figure (D)"] (or 5 items if (E) exists) AND make sure diagram_bbox covers ALL of those figure options!
           - If multiple questions share the same chart, return the same diagram_page_offset and diagram_bbox for each of them.
        6. Fix minor OCR typos (e.g., write 'min' instead of 'mim', use '₹' for currency).
        """
        contents.append(prompt)

        try:
            parsed = generate_with_retry(contents)
            if not parsed or not parsed.questions:
                print(f"[Batch {b_idx}/{len(batches)}] No questions returned.")
                continue

            bulk_ops = []
            batch_diagrams = 0
            skipped_broken_visual = 0

            for q in parsed.questions:
                if len(q.options) < 4 or not (0 <= q.correct_answer < len(q.options)):
                    continue

                image_url = None
                if q.has_diagram and q.diagram_page_offset is not None and q.diagram_bbox:
                    offset = int(q.diagram_page_offset)
                    if 0 <= offset < len(page_pngs):
                        img_name = f"apt_b{b_idx:02d}_q{q.q_num:02d}.png"
                        image_url = crop_and_save_diagram(page_pngs[offset], q.diagram_bbox, img_name)
                        if image_url:
                            batch_diagrams += 1

                # Never save a visual question if its diagram failed to crop
                if needs_diagram(q.question_text, q.options) and not image_url:
                    skipped_broken_visual += 1
                    continue

                hash_seed = f"Aptitude|b{b_idx}|q{q.q_num}|{q.question_text[:120]}"
                q_hash = hashlib.sha256(hash_seed.encode("utf-8")).hexdigest()

                doc_payload = {
                    "question_hash": q_hash,
                    "subject": "Aptitude",
                    "batch_num": b_idx,
                    "dpp_title": parsed.dpp_title,
                    "topic_tag": q.topic_tag.strip(),
                    "difficulty": q.difficulty.strip() if q.difficulty in ("Easy", "Medium", "Hard") else "Medium",
                    "question_text": q.question_text.strip(),
                    "options": [opt.strip() for opt in q.options],
                    "correct_answer": int(q.correct_answer),
                    "explanation": q.explanation.strip(),
                    "image_url": image_url,
                    "is_active": True,
                    "created_at": datetime.now(timezone.utc),
                }
                bulk_ops.append(
                    UpdateOne({"question_hash": q_hash}, {"$set": doc_payload}, upsert=True)
                )

            if bulk_ops:
                questions_col.bulk_write(bulk_ops, ordered=False)
                total_diagrams += batch_diagrams
                extra = f" (skipped {skipped_broken_visual} without diagram)" if skipped_broken_visual else ""
                print(
                    f"[Batch {b_idx}/{len(batches)}] {parsed.dpp_title}: "
                    f"saved {len(bulk_ops)} questions ({batch_diagrams} with diagrams){extra}"
                )

            time.sleep(1.5)

        except Exception as exc:
            print(f"[Batch {b_idx}/{len(batches)}] Failed after retries: {exc}")

    print(
        f"\nDone! DBMS: {questions_col.count_documents({'subject': 'DBMS'})} | "
        f"Total Aptitude in DB: {questions_col.count_documents({'subject': 'Aptitude'})} "
        f"({total_diagrams} diagrams cropped in this run)."
    )


if __name__ == "__main__":
    pdf_file = sys.argv[1] if len(sys.argv) > 1 else "Aptitude.pdf"
    import_aptitude_pdf(pdf_file)