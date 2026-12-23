# 進捗状況

最終更新: 2026-12-23

## 現在の状態（サマリ）

主要機能（字幕生成・翻訳・2言語プレイヤー・動画分析/チャプター・チャット）はすべて動作する状態。
直近1週間で以下を実施済み:

- 動画分析の途中経過をチャプターに仮表示。字幕からの章立てが必ず失敗していた不具合も修正（2026-12-23）。
  合成動画と実モデルで確認済み。**長い実動画とレポート生成の通しは未確認**

- 文字起こし〜レポートの各処理をキューで 1 件ずつ実行し、中止を処理単位にした（2026-12-23・docs/design/job-queue.md）。
  文字起こしは実モデル、画面は模擬 API で確認済み。**実際の LLM での通し確認は未実施**

- エージェント向けドキュメントを整理（2026-12-23）。AGENTS.md を正とし、CLAUDE.md は `@AGENTS.md` のみ、
  詳細仕様は `docs/reference/` に分割した

- チャット回答内の角かっこ付きタイムスタンプ（`[134:10]` 等）をクリックでシークできるようにした（2026-12-23）。
  変換ロジックは Electron のテストページで確認済み。**実際の回答での画面確認は未実施**

- 各処理（文字起こし・補正・翻訳・動画分析・レポート）に使ったモデルを data.json に記録し、詳細エリアの
  「スペック」内に「使用モデル」として表示するようにした（2026-12-23）。文字起こしは合成動画で記録を確認済み。
  **ほかの処理と画面表示は未確認**

- 修正: モデル未ロードから分析・チャット・レポートを始めたとき、モデルボタンの「ロード中」表示が
  処理の終わりまで残っていたのを、ロード完了の時点で戻すようにした（2026-12-23。画面での確認は未実施）

- ファイル一覧で動画・フォルダをドラッグ＆ドロップで別のフォルダへ移動できるようにした（2026-12-23）。
  ドロップ時に確認を出す。移動 API はダミーフォルダで確認済み。**画面でのドラッグ操作は未確認**

- 思考を段階で指定するモデル（Muse Glimmer 1.5）に対応（2026-12-23）。対応モデルを自動検出して
  `reasoning_effort` を送る。翻訳などは low 固定、動画分析とチャットは「思考の強さ」で選べる。
  マネージャ単体では実モデルで確認済み。**アプリ画面からの通し確認は未実施**

- llama.cpp を設定 → ランタイム から更新できるようにした（2026-12-23）。「更新を確認」→「更新」で同じ種類の
  最新ビルドを入れて使用バージョンに切り替える。あわせて llama.cpp の配布方式の変更（`releases/latest` が
  安定版を指し、バイナリは `nightly-tag.txt` が指すビルド側にある）に対応。ロジックはユニットテストと
  実 GitHub への読み取りで確認済み。インストール済みバージョンは一覧にして、行ごとに切り替え・削除できるようにした
  （削除はダミーフォルダで確認）。取得元として最新ビルド（開発版）も選べる（安定版が Muse Glimmer 1.5 の mmproj に未対応だったため）。
  **実際の更新（ダウンロード→展開→推論）と画面表示は未確認**

- 同梱 Python を 3.10 → 3.11 に変更（2026-12-12）。`setup_python.bat` を更新。
  スクラッチの 3.11 venv で依存のインストール・GPU（torch / CTranslate2）・backend の import・
  合成音声での faster-whisper → wav2vec2 整列まで確認済み。`.venv` も `setup_python.bat` で 3.11.16 に再構築し、
  アプリが起動することを確認（各機能の実機での通し確認はまだ）

- ステータスバーのリソース表示に表示・非表示トグル（`activity` アイコン・`show_sysinfo` で永続化）を追加（2026-10-21）
- F12 / Shift+F12 でアプリ画面のスクリーンショット（実ピクセル / 100% 相当）を `screenshot/` に保存（2026-10-21）。再生フレームの保存は F9 へ移動

