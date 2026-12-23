"""llama.cpp(llama-server) をサブプロセスで起動・管理する共通マネージャ。

翻訳用（テキスト GGUF）と動画レビュー用（VL GGUF, mmproj 付き）で共有する。
- `meta_resolver(model_id)` がモデルのメタ辞書（model_path / mmproj_path など）を返す
- メタに有効な `mmproj_path` があれば `--mmproj` 付きで起動する（VL モデル）
- `acquire_model` / `release_client` による参照カウントで、複数クライアント
  （video_reviewer と translator）が同一サーバーを共有できる
"""
import json
import os
import socket
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Optional
from urllib import error, request

import torch

from . import cancel

def resolve_llama_dir() -> Path:
    """llama-server の実行フォルダを解決する。

    優先順: LLAMA_CPP_DIR 環境変数 → settings.json の llama_version（設定画面で選択）
    → runtime/llama-server/ 配下の自動検出（最新）。
    """
    from .runtime_manager import resolve_active_llama_dir
    found = resolve_active_llama_dir()
    if found is not None:
        return found
    # 未インストール時のフォールバック（エラーメッセージ用の位置を返す）
    return Path(__file__).parent.parent / "runtime" / "llama-server"


LLAMA_CPP_DIR = resolve_llama_dir()
LLAMA_CPP_HOST = os.environ.get("LLAMA_CPP_HOST", "127.0.0.1")
LLAMA_CPP_CTX = int(os.environ.get("LLAMA_CPP_CTX", "16384"))
# 推論 1 回あたりの HTTP 読み取りタイムアウト（秒）。多数フレームのプロンプト処理は最初の
# トークンまで数分かかることがあるので長め（中断は cancel フラグで接続を閉じる）
LLAMA_HTTP_TIMEOUT = float(os.environ.get("LLAMA_HTTP_TIMEOUT", "600"))

# 思考の強さ（reasoning_effort）。思考をオン/オフではなく段階で指定するモデル（Muse Glimmer 等）向け。
# こうしたモデルは --reasoning off や /no_think が効かず、無指定だと最大強度で思考するので、
# チャットテンプレートが reasoning_effort を受け取るモデルにだけリクエストで段階を渡す。
REASONING_EFFORTS = ("low", "medium", "high", "xhigh")
DEFAULT_REASONING_EFFORT = "low"
# 思考トークンも max_tokens に数えられるので、段階に応じて出力上限に上乗せする余裕
_REASONING_HEADROOM = {"low": 512, "medium": 1024, "high": 3072, "xhigh": 6144}


def normalize_reasoning_effort(value) -> str:
    return value if value in REASONING_EFFORTS else DEFAULT_REASONING_EFFORT


