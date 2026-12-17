-- DIGITWIN PostGIS Migration Rollback Script (Migration 002)
-- Safely reverses Migration 001 objects in foreign-key dependency order.

DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON audit_logs;
DROP FUNCTION IF EXISTS prevent_audit_mutation();
DROP TABLE IF EXISTS revoked_tokens CASCADE;
DROP TABLE IF EXISTS imported_features CASCADE;
DROP TABLE IF EXISTS gis_datasets CASCADE;
DROP TABLE IF EXISTS audit_logs CASCADE;
DROP TABLE IF EXISTS users CASCADE;
DROP TABLE IF EXISTS simulation_logs CASCADE;
DROP TABLE IF EXISTS scenarios CASCADE;
DROP TABLE IF EXISTS dependency_edges CASCADE;
DROP TABLE IF EXISTS assets CASCADE;
DROP TABLE IF EXISTS schema_migrations CASCADE;
