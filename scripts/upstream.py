"""Read vLLM files by commit and save the inputs of a successful online check."""

import hashlib
import json
import re
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

REPO = "vllm-project/vllm"
BLOB = f"https://github.com/{REPO}/blob/"
COMMIT = re.compile("[0-9a-f]{40}")


class MissingSource(OSError):
    """The server explicitly returned 404 for an upstream file."""


def digest(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def checked_path(path: str) -> str:
    parts = PurePosixPath(path)
    if (
        not path
        or parts.is_absolute()
        or ".." in parts.parts
        or str(parts) != path
        or "\\" in path
        or ":" in path
        or path == "."
    ):
        raise ValueError(f"잘못된 원문 경로: {path!r}")
    return path


def download(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "vllm-docs-ko"})
    try:
        with urlopen(request, timeout=25) as response:
            return response.read()
    except HTTPError as exc:
        if exc.code == 404:
            raise MissingSource(f"HTTP 404: {url}") from exc
        raise OSError(f"HTTP {exc.code}: {url}") from exc


class Upstream:
    def __init__(
        self, clone: Path | None, ref: str | None, snapshot: Path | None = None
    ):
        self.clone = clone
        self.snapshot = snapshot
        self.files: dict[tuple[str, str], bytes] = {}
        if snapshot is not None:
            if clone is not None or ref is not None:
                raise ValueError(
                    "오프라인 검사는 마지막 온라인 검사 시점을 사용합니다."
                )
            self.current = self.cached("commit").decode("ascii")
            self.checked_at = self.cached("checked_at").decode("ascii")
        elif ref is not None:
            self.current = ref
        elif clone is not None:
            self.current = self.git("rev-parse", "HEAD").decode().strip()
        else:
            self.checked_at = datetime.now(UTC).isoformat(timespec="seconds")
            self.current = json.loads(
                download(f"https://api.github.com/repos/{REPO}/commits/main")
            ).get("sha", "")
        if not COMMIT.fullmatch(self.current):
            raise ValueError("비교 커밋은 40자리 소문자 Git SHA여야 합니다.")

    def cached(self, name: str) -> bytes:
        try:
            with ZipFile(self.snapshot) as archive:
                return archive.read(name)
        except (OSError, KeyError, BadZipFile) as exc:
            raise OSError(
                f"저장된 원문을 읽을 수 없습니다 ({name}). 인터넷에 연결한 뒤 기본 검사를 다시 실행하세요."
            ) from exc

    def save_snapshot(self, path: Path) -> None:
        # Publish the whole set together. A failed download must leave the last
        # complete offline comparison usable.
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as temp:
            pending = Path(temp) / "sources.zip"
            with ZipFile(pending, "w", ZIP_DEFLATED) as archive:
                archive.writestr("commit", self.current)
                archive.writestr("checked_at", self.checked_at)
                for (commit, name), data in self.files.items():
                    archive.writestr(f"{commit}/{name}", data)
            pending.replace(path)

    def git(self, *args: str) -> bytes:
        result = subprocess.run(
            ["git", "-C", str(self.clone), *args], capture_output=True, check=False
        )
        if result.returncode:
            raise OSError(result.stderr.decode(errors="replace").strip())
        return result.stdout

    def read(self, commit: str, path: str) -> bytes:
        if not COMMIT.fullmatch(commit):
            raise ValueError(f"잘못된 커밋: {commit}")
        checked_path(path)
        key = (commit, path)
        if key not in self.files:
            if self.snapshot is not None:
                data = self.cached(f"{commit}/{path}")
            elif self.clone is not None:
                data = self.git("cat-file", "blob", f"{commit}:{path}")
            else:
                data = download(
                    f"https://raw.githubusercontent.com/{REPO}/{commit}/{quote(path)}"
                )
            self.files[key] = data
        return self.files[key]
