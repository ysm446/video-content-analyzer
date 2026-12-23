# AGENTS.md

AI コーディングエージェント共通の作業ルールと参照先。**このファイルを正とする**
（`CLAUDE.md` はこれをインポートするだけ）。毎回読み込まれるので、詳細な仕様はここに書かず `docs/` に置く。

## プロジェクト概要

動画から字幕を自動生成・2言語同時再生、および GGUF VL モデルによる動画内容分析ができるデスクトップアプリ。

- **バックエンド**: Python + FastAPI（既定ポート 8765。使用中なら Electron が起動時に空きポートへ
  自動変更し、`BACKEND_PORT` / `LLAMA_CPP_PORT` / `LLAMA_CPP_VISION_PORT` 環境変数でバックエンドに渡す。
  レンダラーは preload の `electronAPI.backendUrl` で接続先を受け取る）
- **フロントエンド**: Electron
- **モデル**: faster-whisper（音声認識）、GGUF テキストモデル（翻訳・辞書）、GGUF VL モデル（動画レビュー）

## 環境

- Python: venv `.venv`。ベースは `runtime/python/python/`（python-build-standalone の CPython 3.11 を同梱）。
  `setup_python.bat` がダウンロード → venv 作成 → 依存インストールまで行う。**システムの Python / conda に依存しない**
  （venv の `home` が外部を指すと、その環境を消したとき起動不能になるため）。
  Electron は `.venv/Scripts/python.exe` を直接起動する（`BACKEND_PYTHON` 環境変数で上書き可）
- torch は Blackwell(sm_120) 対応のため cu130 ホイール: `pip install torch --index-url https://download.pytorch.org/whl/cu130`
- OS: Windows 11
- Shell: bash（Unix 構文を使う）
- GPU: CUDA があれば使用、なければ CPU にフォールバック

## ⚠️ 作業ごとに docs/ を更新する（最重要ルール）
**まとまった作業（機能追加・修正・方針変更など）が終わるたびに、必ず `docs/` 内の
該当ファイルを更新すること。** 更新を忘れない。

- [docs/plan/goals.md](docs/plan/goals.md) … 目的・要件・確定方針。**要件や方針が変わったときだけ**更新。
- [docs/plan/plan.md](docs/plan/plan.md) … これからやること（ロードマップ）。着手・完了で項目を移動する。
- [docs/plan/progress.md](docs/plan/progress.md) … 現在の状態・完了/未完了チェックリスト。**毎回**「最終更新」日付を更新。
- [docs/changelog.md](docs/changelog.md) … 変更履歴。**毎回**、その日の作業内容を新しい順（上）に追記。
- [docs/reference/](docs/reference/) … 仕様リファレンス。API・データ形式・画面構成・実装方針を**変えたときに**該当ファイルを更新。

日付は実際の当日の日付（YYYY-MM-DD）を使う。相対表現（「今日」等）は使わない。

## ⚠️ UI を変更するときは style-guide.md に従う（最重要ルール）

**フロントエンド（`frontend/`）の見た目に関わる変更をするときは、着手前に
[docs/design/style-guide.md](docs/design/style-guide.md) を読み、そのルールに従うこと。**
アートスタイル（色・タイポグラフィ・余白・角丸・アイコン・モーション・部品の作り）は
アプリ全体で一貫させる。ここが唯一の基準ドキュメント。

- 色は `common.css` のトークン経由で使う（生 HEX / 生 rgba を書かない。例外は §2-3）
- 文字サイズは 11 / 12 / 13 / 14、角丸・余白・寸法はガイドの表（§4・§5）から選ぶ
- アイコンは Lucide のみ（絵文字禁止）、stroke-width はガイドの表（§7）どおり。
  動的に DOM を生成したら `lucide.createIcons()` を呼ぶ
- 似て非なる部品を新設せず、既存コンポーネント（`.btn-ghost` / `.file-menu` /
  バッジ / 状態ドット等）を流用する
- **変更後は style-guide.md §14 のチェックリストを必ず通す**
- ガイドに無いパターンをどうしても新設するときは、**先に style-guide.md を更新してから**実装する

## ⚠️ テストにユーザーのフォルダ・ファイルを使わない（最重要ルール）

**テスト・動作確認・デバッグでは、ユーザーのフォルダやファイルを使わないこと。**
（`root_folder` やその履歴に入っているフォルダ、ユーザーの動画・字幕・`*.cache/`・
`*_report/`・`*_screenshot/` などすべて）

- テスト用の動画・字幕・フォルダは一時ディレクトリ（スクラッチパッド等）に自分で用意する
  （例: ffmpeg の `testsrc` / `sine` で短い合成動画を生成する）
- ユーザーのファイルを読み込み・上書き・リネーム・削除・ごみ箱移動の対象にしない。
  キャッシュやレポートの生成先にもしない
- 実データでの確認がどうしても必要なときは、実行前にユーザーに確認する

## 詳細リファレンス（該当する作業の前に読む）

| 作業内容 | 読むファイル |
|---|---|
| API エンドポイント・SSE イベントの追加や変更 | [docs/reference/api.md](docs/reference/api.md) |
| `data.json`・字幕・レポートなどの保存形式や出力先 | [docs/reference/data-formats.md](docs/reference/data-formats.md) |
| 処理パイプライン・モデル管理・VRAM・翻訳や VL の推論 | [docs/reference/architecture.md](docs/reference/architecture.md) |
| 画面の構成・操作・処理オプションの配置 | [docs/reference/frontend.md](docs/reference/frontend.md) |
| 個別機能の設計（チャット・レポート・動画の種類・翻訳精度など） | [docs/design/](docs/design/) |
| PowerShell で UTF-8 ファイルを読み書きする手順 | [docs/reference/powershell-file-io.md](docs/reference/powershell-file-io.md) |

