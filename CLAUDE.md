# CLAUDE.md

Claude Code がこのプロジェクトで作業する際の参照ドキュメント。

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

日付は実際の当日の日付（YYYY-MM-DD）を使う。相対表現（「今日」等）は使わない。

## ⚠️ UI を変更するときは style-guide.md に従う（最重要ルール）

**フロントエンド（`frontend/`）の見た目に関わる変更をするときは、着手前に
[docs/design/style-guide.md](docs/design/style-guide.md) を読み、そのルールに従うこと。**
アートスタイル（色・タイポグラフィ・余白・角丸・アイコン・モーション・部品の作り）は
アプリ全体で一貫させる。ここが唯一の基準ドキュメント。

- 色は `common.css` のトークン経由で使う（生 HEX / 生 rgba を書かない）
- 文字サイズは 11 / 12 / 13 / 14、角丸・余白・寸法はガイドの表から選ぶ
- アイコンは Lucide のみ（絵文字禁止）、stroke-width はガイドの表どおり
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
| `backend/outline.py` | 動画の種類プリセット（auto / presentation / talk / tutorial / footage）と、字幕主導の話題アウトライン生成。分析とレポートの両方が使う（→ docs/design/video-kinds.md） |
| `backend/report.py` | 動画レポート（章立て＋代表画像の 1 ページ Markdown）生成。シーン変化検出＋知覚ハッシュ間引き（→ docs/design/report.md） |
| `run_backend.py` | uvicorn 起動エントリーポイント（CUDA キャップ設定） |
| `start.bat` | Windows 起動スクリプト |
| `settings.json` | モデル選択・UI 設定の永続化（自動生成） |

## 処理オプションの配置

文字起こし・字幕生成・動画分析・レポートの実行条件は、操作エリアの各処理行で変更する。
旧「設定 → 動画分析」の項目と翻訳モードは各行へ移動済み。ランタイムはインストール用、文字起こしの使用モデル・エンジンは処理行で選択する。
詳細は [docs/design/process-options.md](docs/design/process-options.md) を参照。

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

## API エンドポイント

### 字幕生成
- `GET  /health` — 起動確認
- `POST /cancel` — 実行中処理の中断要求（全 SSE 処理共通。`backend/cancel.py` のフラグを立てる。
  SSE 処理が実行中でなければ無視して `accepted: false` を返す。SSE 処理は `sse_response()` の
  共通ラッパーで `begin_job / end_job` を登録し、終了時にフラグを自動でクリアする。
  クライアント切断時は中断フラグを立ててワーカーを止める）
- `GET  /models` — 翻訳モデル一覧・状態
- `POST /models` — 翻訳モデル切り替え（`{translator: model_id}`）
- `POST /transcribe` — 動画→原文SRT（SSE）。エンジンが whisperx のときは
  faster-whisper 転写後に wav2vec2 強制アライメントで時刻を精密化（backend/align.py）
- `POST /refine` — 原文SRT→補正SRT（翻訳モデルで保守的補正・時刻保持・SSE、任意）
- `POST /translate` — 原文/補正SRT→日本語SRT（SSE）。`mode: "quality" | "fast"`
  （quality=用語集＋動画文脈＋文脈5ペア＋先読み2行、fast=用語集・動画文脈を省略し
  文脈2ペア＋先読み1行・バッチ12行の軽量動作。設定 → 字幕 の翻訳モードで切り替え）
- `POST /lookup` — 単語辞書検索（翻訳モデルを共用）

### 動画レビュー
- `GET  /review/models` — VL モデル一覧・状態（`recent`: 最近使ったモデル ID・新しい順）
- `POST /review/models` — VL モデル切り替え（`model_history` に記録）
- `POST /review/load` — VL モデルを明示的にロード
- `POST /review/unload` — VL モデルを VRAM から解放
- `POST /review/analyze` — 動画分析（SSE）。`reasoning_effort`（`low`（既定）/ `medium` / `high` / `xhigh`）は
  思考を段階で指定するモデルにだけ効く（`/review/qa` も同じ）。`video_kind`（既定 auto）が話題主導の種類で字幕があるときは
  coarse パスのあと `outlining` イベントを流し、字幕から話題アウトラインを作って映像主導の scenes を
  置き換える（refine は行わない）。結果に `video_kind` / `chapter_basis` を含む（→ docs/design/video-kinds.md）
