# アーキテクチャ・モデル

処理パイプライン、モデル管理、VRAM 管理、翻訳・VL の実装方針。

## アーキテクチャ

```
【字幕生成パイプライン】
動画ファイル
  → [backend/asr.py] faster-whisper（CTranslate2）→ セグメント（時刻付き）
  → (エンジン=whisperx のとき) [backend/align.py] wav2vec2 CTC 強制アライメントで
    セグメント時刻を精密化（WhisperX 移植・torch + transformers のみ使用）
  → [backend/subtitle.py] SRT 生成 → video.cache/video.original.srt

video.cache/video.original.srt
  → (オプション) [backend/translator.py] GGUF テキストモデルで保守的補正（時刻保持）
  → [backend/subtitle.py] SRT 生成 → video.cache/video.corrected.srt

video.cache/video.{original|corrected}.srt
  → [backend/translator.py] GGUF テキストモデル（thinking OFF）→ 日本語テキスト
  → [backend/subtitle.py] SRT 生成 → video.cache/video.japanese.srt

【動画レビューパイプライン】
動画ファイル
  → [backend/video_reviewer.py] ffmpeg でフレームサンプリング（PIL.Image）
  → (オプション) [backend/asr.py] 音声書き起こし → transcript テキスト
  → GGUF VL モデル（フレーム画像 + transcript）→ JSON（summary / scenes / tags / genre）
  → Q&A: フレーム + 質問 + transcript → 自由回答

【キャッシュパイプライン】
分析完了後
  → POST /cache/thumbnails/generate でサーバー側がシーン開始時刻のフレームを
    ffmpeg 入力シークで抽出し thumbnails/scene_N.jpg に保存（最大辺 480px）
  → POST /cache/save で data.json 保存（シーン・メタ・transcript）
動画オープン時
  → POST /cache/load で data.json 復元
  → GET /cache/image でサムネール表示

FastAPI SSE でフロントエンドに進捗をストリーミング
asyncio.run_in_executor(None, ...) でブロッキング推論を非同期化
```

## モデル管理の仕組み

- `model_catalog.py` が モデルフォルダ配下を再帰スキャンして GGUF を検出
  （フォルダ直下の GGUF も対象）
- モデルフォルダは `settings.json` の `models_dir`（設定 → ランタイム で指定）→
  未指定・存在しない場合はアプリ内の `models/` にフォールバック。
  Whisper / HF キャッシュ（`models/hub/`）は常にアプリ内 `models/` を使う
- mmproj ファイルが存在する GGUF → **VL モデル**（動画レビュー用）
- mmproj ファイルがない GGUF → **テキストモデル**（翻訳・辞書用）
- モデルの選択・ロード・アンロードは UI のモデル管理ポップアップから操作
- 翻訳と辞書検索は同じ `Translator` インスタンス（`translator`）を共用
- VL モデルは分析・Q&A 後もロードしたまま常駐（明示的にアンロードするまで保持）

## VRAM 管理（backend/vram.py）

3段階の制限で VRAM 枯渇を防ぐ：

1. **`set_process_memory_fraction(0.9)`** — torch の CUDA アロケータ上限。torch を GPU で使うのは
   wav2vec2 アライナーだけなので `align.py` の `Aligner.load()` で初回に設定する
   （起動時に呼ぶと API プロセスが CUDA コンテキストを常時保持し、別プロセスの llama-server と
   VRAM を奪い合うため）。llama-server（別プロセス）と CTranslate2（独自アロケータ）には効かない
2. **`max_memory_map()`** — `from_pretrained` の `max_memory` 引数に渡す（HF フォールバック経路のみ）
3. **`MAX_PIXELS_PER_FRAME = 256 * 28 * 28`** — VL モデルの視覚トークン数を制限

`vram.py` は torch を遅延 import する（モジュール import 時に CUDA を初期化しない）。

## 翻訳・VL の実装方針

- system prompt に `/no_think` を付与して thinking モードを無効化（Qwen 系向け。llama-server も
  `--reasoning off --reasoning-budget 0` で起動する）
- **思考をオフにできず強さだけ指定するモデル（Muse Glimmer 等）**には上の指定が効かず、無指定だと
  最大強度（xhigh）で思考して max_tokens を使い切る。`llama_server.py` が `/props` のチャットテンプレートを
  見て「`reasoning_effort` があり `enable_thinking` が無い」モデルを検出し（`supports_reasoning_effort()`）、
  そのモデルにだけリクエストへ `reasoning_effort` を付け、思考分の余裕を `max_tokens` に上乗せする
  （low 512 / medium 1024 / high 3072 / xhigh 6144。フレーム予算もこの分を引いて計算）。
  翻訳・補正・用語集・章立て・レポート・おすすめ質問は `low` 固定、動画分析とチャットは
  ui-settings の `reasoning_effort`（既定 low。動画分析のオプション「思考の強さ」）を使う。
  他のモデルのリクエストは従来どおり
- VL モデルは Q&A のために分析後も VRAM に保持（モデル管理ポップアップでアンロード）
- ASR は使用後即アンロード（VL と VRAM を共有するため）
- 翻訳と辞書検索は `translator` インスタンスを共用（`translator_lookup` は廃止済み）
- 動画分析は生成中の JSON から完成した概要・章だけを取り出し（`backend/partial_json.py`）、途中経過として SSE で送る
- 動画分析の JSON 出力は llama-server の `response_format`（json_schema → GBNF）で構文制約。
  JSON サルベージ機構は打ち切り・旧サーバー向けの保険として存続
- フレーム枚数×1枚あたり解像度は送信前に `LLAMA_CPP_CTX` に収まるよう自動配分
  （`video_reviewer.py` の `_fit_frame_budget`。超過時は解像度→枚数の順に削減し SSE で通知）
- analyze の transcript は先頭切り捨てではなく全編から時間等間隔サンプリング（長編対策）
- scenes[].timestamp はモデルに送ったフレーム時刻の最近傍にサーバー側でスナップ
- 字幕翻訳は json_schema バッチ（検証失敗時は行単位フォールバック）。
  参考文脈は「直前ペア＋次行の原文」を構造化した 1 メッセージで渡す（擬似会話履歴方式は廃止）
- 翻訳モードは quality / fast の2段階（ui-settings の `translation_mode`）。
  quality は分析キャッシュの meta と翻訳前に生成した用語集を system prompt に付加して
  訳語を統一（バッチ8行・文脈5ペア・先読み2行）。fast はそれらを省略した軽量動作
  （バッチ12行・文脈2ペア・先読み1行）
