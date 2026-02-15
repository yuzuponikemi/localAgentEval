"""Gemini agent with Phoenix tracing (fully local)."""

import os
import time

from dotenv import load_dotenv

load_dotenv()

# ── Phoenix & OTel setup (lazy: only when this module is first imported) ─
import phoenix as px
from phoenix.otel import register
from openinference.instrumentation.google_genai import GoogleGenAIInstrumentor

_phoenix_launched = False


def _ensure_phoenix():
    """Launch Phoenix + instrument once."""
    global _phoenix_launched
    if _phoenix_launched:
        return
    px.launch_app()
    time.sleep(2)  # Phoenix の HTTP/gRPC サーバーが立ち上がるのを待つ
    tracer_provider = register(project_name="local-agent-eval")
    GoogleGenAIInstrumentor().instrument(tracer_provider=tracer_provider)
    _phoenix_launched = True


# ── Gemini client ────────────────────────────────────────────────────
from google import genai

_client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
_MODEL = "gemini-2.5-flash"


def call_gemini(prompt: str) -> str:
    """Send *prompt* to Gemini and return the response text.

    The call is automatically traced by OpenInference → Phoenix.
    """
    _ensure_phoenix()
    response = _client.models.generate_content(model=_MODEL, contents=prompt)
    return response.text


# ── CLI entry point ──────────────────────────────────────────────────
if __name__ == "__main__":
    _ensure_phoenix()
    print(f"\nPhoenix UI: http://localhost:6006")
    answer = call_gemini("Hello! What is 1+1?")
    print(f"Gemini response: {answer}")
    print("\nPhoenix UI を確認するにはこのプロセスを起動したままにしてください。")
    print("終了するには Ctrl+C を押してください。")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n終了します。")
