"""外部ランタイム（llama-cpp / Whisper モデル / ffmpeg）の状態確認とインストール。

- llama-cpp: GitHub の ggml-org/llama.cpp 最新リリース（安定版 vX.Y.Z が指す bNNNN ビルド）から
  Windows ビルドを取得して
  runtime/llama-server/<バージョン名>/ に展開する。CUDA が使える環境では CUDA ビルド
  （＋cudart 同梱 zip）、なければ CPU ビルドを選ぶ。
- Whisper: faster-whisper のモデル重みを models/（HF キャッシュ形式）へ事前ダウンロード。
- ffmpeg: PATH に無ければ BtbN/FFmpeg-Builds の固定名アセットを runtime/ffmpeg/ に展開し、
  add_ffmpeg_to_path() で PATH に追加する（バックエンド起動時にも呼ぶ）。

ダウンロードは cancel フラグ（POST /cancel）を確認しながら進み、
progress_cb(dict) で SSE 用の進捗イベントを呼び出し側に渡す。
"""
import os
import re
import json
import shutil
import subprocess
import time
import zipfile
from pathlib import Path
from urllib import error, request

import torch

from . import cancel
from .json_store import read_json
from .align import ALIGN_MODELS, ENGINE_FASTER_WHISPER
from .asr import MODEL_ID as WHISPER_MODEL_ID

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIR = ROOT / "runtime"
LLAMA_SERVER_DIR = RUNTIME_DIR / "llama-server"
FFMPEG_DIR = RUNTIME_DIR / "ffmpeg"
MODELS_DIR = ROOT / "models"
SETTINGS_PATH = ROOT / "settings.json"

# 設定画面で選べる Whisper モデル（faster-whisper のモデル名）
WHISPER_MODELS = [
    {"id": "tiny", "size": "約 75 MB"},
    {"id": "base", "size": "約 145 MB"},
    {"id": "small", "size": "約 480 MB"},
    {"id": "medium", "size": "約 1.5 GB"},
    {"id": "large-v3", "size": "約 3.1 GB"},
    {"id": "large-v3-turbo", "size": "約 1.6 GB"},
]
WHISPER_MODEL_IDS = {m["id"] for m in WHISPER_MODELS}

# 設定画面で選べる文字起こしエンジン
ASR_ENGINE_CHOICES = [
    {"id": "faster-whisper", "label": "faster-whisper（標準）"},
    {"id": "whisperx", "label": "faster-whisper + WhisperX 整列（タイミング精密化）"},
]

_UA_HEADERS = {"User-Agent": "video-content-analyzer"}
LLAMA_LATEST_RELEASE_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"
LLAMA_RELEASES_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases"
LLAMA_TAG_RELEASE_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/{tag}"
# 安定版リリース（vX.Y.Z）に付く、バイナリを持つビルド（bNNNN）のタグ名を書いたアセット
LLAMA_BUILD_POINTER_ASSET = "nightly-tag.txt"
# BtbN ビルドはアセット名が固定なので latest/download の別名 URL がそのまま使える
FFMPEG_DOWNLOAD_URL = "https://github.com/BtbN/FFmpeg-Builds/releases/latest/download/ffmpeg-master-latest-win64-gpl.zip"

COMPONENTS = ("llama-cpp", "whisper", "ffmpeg")

_DOWNLOAD_CHUNK = 1024 * 1024  # 1MiB
_PROGRESS_EVERY_BYTES = 4 * 1024 * 1024  # 進捗イベントの間引き


# ------------------------------------------------------------------ #
#  状態検出
# ------------------------------------------------------------------ #

def _load_settings() -> dict:
    """settings.json を読む（読み取り専用。書き込みは server.py の save_settings が行う）。"""
    try:
        return read_json(SETTINGS_PATH)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def _has_llama_exe(child: Path) -> bool:
    return (child / "llama-server.exe").exists() or (child / "bin" / "llama-server.exe").exists()


def installed_llama_versions() -> list[str]:
    """runtime/llama-server/ 配下の llama-server.exe を含むフォルダ名一覧。"""
    if not LLAMA_SERVER_DIR.is_dir():
        return []
    return sorted(
        child.name for child in LLAMA_SERVER_DIR.iterdir()
        if child.is_dir() and not child.name.startswith(".") and _has_llama_exe(child)
    )


