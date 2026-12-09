import argparse
import csv
import json
import os
import re
import time
import urllib.error
import urllib.request

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_INVENTORY = (
    BASE_DIR / "data" / "evaluation" / "chunk_inventory.csv"
)

DEFAULT_OUTPUT = (
    BASE_DIR / "data" / "evaluation"
    / "generated_evaluation_candidates.json"
)


def load_chunks(path):
    if not path.exists():
        raise FileNotFoundError(f"Inventory not found: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    required = {
        "chunk_id",
        "source",
        "page",
        "chunk_index",
        "content",
    }

    if not rows:
        raise ValueError("Chunk inventory is empty.")

    missing = required - set(rows[0].keys())

    if missing:
        raise ValueError(f"Missing inventory columns: {missing}")

    seen = set()
    valid = []

    for row in rows:
        chunk_id = row["chunk_id"].strip()
        content = row["content"].strip()

        if not chunk_id or not content:
            continue

        if chunk_id in seen:
            continue

        seen.add(chunk_id)
        valid.append(row)

    return valid


def call_ollama(chunk, model, base_url, timeout):
    prompt = f"""
You are generating a research RAG evaluation question.

Use ONLY the document chunk provided below.

Requirements:
1. Generate exactly ONE factual question.
2. The question must be answerable from this chunk alone.
3. Generate a concise reference answer.
4. Do not use outside knowledge.
5. Do not invent facts.
6. Avoid questions with ambiguous answers.
7. If the chunk does not contain enough useful information,
   return {{"answerable": false}}.

Return valid JSON with this structure:

{{
    "answerable": true,
    "question": "Question here",
    "reference_answer": "Answer here"
}}

DOCUMENT:
{chunk}
"""

    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.1
        },
    }

    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=timeout) as response:
        result = json.loads(response.read().decode("utf-8"))

    generated = result.get("response", "")

    if not generated:
        raise ValueError("Ollama returned an empty response.")

    return json.loads(generated)


def validate_candidate(result):
    if not isinstance(result, dict):
        return None

    if result.get("answerable") is not True:
        return None

    question = str(result.get("question", "")).strip()
    answer = str(result.get("reference_answer", "")).strip()

    if len(question) < 15 or len(answer) < 10:
        return None

    if len(question) > 500 or len(answer) > 2000:
        return None

    return {
        "question": question,
        "reference_answer": answer,
    }


def normalize_question(question):
    return re.sub(
        r"\W+",
        " ",
        question.lower()
    ).strip()


def generate_dataset(
    chunks,
    model,
    base_url,
    max_chunks,
    timeout,
):
    cases = []
    seen_questions = set()

    selected = chunks[:max_chunks]

    print(f"Selected chunks: {len(selected)}")

    for index, chunk in enumerate(selected, 1):
        chunk_id = chunk["chunk_id"]

        print(
            f"\n[{index}/{len(selected)}] "
            f"Generating from: {chunk_id}"
        )

        try:
            result = call_ollama(
                chunk["content"],
                model,
                base_url,
                timeout,
            )

            candidate = validate_candidate(result)

            if candidate is None:
                print("Skipped: invalid or unanswerable response.")
                continue

            question = candidate["question"]
            normalized = normalize_question(question)

            if normalized in seen_questions:
                print("Skipped: duplicate question.")
                continue

            seen_questions.add(normalized)

            case = {
                "id": f"candidate_{len(cases) + 1:04d}",
                "question": question,
                "relevant_chunks": [chunk_id],
                "reference_answer": candidate["reference_answer"],
                "expected_sources": [chunk["source"]],
                "answerable": True,
                "page": chunk["page"],
                "chunk_index": chunk["chunk_index"],
                "review_status": "needs_human_review",
                "generation_model": model,
            }

            cases.append(case)

            print("Accepted:", question)

        except (
            urllib.error.URLError,
            TimeoutError,
            ValueError,
            KeyError,
            json.JSONDecodeError,
        ) as error:
            print(f"Generation failed: {error}")

        time.sleep(0.2)

    return cases


def main():
    parser = argparse.ArgumentParser(
        description="Generate grounded RAG evaluation candidates."
    )

    parser.add_argument(
        "--inventory",
        default=str(DEFAULT_INVENTORY),
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
    )

    parser.add_argument(
        "--max-chunks",
        type=int,
        default=30,
    )

    parser.add_argument(
        "--model",
        default=os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
    )

    parser.add_argument(
        "--base-url",
        default=os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434",
        ),
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=180,
    )

    args = parser.parse_args()

    if args.max_chunks < 1:
        parser.error("--max-chunks must be at least 1")

    inventory_path = Path(args.inventory)
    output_path = Path(args.output)

    chunks = load_chunks(inventory_path)

    print("=" * 60)
    print("ResearchRAG Grounded Dataset Generator")
    print("=" * 60)
    print("Available chunks:", len(chunks))
    print("Model:", args.model)
    print("Ollama:", args.base_url)

    cases = generate_dataset(
        chunks=chunks,
        model=args.model,
        base_url=args.base_url,
        max_chunks=args.max_chunks,
        timeout=args.timeout,
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    dataset = {
        "dataset_name": "ResearchRAG Generated Evaluation Candidates",
        "version": "1.0",
        "total_cases": len(cases),
        "review_required": True,
        "cases": cases,
    }

    output_path.write_text(
        json.dumps(dataset, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\n" + "=" * 60)
    print("GENERATION COMPLETE")
    print("=" * 60)
    print("Generated candidates:", len(cases))
    print("Output:", output_path)


if __name__ == "__main__":
    main()