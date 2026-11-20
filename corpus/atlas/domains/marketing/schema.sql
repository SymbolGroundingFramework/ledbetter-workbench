-- Marketing automation: campaigns, segments, touches, web behavior.
CREATE SCHEMA IF NOT EXISTS marketing;

-- campaign: A coordinated marketing effort with a budget and a window.
CREATE TABLE marketing.campaign (
    campaign_id      INTEGER PRIMARY KEY,
    campaign_nm      VARCHAR(160) NOT NULL,
    channel_cd       VARCHAR(20) CHECK (channel_cd IN ('email', 'paid_search', 'social', 'event', 'webinar')),
    start_dt         DATE,
    end_dt           DATE,
    budget_amt       NUMERIC(14,2)
);

-- segment: A named audience used by campaigns.
CREATE TABLE marketing.segment (
    segment_id       INTEGER PRIMARY KEY,
    segment_nm       VARCHAR(120) NOT NULL,
    segment_type     VARCHAR(30) CHECK (segment_type IN ('industry', 'region', 'behavior', 'lifecycle')),
    criteria_txt     VARCHAR(400)
);

-- campaign_member: One client or prospect targeted by one campaign.
CREATE TABLE marketing.campaign_member (
    member_id        INTEGER PRIMARY KEY,
    campaign_id      INTEGER NOT NULL REFERENCES marketing.campaign(campaign_id),
    client_key       VARCHAR(40),
    client_name      VARCHAR(200),
    segment_id       INTEGER REFERENCES marketing.segment(segment_id),
    sent_dt          DATE,
    response_cd      VARCHAR(20) CHECK (response_cd IN ('sent', 'open', 'click', 'reply', 'unsubscribe'))
);

-- email_event: One email touch and its engagement outcome.
CREATE TABLE marketing.email_event (
    event_id         INTEGER PRIMARY KEY,
    campaign_id      INTEGER REFERENCES marketing.campaign(campaign_id),
    client_key       VARCHAR(40),
    event_type       VARCHAR(20) CHECK (event_type IN ('send', 'open', 'click', 'bounce', 'unsubscribe')),
    event_dt         TIMESTAMP,
    device_type      VARCHAR(20)
);

-- web_visit: One session on the Atlas web property.
CREATE TABLE marketing.web_visit (
    visit_id         INTEGER PRIMARY KEY,
    client_key       VARCHAR(40),
    visit_dt         TIMESTAMP,
    landing_page     VARCHAR(200),
    page_views       INTEGER,
    source_cd        VARCHAR(30),
    converted        BOOLEAN NOT NULL DEFAULT FALSE
);