- `POST /review/qa` — 動画への質問（SSE）。`history` で直近ターンを渡すマルチターン対応。
  `bookmarks`（ユーザーのしおり `[{time_sec, title, comment}]`）を渡すと
  「ユーザーが付けたしおり」ラベル付きセクションとしてプロンプトに挿入される。
  フレームは「メモリキャッシュ → 分析キャッシュのサムネール → ffmpeg 並列シーク抽出」の
  順で取得（詳細: docs/design/qa-chat.md）。回答内の角かっこ付きタイムスタンプ（`[1:23]` / `[134:10]` /
  `[1:02:03]` / 範囲 `[1:00〜2:30]`）はフロントが `linkifyTimestamps()` でリンク化し、クリックでその位置へ
  シークする（2 つ組は 分:秒、3 つ組は 時:分:秒。かっこ無しの時刻・動画の長さを超える時刻は対象外）
- `POST /review/questions` — チャットのテンプレート質問チップ用のおすすめ質問を生成
  （`bookmarks` を渡すとしおりの場面に関連する質問も候補になる）
  （非SSE・テキストのみの軽量推論）。**モデル未ロード時はロードを誘発せず空を返す**
  （フロントは固定チップのみ表示）。回答完了後は会話履歴を踏まえたフォローアップに差し替え。
  質問はキャッシュ（data.json）には保存しない
- `POST /review/toc/load` — 旧形式 `.toc.json` の読み込み（後方互換・読み取り専用。保存は `/cache/save` に一本化済み）

### キャッシュ
- `POST /cache/save` — `{動画名}.cache/data.json` を保存（上書き）
- `POST /cache/load` — `data.json` を読み込み（404 = キャッシュなし）
- `POST /cache/patch` — 既存 `data.json` に部分マージ（transcript 更新等）
- `POST /cache/thumbnails/generate` — シーン開始時刻のサムネールをサーバー側で生成
  （ffmpeg 入力シーク。旧フロント canvas キャプチャの置き換え。分析完了後に呼ばれる）
- `POST /cache/thumbnail` — base64 画像を `thumbnails/{filename}` に保存（手動シーン等の残置経路）
- `POST /cache/bookmarks/thumbnail` — ブックマーク時刻のサムネールをサーバー側で生成
  （`{video_path, time_sec, name}`。ffmpeg 入力シーク・最大辺480px・末尾クランプ。
  name は `bookmark_*.jpg` のみ許可）
- `POST /cache/thumbnail/delete` — `thumbnails/` 内のブックマーク画像を削除
  （`bookmark_*.jpg` のみ。シーンサムネールは対象外。存在しない場合も成功扱い）
- `GET  /cache/image?video_path=...&name=...&v=...` — サムネール画像ファイルを返す
  （`Cache-Control: private, max-age=86400`。同名上書きに備えてフロントが `v`（動画オープン・
  再生成のたびに更新する版）を付けるので、一覧の再描画で毎回取り直さない）

### ファイル一覧（ファイルマネージャー）
- `POST /folder/list` — フォルダ直下のサブフォルダ・動画一覧（再帰しない。ツリーの遅延読み込み用）。
  `analyzed` 判定の data.json 解析は (mtime, size) でメモリキャッシュする。
  動画ごとに `analyzed` / `has_original_srt` / `has_japanese_srt` / `thumbnail`（scene_0.jpg）/
  `thumbnail_mtime`（一覧サムネール URL のキャッシュキー）を返す。
  `analyzed` は data.json の内容（meta / scenes / toc の有無）で判定（ブックマークだけの
  data.json を分析済みと誤表示しないため）。字幕・サムネールは存在チェックのみ。
  `*.cache/`・`*_screenshot/`・`*_report/`・隠しフォルダは一覧から除外