- 動画読込ボタンを操作エリアから削除し、SRTの読込・解除をプレイヤーの「字幕」メニューへ移動（2026-09-12）

- 処理ごとのオプション行を実装（2026-09-12）。保存・復元、1行展開、処理中ロック、文字起こし設定失敗時の復元を Electron＋モックAPI で検証。実モデル推論は未実施（→ design/process-options.md）

- レポートのブックマーク掲載・画像抽出を廃止（2026-09-12）。既存書き出しは再生成で反映

- LLM 一覧の mmproj 照合を修正（2026-09-12）。複数量子化版の画像対応モデル14件の欠落を解消。回帰テスト4件成功、実モデルのロードは未確認

- アプリ全体のレビューと修正・最適化（2026-09-12 → changelog）。処理中の動画切り替えによる
  結果の混入、100 分以降の字幕が章立てから消える問題、外部リンクによるウィンドウ遷移、
  llama-server のエラー行の取りこぼし、レポート画像選定の O(n²)、モデルフォルダの
  毎バッチ再スキャン等を修正。フロントは `node --check` と静的確認のみで実機未確認

- ブックマーク追加後のタイトル自動フォーカスと Enter 保存（Shift+Enter 改行・IME 変換中は保存しない、2026-09-10）

- アプリアイコンを動画分解モチーフの3D画像へ更新（PNG・Windows用ICO、2026-09-10）

- 動画分析パイプラインの品質改善（json_schema 構造化出力・コンテキスト予算・
  timestamp スナップ・h:mm:ss バグ修正等 → design/video-analysis-review.md）
- 字幕翻訳の精度改善（先読み文脈・用語集・バッチ翻訳）と quality/fast モード
  （→ design/translation-accuracy.md）
- チャットの高速化（サムネール再利用・並列シーク抽出）・マルチターン・
  テンプレート質問チップ（→ design/qa-chat.md）
- 設定のポップアップ化・ランタイム管理（llama.cpp/Whisper/ffmpeg のインストールと切り替え）
- UI デザインの統一（トークン化 → design/style-guide.md）
- シーンサムネールのサーバー側生成（重複・前チャプター混入の修正）
- ファイルマネージャー（ルートフォルダ方式の動画一覧サイドバー・2026-07-18）
- プレイヤー UI 改善（コントロール2段化・シークバー全幅＋チャプター/ブックマークマーカー・
  ホバープレビュー・2026-07-18。プレビュー用 video はホバー中だけ読み込みコマ落ちを抑制・2026-11-08）
- 動画レポート（章立て＋代表画像の 1 ページ Markdown/HTML 書き出し。VL による章本文生成・
  画像選定まで実装・2026-09-10）
- 動画の種類プリセットと字幕主導の話題アウトライン（分析・レポート共通・2026-09-10）

**未実施の共通事項: 実動画・実モデルでの通し確認**（各節の未チェック項目と
[plan.md](plan.md) の「実機確認」を参照）。

## レポートの内容再構成（2026-09-12 → design/report.md）
- [x] `generate_synthesis`（要点・テーマ別・主要な事実）と形式設定 `report_layout`
- [x] md / html / report.json / プレビューの 4 か所を揃える。字幕だけでもレポート生成可
- [ ] 実動画・実モデルでの品質確認（テーマの粒度・times の精度・分析なしでの生成）

## レポートのモーダル表示（2026-09-12）
- [x] レポートタブを廃止し「レポートを表示」ボタン＋大きなモーダルに変更
- [ ] Electron 実機での表示確認（画像グリッド・スクロール・クリックでシーク→閉じる）

## アプリ全体レビュー（2026-09-12 → changelog）
- [x] バックエンド: cancel の状態管理・llama-server エラー行・タイムスタンプ 100 分超・
      レポート画像の差し替え／類似判定の高速化・スキャンキャッシュ・イベントループのブロック解消
