import re
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser

import markdown
import yaml
from markdown.extensions.toc import slugify_unicode
from upstream import COMMIT, checked_path

OPTION = re.compile(r"(?<![\w-])--[a-zA-Z][\w-]*")
SNIPPET = re.compile(r"""--8<--\s+["']([^"']+)["']\s*$""")
MARKER = re.compile(r"--8<--\s+\[(?:start|end):[^\]]+\]")


def front_matter(text: str) -> tuple[str, str, str]:
    if not text.startswith("---\n"):
        raise ValueError("문서 맨 위에 YAML 메타데이터가 필요합니다.")
    header, end, body = text[4:].partition("\n---\n")
    if not end:
        raise ValueError("YAML 메타데이터의 닫는 ---가 없습니다.")
    tree = yaml.compose(header, Loader=yaml.SafeLoader)
    if tree is None or tree.id != "mapping":
        raise ValueError("메타데이터는 키와 값으로 작성하세요.")
    keys = [key.value for key, _ in tree.value if isinstance(key, yaml.ScalarNode)]
    for key in ("source_commit", "source_sha256"):
        if keys.count(key) != 1:
            raise ValueError(f"{key} 항목이 정확히 한 개 필요합니다.")
    metadata = yaml.safe_load(header)
    commit = metadata.get("source_commit")
    sha = metadata.get("source_sha256")
    if not isinstance(commit, str) or not COMMIT.fullmatch(commit):
        raise ValueError("source_commit은 40자리 소문자 문자열이어야 합니다.")
    if not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{64}", sha):
        raise ValueError("source_sha256은 64자리 소문자 문자열이어야 합니다.")
    return commit, sha, body


@dataclass
class Page:
    links: list[str] = field(default_factory=list)
    anchors: set[str] = field(default_factory=set)
    blocks: list[tuple[str, str]] = field(default_factory=list)
    options: Counter = field(default_factory=Counter)
    includes: list[str] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)


class Inspector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.page = Page()
        self.in_pre = False
        self.code = None
        self.language = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.page.headings.append(tag)
        for key in ("id", "name"):
            if attrs.get(key):
                self.page.anchors.add(attrs[key])
        for key in ("href", "src"):
            if attrs.get(key) is not None:
                self.page.links.append(attrs[key])
        for source in (attrs.get("srcset") or "").split(","):
            if source.strip():
                self.page.links.append(source.split()[0])
        if tag == "pre":
            self.in_pre = True
        if tag == "code":
            self.code = []
            self.language = attrs.get("class", "")

    def handle_endtag(self, tag):
        if tag == "pre":
            self.in_pre = False
        if tag == "code" and self.code is not None:
            text = "".join(self.code)
            if self.in_pre:
                self.page.blocks.append((self.language, text))
            elif OPTION.search(text):
                # Keep values too, so changing --port 8000 to --port 9000 is visible.
                self.page.options[text] += 1
            self.code = None

    def handle_data(self, data):
        if self.code is not None:
            self.code.append(data)
            return
        for line in data.splitlines():
            line = line.strip()
            if not line.startswith("--8<--") or MARKER.fullmatch(line):
                continue
            match = SNIPPET.fullmatch(line)
            if not match:
                raise ValueError(f"지원하지 않는 포함 구문: {line}")
            spec = match[1]
            checked_path(spec.split(":", 1)[0])
            self.page.includes.append(spec)


def inspect_page(text: str) -> Page:
    # Upstream YAML can look like a Markdown heading or a code block.
    if text.startswith("---\n") and "\n---\n" in text[4:]:
        text = text[4:].partition("\n---\n")[2]
    html = markdown.markdown(
        text,
        extensions=[
            "attr_list",
            "toc",
            "admonition",
            "tables",
            "pymdownx.tabbed",
            "pymdownx.highlight",
            "pymdownx.superfences",
        ],
        extension_configs={
            "toc": {"slugify": slugify_unicode},
            "pymdownx.highlight": {"use_pygments": False},
        },
    )
    parser = Inspector()
    parser.feed(html)
    parser.close()
    return parser.page
