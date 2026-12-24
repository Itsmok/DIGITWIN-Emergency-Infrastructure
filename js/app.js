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

function resolveApiOrigin() {
  try {
    const params = new URLSearchParams(window.location.search || '');
    const queryApi = params.get('api');
    const configured = (window.DIGITWIN_CONFIG && window.DIGITWIN_CONFIG.API_BASE_URL)
      || queryApi
      || (window.localStorage ? window.localStorage.getItem('digitwin_api_base') : '')
      || '';
    if (configured && /^https?:\/\//i.test(configured.trim())) {
      return configured.trim().replace(/\/+$/, '');
    }
  } catch (e) {}
  return '';
}

const API_ORIGIN = resolveApiOrigin();
const API_PREFIX = `${API_ORIGIN}/api/v1`;

function getApiHeaders(extra = {}) {
  const headers = { ...extra };
  try {
    const token = state && state.authToken ? state.authToken : (window.localStorage ? window.localStorage.getItem('digitwin_auth_token') : '');
    if (token) headers.Authorization = `Bearer ${token}`;
  } catch (e) {}
  return headers;
}

function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

// ============================================================================
// APPLICATION STATE (SINGLE SOURCE OF TRUTH)
// ============================================================================
const state = {
  apiAvailable: false,
  publicDemoReadonly: false,
  apiEngineLabel: 'In-Browser Engine',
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
  customIncidents: [],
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
  { from_asset_id: 'trn-1', to_asset_id: 'med-1', dependency_type: 'Ambulance Response Route', weight: 0.9, from: 'trn-1', to: 'med-1', type: 'Ambulance Response Route' },
  { from_asset_id: 'trn-3', to_asset_id: 'pwr-1', dependency_type: 'Emergency Repair Crew Access', weight: 0.9, from: 'trn-3', to: 'pwr-1', type: 'Emergency Repair Crew Access' },
  { from_asset_id: 'pwr-2', to_asset_id: 'med-3', dependency_type: 'Secondary Clinic Feeder', weight: 0.8, from: 'pwr-2', to: 'med-3', type: 'Secondary Clinic Feeder' },
  { from_asset_id: 'wtr-3', to_asset_id: 'med-3', dependency_type: 'South Potable Line', weight: 0.8, from: 'wtr-3', to: 'med-3', type: 'South Potable Line' },
  { from_asset_id: 'pwr-5', to_asset_id: 'trn-4', dependency_type: 'Depot Lighting & Cranes', weight: 0.8, from: 'pwr-5', to: 'trn-4', type: 'Depot Lighting & Cranes' },
  { from_asset_id: 'trn-3', to_asset_id: 'trn-4', dependency_type: 'Primary Relief Corridor Access', weight: 0.9, from: 'trn-3', to: 'trn-4', type: 'Primary Relief Corridor Access' },

  // Palakollu Edges
  { from_asset_id: 'pwr-pk-1', to_asset_id: 'wtr-pk-1', dependency_type: 'Primary Pump Power', weight: 1.0, from: 'pwr-pk-1', to: 'wtr-pk-1', type: 'Primary Pump Power' },
  { from_asset_id: 'pwr-pk-1', to_asset_id: 'med-pk-1', dependency_type: 'Hospital Main Feeder', weight: 1.0, from: 'pwr-pk-1', to: 'med-pk-1', type: 'Hospital Main Feeder' },
  { from_asset_id: 'pwr-pk-1', to_asset_id: 'tel-pk-1', dependency_type: 'Exchange Feed', weight: 1.0, from: 'pwr-pk-1', to: 'tel-pk-1', type: 'Exchange Feed' },
  { from_asset_id: 'pwr-pk-2', to_asset_id: 'wtr-pk-2', dependency_type: 'Reservoir Pump Power', weight: 0.9, from: 'pwr-pk-2', to: 'wtr-pk-2', type: 'Reservoir Pump Power' },
  { from_asset_id: 'pwr-pk-2', to_asset_id: 'tel-pk-2', dependency_type: 'Cell Mast Power', weight: 0.8, from: 'pwr-pk-2', to: 'tel-pk-2', type: 'Cell Mast Power' },
  { from_asset_id: 'pwr-pk-2', to_asset_id: 'med-pk-2', dependency_type: 'Clinic Distribution Feeder', weight: 0.8, from: 'pwr-pk-2', to: 'med-pk-2', type: 'Clinic Distribution Feeder' },
  { from_asset_id: 'wtr-pk-1', to_asset_id: 'wtr-pk-2', dependency_type: 'Treated Water Line', weight: 1.0, from: 'wtr-pk-1', to: 'wtr-pk-2', type: 'Treated Water Line' },
  { from_asset_id: 'wtr-pk-1', to_asset_id: 'med-pk-2', dependency_type: 'Clinic Clean Water Supply', weight: 0.8, from: 'wtr-pk-1', to: 'med-pk-2', type: 'Clinic Clean Water Supply' },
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
async function detectBackendAvailability() {
  const solverModeEl = document.getElementById('headerSolverMode');
  const graphModeEl = document.getElementById('headerGraphMode');

  if (!window.location.origin.startsWith('http')) {
    state.apiAvailable = false;
    if (solverModeEl) solverModeEl.textContent = 'Client Heuristic Matrix';
    if (graphModeEl) graphModeEl.textContent = 'In-Browser Graph';
    return;
  }

  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 1600);
    const res = await fetch(`${API_ORIGIN}/api/health`, { signal: controller.signal, headers: getApiHeaders() });
    clearTimeout(timer);
    if (res.ok) {
      const contentType = res.headers.get('content-type') || '';
      if (contentType.includes('application/json')) {
        const info = await res.json();
        if (info && info.status === 'healthy') {
          state.apiAvailable = true;
          state.publicDemoReadonly = Boolean(info.public_demo_readonly);
          state.ortoolsAvailable = Boolean(info.ortools_available);
          if (solverModeEl) {
            solverModeEl.textContent = info.ortools_available ? 'Google OR-Tools MIP (API)' : 'Heuristic Knapsack (API)';
          }
          if (graphModeEl) graphModeEl.textContent = 'NetworkX Engine';
          const pubBadge = document.getElementById('bannerPublicAccessBadge');
          if (pubBadge) {
            pubBadge.textContent = state.publicDemoReadonly
              ? (info.ortools_available ? 'Public Read-Only • OR-Tools MIP' : 'Public Read-Only • FastAPI')
              : (info.ortools_available ? 'API Connected • OR-Tools MIP' : 'API Connected • Heuristic');
          }
          return;
        }
      }
    }
  } catch (e) {
    // Static edge deployment (Netlify / GitHub Pages / offline)
  }

  state.apiAvailable = false;
  if (solverModeEl) solverModeEl.textContent = 'Client Heuristic Matrix';
  if (graphModeEl) graphModeEl.textContent = 'In-Browser Graph';
}

document.addEventListener('DOMContentLoaded', async () => {
  cloneInitialState();
  initNavigation();
  initLeafletMap();
  initDependencyGraph();
  initScenarioHandlers();
  initInspectorDrawer();
  initAnalyticsCharts();

  // Read initial resource planner defaults cleanly without breaking initial state
  syncResourceInputsToState();

  // Run synchronous client state first so metrics never flash hardcoded 100%,
  // then probe Python FastAPI backend cleanly.
  runLocalSimulation();
  await detectBackendAvailability();
  if (state.apiAvailable) {
    fetchSimulationState();
  }

  if (window.lucide) lucide.createIcons();

  // Close notification dropdown when clicking outside
  document.addEventListener('click', (evt) => {
    const dd = document.getElementById('notificationDropdown');
    if (dd && !dd.classList.contains('hidden')) {
      const bellWrapper = dd.parentElement;
      if (bellWrapper && !bellWrapper.contains(evt.target)) {
        dd.classList.add('hidden');
        dd.classList.remove('flex');
      }
    }
  });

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
    }, 350);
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
    if (typeof window.runSensitivityAnalysisUI === 'function') window.runSensitivityAnalysisUI();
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
    const opCap = Math.round(asset.operational_capacity ?? (asset.status === 'operational' ? 100 : 0));
    const expBadge = asset.hazard_exposed
      ? `<span class="text-cyan-300 font-semibold">${escapeHtml((asset.exposure_status || 'exposed').replace(/_/g, ' '))}${asset.hazard_distance_m != null ? ` (${(asset.hazard_distance_m / 1000).toFixed(1)} km)` : ''}</span>`
      : `<span class="text-slate-400">Outside Hazard Footprint</span>`;
    const popupContent = `
      <div class="text-xs space-y-1.5 p-1 font-sans">
        <div class="font-bold border-b border-slate-700 pb-1 flex items-center justify-between gap-2">
          <span class="text-white">${escapeHtml(asset.name)}</span>
          <span class="font-mono text-[10px] text-cyan-400 shrink-0">${escapeHtml(asset.id)}</span>
        </div>
        <div class="flex justify-between text-slate-300">
          <span>Sector:</span> <strong class="text-white">${escapeHtml(sectorMeta.name || asset.sector)}</strong>
        </div>
        <div class="flex justify-between text-slate-300">
          <span>Spatial Exposure:</span> ${expBadge}
        </div>
        <div class="flex justify-between text-slate-300">
          <span>Status:</span> <span class="${statusBadgeClass} uppercase text-[10px]">${escapeHtml(asset.status.replace('_', ' '))} (${opCap}%)</span>
        </div>
        <div class="flex justify-between text-slate-300">
          <span>Criticality:</span> <span class="text-amber-400">${'★'.repeat(asset.criticality || 0)}</span>
        </div>
        <div class="flex justify-between text-slate-300">
          <span>Emergency Backup:</span> <span class="font-mono">${asset.backup_hours_left || 0}h / ${asset.backup_cap_hours || 0}h left</span>
        </div>
        ${asset.failure_reason ? `<div class="p-1.5 rounded bg-rose-950/60 border border-rose-800/60 text-rose-300 text-[11px]"><strong>Cause:</strong> ${escapeHtml(asset.failure_reason)}</div>` : ''}
        <div class="pt-1.5">
          <button onclick="selectAndInspectAsset('${asset.id}')" class="w-full py-1.5 px-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-slate-950 font-bold text-xs transition shadow">
            Inspect in Simulated Telemetry &rarr;
          </button>
        </div>
      </div>
    `;

    marker.bindTooltip(`${asset.name} (${asset.sector})`, { direction: 'top', offset: [0, -8] });
    marker.bindPopup(popupContent, { maxWidth: 280 });
    marker.on('click', () => selectAndInspectAsset(asset.id));
    state.mapMarkers[asset.id] = marker;
  });

  updateHazardOverlay();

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