- `POST /folder/search` — ルート配下を再帰走査しファイル名部分一致で動画を検索
  （`{root, query}`。上限300件・`truncated` フラグ・`rel_dir` 付き）
- `POST /file/rename` — 動画/フォルダのリネーム（`{path, new_name}`）。動画はサイドカー
  （`.cache/` とその中の SRT・旧横置き SRT・`_screenshot/`・data.json の `video` フィールド）も
  一緒にリネーム。動画本体を先にリネームするため、再生ロック等で失敗してもサイドカーは無傷。
  一部サイドカーの失敗は `warnings` で返す。404/400（不正文字）/409（同名あり）
- `POST /file/move` — 動画/フォルダを別のフォルダへ移動（`{path, dest_dir, root}`。名前は変えない）。
  動画はサイドカー（`.cache/`・`_screenshot/`・`_report/`・旧横置き SRT）も一緒に移動。同じドライブ内の
  リネームのみでコピーはしない。`root` 指定時は移動元・移動先ともその配下に限る（400）。
  同じ場所・自分自身の中・管理フォルダの中は 400、移動先に同名（動画はサイドカーも含む）があれば
  何も動かさず 409。動画本体を先に動かすので再生ロック等で失敗（500）してもサイドカーは無傷。
  一部サイドカーの失敗は `warnings` で返す
- `*.cache/`・`*_screenshot/`・`*_report/` はサイドカーとしてリネーム・移動・削除に追随する
- 削除はバックエンドではなく Electron の `shell.trashItem`（IPC `fs:trashItem`）で
  OS のごみ箱に移動（完全削除はしない）。動画はサイドカーもまとめて移動

### 設定
- `GET  /ui-settings` — UI 設定取得（volume / playback_rate / frame_mode / screenshot_format /
  root_folder / show_file_panel / video_kind / reasoning_effort / report_use_llm / report_rebuild_chapters /
  report_images_per_chapter / report_layout / show_sysinfo 等。`video_kinds` に種類の選択肢）
- `POST /ui-settings` — UI 設定保存

### 動画情報
- `POST /video/info` — 動画のスペックを ffprobe で返す（`{video_path}` →
  解像度・duration・ファイルサイズ・映像/音声コーデック・映像プロファイル・ビット数・fps・ビットレート等。
  プレイヤー下の詳細エリアの「スペック」セクションが動画オープン時に取得）

### スクリーンショット
- `POST /screenshot` — 再生位置のフレームを ffmpeg 入力シークでフル解像度保存（F9）。
  保存先は動画と同じ場所の `{動画名}_screenshot/`、ファイル名は
  `{動画名}_{HH-MM-SS.mmm}.{png|jpg}`（形式は ui-settings の `screenshot_format`）。
  末尾・範囲外の時刻は `duration - 0.1` にクランプ

### 動画レポート
- `POST /report/load` — 生成済み `report.json` を返す（`{video_path}` → `{data, report_path, html_path}`。無ければ 404）
- `GET  /report/image?video_path=...&name=images/...` — レポート画像を返す（`images/` 外は 403）
- `POST /report/generate` — 章立て（`chapters`）＋ `meta` ＋ `bookmarks` から
  `{動画名}_report/report.md`・`report.html`（画像 base64 埋め込みの単一ファイル）・`report.json`・
  `images/`（長辺 1280px JPEG）を生成（SSE・中止対応）。
  `rebuild_chapters`（既定 true・use_llm 時）なら先にシーン検出＋字幕から話題アウトラインを作り、
  その章でレポートを作る（プレイヤーのチャプターは変えない。`video_kind` で基準を指定）。
  ffmpeg シーン変化検出 → dHash＋画素差で類似画像を間引き → `use_llm`（既定 true）なら
  章ごとに VL モデルへ候補フレーム＋区間の字幕（日本語→補正→原文 SRT の順、無ければ
  `transcript`）を渡して本文（summary / points）と掲載画像・キャプションを json_schema で生成
  （`VideoReviewer.report_chapter`）。失敗した章は機械選定で続行。
  `layout`（`both`（既定）/ `thematic` / `timeline`）が `timeline` 以外で use_llm なら、章本文の後に
  全章のまとめ＋字幕サンプルからテキストのみ推論で「要点・テーマ別のまとめ（関連時刻と章画像の流用）・
  主要な事実」に再構成する（`report.generate_synthesis`）。分析していない動画（meta 空）の
  概要・ジャンル・タグもここから補うので、**字幕だけあれば分析なしでも生成できる**（`chapters` は空でよい）。
  イベント: (loading_model) / detecting_scenes / (outlining{kind,target}) / extracting{phase} / selecting /
  (generating{current,total,title} / report_warning) / (synthesizing) / writing /
  done{report_path,html_path,dir,chapters,images,stats} / canceled / error。詳細は docs/design/report.md

