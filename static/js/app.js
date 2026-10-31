/**
 * DIGITWIN: Emergency Infrastructure Digital Twin
 * Decision Support Platform for Andhra Pradesh State Disaster Management Authority (APSDMA)
 * 
 * Production-Ready Dual-Mode Digital Twin Architecture:
 * - Topological Cascade Simulator (NetworkX API / Client-Side Graph Traversal Engine)
 * - Optimal Recovery Action Queue (Google OR-Tools MIP Solver / Heuristic Knapsack Matrix)
 * - GIS Infrastructure Map (Esri Dark Tactical Basemap, Zero API Key Requirement)
 * - Multi-Sector Dependency Engine (Power, Water, Healthcare, Telecom, Transport)
 * - Full Dynamic State Synchronization across Map, Graph, Inventory, and Analytics
 */

const API_BASE = window.location.origin.startsWith('http') ? '/api/v1' : null;

// ============================================================================
// APPLICATION STATE (SINGLE SOURCE OF TRUTH)
// ============================================================================
const state = {
  activeTab: 'map',
  activeRegion: 'bhimavaram', // Default: Central District (Bhimavaram)
  activeScenario: 'flood',     // Initial Hazard: Severe Riverine Flood
  simTime: 0,
  isPlaying: false,
  playInterval: null,
  selectedAssetId: 'med-1',
  filterSector: 'ALL',
  filterStatus: 'ALL',
  searchQuery: '',
  cycloneSeverity: 'cat4',
  cycloneSurgeKm: 12,
  activeStrategy: 'bottleneck_cascade',
  resources: {
    teams: 6,
    techs: 12,
    vehicles: 8,
    heavy: 3,
    pumps: 4,
    generators: 4,
    max_shift_hours: 24
  },
  assets: [],
  edges: [],
  repairedIds: new Set(),
  manualFaultIds: new Set(),
  customAssets: [],
  workflowStages: { 1: 'completed', 2: 'completed', 3: 'ready', 4: 'completed', 5: 'completed', 6: 'completed' },
  leafletMap: null,
  baseTileGroup: null,
  mapMarkers: {},
  hazardLayer: null,
  cycloneLayer: null,
  charts: {},
  graphZoom: 1.0,
  pendingFaultAssetId: null,
  optimizationPlan: null,
  searchCenter: null,
  tempPickerMarker: null
};
window.state = state;

// ============================================================================
// DEMONSTRATION INFRASTRUCTURE ASSETS (22 Bhimavaram + 10 Palakollu)
// ============================================================================
const INITIAL_ASSETS = [
  // --- BHIMAVARAM REGIONAL MUNICIPAL DATASET (22 Demonstration Assets) ---
  // Power Sector
  { id: 'pwr-3', name: '[DEMO] Thermal Power Station', sector: 'PWR', lat: 16.595, lng: 81.440, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 5, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 12, repair_cost: 150, capacity: '500 MW Baseload', downstream_benefit: 'Regional Grid Intertie Feeder' },
  { id: 'pwr-1', name: '[DEMO] Grid Substation Alpha', sector: 'PWR', lat: 16.570, lng: 81.490, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 5, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 6, repair_cost: 85, capacity: '220 kV Primary Hub', downstream_benefit: 'Power for Central Water & North Grid' },
  { id: 'pwr-4', name: '[DEMO] Solar/BESS Microgrid Hub', sector: 'PWR', lat: 16.535, lng: 81.470, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 3, backup_cap_hours: 8, backup_hours_left: 8, repair_time_hrs: 3, repair_cost: 35, capacity: '25 MW / 50 MWh BESS', downstream_benefit: 'Emergency Islanding Auxiliary Backup' },
  { id: 'pwr-2', name: '[DEMO] Grid Substation Beta', sector: 'PWR', lat: 16.495, lng: 81.545, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 5, repair_cost: 65, capacity: '132 kV Regional Feeder', downstream_benefit: 'South District & Hospital Feeder' },
  { id: 'pwr-5', name: '[DEMO] West Industrial Substation', sector: 'PWR', lat: 16.480, lng: 81.450, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 3, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 4, repair_cost: 45, capacity: '66 kV Industrial Feed', downstream_benefit: 'Port Pumping & Harbor Cranes' },

  // Water Sector
  { id: 'wtr-5', name: '[DEMO] River Intake Sluice Gate', sector: 'WTR', lat: 16.590, lng: 81.465, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 1, backup_hours_left: 1, repair_time_hrs: 4, repair_cost: 30, capacity: 'Flood Control Gate', downstream_benefit: 'Raw Water Hydraulic Head Pressure' },
  { id: 'wtr-1', name: '[DEMO] Central Water Treatment Plant', sector: 'WTR', lat: 16.555, lng: 81.480, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 5, backup_cap_hours: 3, backup_hours_left: 3, repair_time_hrs: 5, repair_cost: 60, capacity: '120 MLD River Intake', downstream_benefit: 'Supplies 140,000 Citizens & Hospitals' },
  { id: 'wtr-2', name: '[DEMO] North Booster Pumping Station', sector: 'WTR', lat: 16.585, lng: 81.520, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 4, repair_cost: 35, capacity: '45 MLD Booster', downstream_benefit: 'Pressurizes North Medical Zone' },
  { id: 'wtr-3', name: '[DEMO] South Water Reservoir & Tank', sector: 'WTR', lat: 16.480, lng: 81.530, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 3, backup_cap_hours: 6, backup_hours_left: 6, repair_time_hrs: 3, repair_cost: 25, capacity: '80 ML Gravity Tank', downstream_benefit: 'Gravity Backup for South Core' },
  { id: 'wtr-4', name: '[DEMO] District Potable Distribution Grid', sector: 'WTR', lat: 16.520, lng: 81.535, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 1, backup_hours_left: 1, repair_time_hrs: 3, repair_cost: 30, capacity: 'Primary Pipeline Grid', downstream_benefit: 'Feeds Dialysis & Apex Hospital' },

  // Healthcare Sector
  { id: 'med-1', name: '[DEMO] Apex Multi-Specialty Hospital', sector: 'MED', lat: 16.530, lng: 81.525, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 5, backup_cap_hours: 4, backup_hours_left: 4, repair_time_hrs: 6, repair_cost: 95, capacity: '1,200 Beds / 80 ICU', downstream_benefit: 'Level 1 Trauma & Surgical Hub' },
  { id: 'med-2', name: '[DEMO] Trauma & Dialysis Center', sector: 'MED', lat: 16.550, lng: 81.540, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 3, backup_hours_left: 3, repair_time_hrs: 4, repair_cost: 45, capacity: '350 Beds / 40 Dialysis', downstream_benefit: 'Emergency Dialysis Units' },
  { id: 'med-3', name: '[DEMO] District Community Clinic', sector: 'MED', lat: 16.485, lng: 81.520, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 3, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 3, repair_cost: 25, capacity: '150 Beds Clinic', downstream_benefit: 'First-aid Triage & Quarantine' },
  { id: 'med-4', name: '[DEMO] Medical Cold Storage Facility', sector: 'MED', lat: 16.525, lng: 81.500, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 5, backup_hours_left: 5, repair_time_hrs: 3, repair_cost: 40, capacity: '10,000 Vaccine/Blood Units', downstream_benefit: 'Vaccine & Anti-Venom Bank' },

  // Telecom Sector
  { id: 'tel-1', name: '[DEMO] Central Optical Fiber Exchange', sector: 'TEL', lat: 16.520, lng: 81.525, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 4, backup_hours_left: 4, repair_time_hrs: 4, repair_cost: 50, capacity: '100 Gbps Backbone', downstream_benefit: 'Backhaul for Dispatch & Civic Banking' },
  { id: 'tel-2', name: '[DEMO] North Cellular Tower Alpha', sector: 'TEL', lat: 16.565, lng: 81.535, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 3, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 2, repair_cost: 20, capacity: '5G/4G Cell Mast', downstream_benefit: 'Civilian Emergency Alerting' },
  { id: 'tel-3', name: '[DEMO] South Cellular Tower Beta', sector: 'TEL', lat: 16.470, lng: 81.530, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 3, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 2, repair_cost: 20, capacity: '5G/4G Cell Mast', downstream_benefit: 'South Sector Mobile Comms' },
  { id: 'tel-4', name: '[DEMO] Emergency Dispatch Radio Trunk', sector: 'TEL', lat: 16.538, lng: 81.532, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 5, backup_cap_hours: 6, backup_hours_left: 6, repair_time_hrs: 5, repair_cost: 55, capacity: 'TETRA Radio System', downstream_benefit: 'Ambulance, Police & Fire 911 Dispatch' },

  // Transport Sector
  { id: 'trn-1', name: '[DEMO] Emergency Transit Depot', sector: 'TRN', lat: 16.500, lng: 81.515, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 3, repair_cost: 35, capacity: '60 Ambulances & Buses', downstream_benefit: 'Evacuation Fleet Command' },
  { id: 'trn-2', name: '[DEMO] Metro Traffic Signal Control Hub', sector: 'TRN', lat: 16.540, lng: 81.510, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 3, backup_cap_hours: 3, backup_hours_left: 3, repair_time_hrs: 3, repair_cost: 30, capacity: '120 Controlled Junctions', downstream_benefit: 'Green Corridor Emergency Routing' },
  { id: 'trn-3', name: '[DEMO] North River Arterial Bridge', sector: 'TRN', lat: 16.575, lng: 81.505, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 8, repair_cost: 90, capacity: '4-Lane Evacuation Span', downstream_benefit: 'Main North Evacuation & Repair Route' },
  { id: 'trn-4', name: '[DEMO] Logistics Relief Yard', sector: 'TRN', lat: 16.490, lng: 81.540, region: 'bhimavaram', status: 'operational', operational_capacity: 100.0, criticality: 3, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 4, repair_cost: 40, capacity: 'Heavy Truck Staging', downstream_benefit: 'Food & Relief Supply Distribution' },

  // --- PALAKOLLU REGIONAL DEMONSTRATION DATASET (10 Demonstration Assets) ---
  { id: 'pwr-pk-1', name: '[DEMO] Palakollu 132kV Primary Substation', sector: 'PWR', lat: 16.5320, lng: 81.7240, region: 'palakollu', status: 'operational', operational_capacity: 100.0, criticality: 5, backup_cap_hours: 4, backup_hours_left: 4, repair_time_hrs: 8, repair_cost: 100, capacity: '132 kV Primary Hub', downstream_benefit: 'Powers Palakollu Municipality & Hospital' },
  { id: 'pwr-pk-2', name: '[DEMO] Palakollu East Feeder Substation', sector: 'PWR', lat: 16.5180, lng: 81.7380, region: 'palakollu', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 5, repair_cost: 60, capacity: '33 kV Rural Grid', downstream_benefit: 'Feeds East Water Works & Telecom' },
  { id: 'wtr-pk-1', name: '[DEMO] Palakollu Water Treatment Plant', sector: 'WTR', lat: 16.5260, lng: 81.7210, region: 'palakollu', status: 'operational', operational_capacity: 100.0, criticality: 5, backup_cap_hours: 3, backup_hours_left: 3, repair_time_hrs: 6, repair_cost: 50, capacity: '40 MLD Filter Plant', downstream_benefit: 'Potable Water for Palakollu Area' },
  { id: 'wtr-pk-2', name: '[DEMO] Palakollu Elevated Storage Reservoir', sector: 'WTR', lat: 16.5350, lng: 81.7350, region: 'palakollu', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 6, backup_hours_left: 6, repair_time_hrs: 3, repair_cost: 30, capacity: '25 ML Gravity Tank', downstream_benefit: 'Hospital Emergency Water Pressure' },
  { id: 'med-pk-1', name: '[DEMO] Palakollu Area Government Hospital', sector: 'MED', lat: 16.5280, lng: 81.7310, region: 'palakollu', status: 'operational', operational_capacity: 100.0, criticality: 5, backup_cap_hours: 6, backup_hours_left: 6, repair_time_hrs: 5, repair_cost: 90, capacity: '400 Beds / 25 ICU', downstream_benefit: 'Primary Regional Trauma & Medical Hub' },
  { id: 'med-pk-2', name: '[DEMO] Palakollu Community Health Center', sector: 'MED', lat: 16.5210, lng: 81.7250, region: 'palakollu', status: 'operational', operational_capacity: 100.0, criticality: 3, backup_cap_hours: 3, backup_hours_left: 3, repair_time_hrs: 3, repair_cost: 25, capacity: '100 Beds Clinic', downstream_benefit: 'Local Outpatient & Triage' },
  { id: 'tel-pk-1', name: '[DEMO] Palakollu Central Telecom Exchange', sector: 'TEL', lat: 16.5290, lng: 81.7280, region: 'palakollu', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 4, backup_hours_left: 4, repair_time_hrs: 3, repair_cost: 40, capacity: 'Fiber Backbone Node', downstream_benefit: 'Civic Comms & Emergency Dispatch' },
  { id: 'tel-pk-2', name: '[DEMO] Palakollu Emergency Cellular Mast', sector: 'TEL', lat: 16.5370, lng: 81.7410, region: 'palakollu', status: 'operational', operational_capacity: 100.0, criticality: 3, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 2, repair_cost: 20, capacity: '5G/4G Cell Mast', downstream_benefit: 'Public Cellular Alerting' },
  { id: 'trn-pk-1', name: '[DEMO] Palakollu RTC Transit Terminal', sector: 'TRN', lat: 16.5240, lng: 81.7270, region: 'palakollu', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 4, repair_cost: 40, capacity: '45 Rescue Buses & Ambulances', downstream_benefit: 'Evacuation Transit Hub' },
  { id: 'trn-pk-2', name: '[DEMO] Palakollu Canal Arterial Bridge', sector: 'TRN', lat: 16.5310, lng: 81.7190, region: 'palakollu', status: 'operational', operational_capacity: 100.0, criticality: 4, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 7, repair_cost: 75, capacity: '2-Lane Arterial Link', downstream_benefit: 'Primary West-East Evacuation Corridor' }
];

