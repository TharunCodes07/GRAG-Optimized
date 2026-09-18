"""Common answer contract, selected from question meaning rather than gold labels."""

QA_PROMPT_VERSION = "cardinality_json_v2"


def evidence_qa_prompt(
    question: str, context: str, *, answer_cardinality: str = "auto"
) -> str:
    if answer_cardinality == "set":
        return (
            f"Question:\n{question}\n\nContext:\n{context}\n\n"
            'Return only a JSON object {"answers": ["answer entity", "another answer"]}. Include all distinct supported answers, without explanation. Use an empty list when evidence is insufficient.'
        )
    if answer_cardinality != "auto":
        raise ValueError("answer_cardinality must be auto or set")
    return (
        f"Question:\n{question}\n\nContext:\n{context}\n\n"
        'Return only a JSON object {"answers": ["answer"]}. '
        "Answer the question as a whole. For a yes/no question, return exactly one "
        '"yes" or "no" for the overall claim, not a separate answer for each clause. '
        "For a question asking for one name, date, place or comparison result, "
        "return one concise answer. If the question asks for multiple entities, "
        "include all distinct supported answers. Do not include explanations or "
        "repeat the question. Use an empty list when the evidence cannot establish "
        "the requested answer."
    )
