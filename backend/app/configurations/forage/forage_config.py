"""Configuration constants for Forage."""

import os


def _read_narrative_analysis() -> str:
    """Read the narrative analysis prompt from the file."""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    file_path = os.path.join(current_dir, "narrative_analysis.txt")
    with open(file_path) as f:
        return f.read()


class ForageConfig:
    """Configuration constants for Forage operations."""

    DEFAULT_INPUT_SCOPE = "top_100"
    FAISS_NPROBE = 50
    MAX_SPEAKER_INTRO_TURNS = 5
    PUBLIC_CORPUS_NAME = "Public Cortico Conversations"
    SUBJECT_REQUIRED_ERROR = "Subject or objective is required"

    OBJECTIVES = {
        "generate_themes": {
            "display": "Generate themes about...",
            "prompt_template": "What are themes about %s in these remarks?",
        },
        "find_positive_mentions": {
            "display": "Find positive mentions of...",
            "prompt_template": "What are positives things people say about %s?",
        },
        "find_narratives": {
            "display": "What are the common narratives related to...",
            "prompt_template": (
                "Consider the following explanation and schema for what "
                "we mean by narrative:\n\n"
            )
            + _read_narrative_analysis()
            + (
                '\n\nIdentify the narratives about the subject "%s" in the remarks, '
                "abiding by the schema above."
            ),
        },
        "find_negative_mentions": {
            "display": "Find negative mentions of...",
            "prompt_template": "What are negative things people say about %s?",
        },
        "summarize_opinions": {
            "display": "Summarize opinions about...",
            "prompt_template": (
                "Please summarize the opinions people are expressing about %s."
            ),
        },
        "summarize_experiences": {
            "display": "Summarize personal experiences shared about...",
            "prompt_template": (
                "Please summarize the personal stories people are sharing about %s."
            ),
        },
        "generate_pitches": {
            "display": "Generate story pitches about...",
            "prompt_template": (
                'Please generate some story pitches related to the topic of "%s" '
                "based on what people are expressing in these remarks."
            ),
        },
        "best_comments": {
            "display": "Find the most memorable quotes about...",
            "prompt_template": (
                "Find the most memorable quotes about the topic of"
                ' "%s" from these remarks.'
            ),
        },
        "other": {
            "display": "Other objective",
            "prompt_template": "%s",
        },
    }
