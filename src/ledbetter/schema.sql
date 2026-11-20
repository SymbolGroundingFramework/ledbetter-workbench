-- =====================================================================
-- LEDBETTER WORKBENCH â€” type-layer tables for the Studio
-- ---------------------------------------------------------------------
-- Design rule: The Studio does not create a second home. These tables
-- live *inside* the UMS ledger. A candidate type is a claim with
-- standing; a mapping is a projection contract row; every row cites an
-- artifact span. The ontology module is rebuilt from accepted rows.
--
-- SQLite dialect (the pipeline's starter substrate). PostgreSQL notes
-- are inline where a type or constraint differs.
-- =====================================================================

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------
-- 0. Sources and evidence
-- ---------------------------------------------------------------------

CREATE TABLE source (
    source_id        TEXT PRIMARY KEY,          -- uuid
    kind             TEXT NOT NULL CHECK (kind IN (
                        'ddl','yaml','catalog','document','email','chat',
                        'transcript','etl','bi','glossary','ontology','code',
                        'database','other','unknown')),
    uri              TEXT NOT NULL,             -- path or connection string
    display_name     TEXT NOT NULL,
    sha256           TEXT NOT NULL,             -- content hash at ingest
    byte_size        INTEGER,
    captured_at      TEXT NOT NULL,             -- ISO-8601
    owner_hint       TEXT,                      -- from file metadata, if any
    system           TEXT NOT NULL DEFAULT 'default',
    department       TEXT NOT NULL DEFAULT '',
    context          TEXT NOT NULL DEFAULT '',
    status           TEXT NOT NULL DEFAULT 'registered'
                        CHECK (status IN ('registered','parsed','failed','stale')),
    UNIQUE (sha256, uri)
);

CREATE TABLE artifact_span (
    span_id          TEXT PRIMARY KEY,
    source_id        TEXT NOT NULL REFERENCES source(source_id),
    selector_kind    TEXT NOT NULL CHECK (selector_kind IN
                        ('line_range','char_range','table_column','email_message','cell')),
    selector         TEXT NOT NULL,             -- "212" / "412-480" / "crm.customer.status"
    quoted_text      TEXT,                      -- exact slice, for audit
    quoted_sha256    TEXT,
    created_at       TEXT NOT NULL
);

CREATE INDEX idx_span_source ON artifact_span(source_id);

-- The parsed structural model. P0 needs a persisted table inventory so
-- `lb report` can run after `lb discover` without re-parsing, and so
-- table-role coverage is queryable like everything else.
CREATE TABLE source_table (
    source_id        TEXT NOT NULL REFERENCES source(source_id),
    table_name       TEXT NOT NULL,
    system           TEXT NOT NULL DEFAULT 'default',
    department       TEXT NOT NULL DEFAULT '',
    role             TEXT NOT NULL CHECK (role IN
                        ('entity','reference','junction','history','audit',
                         'view','config','fact','dimension')),
    line             INTEGER,
    column_count     INTEGER NOT NULL DEFAULT 0,
    pk_json          TEXT,                      -- JSON array of PK columns
    comment          TEXT,
    PRIMARY KEY (source_id, table_name)
);

CREATE INDEX idx_source_table_role ON source_table(role);

-- Background analysis runs. Stage-level restart; no byte-level checkpoints.
CREATE TABLE analysis_job (
    job_id           TEXT PRIMARY KEY,
    folder           TEXT NOT NULL,
    out_dir          TEXT NOT NULL,
    dist_dir         TEXT NOT NULL DEFAULT '',
    mode             TEXT NOT NULL DEFAULT 'quick',
    status           TEXT NOT NULL DEFAULT 'queued'
                        CHECK (status IN ('queued','running','completed',
                                          'failed','canceled','interrupted')),
    stage            TEXT NOT NULL DEFAULT 'queued',
    progress         INTEGER NOT NULL DEFAULT 0,
    files            INTEGER NOT NULL DEFAULT 0,
    message          TEXT,
    error            TEXT,
    cancel_requested INTEGER NOT NULL DEFAULT 0,
    created_at       TEXT NOT NULL,
    started_at       TEXT,
    finished_at      TEXT
);

-- Cross-system ontology correspondences. Proposals only; never a merge.
CREATE TABLE system_link (
    link_id          TEXT PRIMARY KEY,
    system_a         TEXT NOT NULL,
    system_b         TEXT NOT NULL,
    department_a     TEXT NOT NULL DEFAULT '',
    department_b     TEXT NOT NULL DEFAULT '',
    label_a          TEXT NOT NULL,
    label_b          TEXT NOT NULL,
    relation         TEXT NOT NULL DEFAULT 'closeMatch',
    confidence       REAL,
    method           TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'proposed',
    evidence         TEXT,
    created_at       TEXT NOT NULL
);

-- Whole-corpus reconciliation: one model pass that compares every department.
-- A proposal, never a merge.
CREATE TABLE reconcile_proposal (
    proposal_id      TEXT PRIMARY KEY,
    term_a           TEXT NOT NULL,
    term_b           TEXT NOT NULL,
    file_a           TEXT NOT NULL DEFAULT '',
    file_b           TEXT NOT NULL DEFAULT '',
    relation         TEXT NOT NULL DEFAULT 'sameConcept',
    confidence       REAL,
    conditions       TEXT NOT NULL DEFAULT '',
    context_a        TEXT NOT NULL DEFAULT '',
    context_b        TEXT NOT NULL DEFAULT '',
    method           TEXT NOT NULL DEFAULT 'llm-reconcile',
    status           TEXT NOT NULL DEFAULT 'proposed',
    provisional      INTEGER NOT NULL DEFAULT 0,
    policy_decision  TEXT NOT NULL DEFAULT '',
    decision_policy  TEXT NOT NULL DEFAULT '',
    why              TEXT,
    quote_a          TEXT,
    quote_b          TEXT,
    created_at       TEXT NOT NULL
);

-- LLM-derived business purpose per column. This is a proposal, never a merge:
-- it gives the matcher a semantic join key ("customer name") across tables.
CREATE TABLE column_purpose (
    table_name       TEXT NOT NULL,
    column_name      TEXT NOT NULL,
    purpose          TEXT NOT NULL,
    model            TEXT,
    prompt_version   TEXT,
    created_at       TEXT NOT NULL,
    PRIMARY KEY (table_name, column_name)
);

-- ---------------------------------------------------------------------
-- 1. Vocabulary tether (Synapedia)
-- ---------------------------------------------------------------------

CREATE TABLE sense (
    sense_id         TEXT PRIMARY KEY,
    canonical_id     TEXT,                      -- Synapedia canonical ID, NULL if unresolved
    lemma            TEXT NOT NULL,
    microgloss       TEXT,
    namespace        TEXT,                      -- public | private:acme | ...
    dictionary_ver   TEXT,
    status           TEXT NOT NULL DEFAULT 'unresolved'
                        CHECK (status IN ('resolved','unresolved','ambiguous','private')),
    resolved_by      TEXT,                      -- claim id of the tether
    resolved_at      TEXT
);

CREATE INDEX idx_sense_lemma ON sense(lemma);

-- ---------------------------------------------------------------------
-- 1b. Domains - the scope registry (SPEC section 8b)
--     Declared outranks inferred. Domain != profile: a domain is the
--     business area a claim is scoped IN; a profile is the external
--     standard a projection aligns TO.
-- ---------------------------------------------------------------------

CREATE TABLE domain (
    domain_id        TEXT PRIMARY KEY,
    name             TEXT NOT NULL UNIQUE,          -- 'marketing', 'lending', 'call_center'
    status           TEXT NOT NULL DEFAULT 'inferred'
                        CHECK (status IN ('inferred','declared','retired')),
    basis            TEXT,                          -- inferred: evidence summary; declared: declaration record
    owner            TEXT,                          -- declared: who may amend the registry
    created_at       TEXT NOT NULL,
    declared_at      TEXT,                          -- declared: when ratified
    review_at        TEXT                           -- declared: next review date
);

CREATE TABLE domain_membership (
    domain_id        TEXT NOT NULL REFERENCES domain(domain_id),
    member_kind      TEXT NOT NULL CHECK (member_kind IN
                        ('source','table','term','candidate','definition_claim')),
    member_ref       TEXT NOT NULL,                 -- source_id / table name / candidate_id / claim_id
    evidence_span    TEXT REFERENCES artifact_span(span_id),  -- inferred: why we think so
    assigned_by      TEXT NOT NULL,                 -- 'inferred:<rule>' or actor name
    assigned_at      TEXT NOT NULL,
    PRIMARY KEY (domain_id, member_kind, member_ref)
);

-- ---------------------------------------------------------------------
-- 2. Candidates â€” the type layer
-- ---------------------------------------------------------------------

CREATE TABLE type_candidate (
    candidate_id     TEXT PRIMARY KEY,
    kind             TEXT NOT NULL CHECK (kind IN
                        ('class','property','relation','constraint','value_set',
                         'definition','decision','question','steward')),
    label            TEXT NOT NULL,             -- surface label, e.g. "Customer"
    normalized_label TEXT NOT NULL,             -- lower/trim/casefold
    system           TEXT NOT NULL DEFAULT 'default',
    department       TEXT NOT NULL DEFAULT '',
    parent_id        TEXT REFERENCES type_candidate(candidate_id),
    definition       TEXT,
    role_code        TEXT,                      -- for kind='relation': closed 15 roles
    predicate_lemma  TEXT,                      -- for kind='relation': the verb
    standing         TEXT NOT NULL DEFAULT 'candidate'
                        CHECK (standing IN ('candidate','corroborated','accepted',
                                            'disputed','rejected','retired')),
    extractor        TEXT NOT NULL,             -- 'ddl','dbt','doc','email','etl','bi','llm:model@ver'
    confidence       REAL,                      -- model output only; NULL for deterministic
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
);

CREATE INDEX idx_candidate_kind ON type_candidate(kind, standing);
CREATE INDEX idx_candidate_label ON type_candidate(normalized_label);

-- Declared SQL type for property candidates. Kept separate so the type is
-- available to OWL datatype ranges without overloading the definition text.
CREATE TABLE column_type (
    candidate_id     TEXT PRIMARY KEY REFERENCES type_candidate(candidate_id),
    data_type        TEXT NOT NULL
);

-- Data profile from a tabular source (SQLite first). One row per column.
CREATE TABLE data_profile (
    profile_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id        TEXT REFERENCES source(source_id),
    table_name       TEXT NOT NULL,
    column_name      TEXT NOT NULL,
    row_count        INTEGER NOT NULL,
    null_count       INTEGER NOT NULL,
    distinct_count   INTEGER NOT NULL,
    min_value        TEXT,
    max_value        TEXT,
    sample_values    TEXT,
    candidate_key    INTEGER NOT NULL DEFAULT 0,
    value_set        TEXT,
    profiled_at      TEXT NOT NULL,
    UNIQUE (source_id, table_name, column_name)
);

-- Lexicon entries: public sense rows are snapshots of an external dictionary;
-- private entries are organization-scoped senses.
CREATE TABLE lexicon_entry (
    entry_id         TEXT PRIMARY KEY,
    namespace        TEXT NOT NULL,
    canonical_id     TEXT NOT NULL,
    lemma            TEXT NOT NULL,
    part_of_speech   TEXT,
    microgloss       TEXT,
    gloss            TEXT,
    source           TEXT NOT NULL,
    is_public        INTEGER NOT NULL DEFAULT 0,
    status           TEXT NOT NULL DEFAULT 'proposed',
    created_at       TEXT NOT NULL
);

-- A term links to at most one selected entry; alternatives stay in the row.
CREATE TABLE term_link (
    term             TEXT PRIMARY KEY,
    term_normalized  TEXT NOT NULL,
    entry_id         TEXT REFERENCES lexicon_entry(entry_id),
    namespace        TEXT,
    relation         TEXT,
    method           TEXT,
    confidence       REAL,
    status           TEXT NOT NULL DEFAULT 'proposed',
    definition       TEXT,
    alternatives     TEXT,
    created_at       TEXT NOT NULL
);

CREATE TABLE candidate_evidence (
    candidate_id     TEXT NOT NULL REFERENCES type_candidate(candidate_id),
    span_id          TEXT NOT NULL REFERENCES artifact_span(span_id),
    evidence_kind    TEXT NOT NULL CHECK (evidence_kind IN
                        ('structural','definitional','decision','usage','mapping')),
    note             TEXT,
    PRIMARY KEY (candidate_id, span_id, evidence_kind)
);

CREATE TABLE definition_claim (
    claim_id         TEXT PRIMARY KEY,
    candidate_id     TEXT REFERENCES type_candidate(candidate_id),
    term             TEXT NOT NULL,
    definition       TEXT NOT NULL,
    holder           TEXT NOT NULL,             -- person/role who asserted it
    asserted_at      TEXT,
    valid_from       TEXT,                      -- when this definition took effect
    valid_until      TEXT,                      -- set on supersession; never deleted
    span_id          TEXT NOT NULL REFERENCES artifact_span(span_id),
    standing         TEXT NOT NULL DEFAULT 'asserted'
                        CHECK (standing IN ('asserted','reported','decided',
                                            'disputed','superseded','withdrawn',
                                            'candidate','corroborated','accepted',
                                            'rejected','retired')),
    supersedes       TEXT REFERENCES definition_claim(claim_id),
    scope            TEXT NOT NULL DEFAULT 'global'
                        CHECK (scope IN ('global','domain','entity','jurisdiction',
                                         'product','channel','process','population','composite')),
    assertion_mode   TEXT NOT NULL DEFAULT 'stated'
                        CHECK (assertion_mode IN ('stated','policy','implemented',
                                                  'proposed','hypothetical')),
    polarity         TEXT NOT NULL DEFAULT 'positive'
                        CHECK (polarity IN ('positive','negative')),
    conditions       TEXT NOT NULL DEFAULT '',   -- '; '-joined, verbatim
    exceptions       TEXT NOT NULL DEFAULT '',
    domain_id        TEXT REFERENCES domain(domain_id)  -- required when scope='domain'
);

CREATE TABLE disagreement (
    disagreement_id  TEXT PRIMARY KEY,
    term             TEXT NOT NULL,
    claim_a          TEXT NOT NULL REFERENCES definition_claim(claim_id),
    claim_b          TEXT NOT NULL REFERENCES definition_claim(claim_id),
    severity         TEXT NOT NULL DEFAULT 'material'
                        CHECK (severity IN ('informational','material','blocking')),
    status           TEXT NOT NULL DEFAULT 'open'
                        CHECK (status IN ('open','adjudicated','deferred','kept')),
    adjudication     TEXT,                      -- claim id of the adjudicating decision
    ruling           TEXT CHECK (ruling IN
                        ('a_governs','b_governs','split','supersede',
                         'scope_partition','defer')),
    created_at       TEXT NOT NULL
);

-- ---------------------------------------------------------------------
-- 3. Profiles and alignment (projection contracts)
-- ---------------------------------------------------------------------

CREATE TABLE profile (
    profile_id       TEXT PRIMARY KEY,
    name             TEXT NOT NULL,
    version          TEXT NOT NULL,
    iri              TEXT,
    license          TEXT,
    reasoning        TEXT,                      -- 'none' | 'RDFS' | 'OWL-RL' | 'DL'
    authority        TEXT,                      -- owner of the profile
    source_id        TEXT REFERENCES source(source_id),
    UNIQUE (name, version)
);

CREATE TABLE mapping (
    mapping_id       TEXT PRIMARY KEY,
    candidate_id     TEXT NOT NULL REFERENCES type_candidate(candidate_id),
    profile_id       TEXT NOT NULL REFERENCES profile(profile_id),
    target_iri       TEXT NOT NULL,
    match_type       TEXT NOT NULL CHECK (match_type IN
                        ('exact','close','broader','narrower','related',
                         'candidate','rejected')),
    assessment_basis TEXT,                      -- why this match was proposed
    evidence_span    TEXT REFERENCES artifact_span(span_id),
    reviewer         TEXT,
    status           TEXT NOT NULL DEFAULT 'candidate'
                        CHECK (status IN ('candidate','asserted','rejected','unresolved')),
    effective_date   TEXT,
    created_at       TEXT NOT NULL
);

CREATE INDEX idx_mapping_profile ON mapping(profile_id, status);

-- ---------------------------------------------------------------------
-- 4. Governance and runs
-- ---------------------------------------------------------------------

CREATE TABLE app_user (
    user_id          TEXT PRIMARY KEY,
    name             TEXT NOT NULL UNIQUE,
    role             TEXT NOT NULL CHECK (role IN ('viewer','reviewer','admin')),
    pw_salt          TEXT NOT NULL,
    pw_hash          TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    disabled         INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE review_event (
    event_id         TEXT PRIMARY KEY,
    subject_kind     TEXT NOT NULL CHECK (subject_kind IN ('candidate','concept','predicate','rule','mapping','disagreement','axiom')),
    subject_id       TEXT NOT NULL,
    action           TEXT NOT NULL CHECK (action IN
                        ('accept','reject','defer','edit','split','merge','retire','adjudicate')),
    actor            TEXT NOT NULL,
    at               TEXT NOT NULL,
    scope            TEXT,                          -- 'global' | <kind>:<ref>
    retired_at       TEXT,                          -- set when the entity is cleared per DECISIONS D11 (scope-partition rulings)
    note             TEXT,
    before_json      TEXT,
    after_json       TEXT
);

CREATE TABLE projection_run (
    run_id           TEXT PRIMARY KEY,
    profile_id       TEXT REFERENCES profile(profile_id),
    formats          TEXT NOT NULL,             -- comma-separated
    started_at       TEXT NOT NULL,
    finished_at      TEXT,
    stats_json       TEXT,                      -- counts, coverage, duration
    loss_report      TEXT,                      -- declared loss, non-empty required
    status           TEXT NOT NULL DEFAULT 'running'
                        CHECK (status IN ('running','ok','warn','failed'))
);

CREATE TABLE conformance_result (
    result_id        TEXT PRIMARY KEY,
    run_id           TEXT NOT NULL REFERENCES projection_run(run_id),
    shape_iri        TEXT,
    conforms         INTEGER NOT NULL CHECK (conforms IN (0,1)),
    violations_json  TEXT
);

CREATE TABLE gap_item (
    gap_id           TEXT PRIMARY KEY,
    run_id           TEXT REFERENCES projection_run(run_id),
    kind             TEXT NOT NULL CHECK (kind IN
                        ('unresolved_term','missing_parent','invalid_role',
                         'no_evidence','conflict','profile_unmapped','other')),
    subject          TEXT NOT NULL,
    reason           TEXT NOT NULL,
    evidence_span    TEXT REFERENCES artifact_span(span_id),
    created_at       TEXT NOT NULL
);

CREATE TABLE steward_candidate (
    steward_id       TEXT PRIMARY KEY,
    person           TEXT NOT NULL,
    evidence_span    TEXT NOT NULL REFERENCES artifact_span(span_id),
    answered_terms   INTEGER DEFAULT 0,
    confidence       REAL,
    status           TEXT NOT NULL DEFAULT 'candidate'
                        CHECK (status IN ('candidate','confirmed','rejected'))
);

CREATE TABLE competency_question (
    question_id      TEXT PRIMARY KEY,
    text             TEXT NOT NULL,
    source_span      TEXT REFERENCES artifact_span(span_id),
    answered_by_run  TEXT REFERENCES projection_run(run_id),
    answer_status    TEXT NOT NULL DEFAULT 'unanswered'
                        CHECK (answer_status IN ('unanswered','answered','gapped'))
);

CREATE TABLE drift_event (
    drift_id         TEXT PRIMARY KEY,
    from_run         TEXT REFERENCES projection_run(run_id),
    to_run           TEXT REFERENCES projection_run(run_id),
    kind             TEXT NOT NULL CHECK (kind IN
                        ('added','removed','renamed','retyped','mapping_changed')),
    subject          TEXT NOT NULL,
    detail           TEXT,
    created_at       TEXT NOT NULL
);

-- ---------------------------------------------------------------------
-- 5. Views the GUI and CLI read
-- ---------------------------------------------------------------------

CREATE VIEW v_candidate_summary AS
SELECT c.candidate_id, c.kind, c.label, c.standing, c.extractor,
       COUNT(e.span_id)              AS evidence_count,
       COUNT(DISTINCT s.source_id)   AS source_count
FROM type_candidate c
LEFT JOIN candidate_evidence e ON e.candidate_id = c.candidate_id
LEFT JOIN artifact_span s      ON s.span_id = e.span_id
GROUP BY c.candidate_id;

CREATE VIEW v_open_conflict AS
SELECT d.disagreement_id, d.term, d.severity, d.status,
       a.definition AS definition_a, a.holder AS holder_a, a.asserted_at AS at_a,
       b.definition AS definition_b, b.holder AS holder_b, b.asserted_at AS at_b
FROM disagreement d
JOIN definition_claim a ON a.claim_id = d.claim_a
JOIN definition_claim b ON b.claim_id = d.claim_b
WHERE d.status = 'open';

CREATE VIEW v_unresolved AS
SELECT 'term' AS kind, lemma AS subject, 'no canonical sense' AS reason
FROM sense WHERE status = 'unresolved'
UNION ALL
SELECT 'candidate', label, 'no evidence span'
FROM type_candidate c
WHERE NOT EXISTS (SELECT 1 FROM candidate_evidence e WHERE e.candidate_id = c.candidate_id)
UNION ALL
SELECT 'mapping', m.target_iri, 'mapping not asserted'
FROM mapping m WHERE m.status = 'unresolved';

-- ---------------------------------------------------------------------
-- 6. UMS integration notes
-- ---------------------------------------------------------------------
-- In the full UMS schema these tables are prefixed `ls_` and joined to
-- `claim` on (candidate_id = claim_id) where the candidate is promoted.
-- Promotion writes a `BE` predication:
--     BE(THEME=<candidate>, ATTRIBUTE=<class>, standing=<...>, basis=<span>)
-- so a type assignment is auditable by the same machinery as prose.
--
-- The ledger remains the home. SKOS/OWL/SHACL/Cypher exports are
-- projections and must write a row in projection_run with a non-empty
-- loss_report. A projection with an empty loss report fails the build.

CREATE TABLE data_lineage (
    edge_id          TEXT PRIMARY KEY,
    source_id        TEXT REFERENCES source(source_id),
    source_file      TEXT NOT NULL,
    source_table     TEXT NOT NULL,
    target_table     TEXT NOT NULL,
    kind             TEXT NOT NULL,      -- ctas | insert | merge | model
    statement        TEXT,
    created_at       TEXT NOT NULL
);

CREATE INDEX idx_lineage_target ON data_lineage(target_table);

CREATE TABLE table_domain (
    source_id   TEXT NOT NULL REFERENCES source(source_id),
    table_name  TEXT NOT NULL,
    domain      TEXT NOT NULL,
    confidence  REAL,
    reason      TEXT,
    method      TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    PRIMARY KEY (source_id, table_name, domain)
);

CREATE TABLE table_match (
    match_id      TEXT PRIMARY KEY,
    a_key         TEXT NOT NULL,
    b_key         TEXT NOT NULL,
    a_table       TEXT NOT NULL,
    b_table       TEXT NOT NULL,
    a_unit        TEXT NOT NULL DEFAULT '',
    b_unit        TEXT NOT NULL DEFAULT '',
    department    TEXT NOT NULL DEFAULT '',
    score         REAL,
    coverage      REAL,
    relationship  TEXT,
    confidence    REAL,
    rationale     TEXT,
    conditions    TEXT NOT NULL DEFAULT '[]',
    purpose       TEXT NOT NULL DEFAULT '',
    differences   TEXT NOT NULL DEFAULT '[]',
    status        TEXT NOT NULL DEFAULT 'proposed',
    provisional   INTEGER NOT NULL DEFAULT 0,
    policy_decision TEXT NOT NULL DEFAULT '',
    decision_policy TEXT NOT NULL DEFAULT '',
    method        TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

CREATE TABLE data_lineage_column (
    edge_id       TEXT PRIMARY KEY,
    source_id     TEXT REFERENCES source(source_id),
    source_file   TEXT NOT NULL,
    source_table  TEXT NOT NULL,
    source_column TEXT NOT NULL,
    target_table  TEXT NOT NULL,
    target_column TEXT NOT NULL,
    kind          TEXT NOT NULL,
    statement     TEXT,
    created_at    TEXT NOT NULL
);

CREATE TABLE org_unit (
    unit_id       TEXT PRIMARY KEY,
    name          TEXT NOT NULL UNIQUE,
    parent_id     TEXT REFERENCES org_unit(unit_id),
    kind          TEXT NOT NULL DEFAULT 'subsidiary',
    ownership_pct REAL,
    valid_from    TEXT,
    valid_to      TEXT,
    notes         TEXT,
    created_at    TEXT NOT NULL
);

CREATE TABLE rollup_proposal (
    rollup_id     TEXT PRIMARY KEY,
    domain        TEXT NOT NULL,
    parent_unit   TEXT NOT NULL,
    label         TEXT NOT NULL,
    members       TEXT NOT NULL DEFAULT '[]',
    confidence    REAL,
    rationale     TEXT,
    status        TEXT NOT NULL DEFAULT 'proposed',
    method        TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

-- The governed ontology: concepts, predicates, and rules as first-class,
-- reviewable, versioned objects. Proposals, never silent merges.
CREATE TABLE concept (
    concept_id    TEXT PRIMARY KEY,
    label         TEXT NOT NULL,
    definition    TEXT,
    domain        TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL DEFAULT 'proposed'
                  CHECK (status IN ('proposed','accepted','rejected','deprecated')),
    source        TEXT NOT NULL DEFAULT '',
    version       INTEGER NOT NULL DEFAULT 1,
    supersedes    TEXT,
    curated       INTEGER NOT NULL DEFAULT 0,
    kind          TEXT NOT NULL DEFAULT '',
    kind_basis    TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE TABLE predicate (
    predicate_id  TEXT PRIMARY KEY,
    label         TEXT NOT NULL,
    subject       TEXT NOT NULL,
    object        TEXT NOT NULL,
    evidence      TEXT,
    status        TEXT NOT NULL DEFAULT 'proposed'
                  CHECK (status IN ('proposed','accepted','rejected','deprecated')),
    source        TEXT NOT NULL DEFAULT '',
    version       INTEGER NOT NULL DEFAULT 1,
    supersedes    TEXT,
    created_at    TEXT NOT NULL
);

CREATE TABLE rule (
    rule_id       TEXT PRIMARY KEY,
    statement     TEXT NOT NULL,
    kind          TEXT NOT NULL DEFAULT 'invariant',
    subject       TEXT,
    expression    TEXT,
    evidence      TEXT,
    status        TEXT NOT NULL DEFAULT 'proposed'
                  CHECK (status IN ('proposed','accepted','rejected','deprecated')),
    source        TEXT NOT NULL DEFAULT '',
    version       INTEGER NOT NULL DEFAULT 1,
    supersedes    TEXT,
    created_at    TEXT NOT NULL
);

CREATE TABLE instance (
    instance_id   TEXT PRIMARY KEY,
    concept       TEXT NOT NULL,
    label         TEXT NOT NULL,
    source        TEXT NOT NULL DEFAULT '',
    row_ref       TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL
);

CREATE TABLE instance_edge (
    edge_id       TEXT PRIMARY KEY,
    subject_id    TEXT NOT NULL,
    predicate     TEXT NOT NULL,
    object_id     TEXT NOT NULL,
    evidence      TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL
);