- [x] フロント: 動画切り替え中の結果混入の防止（世代番号・開始時の動画を記憶）・SSE 切断検知・
      チャット描画のフレーム単位化・サムネールのブラウザキャッシュ・外部リンク／IPC の安全化
- [x] バックエンドの単体スモークと実起動での API 確認
- [ ] Electron 実機での通し確認（動画オープン→分析→切り替え→チャット→ブックマーク→レポート、
      チャット回答内リンクが既定ブラウザで開くこと、サムネールが再生成後に更新されること）

---

## 動画の種類と話題主導の章立て（2026-09-10 → design/video-kinds.md）
- [x] `backend/outline.py`（プリセット・アウトライン生成）と `VideoReviewer.text_infer`
- [x] 動画分析への組み込み（`video_kind`・`outlining` イベント・meta に種類と基準を保存）
- [x] レポートの章立て作り直し（`rebuild_chapters`・シーン検出の共用）
- [x] 設定 UI（動画の種類・作り直しチェック）
- [x] 実動画（Computex 12 分）で分析 6 章・レポート 5 章を確認
- [ ] auto の判定を場面変化の頻度・発話密度で presentation / talk に分ける
- [ ] 対談・チュートリアル・映像作品の実動画での確認
- [ ] Electron 実機での設定 UI と分析→チャプター表示の通し確認

## 動画レポート（2026-09-10 第1段階完了 → design/report.md）
- [x] `backend/report.py`: シーン変化検出＋知覚ハッシュ間引き＋1280px 抽出＋ Markdown/JSON/単一 HTML 書き出し
- [x] `POST /report/generate`（SSE）・「レポート」ボタン・`_report/` のサイドカー扱い
- [x] 合成動画（TestClient）と実動画（Computex 12 分）で生成確認
- [ ] Electron 実機でボタン→進捗→エクスプローラー表示の通し確認
- [x] 第2段階: VL による章ごとの本文生成と画像選定（2026-09-10。設定で ON/OFF・画像上限）
- [x] 実動画＋ロード済み VL モデル（Qwen3.8-27B）で 19 章 116 秒の通し確認
- [ ] 長尺動画（1 時間・50 章以上）での所要時間と本文品質の確認
- [x] 第3段階: アプリ内プレビュー（レポートタブ・クリックでシーク・2026-09-10）
- [ ] 第3段階の残り: 章単位の再生成・複数ページ化オプション・解像度の設定 UI
- [ ] レポート・チャプターの世代保持（再生成・再分析で上書きされる問題。→ plan.md「生成物のバージョン管理」）
- [ ] Electron 実機でレポートタブの表示・シーク・再生成の確認

## ファイルマネージャー（左サイドバーの動画一覧・2026-07-18 完了）
- [x] 行の右クリックで「…」メニューを開く（2026-09-10）
- [x] モデル管理ポップアップで最近使ったモデルを先頭グループに表示・項目クリックで即ロード（2026-09-10）
- [x] ポート使用中の自動切り替え（backend / llama-server。2026-09-10。Electron 実機での確認は未実施）
- [x] `POST /folder/list`（直下のみ・遅延読み込み）/ `POST /folder/search`（再帰・部分一致・上限300件）
- [x] `*.cache/`・`*_screenshot/`・隠しフォルダは一覧から除外（サイドカー方針）
- [x] 左サイドバー: ツリー表示・分析/字幕バッジ・サムネール・検索（フラット表示）・
      再生中ハイライト・トップバーで表示切り替え
- [x] `root_folder` / `show_file_panel` を ui-settings で永続化、`dialog:openFolder` IPC 追加
- [x] 処理完了時（文字起こし/補正/翻訳/保存）に親フォルダのバッジを自動更新
- [x] 幅のドラッグリサイズ（`file_panel_width` 永続化・ダブルクリックで既定幅）
- [x] 行の「…」メニュー: 名前の変更（`POST /file/rename`・サイドカー追随・
      data.json の video 更新・インライン編集）とごみ箱への移動（`shell.trashItem` IPC・
      動画はキャッシュ/字幕/スクリーンショットもまとめて移動）