### ランタイム
- `GET  /runtime/status` — llama-cpp / Whisper モデル / ffmpeg のインストール状態
  （llama はインストール済みバージョン一覧 `versions` とフォルダサイズ `version_sizes`、whisper は選択可能モデル一覧を含む）。
  `models_dir` に GGUF モデルフォルダの状態（パス・既定かどうか・検出数）も含む
- `GET  /runtime/llama/builds` — llama.cpp の Windows ビルド一覧。取得元は settings.json の
  `llama_channel`（`stable`=安定版が指すビルド（既定）/ `latest`=最新の bNNNN ビルド（開発版）。
  直近 10 リリースのうち Windows ビルドが出そろっている最新のもの。公開直後のアップロード途中を避ける）。
  NVIDIA ドライバの対応 CUDA バージョン（nvidia-smi）以下で最大の CUDA ビルドに推奨フラグ。
  `releases/latest` は安定版（vX.Y.Z。アセットは `nightly-tag.txt` のみ）を指すので、そこに書かれた
  bNNNN ビルドのリリースをたどる（`tag` がビルド、`stable_tag` が安定版名）。リリース情報は 10 分
  メモリキャッシュ（`?refresh=1` で取り直し）。`update` に使用中バージョンとの比較結果
  （`available` / `current_build` / `latest_build` / 更新先の `asset`・`variant`・`version` /
  更新先がインストール済みかの `installed`）を含む。更新先は「同じ variant → 同じメジャーの
  CUDA で最大 → 推奨」の順で決める
- `POST /runtime/llama/select` — 使用する llama-server バージョンの切り替え
  （settings.json の `llama_version`。`LLAMA_CPP_DIR` 環境変数が最優先）
- `POST /runtime/llama/channel` — llama.cpp ビルドの取得元の切り替え（`{channel: "stable" | "latest"}`。
  settings.json の `llama_channel`。現在値は `/runtime/status` の `llama_cpp.channel`）
- `POST /runtime/llama/delete` — インストール済みの llama-server バージョンを削除（`{version}`。
  フォルダごと完全削除。使用中のバージョン・未インストール名は 400、llama-server が動作中で
  フォルダを掴んでいるときは 409。先にフォルダをリネームしてから消すので中途半端に残らない）
- `POST /runtime/whisper/select` — 使用する Whisper モデルの切り替え
  （settings.json の `whisper_model`。次回の文字起こしから反映）
- `POST /runtime/asr/engine` — 文字起こしエンジンの切り替え
  （`{engine: "faster-whisper" | "whisperx"}`。settings.json の `asr_engine`。
  whisperx は faster-whisper 転写＋wav2vec2 強制アライメント。整列モデル
  （ja 約1.2GB / en 約360MB 等）は初回文字起こし時に `models/hub/` へ自動ダウンロード。
  現在値と選択肢は `/runtime/status` の `whisper.engine` / `whisper.engines`、
  ja/en 整列モデルの取得状況は `whisper.align_models`）
- `POST /runtime/models-dir` — GGUF を探すフォルダの切り替え
  （`{path}`。空文字で既定の `models/` に戻す。存在しないフォルダは 400。
  settings.json の `models_dir`。変更後、選択中モデルが新フォルダに無ければ
  アンロードして先頭のモデルに戻す。現在値は `/runtime/status` の `models_dir`）