def _dir_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def delete_llama_version(version: str) -> None:
    """インストール済みの llama-server バージョン（フォルダ）を完全に削除する。

    使用中のバージョンは消せない（ValueError）。llama-server が起動中で実行ファイルを
    掴んでいるフォルダは、先にフォルダごとリネームを試して失敗させる（PermissionError）。
    こうすると「一部のファイルだけ消えた壊れたフォルダ」が残らない。
    """
    if version not in installed_llama_versions():
        raise ValueError(f"インストールされていないバージョンです: {version}")
    active = resolve_active_llama_dir()
    if active is not None and active.name == version and active.parent == LLAMA_SERVER_DIR:
        raise ValueError("使用中のバージョンは削除できません。先に別のバージョンへ切り替えてください")
    target = LLAMA_SERVER_DIR / version
    if target.resolve().parent != LLAMA_SERVER_DIR.resolve():
        raise ValueError(f"不正なバージョン名です: {version}")
    trash = LLAMA_SERVER_DIR / f".deleting-{version}"
    if trash.exists():
        shutil.rmtree(trash, ignore_errors=True)
    try:
        target.rename(trash)
    except OSError as e:
        raise PermissionError(
            "このバージョンの llama-server が動作中のため削除できません。"
            "モデルをアンロードしてからやり直してください"
        ) from e
    shutil.rmtree(trash, ignore_errors=True)
    print(f"[Runtime] llama-cpp を削除: {version}")


def find_llama_server_dir() -> Path | None:
    """runtime/llama-server/ 配下で llama-server.exe を含むフォルダを返す（複数なら最新）。"""
    candidates: list[tuple[float, Path]] = []
    for name in installed_llama_versions():
        child = LLAMA_SERVER_DIR / name
        candidates.append((child.stat().st_mtime, child))
    if not candidates:
        return None
    return max(candidates)[1]


def resolve_active_llama_dir() -> Path | None:
    """使用する llama-server フォルダを解決する。

    優先順: LLAMA_CPP_DIR 環境変数 → settings.json の llama_version（設定画面で選択）
    → 自動検出（最新）。
    """
    env = os.environ.get("LLAMA_CPP_DIR")
    if env:
        return Path(env)
    selected = _load_settings().get("llama_version")
    if selected:
        child = LLAMA_SERVER_DIR / str(selected)
        if child.is_dir() and _has_llama_exe(child):
            return child
    return find_llama_server_dir()


def ffmpeg_runtime_bin() -> Path | None:
    """runtime/ffmpeg/ 配下の bin フォルダ（ffmpeg.exe を含む）を返す。"""
    if not FFMPEG_DIR.is_dir():
        return None
    hits = sorted(FFMPEG_DIR.glob("**/bin/ffmpeg.exe"))
    return hits[0].parent if hits else None


def add_ffmpeg_to_path() -> None:
    """runtime/ffmpeg が存在し、PATH に ffmpeg が無ければ PATH の先頭に追加する。"""
    bindir = ffmpeg_runtime_bin()
    if bindir is None:
        return
    current = os.environ.get("PATH", "")
    if str(bindir) not in current.split(os.pathsep):
        os.environ["PATH"] = str(bindir) + os.pathsep + current
        print(f"[Runtime] ffmpeg を PATH に追加: {bindir}")


def _ffmpeg_version_line() -> str:
    try:
        out = subprocess.run(
            ["ffmpeg", "-version"], capture_output=True, text=True, timeout=10
        )
        first = (out.stdout or "").splitlines()
        return first[0].strip() if first else ""
    except Exception:
        return ""


def find_whisper_model_dir(model_id: str) -> Path | None:
    """models/ の HF キャッシュから Whisper モデル（model.bin を含む snapshot）を探す。

    faster-whisper のモデル名→リポジトリの対応は組織名が変わりうるので
    `models--*faster-whisper-{model_id}` をワイルドカードで照合する。
    """
    if not MODELS_DIR.is_dir():
        return None
    pattern = f"models--*faster-whisper-{model_id}"
    for repo_dir in sorted(MODELS_DIR.glob(pattern)):
        for snap in sorted((repo_dir / "snapshots").glob("*")):
            if (snap / "model.bin").exists():
                return snap
    return None