// ============================================================================
// DIRECTED DEPENDENCY EDGES
// ============================================================================
const INITIAL_EDGES = [
  // Bhimavaram Edges
  { from_asset_id: 'pwr-3', to_asset_id: 'pwr-1', dependency_type: 'HVDC Grid Intertie', weight: 1.0, from: 'pwr-3', to: 'pwr-1', type: 'HVDC Grid Intertie' },
  { from_asset_id: 'pwr-3', to_asset_id: 'pwr-2', dependency_type: 'HVDC Grid Intertie', weight: 1.0, from: 'pwr-3', to: 'pwr-2', type: 'HVDC Grid Intertie' },
  { from_asset_id: 'pwr-3', to_asset_id: 'pwr-5', dependency_type: '66kV Line', weight: 0.8, from: 'pwr-3', to: 'pwr-5', type: '66kV Line' },
  { from_asset_id: 'pwr-1', to_asset_id: 'wtr-1', dependency_type: 'High Voltage Feed', weight: 1.0, from: 'pwr-1', to: 'wtr-1', type: 'High Voltage Feed' },
  { from_asset_id: 'pwr-1', to_asset_id: 'wtr-2', dependency_type: 'Pump Power', weight: 0.9, from: 'pwr-1', to: 'wtr-2', type: 'Pump Power' },
  { from_asset_id: 'pwr-1', to_asset_id: 'tel-2', dependency_type: 'Mast Power', weight: 0.8, from: 'pwr-1', to: 'tel-2', type: 'Mast Power' },
  { from_asset_id: 'pwr-1', to_asset_id: 'trn-2', dependency_type: 'Signals Power', weight: 0.8, from: 'pwr-1', to: 'trn-2', type: 'Signals Power' },
  { from_asset_id: 'pwr-2', to_asset_id: 'med-1', dependency_type: 'Primary Feeder', weight: 1.0, from: 'pwr-2', to: 'med-1', type: 'Primary Feeder' },
  { from_asset_id: 'pwr-2', to_asset_id: 'wtr-3', dependency_type: 'Pump Power', weight: 0.9, from: 'pwr-2', to: 'wtr-3', type: 'Pump Power' },
  { from_asset_id: 'pwr-2', to_asset_id: 'tel-1', dependency_type: 'Exchange Feed', weight: 1.0, from: 'pwr-2', to: 'tel-1', type: 'Exchange Feed' },
  { from_asset_id: 'pwr-2', to_asset_id: 'tel-3', dependency_type: 'Mast Power', weight: 0.8, from: 'pwr-2', to: 'tel-3', type: 'Mast Power' },
  { from_asset_id: 'pwr-4', to_asset_id: 'med-1', dependency_type: 'Microgrid Auxiliary Backup', weight: 0.7, from: 'pwr-4', to: 'med-1', type: 'Microgrid Auxiliary Backup' },
  { from_asset_id: 'pwr-4', to_asset_id: 'med-4', dependency_type: 'Cold Storage Dedicated Feed', weight: 0.9, from: 'pwr-4', to: 'med-4', type: 'Cold Storage Dedicated Feed' },
  { from_asset_id: 'wtr-5', to_asset_id: 'wtr-1', dependency_type: 'Raw Water Intake', weight: 1.0, from: 'wtr-5', to: 'wtr-1', type: 'Raw Water Intake' },
  { from_asset_id: 'wtr-1', to_asset_id: 'wtr-2', dependency_type: 'Main Treated Conduit', weight: 1.0, from: 'wtr-1', to: 'wtr-2', type: 'Main Treated Conduit' },
  { from_asset_id: 'wtr-2', to_asset_id: 'wtr-4', dependency_type: 'Distribution Pipeline', weight: 1.0, from: 'wtr-2', to: 'wtr-4', type: 'Distribution Pipeline' },
  { from_asset_id: 'wtr-4', to_asset_id: 'med-1', dependency_type: 'Hospital Clean Water Supply', weight: 1.0, from: 'wtr-4', to: 'med-1', type: 'Hospital Clean Water Supply' },
  { from_asset_id: 'wtr-4', to_asset_id: 'med-2', dependency_type: 'Dialysis Water Supply', weight: 1.0, from: 'wtr-4', to: 'med-2', type: 'Dialysis Water Supply' },
  { from_asset_id: 'wtr-3', to_asset_id: 'trn-1', dependency_type: 'Depot Fire Suppression Supply', weight: 0.6, from: 'wtr-3', to: 'trn-1', type: 'Depot Fire Suppression Supply' },
  { from_asset_id: 'tel-1', to_asset_id: 'tel-4', dependency_type: 'Dispatch Backbone Link', weight: 1.0, from: 'tel-1', to: 'tel-4', type: 'Dispatch Backbone Link' },
  { from_asset_id: 'tel-1', to_asset_id: 'tel-2', dependency_type: 'Fiber Trunk', weight: 0.9, from: 'tel-1', to: 'tel-2', type: 'Fiber Trunk' },
  { from_asset_id: 'tel-4', to_asset_id: 'med-1', dependency_type: '911 Emergency Telemetry', weight: 0.9, from: 'tel-4', to: 'med-1', type: '911 Emergency Telemetry' },
  { from_asset_id: 'tel-4', to_asset_id: 'trn-1', dependency_type: 'CAD Fleet Telemetry', weight: 0.8, from: 'tel-4', to: 'trn-1', type: 'CAD Fleet Telemetry' },
  { from_asset_id: 'tel-2', to_asset_id: 'med-2', dependency_type: 'Clinic Comms Link', weight: 0.7, from: 'tel-2', to: 'med-2', type: 'Clinic Comms Link' },
  { from_asset_id: 'trn-2', to_asset_id: 'trn-3', dependency_type: 'Corridor Signal Control', weight: 0.8, from: 'trn-2', to: 'trn-3', type: 'Corridor Signal Control' },
  { from_asset_id: 'trn-1', to_asset_id: 'med-1', dependency_type: 'Ambulance Response Route', weight: 0.9, from: 'trn-1', to: 'med-1', type: 'Ambulance Response Route' },
  { from_asset_id: 'trn-3', to_asset_id: 'pwr-1', dependency_type: 'Emergency Repair Crew Access', weight: 0.9, from: 'trn-3', to: 'pwr-1', type: 'Emergency Repair Crew Access' },

  // Palakollu Edges
  { from_asset_id: 'pwr-pk-1', to_asset_id: 'wtr-pk-1', dependency_type: 'Primary Pump Power', weight: 1.0, from: 'pwr-pk-1', to: 'wtr-pk-1', type: 'Primary Pump Power' },
  { from_asset_id: 'pwr-pk-1', to_asset_id: 'med-pk-1', dependency_type: 'Hospital Main Feeder', weight: 1.0, from: 'pwr-pk-1', to: 'med-pk-1', type: 'Hospital Main Feeder' },
  { from_asset_id: 'pwr-pk-1', to_asset_id: 'tel-pk-1', dependency_type: 'Exchange Feed', weight: 1.0, from: 'pwr-pk-1', to: 'tel-pk-1', type: 'Exchange Feed' },
  { from_asset_id: 'pwr-pk-2', to_asset_id: 'wtr-pk-2', dependency_type: 'Reservoir Pump Power', weight: 0.9, from: 'pwr-pk-2', to: 'wtr-pk-2', type: 'Reservoir Pump Power' },
  { from_asset_id: 'pwr-pk-2', to_asset_id: 'tel-pk-2', dependency_type: 'Cell Mast Power', weight: 0.8, from: 'pwr-pk-2', to: 'tel-pk-2', type: 'Cell Mast Power' },
  { from_asset_id: 'wtr-pk-1', to_asset_id: 'wtr-pk-2', dependency_type: 'Treated Water Line', weight: 1.0, from: 'wtr-pk-1', to: 'wtr-pk-2', type: 'Treated Water Line' },
  { from_asset_id: 'wtr-pk-2', to_asset_id: 'med-pk-1', dependency_type: 'Hospital Potable Supply', weight: 1.0, from: 'wtr-pk-2', to: 'med-pk-1', type: 'Hospital Potable Supply' },
  { from_asset_id: 'tel-pk-1', to_asset_id: 'med-pk-1', dependency_type: 'Emergency Telemetry', weight: 0.9, from: 'tel-pk-1', to: 'med-pk-1', type: 'Emergency Telemetry' },
  { from_asset_id: 'tel-pk-1', to_asset_id: 'trn-pk-1', dependency_type: 'Fleet CAD Comms', weight: 0.8, from: 'tel-pk-1', to: 'trn-pk-1', type: 'Fleet CAD Comms' },
  { from_asset_id: 'trn-pk-2', to_asset_id: 'med-pk-1', dependency_type: 'Primary Bridge Access', weight: 0.9, from: 'trn-pk-2', to: 'med-pk-1', type: 'Primary Bridge Access' }
];

const SECTOR_META = {
  PWR: { name: 'Power Grid', color: '#f59e0b', badgeClass: 'badge-pwr', icon: 'zap' },
  WTR: { name: 'Water & Sanitation', color: '#06b6d4', badgeClass: 'badge-wtr', icon: 'droplet' },
  MED: { name: 'Healthcare & Trauma', color: '#f43f5e', badgeClass: 'badge-med', icon: 'activity' },
  TEL: { name: 'Telecom & Comms', color: '#a855f7', badgeClass: 'badge-tel', icon: 'radio' },
  TRN: { name: 'Transport & Evac', color: '#10b981', badgeClass: 'badge-trn', icon: 'truck' }
};

// ============================================================================
// INITIALIZATION ON DOM READY
// ============================================================================
document.addEventListener('DOMContentLoaded', () => {
  cloneInitialState();
  initNavigation();
  initLeafletMap();
  initDependencyGraph();
  initScenarioHandlers();
  initInspectorDrawer();
  initAnalyticsCharts();
  
  // Synchronously calculate and display simulation state on initial load
  fetchSimulationState();

  if (window.lucide) lucide.createIcons();
  setTimeout(updateResourcePlanner, 400);

  // Bind live feedback for manual incident coordinates input
  ['incLat', 'incLng'].forEach(id => {
    const el = document.getElementById(id);
    if (el) {
      el.addEventListener('input', () => {
        const lat = parseFloat(document.getElementById('incLat')?.value);
        const lng = parseFloat(document.getElementById('incLng')?.value);
        if (!isNaN(lat) && !isNaN(lng)) {
          updateIncidentLocationBadge(lat, lng);
          if (state.tempPickerMarker && state.leafletMap) {
            state.tempPickerMarker.setLatLng([lat, lng]);
          }
        }
      });
    }
  });

  // Dismiss intro splash smoothly
  const splash = document.getElementById('introSplash');
  if (splash) {
    setTimeout(() => {
      splash.style.opacity = '0';
      setTimeout(() => splash.remove(), 600);
    }, 400);
  }
});

function cloneInitialState() {
  state.assets = JSON.parse(JSON.stringify(INITIAL_ASSETS));
  state.edges = JSON.parse(JSON.stringify(INITIAL_EDGES));
  if (state.customIncidents && state.customIncidents.length > 0) {
    state.customIncidents.forEach(inc => {
      if (!state.assets.some(a => a.id === inc.id)) {
        state.assets.push(JSON.parse(JSON.stringify(inc)));
      }
    });
  }
}

window.activeSectorLayers = { 'PWR': true, 'WTR': true, 'MED': true, 'TEL': true, 'TRN': true };

window.toggleSectorLayer = function(sector) {
  activeSectorLayers[sector] = !activeSectorLayers[sector];
  renderMapMarkers();
  showToast(`GIS Layer: ${sector} infrastructure markers ${activeSectorLayers[sector] ? 'enabled' : 'disabled'}.`, 'info');
};

// ============================================================================
// TOAST NOTIFICATION SYSTEM
// ============================================================================
function showToast(message, type = 'info', duration = 3500) {
  const container = document.getElementById('toastContainer');
  if (!container) return;

  const toast = document.createElement('div');
  const typeStyles = {
    info: 'bg-slate-900 border-cyan-500/50 text-cyan-300',
    success: 'bg-slate-900 border-emerald-500/50 text-emerald-300',
    warning: 'bg-slate-900 border-amber-500/50 text-amber-300',
    danger: 'bg-slate-900 border-rose-500/50 text-rose-300'
  };
  const icons = { info: 'ℹ️', success: '✅', warning: '⚠️', danger: '🚨' };

  toast.className = `flex items-center gap-3 p-3.5 rounded-xl shadow-2xl text-xs font-semibold pointer-events-auto transition-all transform scale-100 border ${typeStyles[type] || typeStyles.info}`;
  toast.innerHTML = `<span class="text-base">${icons[type] || '🔔'}</span><span class="flex-1">${message}</span>`;
  container.appendChild(toast);

  // Update Notification History dropdown
  const notifList = document.getElementById('notificationList');
  const notifBadge = document.getElementById('notificationBadge');
  if (notifList) {
    if (notifList.querySelector('.italic')) notifList.innerHTML = '';
    const item = document.createElement('div');
    item.className = 'p-1.5 rounded bg-slate-950/60 border border-slate-800 flex items-center justify-between text-[11px]';
    item.innerHTML = `<span class="truncate">${icons[type] || '•'} ${message}</span><span class="text-[9px] text-slate-500 font-mono">${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>`;
    notifList.prepend(item);
    if (notifList.children.length > 20) notifList.removeChild(notifList.lastChild);
  }
  if (notifBadge) notifBadge.classList.remove('hidden');

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(10px)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

// ============================================================================
// NAVIGATION & VIEW SWITCHING
// ============================================================================
function initNavigation() {
  document.querySelectorAll('.nav-tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const targetTab = btn.getAttribute('data-tab');
      switchTab(targetTab);
    });
  });
}

window.switchTab = function(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll('.nav-tab-btn').forEach(b => {
    const isTarget = b.getAttribute('data-tab') === tabName;
    b.className = isTarget
      ? 'nav-tab-btn w-full flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-xs font-semibold glass-nav-active text-cyan-400 transition text-left'
      : 'nav-tab-btn w-full flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-xs font-semibold text-slate-400 hover:text-slate-200 hover:bg-slate-900/60 transition text-left';
  });

  document.querySelectorAll('.tab-view').forEach(view => {
    view.classList.add('hidden');
    view.classList.remove('flex');
  });

  const activeView = document.getElementById(`view-${tabName}`);
  if (activeView) {
    if (['map', 'graph', 'workflow'].includes(tabName)) {
      activeView.classList.remove('hidden');
      activeView.classList.add('flex');
    } else {
      activeView.classList.remove('hidden');
    }
  }

  if (tabName === 'map' && state.leafletMap) {
    setTimeout(() => {
      state.leafletMap.invalidateSize();
      fitMapToAssets();
    }, 150);
  } else if (tabName === 'graph') {
    renderGraph();
  } else if (tabName === 'assets') {
    renderAssetInventoryTable();
  } else if (tabName === 'analytics') {
    updateAnalyticsCharts();
  } else if (tabName === 'resource-planner') {
    updateResourcePlanner();
  }

  closeSidebar();
};

