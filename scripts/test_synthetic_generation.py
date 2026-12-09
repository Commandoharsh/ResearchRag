import json
import os
import urllib.request
import urllib.error


OLLAMA_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://host.docker.internal:11434"
)

MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:latest")


def generate_questions():

    chunk_id = "SYNTHETIC_TEST_CHUNK_001"

    content = """
    Retrieval-Augmented Generation (RAG) combines information
    retrieval with generative language models.

    A RAG system retrieves relevant information from an external
    knowledge source and supplies it as context to a language model.

    This allows the language model to generate answers grounded
    in retrieved information rather than relying exclusively
    on its internal knowledge.

    Typical RAG components include document ingestion,
    text chunking, embedding generation, vector databases,
    retrieval, reranking and answer generation.
    """

    prompt = f"""
    You are generating synthetic evaluation data for a RAG system.

    Use ONLY the supplied evidence.

    EVIDENCE CHUNK ID: {chunk_id}

    EVIDENCE:
    {content}

    Generate exactly 5 different factual and conceptual questions.

    Return valid JSON in this exact structure:

    {{
        "cases": [
            {{
                "id": "SYN001",
                "question": "Question here",
                "relevant_chunks": ["{chunk_id}"],
                "reference_answer": "Evidence-based answer",
                "expected_sources": [],
                "category": "factual",
                "answerable": true
            }}
        ]
    }}

    Rules:
    - Generate exactly 5 questions.
    - Every question must be answerable from the evidence.
    - Do not invent facts.
    - Preserve the exact evidence chunk ID.
    - Reference answers must be supported by the evidence.
    - Return JSON only.
    """

    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.2
        }
    }

    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.loads(response.read().decode("utf-8"))

    return json.loads(result["response"])


def validate_dataset(dataset):

    assert "cases" in dataset, "Missing cases field"

    cases = dataset["cases"]

    assert len(cases) == 5, (
        f"Expected 5 questions, received {len(cases)}"
    )

    required_fields = {
        "id",
        "question",
        "relevant_chunks",
        "reference_answer",
        "expected_sources",
        "category",
        "answerable"
    }

    for case in cases:

        missing = required_fields - case.keys()

        assert not missing, (
            f"{case.get('id', 'UNKNOWN')} missing fields: {missing}"
        )

        assert case["question"].strip()
        assert case["reference_answer"].strip()

        assert case["relevant_chunks"] == [
            "SYNTHETIC_TEST_CHUNK_001"
        ]

        assert case["answerable"] is True

    ids = [case["id"] for case in cases]

    assert len(ids) == len(set(ids)), "Duplicate question IDs"

    return True


def main():

    print("=" * 60)
    print("RESEARCHRAG SYNTHETIC GENERATION TEST")
    print("=" * 60)

    print(f"\nOllama URL: {OLLAMA_URL}")
    print(f"Model: {MODEL}")

    print("\nGenerating synthetic evaluation questions...")

    dataset = generate_questions()

    validate_dataset(dataset)

    output_dir = "data/evaluation"
    os.makedirs(output_dir, exist_ok=True)

    output_file = os.path.join(
        output_dir,
        "synthetic_test_dataset.json"
    )

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(dataset, file, indent=4, ensure_ascii=False)

    print("\nSUCCESS: Synthetic dataset generated!")

    print(f"Questions generated: {len(dataset['cases'])}")
    print(f"Output file: {output_file}")

    print("\nGenerated questions:")

    for case in dataset["cases"]:
        print(f"\n{case['id']}: {case['question']}")
        print(f"Answer: {case['reference_answer']}")
        print(f"Chunks: {case['relevant_chunks']}")

    print("\nAll structural validation tests passed.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"\nSYNTHETIC TEST FAILED: {error}")
        raise