- [x] 開いている動画のリネーム・削除はロック回避のため先にクローズ（リネーム後は自動再オープン）
- [x] エンドポイント・永続化・リネーム E2E は実サーバー＋テスト用フォルダで curl 検証済み
- [ ] Electron 実機での表示・操作確認は未実施
- [ ] 将来候補: タグ・ジャンルの横断検索（第2段階）

## プレイヤーコントロール2段化・シークバーマーカー（2026-07-18 完了）
- [x] コントロールを2段レイアウトに（1段目: シークバー全幅、2段目: 操作ボタン列）
- [x] シークバー上にチャプター（灰）・ブックマーク（橙）のティックマーカーを重ね描画
      （分析・チャプター編集・ブックマーク編集・動画ロードで再描画）
- [x] コントロール列の「マーカー」トグルで表示切り替え（`seek_markers` を ui-settings に永続化・既定 ON）
- [ ] Electron 実機での表示・操作確認は未実施

## WhisperX 方式アライメント（2026-07-18 完了）
- [x] `backend/align.py` 新設（WhisperX の wav2vec2 CTC 強制アライメントを移植、BSD-2 帰属明記）
- [x] エンジン選択（設定 → ランタイム、`asr_engine`、`POST /runtime/asr/engine`、既定は faster-whisper）
- [x] `/transcribe` に `loading_align_model` / `aligning` / `align_warning` SSE 追加
- [x] cuDNN 混在クラッシュの回避（wav2vec2 推論時のみ cuDNN 無効化）
- [x] 合成テスト・TTS 音声 E2E・SSE 通し・回帰・永続化を検証済み
- [ ] 実動画（長尺・日本語）での整列品質・処理時間の確認は未実施

## アプリ画面スクリーンショット F12 / Shift+F12（2026-10-21 完了）
- [x] IPC `app:captureWindow`（capturePage・実ピクセル / 論理サイズ・`screenshot/YYYYMMDD-HHMMSS[-N].png`）
- [x] Ctrl/Alt 併用無視・キーリピート／撮影中は受け付けない・空画像はエラー
- [x] 結果トースト（`.app-toast`・クリックでエクスプローラー表示・撮影前に消して写り込み防止）
- [x] 表示スケール 150% の実アプリで寸法・連写防止・`-2` 付与を確認
- [ ] トーストのクリック（エクスプローラー表示）の実機確認は未実施

## フレーム保存機能（2026-07-06 完了・2026-10-21 に F12 → F9 へ移動）
- [x] POST /screenshot（ffmpeg 入力シーク・フル解像度・`{動画名}_screenshot/` に保存）
- [x] ファイル名 `{動画名}_{HH-MM-SS.mmm}.{png|jpg}`、末尾/超過時刻のクランプ
- [x] 設定ポップアップに「プレイヤー」セクション追加（保存形式 png/jpg、ui-settings 永続化）
- [x] 合成動画＋TestClient でエンドポイント経由のテスト済み
- [ ] 実アプリ（Electron）で F9 押下の動作確認は未実施

## シーンサムネールのサーバー側生成（2026-07-04 完了）
- [x] 重複・前チャプター混入の原因特定（seeked とフレーム描画のレース）
- [x] POST /cache/thumbnails/generate（ffmpeg 入力シーク・並列4・480px）
- [x] フロントの canvas キャプチャを置き換え、/cache/image に no-store 付与
- [x] 合成動画での実生成テスト済み
- [ ] 実動画での確認（分析を一度実行してサムネールが正しいか）は未実施

## チャットのテンプレート質問チップ（2026-07-04 完了）
- [x] 固定テンプレート（要約・重要ポイント）は即表示
- [x] 内容ベースの質問は /review/questions で遅延生成（未ロード時は固定のみ、
      回答後は会話を踏まえたフォローアップに更新、キャッシュには保存しない）