// ============================================================================
// GIS INFRASTRUCTURE MAP (LEAFLET / ESRI CANVAS)
// ============================================================================
function initLeafletMap() {
  const container = document.getElementById('leafletMapContainer');
  if (!container || state.leafletMap) return;

  state.leafletMap = L.map('leafletMapContainer', {
    zoomControl: false,
    attributionControl: false,
    maxZoom: 19,
    minZoom: 9
  }).setView([16.535, 81.515], 13);

  L.control.zoom({ position: 'bottomright' }).addTo(state.leafletMap);

  setBasemapStyle('dark');
  initTownLabels();
  renderMapMarkers();
  setTimeout(fitMapToAssets, 250);

  window.addEventListener('resize', () => {
    if (state.activeTab === 'map' && state.leafletMap) {
      state.leafletMap.invalidateSize();
    }
  });
}

function initTownLabels() {
  if (!state.leafletMap) return;
  const towns = [
    { name: 'Bhimavaram Municipal Area (HQ)', lat: 16.543, lng: 81.524, isHq: true },
    { name: 'Palakollu Coastal Urban Zone', lat: 16.527, lng: 81.730, isHq: false },
    { name: 'Undi Agricultural Basin', lat: 16.587, lng: 81.458, isHq: false },
    { name: 'Narasapuram Estuary Corridor', lat: 16.435, lng: 81.701, isHq: false }
  ];

  state.townLabelGroup = L.layerGroup();
  towns.forEach(t => {
    const icon = L.divIcon({
      className: 'town-label-badge',
      html: `<div style="background: rgba(15,23,42,0.88); border: 1px solid rgba(6,182,212,0.5); border-radius: 6px; padding: 2.5px 8px; font-family: monospace; font-size: 10px; font-weight: bold; color: #38bdf8; white-space: nowrap; box-shadow: 0 2px 10px rgba(0,0,0,0.7); pointer-events: none;">
               ${t.isHq ? '🏛️ ' : '📍 '}${t.name}
             </div>`,
      iconSize: [160, 22],
      iconAnchor: [80, 11]
    });
    L.marker([t.lat, t.lng], { icon: icon, interactive: false }).addTo(state.townLabelGroup);
  });
  state.townLabelGroup.addTo(state.leafletMap);
}

window.setBasemapStyle = function(styleType) {
  if (!state.leafletMap) return;
  if (state.baseTileGroup) {
    state.leafletMap.removeLayer(state.baseTileGroup);
    state.baseTileGroup = null;
  }

  // Update button active states in UI
  ['dark', 'streets', 'satellite', 'topo'].forEach(t => {
    const btn = document.getElementById(`btnBase${t.charAt(0).toUpperCase() + t.slice(1)}`);
    if (btn) {
      if (t === styleType) {
        btn.className = 'px-2 py-0.5 rounded bg-cyan-950 text-cyan-400 border border-cyan-800 hover:bg-cyan-900 transition font-bold shadow-sm';
      } else {
        btn.className = 'px-2 py-0.5 rounded bg-slate-900 text-slate-300 border border-slate-700 hover:bg-slate-800 transition';
      }
    }
  });

  if (styleType === 'dark') {
    // High-contrast tactical dark basemap WITH full town, road, and street name labels!
    const darkBase = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19,
      attribution: 'Esri, HERE, Garmin, OpenStreetMap'
    });
    const darkRef = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19,
      pane: 'tilePane'
    });
    state.baseTileGroup = L.layerGroup([darkBase, darkRef]).addTo(state.leafletMap);
  } else if (styleType === 'streets') {
    // OpenStreetMap Standard: Complete local street names, colonies, bridges, canals, and highways
    state.baseTileGroup = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors'
    }).addTo(state.leafletMap);
  } else if (styleType === 'satellite') {
    // Satellite imagery with full roads, town boundaries, and place labels
    const satBase = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19,
      attribution: 'Esri, Maxar, Earthstar Geographics'
    });
    const satPlaces = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19
    });
    const satRoads = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19
    });
    state.baseTileGroup = L.layerGroup([satBase, satPlaces, satRoads]).addTo(state.leafletMap);
  } else {
    // Topographic with terrain contours, waterways, and settlement names
    state.baseTileGroup = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19,
      attribution: 'Esri, USGS, FAO'
    }).addTo(state.leafletMap);
  }
};

function renderMapMarkers() {
  if (!state.leafletMap) return;

  // Clear existing markers
  Object.values(state.mapMarkers).forEach(m => state.leafletMap.removeLayer(m));
  state.mapMarkers = {};

  let plottedCount = 0;

  state.assets.forEach(asset => {
    const isIncident = asset.id.startsWith('inc-');

    // 1. Sector filter check
    if (!isIncident && !activeSectorLayers[asset.sector]) return;

    // 2. Coordinate validity check
    if (typeof asset.lat !== 'number' || typeof asset.lng !== 'number') return;

    // 3. Regional filtering
    let inRegion = false;
    if (state.searchCenter) {
      const dist = Math.sqrt(Math.pow(asset.lat - state.searchCenter[0], 2) + Math.pow(asset.lng - state.searchCenter[1], 2));
      if (dist <= 0.05 || isIncident) inRegion = true;
    } else {
      if (state.activeRegion === 'palakollu' && asset.region === 'palakollu') inRegion = true;
      else if (state.activeRegion === 'bhimavaram' && (asset.region === 'bhimavaram' || !asset.region)) inRegion = true;
      else if (state.activeRegion === 'empty' && asset.region === 'empty') inRegion = true;
    }

    if (!inRegion) return;

    // Marker styling based on status and sector
    const sectorMeta = SECTOR_META[asset.sector] || { color: '#06b6d4' };
    let markerHtml = '';

    if (isIncident) {
      markerHtml = `<div style="background-color: #ef4444; width: 22px; height: 22px; border: 2px solid #fff; box-shadow: 0 0 15px #ef4444; display: flex; align-items: center; justify-content: center; transform: rotate(45deg);"><span style="transform: rotate(-45deg); font-size: 11px; font-weight: bold; color: white;">!</span></div>`;
    } else if (asset.status === 'disrupted') {
      markerHtml = `<div style="background-color: #ef4444; width: 16px; height: 16px; border-radius: 50%; border: 2.5px solid #fff; box-shadow: 0 0 14px #ef4444, 0 0 4px #991b1b; animation: pulse 1.5s infinite;"></div>`;
    } else if (asset.status === 'at_risk' || asset.status === 'degraded') {
      markerHtml = `<div style="background-color: #f59e0b; width: 15px; height: 15px; border-radius: 50%; border: 2px dashed #fff; box-shadow: 0 0 12px #f59e0b;"></div>`;
    } else {
      markerHtml = `<div style="background-color: ${sectorMeta.color}; width: 14px; height: 14px; border-radius: 50%; border: 2px solid #fff; box-shadow: 0 0 10px ${sectorMeta.color};"></div>`;
    }

    const customIcon = L.divIcon({
      className: 'custom-infra-div-icon',
      html: markerHtml,
      iconSize: isIncident ? [22, 22] : [16, 16],
      iconAnchor: isIncident ? [11, 11] : [8, 8]
    });

    const marker = L.marker([asset.lat, asset.lng], { icon: customIcon }).addTo(state.leafletMap);
    plottedCount++;

    const statusBadgeClass = asset.status === 'operational' ? 'text-emerald-400' : (asset.status === 'disrupted' ? 'text-rose-400 font-bold' : 'text-amber-400 font-bold');
    const popupContent = `
      <div class="text-xs space-y-1.5 p-1 font-sans">
        <div class="font-bold border-b border-slate-700 pb-1 flex items-center justify-between">
          <span class="text-white">${asset.name}</span>
          <span class="font-mono text-[10px] text-cyan-400">${asset.id}</span>
        </div>
        <div class="flex justify-between text-slate-300">
          <span>Sector:</span> <strong class="text-white">${sectorMeta.name || asset.sector}</strong>
        </div>
        <div class="flex justify-between text-slate-300">
          <span>Status:</span> <span class="${statusBadgeClass} uppercase text-[10px]">${asset.status.replace('_', ' ')} (${asset.operational_capacity || 100}%)</span>
        </div>
        <div class="flex justify-between text-slate-300">
          <span>Criticality:</span> <span class="text-amber-400">${'★'.repeat(asset.criticality)}</span>
        </div>
        <div class="flex justify-between text-slate-300">
          <span>Emergency Backup:</span> <span class="font-mono">${asset.backup_hours_left || 0}h / ${asset.backup_cap_hours || 0}h left</span>
        </div>
        ${asset.failure_reason ? `<div class="p-1.5 rounded bg-rose-950/60 border border-rose-800/60 text-rose-300 text-[11px]"><strong>Cause:</strong> ${asset.failure_reason}</div>` : ''}
        <div class="pt-1.5">
          <button onclick="selectAndInspectAsset('${asset.id}')" class="w-full py-1.5 px-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-slate-950 font-bold text-xs transition shadow">
            Inspect in Live Telemetry &rarr;
          </button>
        </div>
      </div>
    `;

    marker.bindPopup(popupContent, { maxWidth: 280 });
    marker.on('click', () => selectAndInspectAsset(asset.id));
    state.mapMarkers[asset.id] = marker;
  });

  // Diagnostic overlay visibility management
  const diag = document.getElementById('diagnosticOverlay');
  if (plottedCount === 0) {
    if (diag) {
      diag.classList.remove('hidden');
      diag.classList.add('flex');
    }
  } else {
    if (diag) {
      diag.classList.remove('flex');
      diag.classList.add('hidden');
    }
  }
}

function fitMapToAssets() {
  if (!state.leafletMap) return;
  const markers = Object.values(state.mapMarkers);
  if (markers.length > 0) {
    const group = L.featureGroup(markers);
    state.leafletMap.fitBounds(group.getBounds().pad(0.18), { animate: true, duration: 0.6 });
  } else {
    if (state.activeRegion === 'palakollu') {
      state.leafletMap.setView([16.528, 81.728], 14);
    } else if (state.activeRegion === 'bhimavaram') {
      state.leafletMap.setView([16.535, 81.515], 13);
    } else {
      state.leafletMap.setView([16.42, 80.60], 12);
    }
  }
}

window.selectRegion = function(regionId) {
  if (!state.leafletMap) return;
  state.activeRegion = regionId;
  state.selectedAssetId = null;

  const selector = document.getElementById('regionSelector');
  if (selector) selector.value = regionId;

  if (regionId !== 'custom') {
    state.searchCenter = null;
    const optCustom = document.getElementById('optCustomRegion');
    if (optCustom) optCustom.classList.add('hidden');
  }

  // Clear inspector drawer
  const ai = document.getElementById('assetInspector');
  if (ai) ai.innerHTML = '<div class="p-4 text-xs text-slate-400">Select an asset from the map or list to inspect telemetry.</div>';

  if (regionId === 'palakollu') {
    state.leafletMap.setView([16.528, 81.728], 14);
  } else if (regionId === 'bhimavaram') {
    state.leafletMap.setView([16.535, 81.515], 13);
  } else if (regionId === 'empty') {
    state.leafletMap.setView([16.42, 80.60], 13);
  }

  // Recalculate simulation state for the newly selected region
  fetchSimulationState();

  const markerCount = Object.keys(state.mapMarkers).length;
  if (markerCount === 0) {
    showToast('No demonstration assets in selected bounding area.', 'warning');
  } else {
    showToast(`Region selected: ${regionId.toUpperCase()} (${markerCount} assets in scope).`, 'success');
  }
};

