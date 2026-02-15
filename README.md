# Local Agent Eval - LLM可視化・評価基盤プロトタイプ

Google Gemini + Arize Phoenix (トレース) + DeepEval (評価) を**完全ローカル**で動かすHello Worldプロジェクトです。外部SaaSへのログ送信は行いません。

> **各技術の解説ドキュメント:**
> - [Phoenix とは？ (docs/what-is-phoenix.md)](docs/what-is-phoenix.md)
> - [DeepEval とは？ (docs/what-is-deepeval.md)](docs/what-is-deepeval.md)
> - [OpenTelemetry とは？ (docs/what-is-opentelemetry.md)](docs/what-is-opentelemetry.md)

## 前提条件

- Python 3.10〜3.13 (3.14 は未対応)
- [uv](https://docs.astral.sh/uv/) (パッケージマネージャ)
- Google Gemini API キー ([Google AI Studio](https://aistudio.google.com/) で取得)

## セットアップ

```bash
# 1. 仮想環境の作成 & 依存インストール
uv venv --python 3.12
uv pip install -r requirements.txt

# 2. 仮想環境の有効化
source .venv/bin/activate

# 3. APIキーの設定 (.env を編集)
#    GOOGLE_API_KEY=your-key-here
```

## 実行方法

### アプリケーション (Gemini + Phoenix トレース)

```bash
python -m src.simple_agent
```

実行すると以下が起きます:

1. Phoenix がローカルで起動 (`http://localhost:6006`)
2. Gemini にテストプロンプトを送信し、応答を表示
3. **プロセスが待機状態になる** ので、ブラウザで Phoenix UI を確認できる
4. 確認が終わったら Ctrl+C または Enter で終了

### 評価テスト (DeepEval)

```bash
# テスト実行 (DeepEval 経由 - 詳細レポート付き)
deepeval test run tests/test_agent.py

# または通常の pytest でも OK
pytest tests/test_agent.py -v
```

## プロジェクト構成

```
.
├── .env                    # APIキー設定
├── requirements.txt        # 依存ライブラリ
├── README.md               # このファイル
├── docs/
│   ├── what-is-phoenix.md  # Phoenix の解説
│   └── what-is-deepeval.md # DeepEval の解説
├── src/
│   ├── __init__.py
│   └── simple_agent.py     # Gemini呼び出し + Phoenix計装
└── tests/
    ├── __init__.py
    └── test_agent.py       # DeepEvalによる品質評価テスト
```

## アーキテクチャ

```
[simple_agent.py] ──Gemini API──▶ Google Gemini
       │
       │ (OpenInference auto-instrumentation)
       ▼
[Phoenix localhost:6006]  ← ブラウザでトレース確認

[test_agent.py] ──DeepEval──▶ AnswerRelevancyMetric (Geminiで評価)
```