- `POST /runtime/install` — `{component, asset?, model?, activate?}` をダウンロード・インストール
  （SSE: resolving / downloading / extracting / canceled / done / error）。
  llama-cpp は asset でビルドを指定（アセット名に含まれるビルド番号のリリースから取得。省略時は安定版の推奨ビルド）。`activate: true` なら入れたビルドを
  使用バージョン（`llama_version`）にする（更新用。旧バージョンは残す）。whisper は model でモデルを指定、
  ffmpeg は BtbN ビルド固定

## キャッシュデータ形式（`{動画名}.cache/data.json`）

```json
{
  "video": "video.mp4",
  "duration": 3600.0,
  "transcript": "文字起こし全文テキスト",
  "meta": {
    "genre": "ジャンル",
    "summary": "動画全体の概要（1〜2文）",
    "detail": "内容のまとめ（概要より詳しい複数文／箇条書き）",
    "tags": ["タグ1", "タグ2"],
    "video_kind": "presentation",
    "chapter_basis": "topic",
    "analysis": {
      "model": "gguf:.../model.gguf", "model_label": "表示名",
      "analysis_mode": "speed", "frame_mode": "uniform",
      "reasoning_effort": null, "at": "2026-12-23T05:36:36+09:00"
    }
  },
  "scenes": [
    {
      "id": "scene_0",
      "start_sec": 0.0,
      "end_sec": 142.5,
      "label": "イントロダクション",
      "description": "説明",
      "thumbnail": "thumbnails/scene_0.jpg",
      "source": "auto"
    }
  ],
  "toc": [...],
  "provenance": {
    "transcribe": {"model": "large-v3-turbo", "engine": "whisperx", "align_model": null, "at": "..."},
    "refine":     {"model": "gguf:...", "model_label": "表示名", "at": "..."},
    "translate":  {"model": "gguf:...", "model_label": "表示名", "mode": "quality", "at": "..."},
    "report":     {"model": "gguf:...", "model_label": "表示名", "layout": "both", "at": "..."}
  },
  "bookmarks": [
    {
      "id": "bm_xxxxxxxx",
      "time_sec": 123.4,
      "title": "タイトル",
      "comment": "コメント",
      "thumbnail": "thumbnails/bookmark_bm_xxxxxxxx.jpg",
      "created_at": "2026-07-18T12:00:00.000Z"
    }
  ]
}
```

- `source`: `"auto"`（分析生成）または `"manual"`（手動追加）
- `bookmarks`: ユーザーが再生位置に打つしおり。チャプターと別レイヤーで、再分析でも
  保持される。編集・削除のたびに `/cache/patch` で bookmarks キーのみ即時保存
- `provenance`: 各処理に使ったモデルの記録。**サーバーが処理完了時に書く**（`_record_provenance`）。
  文字起こし・補正・翻訳・レポートが対象で、SSE の `done` にも同じ内容を `provenance` として載せる。
  `/cache/save` は丸ごと上書きだが、ディスク上の `provenance` は引き継ぐ（フロントの写しでは上書きしない）。
  補正・翻訳は SRT が `{動画名}.cache/` 内にあるときだけ記録する（横置き・外部の SRT は記録先が無い）。
  `provenance` だけの data.json は分析済み扱いにならない
- `meta.analysis`: 動画分析に使ったモデル等。`/review/analyze` の結果 `result.analysis` をフロントが
  meta に入れてチャプターと一緒に保存する（分析結果は下書き→保存方式のため provenance とは別経路）。
  `reasoning_effort` は思考の強さを指定できるモデルのときだけ入る
- 表示: 詳細エリアの「スペック」セクション内に「使用モデル」としてチップで並べる（チップの title に日時）。
  記録の無い以前の結果は表示しない
- キャッシュが存在しない場合は旧形式の `.toc.json` にフォールバック

## SSE イベント仕様

