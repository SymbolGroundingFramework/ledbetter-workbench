-- Customer support and service levels.
CREATE SCHEMA IF NOT EXISTS support;

-- sla_policy: A service-level target by priority and channel.
CREATE TABLE support.sla_policy (
    sla_id           INTEGER PRIMARY KEY,
    policy_nm        VARCHAR(120) NOT NULL,
    priority_cd      VARCHAR(10) CHECK (priority_cd IN ('P1', 'P2', 'P3', 'P4')),
    response_hours   NUMERIC(6,2) NOT NULL,
    resolution_hours NUMERIC(6,2) NOT NULL
);

-- ticket: A customer support issue.
CREATE TABLE support.ticket (
    ticket_id        INTEGER PRIMARY KEY,
    acct_id          INTEGER,
    account_name     VARCHAR(200),
    subject          VARCHAR(250) NOT NULL,
    priority_cd      VARCHAR(10) NOT NULL,
    status_cd        VARCHAR(20) CHECK (status_cd IN ('new', 'open', 'pending', 'resolved', 'closed')),
    opened_at        TIMESTAMP NOT NULL,
    closed_at        TIMESTAMP,
    sla_id           INTEGER REFERENCES support.sla_policy(sla_id)
);

-- interaction: One contact event on a ticket.
CREATE TABLE support.interaction (
    interaction_id   INTEGER PRIMARY KEY,
    ticket_id        INTEGER NOT NULL REFERENCES support.ticket(ticket_id),
    channel_cd       VARCHAR(20) CHECK (channel_cd IN ('email', 'phone', 'chat', 'portal')),
    interaction_at   TIMESTAMP NOT NULL,
    agent_id         INTEGER,
    notes            VARCHAR(500)
);