function updateHazardOverlay() {
  if (!state.leafletMap) return;
  if (state.hazardLayer) {
    state.leafletMap.removeLayer(state.hazardLayer);
    state.hazardLayer = null;
  }
  if (state.cycloneLayer) {
    state.leafletMap.removeLayer(state.cycloneLayer);
    state.cycloneLayer = null;
  }

  const legendEl = document.getElementById('hazardLegendLabel');
  const isPalakollu = state.activeRegion === 'palakollu';

  if (state.activeRegion === 'empty') {
    if (legendEl) legendEl.textContent = '○ No Active Zone';
    return;
  }

  if (state.activeScenario === 'flood') {
    const floodPoly = (DEFAULT_FLOOD_ZONES_JS[state.activeRegion] || DEFAULT_FLOOD_ZONES_JS.bhimavaram).geometry.coordinates[0];
    // Convert GeoJSON [lng, lat] to Leaflet [lat, lng]
    const floodLatLngs = floodPoly.slice(0, -1).map(([lng, lat]) => [lat, lng]);

    state.hazardLayer = L.polygon(floodLatLngs, {
      color: '#06b6d4',
      weight: 2,
      dashArray: '6, 4',
      fillColor: '#06b6d4',
      fillOpacity: 0.16,
      interactive: false
    }).addTo(state.leafletMap);
    if (legendEl) legendEl.textContent = '▨ Flood Inundation Zone';
  } else if (state.activeScenario === 'cyclone') {
    const cDef = DEFAULT_CYCLONE_PARAMS_JS[state.activeRegion] || DEFAULT_CYCLONE_PARAMS_JS.bhimavaram;
    const center = [cDef.centerLat, cDef.centerLng];
    const surgeKm = Math.max(0.5, Math.min(100, parseFloat(state.cycloneSurgeKm) || 12));
    const coreFrac = CYCLONE_CORE_FRACTIONS_JS[state.cycloneSeverity] || 1.0;
    const radiusMeters = surgeKm * 1000.0; // True WGS84 geodesic km -> meters
    const coreMeters = radiusMeters * coreFrac;
    const sevColor = state.cycloneSeverity === 'cat1' ? '#f59e0b' : (state.cycloneSeverity === 'cat3' ? '#fb7185' : '#ef4444');

    state.cycloneLayer = L.layerGroup([
      L.circle(center, {
        radius: radiusMeters,
        color: sevColor,
        weight: 2,
        dashArray: '6, 5',
        fillColor: sevColor,
        fillOpacity: 0.12,
        interactive: false
      }),
      L.circle(center, {
        radius: coreMeters,
        color: '#f43f5e',
        weight: 1.5,
        fillColor: '#f43f5e',
        fillOpacity: 0.15,
        interactive: false
      })
    ]).addTo(state.leafletMap);
    if (legendEl) legendEl.textContent = `🌀 Surge Zone (${surgeKm}km • Core ${(surgeKm * coreFrac).toFixed(1)}km)`;
  } else {
    if (legendEl) legendEl.textContent = state.activeScenario === 'grid_trip' ? '⚡ Grid Instability Zone' : '🛡 Baseline Nominal';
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

window.selectRegion = async function(regionId) {
  state.activeRegion = regionId;
  state.selectedAssetId = null;

  const selector = document.getElementById('regionSelector');
  if (selector) selector.value = regionId;

  if (regionId !== 'custom') {
    state.searchCenter = null;
    const optCustom = document.getElementById('optCustomRegion');
    if (optCustom) optCustom.classList.add('hidden');
  }

  const content = document.getElementById('inspectorContent');
  if (content) {
    content.innerHTML = '<div id="assetInspector" class="p-4 text-xs text-slate-400">Select an asset from the map, graph, or inventory list to inspect telemetry.</div>';
  }

  // Recalculate simulation state and re-frame the selected region
  await fetchSimulationState();
  fitMapToAssets();

  const markerCount = Object.keys(state.mapMarkers).length;
  if (markerCount === 0) {
    showToast('No demonstration assets in selected bounding area.', 'warning');
  } else {
    showToast(`Region switched: ${regionId.toUpperCase()} (${markerCount} simulated assets).`, 'success');
  }
};

// ============================================================================
// SIMULATION ENGINE (DUAL-MODE FASTAPI / CLIENT FALLBACK)
// ============================================================================
function isAccessDependencyType(depType, serviceClass = null) {
  if (serviceClass && String(serviceClass).trim().toUpperCase() === 'ACCESS') return true;
  const d = (depType || '').toLowerCase();
  return d.includes('access') || d.includes('ambulance') || d.includes('repair crew') || d.includes('corridor');
}

const DEFAULT_CASCADE_CONFIG = {
  classAggregation: {
    PWR: 'redundant_or',
    WTR: 'redundant_or',
    TEL: 'redundant_or',
    ACCESS: 'redundant_or',
    UTILITY: 'redundant_or'
  },
  backupProtectedClasses: new Set(['PWR', 'WTR', 'TEL', 'UTILITY']),
  backupCapacityFloor: 0.50,
  bypassCapacityFloor: 0.75,
  redundantMarginCap: 0.95,
  accessImpactFactor: 0.15,
  propagateAccessDegradation: false,
  disruptionThresholdPct: 0.5
};

function clamp01(val) {
  const n = Number(val);
  if (!Number.isFinite(n)) return 0.0;
  return Math.max(0.0, Math.min(1.0, n));
}

function roundHalfEven1(val) {
  // Matches Python IEEE 754 round(val, 1) (round-half-to-even) to eliminate 0.1% client/server float drift
  const scaled = val * 10;
  const fl = Math.floor(scaled);
  if (Math.abs((scaled - fl) - 0.5) < 1e-9) {
    return (fl % 2 === 0 ? fl : fl + 1) / 10;
  }
  return Math.round(scaled) / 10;
}

function classifyEdgeServiceClass(edge, fromAsset = null) {
  const explicit = edge && edge.service_class ? String(edge.service_class).trim().toUpperCase() : '';
  if (['PWR', 'WTR', 'TEL', 'ACCESS', 'UTILITY'].includes(explicit)) return explicit;
  const depType = (edge && (edge.dependency_type || edge.type)) || '';
  if (isAccessDependencyType(depType)) return 'ACCESS';
  const sec = fromAsset && fromAsset.sector ? String(fromAsset.sector).trim().toUpperCase() : '';
  if (['PWR', 'WTR', 'TEL'].includes(sec)) return sec;
  const d = depType.toLowerCase();
  if (/power|feeder|hvdc|voltage|grid|66kv|microgrid/.test(d)) return 'PWR';
  if (/water|pump|conduit|pipeline|intake|potable|dialysis|cooling/.test(d)) return 'WTR';
  if (/fiber|telecom|telemetry|dispatch|comms|cell|mast/.test(d)) return 'TEL';
  return 'UTILITY';
}

function evaluateClassRawAvailability(edges, prevAvail, mode, redundantMarginCap) {
  const impairedIds = edges
    .filter(e => (prevAvail[e.fromId] !== undefined ? prevAvail[e.fromId] : 1.0) < 0.9999)
    .map(e => e.fromId)
    .sort();
  if (impairedIds.length === 0) return { rawAvail: 1.0, impairedIds: [] };

  if (edges.length === 1 || mode === 'all_required_and') {
    const retained = edges.map(e => 1.0 - clamp01(e.weight) * (1.0 - clamp01(prevAvail[e.fromId] ?? 1.0)));
    return { rawAvail: clamp01(Math.min(...retained)), impairedIds };
  }

  const delivered = edges.map(e => clamp01(e.weight) * clamp01(prevAvail[e.fromId] ?? 1.0));
  const bestFeed = Math.max(...delivered);
  if (bestFeed <= 0.0) return { rawAvail: 0.0, impairedIds };
  return { rawAvail: clamp01(Math.min(redundantMarginCap, bestFeed)), impairedIds };
}

// Canonical EPSG:4326 synthetic hazard geometries shared 1:1 with app/core/spatial_hazard.py
const DEFAULT_FLOOD_ZONES_JS = {
  bhimavaram: {
    geometry: {
      type: 'Polygon',
      coordinates: [[[81.452, 16.602], [81.498, 16.600], [81.495, 16.548], [81.455, 16.548], [81.452, 16.602]]]
    }
  },
  palakollu: {
    geometry: {
      type: 'Polygon',
      coordinates: [[[81.720, 16.536], [81.7255, 16.536], [81.7255, 16.524], [81.720, 16.524], [81.720, 16.536]]]
    }
  }
};

const DEFAULT_CYCLONE_PARAMS_JS = {
  bhimavaram: { centerLat: 16.446, centerLng: 81.588 },
  palakollu: { centerLat: 16.462, centerLng: 81.780 }
};

const CYCLONE_CORE_FRACTIONS_JS = { cat1: 0.65, cat3: 0.85, cat4: 1.00 };

function haversineDistanceMetersJS(lat1, lng1, lat2, lng2) {
  const R = 6371000.0;
  const rad = d => (d * Math.PI) / 180.0;
  const p1 = rad(lat1);
  const p2 = rad(lat2);
  const dp = rad(lat2 - lat1);
  const dl = rad(lng2 - lng1);
  const a = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * (Math.sin(dl / 2) ** 2);
  return 2.0 * R * Math.atan2(Math.sqrt(a), Math.sqrt(Math.max(0.0, 1.0 - a)));
}

function pointOnSegmentJS(px, py, ax, ay, bx, by, eps = 1e-11) {
  const segLen = Math.hypot(bx - ax, by - ay);
  const orient = (bx - ax) * (py - ay) - (by - ay) * (px - ax);
  if (Math.abs(orient) > eps * Math.max(1.0, segLen)) return false;
  return (
    Math.min(ax, bx) - eps <= px && px <= Math.max(ax, bx) + eps &&
    Math.min(ay, by) - eps <= py && py <= Math.max(ay, by) + eps
  );
}

function pointInRingStatusJS(lng, lat, ring) {
  for (let i = 0; i < ring.length - 1; i++) {
    if (pointOnSegmentJS(lng, lat, ring[i][0], ring[i][1], ring[i + 1][0], ring[i + 1][1])) return 'BOUNDARY';
  }
  let inside = false;
  for (let i = 0; i < ring.length - 1; i++) {
    const [x1, y1] = ring[i];
    const [x2, y2] = ring[i + 1];
    if (((y1 > lat) !== (y2 > lat)) && (lng < ((x2 - x1) * (lat - y1)) / ((y2 - y1) || 1e-15) + x1)) {
      inside = !inside;
    }
  }
  return inside ? 'INSIDE' : 'OUTSIDE';
}

function pointIntersectsGeoJSONJS(lat, lng, geomOrFeature) {
  if (!geomOrFeature) return false;
  if (geomOrFeature.type === 'FeatureCollection') {
    return (geomOrFeature.features || []).some(f => pointIntersectsGeoJSONJS(lat, lng, f));
  }
  if (geomOrFeature.type === 'Feature') return pointIntersectsGeoJSONJS(lat, lng, geomOrFeature.geometry);
  if (geomOrFeature.type === 'Polygon') {
    const rings = geomOrFeature.coordinates || [];
    if (!rings.length) return false;
    const outer = pointInRingStatusJS(lng, lat, rings[0]);
    if (outer === 'OUTSIDE') return false;
    if (outer === 'BOUNDARY') return true;
    for (let h = 1; h < rings.length; h++) {
      const hs = pointInRingStatusJS(lng, lat, rings[h]);
      if (hs === 'INSIDE') return false;
      if (hs === 'BOUNDARY') return true;
    }
    return true;
  }
  if (geomOrFeature.type === 'MultiPolygon') {
    return (geomOrFeature.coordinates || []).some(poly => pointIntersectsGeoJSONJS(lat, lng, { type: 'Polygon', coordinates: poly }));
  }
  return false;
}

function resolveSpatialHazardExposureJS(scenarioId, assets, region, cycloneSeverity, surgeKm, options = {}) {
  const reg = (region || 'bhimavaram').toLowerCase();
  const scen = (scenarioId || 'flood').toLowerCase();
  const sev = (cycloneSeverity || 'cat4').toLowerCase();
  const surge = Math.max(0.5, Math.min(100.0, parseFloat(surgeKm) || 12.0));
  const exposureOnly = Boolean(options.exposureOnly);
  const perAsset = {};
  assets.forEach(a => {
    perAsset[a.id] = { hazard_exposed: false, exposure_status: 'unexposed', hazard_distance_m: null, damage_basis: 'nominal' };
  });

  if (reg === 'empty' || assets.length === 0 || scen === 'normal') {
    return { shocks: [], perAsset };
  }

  let activePoly = options.hazardGeoJson || null;
  if (!activePoly && scen === 'flood') {
    if (reg === 'all') {
      activePoly = { type: 'FeatureCollection', features: Object.values(DEFAULT_FLOOD_ZONES_JS).map(z => ({ type: 'Feature', geometry: z.geometry })) };
    } else if (DEFAULT_FLOOD_ZONES_JS[reg]) {
      activePoly = DEFAULT_FLOOD_ZONES_JS[reg].geometry;
    }
  }

  if (activePoly) {
    const shocks = [];
    assets.forEach(a => {
      if (pointIntersectsGeoJSONJS(a.lat, a.lng, activePoly)) {
        perAsset[a.id] = {
          hazard_exposed: true,
          exposure_status: 'exposed_polygon_interior',
          hazard_distance_m: 0.0,
          damage_basis: exposureOnly ? 'unassessed_exposure_only_no_fragility_curve' : 'spatial_polygon_exposure_synthetic_tabletop'
        };
        if (!exposureOnly) shocks.push([a.id, 'Spatially Exposed Inside Flood Inundation Polygon (Synthetic Tabletop Shock)']);
      }
    });
    return { shocks, perAsset };
  }

  if (scen === 'cyclone') {
    const cDef = DEFAULT_CYCLONE_PARAMS_JS[reg] || DEFAULT_CYCLONE_PARAMS_JS.bhimavaram;
    const cLat = options.centerLat !== undefined ? options.centerLat : cDef.centerLat;
    const cLng = options.centerLng !== undefined ? options.centerLng : cDef.centerLng;
    const coreFrac = CYCLONE_CORE_FRACTIONS_JS[sev] !== undefined ? CYCLONE_CORE_FRACTIONS_JS[sev] : 1.0;
    const coreKm = surge * coreFrac;
    const surgeM = surge * 1000.0;
    const coreM = coreKm * 1000.0;
    const shocks = [];

    assets.forEach(a => {
      const distM = roundHalfEven1(haversineDistanceMetersJS(cLat, cLng, a.lat, a.lng));
      const inCore = distM <= coreM;
      if (distM <= surgeM) {
        perAsset[a.id] = {
          hazard_exposed: true,
          exposure_status: inCore ? 'exposed_core' : 'exposed_outer_band',
          hazard_distance_m: distM,
          damage_basis: exposureOnly
            ? 'unassessed_exposure_only_no_fragility_curve'
            : (inCore ? 'spatial_cyclone_core_synthetic_tabletop' : 'exposed_outer_band_no_direct_shock')
        };
        if (inCore && !exposureOnly) {
          shocks.push([a.id, `Cyclone ${sev.toUpperCase()} Radial Core Exposure (${(distM / 1000).toFixed(2)} km <= ${coreKm.toFixed(2)} km)`]);
        }
      } else {
        perAsset[a.id].hazard_distance_m = distM;
      }
    });
    return { shocks, perAsset };
  }

  if (scen === 'grid_trip') {
    const tripId = reg === 'palakollu' ? 'pwr-pk-1' : 'pwr-3';
    const shocks = [];
    if (!exposureOnly && assets.some(a => a.id === tripId)) {
      perAsset[tripId] = {
        hazard_exposed: false,
        exposure_status: 'grid_trip_source',
        hazard_distance_m: null,
        damage_basis: 'generation_trip_baseline_fault'
      };
      shocks.push([tripId, 'Baseload Electrical Generation Trip Fault']);
    }
    return { shocks, perAsset };
  }

  return { shocks: [], perAsset };
}

/**
 * Computes shoelace signed area and area-weighted centroid [lng, lat] for a closed ring.
 * Matches Python app/core/spatial_hazard.py (_ring_signed_area / _polygon_area_centroid).
 */
function ringSignedAreaJS(ring) {
  let area = 0.0;
  for (let i = 0; i < ring.length - 1; i++) {
    const x1 = Number(ring[i][0]);
    const y1 = Number(ring[i][1]);
    const x2 = Number(ring[i + 1][0]);
    const y2 = Number(ring[i + 1][1]);
    area += (x1 * y2) - (x2 * y1);
  }
  return 0.5 * area;
}

function polygonAreaCentroidJS(ring) {
  let area6 = 0.0;
  let cx = 0.0;
  let cy = 0.0;
  for (let i = 0; i < ring.length - 1; i++) {
    const x0 = Number(ring[i][0]);
    const y0 = Number(ring[i][1]);
    const x1 = Number(ring[i + 1][0]);
    const y1 = Number(ring[i + 1][1]);
    const cross = (x0 * y1) - (x1 * y0);
    area6 += cross;
    cx += (x0 + x1) * cross;
    cy += (y0 + y1) * cross;
  }
  if (Math.abs(area6) <= 1e-14) return null;
  const factor = 1.0 / (3.0 * area6);
  return [cx * factor, cy * factor];
}

function polygonInteriorPointOnSurfaceJS(rings) {
  if (!rings || !rings.length || !rings[0].length) return [null, null];
  const outer = rings[0];
  const cent = polygonAreaCentroidJS(outer);
  if (cent) {
    const [cx, cy] = cent;
    if (
      pointInRingStatusJS(cx, cy, outer) === 'INSIDE' &&
      !rings.slice(1).some(h => pointInRingStatusJS(cx, cy, h) === 'INSIDE')
    ) {
      return [cy, cx]; // [lat, lng]
    }
  }

  // Scanline bisection at horizontal mid-latitudes (identical to Python _polygon_interior_point_on_surface)
  const ysSet = new Set(outer.map(p => Number(p[1])));
  const ys = Array.from(ysSet).sort((a, b) => a - b);
  const midYs = [];
  if (ys.length >= 2) {
    midYs.push(0.5 * (ys[0] + ys[ys.length - 1]));
    for (let i = 0; i < ys.length - 1; i++) {
      if (ys[i + 1] - ys[i] > 1e-12) {
        midYs.push(0.5 * (ys[i] + ys[i + 1]));
      }
    }
  }

  let bestSpan = -1.0;
  let bestPt = null;
  const polyObj = { type: 'Polygon', coordinates: rings };

  for (let mIdx = 0; mIdx < midYs.length; mIdx++) {
    const y = midYs[mIdx];
    const xsCross = [];
    rings.forEach(ring => {
      for (let i = 0; i < ring.length - 1; i++) {
        const x1 = Number(ring[i][0]);
        const y1 = Number(ring[i][1]);
        const x2 = Number(ring[i + 1][0]);
        const y2 = Number(ring[i + 1][1]);
        if ((y1 <= y && y < y2) || (y2 <= y && y < y1)) {
          const xInt = x1 + ((y - y1) * (x2 - x1)) / (y2 - y1);
          xsCross.push(xInt);
        }
      }
    });
    xsCross.sort((a, b) => a - b);
    for (let k = 0; k < xsCross.length - 1; k += 2) {
      const span = xsCross[k + 1] - xsCross[k];
      if (span > bestSpan) {
        const xMid = 0.5 * (xsCross[k] + xsCross[k + 1]);
        if (pointIntersectsGeoJSONJS(y, xMid, polyObj)) {
          bestSpan = span;
          bestPt = [y, xMid];
        }
      }
    }
    if (bestPt && bestSpan > 0 && mIdx === 0) break;
  }

  if (bestPt) return bestPt;
  return [Number(outer[0][1]), Number(outer[0][0])];
}

function representativePointOnSurfaceJS(geom) {
  if (!geom || !geom.coordinates) return [null, null, geom ? geom.type || '' : ''];
  const gtype = geom.type || '';
  const coords = geom.coordinates;
  if (gtype === 'Point') return [Number(coords[1]), Number(coords[0]), gtype];
  if (gtype === 'Polygon') {
    const [lat, lng] = polygonInteriorPointOnSurfaceJS(coords);
    return [lat, lng, gtype];
  }
  if (gtype === 'MultiPolygon') {
    let bestArea = -1.0;
    let bestRings = coords[0];
    coords.forEach(polyRings => {
      if (polyRings && polyRings[0]) {
        const area = Math.abs(ringSignedAreaJS(polyRings[0]));
        if (area > bestArea) {
          bestArea = area;
          bestRings = polyRings;
        }
      }
    });
    const [lat, lng] = polygonInteriorPointOnSurfaceJS(bestRings);
    return [lat, lng, gtype];
  }
  return [null, null, gtype];
}

/**
 * Uniformly scales a WGS84 Polygon, MultiPolygon, Feature, or FeatureCollection
 * around each component polygon's ST_PointOnSurface equivalent, preserving holes, vertex order, and closure.
 */
function scaleGeoJsonPolygonJS(geom, scaleFactor) {
  if (!geom || Math.abs(scaleFactor - 1.0) <= 1e-9) return geom;

  function scaleSinglePolygonRings(rings) {
    const [clat, clng] = polygonInteriorPointOnSurfaceJS(rings);
    if (clat === null || clng === null) return JSON.parse(JSON.stringify(rings));
    return rings.map(ring => {
      const out = ring.map(pt => [
        Math.round(Math.max(-180, Math.min(180, clng + scaleFactor * (Number(pt[0]) - clng))) * 1e6) / 1e6,
        Math.round(Math.max(-90, Math.min(90, clat + scaleFactor * (Number(pt[1]) - clat))) * 1e6) / 1e6
      ]);
      if (out.length > 0 && (out[0][0] !== out[out.length - 1][0] || out[0][1] !== out[out.length - 1][1])) {
        out[out.length - 1] = [...out[0]];
      }
      return out;
    });
  }

  const g = JSON.parse(JSON.stringify(geom));
  if (g.type === 'Feature') {
    g.geometry = scaleGeoJsonPolygonJS(g.geometry || {}, scaleFactor);
    return g;
  }
  if (g.type === 'FeatureCollection') {
    g.features = (g.features || []).map(f => scaleGeoJsonPolygonJS(f, scaleFactor));
    return g;
  }
  if (g.type === 'Polygon') {
    g.coordinates = scaleSinglePolygonRings(g.coordinates || []);
  } else if (g.type === 'MultiPolygon') {
    g.coordinates = (g.coordinates || []).map(poly => scaleSinglePolygonRings(poly));
  }
  return g;
}

/**
 * Pure simulation evaluator across an arbitrary time hour (used both live and for analytics/sensitivity curves).
 */
function evaluateScenarioSnapshot(timeHour, customConfig = null) {
  const cfg = customConfig ? { ...DEFAULT_CASCADE_CONFIG, ...customConfig } : DEFAULT_CASCADE_CONFIG;
  const clampedHour = Math.max(0, Math.min(24, parseInt(timeHour || 0, 10)));

  const simAssets = JSON.parse(JSON.stringify(INITIAL_ASSETS));
  if (state.customIncidents && state.customIncidents.length > 0) {
    state.customIncidents.forEach(inc => {
      if (!simAssets.some(a => a.id === inc.id)) {
        simAssets.push(JSON.parse(JSON.stringify(inc)));
      }
    });
  }
  simAssets.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));

  if (customConfig) {
    simAssets.forEach(a => {
      if (customConfig.assetCriticalityFactor !== undefined) {
        a.criticality = Math.max(1, Math.min(5, Math.round((a.criticality || 3) * customConfig.assetCriticalityFactor)));
      }
      if (customConfig.backupDurationFactor !== undefined) {
        const cap = Math.max(0, parseInt(a.backup_cap_hours || 0, 10));
        a.backup_cap_hours = Math.max(0, Math.min(72, Math.round(cap * customConfig.backupDurationFactor)));
      }
      if (customConfig.repairDurationFactor !== undefined) {
        const dur = Math.max(1, parseInt(a.repair_time_hrs || 4, 10));
        a.repair_time_hrs = Math.max(1, Math.min(72, Math.round(dur * customConfig.repairDurationFactor)));
      }
      if (customConfig.repairCostFactor !== undefined) {
        const cost = Math.max(1, parseInt(a.repair_cost || 20, 10));
        a.repair_cost = Math.max(1, Math.min(10000, Math.round(cost * customConfig.repairCostFactor)));
      }
    });
  }

  const assetById = {};
  simAssets.forEach(a => { assetById[a.id] = a; });

  const simEdges = JSON.parse(JSON.stringify(INITIAL_EDGES));
  if (customConfig && customConfig.edgeWeightFactor !== undefined) {
    simEdges.forEach(e => {
      const baseW = e.weight !== undefined ? e.weight : 1.0;
      e.weight = Math.max(0.1, Math.min(1.0, Math.round(baseW * customConfig.edgeWeightFactor * 10000) / 10000));
    });
  }
  const regionFilter = (state.activeRegion && state.activeRegion !== 'all') ? state.activeRegion : null;
  const assetsInScope = regionFilter
    ? simAssets.filter(a => a.region === regionFilter)
    : simAssets;
  const scopeIdSet = new Set(assetsInScope.map(a => a.id));

  const incomingByNode = {};
  assetsInScope.forEach(a => { incomingByNode[a.id] = {}; });
  simEdges.forEach(e => {
    const u = e.from_asset_id || e.from;
    const v = e.to_asset_id || e.to;
    if (!scopeIdSet.has(u) || !scopeIdSet.has(v)) return;
    const sclass = classifyEdgeServiceClass(e, assetById[u]);
    e.service_class = sclass;
    if (!incomingByNode[v][sclass]) incomingByNode[v][sclass] = [];
    incomingByNode[v][sclass].push({ fromId: u, weight: clamp01(e.weight !== undefined ? e.weight : 1.0) });
  });
  Object.values(incomingByNode).forEach(grouped => {
    Object.values(grouped).forEach(list => list.sort((x, y) => (x.fromId < y.fromId ? -1 : x.fromId > y.fromId ? 1 : 0)));
  });

  let hazardGeo = customConfig?.hazardGeoJson || null;
  if (customConfig?.floodScaleFactor !== undefined && state.activeScenario === 'flood') {
    const fDef = DEFAULT_FLOOD_ZONES_JS[(state.activeRegion || 'bhimavaram').toLowerCase()];
    const basePoly = hazardGeo || (fDef ? fDef.geometry : null);
    if (basePoly) hazardGeo = scaleGeoJsonPolygonJS(basePoly, customConfig.floodScaleFactor);
  }
  const surgeOverride = customConfig?.surgeKmOverride !== undefined
    ? customConfig.surgeKmOverride
    : (parseFloat(state.cycloneSurgeKm) || 12);

  const spatial = resolveSpatialHazardExposureJS(
    state.activeScenario,
    assetsInScope,
    state.activeRegion,
    state.cycloneSeverity,
    surgeOverride,
    {
      hazardGeoJson: hazardGeo,
      exposureOnly: Boolean(customConfig?.exposureOnly)
    }
  );
  const shocks = spatial.shocks;
  const shockMap = new Map(shocks);
  const effectiveRepairedSet = new Set([...state.repairedIds, ...((customConfig && customConfig.extraRepairedIds) || [])]);
  const activeShocks = new Set();

  shocks.forEach(([id]) => {
    if (!effectiveRepairedSet.has(id)) activeShocks.add(id);
  });
  state.manualFaultIds.forEach(id => {
    if (!effectiveRepairedSet.has(id)) activeShocks.add(id);
  });

  // 1. Initialize synchronous double-buffered snapshot state
  let prevState = {};
  assetsInScope.forEach(a => {
    const capHours = Math.max(0, parseInt(a.backup_cap_hours || 0, 10));
    if (activeShocks.has(a.id)) {
      const reason = shockMap.get(a.id) || 'Manual Operator Fault Injection';
      prevState[a.id] = {
        status: 'disrupted',
        operational_capacity: 0.0,
        utility_avail: 0.0,
        backup_hours_left: 0,
        failure_reason: reason,
        dependency_chain: [a.id],
        access_blocked_by: []
      };
    } else {
      prevState[a.id] = {
        status: 'operational',
        operational_capacity: 100.0,
        utility_avail: 1.0,
        backup_hours_left: capHours,
        failure_reason: null,
        dependency_chain: [],
        access_blocked_by: []
      };
    }
  });

  // 2. Double-buffered fixed-point convergence passes (preserves valid cyclic feedback)
  const maxIters = Math.max(30, assetsInScope.length + 5);
  for (let it = 0; it < maxIters; it++) {
    const prevUtilMap = {};
    const prevCapMap = {};
    assetsInScope.forEach(a => {
      const st = prevState[a.id];
      prevUtilMap[a.id] = cfg.propagateAccessDegradation ? (st.operational_capacity / 100.0) : st.utility_avail;
      prevCapMap[a.id] = st.operational_capacity / 100.0;
    });

    const nextState = {};
    let changed = false;

    assetsInScope.forEach(asset => {
      const grouped = incomingByNode[asset.id];
      const accessEdges = grouped.ACCESS || [];
      const accessBlocked = accessEdges
        .filter(e => prevState[e.fromId] && prevState[e.fromId].status === 'disrupted')
        .map(e => e.fromId)
        .sort();

      if (activeShocks.has(asset.id)) {
        const prevShock = prevState[asset.id];
        const prevAccessJson = JSON.stringify(prevShock.access_blocked_by);
        const curAccessJson = JSON.stringify(accessBlocked);
        if (prevAccessJson !== curAccessJson) changed = true;
        nextState[asset.id] = { ...prevShock, access_blocked_by: accessBlocked };
        return;
      }

      const capHours = Math.max(0, parseInt(asset.backup_cap_hours || 0, 10));
      const hoursLeft = Math.max(0, capHours - clampedHour);

      if (Object.keys(grouped).length === 0) {
        nextState[asset.id] = {
          status: 'operational',
          operational_capacity: 100.0,
          utility_avail: 1.0,
          backup_hours_left: capHours,
          failure_reason: null,
          dependency_chain: [],
          access_blocked_by: []
        };
        return;
      }

      let accessFactor = 1.0;
      let accessImpaired = [];
      if (accessEdges.length > 0) {
        const accRes = evaluateClassRawAvailability(
          accessEdges,
          prevCapMap,
          cfg.classAggregation.ACCESS || 'redundant_or',
          cfg.redundantMarginCap
        );
        accessImpaired = accRes.impairedIds;
        if (accessImpaired.length > 0) {
          accessFactor = 1.0 - clamp01(cfg.accessImpactFactor) * (1.0 - accRes.rawAvail);
        }
      }

      const utilClasses = Object.keys(grouped).filter(c => c !== 'ACCESS').sort();
      const classResults = {};
      const impairedSources = [];
      let usedBackup = false;
      let usedBypass = false;
      let limitingClass = null;
      let limitingRaw = 1.0;

      utilClasses.forEach(sclass => {
        const aggMode = cfg.classAggregation[sclass] || 'redundant_or';
        const res = evaluateClassRawAvailability(grouped[sclass], prevUtilMap, aggMode, cfg.redundantMarginCap);
        if (res.impairedIds.length > 0) impairedSources.push(...res.impairedIds);

        let effAvail = res.rawAvail;
        if (res.rawAvail < 0.9999) {
          if (res.rawAvail < limitingRaw) {
            limitingRaw = res.rawAvail;
            limitingClass = sclass;
          }
          if (hoursLeft > 0 && cfg.backupProtectedClasses.has(sclass) && res.rawAvail < cfg.backupCapacityFloor - 1e-9) {
            effAvail = Math.max(res.rawAvail, cfg.backupCapacityFloor);
            usedBackup = true;
          } else if (effectiveRepairedSet.has(asset.id) && res.rawAvail < cfg.bypassCapacityFloor - 1e-9) {
            effAvail = Math.max(res.rawAvail, cfg.bypassCapacityFloor);
            usedBypass = true;
          }
        }
        classResults[sclass] = effAvail;
      });

      const utilVals = Object.values(classResults);
      const utilityAvail = utilVals.length > 0 ? Math.min(...utilVals) : 1.0;
      let combinedCap = roundHalfEven1(Math.max(0.0, Math.min(100.0, utilityAvail * accessFactor * 100.0)));

      const uniqueUtilImp = Array.from(new Set(impairedSources)).sort();
      const allImp = Array.from(new Set([...uniqueUtilImp, ...accessImpaired])).sort();
      const chainSet = new Set(allImp);
      allImp.forEach(p => {
        (prevState[p]?.dependency_chain || []).forEach(c => chainSet.add(c));
      });
      let chain = Array.from(chainSet).sort();

      let newStatus = 'operational';
      let reason = null;
      const impNames = uniqueUtilImp.map(p => (assetById[p] ? assetById[p].name : p));

      if (combinedCap <= cfg.disruptionThresholdPct) {
        combinedCap = 0.0;
        newStatus = 'disrupted';
        reason = `Cascading ${limitingClass || 'utility'} outage: lost upstream ${impNames.slice(0, 2).join(', ')}${capHours > 0 && hoursLeft === 0 ? ' (backup depleted)' : ''}`;
      } else if (usedBypass) {
        newStatus = 'degraded';
        reason = `Emergency bypass active post-repair; upstream ${impNames.slice(0, 2).join(', ')} still impaired`;
      } else if (usedBackup) {
        newStatus = 'at_risk';
        reason = `Running on backup reserve (${hoursLeft}h left); lost ${limitingClass || 'utility'} feed from ${impNames.slice(0, 2).join(', ')}`;
      } else if (combinedCap < 99.95) {
        newStatus = 'degraded';
        if (uniqueUtilImp.length === 0 && accessImpaired.length > 0) {
          const bridgeNames = accessImpaired.map(p => (assetById[p] ? assetById[p].name : p));
          reason = `Logistics / Crew Access Restricted: ${bridgeNames[0]} blocked`;
        } else if (limitingClass && (grouped[limitingClass] || []).length > 1 && limitingRaw > 0.0) {
          reason = `Redundant ${limitingClass} operation (${Math.round(combinedCap)}%): lost ${impNames[0]}; operating on weighted secondary feed`;
        } else {
          reason = `Upstream ${limitingClass || 'utility'} degradation / weighted partial loss (${Math.round(combinedCap)}%)`;
        }
      } else {
        combinedCap = 100.0;
        newStatus = 'operational';
        reason = null;
        chain = [];
      }

      const cand = {
        status: newStatus,
        operational_capacity: combinedCap,
        utility_avail: utilityAvail,
        backup_hours_left: hoursLeft,
        failure_reason: reason,
        dependency_chain: chain,
        access_blocked_by: accessBlocked
      };

      const prev = prevState[asset.id];
      if (
        !prev ||
        prev.status !== cand.status ||
        prev.operational_capacity !== cand.operational_capacity ||
        prev.failure_reason !== cand.failure_reason ||
        JSON.stringify(prev.access_blocked_by) !== JSON.stringify(cand.access_blocked_by) ||
        JSON.stringify(prev.dependency_chain) !== JSON.stringify(cand.dependency_chain)
      ) {
        changed = true;
      }
      nextState[asset.id] = cand;
    });

    prevState = nextState;
    if (!changed) break;
  }

  simAssets.forEach(a => {
    const st = prevState[a.id];
    const exp = spatial.perAsset[a.id] || {};
    a.hazard_exposed = Boolean(exp.hazard_exposed);
    a.exposure_status = exp.exposure_status || 'unexposed';
    a.hazard_distance_m = exp.hazard_distance_m !== undefined ? exp.hazard_distance_m : null;
    a.damage_basis = exp.damage_basis || (state.manualFaultIds.has(a.id) && !state.repairedIds.has(a.id) ? 'manual_fault' : 'nominal');
    if (st) {
      a.status = st.status;
      a.operational_capacity = st.operational_capacity;
      a.backup_hours_left = st.backup_hours_left;
      a.access_blocked_by = st.access_blocked_by;
      a.dependency_chain = st.dependency_chain;
      if (st.failure_reason) a.failure_reason = st.failure_reason;
      else delete a.failure_reason;
    } else {
      a.status = 'operational';
      a.operational_capacity = 100.0;
      a.backup_hours_left = a.backup_cap_hours || 0;
      a.access_blocked_by = [];
      a.dependency_chain = [];
      delete a.failure_reason;
    }
  });

  return { assets: simAssets, edges: simEdges };
}

