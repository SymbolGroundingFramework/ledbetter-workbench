"""Language-agnostic code extraction.

There is one Python AST; there are dozens of other languages. A per-language
parser per language is not maintainable here, so this reads the shapes almost
every language shares: a type declaration keyword, a documentation comment above
it, and field/property declarations in its body. It under-claims on purpose:
a field that cannot be read confidently is skipped, not guessed.
"""
from __future__ import annotations

import re

from .model import Candidate, Gap

TYPE = re.compile(
    r"^\s*(?:(?:export|public|private|protected|internal|abstract|final|sealed|"
    r"partial|static|pub|open|data)\s+)*"
    r"(class|struct|interface|enum|record|trait|union|protocol|object|module|message)\s+"
    r"([A-Za-z_]\w*)")
FIELD = re.compile(
    r"^\s*(?:(?:public|private|protected|internal|readonly|static|final|const|"
    r"volatile|pub|mut|late|var|let|val)\s+)*"
    r"([A-Za-z_][\w<>\[\],.? :]*?)\s+([A-Za-z_]\w*)\s*(?:=|;|:|\{ get)")
GO_TYPE = re.compile(r"^\s*type\s+([A-Za-z_]\w*)\s+struct")
GO_FIELD = re.compile(r"^\s*([A-Za-z_]\w*)\s+([A-Za-z_][\w\[\]*,.]*)\s*$")
COLON_FIELD = re.compile(
    r"^\s*(?:pub|readonly|private|public|protected|internal)?\s*"
    r"([A-Za-z_]\w*)\s*:\s*([A-Za-z_][\w<>\[\],.? |]*)")
COMMENT = re.compile(r"^\s*(?://[/!]?|/\*+|\*+/|\*|#|--)\s?(.*)$")
SKIP = {"if", "for", "while", "switch", "case", "return", "using", "import",
        "package", "namespace", "include", "else", "catch", "try", "throw",
        "new", "delete", "sizeof", "typedef", "template", "operator"}
LANG = {".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp",
        ".hpp": "cpp", ".hh": "cpp", ".cs": "csharp", ".java": "java",
        ".kt": "kotlin", ".kts": "kotlin", ".go": "go", ".rs": "rust",
        ".rb": "ruby", ".php": "php", ".ts": "typescript", ".tsx": "typescript",
        ".js": "javascript", ".jsx": "javascript", ".swift": "swift",
        ".scala": "scala", ".m": "objc", ".mm": "objc", ".lua": "lua",
        ".pl": "perl", ".pm": "perl", ".dart": "dart", ".fs": "fsharp",
        ".vb": "vb", ".zig": "zig", ".ex": "elixir", ".exs": "elixir"}


def language(suffix: str) -> str:
    return LANG.get((suffix or "").lower(), "unknown")


def _clean_comment(lines: list[str]) -> str:
    parts = []
    for line in lines:
        match = COMMENT.match(line)
        text = (match.group(1) if match else line).strip().strip("*/").strip()
        if text:
            parts.append(text)
    return " ".join(parts)[:400]


GUARD = re.compile(
    r"\b(?:if|require|assert|throw|raise|return\s+error)\b[^;\n]{8,200}?")
THROW = re.compile(
    r"\b(?:throw|raise|RAISE_APPLICATION_ERROR|RAISERROR)\b[^;\n]{0,200}?")


def extract_guards(text: str, filename: str, suffix: str = "") -> list[dict]:
    """Business-logic guards from method bodies: if/throw/raise/require/assert.
    These are the rules code enforces, as evidence-backed candidates."""
    lang = language(suffix)
    guards = []
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("//", "#", "*")):
            continue
        if THROW.search(stripped) or (stripped.startswith("if") and
                any(k in stripped for k in ("throw", "raise", "return error",
                                             "InvalidOperation", "ValueError"))):
            guards.append({"line": number, "text": stripped[:240],
                           "file": filename, "lang": lang})
    return guards


def parse_generic(text: str, filename: str, suffix: str = ""
                  ) -> tuple[list[Candidate], list[Gap]]:
    lang = language(suffix)
    extractor = f"code:{lang}"
    records: list[Candidate] = []
    gaps: list[Gap] = []
    current_class = ""
    depth = 0
    pending_comments: list[str] = []

    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            pending_comments = []
            continue
        if COMMENT.match(line) and not stripped.startswith(("///",)):
            pending_comments.append(line)
            continue

        go_match = GO_TYPE.match(line)
        if go_match:
            current_class = go_match.group(1)
            records.append(Candidate(
                kind="class", label=current_class, anchor=current_class,
                line=number, selector_kind="line_range", selector=str(number),
                quoted=stripped,
                definition=_clean_comment(pending_comments) or None,
                extractor=extractor, confidence=0.55,
                evidence_kind="structural"))
            pending_comments = []
            continue

        type_match = TYPE.match(line)
        if type_match:
            keyword, name = type_match.group(1), type_match.group(2)
            if keyword in ("impl", "extension"):
                pending_comments = []
                continue
            current_class = name
            records.append(Candidate(
                kind="class", label=name, anchor=name, line=number,
                selector_kind="line_range", selector=str(number),
                quoted=stripped,
                definition=_clean_comment(pending_comments) or None,
                extractor=extractor, confidence=0.55,
                evidence_kind="structural"))
            depth = stripped.count("{") - stripped.count("}")
            pending_comments = []
            continue

        if current_class and depth >= 0:
            first = stripped.split()[0].lower().rstrip("(<:")
            if first not in SKIP and "(" not in stripped.split("=")[0]:
                field_type = field_name = ""
                go_match = GO_FIELD.match(line) if lang == "go" else None
                colon_match = COLON_FIELD.match(line)
                plain_match = FIELD.match(line)
                if go_match:
                    field_name, field_type = go_match.group(1), go_match.group(2)
                elif colon_match:
                    field_name, field_type = colon_match.group(1), colon_match.group(2)
                elif plain_match:
                    field_type, field_name = plain_match.group(1), plain_match.group(2)
                if field_name:
                    field_type, field_name = field_type.strip(), field_name.strip()
                    if field_name.lower() not in SKIP and len(field_type) <= 60 and field_type:
                        records.append(Candidate(
                            kind="property",
                            label=f"{current_class}.{field_name}",
                            anchor=f"{current_class}.{field_name}", line=number,
                            selector_kind="line_range", selector=str(number),
                            quoted=stripped,
                            definition=_clean_comment(pending_comments) or None,
                            extractor=extractor, confidence=0.45,
                            evidence_kind="structural"))
                        pending_comments = []
                        depth += stripped.count("{") - stripped.count("}")
                        continue

        pending_comments = []
        depth += stripped.count("{") - stripped.count("}")

    if not any(record.kind == "class" for record in records):
        gaps.append(Gap("other", filename,
                        f"no type declarations recognized ({lang}); "
                        "file is text and was still available to the LLM lane"))
    return records, gaps
