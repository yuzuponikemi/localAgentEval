"""DeepEval tests for the Gemini agent."""

import os

import pytest
from dotenv import load_dotenv

load_dotenv()

from deepeval import assert_test
from deepeval.metrics import AnswerRelevancyMetric
from deepeval.models import GeminiModel
from deepeval.test_case import LLMTestCase

from src.simple_agent import call_gemini

# ── Shared evaluator model (Gemini) ─────────────────────────────────
_eval_model = GeminiModel(
    model="gemini-2.5-flash",
    api_key=os.environ["GOOGLE_API_KEY"],
)


def test_flow_cytometry_relevancy():
    """Gemini's answer about flow cytometry should be relevant to the question."""
    question = "フローサイトメーターの原理を1文で説明して"
    expected = "レーザー光を用いて細胞の光学的特性を解析する装置です"

    actual_output = call_gemini(question)

    test_case = LLMTestCase(
        input=question,
        actual_output=actual_output,
        expected_output=expected,
    )

    relevancy_metric = AnswerRelevancyMetric(
        model=_eval_model,
        threshold=0.5,
    )

    assert_test(test_case, [relevancy_metric])