def installed_whisper_models() -> list[str]:
    """インストール済み（model.bin あり）の Whisper モデル名一覧。"""
    return [m["id"] for m in WHISPER_MODELS if find_whisper_model_dir(m["id"]) is not None]


def _align_model_installed(repo: str) -> bool:
    """wav2vec2 アライメントモデルが HF キャッシュ（models/hub/）に存在するか。"""
    repo_dir = MODELS_DIR / "hub" / f"models--{repo.replace('/', '--')}" / "snapshots"
    if not repo_dir.is_dir():
        return False
    return any(snap.is_dir() and any(snap.iterdir()) for snap in repo_dir.glob("*"))


def get_status(whisper_active: str | None = None, asr_engine: str | None = None) -> dict:
    """3コンポーネントのインストール状態を返す。

    whisper_active: 現在使用中の Whisper モデル ID（server が asr.model_id を渡す）。
    asr_engine: 現在の文字起こしエンジン（server が渡す。省略時は faster-whisper）。
    """
    active_llama = resolve_active_llama_dir()
    env_dir = os.environ.get("LLAMA_CPP_DIR")

    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_ok = shutil.which("ffprobe") is not None

    whisper_model = whisper_active or WHISPER_MODEL_ID
    whisper_dir = find_whisper_model_dir(whisper_model)

    return {
        "llama_cpp": {
            "installed": active_llama is not None,
            "version": active_llama.name if active_llama else "",
            "path": env_dir or (str(active_llama) if active_llama else ""),
            "env_override": bool(env_dir),
            "channel": llama_channel(),
            "versions": installed_llama_versions(),
            "version_sizes": {
                name: _dir_size(LLAMA_SERVER_DIR / name) for name in installed_llama_versions()
            },
            "cuda": torch.cuda.is_available(),
        },
        "whisper": {
            "installed": whisper_dir is not None,
            "model": whisper_model,
            "path": str(whisper_dir) if whisper_dir else "",
            "installed_models": installed_whisper_models(),
            "available_models": WHISPER_MODELS,
            "engine": asr_engine or ENGINE_FASTER_WHISPER,
            "engines": ASR_ENGINE_CHOICES,
            "align_models": [
                {"language": lang, "model": repo, "installed": _align_model_installed(repo)}
                for lang, repo in (("ja", ALIGN_MODELS["ja"]), ("en", ALIGN_MODELS["en"]))
            ],
        },
        "ffmpeg": {
            "installed": ffmpeg_path is not None and ffprobe_ok,
            "version": _ffmpeg_version_line() if ffmpeg_path else "",
            "path": ffmpeg_path or "",
        },
    }


# ------------------------------------------------------------------ #
#  ダウンロード・展開の共通処理
# ------------------------------------------------------------------ #