async function fetchWithRetryOnce(url, options) {
  try {
    return await fetch(url, options);
  } catch (err) {
    await new Promise(resolve => setTimeout(resolve, 350));
    return await fetch(url, options);
  }
}

async function fetchSimulationState() {
  const descEl = document.getElementById('scenarioDescriptionBanner');

  if (state.apiAvailable) {
    try {
      const res = await fetchWithRetryOnce(`${API_PREFIX}/simulation/run`, {
        method: 'POST',
        headers: getApiHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          scenario_id: state.activeScenario,
          region: state.activeRegion,
          time_hour: state.simTime,
          manual_fault_ids: Array.from(state.manualFaultIds),
          repaired_ids: Array.from(state.repairedIds),
          custom_incidents: state.customIncidents,
          cyclone_severity: state.cycloneSeverity,
          surge_radius_km: state.cycloneSurgeKm
        })
      });

      if (res.ok) {
        const data = await res.json();
        state.assets = data.assets;
        state.edges = data.edges;
        if (descEl) descEl.textContent = `Active Hazard: ${data.scenario_name}. Cascade status at T+${data.sim_time_hour}h.`;
        updateTopMetrics(data);
        renderMapMarkers();
        if (state.activeTab === 'graph') renderGraph();
        renderAssetInventoryTable();
        await fetchOptimizationPlan();
        updateAnalyticsCharts();
        updateWorkflowView();
        if (state.selectedAssetId) selectAndInspectAsset(state.selectedAssetId, false);
        return;
      }
    } catch (e) {
      let healthAlive = false;
      try {
        const h = await fetch(`${API_ORIGIN}/api/health`);
        healthAlive = h.ok;
      } catch (_) {}
      if (!healthAlive) {
        console.warn('Backend API unreachable; switching seamlessly to internal deterministic simulation engine.', e);
        state.apiAvailable = false;
      } else {
        console.warn('Transient simulation connection drop; retaining API mode and evaluating local snapshot.', e);
      }
    }
  }

  runLocalSimulation();
}

function runLocalSimulation() {
  const snapshot = evaluateScenarioSnapshot(state.simTime);
  state.assets = snapshot.assets;
  state.edges = snapshot.edges;

  const descEl = document.getElementById('scenarioDescriptionBanner');
  const windSpeedLabel = state.cycloneSeverity === 'cat1' ? '120 km/h' : (state.cycloneSeverity === 'cat3' ? '165 km/h' : '215 km/h');
  const windBadgeEl = document.getElementById('cycloneWindBadge');
  if (windBadgeEl) windBadgeEl.textContent = `● ${windSpeedLabel} Wind Shear`;

  if (descEl) {
    if (state.activeRegion === 'empty') {
      descEl.textContent = 'Diagnostic Mode: No demonstration assets mapped in Kaza test area.';
    } else if (state.activeScenario === 'flood') {
      descEl.textContent = `Active Hazard: Severe 100-Year Riverine Flood (${state.activeRegion.toUpperCase()}). Primary substation flooded, triggering water & hospital cascades at T+${state.simTime}h.`;
    } else if (state.activeScenario === 'cyclone') {
      descEl.textContent = `Active Hazard: Severe Coastal Cyclone (${state.cycloneSeverity.toUpperCase()} • ${windSpeedLabel} winds, ${state.cycloneSurgeKm}km surge). Feeder sheared & arterial bridge blocked.`;
    } else if (state.activeScenario === 'grid_trip') {
      descEl.textContent = 'Active Hazard: Baseload Thermal Plant Trip. Sudden generation loss causes regional voltage collapse and load shedding.';
    } else {
      descEl.textContent = 'System Status: All municipal critical infrastructure operating under nominal baseline parameters.';
    }
  }

  updateTopMetrics();
  renderMapMarkers();
  if (state.activeTab === 'graph') renderGraph();
  renderAssetInventoryTable();
  runLocalOptimization();
  updateAnalyticsCharts();
  updateWorkflowView();
  if (state.selectedAssetId) selectAndInspectAsset(state.selectedAssetId, false);
}

// ============================================================================
// RECOVERY OPTIMIZATION & MULTI-RESOURCE MANAGEMENT
// ============================================================================
async function fetchOptimizationPlan() {
  const engineTag = document.getElementById('optimizerEngineTag');

  if (state.apiAvailable && state.customIncidents.length === 0) {
    try {
      const faultParam = encodeURIComponent(Array.from(state.manualFaultIds).join(','));
      const repParam = encodeURIComponent(Array.from(state.repairedIds).join(','));
      const r = state.resources;
      const res = await fetchWithRetryOnce(
        `${API_PREFIX}/optimizer/solve?scenario_id=${state.activeScenario}&region=${state.activeRegion}&strategy=${state.activeStrategy}&time_hour=${state.simTime}&cyclone_severity=${state.cycloneSeverity}&surge_radius_km=${state.cycloneSurgeKm}&teams=${r.teams}&techs=${r.techs}&vehicles=${r.vehicles}&heavy=${r.heavy}&pumps=${r.pumps}&generators=${r.generators}&max_shift_hours=${r.max_shift_hours}&fault_ids=${faultParam}&repaired_ids=${repParam}`,
        { method: 'POST', headers: getApiHeaders() }
      );
      if (res.ok) {
        const data = await res.json();
        state.optimizationPlan = data;
        if (engineTag) engineTag.textContent = data.solver_engine;
        renderOptimizationTable(data.actions);
        renderOptimizerResourceSummary(data.allocated_resources, r);
        renderStrategyComparisonTable(data.strategy_comparisons);
        renderResourcePlannerTable(data.actions, data.allocated_resources, r, data.solver_engine);
        updateWorkflowStage5(data.actions);
        updateAPSDMADecisionBrief();
        return;
      }
    } catch (e) {
      console.warn('Optimizer API fallback to local solver.', e);
    }
  }

  runLocalOptimization();
}

function computeNetworkResiliencePctJS(assets) {
  const totalW = assets.reduce((s, a) => s + Math.max(1, a.criticality || 3), 0);
  if (totalW <= 0) return 0.0;
  const weightedH = assets.reduce((s, a) => {
    const cap = Math.max(0.0, Math.min(100.0, a.operational_capacity !== undefined ? a.operational_capacity : 100.0));
    return s + Math.max(1, a.criticality || 3) * (cap / 100.0);
  }, 0.0);
  return roundHalfEven1(Math.max(0.0, Math.min(100.0, (weightedH / totalW) * 100.0)));
}