- [x] チップの配置を入力欄上の常時表示から、会話履歴の末尾（最後の回答の直後）へ変更
      （2026-09-10。回答生成中は非表示）
- [ ] 実モデルでの質問品質の確認は未実施

## UI スタイルガイド（2026-07-03 明文化 → 2026-08-11 統合）
- [x] デザインルールを `docs/design/style-guide.md` に明文化
      （旧 `ui-design-guidelines.md` を統合・改題。UI に関する基準はこの1ファイルに一本化）
- [x] トークン化・意味色/青系/フォーカスの統一・絵文字除去・文字サイズ/角丸の是正を実装
      （トークン・フォーカス・バッジは common.css に集約済み）
- [x] レイアウト・コンポーネント規約・実装ルール・変更時チェックリストを追記（2026-08-11）
- [x] CLAUDE.md / AGENTS.md に「UI 変更時は style-guide.md に従う」ルールを明記（2026-08-11）
- [ ] 残: インラインスタイルのクラス抽出と common.css 分離、ライトテーマ、
      文字サイズ逸脱（ファイルツリーの 12.5/10.5/10px）の是正
- [ ] 実アプリでの見た目確認（特にモデルピルのグラデ変更と辞書ツールチップの配色）は未実施

## チャット（Q&A）の高速化とマルチターン対応（2026-07-03 完了）
- [x] 分析キャッシュのサムネールを QA フレームに再利用（ffmpeg 不要で即開始）
- [x] uniform 抽出を並列シーク化（全編デコード廃止、実測 8枚 0.13秒/60秒動画）
- [x] 直近3ターンの履歴をプロンプトに同梱（動画切り替えでリセット）
- [x] 仕組みを docs/design/qa-chat.md にまとめた
- [ ] 実動画・実モデルでの体感確認は未実施（3-5 の時刻依存密サンプリングは任意のまま）

## ランタイムの手動選択対応（2026-07-03 完了）
- [x] llama-cpp: ビルド一覧（推奨マーク＝ドライバ CUDA 基準）から選択インストール
- [x] llama-cpp: インストール済みバージョンの切り替え（settings.json `llama_version`）
- [x] llama-cpp: 更新の確認と更新（同じ種類の最新ビルドを入れて切り替え。2026-12-23）
- [x] llama-cpp: インストール済みバージョンの一覧表示と削除（2026-12-23）
- [x] llama-cpp: 取得元の切り替え（安定版 / 最新ビルド。2026-12-23）
- [x] Whisper: モデル一覧（tiny〜large-v3-turbo）から選択インストール・使用モデル切り替え
- [x] ロジックはユニットテスト済み（推奨判定・選択解決・バリデーション）、live API 確認済み
- [ ] UI からの通し操作（切り替え→文字起こし/分析）の実機確認は未実施

## モデルフォルダの指定（2026-08-23 完了）
- [x] `settings.json` の `models_dir`（空文字＝既定の `models/`）でスキャン先を切り替え
- [x] `backend/model_catalog.py` を `models_dir()` 解決に変更（フォルダ直下の GGUF も検出）
- [x] `POST /runtime/models-dir`（バリデーション＋選択中モデルの再同期）／
      `GET /runtime/status` に `models_dir` を追加
- [x] 設定 → ランタイムに「モデルフォルダ」行（パス表示・GGUF 数・選択・既定に戻す）
- [ ] Electron 実機での通し確認（外部フォルダ選択→モデル一覧更新→ロード→推論）は未実施

## ランタイム管理（2026-07-03 完了）
- [x] `backend/runtime_manager.py`（状態検出・ダウンロード・展開・zip-slip 対策）
- [x] `GET /runtime/status` / `POST /runtime/install`（SSE 進捗）
- [x] llama-server の実行フォルダを `runtime/llama-server/` 配下の動的検出に変更
- [x] 設定モーダルに「ランタイム」セクション（状態表示＋インストールボタン＋進捗）
- [x] 状態検出・アセット選択・zip-slip はユニットテスト済み
- [ ] 実ダウンロードの通し確認（GitHub からの取得・展開）は未実施

