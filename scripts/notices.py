"""Keep the generated GitHub warning separate from the translator's text."""

import re
import shutil
import tempfile
from pathlib import Path
from urllib.parse import quote

from upstream import BLOB

START = "<!-- vllm-ko:warning:start -->"
END = "<!-- vllm-ko:warning:end -->"
HEADER_END = re.compile(rb"\r?\n---(\r?\n)")


def warning(path: str) -> str:
    return (
        f"{START}\n\n"
        "> [!WARNING]\n"
        "> **영어 원문이 변경되어 번역을 다시 검토해야 합니다.**\n"
        "> 이 문서나 문서에 포함된 파일이 번역 이후 변경되었거나 이동했습니다. "
        f"[최신 영어 원문]({BLOB}main/{quote(path)})을 확인해 주세요.\n\n"
        f"{END}\n\n"
    )


def with_notice(data: bytes, path: str, stale: bool) -> bytes:
    # The YAML header has already been validated. Keep the BOM, line endings,
    # and all text outside the generated block byte-for-byte.
    end = HEADER_END.search(data)
    if end is None:
        raise ValueError("YAML 끝을 찾을 수 없습니다.")
    header, body = data[: end.end()], data[end.end() :]
    block = warning(path).encode().replace(b"\n", end.group(1))
    body = body.removeprefix(block)
    if START.encode() in body or END.encode() in body:
        raise ValueError(
            "자동 경고 영역이 수정되었거나 중복되었습니다. 내용을 확인하세요."
        )
    return header + (block if stale else b"") + body


def update_notice(file: Path, path: str, original: bytes, stale: bool) -> None:
    updated = with_notice(original, path, stale)
    if updated == original:
        return
    if file.is_symlink():
        raise ValueError("심볼릭 링크인 번역 파일은 직접 확인하세요.")
    with tempfile.TemporaryDirectory(dir=file.parent) as temp:
        pending = Path(temp) / file.name
        pending.write_bytes(updated)
        shutil.copymode(file, pending)
        if file.read_bytes() != original:
            raise ValueError("검사 중 문서가 수정되었습니다. 다시 실행하세요.")
        pending.replace(file)
    print(f"[NOTICE] {path} {'경고 추가' if stale else '경고 해제'}")
