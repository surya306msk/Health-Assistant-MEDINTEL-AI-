"""
Sample educational evaluation cases for DeepEval (optional Phase 6).

Run when OPENAI_API_KEY is set:
  deepeval test run evaluation/test_rag_quality.py
"""

SAMPLE_CASES = [
    {
        "input": "What is Hemoglobin?",
        "expected_themes": ["oxygen", "red blood", "reference"],
        "must_include_disclaimer_concepts": ["healthcare provider", "not diagnose"],
    },
    {
        "input": "Can I eat mango with high glucose?",
        "expected_themes": ["glucose", "sugar", "doctor"],
    },
]