## 設定 UI のポップアップ化（2026-07-03 完了）
- [x] 設定ページを廃止し、左ナビ＋右コンテンツの2カラム・ポップアップに変更
- [x] 背景の暗転＋ぼかしをモデル管理ポップアップと統一
- [x] Esc / 背景クリックで閉じる対応
- [ ] 実アプリでの表示確認（Electron 起動での見た目チェック）は未実施

## 翻訳モード切り替え（2026-07-03 完了）
- [x] quality（従来）/ fast（用語集・動画文脈なし、文脈2ペア＋先読み1行＋バッチ12行）
- [x] 設定 → 字幕 の「翻訳モード」で切り替え、`translation_mode` として永続化
- [ ] fast モードの実測（速度・品質差）は未確認

## 字幕翻訳の精度改善（2026-07-03 完了）
- [x] 設計を `docs/design/translation-accuracy.md` にまとめた
- [x] 1/2: 先読み文脈（次2行）＋構造化1メッセージ化（擬似会話履歴を廃止）
- [x] 7: 翻訳 system prompt に字幕制約を明文化、finish_reason 打ち切り検知
- [x] 3: 分析キャッシュ meta と用語集（json_schema 生成）を system prompt に注入
- [x] 5: 8行バッチ翻訳（json_schema、検証失敗時は行単位フォールバック）
- [ ] 4（文単位の再グルーピング）と 6（ASR 側改善）は効果を見て判断
- [ ] 実動画での品質確認（改善前後の japanese.srt 比較）は未実施

## AI 動画分析パイプラインのレビューと改善実装（2026-07-03 完了）
- [x] 現状把握（video_reviewer.py / server.py / llama_server.py / vram.py / app.html）
- [x] 改善提案を `docs/design/video-analysis-review.md` にまとめた（優先度・着手順付き）
- [x] 2-4: タイムスタンプ解析一本化（h:mm:ss 対応、scenes 全損バグ修正）
- [x] 2-3 / 3-2: json_schema 構造化出力 + finish_reason 検知と SSE 通知
- [x] 2-1 / 3-4: コンテキスト予算による自動削減 + 縮小の SSE 可視化
- [x] 2-2: transcript の時間等間隔サンプリング（長編対策）
- [x] 3-1 / 3-3 / 3-6: キャッシュキー修正・timestamp スナップ・入力バリデーション
- [x] CLAUDE.md の SSE 仕様を現状に同期
- [ ] 3-5（QA の質問依存フレーム選択）と 4節（低優先）は任意対応として保留

## `bin/` → `runtime/` リネーム（2026-07-03 完了）
- [x] フォルダ名変更（llama.cpp 一式は `runtime/llama-server/` 配下のまま）
- [x] `backend/llama_server.py` の `LLAMA_CPP_DIR` デフォルトパス更新
- [x] `.gitignore` を `runtime/` に更新

## チャプター保存を cache に一本化（2026-06-12 完了）
- [x] `.toc.json` の書き込みを廃止（保存は `video.cache/data.json` のみ）
- [x] `POST /review/toc/save` / `POST /review/toc/build`（フロント未使用のレガシー）を削除
- [x] `POST /review/toc/load` は旧 `.toc.json` の読み取り専用フォールバックとして存続
- [x] CLAUDE.md / README.md 更新、`py_compile` OK
- 副産物: 残課題だった refine ループ重複（analyze / toc/build）は toc/build 削除で解消

## コードレビュー指摘の修正（2026-06-12 完了）
- [x] API 保護: Origin/Host ガード追加、CORS 絞り込み、thumbnail filename サニタイズ、
      cache/image の `is_relative_to` 化（curl で全パターン実機検証済み）