def _fetch_json(url: str) -> dict:
    req = request.Request(url, headers=_UA_HEADERS)
    with request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _download_file(url: str, dest: Path, label: str, progress_cb) -> None:
    """URL を dest にダウンロードする。cancel フラグを確認しつつ進捗を通知する。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = request.Request(url, headers=_UA_HEADERS)
    try:
        with request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as f:
            total = int(resp.headers.get("Content-Length") or 0)
            received = 0
            since_last = 0
            while True:
                if cancel.is_canceled():
                    raise cancel.CanceledError()
                chunk = resp.read(_DOWNLOAD_CHUNK)
                if not chunk:
                    break
                f.write(chunk)
                received += len(chunk)
                since_last += len(chunk)
                if since_last >= _PROGRESS_EVERY_BYTES:
                    since_last = 0
                    progress_cb({
                        "status": "downloading",
                        "asset": label,
                        "received": received,
                        "total": total,
                        "percent": round(received / total * 100, 1) if total else None,
                    })
        tmp.replace(dest)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    progress_cb({"status": "downloading", "asset": label, "received": dest.stat().st_size,
                 "total": dest.stat().st_size, "percent": 100.0})


def _safe_extract_zip(zip_path: Path, dest_dir: Path) -> None:
    """zip を dest_dir に展開する（zip-slip 対策付き）。"""
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.namelist():
            target = (dest_dir / member).resolve()
            if not target.is_relative_to(dest_resolved):
                raise RuntimeError(f"不正な zip エントリを検出: {member}")
        zf.extractall(dest_dir)


# ------------------------------------------------------------------ #
#  llama-cpp
# ------------------------------------------------------------------ #

_LLAMA_WIN_ASSET_RE = re.compile(r"^llama-b\d+-bin-win-([a-z0-9.-]+)-x64\.zip$")
# インストール先フォルダ名（アセット名から .zip を除いたもの）→ ビルド番号・variant
_LLAMA_VERSION_DIR_RE = re.compile(r"^llama-b(\d+)-bin-win-([a-z0-9.-]+)-x64$")
_LLAMA_TAG_RE = re.compile(r"^b(\d+)$")
_LLAMA_ASSET_TAG_RE = re.compile(r"^llama-(b\d+)-bin-")
_CUDA_VARIANT_RE = re.compile(r"^cuda-([\d.]+)$")

# ビルドの取得元。stable = 安定版（vX.Y.Z）が指すビルド、latest = 最新の bNNNN ビルド（開発版・プレリリース）
LLAMA_CHANNELS = ("stable", "latest")
_LATEST_SCAN_COUNT = 10  # latest で調べる直近リリース数

# リリース情報のメモリキャッシュ（取得元ごと。更新確認のたびに GitHub API を叩かないため）
_RELEASE_CACHE_TTL = 600.0
_release_cache: dict[str, tuple[float, dict]] = {}


def llama_channel() -> str:
    """設定画面で選んだ取得元（settings.json の llama_channel。既定は stable）。"""
    value = _load_settings().get("llama_channel")
    return value if value in LLAMA_CHANNELS else "stable"


def _fetch_release(channel: str = "stable", refresh: bool = False) -> dict:
    """取得元に応じた llama.cpp のリリース情報を返す（10 分キャッシュ。refresh で取り直す）。"""
    if channel not in LLAMA_CHANNELS:
        channel = "stable"
    now = time.monotonic()
    cached = _release_cache.get(channel)
    if not refresh and cached and now - cached[0] < _RELEASE_CACHE_TTL:
        return cached[1]
    if channel == "latest":
        release = _pick_latest_build_release(
            _fetch_json(f"{LLAMA_RELEASES_API}?per_page={_LATEST_SCAN_COUNT}")
        )
    else:
        release = _resolve_build_release(_fetch_json(LLAMA_LATEST_RELEASE_API))
    _release_cache[channel] = (now, release)
    return release


def _win_variants(release: dict) -> set[str]:
    """リリースに含まれる（アップロード済みの）Windows x64 ビルドの variant 集合。"""
    out = set()
    for a in release.get("assets") or []:
        m = _LLAMA_WIN_ASSET_RE.match(a.get("name", ""))
        if m and a.get("state", "uploaded") == "uploaded":
            out.add(m.group(1))
    return out


def _pick_latest_build_release(releases: list[dict]) -> dict:
    """直近のリリース一覧から、ビルドが出そろっている最新の bNNNN リリースを選ぶ。

    bNNNN は数十分おきに出て、公開直後はアセットのアップロード途中（CUDA ビルドがまだ無い等）の
    ことがある。直近の中で Windows ビルドの種類が最も多いリリースと同じ数だけそろっている
    もののうち、ビルド番号が最大のものを返す。
    """
    candidates = []
    for r in releases:
        tm = _LLAMA_TAG_RE.match(r.get("tag_name") or "")
        if tm and not r.get("draft"):
            candidates.append((int(tm.group(1)), len(_win_variants(r)), r))
    full = max((n for _b, n, _r in candidates), default=0)
    if full == 0:
        raise RuntimeError("最新ビルドに Windows 用のビルドが見つかりませんでした")
    return max((c for c in candidates if c[1] == full), key=lambda c: c[0])[2]


def _resolve_build_release(latest: dict) -> dict:
    """最新リリースから、Windows バイナリを持つリリースを返す。

    llama.cpp は bNNNN ビルドをプレリリース扱いにし、`releases/latest` は安定版（vX.Y.Z）を
    指すようになった。安定版のアセットは nightly-tag.txt（対応するビルドのタグ名）だけなので、
    そのタグのリリースをたどる。たどった場合は `stable_tag` に安定版のタグ名を入れる。
    旧方式（latest が bNNNN でバイナリを直接持つ）はそのまま返す。
    """
    assets = latest.get("assets") or []
    if any(_LLAMA_WIN_ASSET_RE.match(a.get("name", "")) for a in assets):
        return latest
    pointer = next((a for a in assets if a.get("name") == LLAMA_BUILD_POINTER_ASSET), None)
    if pointer is None:
        return latest
    req = request.Request(pointer["browser_download_url"], headers=_UA_HEADERS)
    with request.urlopen(req, timeout=30) as resp:
        tag = resp.read(64).decode("utf-8", "replace").strip()
    if not _LLAMA_TAG_RE.match(tag):
        raise RuntimeError(f"{LLAMA_BUILD_POINTER_ASSET} の内容を解釈できません: {tag!r}")
    release = _fetch_json(LLAMA_TAG_RELEASE_API.format(tag=tag))
    release["stable_tag"] = latest.get("tag_name") or ""
    return release


def _driver_cuda_version() -> tuple | None:
    """NVIDIA ドライバが対応する CUDA バージョンを nvidia-smi から取得する（例: (13, 0)）。"""
    try:
        out = subprocess.run(["nvidia-smi"], capture_output=True, text=True, timeout=10)
        m = re.search(r"CUDA Version:\s*([\d.]+)", out.stdout or "")
        if m:
            return tuple(int(x) for x in m.group(1).split(".") if x.isdigit())
    except Exception:
        pass
    return None


def _ver_tuple(s: str) -> tuple:
    return tuple(int(x) for x in s.split(".") if x.isdigit())


def _llama_update_info(tag: str, builds: list[dict], current: str, installed: list[str]) -> dict:
    """使用中バージョンと最新リリースを比べ、更新先のビルドを決める。

    更新先は「使用中と同じ variant」→ 無ければ「同じメジャーの CUDA ビルドで最大」
    （リリースごとに CUDA のマイナーが変わるため）→ それも無ければ推奨ビルド。
    フォルダ名からビルド番号を読めない（手動配置など）ときは比較できないので available=False。
    """
    tm = _LLAMA_TAG_RE.match(tag or "")
    latest_build = int(tm.group(1)) if tm else None
    cm = _LLAMA_VERSION_DIR_RE.match(current or "")
    current_build = int(cm.group(1)) if cm else None
    current_variant = cm.group(2) if cm else ""

    target = next((b for b in builds if b["variant"] == current_variant), None)
    if target is None:
        cur_cuda = _CUDA_VARIANT_RE.match(current_variant)
        if cur_cuda:
            major = _ver_tuple(cur_cuda.group(1))[:1]
            same_major = []
            for b in builds:
                bm = _CUDA_VARIANT_RE.match(b["variant"])
                if bm and _ver_tuple(bm.group(1))[:1] == major:
                    same_major.append((_ver_tuple(bm.group(1)), b))
            if same_major:
                target = max(same_major, key=lambda x: x[0])[1]
    if target is None:
        target = next((b for b in builds if b["recommended"]), None)

    available = (
        target is not None
        and current_build is not None
        and latest_build is not None
        and latest_build > current_build
    )
    target_dir = target["asset"][: -len(".zip")] if target else ""
    return {
        "current": current or "",
        "current_build": current_build,
        "latest_build": latest_build,
        "available": available,
        "asset": target["asset"] if target else "",
        "variant": target["variant"] if target else "",
        "size": target["size"] if target else 0,
        "version": target_dir,
        # 更新先がすでにインストール済み（古い方を使用中）なら切り替えるだけで済む
        "installed": bool(target_dir) and target_dir in installed,
    }


def list_llama_builds(release: dict | None = None, refresh: bool = False,
                      channel: str | None = None) -> dict:
    """llama.cpp のリリース（取得元 channel。省略時は設定値）の Windows x64 ビルド一覧を返す。

    各ビルドに variant（cuda-13.1 / cpu / vulkan 等）と、この環境への推奨フラグを付ける。
    推奨は「NVIDIA ドライバの対応 CUDA バージョン以下で最大の CUDA ビルド」
    （NVIDIA GPU が無ければ CPU ビルド）。
    `update` に、使用中バージョンから見た更新の有無と更新先ビルドを入れる。
    """
    channel = channel if channel in LLAMA_CHANNELS else llama_channel()
    if release is None:
        release = _fetch_release(channel, refresh)
    assets = release.get("assets") or []
    sizes = {a.get("name", ""): int(a.get("size") or 0) for a in assets}
    builds = []
    for a in assets:
        m = _LLAMA_WIN_ASSET_RE.match(a.get("name", ""))
        if not m:
            continue
        # CUDA ビルドは cudart 同梱 zip も一緒に取得するので、表示サイズに含める
        cm = _CUDA_VARIANT_RE.match(m.group(1))
        cudart = sizes.get(f"cudart-llama-bin-win-cuda-{cm.group(1)}-x64.zip", 0) if cm else 0
        builds.append({
            "asset": a["name"],
            "variant": m.group(1),
            "size": int(a.get("size") or 0) + cudart,
            "recommended": False,
        })

    driver_cuda = _driver_cuda_version() if torch.cuda.is_available() else None
    recommended = None
    if driver_cuda:
        cuda_builds = []
        for b in builds:
            cm = _CUDA_VARIANT_RE.match(b["variant"])
            if cm and _ver_tuple(cm.group(1))[:1] <= driver_cuda[:1]:
                cuda_builds.append((_ver_tuple(cm.group(1)), b))
        if cuda_builds:
            recommended = max(cuda_builds)[1]
    if recommended is None:
        recommended = next((b for b in builds if b["variant"] == "cpu"), None)
    if recommended:
        recommended["recommended"] = True

    tag = release.get("tag_name") or ""
    active = resolve_active_llama_dir()
    # LLAMA_CPP_DIR で固定中はアプリ側で切り替えられないので更新対象にしない
    current = active.name if active and not os.environ.get("LLAMA_CPP_DIR") else ""
    return {
        "tag": tag,
        "channel": channel,
        "stable_tag": release.get("stable_tag") or "",
        "driver_cuda": ".".join(str(x) for x in driver_cuda) if driver_cuda else "",
        "builds": builds,
        "update": _llama_update_info(tag, builds, current, installed_llama_versions()),
    }


def install_llama_cpp(progress_cb, asset_name: str | None = None) -> dict:
    """llama.cpp のビルドをダウンロードして runtime/llama-server/ に展開する。

    asset_name: インストールするアセット名（設定画面で選択）。アセット名に含まれるビルド番号の
    リリースから取得する（一覧を取ってから次のビルドが出ていても、選んだものを入れられる）。
    省略時は安定版の推奨ビルド。CUDA ビルドの場合は対応する cudart 同梱 zip も一緒に展開する。
    """
    progress_cb({"status": "resolving", "message": "リリース情報を確認中..."})
    if asset_name:
        am = _LLAMA_ASSET_TAG_RE.match(asset_name)
        if not am or not _LLAMA_WIN_ASSET_RE.match(asset_name):
            raise ValueError(f"リリースに存在しないビルドです: {asset_name}")
        try:
            release = _fetch_json(LLAMA_TAG_RELEASE_API.format(tag=am.group(1)))
        except error.HTTPError as e:
            if e.code == 404:
                raise ValueError(f"リリースに存在しないビルドです: {asset_name}") from e
            raise
        assets = release.get("assets") or []
        main_asset = next((a for a in assets if a.get("name") == asset_name), None)
        if main_asset is None:
            raise ValueError(f"リリースに存在しないビルドです: {asset_name}")
    else:
        release = _fetch_release("stable", refresh=True)
        assets = release.get("assets") or []
        info = list_llama_builds(release, channel="stable")
        rec = next((b for b in info["builds"] if b["recommended"]), None)
        if rec is None:
            raise RuntimeError("対応する Windows ビルドがリリースに見つかりませんでした")
        main_asset = next(a for a in assets if a.get("name") == rec["asset"])

    # CUDA ビルドなら cudart 同梱 zip も取得（ランタイム DLL が本体 zip に含まれないため）
    cudart_asset = None
    vm = _LLAMA_WIN_ASSET_RE.match(main_asset["name"])
    cm = _CUDA_VARIANT_RE.match(vm.group(1)) if vm else None
    if cm:
        cudart_asset = next(
            (a for a in assets
             if a.get("name", "") == f"cudart-llama-bin-win-cuda-{cm.group(1)}-x64.zip"),
            None,
        )

    name = main_asset["name"]
    dest_dir = LLAMA_SERVER_DIR / name[: -len(".zip")]
    zips: list[tuple[dict, Path]] = [(main_asset, RUNTIME_DIR / name)]
    if cudart_asset:
        zips.append((cudart_asset, RUNTIME_DIR / cudart_asset["name"]))

    try:
        for asset, zip_path in zips:
            _download_file(asset["browser_download_url"], zip_path, asset["name"], progress_cb)
        progress_cb({"status": "extracting", "message": f"{dest_dir.name} に展開中..."})
        for _asset, zip_path in zips:
            _safe_extract_zip(zip_path, dest_dir)
    finally:
        for _asset, zip_path in zips:
            zip_path.unlink(missing_ok=True)

    if not _has_llama_exe(dest_dir):
        raise RuntimeError(f"展開後に llama-server.exe が見つかりません: {dest_dir}")
    print(f"[Runtime] llama-cpp をインストール: {dest_dir.name}")
    status = get_status()
    status["installed_llama_version"] = dest_dir.name  # activate 指定時に server が使用バージョンへ設定する
    return status


# ------------------------------------------------------------------ #
#  ffmpeg
# ------------------------------------------------------------------ #

def install_ffmpeg(progress_cb) -> dict:
    """BtbN ビルドの ffmpeg をダウンロードして runtime/ffmpeg/ に展開し PATH に追加する。"""
    zip_path = RUNTIME_DIR / "ffmpeg-master-latest-win64-gpl.zip"
    try:
        _download_file(FFMPEG_DOWNLOAD_URL, zip_path, zip_path.name, progress_cb)
        progress_cb({"status": "extracting", "message": "runtime/ffmpeg に展開中..."})
        _safe_extract_zip(zip_path, FFMPEG_DIR)
    finally:
        zip_path.unlink(missing_ok=True)

    if ffmpeg_runtime_bin() is None:
        raise RuntimeError("展開後に ffmpeg.exe が見つかりません")
    add_ffmpeg_to_path()
    print("[Runtime] ffmpeg をインストールしました")
    return get_status()


# ------------------------------------------------------------------ #
#  Whisper モデル
# ------------------------------------------------------------------ #

def install_whisper(progress_cb, model: str | None = None) -> dict:
    """faster-whisper のモデル重みを models/ へ事前ダウンロードする。

    model: ダウンロードするモデル名（WHISPER_MODELS のいずれか）。省略時はデフォルト。
    Hugging Face Hub のダウンロードはバイト単位の進捗を取りにくいため
    不定長（indeterminate）の進捗イベントのみ通知する。中断（cancel）は非対応。
    """
    model_id = model or WHISPER_MODEL_ID
    if model_id not in WHISPER_MODEL_IDS:
        raise ValueError(f"未対応の Whisper モデルです: {model_id}")
    progress_cb({
        "status": "downloading",
        "asset": f"faster-whisper {model_id}",
        "received": 0,
        "total": 0,
        "percent": None,
    })
    from faster_whisper.utils import download_model  # 重い import を遅延

    path = download_model(model_id, cache_dir=str(MODELS_DIR))
    print(f"[Runtime] Whisper モデルをダウンロード: {path}")
    return get_status()


def install(component: str, progress_cb, asset: str | None = None, model: str | None = None) -> dict:
    if component == "llama-cpp":
        return install_llama_cpp(progress_cb, asset_name=asset)
    if component == "ffmpeg":
        return install_ffmpeg(progress_cb)
    if component == "whisper":
        return install_whisper(progress_cb, model=model)
    raise ValueError(f"未対応のコンポーネント: {component}")
