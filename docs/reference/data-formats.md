# データ形式・出力ファイル

`data.json` の形式と出力ファイルの命名規則。保存形式や出力先を変更したらここも更新する。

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
- `data.json` と `settings.json` は `backend/json_store.py` の `read_json()` / `update_json()` で読み書きする（同時更新で変更が
  消えないように）。JSON が壊れているときは `{ファイル名}.broken` に退避してから新しく書く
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

## 出力ファイル命名規則

```
video.mp4
└── video.cache/
    ├── video.original.srt   （ASR 生成）
    ├── video.corrected.srt  （LLM 補正・任意。翻訳はこれを優先して使う）
    ├── video.{corrected|japanese}.srt.bak  （文字起こしのやり直しで古くなった字幕。アプリは読まない。2 回目以降は .bak2 …）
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
