-- Harborline Freight — core operational schema (PostgreSQL dialect).
-- The tables below are the operational shadow of the ontology: tables are
-- classes, columns are properties, foreign keys are relations, CHECKs are
-- value sets, and inline comments are the only written definitions some
-- columns have ever had.

-- customer_account: A party with a commercial agreement with Harborline.
CREATE TABLE customer_account (
    customer_id        BIGINT PRIMARY KEY,
    legal_name         VARCHAR(200) NOT NULL,
    account_status     VARCHAR(20) NOT NULL CHECK (account_status IN ('prospect', 'active', 'credit_hold', 'closed')), -- lifecycle state; active requires a signed contract
    signed_contract_at DATE,
    credit_limit       DECIMAL(12,2),
    created_at         TIMESTAMP NOT NULL
);

-- lane: A repeated origin-destination pair with a planned transit time.
CREATE TABLE lane (
    lane_id          INTEGER PRIMARY KEY,
    origin_port      VARCHAR(8) NOT NULL,
    destination_port VARCHAR(8) NOT NULL,
    transit_days     INTEGER NOT NULL,
    mode             VARCHAR(10) NOT NULL CHECK (mode IN ('road', 'rail', 'ocean', 'air'))
);

-- booking: A customer request that reserves capacity before a shipment exists.
CREATE TABLE booking (
    booking_id         BIGINT PRIMARY KEY,
    customer_id        BIGINT NOT NULL REFERENCES customer_account(customer_id),
    lane_id            INTEGER REFERENCES lane(lane_id),
    booking_status     VARCHAR(20) NOT NULL CHECK (booking_status IN ('draft', 'confirmed', 'in_transit', 'delivered', 'cancelled')), -- reservation lifecycle, not cargo lifecycle
    requested_pickup_at TIMESTAMP,
    created_at         TIMESTAMP NOT NULL
);

-- shipment: A commercial movement of goods from origin to final destination under one booking.
CREATE TABLE shipment (
    shipment_id     BIGINT PRIMARY KEY,
    booking_id      BIGINT NOT NULL REFERENCES booking(booking_id),
    shipment_status VARCHAR(20) NOT NULL CHECK (shipment_status IN ('planned', 'in_transit', 'arrived', 'delivered', 'cancelled')), -- cargo lifecycle; one booking may produce several shipments
    departed_at     TIMESTAMP,
    arrived_at      TIMESTAMP,
    delivered_at    TIMESTAMP
);

-- consignment: Goods tendered under a single house bill of lading.
CREATE TABLE consignment (
    consignment_id  BIGINT PRIMARY KEY,
    shipment_id     BIGINT NOT NULL REFERENCES shipment(shipment_id),
    house_bol       VARCHAR(40) NOT NULL,
    shipper_name    VARCHAR(200) NOT NULL,
    consignee_name  VARCHAR(200) NOT NULL,
    piece_count     INTEGER NOT NULL,
    gross_weight_kg DECIMAL(12,3) NOT NULL
);

-- leg: One carrier movement between two points within a shipment.
CREATE TABLE leg (
    leg_id          BIGINT PRIMARY KEY,
    shipment_id     BIGINT NOT NULL REFERENCES shipment(shipment_id),
    carrier_code    VARCHAR(12) NOT NULL,
    mode            VARCHAR(10) NOT NULL CHECK (mode IN ('road', 'rail', 'ocean', 'air')),
    origin_port     VARCHAR(8),
    destination_port VARCHAR(8),
    departed_at     TIMESTAMP,
    arrived_at      TIMESTAMP
);

-- terminal_visit: A container's stay at a terminal; dwell time is measured here.
CREATE TABLE terminal_visit (
    visit_id      BIGINT PRIMARY KEY,
    shipment_id   BIGINT NOT NULL REFERENCES shipment(shipment_id),
    terminal_code VARCHAR(8) NOT NULL,
    gate_in_at    TIMESTAMP NOT NULL,
    gate_out_at   TIMESTAMP
);

-- exception_event: An unplanned event requiring an operations decision.
CREATE TABLE exception_event (
    exception_id   BIGINT PRIMARY KEY,
    shipment_id    BIGINT NOT NULL REFERENCES shipment(shipment_id),
    exception_code VARCHAR(20) NOT NULL CHECK (exception_code IN ('delay', 'damage', 'customs_hold', 'documentation', 'other')),
    severity       VARCHAR(10) CHECK (severity IN ('low', 'medium', 'high')),
    opened_at      TIMESTAMP NOT NULL,
    resolved_at    TIMESTAMP
);

-- invoice: A billing document posted against a customer account.
CREATE TABLE invoice (
    invoice_id     BIGINT PRIMARY KEY,
    customer_id    BIGINT NOT NULL REFERENCES customer_account(customer_id),
    shipment_id    BIGINT REFERENCES shipment(shipment_id),
    amount         DECIMAL(12,2) NOT NULL,
    posted_at      TIMESTAMP NOT NULL,
    invoice_status VARCHAR(12) NOT NULL CHECK (invoice_status IN ('draft', 'posted', 'paid', 'void'))
);
