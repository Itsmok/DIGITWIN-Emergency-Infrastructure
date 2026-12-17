-- DIGITWIN Production / Institutional Pilot PostgreSQL + PostGIS Schema (Migration 001)
-- Target Engine: PostgreSQL 15+ with PostGIS 3.x (EPSG:4326 WGS84)

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(32) PRIMARY KEY,
    description VARCHAR(240) NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS assets (
    id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    sector VARCHAR(16) NOT NULL CHECK (sector IN ('PWR', 'WTR', 'MED', 'TEL', 'TRN')),
    lat DOUBLE PRECISION NOT NULL CHECK (lat BETWEEN -90.0 AND 90.0),
    lng DOUBLE PRECISION NOT NULL CHECK (lng BETWEEN -180.0 AND 180.0),
    geom GEOMETRY(Point, 4326) NOT NULL,
    region VARCHAR(64) NOT NULL DEFAULT 'bhimavaram',
    district VARCHAR(80) NOT NULL DEFAULT 'West Godavari',
    mandal VARCHAR(80) NOT NULL DEFAULT '',
    status VARCHAR(32) NOT NULL DEFAULT 'operational',
    operational_capacity DOUBLE PRECISION NOT NULL DEFAULT 100.0 CHECK (operational_capacity BETWEEN 0.0 AND 100.0),
    criticality INTEGER NOT NULL DEFAULT 3 CHECK (criticality BETWEEN 1 AND 5),
    backup_cap_hours INTEGER NOT NULL DEFAULT 0 CHECK (backup_cap_hours >= 0),
    backup_hours_left INTEGER NOT NULL DEFAULT 0 CHECK (backup_hours_left >= 0),
    repair_time_hrs INTEGER NOT NULL DEFAULT 4 CHECK (repair_time_hrs >= 1),
    repair_cost INTEGER NOT NULL DEFAULT 50 CHECK (repair_cost >= 0),
    capacity VARCHAR(160) NOT NULL DEFAULT 'Nominal',
    downstream_benefit VARCHAR(240) NOT NULL DEFAULT '',
    failure_reason TEXT,
    is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_assets_geom ON assets USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_assets_region_sector ON assets (region, sector);

CREATE TABLE IF NOT EXISTS dependency_edges (
    id SERIAL PRIMARY KEY,
    from_asset_id VARCHAR(64) NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    to_asset_id VARCHAR(64) NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    dependency_type VARCHAR(64) NOT NULL,
    weight DOUBLE PRECISION NOT NULL DEFAULT 1.0 CHECK (weight > 0.0),
    CONSTRAINT uq_edge_pair UNIQUE (from_asset_id, to_asset_id, dependency_type)
);

CREATE TABLE IF NOT EXISTS scenarios (
    id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    description TEXT NOT NULL,
    initial_disruptions JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE TABLE IF NOT EXISTS simulation_logs (
    id BIGSERIAL PRIMARY KEY,
    scenario_id VARCHAR(64) NOT NULL,
    region VARCHAR(64) NOT NULL DEFAULT 'bhimavaram',
    sim_time_hour INTEGER NOT NULL DEFAULT 0 CHECK (sim_time_hour BETWEEN 0 AND 24),
    resilience_score DOUBLE PRECISION NOT NULL,
    operational_count INTEGER NOT NULL,
    at_risk_count INTEGER NOT NULL,
    disrupted_count INTEGER NOT NULL,
    compute_time_ms DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role VARCHAR(32) NOT NULL CHECK (
        role IN ('readonly_analyst', 'response_officer', 'district_operator', 'apsdma_admin', 'system_admin')
    ),
    full_name VARCHAR(120) NOT NULL DEFAULT '',
    district_scope VARCHAR(64) NOT NULL DEFAULT 'all',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGSERIAL PRIMARY KEY,
    actor_username VARCHAR(64) NOT NULL,
    actor_role VARCHAR(32) NOT NULL,
    action VARCHAR(48) NOT NULL,
    resource_type VARCHAR(48) NOT NULL,
    resource_id VARCHAR(128) DEFAULT '',
    outcome VARCHAR(24) NOT NULL DEFAULT 'SUCCESS',
    client_ip VARCHAR(64) DEFAULT 'unknown',
    details TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_created_at ON audit_logs (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_logs (action);

CREATE TABLE IF NOT EXISTS gis_datasets (
    id VARCHAR(64) PRIMARY KEY,
    dataset_name VARCHAR(120) NOT NULL,
    source_department VARCHAR(120) NOT NULL,
    dataset_version VARCHAR(32) NOT NULL,
    layer_type VARCHAR(64) NOT NULL,
    crs VARCHAR(32) NOT NULL DEFAULT 'EPSG:4326',
    feature_count INTEGER NOT NULL DEFAULT 0,
    validation_status VARCHAR(32) NOT NULL DEFAULT 'VALIDATED',
    provenance_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_by VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS imported_features (
    id BIGSERIAL PRIMARY KEY,
    dataset_id VARCHAR(64) NOT NULL REFERENCES gis_datasets(id) ON DELETE CASCADE,
    feature_id VARCHAR(64) NOT NULL,
    name VARCHAR(160) NOT NULL,
    layer_type VARCHAR(64) NOT NULL,
    sector VARCHAR(16) NOT NULL,
    district VARCHAR(80) NOT NULL DEFAULT '',
    mandal VARCHAR(80) NOT NULL DEFAULT '',
    geometry_type VARCHAR(32) NOT NULL DEFAULT 'Point',
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    geojson_geometry TEXT NOT NULL DEFAULT '{}',
    geom GEOMETRY(Geometry, 4326) NOT NULL,
    properties_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    criticality INTEGER NOT NULL DEFAULT 3,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_imported_features_geom ON imported_features USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_imported_features_district ON imported_features (LOWER(district), layer_type);

CREATE TABLE IF NOT EXISTS revoked_tokens (
    jti VARCHAR(64) PRIMARY KEY,
    expires_at BIGINT NOT NULL,
    revoked_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enforce append-only protection on audit_logs against SQL UPDATE/DELETE mutations
CREATE OR REPLACE FUNCTION prevent_audit_mutation()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'audit_logs is append-only: % forbidden', TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON audit_logs;
CREATE TRIGGER trg_audit_logs_immutable
    BEFORE UPDATE OR DELETE ON audit_logs
    FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation();

INSERT INTO schema_migrations (version, description)
VALUES ('001_postgis_schema', 'Initial PostGIS spatial, RBAC, revoked_tokens, and append-only audit_logs schema')
ON CONFLICT (version) DO NOTHING;
