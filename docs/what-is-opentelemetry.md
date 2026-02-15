# OpenTelemetry とは？

## ひとことで言うと

**アプリの動作ログを「どこにでも送れる形式」で出力する業界標準規格。**

Phoenix や Datadog などの可視化ツールは、それぞれ独自のログ形式を持っている。
OpenTelemetry (OTel) は「共通フォーマット」を定めることで、ツールを自由に差し替え可能にする。

## なぜ必要か

OpenTelemetry がない世界:

```
アプリ ──(Phoenix独自形式)──▶ Phoenix      ← Phoenix 専用コードが必要
アプリ ──(Datadog独自形式)──▶ Datadog      ← 乗り換えるなら全部書き直し
```

OpenTelemetry がある世界:

```
アプリ ──(OTel共通形式)──▶ Phoenix     ← 送り先を変えるだけ
                        ▶ Datadog
                        ▶ Jaeger
                        ▶ 何でも OK
```

**つまり、アプリのコードを変えずに可視化ツールを差し替えられる。**

## このプロジェクトで表示されたメッセージの意味

```
🔭 OpenTelemetry Tracing Details 🔭
|  Phoenix Project: local-agent-eval
|  Span Processor: SimpleSpanProcessor
|  Collector Endpoint: localhost:4317
|  Transport: gRPC
```

| 項目 | 意味 |
|------|------|
| **Phoenix Project** | トレースの分類名。Phoenix UI でプロジェクト別に閲覧できる |
| **Span Processor: SimpleSpanProcessor** | Span (処理の記録) を即座に送信する方式。本番では `BatchSpanProcessor` (まとめて送信) を推奨 |
| **Collector Endpoint: localhost:4317** | トレースデータの送信先。Phoenix がこのポートで待ち受けている |
| **Transport: gRPC** | 通信プロトコル。HTTP ではなく gRPC (高速なバイナリ通信) を使用 |

## ポートの整理

| ポート | 役割 | 誰が使う |
|--------|------|----------|
| **6006** | Phoenix の Web UI | あなた (ブラウザで開く) |
| **4317** | OTel Collector の gRPC エンドポイント | アプリ → Phoenix へのデータ送信 (内部通信) |

```
あなたのアプリ ──(gRPC :4317)──▶ Phoenix Collector ──▶ Phoenix UI (:6006)
  「Geminiを呼んだよ」                「記録した」         「ブラウザで見てね」
```

**:4317 はアプリと Phoenix の間の「裏口」であり、ユーザーが直接アクセスすることはない。**

## 主要コンポーネント

### Trace / Span (データの単位)

```
Trace: "ユーザーの質問に回答する" ─────────────────────────
  └─ Span: "Gemini API 呼び出し"  ━━━━━━━━━━━━━━
       ├─ model: gemini-2.5-flash
       ├─ input: "1+1は？"
       ├─ output: "2です"
       ├─ tokens: 15
       └─ latency: 1.2s
```

- **Trace** = 1つのリクエスト処理の全体。複数の Span を含む
- **Span** = 処理の1ステップ。開始/終了時刻、属性、ステータスを持つ

### Exporter (データの送り先)

トレースデータをどこに送るかを決める部品。

```python
# OTLP gRPC で Phoenix に送る (このプロジェクトの構成)
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
exporter = OTLPSpanExporter(endpoint="localhost:4317")
```

### Instrumentor (自動計装)

ライブラリの呼び出しを自動的に Span として記録するラッパー。

```python
# これ1行で、以降の Gemini 呼び出しが全て自動記録される
GoogleGenAIInstrumentor().instrument(tracer_provider=tracer_provider)
```

手動で Span を作ることもできるが、Instrumentor を使えば コードを変えずにトレースが取れる。

## このプロジェクトでのデータの流れ

```
1. call_gemini("Hello!") を実行
       │
2. GoogleGenAIInstrumentor が自動で Span を作成
   (入力プロンプト、モデル名、パラメータを記録)
       │
3. Gemini API を実際に呼び出し
       │
4. レスポンスを受信、Span に出力・トークン数・レイテンシを追記
       │
5. SimpleSpanProcessor が即座に Span を gRPC で localhost:4317 に送信
       │
6. Phoenix Collector が受信・保存
       │
7. ブラウザで localhost:6006 を開くと ← ここで見える
```

## OpenTelemetry と OpenInference の関係

| | OpenTelemetry | OpenInference |
|---|---|---|
| **何か** | 汎用の観測可能性フレームワーク | LLM 特化の属性定義 |
| **誰が作った** | CNCF (Cloud Native Computing Foundation) | Arize AI |
| **役割** | トレースの「配送インフラ」 | LLM の入出力を「何をどう記録するか」の規約 |

OpenInference は OpenTelemetry の上に乗っている。
OTel が「荷物を届ける宅配便」なら、OpenInference は「荷物の梱包ルール (LLM の入出力はこう詰める)」。