## 重要なパス

| パス | 説明 |
|---|---|
| `models/hub/` | HuggingFace モデルキャッシュ（`HF_HOME=./models`） |
| `models/{name}/` | GGUF モデルフォルダ（サブフォルダを再帰スキャン）。設定 → ランタイム → モデルフォルダで別の場所を指定可（`settings.json` の `models_dir`。未指定ならここが既定） |
| `runtime/llama-server/` | llama.cpp の Windows ビルド（`backend/llama_server.py` が配下を自動検出。設定 → ランタイム からインストール可） |
| `runtime/python/` | 同梱 CPython 3.11（`.venv` のベース。`setup_python.bat` が取得） |
| `runtime/ffmpeg/` | ffmpeg が PATH に無い環境向けの同梱先（起動時に PATH へ追加） |
| `backend/runtime_manager.py` | ランタイムの状態検出・ダウンロード・展開 |
| `backend/` | Python バックエンドパッケージ |
| `backend/vram.py` | VRAM 制限ユーティリティ（全モデル共通） |
| `backend/align.py` | wav2vec2 CTC 強制アライメント（WhisperX 移植・エンジン=whisperx 時に使用） |
| `backend/model_catalog.py` | models/ フォルダスキャン・モデル一覧生成 |
| `backend/json_store.py` | `settings.json` / `data.json` の読み書き（排他・一時ファイル経由）。直接 `write_text` しない |
| `backend/outline.py` | 動画の種類プリセット（auto / presentation / talk / tutorial / footage）と、字幕主導の話題アウトライン生成。分析とレポートの両方が使う（→ docs/design/video-kinds.md） |
| `backend/report.py` | 動画レポート（章立て＋代表画像の 1 ページ Markdown）生成。シーン変化検出＋知覚ハッシュ間引き（→ docs/design/report.md） |
| `run_backend.py` | uvicorn 起動エントリーポイント（CUDA キャップ設定） |
| `start.bat` | Windows 起動スクリプト |
| `settings.json` | モデル選択・UI 設定の永続化（自動生成） |

## 依存パッケージの注意点

- ASR は `faster-whisper`（CTranslate2 エンジン、`transformers` 非依存）。`asr.py` は `WhisperModel` を使用
- CTranslate2 は CUDA12 の `cublas64_12.dll` / `cudnn64_9.dll` を要求するため、
  `nvidia-cublas-cu12` / `nvidia-cudnn-cu12` の wheel が必要。`asr.py` の `_add_nvidia_dlls()` が
  起動時に DLL 検索パスを通す（Windows）
- `transformers` は WhisperX 方式アライメント（`align.py` の wav2vec2）と `translator.py` の
  HF フォールバック経路で使用（どちらも遅延 import）。バージョンピンは不要
- torch は Blackwell(sm_120) 対応のため **cu130 ホイール**を使う
- **whisperx パッケージは導入禁止**: `torch~=2.8.0` 固定のため pip 導入すると
  cu130 torch が CPU 版にダウングレードされて GPU が壊れる。アルゴリズムは
  `backend/align.py` に移植済み（BSD-2 帰属明記）なのでそちらを使う
- pip 版 cuDNN（CTranslate2 用）と torch 同梱 cuDNN は混在するとクラッシュするため、
  `align.py` の wav2vec2 推論は `torch.backends.cudnn.flags(enabled=False)` で実行

## セキュリティ注意

- バックエンド API には Origin/Host ガードあり（`server.py` の `_local_only_guard`）。
  Electron レンダラー（file:// ページ）の Origin は `null` なので許可リストに含めている。
  外部サイトの Origin と非ローカル Host（DNS リバインディング）は 403
- モデル出力（動画内容由来＝信頼できないテキスト）を innerHTML に入れるときは必ず
  `renderMarkdown()`（内部で `sanitizeHtml()`）を通す
- `/cache/thumbnail` の `filename` は `scene_*.jpg` / `bookmark_*.jpg` のみ許可（パス区切り不可）。
  `/cache/image` は `Path.is_relative_to` でキャッシュフォルダ外参照を拒否
- Electron 側: `will-navigate` を禁止し `setWindowOpenHandler` は deny（モデル出力のリンクで
  アプリのウィンドウが外部ページへ遷移して preload の `electronAPI` が露出しないように）。
  http(s) リンクはレンダラーの委譲クリックで IPC `shell:openExternal` に渡し既定ブラウザで開く。
  IPC `fs:readFile` は `.srt` / `.vtt` の絶対パスのみ（50MB 上限）、`fs:trashItem` /
  `fs:showItemInFolder` は絶対パス文字列のみ受け付ける。`app:captureWindow` は保存先を
  main 側で固定（アプリフォルダ直下の `screenshot/`）し、レンダラーからはパスを受け取らない
- モデルフォルダのスキャン（`model_catalog._scan_models`）は 3 秒 TTL でキャッシュ。
  フォルダ変更・ランタイムインストール後は `invalidate_cache()` で捨てる