- [x] 中止フラグ残留の解消（`sse_canceled()` で canceled 送出時に `clear_cancel()`）
- [x] `/review/toc/build` に `clear_cancel()` と `CanceledError` 処理を追加
- [x] QA の Enter 連打ガード、Markdown サニタイズ（XSS 対策）、サムネール `seeked` タイムアウト
- [x] lucide / marked を `frontend/vendor/` にローカル同梱（CDN 依存解消）
- [x] corrected.srt のみで字幕生成可、辞書 max_tokens 256、ffmpeg エラー詳細化、`qa_frames()` 削除
- [x] 残課題のうち refine ループ重複は toc/build 削除（2026-06-12）で解消
- [ ] 残課題: `vram.py` キャップの実効性見直し
      （llama-server・CTranslate2 には効かない。torch 依存の整理も検討）

## 実行中処理の中止ボタン（進行中の推論も即停止・2026-06-03 完了）
- [x] `backend/cancel.py`: グローバル中断フラグ（Event）＋ `CanceledError`
- [x] `server.py`: `POST /cancel`、各ハンドラで `clear_cancel()`＋`CanceledError`→`canceled` 送出
- [x] `llama_server.py`: `chat()` ストリーミング化、トークン行ごとに中断確認→接続クローズで生成停止
- [x] `asr.py`: セグメント走査で中断確認
- [x] `app.html`: 中止ボタンは `POST /cancel` 方式（fetch abort はしない＝推論中 unload 事故回避）
- [x] `py_compile` / 実 import / フラグ動作を検証
- 既知の制約: プロンプト処理中（最初のトークン前）は反映されず、生成開始後にほぼ即停止

## 動画分析「内容のまとめ」(detail) 追加（2026-06-03 完了）
- [x] `video_reviewer.py`: JSON スキーマ・指示文・salvage に `detail` を追加
- [x] `server.py`: `/review/analyze` result に `detail`、UISettings に `analysis_detail_expanded`（既定 false）
- [x] `app.html`: 概要の下に折りたたみ「内容のまとめ」セクション、meta 経由で受け渡し・Markdown 描画
- [x] 空のときはセクション非表示、既存キャッシュは影響なし、`py_compile` OK
- 未検証: 実モデルが detail を期待どおり充実して出力するかは実機確認が必要

## 文字起こしのローカル LLM 補正（2026-06-03 完了）
- [x] `translator.py`: `REFINE_SYSTEM_PROMPT`（保守的）＋ `refine()` 追加、`get_prompts()` に登録
- [x] `server.py`: `POST /refine`（セグメント単位・時刻保持・前後5件文脈）→ `video.corrected.srt`
- [x] `app.html`: 「補正」ボタン追加、翻訳は `correctedSrtPath` 優先、再オープン時 corrected 自動検出
- [x] `.gitignore` に `*.corrected.srt` 追加、生 ASR は残す方針
- [x] `py_compile` で構文検証OK
- 未検証: 実モデルでの補正品質（保守性・ハルシネーション有無）は実機確認が必要

## 字幕 SRT を cache フォルダに集約（2026-06-03 完了）
- [x] `subtitle.py`: `make_output_path()` を `{stem}.cache/` 配下に、`save_srt()` に親フォルダ自動作成を追加
- [x] `app.html` `tryAutoLoadSrt()`: cache 内優先＋旧・横置きフォールバック（後方互換）
- [x] `/translate` は親フォルダ基準のため変更不要、`.gitignore` も基底名一致で対応済み
- [x] パス生成を venv python で検証（`D:\foo\video.cache\video.original.srt`）

## Q&A の字幕参照改善（embedding なし・2026-06-02 完了）
- [x] 長尺で transcript が先頭3000字固定だった問題を、質問キーワードによる関連行抽出で解消
- [x] `video_reviewer.py`: `_tokenize_query` / `_select_relevant_transcript` 追加、`_build_qa_prompt` で使用
- [x] 一致ゼロ時は全編等間隔サンプリング、TS無し形式は先頭切り出しへフォールバック
- [x] ロジック検証OK（関連行抽出・均等サンプリング・短文素通し）
- 今後の選択肢: 必要ならシーン単位検索→字幕チャンク embedding へ段階的拡張

