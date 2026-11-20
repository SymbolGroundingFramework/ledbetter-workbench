-- Specialty capabilities: water services, tunneling, and utility-scale solar.
CREATE SCHEMA IF NOT EXISTS specialty;

-- well: A drilled water or mineral extraction structure.
CREATE TABLE specialty.well (
    well_id             SERIAL PRIMARY KEY,
    business_unit_id    INTEGER NOT NULL REFERENCES core.business_unit(business_unit_id),
    project_id          INTEGER REFERENCES construction.project(project_id),
    well_number         VARCHAR(50) NOT NULL,
    well_type           VARCHAR(30) NOT NULL CHECK (well_type IN ('vertical', 'horizontal_collector', 'rehabilitation', 'exploration')),
    depth_feet          NUMERIC(8,1),
    capacity_mgd        NUMERIC(8,2),
    status              VARCHAR(20) NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'drilling', 'developed', 'active', 'abandoned'))
);

-- well_test: A pumping or water-quality test on a well.
CREATE TABLE specialty.well_test (
    well_test_id        SERIAL PRIMARY KEY,
    well_id             INTEGER NOT NULL REFERENCES specialty.well(well_id),
    test_date           DATE NOT NULL,
    test_type           VARCHAR(30) NOT NULL CHECK (test_type IN ('pump', 'step_drawdown', 'water_quality', 'video_inspection')),
    yield_gpm           NUMERIC(10,2),
    drawdown_feet       NUMERIC(8,2),
    result_note         TEXT
);

-- tunnel_segment: A precast ring segment installed by a TBM.
CREATE TABLE specialty.tunnel_segment (
    segment_id          BIGSERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    tbm_equipment_id    INTEGER REFERENCES core.equipment(equipment_id),
    ring_number         INTEGER NOT NULL,
    segment_number      INTEGER NOT NULL,
    chainage_start      NUMERIC(10,2),
    chainage_end        NUMERIC(10,2),
    diameter_feet       NUMERIC(6,2),
    installed_at        TIMESTAMPTZ,
    UNIQUE (project_id, ring_number, segment_number)
);

-- tbm_run: A tunneling drive by one machine on one project.
CREATE TABLE specialty.tbm_run (
    tbm_run_id          SERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    equipment_id        INTEGER NOT NULL REFERENCES core.equipment(equipment_id),
    run_number          INTEGER NOT NULL,
    start_chainage      NUMERIC(10,2),
    end_chainage        NUMERIC(10,2),
    started_at          DATE,
    finished_at         DATE,
    UNIQUE (project_id, run_number)
);

-- solar_array: A utility-scale solar block and its tracker configuration.
CREATE TABLE specialty.solar_array (
    array_id            SERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    block_code          VARCHAR(20) NOT NULL,
    tracker_type        VARCHAR(30) CHECK (tracker_type IN ('single_axis', 'fixed_tilt', 'dual_axis')),
    panel_count         INTEGER,
    dc_capacity_mw      NUMERIC(8,3),
    UNIQUE (project_id, block_code)
);
