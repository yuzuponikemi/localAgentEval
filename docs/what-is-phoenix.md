# Arize Phoenix とは？

## ひとことで言うと

**LLM アプリの「デバッグツール」**。LLM への入出力やレイテンシを記録・可視化するローカル Web UI。

## 何が嬉しいのか

LLM を使ったアプリを開発すると、こんな疑問が出てくる:

- このプロンプト、実際には何が送られた？
- レスポンスに何秒かかった？
- トークン数はどれくらい消費した？
- エラーになった呼び出しはどれ？

**Phoenix はこれらを全部記録して、ブラウザで見せてくれる。**

## 仕組み (3行で)

```
あなたのアプリ ──(OpenTelemetry)──▶ Phoenix Collector ──▶ Phoenix UI (localhost:6006)
```

1. アプリに「計装 (instrumentation)」コードを数行追加する
2. LLM を呼ぶたびに、入出力・メタデータが自動的に Phoenix に送られる
3. ブラウザで `http://localhost:6006` を開くとトレース一覧が見える

## 用語

| 用語 | 意味 |
|------|------|
| **Trace (トレース)** | 1回のリクエスト処理の全体記録。複数の Span で構成される |
| **Span (スパン)** | 処理の1ステップ (例: LLM 呼び出し、ツール実行、DB クエリ) |
| **Instrumentation (計装)** | トレースを自動収集するためのラッパー。手動で書かなくていい |

## このプロジェクトでの使い方

```python
import phoenix as px

# 1. ローカルで Phoenix を起動
px.launch_app()                          # → http://localhost:6006

# 2. OpenTelemetry の送信先として Phoenix を登録
from phoenix.otel import register
tracer_provider = register(project_name="local-agent-eval")

# 3. Gemini 呼び出しを自動計装
from openinference.instrumentation.google_genai import GoogleGenAIInstrumentor
GoogleGenAIInstrumentor().instrument(tracer_provider=tracer_provider)

# これ以降、Gemini を呼ぶだけで Phoenix にトレースが記録される
```

## Datadog や Langfuse との違い

| | Phoenix OSS | Datadog / Langfuse |
|---|---|---|
| **データの保存先** | ローカルマシン | 外部 SaaS |
| **コスト** | 無料 | 有料 (従量課金) |
| **セットアップ** | `pip install` だけ | アカウント作成・API キー取得が必要 |
| **セキュリティ** | データが外に出ない | データが SaaS に送信される |
| **本番運用** | 小〜中規模向き | 大規模チーム向き |

## Phoenix UI で見えるもの

- **Traces 一覧**: 各リクエストの入力プロンプト / 出力テキスト / レイテンシ / トークン数
- **Span 詳細**: LLM 呼び出しのパラメータ (model, temperature 等)
- **エラートレース**: 失敗したリクエストのフィルタリング
- **プロジェクト別ビュー**: 複数プロジェクトを分けて管理