function scheduleFeasibleTasksJS(scored, feasibleAssetIds, avail, maxShiftHours) {
  const selected = scored.filter(it => feasibleAssetIds.has(it.asset_id));
  if (selected.length === 0) return { windows: {}, makespan: 0 };

  const blockerFreq = {};
  selected.forEach(it => {
    blockerFreq[it.asset_id] = selected.filter(o => (o.access_blockers || []).includes(it.asset_id)).length;
  });
  let remaining = [...selected].sort((a, b) => {
    if (blockerFreq[a.asset_id] !== blockerFreq[b.asset_id]) return blockerFreq[b.asset_id] - blockerFreq[a.asset_id];
    if (a.restoration_score !== b.restoration_score) return b.restoration_score - a.restoration_score;
    if (a.repair_time_hrs !== b.repair_time_hrs) return a.repair_time_hrs - b.repair_time_hrs;
    return a.asset_id < b.asset_id ? -1 : 1;
  });

  const pool = { ...avail };
  let running = [];
  const finished = {};
  let t = 0;
  const limitT = Math.max(maxShiftHours, selected.reduce((s, it) => s + it.repair_time_hrs, 0));

  while ((remaining.length > 0 || running.length > 0) && t <= limitT) {
    const stillRunning = [];
    running.forEach(job => {
      if (job.finish <= t) {
        const it = job.item;
        pool.teams += it.required_teams;
        pool.techs += it.required_techs;
        pool.vehicles += it.required_vehicles;
        pool.heavy += it.required_heavy;
        pool.pumps += it.required_pumps;
        pool.generators += it.required_generators;
      } else {
        stillRunning.push(job);
      }
    });
    running = stillRunning;

    const nextRemaining = [];
    remaining.forEach(item => {
      const blockersInPlan = (item.access_blockers || []).filter(b => feasibleAssetIds.has(b));
      const blockersDone = blockersInPlan.every(b => finished[b] && finished[b][1] <= t);
      const fitsPool = (
        item.required_teams <= pool.teams &&
        item.required_techs <= pool.techs &&
        item.required_vehicles <= pool.vehicles &&
        item.required_heavy <= pool.heavy &&
        item.required_pumps <= pool.pumps &&
        item.required_generators <= pool.generators
      );
      if (blockersDone && fitsPool) {
        const fin = t + item.repair_time_hrs;
        finished[item.asset_id] = [t, fin];
        pool.teams -= item.required_teams;
        pool.techs -= item.required_techs;
        pool.vehicles -= item.required_vehicles;
        pool.heavy -= item.required_heavy;
        pool.pumps -= item.required_pumps;
        pool.generators -= item.required_generators;
        running.push({ item, finish: fin });
      } else {
        nextRemaining.push(item);
      }
    });
    remaining = nextRemaining;
    if (remaining.length === 0 && running.length === 0) break;
    if (running.length > 0) t = Math.min(...running.map(j => j.finish));
    else break;
  }

  const makespan = Object.values(finished).reduce((m, [, fin]) => Math.max(m, fin), 0);
  return { windows: finished, makespan };
}

function evaluateClosedLoopUpliftJS(baseRegionAssets, repairedAssetIds, simOverrides = null) {
  const baseResilience = computeNetworkResiliencePctJS(baseRegionAssets);
  if (!repairedAssetIds || repairedAssetIds.length === 0) {
    return {
      baseline_resilience_pct: baseResilience,
      post_repair_resilience_pct: baseResilience,
      net_resilience_gain_pct: 0.0,
      direct_resilience_gain_pct: 0.0,
      indirect_resilience_gain_pct: 0.0,
      direct_restored_count: 0,
      indirectly_restored_services_count: 0
    };
  }
  const repSet = new Set(repairedAssetIds);
  const afterSnap = evaluateScenarioSnapshot(state.simTime, {
    ...(simOverrides?.customConfig || {}),
    extraRepairedIds: repairedAssetIds
  });
  const afterRegionAssets = state.activeRegion === 'all'
    ? afterSnap.assets
    : afterSnap.assets.filter(a => a.region === state.activeRegion);

  const totalW = baseRegionAssets.reduce((s, a) => s + Math.max(1, a.criticality || 3), 0) || 1;
  const baseCaps = {};
  baseRegionAssets.forEach(a => { baseCaps[a.id] = a.operational_capacity !== undefined ? a.operational_capacity : 100.0; });
  const afterCaps = {};
  afterRegionAssets.forEach(a => { afterCaps[a.id] = a.operational_capacity !== undefined ? a.operational_capacity : 100.0; });

  let directWDelta = 0.0;
  let indirectWDelta = 0.0;
  let indirectCnt = 0;

  baseRegionAssets.forEach(a => {
    const w = Math.max(1, a.criticality || 3);
    const deltaCap = (afterCaps[a.id] !== undefined ? afterCaps[a.id] : baseCaps[a.id]) - baseCaps[a.id];
    if (repSet.has(a.id)) {
      directWDelta += w * (deltaCap / 100.0);
    } else {
      indirectWDelta += w * (deltaCap / 100.0);
      if (deltaCap > 0.05) indirectCnt += 1;
    }
  });

  const afterRes = computeNetworkResiliencePctJS(afterRegionAssets);
  return {
    baseline_resilience_pct: baseResilience,
    post_repair_resilience_pct: afterRes,
    net_resilience_gain_pct: roundHalfEven1(afterRes - baseResilience),
    direct_resilience_gain_pct: roundHalfEven1((directWDelta / totalW) * 100.0),
    indirect_resilience_gain_pct: roundHalfEven1((indirectWDelta / totalW) * 100.0),
    direct_restored_count: repairedAssetIds.length,
    indirectly_restored_services_count: indirectCnt
  };
}

function scoreAndAllocateLocalStrategy(candidates, avail, strat, simOverrides = null) {
  const allRegionAssets = simOverrides?.allRegionAssets || state.assets.filter(a => state.activeRegion === 'all' || a.region === state.activeRegion);
  const disruptedIds = new Set(allRegionAssets.filter(a => a.status === 'disrupted').map(a => a.id));
  const maxShiftHours = Math.max(1, parseInt(avail.max_shift_hours || 24, 10));

  let allocated = { teams: 0, techs: 0, vehicles: 0, heavy: 0, pumps: 0, generators: 0 };

  const scored = [...candidates].sort((x, y) => (x.id < y.id ? -1 : 1)).map(a => {
    const downstream = getDownstreamBeneficiaries(a.id).sort();
    const downstreamCount = downstream.length;
    let downstreamCritSum = 0;
    const downstreamServices = [];
    downstream.forEach(dId => {
      const d = allRegionAssets.find(item => item.id === dId);
      if (d) {
        downstreamCritSum += (d.criticality || 3);
        if (downstreamServices.length < 8) downstreamServices.push(`${d.name} (${d.sector})`);
      }
    });

    const crit = a.criticality || 3;
    const cost = Math.max(1, a.repair_cost || 40);
    const hours = Math.max(1, a.repair_time_hrs || 4);
    const cap = a.operational_capacity !== undefined ? a.operational_capacity : 0;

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

    let reqTeams = 1, reqTechs = 2, reqVehicles = 1, reqHeavy = 0, reqPumps = 0, reqGenerators = 0;
    const nm = (a.name || '').toLowerCase();
    if (a.sector === 'PWR') {
      reqTechs = crit >= 4 ? 3 : 2;
      reqHeavy = crit === 5 ? 1 : 0;
      reqGenerators = crit >= 4 ? 1 : 0;
    } else if (a.sector === 'WTR') {
      reqPumps = 1;
      reqHeavy = (nm.includes('gate') || nm.includes('treatment')) ? 1 : 0;
    } else if (a.sector === 'MED') {
      reqTeams = crit === 5 ? 2 : 1;
      reqGenerators = 1;
    } else if (a.sector === 'TRN') {
      reqTeams = crit >= 4 ? 2 : 1;
      reqHeavy = (nm.includes('bridge') || crit >= 4) ? 1 : 0;
      reqVehicles = nm.includes('depot') ? 2 : 1;
    }

    const accessBlockers = (a.access_blocked_by || []).filter(bId => disruptedIds.has(bId) && bId !== a.id).sort();

    return {
      asset_id: a.id,
      asset_name: a.name,
      sector: a.sector,
      region: a.region,
      criticality: crit,
      lost_capacity_pct: roundHalfEven1(Math.max(0, 100 - cap)),
      direct_lost_capacity_pct: roundHalfEven1(Math.max(0, 100 - cap)),
      restoration_score: roundHalfEven1(score),
      downstream_beneficiaries_count: downstreamCount,
      downstream_services: downstreamServices,
      repair_time_hrs: hours,
      repair_cost: cost,
      cost_efficiency_ratio: Math.round((score / cost) * 100) / 100,
      recommended_action: `Dispatch Restoration Unit to ${a.name}`,
      required_teams: reqTeams,
      required_techs: reqTechs,
      required_vehicles: reqVehicles,
      required_heavy: reqHeavy,
      required_pumps: reqPumps,
      required_generators: reqGenerators,
      access_blockers: accessBlockers,
      priority_rationale: getAssetPriorityRationale(a, downstreamCount, strat, accessBlockers)
    };
  });

  const blockerCounts = {};
  scored.forEach(item => {
    item.access_blockers.forEach(bId => { blockerCounts[bId] = (blockerCounts[bId] || 0) + 1; });
  });

  scored.sort((a, b) => {
    const ba = blockerCounts[a.asset_id] || 0;
    const bb = blockerCounts[b.asset_id] || 0;
    if (ba !== bb) return bb - ba;
    if (a.restoration_score !== b.restoration_score) return b.restoration_score - a.restoration_score;
    return a.asset_id < b.asset_id ? -1 : 1;
  });

  const candidateIds = new Set(scored.map(s => s.asset_id));
  const scheduledIds = new Set();
  const earliestFinish = {};

  scored.forEach(item => {
    const blockerInScope = item.access_blockers.filter(b => candidateIds.has(b));
    const unmetBlocker = blockerInScope.find(b => !scheduledIds.has(b));
    const earliestStart = blockerInScope.reduce((m, b) => Math.max(m, earliestFinish[b] || 0), 0);
    const overShift = (earliestStart + item.repair_time_hrs) > maxShiftHours;
    const canFit = (
      !unmetBlocker &&
      !overShift &&
      item.required_teams <= (avail.teams - allocated.teams) &&
      item.required_techs <= (avail.techs - allocated.techs) &&
      item.required_vehicles <= (avail.vehicles - allocated.vehicles) &&
      item.required_heavy <= (avail.heavy - allocated.heavy) &&
      item.required_pumps <= (avail.pumps - allocated.pumps) &&
      item.required_generators <= (avail.generators - allocated.generators)
    );

    if (canFit) {
      scheduledIds.add(item.asset_id);
      earliestFinish[item.asset_id] = earliestStart + item.repair_time_hrs;
      allocated.teams += item.required_teams;
      allocated.techs += item.required_techs;
      allocated.vehicles += item.required_vehicles;
      allocated.heavy += item.required_heavy;
      allocated.pumps += item.required_pumps;
      allocated.generators += item.required_generators;
    }
  });

  let { windows, makespan } = scheduleFeasibleTasksJS(scored, scheduledIds, avail, maxShiftHours);
  const overflowIds = new Set(
    Array.from(scheduledIds).filter(id => (windows[id] ? windows[id][1] : maxShiftHours + 1) > maxShiftHours)
  );
  if (overflowIds.size > 0) {
    overflowIds.forEach(id => scheduledIds.delete(id));
    allocated = { teams: 0, techs: 0, vehicles: 0, heavy: 0, pumps: 0, generators: 0 };
    scored.forEach(it => {
      if (scheduledIds.has(it.asset_id)) {
        allocated.teams += it.required_teams;
        allocated.techs += it.required_techs;
        allocated.vehicles += it.required_vehicles;
        allocated.heavy += it.required_heavy;
        allocated.pumps += it.required_pumps;
        allocated.generators += it.required_generators;
      }
    });
    const resched = scheduleFeasibleTasksJS(scored, scheduledIds, avail, maxShiftHours);
    windows = resched.windows;
    makespan = resched.makespan;
  }

  scored.forEach(item => {
    const isFeas = scheduledIds.has(item.asset_id);
    item.is_feasible = isFeas;
    if (isFeas) {
      const win = windows[item.asset_id] || [0, item.repair_time_hrs];
      item.scheduled_start_hr = win[0];
      item.scheduled_finish_hr = win[1];
      item.blocked_reason = null;
    } else {
      item.scheduled_start_hr = null;
      item.scheduled_finish_hr = null;
      const unmetBlocker = item.access_blockers.find(b => !scheduledIds.has(b));
      const missing = [];
      if (item.repair_time_hrs > maxShiftHours || overflowIds.has(item.asset_id)) missing.push(`Shift>${maxShiftHours}h`);
      if (item.required_teams > (avail.teams - allocated.teams)) missing.push('Teams');
      if (item.required_techs > (avail.techs - allocated.techs)) missing.push('Techs');
      if (item.required_vehicles > (avail.vehicles - allocated.vehicles)) missing.push('Vehicles');
      if (item.required_heavy > (avail.heavy - allocated.heavy)) missing.push('Heavy Equip');
      if (item.required_pumps > (avail.pumps - allocated.pumps)) missing.push('Pumps');
      if (item.required_generators > (avail.generators - allocated.generators)) missing.push('Generators');

      item.blocked_reason = unmetBlocker
        ? `Access restricted: Clear ${unmetBlocker} first`
        : `Resource limit reached: Missing ${missing.join(', ') || 'Resource Limit'}`;
    }
  });

  scored.sort((a, b) => {
    if (a.is_feasible && !b.is_feasible) return -1;
    if (!a.is_feasible && b.is_feasible) return 1;
    const sa = a.scheduled_start_hr !== null ? a.scheduled_start_hr : 9999;
    const sb = b.scheduled_start_hr !== null ? b.scheduled_start_hr : 9999;
    if (sa !== sb) return sa - sb;
    if (a.restoration_score !== b.restoration_score) return b.restoration_score - a.restoration_score;
    return a.asset_id < b.asset_id ? -1 : 1;
  });
  scored.forEach((item, idx) => { item.priority_rank = idx + 1; });

  const feasible = scored.filter(i => i.is_feasible);
  const uplift = evaluateClosedLoopUpliftJS(allRegionAssets, feasible.map(f => f.asset_id), simOverrides);
  const estCost = feasible.reduce((acc, i) => acc + i.repair_cost, 0);

  return {
    actions: scored,
    allocated,
    feasibleCount: feasible.length,
    gainPct: uplift.net_resilience_gain_pct,
    uplift,
    estHours: makespan,
    estCost
  };
}

function runLocalOptimization() {
  const engineTag = document.getElementById('optimizerEngineTag');
  const solverLabel = 'DigiTwin Greedy Heuristic Knapsack (Suboptimal / Non-Optimal Fallback)';
  if (engineTag) engineTag.textContent = solverLabel;

  const activeRegionAssets = state.assets.filter(a => a.region === state.activeRegion);
  const candidates = activeRegionAssets.filter(a => a.status === 'disrupted' || a.status === 'at_risk' || a.status === 'degraded');

  const strat = state.activeStrategy || 'bottleneck_cascade';
  const avail = { ...state.resources };

  const primary = scoreAndAllocateLocalStrategy(candidates, avail, strat);

  const strategyMeta = [
    ['bottleneck_cascade', 'Cascading Bottleneck Multiplier (Max Systemic Restoration)'],
    ['life_safety', 'Life-Safety & Patient Vulnerability First (ICU / Dialysis / Water)'],
    ['rapid_feasibility', 'Rapid Feasibility (Cost & Time Velocity)'],
    ['balanced', 'Balanced Multi-Criteria Optimization']
  ];

  const comparisons = strategyMeta.map(([sid, sname]) => {
    const simOut = scoreAndAllocateLocalStrategy(candidates, avail, sid);
    const u = simOut.uplift;
    return {
      strategy_id: sid,
      strategy_name: sname,
      restored_assets_count: simOut.feasibleCount,
      direct_restored_count: u.direct_restored_count,
      indirectly_restored_services_count: u.indirectly_restored_services_count,
      baseline_resilience_pct: u.baseline_resilience_pct,
      post_repair_resilience_pct: u.post_repair_resilience_pct,
      net_resilience_gain_pct: u.net_resilience_gain_pct,
      direct_resilience_gain_pct: u.direct_resilience_gain_pct,
      indirect_resilience_gain_pct: u.indirect_resilience_gain_pct,
      projected_resilience_gain: `+${u.net_resilience_gain_pct}%`,
      estimated_repair_hours: `${simOut.estHours} hrs`,
      estimated_cost_k: `$${simOut.estCost}k`
    };
  });

  state.optimizationPlan = {
    actions: primary.actions,
    allocated_resources: primary.allocated,
    estimated_total_hours: primary.estHours,
    net_resilience_gain_pct: primary.uplift.net_resilience_gain_pct,
    direct_resilience_gain_pct: primary.uplift.direct_resilience_gain_pct,
    indirect_resilience_gain_pct: primary.uplift.indirect_resilience_gain_pct,
    indirectly_restored_services_count: primary.uplift.indirectly_restored_services_count,
    is_mathematically_optimal: false,
    optimization_status: (candidates.length > 0 && primary.feasibleCount === 0) ? 'INFEASIBLE_UNDER_CONSTRAINTS' : (candidates.length === 0 ? 'NOMINAL_NO_REPAIRS_NEEDED' : 'HEURISTIC_ALLOCATED'),
    strategy_comparisons: comparisons,
    solver_engine: solverLabel
  };

  renderOptimizationTable(primary.actions);
  renderOptimizerResourceSummary(primary.allocated, avail);
  renderStrategyComparisonTable(comparisons);
  renderResourcePlannerTable(primary.actions, primary.allocated, avail, solverLabel);
  updateWorkflowStage5(primary.actions);
  updateAPSDMADecisionBrief();
}

function renderOptimizerResourceSummary(allocated = {}, avail = {}) {
  const container = document.getElementById('optimizerResourceSummary');
  if (!container) return;
  const items = [
    ['Teams', allocated.teams || 0, avail.teams || 0],
    ['Techs', allocated.techs || 0, avail.techs || 0],
    ['Vehicles', allocated.vehicles || 0, avail.vehicles || 0],
    ['Heavy Equip', allocated.heavy || 0, avail.heavy || 0],
    ['Pumps', allocated.pumps || 0, avail.pumps || 0],
    ['Generators', allocated.generators || 0, avail.generators || 0]
  ];
  container.innerHTML = items.map(([label, used, total]) => {
    const full = total > 0 && used >= total;
    return `
      <div class="p-2 rounded-lg bg-slate-900/90 border ${full ? 'border-amber-600/50' : 'border-slate-800'} flex items-center justify-between">
        <span class="text-slate-400">${label}</span>
        <strong class="${full ? 'text-amber-400' : 'text-cyan-400'}">${used} / ${total}</strong>
      </div>
    `;
  }).join('');
}