### `/transcribe`
```
loading_model       → ASR モデルが未ロードの場合のみ
extracting_audio    → 文字起こし開始
loading_align_model → {language, model}（エンジン=whisperx のみ。初回は HF ダウンロード込み）
aligning            → {current, total}（エンジン=whisperx のみ。セグメント単位で進捗更新）
align_warning       → {message}（未対応言語・整列失敗。元の時刻のまま続行し全体は失敗させない）
saving_srt          → {segments}
canceled            → ユーザーが POST /cancel で中断したとき
done                → {srt_path, segments}
error               → {message}
```

### `/translate`
```
loading_model     → Translator モデルが未ロードの場合のみ
building_glossary → 用語集を生成中（字幕全編の等間隔サンプルから固有名詞・専門用語を抽出）
glossary_done     → {terms: int}（生成失敗時はこのイベントなしで続行）
translating       → {current, total}（8行バッチ単位で進捗更新）
translate_warning → {message}（トークン上限打ち切り・バッチ検証失敗→行単位フォールバック等）
canceled          → ユーザーが POST /cancel で中断したとき
done              → {srt_path, total}
error             → {message}
```

### `/review/analyze`
```
loading_model     → VL モデルが未ロードの場合のみ
extracting_frames → {pass: "coarse"} / refine 時は {pass: "refine", current, total, range}
analyzing         → {count, interval, duration, mode, pass, analysis_mode}
outlining         → {kind, target}（video_kind が話題主導で字幕があるとき。字幕から章立てを生成中）
analyze_warning   → {pass, message}（トークン上限打ち切り・コンテキスト予算による
                     フレーム間引き/解像度削減・画像処理エラーの縮小リトライを通知）
refine_warning    → {message, current, total, range}（refine 失敗時、coarse 結果で継続）
canceled          → ユーザーが POST /cancel で中断したとき
done              → {result: {summary, detail, scenes, tags, genre, video_kind, chapter_basis, analysis}, meta}
error             → {message}
```
※ transcript はフロントエンドがリクエストで送る（analyze 内で ASR は行わない）

### `/review/qa`
```
loading_model
extracting_frames → フレームキャッシュ・分析キャッシュサムネールが使えない場合のみ
answering        → {count}
answer_delta     → {delta}（ストリーミング回答）
qa_warning       → {message}（トークン上限打ち切り・フレーム縮小の通知）
canceled         → ユーザーが POST /cancel で中断したとき
done             → {answer, meta}（meta: usage / finish_reason / tokens_per_sec 等）
error            → {message}
```

※ `canceled` は `/transcribe` `/refine` `/translate` `/review/analyze` `/review/qa` 共通の中断イベント。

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

## 出力ファイル命名規則

```
video.mp4
└── video.cache/
    ├── video.original.srt   （ASR 生成）
    ├── video.corrected.srt  （LLM 補正・任意。翻訳はこれを優先して使う）
    ├── video.japanese.srt   （翻訳生成）
    ├── data.json            （シーン・メタ・transcript キャッシュ）
    └── thumbnails/
        └── scene_N.jpg
└── video_report/            （レポート生成・ユーザー向け成果物。docs/design/report.md）
    ├── report.md        （正本）
    ├── report.html      （画像埋め込みの単一 HTML・md から派生）
    ├── report.json
    └── images/
```

字幕も解析成果物として `video.cache/` に集約する。読み込み時は cache 内を優先し、
旧・動画の横（`video.original.srt` 等）にあれば後方互換でフォールバックする。

## フロントエンド構成

