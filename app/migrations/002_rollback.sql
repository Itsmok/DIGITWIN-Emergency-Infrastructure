-- DIGITWIN PostGIS Migration Rollback Script (Migration 002)
-- Safely reverses Migration 001 objects in foreign-key dependency order.

DROP TABLE IF EXISTS imported_features CASCADE;
DROP TABLE IF EXISTS gis_datasets CASCADE;
DROP TABLE IF EXISTS audit_logs CASCADE;
DROP TABLE IF EXISTS users CASCADE;
DROP TABLE IF EXISTS simulation_logs CASCADE;
DROP TABLE IF EXISTS scenarios CASCADE;
DROP TABLE IF EXISTS dependency_edges CASCADE;
DROP TABLE IF EXISTS assets CASCADE;
