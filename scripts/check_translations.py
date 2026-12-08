"""Validate Korean pages against their reviewed source, then report upstream drift."""

import argparse
import os
import sys
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

import yaml
from markup import Page, front_matter, inspect_page
from notices import update_notice, with_notice
from upstream import BLOB, COMMIT, MissingSource, Upstream, checked_path, digest

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / ".translation-cache" / "sources.zip"
FAILURES = (OSError, ValueError, yaml.YAMLError)


def source_links(path: str, commit: str) -> tuple[str, str]:
    path = quote(path)
    return f"{BLOB}main/{path}", f"{BLOB}{commit}/{path}"


def metadata(source: Upstream, path: str) -> str:
    if not path.startswith("docs/") or not path.endswith(".md"):
        raise ValueError("docs/ 아래의 원문 Markdown 경로를 지정하세요.")
    sha = digest(source.read(source.current, path))
    latest, pinned = source_links(path, source.current)
    return (
        f'source_commit: "{source.current}"\nsource_sha256: "{sha}"\n\n'
        f"[최신 영어 원문]({latest}) | [번역 기준 원문]({pinned})"
    )


def local_file(root: Path, path: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError(f"저장소 안에서 파일을 찾을 수 없습니다: {path}")
    # Windows also opens incorrectly capitalized paths. GitHub distinguishes case.
    current = root
    requested = Path(os.path.abspath(path))
    for part in requested.relative_to(root).parts:
        if part not in {entry.name for entry in current.iterdir()}:
            raise ValueError(f"경로 대소문자를 확인하세요: {path}")
        current = current / part
    return resolved


def section_exists(text: str, section: str) -> bool:
    if not section or all(piece.isdigit() or not piece for piece in section.split(":")):
        return True
    lines = [line.strip() for line in text.splitlines()]
    start = f"--8<-- [start:{section}]"
    end = f"--8<-- [end:{section}]"
    return start in lines and end in lines[lines.index(start) + 1 :]


class Checker:
    def __init__(self, root: Path, source: Upstream):
        self.root = root.resolve()
        self.source = source
        self.errors = []
        self.stale = []
        self.originals: dict[tuple[str, str], Page] = {}
        self.translations: dict[Path, tuple[str, str, Page]] = {}
        self.original_bytes: dict[Path, bytes] = {}

    def english(self, commit: str, path: str) -> Page:
        key = (commit, path)
        if key not in self.originals:
            data = self.source.read(commit, path)
            self.originals[key] = inspect_page(
                data.decode("utf-8-sig").replace("\r\n", "\n")
            )
        return self.originals[key]

    def translation(self, path: Path) -> tuple[str, str, Page]:
        if path not in self.translations:
            local_file(self.root, path)
            raw = path.read_bytes()
            self.original_bytes[path] = raw
            clean = with_notice(raw, path.relative_to(self.root).as_posix(), False)
            commit, sha, body = front_matter(
                clean.decode("utf-8-sig").replace("\r\n", "\n")
            )
            self.translations[path] = commit, sha, inspect_page(body)
        return self.translations[path]

    def local(self, path: Path) -> Page:
        if path.is_relative_to(self.root / "docs"):
            return self.translation(path)[2]
        local_file(self.root, path)
        text = path.read_text(encoding="utf-8-sig")
        return inspect_page(text)

    def check_link(self, page: Path, link: str):
        url = urlsplit(link)
        if not link or url.scheme.lower() in {"javascript", "data", "file"}:
            raise ValueError(f"잘못된 링크: {link!r}")
        anchor = unquote(url.fragment)
        if link.startswith(BLOB):
            ref, _, path = unquote(url.path).split("/blob/", 1)[1].partition("/")
            if ref == "main":
                ref = self.source.current
            if not COMMIT.fullmatch(ref):
                raise ValueError(
                    f"영어 파일 링크에는 main 또는 전체 커밋을 쓰세요: {link}"
                )
            self.source.read(ref, path)
            if (
                anchor
                and path.endswith(".md")
                and anchor not in self.english(ref, path).anchors
            ):
                raise ValueError(f"영어 문서의 제목 링크를 확인하세요: {link}")
        elif not url.scheme and not url.netloc:
            target = local_file(
                self.root, page.parent / unquote(url.path) if url.path else page
            )
            if (
                anchor
                and target.suffix == ".md"
                and anchor not in self.local(target).anchors
            ):
                raise ValueError(f"문서의 제목 링크를 확인하세요: {link}")

    def check_links(self, path: Path, page: Page):
        for link in dict.fromkeys(page.links):
            try:
                self.check_link(path, link)
            except FAILURES as exc:
                self.errors.append(f"{path.relative_to(self.root)} → {link}: {exc}")

    def check_drift(self, path: str, commit: str) -> bool:
        # Traverse the reviewed graph. A new or removed edge changes its parent.
        pending = [path]
        seen = set()
        changed = False
        while pending:
            dependency = pending.pop()
            if dependency in seen:
                continue
            seen.add(dependency)
            reviewed = self.source.read(commit, dependency)
            try:
                current = self.source.read(self.source.current, dependency)
            except MissingSource as exc:
                self.errors.append(f"{path}: 최신 원문 경로를 확인하세요. {exc}")
                changed = True
                continue
            if digest(reviewed) != digest(current):
                changed = True
                self.stale.append(
                    f"{path} ← {dependency} ({commit[:8]} → {self.source.current[:8]})"
                )
            if dependency.endswith(".md"):
                for spec in self.english(commit, dependency).includes:
                    pending.append(spec.split(":", 1)[0])
        return changed

    def check_includes(self, path: str, original: Page, translated: Page):
        # A whole untranslated snippet may be replaced by an explicit English link.
        included_files = {spec.split(":", 1)[0] for spec in translated.includes}
        expected = []
        for spec in original.includes:
            target = spec.split(":", 1)[0]
            fallback = f"{BLOB}main/{quote(target)}"
            if target in included_files or fallback not in translated.links:
                expected.append(spec)
        if expected != translated.includes:
            self.errors.append(
                f"{path}: 포함 파일의 순서, 구간 이름 또는 미번역 영어 링크를 확인하세요."
            )
        for spec in translated.includes:
            target, _, section = spec.partition(":")
            file = local_file(self.root, self.root / checked_path(target))
            if not section_exists(file.read_text(encoding="utf-8-sig"), section):
                self.errors.append(f"{path}: 포함 구간 누락: {spec}")

    def check_translation(self, file: Path, write_notices: bool):
        previous_errors = len(self.errors)
        path = file.relative_to(self.root).as_posix()
        commit, expected, translated = self.translation(file)
        reviewed = self.source.read(commit, path)
        if digest(reviewed) != expected:
            raise ValueError("source_sha256과 기준 커밋의 원문이 다릅니다.")
        original = self.english(commit, path)
        if original.headings != translated.headings:
            self.errors.append(
                f"{path}: 제목 단계 또는 순서가 다릅니다. 원문 {original.headings}, 번역 {translated.headings}"
            )
        if not path.endswith(".inc.md"):
            for link in source_links(path, commit):
                if link not in translated.links:
                    self.errors.append(f"{path}: 영어 원문 링크 누락: {link}")
        if original.blocks != translated.blocks:
            position = next(
                (
                    i
                    for i, pair in enumerate(zip(original.blocks, translated.blocks), 1)
                    if pair[0] != pair[1]
                ),
                min(len(original.blocks), len(translated.blocks)) + 1,
            )
            self.errors.append(
                f"{path}: {position}번째 코드 블록부터 다릅니다. "
                f"원문 {len(original.blocks)}개, 번역 {len(translated.blocks)}개"
            )
        if original.options != translated.options:
            self.errors.append(
                f"{path}: 인라인 CLI 옵션 차이. 누락 {dict(original.options - translated.options)}, "
                f"추가 {dict(translated.options - original.options)}"
            )
        self.check_links(file, translated)
        self.check_includes(path, original, translated)
        changed = self.check_drift(path, commit)
        # Never clear a warning until the page passes its own checks.
        if (
            write_notices
            and not path.endswith(".inc.md")
            and (changed or len(self.errors) == previous_errors)
        ):
            update_notice(file, path, self.original_bytes[file], changed)

    def run(self, strict: bool, write_notices: bool = False) -> int:
        pages = sorted((self.root / "docs").rglob("*.md"))
        if not pages:
            self.errors.append("docs/에 검사할 번역이 없습니다.")
        for file in pages:
            try:
                self.check_translation(file, write_notices)
            except FAILURES as exc:
                self.errors.append(f"{file.relative_to(self.root)}: {exc}")
        for file in self.root.glob("*.md"):
            try:
                self.check_links(file, self.local(file))
            except FAILURES as exc:
                self.errors.append(f"{file.name}: {exc}")
        for item in self.stale:
            print(f"[REVIEW] {item}")
        for item in self.errors:
            print(f"[ERROR] {item}")
        print(f"비교 커밋 {self.source.current}")
        print(
            f"번역 {len(pages)}개 / 재검토 항목 {len(self.stale)}개 / 오류 {len(self.errors)}개"
        )
        return int(bool(self.errors or (strict and self.stale)))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="vLLM 한국어 번역을 영어 원문과 대조합니다."
    )
    parser.add_argument(
        "--upstream",
        type=Path,
        help="로컬 vLLM Git 저장소에서 읽기 (기본 비교 대상 HEAD)",
    )
    parser.add_argument(
        "--ref", help="비교할 공식 원문 커밋 40자리 (온라인 기본값 main)"
    )
    parser.add_argument(
        "--strict", action="store_true", help="재검토 항목도 실패로 처리"
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="마지막 온라인 검사 때 저장한 원문으로 비교합니다. 문서 경고는 그대로 둡니다.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="번역 문서 상단의 경고를 수정하지 않고 검사합니다.",
    )
    parser.add_argument(
        "--metadata",
        metavar="docs/PAGE.md",
        help="검토 후 복사할 메타데이터와 원문 링크 출력",
    )
    args = parser.parse_args()
    try:
        source = Upstream(args.upstream, args.ref, SNAPSHOT if args.offline else None)
        live = not args.offline and args.upstream is None and args.ref is None
        if args.offline:
            print(
                f"[OFFLINE] {source.checked_at}에 저장한 원문 기준입니다. 이후 변경은 온라인에서 확인하세요."
            )
        if args.metadata:
            print(metadata(source, args.metadata))
            return 0
        checker = Checker(ROOT, source)
        result = checker.run(args.strict, write_notices=live and not args.check_only)
        if live and not checker.errors:
            source.save_snapshot(SNAPSHOT)
        return result
    except FAILURES as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
