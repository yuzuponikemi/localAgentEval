"""LangGraph reflection workflow with Phoenix tracing."""

import os
import time
from typing import TypedDict

from dotenv import load_dotenv

load_dotenv()

# ── Phoenix & OTel setup ────────────────────────────────────────────
import phoenix as px
from phoenix.otel import register
from openinference.instrumentation.langchain import LangChainInstrumentor

_phoenix_launched = False


def _ensure_phoenix():
    global _phoenix_launched
    if _phoenix_launched:
        return
    px.launch_app()
    time.sleep(2)
    tracer_provider = register(project_name="reflection-agent")
    LangChainInstrumentor().instrument(tracer_provider=tracer_provider)
    _phoenix_launched = True


# ── LangGraph workflow ──────────────────────────────────────────────
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, END

_MODEL = "gemini-2.5-flash"
_MAX_ITERATIONS = 3

llm = ChatGoogleGenerativeAI(
    model=_MODEL,
    google_api_key=os.environ["GOOGLE_API_KEY"],
)


class ReflectionState(TypedDict):
    question: str
    draft: str
    critique: str
    iteration: int


def generate(state: ReflectionState) -> dict:
    prompt = (
        "あなたは実験科学者です。以下の哲学的な問いを、実際に実験で検証できる"
        "リサーチクエスチョンに変換し、具体的な実験プランを提案してください。\n\n"
        f"問い: {state['question']}"
    )
    response = llm.invoke(prompt)
    return {"draft": response.content, "iteration": 1}


def reflect(state: ReflectionState) -> dict:
    prompt = (
        "あなたは査読者です。以下の実験プランを批評してください。\n"
        "観点: ①仮説は検証可能か ②測定方法は具体的か ③倫理的問題はないか ④実現可能性\n\n"
        f"実験プラン:\n{state['draft']}"
    )
    response = llm.invoke(prompt)
    return {"critique": response.content}


def revise(state: ReflectionState) -> dict:
    prompt = (
        "以下の批評を踏まえ、実験プランを改善してください。\n\n"
        f"現在のプラン:\n{state['draft']}\n\n"
        f"批評:\n{state['critique']}"
    )
    response = llm.invoke(prompt)
    return {"draft": response.content, "iteration": state["iteration"] + 1}


def should_continue(state: ReflectionState) -> str:
    if state["iteration"] >= _MAX_ITERATIONS:
        return "end"
    return "revise"


# ── Build graph ─────────────────────────────────────────────────────
graph_builder = StateGraph(ReflectionState)

graph_builder.add_node("generate", generate)
graph_builder.add_node("reflect", reflect)
graph_builder.add_node("revise", revise)

graph_builder.set_entry_point("generate")
graph_builder.add_edge("generate", "reflect")
graph_builder.add_conditional_edges("reflect", should_continue, {"revise": "revise", "end": END})
graph_builder.add_edge("revise", "reflect")

graph = graph_builder.compile()


# ── CLI entry point ─────────────────────────────────────────────────
def main():
    _ensure_phoenix()
    print(f"\nPhoenix UI: http://localhost:6006\n")

    question = "仕事の分担は平等であるべきか否か？"
    print(f"問い: {question}\n")

    initial_state: ReflectionState = {
        "question": question,
        "draft": "",
        "critique": "",
        "iteration": 0,
    }

    for event in graph.stream(initial_state):
        for node_name, output in event.items():
            print(f"── {node_name} ──")
            if "draft" in output:
                print(f"[Draft (iteration {output.get('iteration', '?')})]\n{output['draft'][:300]}...\n")
            if "critique" in output:
                print(f"[Critique]\n{output['critique'][:300]}...\n")

    print("\nワークフロー完了。Phoenix UI でトレースを確認してください。")
    print("終了するには Ctrl+C を押してください。")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n終了します。")


if __name__ == "__main__":
    main()