| 要素 | 説明 |
|---|---|
| `frontend/pages/app.html` | 統合UI（字幕生成・2言語プレイヤー・動画レビュー・Q&A・チャプター編集） |
| トップバー | 左端にファイル一覧の表示切り替え、中央にモデル管理ボタン、右端にパネル切り替え（チャプター/チャット）と設定ボタン（設定ポップアップを開く）。タブ切り替えは廃止（プレイヤーのみ） |
| チャプターエリア | ヘッダーのタブで「チャプター」（LLM 生成シーン一覧・下書き→保存方式）・「ブックマーク」を切り替え |
| レポートモーダル | 分析パネル操作行の「レポートを表示」（生成済みのときのみ有効）で開く大きなポップアップ（`#reportModal`・設定モーダルと同じ暗転＋ぼかし、幅 1180px / 高さ 960px 上限）。`POST /report/load` で読んだ report.json を構造から描画し、章タイトル・目次・画像のクリックで再生位置へシークしてモーダルを閉じる。ヘッダーに「場所を開く」「再生成」「×」。Esc / 背景クリックで閉じる。生成完了時に自動で開く |
| シークバー | コントロール2段構成の1段目に全幅で独立表示（2段目が操作ボタン列）。マウスオーバーでサムネールプレビュー。チャプター位置（灰）・ブックマーク位置（橙）のティックマーカーを重ね描画し、コントロール列の「マーカー」トグルで表示切り替え（ui-settings `seek_markers`・既定 ON） |
| ブックマーク | ユーザーが再生位置に打つしおり。プレイヤーコントロール列またはブックマークタブ内のボタンで追加 → サーバー側 ffmpeg でサムネール生成 → 追加直後にタイトル・コメントのインライン編集を開く。行クリックでシーク、「…」メニューから編集・削除（サムネールも削除）。チャプターと違い即時保存（`/cache/patch`） |
| ファイル一覧パネル | 画面左端のサイドバー。ルートフォルダ（`root_folder`）配下の動画を実階層ツリーで表示（フォルダ展開時に `/folder/list` で遅延読み込み）。各行に分析済み・字幕バッジと分析サムネール。検索ボックス入力で `/folder/search` による配下フラット表示。行クリックで動画を開き、再生中はハイライト。`*.cache/` 等の管理フォルダは表示しない。右端をドラッグで幅調整（`file_panel_width` 永続化・ダブルクリックで既定幅）。ルートフォルダ選択はスプリットボタンで、右端キャレットから最近開いたフォルダ履歴（ui-settings の `root_folder_history`・最大10件）をプルダウン選択できる。各行の「…」ボタンまたは行の右クリックで開くメニューから場所を開く（エクスプローラーで選択表示・IPC `fs:showItemInFolder`）、名前の変更（インライン編集・Enter 確定 / Esc キャンセル）、ごみ箱への移動。開いている動画をリネーム・削除するときはロック解除のため先に閉じてから実行し、リネーム後は新パスで自動再オープン。行（動画・フォルダ）をドラッグして別のフォルダへドロップすると移動できる（`POST /file/move`。ドロップ先はフォルダ行＝そのフォルダ / 動画行＝その動画があるフォルダ / それ以外＝ルート。ドロップ時に必ず確認ダイアログを出す。開いている動画は閉じてから移動し新しい場所で開き直す。検索結果の表示中は無効） |
| 動画の種類 | 設定 → 動画分析 → 解析 の先頭。auto / プレゼン・講演・解説 / 対談・インタビュー・配信 / チュートリアル・画面操作 / 映像作品・Vlog・スポーツ。話題主導の種類は字幕の話題の切れ目で章を分け、章名も話題名になる（字幕が必要）。レポートは「レポート用に字幕から章立てを作り直す」で同じ仕組みを使う |
| 設定ポップアップ | 左に項目ナビ（動画分析 / 字幕 / プレイヤー / プロンプト / ランタイム / 情報）、右にパラメータの2カラム構成。背景は暗転＋ぼかし（backdrop-filter）。Esc / 背景クリックで閉じる |
| ランタイム設定 | 先頭に「モデルフォルダ」（GGUF の置き場所。パスと検出数を表示し、フォルダ選択／既定に戻すで切り替え）。llama-cpp はビルド一覧（CUDA/CPU/Vulkan 等・推奨マーク付き）から選んでインストールする。インストール済みバージョンは一覧（名前・サイズ）で表示し、行ごとの「使用」で切り替え、「削除」でフォルダごと削除できる（使用中の行は「使用中」バッジのみ）。「取得元」で安定版 / 最新ビルド（開発版）を選べる（更新と新規インストールの両方に効く。新しいモデルが安定版で読めないとき用）。「更新を確認」で取得元の最新と比べ、新しければ「更新」で同じ種類のビルドを入れて使用バージョンにする（旧バージョンは残るので一覧から戻せる・不要なら削除する。ロード中のモデルはロードし直すと新バージョンで動く）。Whisper は tiny〜large-v3-turbo から選んでインストール・使用モデルを切り替え（未インストールのモデルは適用時に自動ダウンロード）。文字起こしエンジン（faster-whisper 単体 / + WhisperX 整列）もここで切り替え（整列モデルは初回文字起こし時に自動ダウンロード）。進捗は行内表示、ステータスバーの中止ボタンで中断可（Whisper を除く） |
| モデル管理ポップアップ | VL モデルと翻訳モデルの選択・ロード・アンロード。リストの項目をクリックすると即ロード（ロードボタンは廃止。フッターはアンロードのみ）。最近使ったモデル（settings.json の `model_history`・新しい順・最大8件。`GET /review/models` の `recent`）を「最近使ったモデル」グループとして先頭に表示し、残りは「その他」に並べる |
| ステータスログ | 文字起こし・字幕生成・動画分析の状態を1行ずつ表示 |
| 中止ボタン | ステータスバー右側。実行中のみ表示。`POST /cancel` で `backend/cancel.py` のフラグを立て、推論ループ（ASR セグメント走査・llama.cpp ストリーム読取）が安全に停止してから unload する。停止すると SSE で `{status:'canceled'}` が届き各ハンドラが `markCanceled`。fetch の abort は使わない（推論中 unload 事故を避けるため） |
| レポート | 分析パネル操作行の「レポート」ボタン（章立てか字幕のどちらかがあるとき有効）。`POST /report/generate` で `{動画名}_report/` に 1 ページ Markdown＋単一 HTML＋画像を書き出し、完了時にレポートモーダルを開く。設定 → 動画分析 → レポート で VL による本文生成の ON/OFF と 1 章あたりの画像上限を指定。進捗はステータスバー（kind=report）、中止ボタン対応 |
| F9 | 再生位置のフレームを動画と同じ場所の `{動画名}_screenshot/` に保存（`POST /screenshot`。形式は設定 → プレイヤーで png/jpg を選択。結果はステータスバーに表示） |
| F12 / Shift+F12 | アプリ画面（Web ページの表示領域）のスクリーンショットをアプリフォルダ直下の `screenshot/` に PNG 保存（IPC `app:captureWindow`・main.js の `webContents.capturePage()`）。F12 は画面の実ピクセル（表示スケール 150% なら論理サイズの 1.5 倍）、Shift+F12 は 100% 相当の論理サイズに縮小。ファイル名 `YYYYMMDD-HHMMSS.png`（同じ秒は `-2`…）。Ctrl/Alt 併用は無視、撮影中・キーリピートは受け付けない。結果は右下のトースト（`.app-toast`）に出し、クリックでエクスプローラー表示。直前のトーストは消してから撮る |
| Ctrl+R / F5 | 開発用リロードショートカット（main.js で登録） |

## アイコン

Lucide Icons（`frontend/vendor/` にローカル同梱。marked も同様）を使用。絵文字は使わない。
`lucide.createIcons()` をスクリプト末尾と動的生成後に呼ぶこと。

- 方向性: フラット＋ややデフォルメ。stroke-width は基本 2.2（サイドバー 20px は 2、
  no-video 48px は 1.4、キャレットは 2.4）で統一する
- Lucide に無いアイコン（モデルのイジェクト ⏏ 等）は同じ stroke 流儀のカスタム
  インライン SVG で作り、`class="lucide"` を付けて共通 CSS（サイズ・stroke-width）を適用する。
  `createIcons()` は `<i data-lucide>` のみ置換するのでカスタム SVG はそのまま残る
- 文脈ごとのサイズ・stroke-width の一覧は
  [docs/design/style-guide.md](docs/design/style-guide.md) §7 を参照（そちらが基準）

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
