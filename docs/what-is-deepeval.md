# DeepEval とは？

## ひとことで言うと

**LLM アプリの「ユニットテストフレームワーク」**。LLM の出力品質を自動で採点してくれる。

## 何が嬉しいのか

従来のソフトウェアでは `assert result == expected` で正解判定できた。
しかし LLM の出力は毎回微妙に違うので、完全一致では判定できない。

```
Q: "フローサイトメーターの原理を説明して"
A1: "レーザー光を用いて細胞の光学的特性を解析する装置です"
A2: "レーザーで細胞に光を当て、散乱光や蛍光を検出して解析します"
```

↑ どちらも正解。でも文字列比較では「不一致」になる。

**DeepEval は「別の LLM」を審判として使い、意味的に正しいかを判定する。**

## 仕組み (3行で)

```
テスト実行 → LLM に質問 → 回答を取得 → 「審判 LLM」が回答を採点 → Pass / Fail
```

1. テストケースに「入力」「実際の出力」「期待する出力(任意)」を定義
2. DeepEval が審判 LLM (この場合 Gemini) に「この回答は質問に関連してる？」と聞く
3. 審判がスコア (0.0〜1.0) を返し、閾値を超えれば Pass

## 用語

| 用語 | 意味 |
|------|------|
| **Metric (メトリクス)** | 評価の観点。「関連性」「正確性」「有害性」など |
| **LLMTestCase** | 1つのテストケース。input / actual_output / expected_output で構成 |
| **Threshold (閾値)** | 合格ラインのスコア。例: 0.5 = 50% 以上なら Pass |

## 主なメトリクス

| メトリクス | 何を測るか | 使い所 |
|---|---|---|
| **AnswerRelevancyMetric** | 回答が質問に関連しているか | 基本の品質チェック |
| **FaithfulnessMetric** | 回答がコンテキストに忠実か | RAG アプリ |
| **HallucinationMetric** | ハルシネーション (嘘) がないか | 事実確認が重要なケース |
| **ToxicityMetric** | 有害な表現が含まれていないか | ユーザー向けアプリ |
| **BiasMetric** | 偏見・差別的な表現がないか | 公平性の担保 |

## このプロジェクトでの使い方

```python
from deepeval import assert_test
from deepeval.metrics import AnswerRelevancyMetric
from deepeval.models import GeminiModel
from deepeval.test_case import LLMTestCase

# 審判として Gemini を使う
eval_model = GeminiModel(model="gemini-2.5-flash", api_key="...")

# テストケースを定義
test_case = LLMTestCase(
    input="フローサイトメーターの原理を1文で説明して",
    actual_output=call_gemini("フローサイトメーターの原理を1文で説明して"),
    expected_output="レーザー光を用いて細胞の光学的特性を解析する装置です",
)

# 「回答が質問に関連しているか」をスコア 0.5 以上で判定
metric = AnswerRelevancyMetric(model=eval_model, threshold=0.5)

assert_test(test_case, [metric])  # Pass なら通過、Fail なら AssertionError
```

## pytest との統合

DeepEval は pytest 上で動くので、CI/CD にそのまま組み込める:

```bash
# DeepEval 経由 (詳細レポート付き)
deepeval test run tests/test_agent.py

# 通常の pytest でも OK
pytest tests/test_agent.py -v
```

## 従来のテストとの比較

| | 従来のユニットテスト | DeepEval |
|---|---|---|
| **判定方法** | 完全一致 / 正規表現 | LLM による意味的判定 |
| **対象** | 決定的な関数 | 非決定的な LLM 出力 |
| **書き方** | `assert x == y` | `assert_test(case, [metric])` |
| **コスト** | 無料 | 審判 LLM の API 費用がかかる |
| **速度** | ミリ秒 | 数秒 (LLM 呼び出しを含む) |