// ============================================================================
// SIMULATION ENGINE (DUAL-MODE FASTAPI / CLIENT FALLBACK)
// ============================================================================
async function fetchSimulationState() {
  const descEl = document.getElementById('scenarioDescriptionBanner');

  if (API_BASE) {
    try {
      const res = await fetch(`${API_BASE}/simulation/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scenario_id: state.activeScenario,
          region: state.activeRegion,
          time_hour: state.simTime,
          manual_fault_ids: Array.from(state.manualFaultIds),
          repaired_ids: Array.from(state.repairedIds),
          cyclone_severity: state.cycloneSeverity,
          surge_radius_km: state.cycloneSurgeKm
        })
      });

      if (res.ok) {
        const data = await res.json();
        state.assets = data.assets;
        state.edges = data.edges;
        if (state.customIncidents && state.customIncidents.length > 0) {
          state.customIncidents.forEach(inc => {
            if (!state.assets.some(a => a.id === inc.id)) {
              state.assets.push(JSON.parse(JSON.stringify(inc)));
            }
          });
        }
        if (descEl) descEl.textContent = `Active Hazard: ${data.scenario_name}. Cascade status at T+${data.sim_time_hour}h.`;
        updateTopMetrics(data);
        renderMapMarkers();
        if (state.activeTab === 'graph') renderGraph();
        renderAssetInventoryTable();
        fetchOptimizationPlan();
        updateAnalyticsCharts();
        updateWorkflowView();
        if (state.selectedAssetId) selectAndInspectAsset(state.selectedAssetId);
        return;
      }
    } catch (e) {
      console.warn('Backend API unreachable; switching seamlessly to internal deterministic simulation engine.', e);
    }
  }

  // Autonomous In-Browser Client Fallback Engine
  runLocalSimulation();
}

function runLocalSimulation() {
  cloneInitialState();
  const descEl = document.getElementById('scenarioDescriptionBanner');
  const isPalakollu = state.activeRegion === 'palakollu';

  // 1. Apply scenario baseline shocks
  if (state.activeScenario === 'flood') {
    if (isPalakollu) {
      disruptAsset('pwr-pk-1', 'Direct Flood Inundation of Switchyard');
      disruptAsset('wtr-pk-1', 'Water Works Pumping Pit Flooding');
    } else {
      disruptAsset('pwr-1', 'Direct Flood Inundation of Switchyard');
      disruptAsset('wtr-1', 'Pumping Pit Water Ingress & Motor Damage');
      disruptAsset('wtr-5', 'River Sluice Debris Blockage & Silt Ingress');
    }
    if (descEl) descEl.textContent = 'Active Hazard: Severe 100-Year Riverine Flood (Godavari Basin). Substation flooded, knocking out main feed to Water Treatment & North Grid.';
  } else if (state.activeScenario === 'cyclone') {
    if (isPalakollu) {
      disruptAsset('pwr-pk-2', 'Gale Winds Transmission Line Severed');
      disruptAsset('tel-pk-2', 'Cellular Mast Sheared by High Winds');
      disruptAsset('trn-pk-2', 'Canal Bridge Debris Blockage');
    } else {
      if (state.cycloneSeverity === 'cat1') {
        disruptAsset('tel-3', 'Cell Tower South-Beta Mast Damage');
        disruptAsset('trn-2', 'Traffic Signals High Wind Trip');
      } else if (state.cycloneSeverity === 'cat3') {
        disruptAsset('pwr-2', 'Gale Winds High-Voltage Feeder Severed');
        disruptAsset('tel-1', 'Central Optical Fiber Backbone Severed');
      } else {
        // Cat 4 Severe Cyclone
        disruptAsset('pwr-2', '215 km/h Gale Winds: Substation Beta High-Voltage Tower Sheared');
        disruptAsset('tel-1', 'Central Optical Fiber Backbone Severed');
        disruptAsset('trn-3', 'North River Arterial Bridge Blocked by Fallen Debris & Coastal Surge');
      }
    }
    if (descEl) descEl.textContent = `Active Hazard: Severe Coastal Cyclone (${state.cycloneSeverity.toUpperCase()} • 215 km/h sustained winds). Transmission lines severed and coastal bridge blocked.`;
  } else if (state.activeScenario === 'grid_trip') {
    if (isPalakollu) {
      disruptAsset('pwr-pk-1', 'Baseload Feeder Trip');
    } else {
      disruptAsset('pwr-3', 'Thermal Power Plant 500MW Turbine Trip');
    }
    if (descEl) descEl.textContent = 'Active Hazard: Baseload Thermal Plant Trip. Sudden loss causes regional voltage collapse and load shedding.';
  } else {
    // Nominal Baseline
    if (descEl) descEl.textContent = 'System Status: All municipal critical infrastructure operating under nominal baseline parameters.';
  }

  // 2. Apply tabletop manual operator faults
  state.manualFaultIds.forEach(id => {
    disruptAsset(id, 'Manual Operator Fault Injection');
  });

  // 3. Re-apply repaired assets
  state.repairedIds.forEach(id => {
    const asset = state.assets.find(a => a.id === id);
    if (asset) {
      asset.status = 'operational';
      asset.operational_capacity = 100.0;
      asset.backup_hours_left = asset.backup_cap_hours;
      delete asset.failure_reason;
    }
  });

  // 4. Time-aware topological cascade propagation loop
  let changed = true;
  let iters = 0;
  while (changed && iters < 25) {
    changed = false;
    iters++;

    state.assets.forEach(asset => {
      if (state.repairedIds.has(asset.id) && !hasFailedPredecessors(asset.id)) return;
      if (asset.status === 'disrupted') return;

      const incoming = state.edges.filter(e => (e.to_asset_id || e.to) === asset.id);
      if (incoming.length === 0) return;

      const broken = incoming.filter(e => {
        const fromId = e.from_asset_id || e.from;
        const p = state.assets.find(a => a.id === fromId);
        return p && p.status === 'disrupted';
      });

      const operationalSuppliers = incoming.filter(e => {
        const fromId = e.from_asset_id || e.from;
        const p = state.assets.find(a => a.id === fromId);
        return p && p.status === 'operational';
      });

      if (broken.length > 0) {
        // Check for auxiliary feeder redundancy (e.g. Apex Hospital med-1 with auxiliary microgrid pwr-4)
        if (operationalSuppliers.length > 0) {
          if (asset.status !== 'degraded') {
            asset.status = 'degraded';
            asset.operational_capacity = 65.0;
            asset.failure_reason = `Operating on secondary auxiliary feed; primary supplier offline`;
            changed = true;
          }
          return;
        }

        // All suppliers broken: check backup battery / generator fuel reserve
        const cap = asset.backup_cap_hours || 0;
        const left = Math.max(0, cap - state.simTime);
        asset.backup_hours_left = left;

        if (left > 0) {
          if (asset.status !== 'at_risk') {
            asset.status = 'at_risk';
            asset.operational_capacity = 50.0;
            asset.failure_reason = `Running on emergency backup reserve (${left}h left)`;
            changed = true;
          }
        } else {
          asset.status = 'disrupted';
          asset.operational_capacity = 0.0;
          const pNames = broken.map(e => state.assets.find(a => a.id === (e.from_asset_id || e.from))?.name).filter(Boolean);
          asset.failure_reason = `Cascading outage: lost upstream ${pNames.join(', ')} (emergency backup exhausted)`;
          changed = true;
        }
      }
    });
  }

  // 5. Synchronously refresh all user interface components
  updateTopMetrics();
  renderMapMarkers();
  if (state.activeTab === 'graph') renderGraph();
  renderAssetInventoryTable();
  runLocalOptimization();
  updateAnalyticsCharts();
  updateWorkflowView();
  if (state.selectedAssetId) selectAndInspectAsset(state.selectedAssetId);
}

function hasFailedPredecessors(assetId) {
  const incoming = state.edges.filter(e => (e.to_asset_id || e.to) === assetId);
  return incoming.some(e => {
    const parent = state.assets.find(a => a.id === (e.from_asset_id || e.from));
    return parent && parent.status === 'disrupted';
  });
}

function disruptAsset(assetId, reason) {
  const asset = state.assets.find(a => a.id === assetId);
  if (asset) {
    asset.status = 'disrupted';
    asset.operational_capacity = 0.0;
    asset.failure_reason = reason;
    asset.backup_hours_left = 0;
  }
}

// ============================================================================
// RECOVERY OPTIMIZATION & MULTI-RESOURCE MANAGEMENT
// ============================================================================
async function fetchOptimizationPlan() {
  const engineTag = document.getElementById('optimizerEngineTag');

  if (API_BASE) {
    try {
      const faultParam = Array.from(state.manualFaultIds).join(',');
      const repParam = Array.from(state.repairedIds).join(',');
      const r = state.resources;
      const res = await fetch(
        `${API_BASE}/optimizer/solve?scenario_id=${state.activeScenario}&region=${state.activeRegion}&strategy=${state.activeStrategy}&time_hour=${state.simTime}&teams=${r.teams}&techs=${r.techs}&vehicles=${r.vehicles}&heavy=${r.heavy}&pumps=${r.pumps}&generators=${r.generators}&fault_ids=${faultParam}&repaired_ids=${repParam}`,
        { method: 'POST' }
      );
      if (res.ok) {
        const data = await res.json();
        state.optimizationPlan = data;
        if (engineTag) engineTag.textContent = data.solver_engine;
        renderOptimizationTable(data.actions);
        renderStrategyComparisonTable(data.strategy_comparisons);
        updateWorkflowStage5(data.actions);
        return;
      }
    } catch (e) {
      console.warn('Optimizer API fallback to local solver.', e);
    }
  }

  runLocalOptimization();
}

function runLocalOptimization() {
  const engineTag = document.getElementById('optimizerEngineTag');
  if (engineTag) engineTag.textContent = 'DigiTwin Heuristic Objective Matrix (MIP Formula)';

  const activeRegionAssets = state.assets.filter(a => a.region === state.activeRegion);
  const candidates = activeRegionAssets.filter(a => a.status === 'disrupted' || a.status === 'at_risk' || a.status === 'degraded');

  const strat = state.activeStrategy || 'bottleneck_cascade';
  const avail = { ...state.resources };
  const allocated = { teams: 0, techs: 0, vehicles: 0, heavy: 0, pumps: 0, generators: 0 };

  const ranked = candidates.map(a => {
    const downstream = getDownstreamBeneficiaries(a.id);
    const downstreamCount = downstream.length;
    let downstreamCritSum = 0;
    downstream.forEach(dId => {
      const d = state.assets.find(item => item.id === dId);
      if (d) downstreamCritSum += d.criticality;
    });

    const crit = a.criticality || 3;
    const cost = a.repair_cost || 40;
    const hours = a.repair_time_hrs || 4;

    // Strategy-specific score
    let score = 0;
    if (strat === 'life_safety') {
      const secBonus = a.sector === 'MED' ? 40 : (a.sector === 'WTR' ? 25 : 0);
      score = (crit * crit * 15.0) + secBonus + (downstreamCount * 10.0);
    } else if (strat === 'rapid_feasibility') {
      score = (((crit * 20.0) + (downstreamCount * 15.0)) / Math.max(1, hours * cost)) * 1000.0;
    } else if (strat === 'balanced') {
      score = (crit * 20.0) + (downstreamCount * 18.0) + (downstreamCritSum * 4.0) - (hours * 1.5);
    } else {
      score = (crit * 15.0) + (downstreamCount * 20.0) + (downstreamCritSum * 6.0);
    }

    // Determine resource requirements
    let reqTeams = 1, reqTechs = 2, reqVehicles = 1, reqHeavy = 0, reqPumps = 0, reqGenerators = 0;
    if (a.sector === 'PWR') {
      reqTechs = crit >= 4 ? 3 : 2;
      reqHeavy = crit === 5 ? 1 : 0;
      reqGenerators = crit >= 4 ? 1 : 0;
    } else if (a.sector === 'WTR') {
      reqPumps = 1;
      reqHeavy = a.name.toLowerCase().includes('gate') ? 1 : 0;
    } else if (a.sector === 'MED') {
      reqTeams = crit === 5 ? 2 : 1;
      reqGenerators = 1;
    } else if (a.sector === 'TRN') {
      reqHeavy = a.name.toLowerCase().includes('bridge') ? 1 : 0;
      reqVehicles = 2;
    }

    const rationale = getAssetPriorityRationale(a, downstreamCount, strat);

    return {
      asset_id: a.id,
      asset_name: a.name,
      sector: a.sector,
      region: a.region,
      restoration_score: Math.round(score),
      downstream_beneficiaries_count: downstreamCount,
      repair_time_hrs: hours,
      repair_cost: cost,
      cost_efficiency_ratio: Math.round((score / Math.max(1, cost)) * 10) / 10,
      recommended_action: `Dispatch Restoration Unit to ${a.name}`,
      required_teams: reqTeams,
      required_techs: reqTechs,
      required_vehicles: reqVehicles,
      required_heavy: reqHeavy,
      required_pumps: reqPumps,
      required_generators: reqGenerators,
      priority_rationale: rationale
    };
  });

  // Sort candidate list by restoration score descending
  ranked.sort((a, b) => b.restoration_score - a.restoration_score);

  // Check feasibility under strict resource availability constraints
  ranked.forEach(item => {
    const canFit = (
      item.required_teams <= (avail.teams - allocated.teams) &&
      item.required_techs <= (avail.techs - allocated.techs) &&
      item.required_vehicles <= (avail.vehicles - allocated.vehicles) &&
      item.required_heavy <= (avail.heavy - allocated.heavy) &&
      item.required_pumps <= (avail.pumps - allocated.pumps) &&
      item.required_generators <= (avail.generators - allocated.generators)
    );

    if (canFit) {
      item.is_feasible = true;
      item.blocked_reason = null;
      allocated.teams += item.required_teams;
      allocated.techs += item.required_techs;
      allocated.vehicles += item.required_vehicles;
      allocated.heavy += item.required_heavy;
      allocated.pumps += item.required_pumps;
      allocated.generators += item.required_generators;
    } else {
      item.is_feasible = false;
      const missing = [];
      if (item.required_teams > (avail.teams - allocated.teams)) missing.push('Teams');
      if (item.required_techs > (avail.techs - allocated.techs)) missing.push('Techs');
      if (item.required_vehicles > (avail.vehicles - allocated.vehicles)) missing.push('Vehicles');
      if (item.required_heavy > (avail.heavy - allocated.heavy)) missing.push('Heavy Equipment');
      if (item.required_pumps > (avail.pumps - allocated.pumps)) missing.push('Pumps');
      if (item.required_generators > (avail.generators - allocated.generators)) missing.push('Generators');
      item.blocked_reason = `Missing: ${missing.join(', ')}`;
    }
  });

  // Re-sort: Feasible scheduled items first, then by priority score
  ranked.sort((a, b) => {
    if (a.is_feasible && !b.is_feasible) return -1;
    if (!a.is_feasible && b.is_feasible) return 1;
    return b.restoration_score - a.restoration_score;
  });

  ranked.forEach((item, idx) => item.priority_rank = idx + 1);

  state.optimizationPlan = { actions: ranked };
  renderOptimizationTable(ranked);
  renderStrategyComparisonTable();
  updateWorkflowStage5(ranked);
}

function getAssetPriorityRationale(item, downstreamCount, strat) {
  if (strat === 'life_safety') {
    if (item.sector === 'MED') return 'Highest life-safety priority: prevents ICU patient mortality and surgical disruption.';
    if (item.sector === 'WTR') return 'Essential potable water supply: prevents municipal contamination and feeds hospital dialysis.';
    return 'Critical infrastructure shielding public safety.';
  }
  if (strat === 'rapid_feasibility') {
    return `Rapid turnaround: restores critical service in ${item.repair_time_hrs || 4}h with minimal resource load.`;
  }
  if (downstreamCount > 0) {
    return `Critical systemic bottleneck: unblocks ${downstreamCount} downstream water and medical facilities.`;
  }
  return `Restores direct service availability for ${item.sector} sector.`;
}

function renderOptimizationTable(actions) {
  const tableBody = document.getElementById('recoveryQueueTableBody');
  if (!tableBody) return;

  if (!actions || actions.length === 0) {
    tableBody.innerHTML = `
      <tr>
        <td colspan="7" class="py-8 text-center text-slate-500 italic">
          ✅ All municipal critical systems in this region are nominal. No restoration actions currently queued.
        </td>
      </tr>
    `;
    return;
  }

  tableBody.innerHTML = actions.map((item, idx) => {
    const isTop = idx === 0;
    const sectorMeta = SECTOR_META[item.sector] || { color: '#06b6d4', name: item.sector };
    const feasibilityTag = item.is_feasible
      ? `<span class="px-2 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800 font-bold text-[10px]">SCHEDULED</span>`
      : `<span class="px-2 py-0.5 rounded bg-rose-950 text-rose-400 border border-rose-800 font-bold text-[10px]" title="${item.blocked_reason || 'Resource capacity reached'}">BLOCKED</span>`;

    return `
      <tr class="border-b border-slate-800/80 hover:bg-slate-800/40 transition ${isTop ? 'bg-cyan-950/20' : ''}">
        <td class="py-3 px-3 font-mono font-bold text-center">
          <span class="px-2 py-0.5 rounded ${isTop ? 'bg-cyan-500 text-slate-950 font-black' : 'bg-slate-800 text-slate-300'} text-xs">
            #${item.priority_rank || idx + 1}
          </span>
        </td>
        <td class="py-3 px-3">
          <div class="font-bold text-white text-xs flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full" style="background-color: ${sectorMeta.color}"></span>
            ${item.asset_name}
          </div>
          <div class="text-[10px] text-slate-400 font-mono">${item.asset_id} • ${sectorMeta.name}</div>
        </td>
        <td class="py-3 px-3 text-center">
          ${feasibilityTag}
        </td>
        <td class="py-3 px-3 font-mono font-bold text-cyan-400 text-center">
          ${item.restoration_score}
        </td>
        <td class="py-3 px-3 text-center text-xs text-amber-400 font-semibold">
          +${item.downstream_beneficiaries_count} nodes
        </td>
        <td class="py-3 px-3 text-[11px] text-slate-300 max-w-xs">
          ${item.priority_rationale}
          ${item.blocked_reason ? `<div class="text-[10px] text-rose-400 mt-0.5 font-mono">${item.blocked_reason}</div>` : ''}
        </td>
        <td class="py-3 px-3 text-right">
          <button onclick="simulateRepairAsset('${item.asset_id}')" class="px-3 py-1.5 rounded-lg text-xs font-bold ${isTop ? 'bg-emerald-500 hover:bg-emerald-400 text-slate-950' : 'bg-slate-800 hover:bg-slate-700 text-slate-200'} transition shadow">
            Simulate Repair
          </button>
        </td>
      </tr>
    `;
  }).join('');
}

function renderStrategyComparisonTable(comparisons = null) {
  const container = document.getElementById('strategyComparisonContainer');
  if (!container) return;

  const defaultComparisons = [
    { strategy_id: 'bottleneck_cascade', strategy_name: 'Cascading Bottleneck Multiplier (Max Systemic Benefit)', restored_assets_count: 6, projected_resilience_gain: '+38.5%', estimated_repair_hours: '14 hrs', estimated_cost_k: '$265k' },
    { strategy_id: 'life_safety', strategy_name: 'Life-Safety & Patient Vulnerability First (ICU / Dialysis / Water)', restored_assets_count: 5, projected_resilience_gain: '+34.0%', estimated_repair_hours: '12 hrs', estimated_cost_k: '$240k' },
    { strategy_id: 'rapid_feasibility', strategy_name: 'Rapid Feasibility (Cost & Time Velocity)', restored_assets_count: 8, projected_resilience_gain: '+29.5%', estimated_repair_hours: '9 hrs', estimated_cost_k: '$190k' },
    { strategy_id: 'balanced', strategy_name: 'Balanced Multi-Criteria Optimization', restored_assets_count: 6, projected_resilience_gain: '+36.0%', estimated_repair_hours: '13 hrs', estimated_cost_k: '$235k' }
  ];

  const data = comparisons || defaultComparisons;

  container.innerHTML = `
    <div class="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-3">
      <div class="flex items-center justify-between border-b border-slate-800 pb-2">
        <h4 class="text-xs font-bold uppercase text-white font-mono flex items-center gap-1.5">
          <i data-lucide="bar-chart-2" class="w-3.5 h-3.5 text-cyan-400"></i> Strategy Trade-Off Comparison Matrix
        </h4>
        <span class="text-[10px] text-slate-400 font-mono">Select Strategy to Apply</span>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        ${data.map(item => {
          const isActive = state.activeStrategy === item.strategy_id;
          return `
            <div onclick="switchStrategy('${item.strategy_id}')" class="p-3 rounded-lg border cursor-pointer transition ${isActive ? 'bg-cyan-950/40 border-cyan-500 shadow-md shadow-cyan-500/10' : 'bg-slate-900 border-slate-800 hover:border-slate-700'}">
              <div class="flex items-center justify-between mb-1.5">
                <span class="text-[11px] font-bold text-white">${item.strategy_name.split('(')[0]}</span>
                ${isActive ? '<span class="w-2 h-2 rounded-full bg-cyan-400 animate-pulse"></span>' : ''}
              </div>
              <div class="text-lg font-black text-emerald-400">${item.projected_resilience_gain}</div>
              <div class="text-[10px] text-slate-400 font-mono mt-1 flex justify-between">
                <span>Restores: <strong>${item.restored_assets_count} nodes</strong></span>
                <span>${item.estimated_repair_hours}</span>
              </div>
            </div>
          `;
        }).join('')}
      </div>
    </div>
  `;
  if (window.lucide) lucide.createIcons();
}

window.switchStrategy = function(stratId) {
  state.activeStrategy = stratId;
  showToast(`Recovery strategy switched to: ${stratId.replace('_', ' ').toUpperCase()}`, 'info');
  fetchOptimizationPlan();
};

function updateResourcePlanner() {
  const inputs = document.querySelectorAll('.rp-input');
  inputs.forEach(input => {
    const val = parseInt(input.value, 10);
    const cat = input.getAttribute('data-cat');
    if (!isNaN(val) && val >= 0 && state.resources[cat] !== undefined) {
      state.resources[cat] = val;
    }
  });

  const totalDisplay = document.getElementById('rp-total-count');
  if (totalDisplay) {
    const tot = Object.values(state.resources).reduce((sum, v) => sum + v, 0) - state.resources.max_shift_hours;
    totalDisplay.textContent = tot;
  }

  fetchOptimizationPlan();
}

// ============================================================================
// TOP COMMAND METRICS UPDATER
// ============================================================================
function updateTopMetrics(apiData = null) {
  const activeRegionAssets = state.assets.filter(a => a.region === state.activeRegion);
  let operational = activeRegionAssets.filter(a => a.status === 'operational').length;
  let atRisk = activeRegionAssets.filter(a => a.status === 'at_risk' || a.status === 'degraded').length;
  let disrupted = activeRegionAssets.filter(a => a.status === 'disrupted').length;

  let totalWeight = 0;
  let healthyWeight = 0;
  activeRegionAssets.forEach(a => {
    const crit = a.criticality || 3;
    totalWeight += crit;
    const cap = (a.operational_capacity !== undefined ? a.operational_capacity : (a.status === 'operational' ? 100 : (a.status === 'disrupted' ? 0 : 50)));
    healthyWeight += crit * (cap / 100.0);
  });

  const resilience = totalWeight > 0 ? Math.round((healthyWeight / totalWeight) * 100) : 100;

  // Header Elements
  const elResilience = document.getElementById('topMetricResilience');
  const elResilienceBar = document.getElementById('topMetricResilienceBar');
  const elOperational = document.getElementById('topMetricOperational');
  const elAtRisk = document.getElementById('topMetricAtRisk');
  const elDisrupted = document.getElementById('topMetricDisrupted');

  if (elResilience) elResilience.textContent = `${resilience}%`;
  if (elResilienceBar) {
    elResilienceBar.style.width = `${resilience}%`;
    elResilienceBar.className = `h-full rounded-full transition-all duration-300 ${resilience > 75 ? 'bg-emerald-500' : (resilience > 40 ? 'bg-amber-500' : 'bg-rose-500')}`;
  }
  if (elOperational) elOperational.textContent = operational;
  if (elAtRisk) elAtRisk.textContent = atRisk;
  if (elDisrupted) elDisrupted.textContent = disrupted;

  // Workflow & Analytics Overview Elements
  const wfRes = document.getElementById('wfMetricResilience');
  if (wfRes) wfRes.textContent = `${resilience}%`;
  const sumRes = document.getElementById('summaryResilienceScore');
  if (sumRes) sumRes.textContent = `${resilience}%`;

  const apexHospital = activeRegionAssets.find(a => a.sector === 'MED' && a.criticality === 5);
  const hospEl = document.getElementById('summaryHospitalRisk');
  if (hospEl && apexHospital) {
    if (apexHospital.status === 'disrupted') {
      hospEl.textContent = 'ICU / Trauma Beds Blacked Out';
      hospEl.className = 'text-xs font-bold text-rose-400 animate-pulse';
    } else if (apexHospital.status === 'at_risk' || apexHospital.status === 'degraded') {
      hospEl.textContent = `Running on Generator Reserve (${apexHospital.backup_hours_left || 0}h left)`;
      hospEl.className = 'text-xs font-bold text-amber-400';
    } else {
      hospEl.textContent = 'All Trauma Centers Protected';
      hospEl.className = 'text-xs font-bold text-emerald-400';
    }
  }

  const hazardEl = document.getElementById('summaryHazardBadge');
  if (hazardEl) {
    const scNames = { flood: 'Riverine Flood', cyclone: 'Severe Coastal Cyclone', grid_trip: 'Thermal Plant Trip', normal: 'Nominal Baseline' };
    hazardEl.textContent = scNames[state.activeScenario] || state.activeScenario;
  }
}

// ============================================================================
// SCENARIO CONTROLS & TIME STEPPER
// ============================================================================
function initScenarioHandlers() {
  const scenarioSelector = document.getElementById('selectScenarioPreset');
  const btnPlaySim = document.getElementById('btnPlaySim');
  const btnStepSim = document.getElementById('btnStepSim');
  const btnResetSim = document.getElementById('btnResetSim');
  const timeSlider = document.getElementById('timeScrubber');

  if (scenarioSelector) {
    scenarioSelector.addEventListener('change', (e) => setDisasterScenario(e.target.value));
  }
  if (btnPlaySim) btnPlaySim.addEventListener('click', togglePlaySimulation);
  if (btnStepSim) btnStepSim.addEventListener('click', () => stepTime(1));
  if (btnResetSim) btnResetSim.addEventListener('click', resetSimulation);
  if (timeSlider) {
    timeSlider.addEventListener('input', (e) => {
      state.simTime = parseInt(e.target.value, 10);
      updateClockDisplay();
      fetchSimulationState();
    });
  }
}

window.setDisasterScenario = function(scenId) {
  state.activeScenario = scenId;
  state.simTime = 0;
  state.manualFaultIds.clear();
  state.repairedIds.clear();

  const selector = document.getElementById('selectScenarioPreset');
  if (selector) selector.value = scenId;

  // Toggle Cyclone parameters UI panel visibility
  const cyclonePanel = document.getElementById('cycloneConfigBar');
  if (cyclonePanel) {
    if (scenId === 'cyclone') cyclonePanel.classList.remove('hidden');
    else cyclonePanel.classList.add('hidden');
  }

  updateClockDisplay();
  fetchSimulationState();
  showToast(`Hazard scenario switched to: ${scenId.toUpperCase()}`, 'info');
};

window.setCycloneSeverity = function(sev) {
  state.cycloneSeverity = sev;
  fetchSimulationState();
  showToast(`Cyclone severity updated to: ${sev.toUpperCase()}`, 'info');
};

window.setCycloneSurge = function(km) {
  state.cycloneSurgeKm = parseFloat(km) || 12;
  fetchSimulationState();
  showToast(`Storm surge radius updated to: ${state.cycloneSurgeKm} km`, 'info');
};

window.stepTime = function(delta = 1) {
  state.simTime = Math.min(12, state.simTime + delta);
  updateClockDisplay();
  fetchSimulationState();
  showToast(`Advanced simulation clock to T+${state.simTime}h`, 'info', 1800);
};

function updateClockDisplay() {
  const slider = document.getElementById('timeScrubber');
  const timeText = document.getElementById('currentSimTimeDisplay');
  const wfClock = document.getElementById('wfSimClockDisplay');

  const formatted = `T + ${state.simTime < 10 ? '0' : ''}${state.simTime}:00h`;
  if (slider) slider.value = state.simTime;
  if (timeText) timeText.textContent = formatted;
  if (wfClock) wfClock.textContent = formatted;
}

window.togglePlaySimulation = function() {
  state.isPlaying = !state.isPlaying;
  const btn = document.getElementById('btnPlaySim');

  if (state.isPlaying) {
    if (btn) btn.innerHTML = '<i data-lucide="pause" class="w-3.5 h-3.5 fill-current"></i><span>Pause</span>';
    state.playInterval = setInterval(() => {
      if (state.simTime >= 12) {
        togglePlaySimulation();
        showToast('Simulation reached 12-hour disaster horizon.', 'warning');
      } else {
        stepTime(1);
      }
    }, 1800);
    showToast('Simulation playback started. Propagating time-dependent cascades...', 'info', 2000);
  } else {
    if (btn) btn.innerHTML = '<i data-lucide="play" class="w-3.5 h-3.5 fill-current"></i><span>Play</span>';
    if (state.playInterval) clearInterval(state.playInterval);
    state.playInterval = null;
    showToast('Simulation paused.', 'info', 1500);
  }
  if (window.lucide) lucide.createIcons();
};

window.resetSimulation = function() {
  if (state.isPlaying) togglePlaySimulation();
  state.simTime = 0;
  state.activeScenario = 'normal';
  state.manualFaultIds.clear();
  state.repairedIds.clear();

  const selector = document.getElementById('selectScenarioPreset');
  if (selector) selector.value = 'normal';

  const cyclonePanel = document.getElementById('cycloneConfigBar');
  if (cyclonePanel) cyclonePanel.classList.add('hidden');

  updateClockDisplay();
  fetchSimulationState();
  showToast('Reset system to nominal 100% operational baseline.', 'success');
};

// ============================================================================
// TELEMETRY INSPECTOR DRAWER & MANUAL FAULTS
// ============================================================================
function initInspectorDrawer() {
  const btnClose = document.getElementById('btnCloseInspector');
  if (btnClose) {
    btnClose.addEventListener('click', () => {
      const drawer = document.getElementById('telemetryDrawer');
      if (drawer) drawer.classList.add('translate-x-full');
    });
  }
}

window.selectAndInspectAsset = function(assetId) {
  if (!assetId) return;
  state.selectedAssetId = assetId;

  const drawer = document.getElementById('telemetryDrawer');
  if (drawer) drawer.classList.remove('translate-x-full');

  const content = document.getElementById('inspectorContent');
  if (!content) return;

  const asset = state.assets.find(a => a.id === assetId);
  if (!asset) {
    content.innerHTML = `<div class="text-xs text-slate-400 p-4">Asset ${assetId} not found in active region dataset.</div>`;
    return;
  }

  const sectorMeta = SECTOR_META[asset.sector] || { color: '#06b6d4', name: asset.sector };
  const incoming = state.edges.filter(e => (e.to_asset_id || e.to) === assetId);
  const outgoing = state.edges.filter(e => (e.from_asset_id || e.from) === assetId);

  const statusColor = asset.status === 'operational' ? 'text-emerald-400' : (asset.status === 'disrupted' ? 'text-rose-400' : 'text-amber-400');
  const cap = asset.operational_capacity !== undefined ? asset.operational_capacity : (asset.status === 'operational' ? 100 : 0);

  content.innerHTML = `
    <div class="space-y-4 text-xs font-sans">
      
      <!-- Asset Header -->
      <div class="p-3 rounded-xl bg-slate-900 border border-slate-800 space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold" style="background-color: ${sectorMeta.color}22; color: ${sectorMeta.color}; border: 1px solid ${sectorMeta.color}66;">
            ${sectorMeta.name}
          </span>
          <span class="font-mono text-slate-400 text-[10px]">${asset.id}</span>
        </div>
        <h3 class="text-sm font-bold text-white">${asset.name}</h3>
        <p class="text-[11px] text-slate-400">${asset.capacity || 'Nominal municipal capacity'}</p>
      </div>

      <!-- Live Capacity Gauge -->
      <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-slate-400 font-mono text-[10px] uppercase">Operational Status</span>
          <strong class="${statusColor} uppercase text-[10px]">${asset.status.replace('_', ' ')} (${cap.toFixed(0)}%)</strong>
        </div>
        <div class="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
          <div class="h-full rounded-full transition-all duration-300 ${cap > 75 ? 'bg-emerald-500' : (cap > 30 ? 'bg-amber-500' : 'bg-rose-500')}" style="width: ${cap}%"></div>
        </div>
        <div class="flex justify-between text-[10px] text-slate-400 font-mono">
          <span>Criticality: <strong class="text-amber-400">${'★'.repeat(asset.criticality)}</strong></span>
          <span>Reserve: <strong>${asset.backup_hours_left || 0}h / ${asset.backup_cap_hours || 0}h left</strong></span>
        </div>
      </div>

      <!-- Root-Cause Failure Banner -->
      ${asset.failure_reason ? `
        <div class="p-3 rounded-xl bg-rose-950/40 border border-rose-800/60 text-rose-300 text-xs space-y-1">
          <strong class="block text-rose-200">Failure Diagnostics:</strong>
          <p class="text-[11px] leading-relaxed">${asset.failure_reason}</p>
        </div>
      ` : `
        <div class="p-3 rounded-xl bg-emerald-950/20 border border-emerald-800/40 text-emerald-300 text-xs">
          ✅ Operating within nominal design parameters. No active faults detected.
        </div>
      `}

      <!-- Upstream & Downstream Dependencies -->
      <div class="space-y-2">
        <h4 class="text-[11px] font-bold uppercase font-mono text-slate-400">Incoming Feeders (Upstream)</h4>
        <div class="space-y-1">
          ${incoming.length > 0 ? incoming.map(e => {
            const pId = e.from_asset_id || e.from;
            const parent = state.assets.find(a => a.id === pId);
            const pStatus = parent ? parent.status : 'unknown';
            const dotColor = pStatus === 'operational' ? 'bg-emerald-500' : (pStatus === 'disrupted' ? 'bg-rose-500' : 'bg-amber-500');
            return `
              <div onclick="selectAndInspectAsset('${pId}')" class="p-2 rounded bg-slate-900 border border-slate-800 flex items-center justify-between cursor-pointer hover:border-slate-700 transition">
                <span class="flex items-center gap-1.5 text-slate-200 truncate"><span class="w-2 h-2 rounded-full ${dotColor}"></span> ${parent ? parent.name : pId}</span>
                <span class="text-[10px] text-slate-400 font-mono">${e.dependency_type || e.type}</span>
              </div>
            `;
          }).join('') : '<div class="text-[11px] text-slate-500 italic">Independent root feeder (No upstream dependencies)</div>'}
        </div>
      </div>

      <div class="space-y-2">
        <h4 class="text-[11px] font-bold uppercase font-mono text-slate-400">Dependent Beneficiaries (Downstream)</h4>
        <div class="space-y-1">
          ${outgoing.length > 0 ? outgoing.map(e => {
            const cId = e.to_asset_id || e.to;
            const child = state.assets.find(a => a.id === cId);
            const cStatus = child ? child.status : 'unknown';
            const dotColor = cStatus === 'operational' ? 'bg-emerald-500' : (cStatus === 'disrupted' ? 'bg-rose-500' : 'bg-amber-500');
            return `
              <div onclick="selectAndInspectAsset('${cId}')" class="p-2 rounded bg-slate-900 border border-slate-800 flex items-center justify-between cursor-pointer hover:border-slate-700 transition">
                <span class="flex items-center gap-1.5 text-slate-200 truncate"><span class="w-2 h-2 rounded-full ${dotColor}"></span> ${child ? child.name : cId}</span>
                <span class="text-[10px] text-slate-400 font-mono">${e.dependency_type || e.type}</span>
              </div>
            `;
          }).join('') : '<div class="text-[11px] text-slate-500 italic">Terminal consumer (No downstream dependents)</div>'}
        </div>
      </div>

      <!-- Action Buttons -->
      <div class="pt-3 border-t border-slate-800 flex gap-2">
        <button onclick="simulateRepairAsset('${asset.id}')" class="flex-1 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-slate-950 text-xs font-bold transition shadow">
          Simulate Repair
        </button>
        <button onclick="openFaultModal('${asset.id}')" class="flex-1 py-2 rounded-xl bg-rose-600/20 hover:bg-rose-600 text-rose-300 hover:text-white border border-rose-600/40 text-xs font-bold transition">
          Inject Fault
        </button>
      </div>

    </div>
  `;
};

window.simulateRepairAsset = async function(assetId) {
  state.repairedIds.add(assetId);
  state.manualFaultIds.delete(assetId);

  if (API_BASE) {
    try {
      await fetch(`${API_BASE}/assets/${assetId}/repair`, { method: 'POST' });
    } catch (e) {}
  }

  const asset = state.assets.find(a => a.id === assetId);
  if (asset) {
    asset.status = 'operational';
    asset.operational_capacity = 100.0;
    asset.backup_hours_left = asset.backup_cap_hours;
    delete asset.failure_reason;
  }

  fetchSimulationState();
  showToast(`🔧 Repaired ${asset ? asset.name : assetId}. Re-energized downstream feeders.`, 'success');
};

window.openFaultModal = function(assetId) {
  state.pendingFaultAssetId = assetId;
  const asset = state.assets.find(a => a.id === assetId);
  if (!asset) return;

  const modal = document.getElementById('faultConfirmModal');
  if (modal) modal.classList.remove('hidden');

  const nameEl = document.getElementById('modalAssetName');
  const secEl = document.getElementById('modalAssetSector');
  const critEl = document.getElementById('modalAssetCrit');
  const blastEl = document.getElementById('modalBlastRadiusText');

  if (nameEl) nameEl.textContent = asset.name;
  if (secEl) secEl.textContent = `${asset.sector} Sector`;
  if (critEl) critEl.textContent = `${'★'.repeat(asset.criticality)} (Level ${asset.criticality})`;

  const downstream = getDownstreamBeneficiaries(assetId);
  if (blastEl) {
    blastEl.textContent = downstream.length > 0
      ? `Simulated failure will cascade to ${downstream.length} downstream dependencies.`
      : 'Terminal asset. Outage will not propagate to downstream dependencies.';
  }
};

window.closeFaultModal = function() {
  const modal = document.getElementById('faultConfirmModal');
  if (modal) modal.classList.add('hidden');
  state.pendingFaultAssetId = null;
};

window.confirmTriggerFault = async function() {
  const assetId = state.pendingFaultAssetId;
  if (!assetId) return;

  state.manualFaultIds.add(assetId);
  state.repairedIds.delete(assetId);

  if (API_BASE) {
    try {
      await fetch(`${API_BASE}/assets/${assetId}/fault`, { method: 'POST' });
    } catch (e) {}
  }

  closeFaultModal();
  fetchSimulationState();
  showToast(`⚡ Injected manual physical fault on ${assetId}. Recalculating cascade blast radius...`, 'danger');
};

// ============================================================================
// DEPENDENCY GRAPH (SVG VISUALIZATION)
// ============================================================================
function initDependencyGraph() {
  renderGraph();
}

function renderGraph() {
  const svg = document.getElementById('dependencyGraphSvg');
  if (!svg) return;

  const baseW = 1120;
  const baseH = 680;
  svg.setAttribute('viewBox', `0 0 ${baseW} ${baseH}`);
  svg.innerHTML = '';

  const defs = document.createElementNS('http://www.w3.org/2000/svg', 'defs');
  defs.innerHTML = `
    <marker id="arrow-normal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="rgba(56, 189, 248, 0.7)" />
    </marker>
    <marker id="arrow-broken" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#f43f5e" />
    </marker>
  `;
  svg.appendChild(defs);

  const columns = {
    PWR: { x: 115, label: 'Power Grid (PWR)', color: '#f59e0b' },
    WTR: { x: 345, label: 'Water & Sanitation (WTR)', color: '#06b6d4' },
    MED: { x: 575, label: 'Healthcare & Trauma (MED)', color: '#f43f5e' },
    TEL: { x: 805, label: 'Telecom & Comms (TEL)', color: '#a855f7' },
    TRN: { x: 1005, label: 'Transport & Evac (TRN)', color: '#10b981' }
  };

  const regionalAssets = state.assets.filter(a => a.region === state.activeRegion);
  const grouped = { PWR: [], WTR: [], MED: [], TEL: [], TRN: [] };
  regionalAssets.forEach(a => {
    if (grouped[a.sector]) grouped[a.sector].push(a);
  });

  const nodePositions = {};
  const cardW = 154;
  const cardH = 54;

  Object.keys(grouped).forEach(sector => {
    const list = grouped[sector];
    const colX = columns[sector].x;
    const startY = 85;
    const availableH = 570;
    const spacing = availableH / Math.max(1, list.length);

    list.forEach((asset, idx) => {
      const centerY = startY + (spacing * idx) + (spacing / 2);
      nodePositions[asset.id] = { x: colX, y: centerY, asset };
    });
  });

  // Render sector column backdrops
  Object.keys(columns).forEach(sec => {
    const col = columns[sec];
    const colG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    colG.innerHTML = `
      <rect x="${col.x - cardW / 2 - 12}" y="25" width="${cardW + 24}" height="635" rx="14" fill="rgba(255,255,255,0.012)" stroke="rgba(255,255,255,0.05)" />
      <rect x="${col.x - cardW / 2 - 8}" y="32" width="${cardW + 16}" height="28" rx="8" fill="rgba(15,23,42,0.85)" stroke="${col.color}" stroke-width="1" stroke-opacity="0.3" />
      <text x="${col.x}" y="50" font-family="'JetBrains Mono', monospace" font-size="10.5" font-weight="700" fill="${col.color}" text-anchor="middle">${col.label}</text>
    `;
    svg.appendChild(colG);
  });

  // Render edges
  const edgesG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
  svg.appendChild(edgesG);

  state.edges.forEach(edge => {
    const fromId = edge.from_asset_id || edge.from;
    const toId = edge.to_asset_id || edge.to;
    const from = nodePositions[fromId];
    const to = nodePositions[toId];
    if (!from || !to) return;

    const isBroken = from.asset.status === 'disrupted';
    const x1 = from.x + (cardW / 2);
    const y1 = from.y;
    const x2 = to.x - (cardW / 2);
    const y2 = to.y;
    const dx = x2 - x1;

    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', `M ${x1} ${y1} C ${x1 + Math.max(30, dx * 0.45)} ${y1}, ${x2 - Math.max(30, dx * 0.45)} ${y2}, ${x2} ${y2}`);
    path.setAttribute('fill', 'none');
    path.setAttribute('stroke', isBroken ? '#f43f5e' : 'rgba(56, 189, 248, 0.4)');
    path.setAttribute('stroke-width', isBroken ? '2.5' : '1.5');
    if (isBroken) path.setAttribute('stroke-dasharray', '5, 4');
    path.setAttribute('marker-end', isBroken ? 'url(#arrow-broken)' : 'url(#arrow-normal)');
    edgesG.appendChild(path);
  });

  // Render node cards
  const nodesG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
  svg.appendChild(nodesG);

  Object.values(nodePositions).forEach(node => {
    const a = node.asset;
    const statusColor = a.status === 'operational' ? '#10b981' : (a.status === 'disrupted' ? '#f43f5e' : '#f59e0b');

    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    g.setAttribute('transform', `translate(${node.x - cardW / 2}, ${node.y - cardH / 2})`);
    g.style.cursor = 'pointer';
    g.addEventListener('click', () => selectAndInspectAsset(a.id));

    g.innerHTML = `
      <rect width="${cardW}" height="${cardH}" rx="10" fill="#0f172a" stroke="${statusColor}" stroke-width="${a.status === 'disrupted' ? '2' : '1'}" />
      <circle cx="16" cy="18" r="4" fill="${statusColor}" />
      <text x="26" y="21" font-family="'JetBrains Mono', monospace" font-size="9.5" font-weight="700" fill="#ffffff">${a.id}</text>
      <text x="12" y="38" font-family="'Plus Jakarta Sans', sans-serif" font-size="9" fill="#94a3b8">${a.name.substring(0, 20)}</text>
    `;
    nodesG.appendChild(g);
  });
}

function getDownstreamBeneficiaries(startId) {
  const visited = new Set();
  const queue = [startId];
  while (queue.length > 0) {
    const curr = queue.shift();
    state.edges.forEach(e => {
      const from = e.from_asset_id || e.from;
      const to = e.to_asset_id || e.to;
      if (from === curr && !visited.has(to) && to !== startId) {
        visited.add(to);
        queue.push(to);
      }
    });
  }
  return Array.from(visited);
}

// ============================================================================
// ASSET INVENTORY TABLE
// ============================================================================
function renderAssetInventoryTable() {
  const tbody = document.getElementById('assetInventoryTableBody');
  const countEl = document.getElementById('assetCountDisplay');
  if (!tbody) return;

  const sQuery = (state.searchQuery || '').toLowerCase();
  const filtered = state.assets.filter(a => {
    if (a.region !== state.activeRegion) return false;
    if (state.filterSector !== 'ALL' && a.sector !== state.filterSector) return false;
    if (state.filterStatus !== 'ALL' && a.status !== state.filterStatus) return false;
    if (sQuery && !a.name.toLowerCase().includes(sQuery) && !a.id.toLowerCase().includes(sQuery)) return false;
    return true;
  });

  if (countEl) countEl.textContent = `Showing ${filtered.length} of ${state.assets.filter(a => a.region === state.activeRegion).length} regional assets`;

  tbody.innerHTML = filtered.map(a => {
    const secMeta = SECTOR_META[a.sector] || { color: '#06b6d4', name: a.sector };
    const statusClass = a.status === 'operational' ? 'text-emerald-400 bg-emerald-950/60 border-emerald-800' : (a.status === 'disrupted' ? 'text-rose-400 bg-rose-950/60 border-rose-800' : 'text-amber-400 bg-amber-950/60 border-amber-800');

    return `
      <tr onclick="selectAndInspectAsset('${a.id}')" class="border-b border-slate-800/80 hover:bg-slate-800/40 cursor-pointer transition">
        <td class="py-2.5 px-3 font-mono font-bold text-white text-xs">${a.id}</td>
        <td class="py-2.5 px-3">
          <div class="font-bold text-white text-xs">${a.name}</div>
          <div class="text-[10px] text-slate-400">${a.capacity || 'Nominal capacity'}</div>
        </td>
        <td class="py-2.5 px-3 font-mono text-xs">
          <span class="px-2 py-0.5 rounded text-[10px]" style="background-color: ${secMeta.color}22; color: ${secMeta.color}; border: 1px solid ${secMeta.color}66;">${secMeta.name}</span>
        </td>
        <td class="py-2.5 px-3 text-center text-amber-400 text-xs">${'★'.repeat(a.criticality)}</td>
        <td class="py-2.5 px-3 text-center font-mono text-xs text-slate-300">${a.backup_hours_left || 0}h / ${a.backup_cap_hours || 0}h</td>
        <td class="py-2.5 px-3 text-center">
          <span class="px-2 py-0.5 rounded text-[10px] font-bold border uppercase ${statusClass}">${a.status.replace('_', ' ')}</span>
        </td>
      </tr>
    `;
  }).join('');
}

window.handleAssetFilterChange = function() {
  const searchInput = document.getElementById('assetSearchInput');
  const secFilter = document.getElementById('assetSectorFilter');
  const statFilter = document.getElementById('assetStatusFilter');

  if (searchInput) state.searchQuery = searchInput.value.trim();
  if (secFilter) state.filterSector = secFilter.value;
  if (statFilter) state.filterStatus = statFilter.value;

  renderAssetInventoryTable();
};

// ============================================================================
// ANALYTICS & CHARTS
// ============================================================================
function initAnalyticsCharts() {
  if (typeof Chart === 'undefined') return;

  const ctxTimeline = document.getElementById('chartCascadeTimeline');
  if (ctxTimeline) {
    state.charts.timeline = new Chart(ctxTimeline, {
      type: 'line',
      data: {
        labels: ['T+0h', 'T+2h', 'T+4h', 'T+6h', 'T+8h', 'T+10h', 'T+12h'],
        datasets: [
          { label: 'Grid Resilience Score (%)', data: [85, 75, 58, 45, 40, 38, 38], borderColor: '#06b6d4', backgroundColor: 'rgba(6,182,212,0.1)', fill: true, tension: 0.3 },
          { label: 'ICU / Hospital Power (%)', data: [100, 100, 70, 0, 0, 0, 0], borderColor: '#f43f5e', borderDash: [5, 5], tension: 0.3 }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: '#94a3b8', font: { size: 10 } } } },
        scales: {
          x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#64748b' } },
          y: { min: 0, max: 100, grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#64748b' } }
        }
      }
    });
  }

  const ctxSector = document.getElementById('chartSectorHealth');
  if (ctxSector) {
    state.charts.sector = new Chart(ctxSector, {
      type: 'bar',
      data: {
        labels: ['Power', 'Water', 'Medical', 'Telecom', 'Transport'],
        datasets: [{ label: 'Availability (%)', data: [80, 60, 100, 75, 100], backgroundColor: ['#f59e0b', '#06b6d4', '#f43f5e', '#a855f7', '#10b981'] }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { display: false }, ticks: { color: '#94a3b8' } },
          y: { min: 0, max: 100, grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#64748b' } }
        }
      }
    });
  }
}

function updateAnalyticsCharts() {
  if (!state.charts.sector) return;
  const regAssets = state.assets.filter(a => a.region === state.activeRegion);
  const sectors = ['PWR', 'WTR', 'MED', 'TEL', 'TRN'];

  const avails = sectors.map(sec => {
    const secAssets = regAssets.filter(a => a.sector === sec);
    if (secAssets.length === 0) return 100;
    const operationalCount = secAssets.filter(a => a.status === 'operational').length;
    return Math.round((operationalCount / secAssets.length) * 100);
  });

  state.charts.sector.data.datasets[0].data = avails;
  state.charts.sector.update();
}

function updateWorkflowView() {
  // Synchronize 6-step simulator cards
  const elSimName = document.getElementById('wfScenarioName');
  if (elSimName) {
    const scNames = { flood: 'Riverine Flood Inundation', cyclone: 'Severe Coastal Cyclone', grid_trip: 'Thermal Plant Trip', normal: 'Nominal Baseline' };
    elSimName.textContent = scNames[state.activeScenario] || state.activeScenario;
  }
}

function updateWorkflowStage5(actions) {
  // Update Stage 5 in 6-Step workflow
  const el = document.getElementById('wfStage5QueueCount');
  if (el) el.textContent = `${actions.length} actions queued`;
}

// ============================================================================
// REPORT EXPORT & EXECUTIVE PREVIEW (PDF / CSV)
// ============================================================================
window.downloadReport = function(format = 'csv') {
  if (format === 'csv') {
    const region = state.activeRegion;
    const scenario = state.activeScenario;
    const time = state.simTime;
    const timestamp = new Date().toISOString().replace(/[:.]/g, '-');

    if (API_BASE) {
      window.open(`${API_BASE}/export/report/csv?scenario_id=${scenario}&region=${region}&time_hour=${time}`, '_blank');
      return;
    }

    // Client-side CSV generation fallback
    const activeAssets = state.assets.filter(a => a.region === state.activeRegion);
    let csvContent = 'data:text/csv;charset=utf-8,';
    csvContent += 'DIGITWIN: EMERGENCY INFRASTRUCTURE DAMAGE & RECOVERY ASSESSMENT REPORT\n';
    csvContent += `Generated At,${new Date().toUTCString()}\n`;
    csvContent += `Target Authority,Andhra Pradesh State Disaster Management Authority (APSDMA)\n`;
    csvContent += `Region,${region.toUpperCase()}\n`;
    csvContent += `Active Scenario,${scenario}\n`;
    csvContent += `Simulation Time Offset,T+${time}h\n`;
    csvContent += `Data Disclaimer,EXPERIMENTAL DECISION-SUPPORT PROTOTYPE. All demonstration data and simulation results are simulated.\n\n`;

    csvContent += 'Asset ID,Asset Name,Sector,Status,Capacity (%),Criticality,Backup Hours Left,Repair Cost ($k),Failure Reason\n';
    activeAssets.forEach(a => {
      csvContent += `"${a.id}","${a.name}","${a.sector}","${a.status}","${a.operational_capacity || 100}%",${a.criticality},${a.backup_hours_left || 0},${a.repair_cost || 50},"${a.failure_reason || 'Nominal'}"\n`;
    });

    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `DIGITWIN_Report_${region}_${timestamp}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    showToast('Incident Assessment Report downloaded as CSV.', 'success');
  } else if (format === 'pdf') {
    if (API_BASE) {
      window.open(`${API_BASE}/export/report/html?scenario_id=${state.activeScenario}&region=${state.activeRegion}&time_hour=${state.simTime}`, '_blank');
    } else {
      openReportModal();
    }
  }
};

window.openAboutModal = function() {
  const modal = document.getElementById('aboutModal');
  if (modal) modal.classList.remove('hidden');
};

window.closeAboutModal = function() {
  const modal = document.getElementById('aboutModal');
  if (modal) modal.classList.add('hidden');
};

window.openReportModal = function() {
  const modal = document.getElementById('reportModal');
  if (modal) {
    modal.classList.remove('hidden');
    populateReportModalContent();
  }
};

window.closeReportModal = function() {
  const modal = document.getElementById('reportModal');
  if (modal) modal.classList.add('hidden');
};

function populateReportModalContent() {
  const container = document.getElementById('reportModalPreview');
  if (!container) return;

  const regAssets = state.assets.filter(a => a.region === state.activeRegion);
  const disrupted = regAssets.filter(a => a.status === 'disrupted');
  const atRisk = regAssets.filter(a => a.status === 'at_risk' || a.status === 'degraded');
  const operational = regAssets.filter(a => a.status === 'operational');

  let healthyWeight = 0, totalWeight = 0;
  regAssets.forEach(a => {
    totalWeight += a.criticality;
    healthyWeight += a.criticality * ((a.operational_capacity || 100) / 100);
  });
  const resilience = totalWeight > 0 ? Math.round((healthyWeight / totalWeight) * 100) : 100;

  container.innerHTML = `
    <div class="space-y-4 text-xs font-sans text-slate-300">
      <div class="flex items-center justify-between border-b border-slate-700 pb-2">
        <div>
          <h2 class="text-base font-bold text-white">DIGITWIN Executive Disaster Assessment</h2>
          <p class="text-[11px] text-slate-400">Jurisdiction: <strong class="text-cyan-400 uppercase">${state.activeRegion}</strong> • Active Hazard: <strong class="text-amber-400">${state.activeScenario.toUpperCase()}</strong></p>
        </div>
        <div class="text-right font-mono text-[11px]">
          <div>Generated: ${new Date().toLocaleTimeString()}</div>
          <div class="text-emerald-400 font-bold">Resilience: ${resilience}%</div>
        </div>
      </div>

      <div class="p-3 rounded-lg bg-rose-950/40 border border-rose-800/60 text-rose-300 text-[11px]">
        <strong>MANDATORY APSDMA DISCLAIMER:</strong> This application is an experimental decision-support prototype. Demonstration data and simulation outputs are not official government data, operational disaster forecasts or emergency instructions. All results require validation before real-world use.
      </div>

      <div class="grid grid-cols-4 gap-2 text-center font-mono">
        <div class="p-2 rounded bg-slate-900 border border-slate-800"><div class="text-[10px] text-slate-400">Total</div><div class="font-bold text-white">${regAssets.length}</div></div>
        <div class="p-2 rounded bg-slate-900 border border-slate-800"><div class="text-[10px] text-emerald-400">Nominal</div><div class="font-bold text-emerald-400">${operational.length}</div></div>
        <div class="p-2 rounded bg-slate-900 border border-slate-800"><div class="text-[10px] text-amber-400">Backup/Risk</div><div class="font-bold text-amber-400">${atRisk.length}</div></div>
        <div class="p-2 rounded bg-slate-900 border border-slate-800"><div class="text-[10px] text-rose-400">Disrupted</div><div class="font-bold text-rose-400">${disrupted.length}</div></div>
      </div>

      <div>
        <h4 class="font-bold text-white mb-1.5 uppercase font-mono text-[11px]">Priority Restoration Queue (Google OR-Tools MIP Dispatch)</h4>
        <div class="max-h-48 overflow-y-auto border border-slate-800 rounded-lg">
          <table class="w-full text-left text-[11px]">
            <thead class="bg-slate-900 text-slate-400 sticky top-0 font-mono">
              <tr><th class="p-1.5">Rank</th><th class="p-1.5">Asset</th><th class="p-1.5">Sector</th><th class="p-1.5">Score</th><th class="p-1.5">Status</th></tr>
            </thead>
            <tbody>
              ${(state.optimizationPlan?.actions || []).map(act => `
                <tr class="border-t border-slate-800">
                  <td class="p-1.5 font-bold font-mono text-cyan-400">#${act.priority_rank}</td>
                  <td class="p-1.5 font-semibold text-white">${act.asset_name}</td>
                  <td class="p-1.5">${act.sector}</td>
                  <td class="p-1.5 font-mono">${act.restoration_score}</td>
                  <td class="p-1.5 font-bold ${act.is_feasible ? 'text-emerald-400' : 'text-rose-400'}">${act.is_feasible ? 'FEASIBLE' : 'BLOCKED'}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `;
}

// ============================================================================
// SIDEBAR & GOOGLE MAPS STYLE DRAWER BEHAVIOR
// ============================================================================
const btnToggleSidebar = document.getElementById('btnToggleSidebar');
const btnCloseSidebar = document.getElementById('btnCloseSidebar');
const navSidebar = document.getElementById('navSidebar');
const sidebarBackdrop = document.getElementById('sidebarBackdrop');

function openSidebar() {
  if (!navSidebar) return;
  navSidebar.classList.remove('-translate-x-full');
  if (sidebarBackdrop) {
    sidebarBackdrop.classList.remove('hidden');
    void sidebarBackdrop.offsetWidth;
    sidebarBackdrop.classList.remove('opacity-0');
    sidebarBackdrop.classList.add('opacity-100');
  }
}

function closeSidebar() {
  if (!navSidebar) return;
  navSidebar.classList.add('-translate-x-full');
  if (sidebarBackdrop) {
    sidebarBackdrop.classList.remove('opacity-100');
    sidebarBackdrop.classList.add('opacity-0');
    setTimeout(() => sidebarBackdrop.classList.add('hidden'), 300);
  }
}

if (btnToggleSidebar) btnToggleSidebar.addEventListener('click', openSidebar);
if (btnCloseSidebar) btnCloseSidebar.addEventListener('click', closeSidebar);
if (sidebarBackdrop) sidebarBackdrop.addEventListener('click', closeSidebar);

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    closeSidebar();
    closeAboutModal();
    closeReportModal();
    closeFaultModal();
    closeIncidentModal();
  }
});

if (navSidebar) {
  navSidebar.addEventListener('transitionend', () => {
    if (state.leafletMap) state.leafletMap.invalidateSize();
  });
}

// ============================================================================
// GEOSPATIAL INCIDENT REPORTING MODAL & INTERACTIVE LOCATION PICKER
// ============================================================================
function updateIncidentLocationBadge(lat, lng) {
  const badge = document.getElementById('incLocationBadge');
  const textEl = document.getElementById('incLocationText');
  const tagEl = document.getElementById('incRegionTag');
  if (!badge) return;

  if (isNaN(lat) || isNaN(lng)) {
    if (textEl) textEl.textContent = 'No location selected';
    if (tagEl) tagEl.textContent = 'Pending';
    return;
  }

  let locality = 'Central AP Grid';
  let badgeColor = 'text-cyan-400 border-cyan-800 bg-cyan-950';

  if (lat >= 16.51 && lat <= 16.57 && lng >= 81.48 && lng <= 81.56) {
    locality = 'Bhimavaram Area';
    badgeColor = 'text-cyan-400 border-cyan-800 bg-cyan-950';
  } else if (lat >= 16.50 && lat <= 16.56 && lng >= 81.70 && lng <= 81.76) {
    locality = 'Palakollu Coastal';
    badgeColor = 'text-emerald-400 border-emerald-800 bg-emerald-950';
  }

  if (textEl) textEl.textContent = `Lat: ${lat.toFixed(5)}, Lng: ${lng.toFixed(5)}`;
  if (tagEl) {
    tagEl.textContent = locality;
    tagEl.className = `text-[10px] font-mono uppercase px-1.5 py-0.5 rounded border ${badgeColor}`;
  }
}

window.openIncidentModal = function() {
  const modal = document.getElementById('incidentModal');
  if (modal) modal.classList.remove('hidden');

  const latInput = document.getElementById('incLat');
  const lngInput = document.getElementById('incLng');
  if (latInput && lngInput) {
    if (!latInput.value && state.leafletMap) {
      const center = state.leafletMap.getCenter();
      latInput.value = center.lat.toFixed(6);
      lngInput.value = center.lng.toFixed(6);
    }
    const curLat = parseFloat(latInput.value);
    const curLng = parseFloat(lngInput.value);
    if (!isNaN(curLat) && !isNaN(curLng)) {
      updateIncidentLocationBadge(curLat, curLng);
    }
  }
};

window.closeIncidentModal = function() {
  const modal = document.getElementById('incidentModal');
  if (modal) modal.classList.add('hidden');
  cancelMapPicker();
};

window.cancelMapPicker = function() {
  const banner = document.getElementById('mapPickerBanner');
  if (banner) banner.classList.add('hidden');
  const mapContainer = document.getElementById('leafletMapContainer');
  if (mapContainer) mapContainer.style.cursor = '';
  if (state.leafletMap) state.leafletMap.off('click');
  if (state.tempPickerMarker && state.leafletMap) {
    state.leafletMap.removeLayer(state.tempPickerMarker);
    state.tempPickerMarker = null;
  }
};

window.enableMapPicker = function() {
  // Ensure user is on GIS Map view
  switchTab('map');

  const modal = document.getElementById('incidentModal');
  if (modal) modal.classList.add('hidden');

  // Prominent interactive banner over map
  let banner = document.getElementById('mapPickerBanner');
  if (!banner) {
    banner = document.createElement('div');
    banner.id = 'mapPickerBanner';
    banner.className = 'absolute top-16 left-1/2 transform -translate-x-1/2 z-[1500] bg-cyan-950/95 border-2 border-cyan-400 text-cyan-200 px-5 py-2.5 rounded-full shadow-[0_0_25px_rgba(6,182,212,0.8)] flex items-center gap-3 text-xs font-bold pointer-events-auto backdrop-blur-md transition-all';
    banner.innerHTML = `
      <span class="w-3 h-3 rounded-full bg-cyan-400 animate-ping"></span>
      <span>Click anywhere on the map to pinpoint incident coordinates</span>
      <button onclick="cancelAndReopenModal()" class="ml-2 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-[10px] uppercase font-bold border border-slate-700 transition">Cancel</button>
    `;
    const mapContainer = document.getElementById('view-map');
    if (mapContainer) mapContainer.appendChild(banner);
  } else {
    banner.classList.remove('hidden');
  }

  const mapContainer = document.getElementById('leafletMapContainer');
  if (mapContainer) mapContainer.style.cursor = 'crosshair';

  showToast('Targeting Mode: Click any point on the map to set coordinates.', 'info', 3500);

  if (state.leafletMap) {
    state.leafletMap.off('click');
    state.leafletMap.once('click', function(e) {
      const lat = parseFloat(e.latlng.lat.toFixed(6));
      const lng = parseFloat(e.latlng.lng.toFixed(6));

      const latInput = document.getElementById('incLat');
      const lngInput = document.getElementById('incLng');
      if (latInput) latInput.value = lat;
      if (lngInput) lngInput.value = lng;

      updateIncidentLocationBadge(lat, lng);

      // Place or update glowing target pin
      if (state.tempPickerMarker) {
        state.tempPickerMarker.setLatLng([lat, lng]);
      } else {
        const pinIcon = L.divIcon({
          className: 'custom-picker-pin',
          html: `<div style="position: relative; display: flex; align-items: center; justify-content: center; width: 34px; height: 34px;">
                   <div style="position: absolute; width: 34px; height: 34px; border-radius: 50%; background: rgba(6,182,212,0.45); animation: ping 1.5s cubic-bezier(0,0,0.2,1) infinite;"></div>
                   <div style="width: 22px; height: 22px; border-radius: 50%; background: #06b6d4; border: 2.5px solid #ffffff; box-shadow: 0 0 15px #06b6d4; display: flex; align-items: center; justify-content: center; font-size: 11px;">📍</div>
                 </div>`,
          iconSize: [34, 34],
          iconAnchor: [17, 17]
        });
        state.tempPickerMarker = L.marker([lat, lng], { icon: pinIcon, zIndexOffset: 2000 }).addTo(state.leafletMap);
      }

      if (mapContainer) mapContainer.style.cursor = '';
      if (banner) banner.classList.add('hidden');
      if (modal) modal.classList.remove('hidden');

      showToast(`Location captured: [${lat.toFixed(4)}, ${lng.toFixed(4)}]`, 'success', 2500);
    });
  }
};

window.cancelAndReopenModal = function() {
  cancelMapPicker();
  const modal = document.getElementById('incidentModal');
  if (modal) modal.classList.remove('hidden');
};

window.submitIncident = function() {
  const nameInput = document.getElementById('incName');
  const sectorInput = document.getElementById('incSector');
  const latInput = document.getElementById('incLat');
  const lngInput = document.getElementById('incLng');

  const name = nameInput ? nameInput.value.trim() : '';
  const sector = sectorInput ? sectorInput.value : 'PWR';
  const lat = parseFloat(latInput ? latInput.value : '');
  const lng = parseFloat(lngInput ? lngInput.value : '');

  if (!name) {
    showToast('Please enter an incident name or asset identifier.', 'warning');
    if (nameInput) nameInput.focus();
    return;
  }
  if (isNaN(lat) || isNaN(lng) || lat < -90 || lat > 90 || lng < -180 || lng > 180) {
    showToast('Invalid coordinates. Please enter valid latitude and longitude.', 'danger');
    return;
  }

  // Detect region automatically from coordinates
  let incidentRegion = state.activeRegion;
  if (lat >= 16.50 && lat <= 16.56 && lng >= 81.70 && lng <= 81.76) {
    incidentRegion = 'palakollu';
  } else if (lat >= 16.51 && lat <= 16.57 && lng >= 81.48 && lng <= 81.56) {
    incidentRegion = 'bhimavaram';
  }

  const newIncident = {
    id: `inc-${Date.now().toString().slice(-4)}`,
    name: name.startsWith('[INCIDENT]') ? name : `[INCIDENT] ${name}`,
    sector: sector,
    lat: lat,
    lng: lng,
    region: incidentRegion,
    status: 'disrupted',
    operational_capacity: 0.0,
    criticality: 4,
    backup_cap_hours: 0,
    backup_hours_left: 0,
    repair_time_hrs: 4,
    repair_cost: 50,
    capacity: 'Emergency Field Incident',
    downstream_benefit: 'Civilian Protection Zone',
    failure_reason: 'Field Operator Incident Report'
  };

  // If incident belongs to a different region than current, switch region automatically
  if (incidentRegion !== state.activeRegion && incidentRegion !== 'empty') {
    state.activeRegion = incidentRegion;
    const regSel = document.getElementById('regionSelector');
    if (regSel) regSel.value = incidentRegion;
  }

  if (!state.customIncidents) state.customIncidents = [];
  state.customIncidents.push(newIncident);
  state.manualFaultIds.add(newIncident.id);

  if (!state.assets.some(a => a.id === newIncident.id)) {
    state.assets.push(newIncident);
  }

  // Clean up temporary targeting pin
  if (state.tempPickerMarker && state.leafletMap) {
    state.leafletMap.removeLayer(state.tempPickerMarker);
    state.tempPickerMarker = null;
  }

  if (nameInput) nameInput.value = '';

  const modal = document.getElementById('incidentModal');
  if (modal) modal.classList.add('hidden');
  cancelMapPicker();

  switchTab('map');
  fetchSimulationState();

  // Smoothly fly to the newly plotted incident and inspect it!
  if (state.leafletMap) {
    state.leafletMap.flyTo([lat, lng], 15, { animate: true, duration: 0.8 });
    setTimeout(() => {
      const marker = state.mapMarkers[newIncident.id];
      if (marker) marker.openPopup();
      selectAndInspectAsset(newIncident.id);
    }, 900);
  }

  showToast(`Incident '${name}' reported and mapped successfully.`, 'danger', 4000);
};

// ============================================================================
// WORKFLOW DEMONSTRATION & EXTENDED CONTROLS
// ============================================================================
window.applyImmediatePriorityRepair = function() {
  if (state.optimizationPlan && state.optimizationPlan.actions && state.optimizationPlan.actions.length > 0) {
    const top = state.optimizationPlan.actions[0];
    simulateRepairAsset(top.asset_id);
    showToast(`Dispatched priority repair crew to ${top.asset_name}.`, 'success');
  } else {
    const disrupted = state.assets.find(a => a.region === state.activeRegion && a.status === 'disrupted');
    if (disrupted) {
      simulateRepairAsset(disrupted.id);
      showToast(`Dispatched priority repair to ${disrupted.name}.`, 'success');
    } else {
      showToast('No repairs needed. Infrastructure network is nominal.', 'info');
    }
  }
};

window.executeWorkflowStage = function(stageNum) {
  if (stageNum === 1) {
    const card = document.getElementById('wfCard1');
    if (card) card.scrollIntoView({ behavior: 'smooth' });
    showToast('Stage 1: Select disaster hazard scenario from available presets.', 'info');
  } else if (stageNum === 2) {
    switchTab('graph');
    showToast('Stage 2: Inspecting topological dependency graph.', 'info');
  } else if (stageNum === 3) {
    stepTime(1);
  } else if (stageNum === 4) {
    switchTab('analytics');
    showToast('Stage 4: Inspecting cross-sector disruption curves and availability.', 'info');
  } else if (stageNum === 5) {
    switchTab('recovery');
    showToast('Stage 5: Viewing Google OR-Tools optimal restoration dispatch queue.', 'info');
  } else if (stageNum === 6) {
    const card = document.getElementById('wfCard6');
    if (card) card.scrollIntoView({ behavior: 'smooth' });
    showToast('Stage 6: Comparing baseline outage against DigiTwin optimized recovery outcome.', 'info');
  }
};

window.runFullWorkflowDemonstration = function() {
  showToast('🚀 Commencing Automated 6-Step Workflow Demonstration...', 'info', 3000);
  setDisasterScenario('flood');
  setTimeout(() => {
    stepTime(2);
    showToast('Step 3: Cascading failure advanced to T+2h.', 'warning', 2500);
    setTimeout(() => {
      updateWorkflowView();
      showToast('Step 4: Assessed service disruption. General Hospital running on backup!', 'danger', 2500);
      setTimeout(() => {
        fetchOptimizationPlan();
        showToast('Step 5: Google OR-Tools computed optimal restoration queue.', 'success', 2500);
        setTimeout(() => {
          const card = document.getElementById('wfCard6');
          if (card) card.scrollIntoView({ behavior: 'smooth' });
          showToast('Step 6: Demonstration complete! Baseline blackout mitigated.', 'success', 3500);
        }, 1200);
      }, 1200);
    }, 1200);
  }, 1000);
};

window.setScenarioFromCard = function(scenId) {
  setDisasterScenario(scenId);
};

window.triggerOptimizationFromCard = function() {
  fetchOptimizationPlan();
  showToast('Solving optimal restoration plan via Google OR-Tools MIP...', 'info');
};

window.exportIncidentReport = function(format = 'csv') {
  window.downloadReport(format);
};

window.exportSimulationReportCSV = function() {
  window.downloadReport('csv');
};

window.simulateScenario = function() {
  updateResourcePlanner();
  showToast('Resource scenario evaluated across infrastructure network.', 'success');
};

window.updateResourcePlanner = updateResourcePlanner;

let currentGraphZoom = 1.0;
window.zoomGraph = function(factor) {
  const svg = document.getElementById('dependencyGraphSvg');
  if (!svg) return;
  currentGraphZoom = Math.max(0.4, Math.min(2.5, currentGraphZoom * factor));
  svg.style.transform = `scale(${currentGraphZoom})`;
  svg.style.transformOrigin = 'center center';
  svg.style.transition = 'transform 0.2s ease-out';
  showToast(`Graph Zoom: ${Math.round(currentGraphZoom * 100)}%`, 'info', 1000);
};

window.resetGraphZoom = function() {
  const svg = document.getElementById('dependencyGraphSvg');
  if (!svg) return;
  currentGraphZoom = 1.0;
  svg.style.transform = 'scale(1.0)';
  showToast('Graph zoom reset to 100%', 'info', 1000);
};

window.toggleNotificationHistory = function() {
  const dd = document.getElementById('notificationDropdown');
  if (!dd) return;
  if (dd.classList.contains('hidden')) {
    dd.classList.remove('hidden');
    dd.classList.add('flex');
  } else {
    dd.classList.add('hidden');
    dd.classList.remove('flex');
  }
};

window.clearNotificationHistory = function() {
  const list = document.getElementById('notificationList');
  const badge = document.getElementById('notificationBadge');
  if (list) list.innerHTML = '<div class="text-center text-slate-500 py-4 italic">No recent actions</div>';
  if (badge) badge.classList.add('hidden');
  showToast('Notification history cleared.', 'info', 1500);
};

