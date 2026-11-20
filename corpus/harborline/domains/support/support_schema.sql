-- Support domain tables.
CREATE TABLE support_ticket (
    ticket_id  INTEGER PRIMARY KEY,
    subject    VARCHAR(200) NOT NULL,
    status     VARCHAR(20) NOT NULL CHECK (status IN ('open', 'pending', 'resolved', 'closed')),
    opened_at  TIMESTAMP NOT NULL
);
