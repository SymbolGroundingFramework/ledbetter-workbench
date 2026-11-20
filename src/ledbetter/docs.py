"""Read-only documentation index and Markdown rendering for the web UI."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import markdown

if getattr(sys, "frozen", False):
    ROOT = Path(sys._MEIPASS) / "docs"
else:
    ROOT = Path(__file__).resolve().parents[2]

DOCS = [
    {"slug": "quickstart", "file": "QUICKSTART.md", "title": "Quick start",
     "description": "Five minutes from a clone to a running workbench: prerequisites, install, first run, model setup.",
     "audience": "everyone", "status": "current"},
    {"slug": "readme", "file": "README.md", "title": "README",
     "description": "Product summary, status, and repository layout.",
     "audience": "everyone", "status": "current"},
    {"slug": "method", "file": "METHOD.md", "title": "How the ontology is inferred",
     "description": "The six-step method, how folders and manifests set scope, and what it refuses to do.",
     "audience": "everyone", "status": "current"},
    {"slug": "user-guide", "file": "USER_GUIDE.md", "title": "User guide",
     "description": "Install, ingest, review, export, and troubleshoot.",
     "audience": "users/reviewers", "status": "current"},
    {"slug": "ingest-layout", "file": "INGEST_LAYOUT.md", "title": "Ingestion layout",
     "description": "Drop-zone layout, scope manifests, and missing-manifest behavior.",
     "audience": "data stewards", "status": "current"},
    {"slug": "workspaces", "file": "WORKSPACES.md", "title": "Workspaces",
     "description": "Multi-project isolation and the multi-tenant boundary.",
     "audience": "operators/leadership", "status": "current"},
    {"slug": "ontology-logic", "file": "ONTOLOGY_LOGIC.md", "title": "Ontology logic",
     "description": "Extraction, domains, naming variants, profiling, and grounding.",
     "audience": "architects", "status": "current"},
    {"slug": "case-study", "file": "CASE_STUDY.md", "title": "Atlas case study",
     "description": "End-to-end run with observed counts and limits.",
     "audience": "everyone", "status": "current"},
    {"slug": "pain-points", "file": "PAIN_POINTS.md", "title": "Pain points and fit",
     "description": "Who feels the problem, what the Workbench does, and when it is a poor fit.",
     "audience": "buyers/champions", "status": "current"},
    {"slug": "knowledge-graph", "file": "KNOWLEDGE_GRAPH.md", "title": "Knowledge graph layer",
     "description": "Ontology versus instances, Neo4j/Stardog load shapes, and the effort to stand up a graph.",
     "audience": "architects/engineers", "status": "current"},
    {"slug": "ontology-concepts", "file": "ONTOLOGY_CONCEPTS.md", "title": "Ontology concepts",
     "description": "What ontology, TBox, SKOS, OWL, SHACL, Cypher, and recovery mean, and what the Workbench produces.",
     "audience": "everyone", "status": "current"},
    {"slug": "ontology-governance", "file": "ONTOLOGY_GOVERNANCE.md", "title": "Ontology governance",
     "description": "Claims, evidence, standing, conflicts, scope, and the honest limits of the governance layer.",
     "audience": "reviewers/architects", "status": "current"},
    {"slug": "triage", "file": "TRIAGE.md", "title": "Triage and auto-decision",
     "description": "Green/yellow/red policy, LLM guardrails, and scaling thousands of review decisions.",
     "audience": "reviewers/operators", "status": "current"},
    {"slug": "ontology-bundle", "file": "BUNDLE.md", "title": "Ontology bundle",
     "description": "The portable register, reports, standards exports, manifest, and hashes.",
     "audience": "platform teams/auditors", "status": "current"},
    {"slug": "analysis-runs", "file": "ANALYSIS_RUNS.md", "title": "Analysis runs",
     "description": "Stages, progress, cancel/restart, idempotence, changed files, and Quick vs Deep.",
     "audience": "operators/engineers", "status": "current"},
    {"slug": "ontology-inference", "file": "ONTOLOGY_INFERENCE_WHITEPAPER.md",
     "title": "Inferring business ontology (white paper)",
     "description": "The full architecture: context, evidence, adjudication, federation, and scale.",
     "audience": "architects/leadership", "status": "current"},
    {"slug": "backlog", "file": "BACKLOG.md", "title": "Backlog",
     "description": "What is fixed, what is open, and what done would mean. Ordered by what would change a decision to rely on it.",
     "audience": "everyone", "status": "current"},
    {"slug": "testing", "file": "TESTING.md", "title": "Testing",
     "description": "What is tested at which layer, the happy-path journey, and what is deliberately not tested.",
     "audience": "engineers/QA", "status": "current"},
    {"slug": "security", "file": "SECURITY.md", "title": "Security policy",
     "description": "What we consider a vulnerability, and the security posture stated plainly.",
     "audience": "operators/reviewers", "status": "current"},
    {"slug": "cli", "file": "CLI_REFERENCE.md", "title": "Command reference",
     "description": "Every lb command, its flags, exit codes, and where files land.",
     "audience": "operator", "status": "current"},
    {"slug": "troubleshooting", "file": "TROUBLESHOOTING.md",
     "title": "Troubleshooting",
     "description": "The failures a real run hits, what they mean, and what to do.",
     "audience": "operator", "status": "current"},
    {"slug": "capabilities", "file": "CAPABILITIES.md", "title": "Capabilities",
     "description": "What the workbench does, page by page, with honest limits. The current reference.",
     "audience": "everyone", "status": "current"},
    {"slug": "gap-plan", "file": "GAP_PLAN.md", "title": "Gap plan: ontology workbench",
     "description": "The reframe from reconciliation to ontology workbench, and the M-A..M-F milestones to get there.",
     "audience": "engineering/product", "status": "current"},
    {"slug": "product-map", "file": "PRODUCT_MAP.md", "title": "Product map",
     "description": "What the workbench does, the wishlist, the path, multi-project tradeoffs, and nested-subsidiary design.",
     "audience": "product/engineering", "status": "current"},
    {"slug": "charter", "file": "CHARTER.md", "title": "Charter",
     "description": "What the product is, its architecture, UX principles, quality gates, and milestones.",
     "audience": "everyone", "status": "current"},
    {"slug": "roadmap", "file": "ROADMAP.md", "title": "Roadmap",
     "description": "What is built, what is missing, how the candidates rank, and the next four milestones.",
     "audience": "product/engineering", "status": "current"},
    {"slug": "domain-alignment", "file": "DOMAIN_ALIGNMENT_WHITEPAPER.md",
     "title": "Same-domain, cross-unit alignment",
     "description": "Why domain filters matching, how a conglomerate reconstructs each unit, and what to compare across units.",
     "audience": "architects/leadership", "status": "current"},
    {"slug": "semantic-benchmark", "file": "SEMANTIC_BENCHMARK.md",
     "title": "Semantic benchmark",
     "description": "The ten reviewed cases that prove semantics, and the gaps they deliberately leave open.",
     "audience": "engineers/reviewers", "status": "current"},
    {"slug": "analyze-at-scale", "file": "ANALYZE_AT_SCALE.md",
     "title": "Analyzing thousands of files",
     "description": "Thirty-six decomposition methods, scored, and the layered fan-out design that ships.",
     "audience": "architects/engineers", "status": "current"},
    {"slug": "architecture", "file": "ARCHITECTURE.md", "title": "Architecture",
     "description": "One CLI-first engine and a thin web front end; where each layer belongs.",
     "audience": "engineers/architects", "status": "current"},
    {"slug": "demo-walkthrough", "file": "DEMO_WALKTHROUGH.md", "title": "Demo walkthrough",
     "description": "Five-minute start, analyze, progress, outputs, and LLM setup.",
     "audience": "demo/operators", "status": "current"},
    {"slug": "multi-unit", "file": "MULTI_UNIT_CORPUS.md", "title": "Multi-unit corpus",
     "description": "Vantora six-unit, twelve-department corpus with local ontology conflicts.",
     "audience": "architects", "status": "current"},
    {"slug": "extending", "file": "EXTENDING.md", "title": "Extending formats",
     "description": "How to add a source format without breaking the contract.",
     "audience": "engineers", "status": "current"},
    {"slug": "writing", "file": "WRITING_GUIDE.md", "title": "Writing guide",
     "description": "American-English house style and product terminology.",
     "audience": "writers", "status": "current"},
    {"slug": "changelog", "file": "CHANGELOG.md", "title": "Changelog",
     "description": "Release notes and known gaps.",
     "audience": "everyone", "status": "current"},
    {"slug": "acceptance", "file": "ACCEPTANCE.md", "title": "Acceptance evidence",
     "description": "Tests, evidence, and known gaps.",
     "audience": "engineers/QA", "status": "historical"},
    {"slug": "deployment", "file": "DEPLOYMENT.md", "title": "Deployment",
     "description": "Local deployment and security checklist.",
     "audience": "operators", "status": "current"},
    {"slug": "discover", "file": "DISCOVER.md", "title": "Discovery contract",
     "description": "File-based input contract and day-zero discovery.",
     "audience": "architects", "status": "current"},
    {"slug": "spec", "file": "SPEC.md", "title": "Technical specification",
     "description": "Architecture, data model, CLI, and exports.",
     "audience": "engineers", "status": "historical"},
    {"slug": "product", "file": "PRODUCT_DESCRIPTION.md", "title": "Product description",
     "description": "Detailed product definition and positioning.",
     "audience": "product/sales", "status": "historical"},
    {"slug": "white-paper", "file": "WHITE_PAPER.md", "title": "White paper",
     "description": "Customer-facing thesis and pilot framing.",
     "audience": "sales", "status": "historical"},
    {"slug": "ideas", "file": "IDEAS.md", "title": "Idea register",
     "description": "Add/later/do-not-add decisions.",
     "audience": "product", "status": "current"},
    {"slug": "faq", "file": "FAQ_50_QUESTIONS.md", "title": "FAQ",
     "description": "Anticipated customer questions.",
     "audience": "sales/support", "status": "historical"},
    {"slug": "decisions", "file": "DECISIONS.md", "title": "Decision record",
     "description": "Architectural decisions; wins on conflict.",
     "audience": "architects", "status": "current"},
    {"slug": "wireframes", "file": "WIREFRAMES.md", "title": "Wireframes",
     "description": "Layout contract for the local UI.",
     "audience": "design", "status": "historical"},
    {"slug": "todo", "file": "TODO.md", "title": "TODO and status",
     "description": "What was discussed, what is done with evidence, and what is deliberately later.",
     "audience": "everyone", "status": "current"},
]

_BY_SLUG = {d["slug"]: d for d in DOCS}


def index() -> list[dict]:
    rows = []
    for entry in DOCS:
        path = ROOT / entry["file"]
        stat = path.stat() if path.is_file() else None
        rows.append({**entry, "exists": stat is not None,
                     "bytes": stat.st_size if stat else 0,
                     "modified": stat.st_mtime if stat else None})
    return rows


def get(slug: str) -> dict | None:
    return _BY_SLUG.get(slug)


def render(entry: dict) -> str:
    path = ROOT / entry["file"]
    text = path.read_text(encoding="utf-8")
    html = markdown.markdown(
        text, extensions=["tables", "fenced_code", "sane_lists", "toc"])
    # Turn relative .md links into in-app doc links where the target is indexed.
    def replace(match):
        target = Path(match.group(1)).name
        for doc in DOCS:
            if Path(doc["file"]).name == target:
                return f'href="/docs/{doc["slug"]}"'
        return match.group(0)
    return re.sub(r'href="([^"]+\.md)(?:#[^"]*)?"', replace, html)