function renderResourcePlannerTable(actions, allocated = {}, avail = {}, solverLabel = '') {
  const tbody = document.getElementById('rp-table-body');
  const solverEl = document.getElementById('rpSolverLabel');
  const totalsEl = document.getElementById('rpResourceTotalsLine');
  if (solverEl && solverLabel) solverEl.textContent = solverLabel;
  if (totalsEl) {
    totalsEl.textContent = `Allocated: ${allocated.teams || 0}/${avail.teams || 0} Teams • ${allocated.heavy || 0}/${avail.heavy || 0} Heavy • ${allocated.pumps || 0}/${avail.pumps || 0} Pumps • ${allocated.generators || 0}/${avail.generators || 0} Gens`;
  }
  if (!tbody) return;

  if (!actions || actions.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="5" class="py-6 text-center text-slate-500 italic">
          No damaged or degraded facilities detected in active region. All crews in standby.
        </td>
      </tr>
    `;
    return;
  }

  tbody.innerHTML = actions.map(item => {
    const reqParts = [];
    if (item.required_teams) reqParts.push(`${item.required_teams}T`);
    if (item.required_techs) reqParts.push(`${item.required_techs}Tech`);
    if (item.required_vehicles) reqParts.push(`${item.required_vehicles}Veh`);
    if (item.required_heavy) reqParts.push(`${item.required_heavy}Hvy`);
    if (item.required_pumps) reqParts.push(`${item.required_pumps}Pmp`);
    if (item.required_generators) reqParts.push(`${item.required_generators}Gen`);

    const feasBadge = item.is_feasible
      ? `<span class="text-emerald-400 font-semibold">Feasible (Dispatched)</span>`
      : `<span class="text-amber-400 font-semibold">${item.blocked_reason || 'Blocked'}</span>`;

    return `
      <tr onclick="selectAndInspectAsset('${item.asset_id}')" class="hover:bg-slate-800/40 cursor-pointer transition">
        <td class="py-2.5 font-mono font-bold text-cyan-400">#${item.priority_rank}</td>
        <td class="py-2.5">
          <div class="font-semibold text-white">${item.asset_name}</div>
          <div class="text-[10px] text-slate-500 font-mono">${item.sector} • +${item.downstream_beneficiaries_count} dependents</div>
        </td>
        <td class="py-2.5 font-mono text-cyan-300 font-bold">${item.restoration_score}</td>
        <td class="py-2.5 text-slate-300 font-mono text-[11px]">${reqParts.join(', ')} • ${item.repair_time_hrs}h</td>
        <td class="py-2.5">${feasBadge}</td>
      </tr>
    `;
  }).join('');
}

function getAssetPriorityRationale(item, downstreamCount, strat, accessBlockers = []) {
  const crit = item.criticality || 3;
  const blockerNote = accessBlockers.length > 0 ? ` Prerequisite: clear ${accessBlockers.join(', ')} first.` : '';
  if (strat === 'life_safety') {
    if (item.sector === 'MED') return `Life-safety priority (MED/ICU, tier ${crit}/5): unlocks ${downstreamCount} downstream service(s).${blockerNote}`;
    if (item.sector === 'WTR') return `Potable water supply priority (tier ${crit}/5): sustains sanitation & feeds ${downstreamCount} service(s).${blockerNote}`;
    return `Tier-${crit}/5 critical support protecting ${downstreamCount} downstream service(s).${blockerNote}`;
  }
  if (strat === 'rapid_feasibility') {
    return `High recovery velocity (${item.repair_time_hrs || 4}h MTTR, tier ${crit}/5): unlocks ${downstreamCount} service(s).${blockerNote}`;
  }
  if (downstreamCount > 0) {
    return `Systemic bottleneck (tier ${crit}/5): unlocks ${downstreamCount} downstream service(s).${blockerNote}`;
  }
  return `Direct service restoration for ${item.sector} (tier ${crit}/5, ${item.repair_time_hrs || 4}h MTTR).${blockerNote}`;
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
          ${item.is_feasible && item.scheduled_start_hr !== null && item.scheduled_start_hr !== undefined ? `<div class="text-[10px] text-cyan-300 font-mono mt-0.5">${item.scheduled_start_hr}h–${item.scheduled_finish_hr}h</div>` : ''}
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
              ${item.direct_resilience_gain_pct !== undefined ? `<div class="text-[9px] text-slate-400 font-mono">Direct +${item.direct_resilience_gain_pct}% • Indirect +${item.indirect_resilience_gain_pct}%</div>` : ''}
              <div class="text-[10px] text-slate-400 font-mono mt-1 flex justify-between">
                <span>Repairs: <strong>${item.restored_assets_count}</strong>${item.indirectly_restored_services_count ? ` (+${item.indirectly_restored_services_count} svc)` : ''}</span>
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

function computeLocalCounterfactualsJS() {
  const regAssets = state.activeRegion === 'all' ? state.assets : state.assets.filter(a => a.region === state.activeRegion);
  const baseRes = computeNetworkResiliencePctJS(regAssets);
  const baseCaps = {};
  regAssets.forEach(a => { baseCaps[a.id] = a.operational_capacity ?? 100.0; });
  const cands = regAssets.filter(a => a.status === 'disrupted' || a.status === 'at_risk' || a.status === 'degraded');

  const nodeAttribs = [...cands].sort((x, y) => (x.id < y.id ? -1 : 1)).map(c => {
    const afterSnap = evaluateScenarioSnapshot(state.simTime, { extraRepairedIds: [c.id] });
    const afterReg = state.activeRegion === 'all' ? afterSnap.assets : afterSnap.assets.filter(a => a.region === state.activeRegion);
    const cfRes = computeNetworkResiliencePctJS(afterReg);
    const unlocked = afterReg
      .filter(a => a.id !== c.id && (a.operational_capacity ?? 0) > (baseCaps[a.id] ?? 0) + 0.05)
      .map(a => a.id)
      .sort();
    return {
      asset_id: c.id,
      asset_name: c.name,
      sector: c.sector,
      single_node_resilience_uplift_pct: roundHalfEven1(cfRes - baseRes),
      unlocked_downstream_count: unlocked.length,
      unlocked_downstream_ids: unlocked.slice(0, 10)
    };
  }).sort((a, b) => (b.single_node_resilience_uplift_pct - a.single_node_resilience_uplift_pct) || (b.unlocked_downstream_count - a.unlocked_downstream_count) || (a.asset_id < b.asset_id ? -1 : 1));
  nodeAttribs.forEach((n, idx) => { n.fragility_rank = idx + 1; });

  const baseOpt = scoreAndAllocateLocalStrategy(cands, state.resources, state.activeStrategy);
  const basePost = baseOpt.uplift.post_repair_resilience_pct;
  const baseSel = new Set(baseOpt.actions.filter(a => a.is_feasible).map(a => a.asset_id));

  const increments = [
    ['teams', 1, '+1 teams'], ['techs', 1, '+1 techs'], ['vehicles', 1, '+1 vehicles'],
    ['heavy', 1, '+1 heavy'], ['pumps', 1, '+1 pumps'], ['generators', 1, '+1 generators'],
    ['max_shift_hours', 4, '+4h shift window']
  ];
  const resCfs = increments.map(([key, delta, label]) => {
    const testRes = { ...state.resources, [key]: (state.resources[key] || 0) + delta };
    const cfOpt = scoreAndAllocateLocalStrategy(cands, testRes, state.activeStrategy);
    const cfSel = cfOpt.actions.filter(a => a.is_feasible).map(a => a.asset_id);
    const unlockedIds = cfSel.filter(id => !baseSel.has(id)).sort();
    return {
      resource_key: key,
      label,
      base_limit: state.resources[key] || 0,
      counterfactual_limit: testRes[key],
      marginal_net_resilience_gain_pct: roundHalfEven1(cfOpt.uplift.post_repair_resilience_pct - basePost),
      newly_unlocked_asset_ids: unlockedIds,
      additional_feasible_actions: Math.max(0, cfSel.length - baseSel.size)
    };
  }).sort((a, b) => (b.marginal_net_resilience_gain_pct - a.marginal_net_resilience_gain_pct) || (a.resource_key < b.resource_key ? -1 : 1));

  return { top_node_bottlenecks: nodeAttribs.slice(0, 10), marginal_resource_counterfactuals: resCfs };
}

function renderCounterfactualResults(data) {
  const nBody = document.getElementById('cfNodeBottlenecksBody');
  const rBody = document.getElementById('cfResourceBottlenecksBody');
  if (nBody) {
    const nodes = data?.top_node_bottlenecks || [];
    nBody.innerHTML = nodes.length === 0
      ? '<tr><td colspan="4" class="py-3 text-center text-slate-500">All infrastructure nodes nominal.</td></tr>'
      : nodes.slice(0, 8).map(n => `
        <tr>
          <td class="py-1 pr-2 font-mono text-cyan-400">#${n.fragility_rank}</td>
          <td class="py-1 px-2 text-white font-semibold">${escapeHtml(n.asset_id)} <span class="text-slate-400">(${escapeHtml(n.sector)})</span></td>
          <td class="py-1 px-2 font-bold text-emerald-400">+${n.single_node_resilience_uplift_pct}%</td>
          <td class="py-1 pl-2 font-mono text-slate-300">${n.unlocked_downstream_count} (${escapeHtml((n.unlocked_downstream_ids || []).slice(0, 3).join(', ') || 'Direct only')})</td>
        </tr>`).join('');
  }
  if (rBody) {
    const resList = data?.marginal_resource_counterfactuals || [];
    rBody.innerHTML = resList.map(r => `
      <tr>
        <td class="py-1 pr-2 font-mono text-white">${escapeHtml(r.label)} <span class="text-slate-500">(${r.base_limit}→${r.counterfactual_limit})</span></td>
        <td class="py-1 px-2 font-bold ${r.marginal_net_resilience_gain_pct > 0 ? 'text-emerald-400' : 'text-slate-400'}">+${r.marginal_net_resilience_gain_pct}%</td>
        <td class="py-1 pl-2 font-mono text-cyan-300">${escapeHtml((r.newly_unlocked_asset_ids || []).join(', ') || 'No new unlock')}</td>
      </tr>`).join('');
  }
}

window.runCounterfactualAdvisorUI = async function() {
  if (state.apiAvailable && state.customIncidents.length === 0) {
    try {
      const qs = new URLSearchParams({
        scenario_id: state.activeScenario,
        region: state.activeRegion,
        strategy: state.activeStrategy,
        time_hour: String(state.simTime),
        cyclone_severity: state.cycloneSeverity,
        surge_radius_km: String(parseFloat(state.cycloneSurgeKm) || 12),
        teams: String(state.resources.teams),
        techs: String(state.resources.techs),
        vehicles: String(state.resources.vehicles),
        heavy: String(state.resources.heavy),
        pumps: String(state.resources.pumps),
        generators: String(state.resources.generators),
        max_shift_hours: String(state.resources.max_shift_hours || 24)
      });
      if (state.manualFaultIds.size > 0) qs.set('fault_ids', Array.from(state.manualFaultIds).join(','));
      if (state.repairedIds.size > 0) qs.set('repaired_ids', Array.from(state.repairedIds).join(','));
      const res = await fetch(`${API_PREFIX}/optimizer/counterfactuals?${qs.toString()}`, {
        method: 'POST',
        headers: getApiHeaders({ 'Content-Type': 'application/json' })
      });
      if (res.ok) {
        renderCounterfactualResults(await res.json());
        return;
      }
    } catch (_) {}
  }
  renderCounterfactualResults(computeLocalCounterfactualsJS());
};

function syncResourceInputsToState() {
  const inputs = document.querySelectorAll('.rp-input');
  if (inputs.length === 0) return;

  const summed = { teams: 0, techs: 0, vehicles: 0, heavy: 0, pumps: 0, generators: 0 };
  let shiftWindow = state.resources.max_shift_hours || 24;

  inputs.forEach(input => {
    const val = Math.max(0, parseInt(input.value, 10) || 0);
    const cat = input.getAttribute('data-cat');
    if (cat === 'max_shift_hours') {
      shiftWindow = Math.max(1, val || 24);
    } else if (summed[cat] !== undefined) {
      summed[cat] += val;
    }
  });

  Object.keys(summed).forEach(k => { state.resources[k] = summed[k]; });
  state.resources.max_shift_hours = shiftWindow;

  const totalDisplay = document.getElementById('rp-total-count');
  if (totalDisplay) {
    const tot = Object.values(summed).reduce((sum, v) => sum + v, 0);
    totalDisplay.textContent = tot;
  }
}

function updateResourcePlanner() {
  syncResourceInputsToState();
  fetchOptimizationPlan();
}

// ============================================================================
// TOP COMMAND METRICS UPDATER
// ============================================================================
function updateTopMetrics(apiData = null) {
  const activeRegionAssets = state.assets.filter(a => a.region === state.activeRegion);
  const operational = activeRegionAssets.filter(a => a.status === 'operational').length;
  const atRisk = activeRegionAssets.filter(a => a.status === 'at_risk' || a.status === 'degraded').length;
  const disrupted = activeRegionAssets.filter(a => a.status === 'disrupted').length;

  let totalWeight = 0;
  let healthyWeight = 0;
  activeRegionAssets.forEach(a => {
    const crit = a.criticality || 3;
    totalWeight += crit;
    const cap = (a.operational_capacity !== undefined ? a.operational_capacity : (a.status === 'operational' ? 100 : (a.status === 'disrupted' ? 0 : 50)));
    healthyWeight += crit * (cap / 100.0);
  });

  const resilience = totalWeight > 0 ? Math.round((healthyWeight / totalWeight) * 100) : 0;

  // Header Elements
  const elResilience = document.getElementById('topMetricResilience');
  const elResilienceBar = document.getElementById('topMetricResilienceBar');
  const elOperational = document.getElementById('topMetricOperational');
  const elAtRisk = document.getElementById('topMetricAtRisk');
  const elDisrupted = document.getElementById('topMetricDisrupted');

  if (elResilience) elResilience.textContent = activeRegionAssets.length > 0 ? `${resilience}%` : 'N/A';
  if (elResilienceBar) {
    elResilienceBar.style.width = `${resilience}%`;
    elResilienceBar.className = `h-full rounded-full transition-all duration-300 ${resilience > 75 ? 'bg-emerald-500' : (resilience > 40 ? 'bg-amber-500' : 'bg-rose-500')}`;
  }
  if (elOperational) elOperational.textContent = operational;
  if (elAtRisk) elAtRisk.textContent = atRisk;
  if (elDisrupted) elDisrupted.textContent = disrupted;

  // Dynamic regional count labels across Sidebar, Inventory & Graph
  const sideCnt = document.getElementById('sidebarAssetCount');
  if (sideCnt) sideCnt.textContent = activeRegionAssets.length;
  const invCnt = document.getElementById('inventorySubtitleCount');
  if (invCnt) invCnt.textContent = activeRegionAssets.length;

  const regionIds = new Set(activeRegionAssets.map(a => a.id));
  const regionalEdges = state.edges.filter(e =>
    regionIds.has(e.from_asset_id || e.from) && regionIds.has(e.to_asset_id || e.to)
  );
  const graphBadge = document.getElementById('graphSummaryBadge');
  if (graphBadge) {
    graphBadge.textContent = `5 Sector Lanes • ${activeRegionAssets.length} Nodes • ${regionalEdges.length} Feeders`;
  }

  // Workflow Stage 4 & Analytics Overview Elements
  const wfRes = document.getElementById('wfMetricResilience');
  if (wfRes) wfRes.textContent = activeRegionAssets.length > 0 ? `${resilience}%` : 'N/A';
  const wfDis = document.getElementById('wfMetricDisrupted');
  if (wfDis) wfDis.textContent = disrupted;
  const wfRisk = document.getElementById('wfMetricAtRisk');
  if (wfRisk) wfRisk.textContent = atRisk;

  const sumRes = document.getElementById('summaryResilienceScore');
  if (sumRes) sumRes.textContent = activeRegionAssets.length > 0 ? `${resilience}%` : 'N/A';

  const apexHospital = activeRegionAssets.find(a => a.sector === 'MED' && a.criticality === 5) ||
                       activeRegionAssets.find(a => a.sector === 'MED');
  const hospEl = document.getElementById('summaryHospitalRisk');
  const wfHospName = document.getElementById('wfHospitalNameLabel');
  const wfHospHrs = document.getElementById('wfHospitalHoursLeft');

  if (wfHospName && apexHospital) wfHospName.textContent = apexHospital.name.replace('[DEMO] ', '');
  if (wfHospHrs) {
    if (!apexHospital) {
      wfHospHrs.textContent = 'No medical asset in region';
    } else if (apexHospital.status === 'operational') {
      wfHospHrs.textContent = `Nominal Grid Power (${apexHospital.backup_cap_hours || 0}h reserve ready)`;
    } else if (apexHospital.status === 'disrupted') {
      wfHospHrs.textContent = '0.0h (BLACKOUT - IMMEDIATE PRIORITY)';
    } else {
      wfHospHrs.textContent = `${apexHospital.backup_hours_left || 0}h backup reserve left`;
    }
  }

  if (hospEl) {
    const medAssets = activeRegionAssets.filter(a => a.sector === 'MED');
    const medDown = medAssets.filter(a => a.status === 'disrupted').length;
    const medBackup = medAssets.filter(a => a.status === 'at_risk' || a.status === 'degraded').length;
    if (!apexHospital) {
      hospEl.textContent = 'No Assets in Scope';
      hospEl.className = 'text-xs font-bold text-slate-400';
    } else if (apexHospital.status === 'disrupted') {
      hospEl.textContent = `${disrupted} Assets Down (${medDown}/${medAssets.length} Med Blackout)`;
      hospEl.className = 'text-xs font-bold text-rose-400 animate-pulse';
    } else if (apexHospital.status === 'at_risk' || apexHospital.status === 'degraded') {
      hospEl.textContent = `${atRisk + disrupted} At Risk (${medBackup}/${medAssets.length} Med Backup, ${apexHospital.backup_hours_left || 0}h left)`;
      hospEl.className = 'text-xs font-bold text-amber-400';
    } else {
      hospEl.textContent = `0 Med Depleted (${medAssets.length}/${medAssets.length} Protected)`;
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
  const mobileSelector = document.getElementById('selectScenarioPresetMobile');
  if (mobileSelector) mobileSelector.value = scenId;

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
  const mobileTimeText = document.getElementById('currentSimTimeDisplayMobile');
  const wfClock = document.getElementById('wfSimClockDisplay');

  const formatted = `T + ${state.simTime < 10 ? '0' : ''}${state.simTime}:00h`;
  if (slider) slider.value = state.simTime;
  if (timeText) timeText.textContent = formatted;
  if (mobileTimeText) mobileTimeText.textContent = `T+${state.simTime}h`;
  if (wfClock) wfClock.textContent = formatted;
}

window.togglePlaySimulation = function() {
  state.isPlaying = !state.isPlaying;
  const btn = document.getElementById('btnPlaySim');
  const mobileBtn = document.getElementById('btnPlaySimMobile');

  if (state.isPlaying) {
    if (btn) btn.innerHTML = '<i data-lucide="pause" class="w-3.5 h-3.5 fill-current"></i><span>Pause</span>';
    if (mobileBtn) mobileBtn.textContent = 'Pause';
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
    if (mobileBtn) mobileBtn.textContent = 'Play';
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
  const mobileSelector = document.getElementById('selectScenarioPresetMobile');
  if (mobileSelector) mobileSelector.value = 'normal';

  const cyclonePanel = document.getElementById('cycloneConfigBar');
  if (cyclonePanel) cyclonePanel.classList.add('hidden');

  updateClockDisplay();
  fetchSimulationState();
  showToast('Reset system to nominal 100% operational baseline.', 'success');
};

// ============================================================================
// TELEMETRY INSPECTOR DRAWER & MANUAL FAULTS
// ============================================================================
window.openInspectorDrawer = function() {
  const drawer = document.getElementById('telemetryDrawer');
  if (drawer) {
    drawer.classList.remove('hidden', 'md:hidden', 'translate-x-full');
    drawer.classList.add('flex');
    if (state.leafletMap) setTimeout(() => state.leafletMap.invalidateSize(), 150);
  }
};

window.closeInspectorDrawer = function() {
  const drawer = document.getElementById('telemetryDrawer');
  if (drawer) {
    drawer.classList.add('hidden', 'md:hidden');
    drawer.classList.remove('flex');
    if (state.leafletMap) setTimeout(() => state.leafletMap.invalidateSize(), 150);
  }
};

function initInspectorDrawer() {
  const btnClose = document.getElementById('btnCloseInspector');
  if (btnClose) {
    btnClose.addEventListener('click', closeInspectorDrawer);
  }
}

window.removeCustomIncident = function(assetId) {
  state.customIncidents = state.customIncidents.filter(i => i.id !== assetId);
  state.manualFaultIds.delete(assetId);
  if (state.selectedAssetId === assetId) state.selectedAssetId = null;
  fetchSimulationState();
  showToast('Custom field incident removed from digital twin.', 'info');
};

window.selectAndInspectAsset = function(assetId, openDrawer = true) {
  if (!assetId) return;
  state.selectedAssetId = assetId;

  if (openDrawer) openInspectorDrawer();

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
  const isCustomInc = asset.id.startsWith('inc-');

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
        <div class="text-[10px] font-mono text-slate-500">Coords: ${Number(asset.lat).toFixed(4)}°N, ${Number(asset.lng).toFixed(4)}°E</div>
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
              <div onclick="selectAndInspectAsset('${pId}')" class="p-2 rounded bg-slate-900 border border-slate-800 flex items-center justify-between gap-2 cursor-pointer hover:border-slate-700 transition">
                <span class="flex items-center gap-1.5 text-slate-200 min-w-0 flex-1 truncate"><span class="w-2 h-2 rounded-full ${dotColor} shrink-0"></span><span class="truncate">${escapeHtml(parent ? parent.name : pId)}</span></span>
                <span class="text-[10px] text-slate-400 font-mono shrink-0 text-right max-w-[42%] truncate">${escapeHtml(e.dependency_type || e.type)}</span>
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
              <div onclick="selectAndInspectAsset('${cId}')" class="p-2 rounded bg-slate-900 border border-slate-800 flex items-center justify-between gap-2 cursor-pointer hover:border-slate-700 transition">
                <span class="flex items-center gap-1.5 text-slate-200 min-w-0 flex-1 truncate"><span class="w-2 h-2 rounded-full ${dotColor} shrink-0"></span><span class="truncate">${escapeHtml(child ? child.name : cId)}</span></span>
                <span class="text-[10px] text-slate-400 font-mono shrink-0 text-right max-w-[42%] truncate">${escapeHtml(e.dependency_type || e.type)}</span>
              </div>
            `;
          }).join('') : '<div class="text-[11px] text-slate-500 italic">Terminal consumer (No downstream dependents)</div>'}
        </div>
      </div>

      <!-- Action Buttons -->
      <div class="pt-3 border-t border-slate-800 flex flex-col gap-2">
        <div class="flex gap-2">
          <button onclick="simulateRepairAsset('${asset.id}')" class="flex-1 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-slate-950 text-xs font-bold transition shadow">
            Simulate Repair
          </button>
          <button onclick="openFaultModal('${asset.id}')" class="flex-1 py-2 rounded-xl bg-rose-600/20 hover:bg-rose-600 text-rose-300 hover:text-white border border-rose-600/40 text-xs font-bold transition">
            Inject Fault
          </button>
        </div>
        ${isCustomInc ? `
          <button onclick="removeCustomIncident('${asset.id}')" class="w-full py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-[11px] font-semibold border border-slate-700 transition">
            Remove Field Incident
          </button>
        ` : ''}
      </div>

    </div>
  `;
};

window.simulateRepairAsset = async function(assetId) {
  state.repairedIds.add(assetId);
  state.manualFaultIds.delete(assetId);

  if (state.apiAvailable && !state.publicDemoReadonly && !assetId.startsWith('inc-')) {
    try {
      const resp = await fetch(`${API_PREFIX}/assets/${assetId}/repair`, { method: 'POST', headers: getApiHeaders() });
      if (resp.status === 401 || resp.status === 403 || resp.status === 429) {
        showToast(`Authorization/limit check: HTTP ${resp.status} blocked repair mutation on backend.`, 'warning');
        return;
      }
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
  const scopeNote = state.publicDemoReadonly ? ' (session-only; shared demo DB read-only)' : '';
  showToast(`🔧 Repaired ${asset ? asset.name : assetId}. Re-energized downstream feeders${scopeNote}.`, 'success');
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

  if (state.apiAvailable && !state.publicDemoReadonly && !assetId.startsWith('inc-')) {
    try {
      const resp = await fetch(`${API_PREFIX}/assets/${assetId}/fault`, { method: 'POST', headers: getApiHeaders() });
      if (resp.status === 401 || resp.status === 403 || resp.status === 429) {
        closeFaultModal();
        showToast(`Authorization/limit check: HTTP ${resp.status} blocked fault mutation on backend.`, 'warning');
        return;
      }
    } catch (e) {}
  }

  closeFaultModal();
  fetchSimulationState();
  const scopeNote = state.publicDemoReadonly ? ' (session-only; shared demo DB protected)' : '';
  showToast(`⚡ Injected manual physical fault on ${assetId}. Recalculating cascade blast radius${scopeNote}...`, 'danger');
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

  const regionalAssets = state.assets.filter(a => a.region === state.activeRegion);
  if (regionalAssets.length === 0) {
    svg.innerHTML = `
      <text x="${baseW / 2}" y="${baseH / 2}" font-family="'Plus Jakarta Sans', sans-serif" font-size="16" font-weight="700" fill="#94a3b8" text-anchor="middle">
        No infrastructure topology data available for selected region (${state.activeRegion.toUpperCase()}).
      </text>
    `;
    return;
  }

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

  // Render edges (handling both cross-column and intra-column links cleanly)
  const edgesG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
  svg.appendChild(edgesG);
  const edgeElements = [];

  state.edges.forEach(edge => {
    const fromId = edge.from_asset_id || edge.from;
    const toId = edge.to_asset_id || edge.to;
    const from = nodePositions[fromId];
    const to = nodePositions[toId];
    if (!from || !to) return;

    const isBroken = from.asset.status === 'disrupted';
    const isAccess = isAccessDependencyType(edge.dependency_type || edge.type);
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');

    let dAttr = '';
    if (Math.abs(from.x - to.x) < 10) {
      // Intra-column link: curve cleanly along the right edge of the column
      const rx = from.x + (cardW / 2);
      const bulge = rx + 28;
      dAttr = `M ${rx} ${from.y} C ${bulge} ${from.y}, ${bulge} ${to.y}, ${rx} ${to.y}`;
    } else if (from.x < to.x) {
      // Left-to-right cross-sector feed
      const x1 = from.x + (cardW / 2);
      const x2 = to.x - (cardW / 2);
      const dx = Math.max(35, (x2 - x1) * 0.45);
      dAttr = `M ${x1} ${from.y} C ${x1 + dx} ${from.y}, ${x2 - dx} ${to.y}, ${x2} ${to.y}`;
    } else {
      // Feedback / access link from right column back to left column (e.g. trn-3 -> pwr-1)
      const x1 = from.x - (cardW / 2);
      const x2 = to.x + (cardW / 2);
      const archY = Math.min(from.y, to.y) - 45;
      dAttr = `M ${x1} ${from.y} Q ${(x1 + x2) / 2} ${archY}, ${x2} ${to.y}`;
    }

    path.setAttribute('d', dAttr);
    path.setAttribute('fill', 'none');
    path.setAttribute('stroke', isBroken ? '#f43f5e' : (isAccess ? 'rgba(16, 185, 129, 0.45)' : 'rgba(56, 189, 248, 0.4)'));
    path.setAttribute('stroke-width', isBroken ? '2.5' : '1.5');
    if (isBroken || isAccess) path.setAttribute('stroke-dasharray', '5, 4');
    if (isBroken) path.classList.add('edge-broken-animated');
    path.setAttribute('marker-end', isBroken ? 'url(#arrow-broken)' : 'url(#arrow-normal)');
    path.setAttribute('data-from', fromId);
    path.setAttribute('data-to', toId);
    edgesG.appendChild(path);
    edgeElements.push({ el: path, fromId, toId });
  });

  // Render node cards with hover path tracing
  const nodesG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
  svg.appendChild(nodesG);
  const nodeElements = {};

  Object.values(nodePositions).forEach(node => {
    const a = node.asset;
    const statusColor = a.status === 'operational' ? '#10b981' : (a.status === 'disrupted' ? '#f43f5e' : '#f59e0b');

    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    g.setAttribute('transform', `translate(${node.x - cardW / 2}, ${node.y - cardH / 2})`);
    g.classList.add('graph-node-card');
    if (state.selectedAssetId === a.id) g.classList.add('selected-node');

    g.innerHTML = `
      <rect class="node-card-bg" width="${cardW}" height="${cardH}" rx="10" fill="#0f172a" stroke="${statusColor}" stroke-width="${a.status === 'disrupted' ? '2' : '1.2'}" />
      <circle cx="16" cy="18" r="4" fill="${statusColor}" />
      <text x="26" y="21" font-family="'JetBrains Mono', monospace" font-size="9.5" font-weight="700" fill="#ffffff">${a.id}</text>
      <text x="12" y="38" font-family="'Plus Jakarta Sans', sans-serif" font-size="9" fill="#94a3b8">${a.name.replace('[DEMO] ', '').substring(0, 21)}</text>
    `;

    g.addEventListener('click', () => selectAndInspectAsset(a.id));
    g.addEventListener('mouseenter', () => {
      const relatedNodes = new Set([a.id, ...getDownstreamBeneficiaries(a.id), ...getUpstreamFeeders(a.id)]);
      Object.entries(nodeElements).forEach(([nid, nel]) => {
        if (!relatedNodes.has(nid)) nel.classList.add('node-dimmed');
      });
      edgeElements.forEach(item => {
        if (relatedNodes.has(item.fromId) && relatedNodes.has(item.toId)) {
          item.el.classList.add('edge-highlighted');
        } else {
          item.el.classList.add('edge-dimmed');
        }
      });
    });
    g.addEventListener('mouseleave', () => {
      Object.values(nodeElements).forEach(nel => nel.classList.remove('node-dimmed'));
      edgeElements.forEach(item => item.el.classList.remove('edge-highlighted', 'edge-dimmed'));
    });

    nodesG.appendChild(g);
    nodeElements[a.id] = g;
  });
}

function getUpstreamFeeders(startId) {
  const visited = new Set();
  const queue = [startId];
  while (queue.length > 0) {
    const curr = queue.shift();
    state.edges.forEach(e => {
      const from = e.from_asset_id || e.from;
      const to = e.to_asset_id || e.to;
      if (to === curr && !visited.has(from) && from !== startId) {
        visited.add(from);
        queue.push(from);
      }
    });
  }
  return Array.from(visited);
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

  const ctxSens = document.getElementById('chartSensitivityTornado');
  if (ctxSens) {
    state.charts.sensitivity = new Chart(ctxSens, {
      type: 'bar',
      data: {
        labels: [],
        datasets: [{
          label: 'Max Resilience Swing (%)',
          data: [],
          backgroundColor: 'rgba(6, 182, 212, 0.75)',
          borderColor: '#06b6d4',
          borderWidth: 1
        }]
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { min: 0, grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } },
          y: { grid: { display: false }, ticks: { color: '#cbd5e1', font: { size: 10 } } }
        }
      }
    });
  }
}

function updateAnalyticsCharts() {
  const regAssets = state.assets.filter(a => a.region === state.activeRegion);
  const sectors = ['PWR', 'WTR', 'MED', 'TEL', 'TRN'];
  const sectorFullNames = { PWR: 'Power Grid', WTR: 'Water & Sanitation', MED: 'Healthcare', TEL: 'Telecom', TRN: 'Transport' };

  const avails = sectors.map(sec => {
    const secAssets = regAssets.filter(a => a.sector === sec);
    if (secAssets.length === 0) return 0;
    const capSum = secAssets.reduce((sum, a) => {
      const c = a.operational_capacity !== undefined ? a.operational_capacity : (a.status === 'operational' ? 100 : (a.status === 'disrupted' ? 0 : 50));
      return sum + c;
    }, 0);
    return Math.round(capSum / secAssets.length);
  });

  // Update Most Impacted Sector badge
  const impactedEl = document.getElementById('summaryMostImpactedSector');
  if (impactedEl) {
    if (regAssets.length === 0) {
      impactedEl.textContent = 'No Assets in Scope';
    } else {
      let minIdx = 0;
      avails.forEach((v, idx) => { if (v < avails[minIdx]) minIdx = idx; });
      if (avails[minIdx] >= 100) {
        impactedEl.textContent = 'None (All 100% Nominal)';
      } else {
        impactedEl.textContent = `${sectorFullNames[sectors[minIdx]]} (${avails[minIdx]}% Cap.)`;
      }
    }
  }

  if (state.charts.sector) {
    state.charts.sector.data.datasets[0].data = avails;
    state.charts.sector.update();
  }

  // Update temporal timeline curves from deterministic scenario snapshots (T+0h..T+12h)
  if (state.charts.timeline) {
    const sampleHours = [0, 2, 4, 6, 8, 10, 12];
    const resilienceCurve = [];
    const medCurve = [];

    sampleHours.forEach(hr => {
      const snap = evaluateScenarioSnapshot(hr);
      const rAssets = snap.assets.filter(a => a.region === state.activeRegion);
      const tWeight = rAssets.reduce((s, a) => s + (a.criticality || 3), 0);
      const hWeight = rAssets.reduce((s, a) => s + (a.criticality || 3) * ((a.operational_capacity ?? 100) / 100), 0);
      resilienceCurve.push(tWeight > 0 ? Math.round((hWeight / tWeight) * 100) : 0);

      const medAssets = rAssets.filter(a => a.sector === 'MED');
      if (medAssets.length === 0) {
        medCurve.push(0);
      } else {
        const mSum = medAssets.reduce((s, a) => s + (a.operational_capacity ?? 100), 0);
        medCurve.push(Math.round(mSum / medAssets.length));
      }
    });

    state.charts.timeline.data.datasets[0].data = resilienceCurve;
    state.charts.timeline.data.datasets[1].data = medCurve;
    state.charts.timeline.update();
  }
}

// ============================================================================
// M2.4 BOUNDED SENSITIVITY & UNCERTAINTY ANALYSIS (CLIENT + API PARITY)
// ============================================================================
const SENSITIVITY_PARAMS_JS = [
  { parameter: 'asset_criticality', label: 'Asset Criticality Weights (1-5)', provenance: 'synthetic_assumption' },
  { parameter: 'edge_weight', label: 'Dependency Edge Strength (w_e)', provenance: 'synthetic_assumption' },
  { parameter: 'backup_duration', label: 'Emergency Backup Duration (hours)', provenance: 'synthetic_assumption' },
  { parameter: 'backup_capacity_floor', label: 'Reserve Capacity Floor (fraction)', provenance: 'synthetic_assumption' },
  { parameter: 'repair_duration', label: 'Estimated Repair Duration (hours)', provenance: 'synthetic_assumption' },
  { parameter: 'repair_resources', label: 'Available Repair Fleet & Crew Pool', provenance: 'observed_or_external' },
  { parameter: 'repair_cost', label: 'Estimated Repair Cost ($k proxy)', provenance: 'synthetic_assumption' },
  { parameter: 'cyclone_surge_radius', label: 'Cyclone Radial Reach (km)', provenance: 'synthetic_assumption' },
  { parameter: 'flood_zone_scale', label: 'Flood Polygon Boundary Scale (x)', provenance: 'synthetic_assumption' }
];

function runLocalBoundedSensitivity(options = {}) {
  const tStart = (typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now();
  const loPct = options.lower_pct !== undefined ? Number(options.lower_pct) : -20.0;
  const hiPct = options.upper_pct !== undefined ? Number(options.upper_pct) : 20.0;
  const baseSurge = parseFloat(state.cycloneSurgeKm) || 12.0;

  function evalSingle(label, pctMap) {
    const customConfig = {};
    if (options.hazardGeoJson) customConfig.hazardGeoJson = options.hazardGeoJson;
    const resCfg = { ...state.resources };
    if (pctMap.asset_criticality !== undefined) customConfig.assetCriticalityFactor = 1.0 + pctMap.asset_criticality / 100.0;
    if (pctMap.edge_weight !== undefined) customConfig.edgeWeightFactor = 1.0 + pctMap.edge_weight / 100.0;
    if (pctMap.backup_duration !== undefined) customConfig.backupDurationFactor = 1.0 + pctMap.backup_duration / 100.0;
    if (pctMap.backup_capacity_floor !== undefined) {
      customConfig.backupCapacityFloor = Math.max(0.05, Math.min(0.95, 0.50 * (1.0 + pctMap.backup_capacity_floor / 100.0)));
    }
    if (pctMap.repair_duration !== undefined) customConfig.repairDurationFactor = 1.0 + pctMap.repair_duration / 100.0;
    if (pctMap.repair_cost !== undefined) customConfig.repairCostFactor = 1.0 + pctMap.repair_cost / 100.0;
    if (pctMap.repair_resources !== undefined) {
      const f = 1.0 + pctMap.repair_resources / 100.0;
      ['teams', 'techs', 'vehicles', 'heavy', 'pumps', 'generators'].forEach(k => {
        const bVal = Math.max(0, parseInt(resCfg[k] || 0, 10));
        if (bVal > 0) resCfg[k] = Math.max(0, Math.min(200, Math.round(bVal * f)));
      });
    }
    if (pctMap.cyclone_surge_radius !== undefined) {
      customConfig.surgeKmOverride = Math.max(0.5, Math.min(100.0, Math.round(baseSurge * (1.0 + pctMap.cyclone_surge_radius / 100.0) * 1000) / 1000));
    }
    if (pctMap.flood_zone_scale !== undefined) {
      customConfig.floodScaleFactor = Math.max(0.5, Math.min(2.0, 1.0 + pctMap.flood_zone_scale / 100.0));
    }

    const snap = evaluateScenarioSnapshot(state.simTime, customConfig);
    const regAssets = state.activeRegion === 'all' ? snap.assets : snap.assets.filter(a => a.region === state.activeRegion);
    const resScore = computeNetworkResiliencePctJS(regAssets);
    const cands = regAssets.filter(a => a.status === 'disrupted' || a.status === 'at_risk' || a.status === 'degraded');
    const optOut = scoreAndAllocateLocalStrategy(cands, resCfg, state.activeStrategy, { allRegionAssets: regAssets, customConfig });
    const feasibleIds = optOut.actions.filter(a => a.is_feasible).map(a => a.asset_id).sort();
    const rankByAsset = {};
    optOut.actions.forEach(a => { rankByAsset[a.asset_id] = a.priority_rank; });
    const isInfeas = cands.length > 0 && feasibleIds.length === 0;

    return {
      label,
      resilience_score: resScore,
      post_repair_resilience_pct: optOut.uplift.post_repair_resilience_pct,
      estimated_total_hours: optOut.estHours,
      optimization_status: cands.length === 0 ? 'NOMINAL_NO_REPAIRS_NEEDED' : (isInfeas ? 'INFEASIBLE_UNDER_CONSTRAINTS' : 'HEURISTIC_ALLOCATED'),
      selected_asset_ids: feasibleIds,
      critical_asset_ids: cands.map(c => c.id).sort(),
      rank_by_asset: rankByAsset
    };
  }

  const baseline = evalSingle('baseline_0pct', {});
  const allRuns = [baseline];
  const parameterImpacts = [];

  SENSITIVITY_PARAMS_JS.forEach(meta => {
    const loRun = Math.abs(loPct) <= 1e-9 ? baseline : evalSingle(`oat:${meta.parameter}:${loPct}`, { [meta.parameter]: loPct });
    const hiRun = Math.abs(hiPct) <= 1e-9 ? baseline : evalSingle(`oat:${meta.parameter}:${hiPct}`, { [meta.parameter]: hiPct });
    if (loRun !== baseline) allRuns.push(loRun);
    if (hiRun !== baseline) allRuns.push(hiRun);

    const absSwing = roundHalfEven1(Math.max(Math.abs(loRun.resilience_score - baseline.resilience_score), Math.abs(hiRun.resilience_score - baseline.resilience_score)));
    const mkSwing = Math.max(Math.abs(loRun.estimated_total_hours - baseline.estimated_total_hours), Math.abs(hiRun.estimated_total_hours - baseline.estimated_total_hours));
    const jaccard = (a, b) => {
      const sa = new Set(a), sb = new Set(b);
      if (sa.size === 0 && sb.size === 0) return 0.0;
      let inter = 0;
      sa.forEach(x => { if (sb.has(x)) inter++; });
      const uni = new Set([...a, ...b]).size;
      return Math.round((1.0 - inter / uni) * 1000) / 1000;
    };
    const jMax = Math.max(jaccard(baseline.selected_asset_ids, loRun.selected_asset_ids), jaccard(baseline.selected_asset_ids, hiRun.selected_asset_ids));
    const rankChanged = JSON.stringify(loRun.rank_by_asset) !== JSON.stringify(baseline.rank_by_asset) || JSON.stringify(hiRun.rank_by_asset) !== JSON.stringify(baseline.rank_by_asset);

    parameterImpacts.push({
      parameter: meta.parameter,
      label: meta.label,
      provenance: meta.provenance,
      lower_resilience_pct: loRun.resilience_score,
      baseline_resilience_pct: baseline.resilience_score,
      upper_resilience_pct: hiRun.resilience_score,
      absolute_resilience_swing_pct: absSwing,
      makespan_swing_hrs: mkSwing,
      selected_actions_jaccard_distance: jMax,
      priority_order_changed: rankChanged
    });
  });

  parameterImpacts.sort((a, b) => (b.absolute_resilience_swing_pct - a.absolute_resilience_swing_pct) || (b.makespan_swing_hrs - a.makespan_swing_hrs) || (a.parameter < b.parameter ? -1 : 1));
  parameterImpacts.forEach((p, idx) => { p.impact_rank = idx + 1; });

  const totalN = allRuns.length;
  const unionCands = Array.from(new Set(allRuns.flatMap(r => Object.keys(r.rank_by_asset)))).sort();
  const baseSel = new Set(baseline.selected_asset_ids);
  const assetRobustness = unionCands.map(aid => {
    const aObj = state.assets.find(x => x.id === aid) || { name: aid, sector: 'GEN' };
    const selCnt = allRuns.filter(r => r.selected_asset_ids.includes(aid)).length;
    const critCnt = allRuns.filter(r => r.critical_asset_ids.includes(aid)).length;
    const ranks = allRuns.filter(r => r.rank_by_asset[aid] !== undefined).map(r => r.rank_by_asset[aid]);
    const inBase = baseSel.has(aid);
    const matchesBase = allRuns.filter(r => r.selected_asset_ids.includes(aid) === inBase).length;
    return {
      asset_id: aid,
      asset_name: aObj.name,
      sector: aObj.sector,
      selection_frequency_pct: roundHalfEven1((selCnt / totalN) * 100.0),
      selection_stability_index: Math.round((matchesBase / totalN) * 1000) / 1000,
      always_critical: critCnt === totalN,
      rank_min: ranks.length ? Math.min(...ranks) : null,
      rank_max: ranks.length ? Math.max(...ranks) : null,
      rank_volatility: ranks.length ? Math.max(...ranks) - Math.min(...ranks) : 0
    };
  }).sort((a, b) => (b.selection_frequency_pct - a.selection_frequency_pct) || (a.asset_id < b.asset_id ? -1 : 1));

  const resVals = allRuns.map(r => r.resilience_score);
  const mkVals = allRuns.map(r => r.estimated_total_hours);
  const infeasCount = allRuns.filter(r => r.optimization_status === 'INFEASIBLE_UNDER_CONSTRAINTS').length;
  const elapsed = ((typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now()) - tStart;

  return {
    region: state.activeRegion,
    scenario_id: state.activeScenario,
    methodology_mode: 'bounded_oat_sweep_local_js',
    total_scenarios_evaluated: totalN,
    compute_time_ms: Math.round(elapsed * 100) / 100,
    envelope: {
      baseline_resilience_pct: baseline.resilience_score,
      min_resilience_pct: Math.min(...resVals),
      max_resilience_pct: Math.max(...resVals),
      resilience_span_pct: roundHalfEven1(Math.max(...resVals) - Math.min(...resVals)),
      baseline_makespan_hrs: baseline.estimated_total_hours,
      min_makespan_hrs: Math.min(...mkVals),
      max_makespan_hrs: Math.max(...mkVals),
      infeasible_scenarios_count: infeasCount
    },
    parameter_impacts: parameterImpacts,
    recommendation_robustness: {
      all_candidate_actions: assetRobustness
    },
    scientific_disclaimer: 'SYNTHETIC ASSUMPTION NOTICE: Exploratory bounded OAT sensitivity under synthetic parameters, NOT probabilistic forecasts.'
  };
}

function renderSensitivityResults(data) {
  if (!data || !data.envelope) return;
  const env = data.envelope;
  const elEnv = document.getElementById('sensEnvelopeRange');
  const elSpan = document.getElementById('sensEnvelopeSpan');
  const elMk = document.getElementById('sensMakespanRange');
  const elInf = document.getElementById('sensInfeasibleCount');
  const elComp = document.getElementById('sensComputeSummary');
  const elMode = document.getElementById('sensMethodMode');
  const elDisc = document.getElementById('sensDisclaimerBanner');

  if (elEnv) elEnv.textContent = `${env.min_resilience_pct}% / ${env.baseline_resilience_pct}% / ${env.max_resilience_pct}%`;
  if (elSpan) elSpan.textContent = `Span: ${env.resilience_span_pct} pts across bounds`;
  if (elMk) elMk.textContent = `${env.min_makespan_hrs}h – ${env.max_makespan_hrs}h (Base ${env.baseline_makespan_hrs}h)`;
  if (elInf) elInf.textContent = `${env.infeasible_scenarios_count} / ${data.total_scenarios_evaluated}`;
  if (elComp) elComp.textContent = `${data.total_scenarios_evaluated} runs (${data.compute_time_ms} ms)`;
  if (elMode) elMode.textContent = data.methodology_mode || 'bounded_oat_sweep';
  if (elDisc && data.scientific_disclaimer) elDisc.textContent = data.scientific_disclaimer;

  if (state.charts.sensitivity && Array.isArray(data.parameter_impacts)) {
    const topParams = data.parameter_impacts.slice(0, 9);
    state.charts.sensitivity.data.labels = topParams.map(p => p.label.replace(/\s*\(.*\)/, ''));
    state.charts.sensitivity.data.datasets[0].data = topParams.map(p => p.absolute_resilience_swing_pct);
    state.charts.sensitivity.update();
  }

  const rBody = document.getElementById('sensRobustnessTableBody');
  if (rBody) {
    const rows = data.recommendation_robustness?.all_candidate_actions || [];
    rBody.innerHTML = rows.length === 0
      ? '<tr><td colspan="5" class="py-3 text-center text-slate-500">No disrupted/at-risk repair candidates in active scenario.</td></tr>'
      : rows.slice(0, 12).map(a => `
        <tr>
          <td class="py-1.5 pr-2 font-mono text-white">${escapeHtml(a.asset_id)} <span class="text-slate-400">(${escapeHtml(a.sector)})</span></td>
          <td class="py-1.5 px-2 font-bold ${a.selection_frequency_pct >= 80 ? 'text-emerald-400' : 'text-amber-300'}">${a.selection_frequency_pct}%</td>
          <td class="py-1.5 px-2 font-mono text-cyan-300">${a.selection_stability_index}</td>
          <td class="py-1.5 px-2 font-mono text-slate-300">#${a.rank_min ?? '-'} – #${a.rank_max ?? '-'}</td>
          <td class="py-1.5 pl-2">${a.selection_frequency_pct >= 99.9 ? '<span class="text-emerald-400 font-semibold">Selected Every Run</span>' : (a.selection_frequency_pct === 0 ? `<span class="text-rose-400 font-semibold">${a.always_critical ? 'Critical &bull; 0% Selected' : 'Not Selected (0%)'}</span>` : `<span class="text-amber-300 font-semibold">Priority Shifts (${a.selection_frequency_pct}%)</span>`)}</td>
        </tr>`).join('');
  }

  const pBody = document.getElementById('sensParameterTableBody');
  if (pBody && Array.isArray(data.parameter_impacts)) {
    pBody.innerHTML = data.parameter_impacts.map(p => `
      <tr>
        <td class="py-1.5 pr-2 font-mono text-cyan-400">#${p.impact_rank}</td>
        <td class="py-1.5 px-2 text-white font-semibold">${escapeHtml(p.label)}</td>
        <td class="py-1.5 px-2 font-mono text-[10px] text-amber-300">${escapeHtml(p.provenance)}</td>
        <td class="py-1.5 px-2 font-mono">${p.lower_resilience_pct}% / ${p.baseline_resilience_pct}% / ${p.upper_resilience_pct}%</td>
        <td class="py-1.5 px-2 font-bold text-cyan-300">${p.absolute_resilience_swing_pct} pts</td>
        <td class="py-1.5 pl-2 font-mono text-slate-300">Makespan ±${p.makespan_swing_hrs}h | Jaccard ${p.selected_actions_jaccard_distance}</td>
      </tr>`).join('');
  }
}

window.runSensitivityAnalysisUI = async function() {
  const pctAbs = parseFloat(document.getElementById('sensBoundsPreset')?.value || '20');
  const ensemble = parseInt(document.getElementById('sensEnsembleSamples')?.value || '0', 10);
  const loPct = pctAbs === 0 ? 0.0 : -Math.abs(pctAbs);
  const hiPct = pctAbs === 0 ? 0.0 : Math.abs(pctAbs);

  if (state.apiAvailable) {
    try {
      const payload = {
        scenario_id: state.activeScenario,
        region: state.activeRegion,
        time_hour: state.simTime,
        cyclone_severity: state.cycloneSeverity,
        surge_radius_km: parseFloat(state.cycloneSurgeKm) || 12,
        manual_fault_ids: Array.from(state.manualFaultIds),
        repaired_ids: Array.from(state.repairedIds),
        custom_incidents: state.customIncidents || [],
        strategy: state.activeStrategy,
        resources: state.resources,
        lower_pct: loPct,
        upper_pct: hiPct,
        steps_per_parameter: 2,
        ensemble_samples: ensemble,
        random_seed: 42
      };
      const res = await fetch(`${API_PREFIX}/simulation/sensitivity`, {
        method: 'POST',
        headers: getApiHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        const apiData = await res.json();
        renderSensitivityResults(apiData);
        return;
      }
    } catch (_) {
      // Fallback transparently to deterministic JS evaluator below
    }
  }
  const localData = runLocalBoundedSensitivity({ lower_pct: loPct, upper_pct: hiPct });
  renderSensitivityResults(localData);
};

function updateWorkflowView() {
  const elSimName = document.getElementById('wfScenarioName');
  const scNames = { flood: 'Riverine Flood Inundation', cyclone: 'Severe Coastal Cyclone', grid_trip: 'Thermal Plant Trip', normal: 'Nominal Baseline' };
  if (elSimName) elSimName.textContent = scNames[state.activeScenario] || state.activeScenario;

  // Highlight active scenario chip in Stage 1
  const chipMap = { flood: 'chipFlood', cyclone: 'chipCyclone', grid_trip: 'chipGridTrip', normal: 'chipNormal' };
  Object.entries(chipMap).forEach(([sid, cid]) => {
    const btn = document.getElementById(cid);
    if (btn) {
      btn.className = sid === state.activeScenario
        ? 'py-1 px-2 rounded-lg text-[11px] font-semibold border transition text-left flex items-center gap-1.5 bg-cyan-950/60 border-cyan-500 text-cyan-300'
        : 'py-1 px-2 rounded-lg text-[11px] font-semibold border transition text-left flex items-center gap-1.5 bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200';
    }
  });

  // Update Stage 2 regional network counts
  const regAssets = state.assets.filter(a => a.region === state.activeRegion);
  const regIds = new Set(regAssets.map(a => a.id));
  const regEdges = state.edges.filter(e => regIds.has(e.from_asset_id || e.from) && regIds.has(e.to_asset_id || e.to));
  const card2Desc = document.getElementById('wfCard2Desc');
  if (card2Desc) {
    card2Desc.textContent = `Directed topological network loaded for ${state.activeRegion.toUpperCase()}. Inspect ${regAssets.length} municipal facilities interconnected by ${regEdges.length} dependency edges.`;
  }
  const card2Pills = document.getElementById('wfCard2Pills');
  if (card2Pills) {
    const countSec = sec => regAssets.filter(a => a.sector === sec).length;
    card2Pills.innerHTML = `
      <span class="px-2 py-0.5 rounded text-[10px] font-mono bg-amber-950/60 text-amber-400 border border-amber-800/60">${countSec('PWR')} Power</span>
      <span class="px-2 py-0.5 rounded text-[10px] font-mono bg-cyan-950/60 text-cyan-400 border border-cyan-800/60">${countSec('WTR')} Water</span>
      <span class="px-2 py-0.5 rounded text-[10px] font-mono bg-rose-950/60 text-rose-400 border border-rose-800/60">${countSec('MED')} Health</span>
      <span class="px-2 py-0.5 rounded text-[10px] font-mono bg-purple-950/60 text-purple-400 border border-purple-800/60">${countSec('TEL')} Telecom</span>
      <span class="px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-950/60 text-emerald-400 border border-emerald-800/60">${countSec('TRN')} Transport</span>
    `;
  }
}

function updateWorkflowStage5(actions) {
  const el = document.getElementById('wfStage5QueueCount');
  const topTxt = document.getElementById('wfTopActionText');
  const topBen = document.getElementById('wfTopActionBenefit');
  if (el) el.textContent = `${actions.length} actions queued`;

  if (actions && actions.length > 0) {
    const top = actions[0];
    if (topTxt) topTxt.textContent = `Restore ${top.asset_name.replace('[DEMO] ', '')}`;
    if (topBen) topBen.textContent = `Score ${top.restoration_score} • +${top.downstream_beneficiaries_count} downstream nodes`;
  } else {
    if (topTxt) topTxt.textContent = 'All Regional Systems Nominal';
    if (topBen) topBen.textContent = 'No emergency dispatch currently required';
  }

  // Update Stage 6 dynamic comparison metrics
  const regAssets = state.assets.filter(a => a.region === state.activeRegion);
  const disruptedCnt = regAssets.filter(a => a.status === 'disrupted').length;
  const plan = state.optimizationPlan || {};
  const feasibleCnt = (actions || []).filter(a => a.is_feasible).length;
  const unscheduledCnt = Math.max(0, (actions || []).length - feasibleCnt);
  const estHrs = plan.estimated_total_hours || (actions && actions[0] ? actions[0].repair_time_hrs : 0);
  const comps = plan.strategy_comparisons || [];
  const activeComp = comps.find(c => c.strategy_id === state.activeStrategy) || comps[0];

  const cBaseHosp = document.getElementById('wfCompBaselineHosp');
  const cOptHosp = document.getElementById('wfCompOptHosp');
  const cBaseTime = document.getElementById('wfCompBaselineTime');
  const cOptTime = document.getElementById('wfCompOptTime');
  const cOptPop = document.getElementById('wfCompOptPop');

  if (cBaseHosp) cBaseHosp.textContent = `${disruptedCnt} Disrupted`;
  if (cOptHosp) cOptHosp.textContent = feasibleCnt > 0 ? `${feasibleCnt} Dispatched (${unscheduledCnt} Queued)` : '0 Pending';
  if (cBaseTime) cBaseTime.textContent = disruptedCnt > 0 ? 'Unmitigated' : '0h (Nominal)';
  if (cOptTime) cOptTime.textContent = estHrs > 0 ? `${estHrs}h Parallel ETA` : '0h Nominal';
  if (cOptPop) cOptPop.textContent = activeComp ? activeComp.projected_resilience_gain : '+0.0%';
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

    if (state.apiAvailable && state.customIncidents.length === 0) {
      const csvUrl = `${API_PREFIX}/export/report/csv?scenario_id=${encodeURIComponent(scenario)}&region=${encodeURIComponent(region)}&time_hour=${time}&cyclone_severity=${encodeURIComponent(state.cycloneSeverity)}&surge_radius_km=${state.cycloneSurgeKm}`;
      fetch(csvUrl, { headers: getApiHeaders() })
        .then(r => {
          if (!r.ok) throw new Error(`HTTP ${r.status}`);
          return r.blob();
        })
        .then(blob => {
          const objUrl = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = objUrl;
          a.download = `DIGITWIN_Assessment_${region}_${timestamp}.csv`;
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          URL.revokeObjectURL(objUrl);
          showToast('Downloaded server-generated CSV assessment report.', 'success');
        })
        .catch(() => {
          window.open(csvUrl, '_blank');
        });
      return;
    }

    // Reliable client-side Blob CSV export
    const activeAssets = state.assets.filter(a => a.region === state.activeRegion);
    const escCsv = val => {
      let s = String(val === null || val === undefined ? '' : val);
      if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
      return `"${s.replace(/"/g, '""')}"`;
    };

    const lines = [
      'DIGITWIN: EMERGENCY INFRASTRUCTURE DAMAGE & RECOVERY ASSESSMENT REPORT',
      `Generated At,${escCsv(new Date().toUTCString())}`,
      'Target Authority,"Andhra Pradesh State Disaster Management Authority (APSDMA)"',
      `Region,${escCsv(region.toUpperCase())}`,
      `Active Scenario,${escCsv(scenario)}`,
      `Simulation Time Offset,T+${time}h`,
      'Data Disclaimer,"EXPERIMENTAL DECISION-SUPPORT PROTOTYPE. All demonstration data and simulation outputs are simulated and require physical operational validation."',
      '',
      'Asset ID,Asset Name,Sector,Status,Capacity (%),Criticality,Backup Hours Left,Repair Cost ($k),Failure Reason'
    ];

    activeAssets.forEach(a => {
      lines.push([
        escCsv(a.id),
        escCsv(a.name),
        escCsv(a.sector),
        escCsv(a.status),
        escCsv(`${a.operational_capacity ?? 100}%`),
        a.criticality,
        a.backup_hours_left || 0,
        a.repair_cost || 50,
        escCsv(a.failure_reason || 'Nominal')
      ].join(','));
    });

    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `DIGITWIN_Report_${region}_${timestamp}.csv`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showToast('Incident Assessment Report downloaded as CSV.', 'success');
  } else if (format === 'html') {
    const region = state.activeRegion;
    const timestamp = new Date().toISOString().replace(/[:.]/g, '-');
    if (state.apiAvailable && state.customIncidents.length === 0) {
      const reportUrl = `${API_PREFIX}/export/report/html?scenario_id=${encodeURIComponent(state.activeScenario)}&region=${encodeURIComponent(region)}&time_hour=${state.simTime}&cyclone_severity=${encodeURIComponent(state.cycloneSeverity)}&surge_radius_km=${state.cycloneSurgeKm}`;
      fetch(reportUrl, { headers: getApiHeaders() })
        .then(r => {
          if (!r.ok) throw new Error(`HTTP ${r.status}`);
          return r.blob();
        })
        .then(blob => {
          const objUrl = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = objUrl;
          a.download = `DIGITWIN_Assessment_${region}_${timestamp}.html`;
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          URL.revokeObjectURL(objUrl);
          showToast('Downloaded server-generated HTML assessment report.', 'success');
        })
        .catch(() => {
          window.open(reportUrl, '_blank');
        });
      return;
    }
    const previewEl = document.getElementById('reportModalPreview');
    if (previewEl) {
      const htmlDoc = `<!DOCTYPE html><html><head><meta charset="utf-8"><title>DIGITWIN Assessment Report</title><style>body{font-family:system-ui,-apple-system,sans-serif;background:#0a0f1d;color:#e2e8f0;padding:24px;}</style></head><body>${previewEl.innerHTML}</body></html>`;
      const blob = new Blob([htmlDoc], { type: 'text/html;charset=utf-8;' });
      const objUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = objUrl;
      a.download = `DIGITWIN_Assessment_${region}_${timestamp}.html`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(objUrl);
      showToast('Downloaded client-generated HTML assessment report.', 'success');
    }
  } else if (format === 'pdf') {
    if (state.apiAvailable && state.customIncidents.length === 0) {
      const reportUrl = `${API_PREFIX}/export/report/html?scenario_id=${encodeURIComponent(state.activeScenario)}&region=${encodeURIComponent(state.activeRegion)}&time_hour=${state.simTime}&cyclone_severity=${encodeURIComponent(state.cycloneSeverity)}&surge_radius_km=${state.cycloneSurgeKm}`;
      const win = window.open(reportUrl, '_blank');
      if (!win) {
        window.location.href = reportUrl;
      }
      return;
    }
    const previewEl = document.getElementById('reportModalPreview');
    if (previewEl) {
      const htmlDoc = `<!DOCTYPE html><html><head><meta charset="utf-8"><title>DIGITWIN Assessment Report</title><style>body{font-family:system-ui,-apple-system,sans-serif;background:#0a0f1d;color:#e2e8f0;padding:24px;}@media print{body{background:#fff;color:#0f172a;}}</style></head><body>${previewEl.innerHTML}<script>window.onload=function(){window.print();};</script></body></html>`;
      const blob = new Blob([htmlDoc], { type: 'text/html;charset=utf-8;' });
      const blobUrl = URL.createObjectURL(blob);
      const printWin = window.open(blobUrl, '_blank');
      if (printWin) {
        setTimeout(() => URL.revokeObjectURL(blobUrl), 5000);
        return;
      }
    }
    window.print();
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

window.openGuidedTourModal = function() {
  const modal = document.getElementById('guidedTourModal');
  if (modal) modal.classList.remove('hidden');
};

window.closeGuidedTourModal = function() {
  const modal = document.getElementById('guidedTourModal');
  if (modal) modal.classList.add('hidden');
};

window.toggleDecisionBrief = function() {
  const body = document.getElementById('apsdmaDecisionBriefBody');
  const btn = document.getElementById('btnToggleBrief');
  if (!body || !btn) return;
  const hidden = body.classList.toggle('hidden');
  btn.textContent = hidden ? 'Show' : 'Hide';
};

function updateAPSDMADecisionBrief() {
  const scenEl = document.getElementById('briefScenarioText');
  const vulnEl = document.getElementById('briefVulnerabilityText');
  const recEl = document.getElementById('briefRecommendationText');
  const upliftEl = document.getElementById('briefUpliftBadge');
  if (!scenEl || !vulnEl || !recEl || !upliftEl) return;

  const regAssets = state.assets.filter(a => a.region === state.activeRegion);
  const scenNames = {
    flood: 'Riverine Flood Exposure (EPSG:4326 Polygon)',
    cyclone: `Coastal Cyclone (${(state.cycloneSeverity || 'cat4').toUpperCase()}, ${state.cycloneSurgeKm} km reach)`,
    grid_trip: 'Baseload Thermal Grid Trip',
    normal: 'Nominal Operating Baseline'
  };
  scenEl.textContent = `${scenNames[state.activeScenario] || state.activeScenario} • ${state.activeRegion.toUpperCase()} at T+${state.simTime}h`;

  const badAssets = regAssets.filter(a => a.status !== 'operational');
  const disrupted = regAssets.filter(a => a.status === 'disrupted');
  if (regAssets.length === 0) {
    vulnEl.textContent = 'No simulated assets in selected bounding region.';
  } else if (badAssets.length === 0) {
    vulnEl.textContent = `All ${regAssets.length} simulated assets nominal (100% capacity).`;
  } else {
    const topDown = (disrupted.length ? disrupted : badAssets).slice(0, 2).map(a => a.id).join(', ');
    vulnEl.textContent = `${disrupted.length} disrupted, ${badAssets.length - disrupted.length} on backup/degraded (${topDown}${badAssets.length > 2 ? '...' : ''}) via spatial exposure & upstream cascades.`;
  }

  const plan = state.optimizationPlan || {};
  const feasible = (plan.actions || []).filter(a => a.is_feasible);
  if (feasible.length > 0) {
    const top = feasible[0];
    recEl.textContent = `#1 Deploy to ${top.asset_id} (${top.scheduled_start_hr ?? 0}h–${top.scheduled_finish_hr ?? top.repair_time_hrs ?? 4}h) — unlocks ${top.downstream_beneficiaries_count} downstream nodes.`;
  } else if (badAssets.length === 0) {
    recEl.textContent = 'No dispatch required; standby monitoring active.';
  } else {
    recEl.textContent = 'Infeasible under current shift/equipment limits; relax bottlenecks in Resource Planner.';
  }
  const netGain = plan.net_resilience_gain_pct ?? 0;
  const dirGain = plan.direct_resilience_gain_pct ?? 0;
  const indGain = plan.indirect_resilience_gain_pct ?? 0;
  upliftEl.textContent = `Net Uplift: +${netGain}% (${dirGain}% direct + ${indGain}% cascade)`;
}

window.runGuidedDemoStage = async function(stage) {
  closeGuidedTourModal();
  if (state.activeRegion !== 'bhimavaram') {
    await selectRegion('bhimavaram');
  }
  if (stage === 1) {
    setDisasterScenario('flood');
    switchTab('map');
    showToast('Stage 1: Bhimavaram Flood Polygon spatial intersection at T+0h.', 'info');
  } else if (stage === 2) {
    setDisasterScenario('flood');
    state.simTime = 4;
    updateClockDisplay();
    await fetchSimulationState();
    switchTab('graph');
    showToast('Stage 2: Advanced Flood clock to T+4h — observe battery depletion cascades.', 'warning');
  } else if (stage === 3) {
    setDisasterScenario('cyclone');
    state.simTime = 2;
    updateClockDisplay();
    await fetchSimulationState();
    switchTab('recovery');
    await runCounterfactualAdvisorUI();
    showToast('Stage 3: Cat-4 Cyclone recovery queue & T4.1 bottleneck counterfactuals.', 'success');
  } else if (stage === 4) {
    switchTab('analytics');
    await runSensitivityAnalysisUI();
    showToast('Stage 4: M2.4 ±20% Bounded Sensitivity Sweep (synthetic parameter envelope).', 'info');
  }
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
    const cap = a.operational_capacity ?? (a.status === 'operational' ? 100 : 0);
    totalWeight += (a.criticality || 1);
    healthyWeight += (a.criticality || 1) * (cap / 100);
  });
  const resilience = totalWeight > 0 ? Math.round((healthyWeight / totalWeight) * 100) : 0;

  const sectorStats = ['PWR', 'WTR', 'MED', 'TEL', 'TRN'].map(sec => {
    const items = regAssets.filter(a => a.sector === sec);
    const avgCap = items.length > 0
      ? Math.round(items.reduce((acc, a) => acc + (a.operational_capacity ?? (a.status === 'operational' ? 100 : 0)), 0) / items.length)
      : 0;
    return { sector: sec, count: items.length, avgCap };
  });

  const plan = state.optimizationPlan || {};
  const solverLabel = plan.solver_engine || 'Heuristic Priority Dispatch Engine';
  const actions = plan.actions || [];
  const alloc = plan.allocated_resources || {};
  const activeComp = (plan.strategy_comparisons || []).find(c => c.strategy_id === (plan.active_strategy || state.activeStrategy));
  const projectedLift = activeComp?.projected_resilience_gain || '+0.0%';

  container.innerHTML = `
    <div class="space-y-4 text-xs font-sans text-slate-300">
      <div class="flex items-center justify-between border-b border-slate-700 pb-2">
        <div>
          <h2 class="text-base font-bold text-white">DIGITWIN Executive Disaster Assessment</h2>
          <p class="text-[11px] text-slate-400">Jurisdiction: <strong class="text-cyan-400 uppercase">${escapeHtml(state.activeRegion)}</strong> • Active Hazard: <strong class="text-amber-400">${escapeHtml(state.activeScenario.toUpperCase())}</strong> • Time: <strong class="text-slate-200 font-mono">T+${state.simTime}h</strong></p>
        </div>
        <div class="text-right font-mono text-[11px]">
          <div>Generated: ${new Date().toLocaleString()}</div>
          <div class="${resilience >= 70 ? 'text-emerald-400' : resilience >= 40 ? 'text-amber-400' : 'text-rose-400'} font-bold">Grid Resilience: ${resilience}%</div>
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

      <div class="grid grid-cols-5 gap-1.5 text-center font-mono">
        ${sectorStats.map(s => `
          <div class="p-1.5 rounded bg-slate-900/80 border border-slate-800">
            <div class="text-[10px] text-slate-400">${s.sector} (${s.count})</div>
            <div class="font-bold ${s.avgCap >= 75 ? 'text-emerald-400' : s.avgCap >= 40 ? 'text-amber-400' : 'text-rose-400'}">${s.count > 0 ? s.avgCap + '%' : 'N/A'}</div>
          </div>
        `).join('')}
      </div>

      <div class="p-2.5 rounded-lg bg-slate-900/80 border border-slate-800 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
        <span class="text-slate-400">Allocated Fleet: <strong class="text-cyan-300">${alloc.teams ?? 0}/${state.resources.teams} Teams</strong> • <strong class="text-cyan-300">${alloc.vehicles ?? 0}/${state.resources.vehicles} Vehicles</strong> • <strong class="text-cyan-300">${alloc.techs ?? 0}/${state.resources.techs} Techs</strong></span>
        <span class="text-emerald-400 font-semibold">Projected Resilience Lift: ${escapeHtml(projectedLift)}</span>
      </div>

      <div>
        <h4 class="font-bold text-white mb-1.5 uppercase font-mono text-[11px]">Priority Restoration Queue (${escapeHtml(solverLabel)})</h4>
        <div class="max-h-48 overflow-y-auto border border-slate-800 rounded-lg">
          <table class="w-full text-left text-[11px]">
            <thead class="bg-slate-900 text-slate-400 sticky top-0 font-mono">
              <tr><th class="p-1.5">Rank</th><th class="p-1.5">Asset</th><th class="p-1.5">Sector</th><th class="p-1.5">Score</th><th class="p-1.5">Status</th></tr>
            </thead>
            <tbody>
              ${actions.length > 0 ? actions.map(act => `
                <tr class="border-t border-slate-800">
                  <td class="p-1.5 font-bold font-mono text-cyan-400">#${act.priority_rank}</td>
                  <td class="p-1.5 font-semibold text-white">${escapeHtml(act.asset_name)}</td>
                  <td class="p-1.5">${escapeHtml(act.sector)}</td>
                  <td class="p-1.5 font-mono">${act.restoration_score}</td>
                  <td class="p-1.5 font-bold ${act.is_feasible ? 'text-emerald-400' : 'text-rose-400'}">${act.is_feasible ? 'DISPATCHED' : 'QUEUED/BLOCKED'}</td>
                </tr>
              `).join('') : `<tr><td colspan="5" class="p-3 text-center text-slate-500 font-mono">No repair actions required under current nominal state.</td></tr>`}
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
  window.scrollTo(0, 0);
  navSidebar.classList.remove('-translate-x-full');
  navSidebar.classList.add('translate-x-0');
  if (sidebarBackdrop) {
    sidebarBackdrop.classList.remove('hidden');
    void sidebarBackdrop.offsetWidth;
    sidebarBackdrop.classList.remove('opacity-0');
    sidebarBackdrop.classList.add('opacity-100');
  }
}

function closeSidebar() {
  if (!navSidebar) return;
  navSidebar.classList.remove('translate-x-0');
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

  if (lat >= 16.46 && lat <= 16.61 && lng >= 81.43 && lng <= 81.57) {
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

window.submitIncident = async function() {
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
  } else if (lat >= 16.46 && lat <= 16.61 && lng >= 81.43 && lng <= 81.57) {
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
  await fetchSimulationState();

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
  const modeMsg = state.ortoolsAvailable
    ? 'Solving optimal restoration plan via Google OR-Tools MIP...'
    : 'Evaluating recovery priority plan via Heuristic Knapsack Solver...';
  showToast(modeMsg, 'info');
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
  currentGraphZoom = Math.max(0.5, Math.min(2.2, currentGraphZoom * factor));
  svg.style.transform = `scale(${currentGraphZoom})`;
  svg.style.transformOrigin = '0 0';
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

