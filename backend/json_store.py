"""settings.json / data.json の読み書き。

「読んで一部を変えて書く」更新が重なると後勝ちで片方の変更が消えるため、更新は必ず
``update_json()`` を、読むだけなら ``read_json()`` を通す。書き込みは一時ファイル → 置き換えで行い、途中で落ちても
書きかけのファイルを残さない。
"""
import json
import os
import shutil
import threading
import time
from pathlib import Path
from typing import Callable

_lock = threading.RLock()


def _replace(tmp: Path, path: Path) -> None:
    # Windows では、ウイルス対策ソフトなどが開いている瞬間だけ置き換えが拒否されるので少し待って再試行する
    for attempt in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.02)


def read_json(path: Path):
    """JSON を読む。置き換えの瞬間に開いて失敗しないよう、更新と同じロックを取る。

    例外（FileNotFoundError / ValueError など）は呼び出し側で扱う。
    """
    with _lock:
        text = path.read_text(encoding="utf-8")
    return json.loads(text)


def _write(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        _replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def update_json(path: Path, change: Callable[[dict], dict | None]) -> dict:
    """path の JSON を読み、change(data) を適用して保存する。change が dict を返せばそれに差し替える。

    ファイルが無ければ空の dict から始める。JSON として壊れているときは、中身を
    ``{ファイル名}.broken`` に退避してから空で始める（黙って失わない）。
    読み取り自体に失敗したとき（ロック等）は、上書きせずに例外を送出する。
    """
    with _lock:
        data: dict = {}
        try:
            loaded = read_json(path)
            if not isinstance(loaded, dict):
                raise ValueError("トップレベルがオブジェクトではありません")
            data = loaded
        except FileNotFoundError:
            pass
        except ValueError as e:  # JSONDecodeError / UnicodeDecodeError を含む
            backup = path.with_name(path.name + ".broken")
            shutil.copy2(path, backup)
            print(f"[json_store] {path.name} が壊れているため {backup.name} に退避しました: {e}")
        result = change(data)
        if result is not None:
            data = result
        _write(path, data)
        return data
