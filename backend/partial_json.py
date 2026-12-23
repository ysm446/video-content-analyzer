"""生成途中の JSON から、書き終わった部分だけを取り出す（動画分析の途中経過表示用）。"""
import json
import re


class PartialReader:
    """断片を feed() で足していき、完成した要素を items / summary に溜める。

    対象は ``{"summary": "...", "<list_key>": [{...}, {...}, ...]}`` の形。書きかけの要素は出さない。
    """

    def __init__(self, list_key: str):
        self._list_re = re.compile(rf'(?<!\\)"{re.escape(list_key)}"\s*:\s*\[')
        self.reset()

    def reset(self) -> None:
        self.summary = ""
        self.items: list[dict] = []
        self._buf = ""
        self._pos: int | None = None   # 次に読む配列要素の位置（配列が始まるまで None）
        self._list_start: int | None = None   # 配列の開始位置（概要はこれより前だけを探す）
        self._closed = False

    def feed(self, text: str) -> bool:
        """断片を足す。summary か要素が新しく完成したら True。"""
        self._buf += text
        changed = False
        # 配列の開始を先に探す（要素の中の "summary" を全体の概要と取り違えないため）
        if self._pos is None and (m := self._list_re.search(self._buf)):
            self._pos = self._list_start = m.end()
        if not self.summary and '"' in text:
            m = re.search(r'(?<!\\)"summary"\s*:\s*("(?:\\.|[^"\\])*")', self._buf[: self._list_start], flags=re.S)
            if m:
                try:
                    self.summary = str(json.loads(m.group(1), strict=False)).strip()
                    changed = bool(self.summary)
                except ValueError:
                    pass
        if self._pos is None:
            return changed
        while not self._closed and "}" in self._buf[self._pos:]:
            start = self._pos
            while start < len(self._buf) and self._buf[start] in " \t\r\n,":
                start += 1
            if self._buf[start:start + 1] == "]":
                self._closed = True
                break
            try:
                item, end = json.JSONDecoder(strict=False).raw_decode(self._buf, start)
            except ValueError:
                break   # まだ書きかけ
            self._pos = end
            if isinstance(item, dict):
                self.items.append(item)
                changed = True
        return changed