## ASR 移行（Qwen3-ASR → faster-whisper large-v3）

計画は [plan.md](plan.md) を参照。**2026-05-31: ASR は Whisper 一本化に決定**（Gemma 4 は不採用）。

### フェーズ 0: 事前検証・モデル選定（完了）
- [x] 検証用 venv `.venv-gemma`（torch 2.12.0+cu130 / Python 3.10.19）
- [x] Gemma 4 E2B を検証: 英語・日本語とも書き起こし品質は実用レベル（RTF 0.13–0.19, VRAM 10.4GB）
  - ただしタイムスタンプ非対応。プロンプト指示の時刻は不正確（[00:09]→実際21秒）で却下
- [x] faster-whisper large-v3 を検証: 品質◎・**単語時刻が正確**（「カメラ」21.94s≒正解21s）・RTF 0.10・VRAM ~3GB
- [x] 比較の結果 **Whisper を採用**（タイムスタンプ/長尺一括/軽量で優位）

作業ブランチ: `feat/asr-whisper`

### フェーズ 1: 環境整備（conda → venv 本番化）（完了）
- [x] 本番 venv `.venv` をクリーン構築（Python 3.10 / torch cu130 / requirements.txt）。`import backend.server` 成功
- [x] requirements.txt 更新（qwen-asr/torchaudio/soundfile/qwen-vl-utils 削除、transformers ピン解除、faster-whisper + nvidia-cublas/cudnn-cu12 追加）
- [x] start.bat（.venv 有効化）/ CLAUDE.md（環境・アーキ図・依存注意点）更新

### フェーズ 2: asr.py 書き換え（Qwen3-ASR → faster-whisper）（完了）
- [x] WhisperModel(large-v3-turbo) へ置換、CUDA DLL パス処理、ForcedAligner撤去
- [x] 単語タイムスタンプから句読点・長さ基準で字幕セグメント生成（_words_to_segments）
- [x] 本番 .venv で実機検証: 18セグメント・時刻正確（カメラ=21.76s）・RTF~0.02

### フェーズ 3: 後片付け・ドキュメント
- [x] CLAUDE.md アーキ図・依存注意点更新
- [x] アプリ全体（Electron UI → /transcribe）でのE2E動作確認
  （UI操作で /transcribe 200 → 18セグメント書き起こし → アンロード、エラーなし。turbo で高速）
- [x] feat/asr-whisper を main へマージ（fast-forward）
- [x] 長尺ポーズ時の字幕間延びを修正（GAP_FLUSH_SEC=8s で区切り。「あとね、」16秒→解消）
- [x] 検証用 .venv-gemma を削除（5.34GB 解放）
- [x] transformers/accelerate 依存を撤去（HFフォールバックを遅延import化、requirements/.venvから削除）
- [x] バグ修正: D&Dで分析済み動画を開くとサムネール/分析結果が読み込まれない（未定義関数呼び出し）
- [x] リファクタ: llama-server 管理を共通化（backend/llama_server.py に統合、重複~330行削減）
- [x] 機能: 設定画面にシステムプロンプト閲覧（読み取り専用、GET /prompts）を追加
- [x] 機能(フェーズB): システムプロンプトのユーザー上書き。data/prompts.json に保存、
  編集可は system 4つ（翻訳/辞書/分析/Q&A）、デフォルト不変・リセット可
- [x] 機能拡張: 名前付きプリセットを複数作成・切替・削除（旧単一上書きは自動移行）
- [ ] 旧Qwen関連の残骸確認、gemma検証スクリプト(scripts/test_gemma_asr.py)の要否
- [ ] リモートへ push（リファクタ＋プロンプト閲覧分）
