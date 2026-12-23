# API・SSE リファレンス

バックエンド API の一覧と SSE イベント仕様。エンドポイントやイベントを変更したらここも更新する。

## API エンドポイント

### 字幕生成
- `GET  /health` — 起動確認
- `POST /cancel` — 実行中処理の中断要求。`{kind}`（`transcribe` / `refine` / `translate` / `analyze` / `report` /
  `qa` / `runtime`）でその種類だけ、本文なしなら全処理を止める。対象が実行中でなければ `accepted: false`。
  SSE 処理は `sse_response(gen, kind)` でジョブとして登録し、中断フラグはジョブごとに持つ
  （`backend/cancel.py`）。クライアント切断時は自分のジョブだけを中断する（→ docs/design/job-queue.md）
- `GET  /models` — 翻訳モデル一覧・状態
- `POST /models` — 翻訳モデル切り替え（`{translator: model_id}`）
- `POST /transcribe` — 動画→原文SRT（SSE）。`model` / `engine` を渡すとその処理だけに使う（省略時は設定の選択値）。エンジンが whisperx のときは
  faster-whisper 転写後に wav2vec2 強制アライメントで時刻を精密化（backend/align.py）。
  完了時に古い補正・日本語 SRT を `.bak` に改名し、元のパスを `done` の `retired` で返す（失敗は `transcribe_warning`）
- `POST /refine` — 原文SRT→補正SRT（翻訳モデルで保守的補正・時刻保持・SSE、任意）
- `POST /translate` — 原文/補正SRT→日本語SRT（SSE。どちらから訳しても `{動画名}.japanese.srt`）。`mode: "quality" | "fast"`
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
  一部サイドカーの失敗は `warnings` で返す。404/400（不正文字）/409（同名あり。大文字・小文字だけの変更は可）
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
partial           → {pass, stage, summary, scenes}（途中経過。毎回その時点の全体を持つので丸ごと置き換える。
                     pass: coarse / outline / refine、stage: reading / thinking / writing / refining。
                     字幕から章を作るときは coarse の scenes は空。確定した結果は done を使う）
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