class LlamaServerManager:
    def __init__(
        self,
        port: int,
        meta_resolver: Callable[[str], Optional[dict]],
        label: str,
        startup_timeout: float = 180.0,
    ):
        self.port = port
        self._meta_resolver = meta_resolver
        self._label = label
        self._startup_timeout = startup_timeout
        self._lock = threading.RLock()
        self._process: subprocess.Popen | None = None
        self._current_model_id: str | None = None
        self._current_model_path: Path | None = None
        self._current_mmproj_path: Path | None = None
        self._clients: dict[str, str] = {}
        # ロード中モデルのテンプレートが reasoning_effort に対応するか（None = 未確認。起動・停止でリセット）
        self._reasoning_effort_supported: bool | None = None

    # ------------------------------------------------------------------ #
    #  HTTP ヘルパー
    # ------------------------------------------------------------------ #
    def _base_url(self) -> str:
        return f"http://{LLAMA_CPP_HOST}:{self.port}"

    def _find_executable(self) -> Path:
        # 呼び出しごとに解決する（設定画面からインストールした直後も再起動なしで使える）
        base = resolve_llama_dir()
        for candidate in (base / "llama-server.exe", base / "bin" / "llama-server.exe"):
            if candidate.exists():
                return candidate
        raise FileNotFoundError(
            f"llama-server.exe が見つかりません: {base}（設定 → ランタイム からインストールできます）"
        )

    def _request_json(self, method: str, path: str, payload: Optional[dict] = None, timeout: float = 30.0) -> dict:
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = request.Request(self._base_url() + path, data=data, method=method, headers=headers)
        with request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
        if not body:
            return {}
        return json.loads(body.decode("utf-8"))

    def _is_ready(self) -> bool:
        try:
            self._request_json("GET", "/health", timeout=2.0)
            return True
        except Exception:
            try:
                self._request_json("GET", "/v1/models", timeout=2.0)
                return True
            except Exception:
                return False

    # ------------------------------------------------------------------ #
    #  プロセス管理
    # ------------------------------------------------------------------ #
    def ensure_model(self, model_id: str) -> None:
        meta = self._meta_resolver(model_id)
        if meta is None:
            raise ValueError(f"未対応のモデルです（{self._label}）: {model_id}")
        model_path = Path(meta["model_path"])
        if not model_path.exists():
            raise FileNotFoundError(f"GGUF モデルが見つかりません: {model_path}")
        mmproj_raw = meta.get("mmproj_path")
        mmproj_path = Path(mmproj_raw) if mmproj_raw else None
        if mmproj_path and not mmproj_path.exists():
            raise FileNotFoundError(f"mmproj モデルが見つかりません: {mmproj_path}")

        with self._lock:
            same_model = (
                self._process is not None
                and self._process.poll() is None
                and self._current_model_id == model_id
                and self._current_model_path == model_path
                and self._current_mmproj_path == mmproj_path
                and self._is_ready()
            )
            if same_model:
                return

            self.stop()
            exe = self._find_executable()
            cmd = [str(exe), "-m", str(model_path)]
            if mmproj_path:
                cmd += ["--mmproj", str(mmproj_path)]
            cmd += [
                "--host", LLAMA_CPP_HOST,
                "--port", str(self.port),
                "-c", str(LLAMA_CPP_CTX),
                "--jinja",
                "--reasoning", "off",
                "--reasoning-budget", "0",
            ]
            if torch.cuda.is_available():
                cmd += ["-ngl", "999"]

            self._process = subprocess.Popen(cmd, cwd=str(exe.parent))
            self._reasoning_effort_supported = None
            self._current_model_id = model_id
            self._current_model_path = model_path
            self._current_mmproj_path = mmproj_path

            deadline = time.time() + self._startup_timeout
            while time.time() < deadline:
                if self._process.poll() is not None:
                    raise RuntimeError(f"{self._label} llama-cpp サーバーが起動直後に終了しました")
                if self._is_ready():
                    print(f"[LlamaServer:{self._label}] ready: {model_id}")
                    return
                time.sleep(1.0)

            self.stop()
            raise TimeoutError(f"{self._label} llama-cpp サーバーの起動がタイムアウトしました")

    def stop(self) -> None:
        with self._lock:
            proc = self._process
            self._process = None
            self._reasoning_effort_supported = None
            self._current_model_id = None
            self._current_model_path = None
            self._current_mmproj_path = None
            self._clients = {}
            if proc is None:
                return
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5.0)

    def loaded_for(self, model_id: str) -> bool:
        # stop() と並行して呼ばれ得るので _process は 1 回だけ読む（None になった瞬間の AttributeError 回避）
        proc = self._process
        return (
            proc is not None
            and proc.poll() is None
            and self._current_model_id == model_id
            and self._is_ready()
        )

    # ------------------------------------------------------------------ #
    #  参照カウント（複数クライアントでの共有）
    # ------------------------------------------------------------------ #
    def acquire_model(self, model_id: str, client_name: str) -> None:
        with self._lock:
            current = self._clients.get(client_name)
            if current == model_id and self.loaded_for(model_id):
                return
            if current is not None and current != model_id:
                self.release_client(client_name)
            self.ensure_model(model_id)
            self._clients[client_name] = model_id

    def release_client(self, client_name: str) -> None:
        with self._lock:
            self._clients.pop(client_name, None)
            if not self._clients:
                self.stop()

    # ------------------------------------------------------------------ #
    #  推論
    # ------------------------------------------------------------------ #
    def supports_reasoning_effort(self) -> bool:
        """ロード中モデルが「思考をオフにできず、強さ（reasoning_effort）だけ指定できる」モデルか。

        llama-server の /props が返すテンプレート本文で判定し、プロセスごとに 1 回だけ問い合わせる。
        未ロード・取得失敗時は False（従来どおりのリクエストを送る）。
        """
        cached = self._reasoning_effort_supported
        if cached is not None:
            return cached
        proc = self._process
        if proc is None or proc.poll() is not None:
            return False
        try:
            props = self._request_json("GET", "/props", timeout=5.0)
            template = str(props.get("chat_template") or "")
            # enable_thinking を持つテンプレート（Qwen 系等）は --reasoning off で思考ごと切れるので対象外。
            # 段階指定しか無いテンプレートだけを対応モデルとして扱う
            supported = "reasoning_effort" in template and "enable_thinking" not in template
        except Exception:
            return False
        self._reasoning_effort_supported = supported
        if supported:
            print(f"[LlamaServer:{self._label}] reasoning_effort 対応テンプレートを検出")
        return supported

    def reasoning_headroom(self, reasoning_effort: str = DEFAULT_REASONING_EFFORT) -> int:
        """思考分として max_tokens に上乗せするトークン数（非対応モデルは 0）。

        フレーム予算など、出力上限をコンテキストから差し引く側もこの値を足して計算する。
        """
        if not self.supports_reasoning_effort():
            return 0
        return _REASONING_HEADROOM[normalize_reasoning_effort(reasoning_effort)]

    def _open_stream(self, messages: list[dict], max_tokens: int, response_format: dict | None = None,
                     reasoning_effort: str = DEFAULT_REASONING_EFFORT):
        """/v1/chat/completions をストリーミングで開き、HTTPResponse を返す。"""
        payload = {
            "messages": messages,
            "think": False,
            "temperature": 0,
            "top_p": 1,
            "max_tokens": max_tokens,
            "cache_prompt": True,
            "stream": True,
        }
        if self.supports_reasoning_effort():
            effort = normalize_reasoning_effort(reasoning_effort)
            payload["reasoning_effort"] = effort
            payload["max_tokens"] = max_tokens + _REASONING_HEADROOM[effort]
        if response_format is not None:
            # llama-server は json_schema を GBNF 文法に変換して出力を構文的に制約する
            payload["response_format"] = response_format
        req = request.Request(
            self._base_url() + "/v1/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        return request.urlopen(req, timeout=LLAMA_HTTP_TIMEOUT)

    def chat_with_meta(self, model_id: str, messages: list[dict], max_tokens: int, response_format: dict | None = None,
                       reasoning_effort: str = DEFAULT_REASONING_EFFORT, on_progress=None) -> tuple[str, dict]:
        """非ストリーミング相当の推論。(テキスト, {"usage", "finish_reason"}) を返す。

        中断に即応するため内部はストリーミング（stream_chat_with_meta）で受信し、
        トークン行ごとに cancel.is_canceled() を確認する。中断時は接続を閉じて
        llama-server の生成を止め、CanceledError を送出する。
        finish_reason が "length" のときは max_tokens で打ち切られている。

        on_progress(stage, text) を渡すと途中経過を受け取れる。stage は "start"（推論の開始。再試行でも
        呼ばれるので溜めた内容を捨てる）/ "thinking"（思考中・text は空）/ "text"（本文の断片）。
        """
        if on_progress:
            on_progress("start", "")
        parts: list[str] = []
        gen = self.stream_chat_with_meta(model_id, messages, max_tokens, response_format, reasoning_effort,
                                         on_thinking=(lambda: on_progress("thinking", "")) if on_progress else None)
        meta: dict = {"usage": {}, "finish_reason": ""}
        while True:
            try:
                parts.append(next(gen))
                if on_progress:
                    on_progress("text", parts[-1])
            except StopIteration as stop:
                if isinstance(stop.value, dict):
                    meta = stop.value
                break
        return "".join(parts).strip(), meta

    def stream_chat_with_meta(self, model_id: str, messages: list[dict], max_tokens: int, response_format: dict | None = None,
                              reasoning_effort: str = DEFAULT_REASONING_EFFORT, on_thinking=None):
        """ストリーミング推論。content の断片を yield し、終了時に {"usage", "finish_reason"} を return する。

        llama-server は HTTP 200 でストリームを始めた後のエラー（画像処理失敗・コンテキスト超過等）を
        `error: {...}` 行で返すので、それも RuntimeError として送出する（黙って空文字を返さない）。
        """
        self.ensure_model(model_id)
        cancel.raise_if_canceled()
        usage: dict | None = None
        finish_reason: str | None = None
        saw_done = False
        try:
            with self._open_stream(messages, max_tokens, response_format, reasoning_effort) as resp:
                for raw_line in resp:
                    if cancel.is_canceled():
                        resp.close()
                        raise cancel.CanceledError()
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if line.startswith("error:"):
                        raise RuntimeError(f"llama-cpp API error: {line[6:].strip()}")
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if not data:
                        continue
                    if data == "[DONE]":
                        saw_done = True
                        continue
                    try:
                        event = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(event.get("error"), dict):
                        err = event["error"]
                        raise RuntimeError(f"llama-cpp API error: {err.get('code', '')} {err.get('message', '')}".strip())
                    if isinstance(event.get("usage"), dict):
                        usage = event["usage"]
                    for choice in event.get("choices") or []:
                        if choice.get("finish_reason"):
                            finish_reason = str(choice["finish_reason"])
                        delta = choice.get("delta") or {}
                        if on_thinking and delta.get("reasoning_content"):
                            on_thinking()
                        content = delta.get("content")
                        if isinstance(content, str) and content:
                            yield content
                if not saw_done and not finish_reason:
                    # サーバーが途中で落ちた・接続が切れた（[DONE] も finish_reason も無し）
                    raise RuntimeError(f"{self._label} llama-cpp サーバーとの接続が途中で終了しました")
                return {
                    "usage": usage or {},
                    "finish_reason": finish_reason or "",
                }
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"llama-cpp API error: {exc.code} {detail}") from exc
        except error.URLError as exc:
            if isinstance(exc.reason, (socket.timeout, TimeoutError)):
                raise RuntimeError(f"{self._label} llama-cpp サーバーの応答がタイムアウトしました（{LLAMA_HTTP_TIMEOUT:.0f} 秒）") from exc
            raise RuntimeError(f"{self._label} llama-cpp サーバーに接続できません: {exc}") from exc
        except (socket.timeout, TimeoutError) as exc:
            raise RuntimeError(f"{self._label} llama-cpp サーバーの応答がタイムアウトしました（{LLAMA_HTTP_TIMEOUT:.0f} 秒）") from exc
