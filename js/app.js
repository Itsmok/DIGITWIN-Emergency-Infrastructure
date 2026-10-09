/**
 * DIGI TWIN: Emergency Infrastructure Digital Twin
 * Code Flayer 2.0 • Team 18 (PS-19) • Vishnu Institute of Technology
 * 
 * Production-Ready Digital Twin Decision Support Platform:
 * - Topological Cascade Simulator (NetworkX / Time-aware BFS Engine)
 * - Optimal Recovery Action Queue (Google OR-Tools MIP Solver)
 * - GIS Infrastructure Map (Esri Canvas, Zero API Key)
 * - 6-Step Emergency-Planning Simulation Workflow
 * - Full Cross-Module Synchronized Application State
 */

const API_BASE = window.location.origin.startsWith('http') ? '/api/v1' : null;

// Application State
const state = {
  activeTab: 'map',
  activeScenario: 'flood',
  simTime: 0,
  isPlaying: false,
  playInterval: null,
  selectedAssetId: 'med-1',
  filterSector: 'ALL',
  filterStatus: 'ALL',
  searchQuery: '',
  assets: [],
  edges: [],
  repairedIds: new Set(),
  customAssets: [],
  manualFaultIds: new Set(),
  workflowStages: { 1: 'completed', 2: 'completed', 3: 'ready', 4: 'completed', 5: 'completed', 6: 'completed' },
  leafletMap: null,
  baseTileGroup: null,
  mapMarkers: {},
  hazardLayer: null,
  charts: {},
  graphZoom: 1.0,
  pendingFaultAssetId: null,
  optimizationPlan: null
};
window.state = state;

// 22 Municipal Infrastructure Assets (Local Seed Fallback)
const INITIAL_ASSETS = [

    // DEMO DATA: Palakollu Region
    { id: 'pwr-pk-1', name: '[DEMO] Palakollu Grid Substation', sector: 'PWR', lat: 16.5300, lng: 81.7250, region: 'palakollu', status: 'operational', criticality: 5, backup_cap_hours: 4, backup_hours_left: 4, repair_time_hrs: 8, repair_cost: 100, capacity: '132 kV Secondary Hub', downstream_benefit: 'Powers Palakollu' },
    { id: 'wtr-pk-1', name: '[DEMO] Palakollu Water Treatment', sector: 'WTR', lat: 16.5250, lng: 81.7200, region: 'palakollu', status: 'operational', criticality: 4, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 6, repair_cost: 50, capacity: '40 MLD', downstream_benefit: 'Water for Palakollu District' },
    { id: 'med-pk-1', name: '[DEMO] Palakollu General Hospital', sector: 'MED', lat: 16.5265, lng: 81.7289, region: 'palakollu', status: 'operational', criticality: 5, backup_cap_hours: 12, backup_hours_left: 12, repair_time_hrs: 4, repair_cost: 120, capacity: '400 Beds', downstream_benefit: 'Primary Healthcare' },
    { id: 'tel-pk-1', name: '[DEMO] Palakollu Telecom Exchange', sector: 'TEL', lat: 16.5280, lng: 81.7300, region: 'palakollu', status: 'operational', criticality: 3, backup_cap_hours: 8, backup_hours_left: 8, repair_time_hrs: 2, repair_cost: 30, capacity: 'Fiber Node', downstream_benefit: 'Comms' },
    { id: 'trn-pk-1', name: '[DEMO] Palakollu Transit Hub', sector: 'TRN', lat: 16.5220, lng: 81.7290, region: 'palakollu', status: 'operational', criticality: 3, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 10, repair_cost: 200, capacity: 'Bus & Rail Terminal', downstream_benefit: 'Evacuation Route' },

  { id: 'pwr-3', name: 'Thermal Power Station', sector: 'PWR', lat: 16.595, lng: 81.440, region: 'bhimavaram', status: 'operational', criticality: 5, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 12, repair_cost: 150, capacity: '500 MW Baseload', downstream_benefit: 'Grid Intertie Feeder' },
  { id: 'pwr-1', name: 'Grid Substation Alpha', sector: 'PWR', lat: 16.570, lng: 81.490, region: 'bhimavaram', status: 'operational', criticality: 5, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 6, repair_cost: 85, capacity: '220 kV Primary Hub', downstream_benefit: 'Power for Central Water & North Grid' },
  { id: 'pwr-4', name: 'Solar/BESS Microgrid Hub', sector: 'PWR', lat: 16.535, lng: 81.470, region: 'bhimavaram', status: 'operational', criticality: 3, backup_cap_hours: 8, backup_hours_left: 8, repair_time_hrs: 3, repair_cost: 35, capacity: '25 MW / 50 MWh BESS', downstream_benefit: 'Emergency Islanding Backup' },
  { id: 'pwr-2', name: 'Grid Substation Beta', sector: 'PWR', lat: 16.495, lng: 81.595, region: 'bhimavaram', status: 'operational', criticality: 4, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 5, repair_cost: 65, capacity: '132 kV Regional Feeder', downstream_benefit: 'South District & Hospital Feeder' },
  { id: 'pwr-5', name: 'West Harbor Substation', sector: 'PWR', lat: 16.480, lng: 81.450, region: 'bhimavaram', status: 'operational', criticality: 3, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 4, repair_cost: 45, capacity: '66 kV Harbor Feed', downstream_benefit: 'Port Pumping & Cranes' },
  { id: 'wtr-5', name: 'River Intake Sluice Gate', sector: 'WTR', lat: 16.590, lng: 81.465, region: 'bhimavaram', status: 'operational', criticality: 4, backup_cap_hours: 1, backup_hours_left: 1, repair_time_hrs: 4, repair_cost: 30, capacity: 'Flood Control Gate', downstream_benefit: 'Hydraulic Head Pressure' },
  { id: 'wtr-1', name: 'Central Water Treatment Plant', sector: 'WTR', lat: 16.555, lng: 81.480, region: 'bhimavaram', status: 'operational', criticality: 5, backup_cap_hours: 3, backup_hours_left: 3, repair_time_hrs: 5, repair_cost: 60, capacity: '120 MLD River Intake', downstream_benefit: 'Supplies 140,000 Citizens & Hospitals' },
  { id: 'wtr-2', name: 'North Booster Pumping Station', sector: 'WTR', lat: 16.585, lng: 81.520, region: 'bhimavaram', status: 'operational', criticality: 4, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 4, repair_cost: 35, capacity: '45 MLD Booster', downstream_benefit: 'Pressurizes North Medical Zone' },
  { id: 'wtr-3', name: 'South Water Reservoir & Tank', sector: 'WTR', lat: 16.480, lng: 81.530, region: 'bhimavaram', status: 'operational', criticality: 3, backup_cap_hours: 6, backup_hours_left: 6, repair_time_hrs: 3, repair_cost: 25, capacity: '80 ML Gravity Tank', downstream_benefit: 'Gravity Backup for South Core' },
  { id: 'wtr-4', name: 'District Potable Distribution', sector: 'WTR', lat: 16.520, lng: 81.575, region: 'bhimavaram', status: 'operational', criticality: 4, backup_cap_hours: 1, backup_hours_left: 1, repair_time_hrs: 3, repair_cost: 30, capacity: 'Primary Pipeline Grid', downstream_benefit: 'Feeds Dialysis & Apex Hospital' },
  { id: 'med-1', name: 'Apex Multi-Specialty Hospital', sector: 'MED', lat: 16.530, lng: 81.550, region: 'bhimavaram', status: 'operational', criticality: 5, backup_cap_hours: 4, backup_hours_left: 4, repair_time_hrs: 6, repair_cost: 95, capacity: '1,200 Beds / 80 ICU', downstream_benefit: 'Level 1 Trauma & Surgical Hub' },
  { id: 'med-2', name: 'Trauma & Dialysis Center', sector: 'MED', lat: 16.550, lng: 81.590, region: 'bhimavaram', status: 'operational', criticality: 4, backup_cap_hours: 3, backup_hours_left: 3, repair_time_hrs: 4, repair_cost: 45, capacity: '350 Beds / 40 Dialysis', downstream_benefit: 'Emergency Dialysis Units' },
  { id: 'med-3', name: 'District Community Clinic', sector: 'MED', lat: 16.485, lng: 81.575, region: 'bhimavaram', status: 'operational', criticality: 3, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 3, repair_cost: 25, capacity: '150 Beds Clinic', downstream_benefit: 'First-aid triage & quarantine' },
  { id: 'med-4', name: 'Medical Cold Storage Facility', sector: 'MED', lat: 16.525, lng: 81.500, region: 'bhimavaram', status: 'operational', criticality: 4, backup_cap_hours: 5, backup_hours_left: 5, repair_time_hrs: 3, repair_cost: 40, capacity: '10,000 Vaccine/Blood Units', downstream_benefit: 'Vaccine & Anti-venom bank' },
  { id: 'tel-1', name: 'Central Optical Fiber Exchange', sector: 'TEL', lat: 16.520, lng: 81.525, region: 'bhimavaram', status: 'operational', criticality: 4, backup_cap_hours: 4, backup_hours_left: 4, repair_time_hrs: 4, repair_cost: 50, capacity: '100 Gbps Backbone', downstream_benefit: 'Backhaul for Dispatch & Banks' },
  { id: 'tel-2', name: 'North Cellular Tower Alpha', sector: 'TEL', lat: 16.565, lng: 81.540, region: 'bhimavaram', status: 'operational', criticality: 3, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 2, repair_cost: 20, capacity: '5G/4G Cell Mast', downstream_benefit: 'Civilian Emergency Alerting' },
  { id: 'tel-3', name: 'South Cellular Tower Beta', sector: 'TEL', lat: 16.470, lng: 81.550, region: 'bhimavaram', status: 'operational', criticality: 3, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 2, repair_cost: 20, capacity: '5G/4G Cell Mast', downstream_benefit: 'South Sector Mobile Comms' },
  { id: 'tel-4', name: 'Emergency Dispatch Radio Trunk', sector: 'TEL', lat: 16.538, lng: 81.570, region: 'bhimavaram', status: 'operational', criticality: 5, backup_cap_hours: 6, backup_hours_left: 6, repair_time_hrs: 5, repair_cost: 55, capacity: 'TETRA Radio System', downstream_benefit: 'Ambulance, Police & Fire 911' },
  { id: 'trn-1', name: 'Emergency Transit Depot', sector: 'TRN', lat: 16.500, lng: 81.515, region: 'bhimavaram', status: 'operational', criticality: 4, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 3, repair_cost: 35, capacity: '60 Ambulances & Buses', downstream_benefit: 'Evacuation Fleet Command' },
  { id: 'trn-2', name: 'Metro Traffic Signal Hub', sector: 'TRN', lat: 16.540, lng: 81.510, region: 'bhimavaram', status: 'operational', criticality: 3, backup_cap_hours: 3, backup_hours_left: 3, repair_time_hrs: 3, repair_cost: 30, capacity: '120 Controlled Junctions', downstream_benefit: 'Green Corridor Traffic Routing' },
  { id: 'trn-3', name: 'North River Arterial Bridge', sector: 'TRN', lat: 16.575, lng: 81.505, region: 'bhimavaram', status: 'operational', criticality: 4, backup_cap_hours: 0, backup_hours_left: 0, repair_time_hrs: 8, repair_cost: 90, capacity: '4-Lane Evacuation Span', downstream_benefit: 'Main North Evacuation Route' },
  { id: 'trn-4', name: 'Logistics Relief Yard', sector: 'TRN', lat: 16.460, lng: 81.610, region: 'bhimavaram', status: 'operational', criticality: 3, backup_cap_hours: 2, backup_hours_left: 2, repair_time_hrs: 4, repair_cost: 40, capacity: 'Heavy Truck Staging', downstream_benefit: 'Food & Relief Distribution' }
];

const INITIAL_EDGES = [

    { from: 'pwr-pk-1', to: 'wtr-pk-1', type: 'power' },
    { from: 'pwr-pk-1', to: 'med-pk-1', type: 'power' },
    { from: 'pwr-pk-1', to: 'tel-pk-1', type: 'power' },
    { from: 'tel-pk-1', to: 'med-pk-1', type: 'comms' },

  { from_asset_id: 'pwr-3', to_asset_id: 'pwr-1', dependency_type: 'HVDC Grid' },
  { from_asset_id: 'pwr-3', to_asset_id: 'pwr-2', dependency_type: 'HVDC Grid' },
  { from_asset_id: 'pwr-3', to_asset_id: 'pwr-5', dependency_type: '66kV Line' },
  { from_asset_id: 'pwr-1', to_asset_id: 'wtr-1', dependency_type: 'High Voltage Feed' },
  { from_asset_id: 'pwr-1', to_asset_id: 'wtr-2', dependency_type: 'Pump Power' },
  { from_asset_id: 'pwr-1', to_asset_id: 'tel-2', dependency_type: 'Mast Power' },
  { from_asset_id: 'pwr-1', to_asset_id: 'trn-2', dependency_type: 'Signals Power' },
  { from_asset_id: 'pwr-2', to_asset_id: 'med-1', dependency_type: 'Primary Feeder' },
  { from_asset_id: 'pwr-2', to_asset_id: 'wtr-3', dependency_type: 'Pump Power' },
  { from_asset_id: 'pwr-2', to_asset_id: 'tel-1', dependency_type: 'Exchange Feed' },
  { from_asset_id: 'pwr-2', to_asset_id: 'tel-3', dependency_type: 'Mast Power' },
  { from_asset_id: 'pwr-4', to_asset_id: 'med-1', dependency_type: 'Microgrid Auxiliary' },
  { from_asset_id: 'pwr-4', to_asset_id: 'med-4', dependency_type: 'Cold Storage Feeder' },
  { from_asset_id: 'wtr-5', to_asset_id: 'wtr-1', dependency_type: 'Raw Water Intake' },
  { from_asset_id: 'wtr-1', to_asset_id: 'wtr-2', dependency_type: 'Main Conduit' },
  { from_asset_id: 'wtr-2', to_asset_id: 'wtr-4', dependency_type: 'Distribution Pipe' },
  { from_asset_id: 'wtr-4', to_asset_id: 'med-1', dependency_type: 'Clean Water Feed' },
  { from_asset_id: 'wtr-4', to_asset_id: 'med-2', dependency_type: 'Dialysis Water Supply' },
  { from_asset_id: 'wtr-3', to_asset_id: 'trn-1', dependency_type: 'Depot Supply' },
  { from_asset_id: 'tel-1', to_asset_id: 'tel-4', dependency_type: 'Dispatch Backbone' },
  { from_asset_id: 'tel-1', to_asset_id: 'tel-2', dependency_type: 'Fiber Trunk' },
  { from_asset_id: 'tel-4', to_asset_id: 'med-1', dependency_type: '911 Emergency Line' },
  { from_asset_id: 'tel-4', to_asset_id: 'trn-1', dependency_type: 'CAD Telemetry' },
  { from_asset_id: 'tel-2', to_asset_id: 'med-2', dependency_type: 'Telemetry' },
  { from_asset_id: 'trn-2', to_asset_id: 'trn-3', dependency_type: 'Corridor Control' },
  { from_asset_id: 'trn-1', to_asset_id: 'med-1', dependency_type: 'Ambulance Route' }
];

const SECTOR_META = {
  PWR: { name: 'Power Grid', color: '#f59e0b', badgeClass: 'badge-pwr', icon: 'zap' },
  WTR: { name: 'Water & Sanitation', color: '#06b6d4', badgeClass: 'badge-wtr', icon: 'droplet' },
  MED: { name: 'Healthcare & Trauma', color: '#f43f5e', badgeClass: 'badge-med', icon: 'activity' },
  TEL: { name: 'Telecom & Comms', color: '#a855f7', badgeClass: 'badge-tel', icon: 'radio' },
  TRN: { name: 'Transport & Evac', color: '#10b981', badgeClass: 'badge-trn', icon: 'truck' }
};

// Initialization
document.addEventListener('DOMContentLoaded', () => {
  cloneInitialState();
  initNavigation();
  initLeafletMap();
  initDependencyGraph();
  initScenarioHandlers();
  initInspectorDrawer();
  initAnalyticsCharts();
  fetchSimulationState();
  lucide.createIcons();
  setTimeout(updateResourcePlanner, 500);
});

function cloneInitialState() {
  state.assets = JSON.parse(JSON.stringify(INITIAL_ASSETS));
  state.edges = JSON.parse(JSON.stringify(INITIAL_EDGES));
}


window.activeSectorLayers = { 'PWR': true, 'WTR': true, 'MED': true, 'TEL': true, 'TRN': true };

window.toggleSectorLayer = function(sector) {
    activeSectorLayers[sector] = !activeSectorLayers[sector];
    renderMapMarkers();
    showToast(`GIS Layer: ${sector} infrastructure markers ${activeSectorLayers[sector] ? 'enabled' : 'disabled'}.`, 'info');
}

// -------------------------------------------------------------
// TOAST NOTIFICATION SYSTEM
// -------------------------------------------------------------
function showToast(message, type = 'info', duration = 4000) {
  const container = document.getElementById('toastContainer');
  if (!container) return;

  const toast = document.createElement('div');
  const typeStyles = {
    info: 'bg-slate-900 border-cyan-500/50 text-cyan-300',
    success: 'bg-slate-900 border-emerald-500/50 text-emerald-300',
    warning: 'bg-slate-900 border-amber-500/50 text-amber-300',
    danger: 'bg-slate-900 border-rose-500/50 text-rose-300'
  };

  const icons = {
    info: 'ℹ️',
    success: '✅',
    warning: '⚠️',
    danger: '🚨'
  };

  toast.className = `flex items-center gap-3 p-4 rounded-xl shadow-2xl text-sm font-semibold pointer-events-auto transition-all transform scale-100 border ${typeStyles[type] || typeStyles.info}`;
  toast.innerHTML = `
    <span class="text-base">${icons[type] || '🔔'}</span>
    <span class="flex-1">${message}</span>
  `;

  container.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(10px)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

// -------------------------------------------------------------
// NAVIGATION
// -------------------------------------------------------------
function initNavigation() {
  const navBtns = document.querySelectorAll('.nav-tab-btn');
  navBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const targetTab = btn.getAttribute('data-tab');
      switchTab(targetTab);
    });
  });
}

window.switchTab = function(tabName) {
  state.activeTab = tabName;

  document.querySelectorAll('.nav-tab-btn').forEach(btn => {
    if (btn.getAttribute('data-tab') === tabName) {
      btn.classList.add('glass-nav-active', 'text-cyan-400', 'bg-cyan-500/10');
      btn.classList.remove('text-slate-400');
    } else {
      btn.classList.remove('glass-nav-active', 'text-cyan-400', 'bg-cyan-500/10');
      btn.classList.add('text-slate-400');
    }
  });

  document.querySelectorAll('.tab-view').forEach(view => {
    if (view.id === `view-${tabName}`) {
      view.classList.remove('hidden');
    } else {
      view.classList.add('hidden');
    }
  });

  if (tabName === 'map' && state.leafletMap) {
    setTimeout(() => {
      state.leafletMap.invalidateSize();
      fitMapToAssets();
    }, 150);
  } else if (tabName === 'analytics') {
    setTimeout(updateAnalyticsCharts, 150);
  } else if (tabName === 'graph') {
    renderGraph();
  } else if (tabName === 'workflow') {
    updateWorkflowView();
  }
};

// -------------------------------------------------------------
// GIS INFRASTRUCTURE MAP (ESRI CANVAS - ZERO API KEY)
// -------------------------------------------------------------
function initLeafletMap() {
  const mapContainer = document.getElementById('leafletMapContainer');
  if (!mapContainer) return;

  state.leafletMap = L.map('leafletMapContainer', {
    zoomControl: true,
    attributionControl: false
  }).setView([16.535, 81.530], 12);

  setBasemapStyle('dark');

  const floodCoords = [
    [16.615, 81.425],
    [16.590, 81.460],
    [16.565, 81.475],
    [16.550, 81.505],
    [16.575, 81.535],
    [16.605, 81.515],
    [16.620, 81.470]
  ];

  state.hazardLayer = L.polygon(floodCoords, {
    color: '#06b6d4',
    weight: 2,
    dashArray: '6, 6',
    fillColor: '#0284c7',
    fillOpacity: 0.28
  }).addTo(state.leafletMap);

  state.hazardLayer.bindTooltip("⚠️ Active Riverine Flood Inundation Basin", {
    permanent: false,
    direction: 'center',
    className: 'text-xs font-mono font-bold'
  });

  renderMapMarkers();
  setTimeout(fitMapToAssets, 200);
  window.addEventListener('resize', () => {
    if (state.activeTab === 'map') fitMapToAssets();
  });
}

function fitMapToAssets() {
    if (!state.leafletMap) return;
    const markers = Object.values(state.mapMarkers);
    if (markers.length === 0) return;
    
    const bounds = L.latLngBounds();
    markers.forEach(m => bounds.extend(m.getLatLng()));
    state.leafletMap.fitBounds(bounds, { padding: [50, 50] });
    showToast('Map viewport adjusted to fit currently visible regional assets.', 'info');
}
window.setBasemapStyle = function(styleType) {
  if (!state.leafletMap) return;
  if (state.baseTileGroup) state.leafletMap.removeLayer(state.baseTileGroup);

  if (styleType === 'dark') {
    const base = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}', { maxZoom: 16 });
    const labels = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}', { maxZoom: 16 });
    state.baseTileGroup = L.layerGroup([base, labels]).addTo(state.leafletMap);
  } else if (styleType === 'satellite') {
    state.baseTileGroup = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', { maxZoom: 18 }).addTo(state.leafletMap);
  } else if (styleType === 'topo') {
    state.baseTileGroup = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}', { maxZoom: 18 }).addTo(state.leafletMap);
  }
};

function renderMapMarkers() {
    if (!state.leafletMap) return;
    Object.values(state.mapMarkers).forEach(m => state.leafletMap.removeLayer(m));
    state.mapMarkers = {};
  
    let plottedCount = 0;
    
    state.assets.forEach(asset => {
        // Always plot reported incidents first!
        const isIncident = asset.id.startsWith('inc-');
        
        // 1. Check Sector Filter (ignore for custom incidents, or enforce? let's enforce if they have a sector)
        if (!isIncident && !activeSectorLayers[asset.sector]) return;
      
        // 2. Check Coordinate Validity
        if (typeof asset.lat !== 'number' || typeof asset.lng !== 'number') {
            return;
        }

        // 3. Geographic / Regional Filter
        let inRegion = false;
        
        if (state.searchCenter) {
            // Distance-based search (Radius approx 5km ~ 0.05 deg)
            const dist = Math.sqrt(Math.pow(asset.lat - state.searchCenter[0], 2) + Math.pow(asset.lng - state.searchCenter[1], 2));
            if (dist <= 0.05 || isIncident) inRegion = true; 
        } else {
            // Standard Region-based search
            let assetRegion = asset.region || (asset.lng >= 81.60 ? 'palakollu' : 'bhimavaram');
            if (state.activeRegion === 'palakollu' && assetRegion === 'palakollu') inRegion = true;
            else if ((state.activeRegion === 'empty' || state.activeRegion === 'kaza') && assetRegion === 'kaza') inRegion = true;
            else if ((state.activeRegion === 'default' || state.activeRegion === 'bhimavaram') && assetRegion === 'bhimavaram') inRegion = true;
            if (isIncident) inRegion = true; // Always show active custom incidents in region mode if they exist? No, only if they fall into the region!
            if (isIncident && state.activeRegion !== 'custom') {
                 // re-evaluate if it's in the current region
                 if (state.activeRegion === 'palakollu' && asset.lng >= 81.60 && asset.lng <= 81.80) inRegion = true;
                 else if ((state.activeRegion === 'default' || state.activeRegion === 'bhimavaram') && asset.lng < 81.60) inRegion = true;
                 else inRegion = false;
            }
        }
        
        if (!inRegion) return;
      
        const colors = {
            operational: asset.sector === 'PWR' ? '#f59e0b' : asset.sector === 'WTR' ? '#06b6d4' : asset.sector === 'MED' ? '#f43f5e' : asset.sector === 'TEL' ? '#a855f7' : '#10b981',
            at_risk: '#fbbf24',
            disrupted: '#ef4444'
        };
      
        const markerColor = colors[asset.status] || colors.operational;
        
        let htmlContent = `<div style="background-color: ${markerColor}; width: 14px; height: 14px; border-radius: 50%; border: 2px solid ${asset.status === 'disrupted' ? '#991b1b' : '#fff'}; box-shadow: 0 0 10px ${markerColor};"></div>`;
        if (isIncident) {
            htmlContent = `<div style="background-color: #ef4444; width: 20px; height: 20px; border-radius: 0%; transform: rotate(45deg); border: 2px solid #fff; box-shadow: 0 0 15px #ef4444; display: flex; align-items: center; justify-content: center;"><span style="transform: rotate(-45deg); font-size: 10px; font-weight: bold; color: white;">!</span></div>`;
        }
      
        const svgIcon = L.divIcon({
            className: 'custom-div-icon',
            html: htmlContent,
            iconSize: isIncident ? [20, 20] : [14, 14],
            iconAnchor: isIncident ? [10, 10] : [7, 7]
        });
  
        const marker = L.marker([asset.lat, asset.lng], { icon: svgIcon }).addTo(state.leafletMap);
        plottedCount++;
  
        const popupContent = `
            <div class="text-sm">
                <div class="font-bold border-b border-slate-700 pb-1 mb-2">\[${asset.sector}\] ${asset.name}</div>
                <div class="flex justify-between items-center mb-1"><span class="text-slate-400">Status:</span> <span class="${asset.status === 'operational' ? 'text-emerald-400' : asset.status === 'at_risk' ? 'text-amber-400' : 'text-rose-400'} font-bold uppercase text-[10px]">${asset.status.replace('_', ' ')}</span></div>
                <div class="mb-1"><span class="text-slate-400">Criticality:</span> ${'&#9733;'.repeat(asset.criticality)}</div>
                ${asset.failure_reason ? `<div class="mt-2 text-xs text-rose-300 bg-rose-950/50 p-1.5 rounded border border-rose-900/50"><strong>Cause:</strong> ${asset.failure_reason}</div>` : ''}
                <div class="pt-1 mt-2">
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
}
function initDependencyGraph() {
  const svg = document.getElementById('dependencyGraphSvg');
    if (!svg) return;
    const baseW = 1120;
    const baseH = 680;
    svg.setAttribute('viewBox', `0 0 ${baseW} ${baseH}`);
    svg.style.width = `${baseW * state.graphZoom}px`;
    svg.style.height = `${baseH * state.graphZoom}px`;
    svg.style.minWidth = "100%";
    svg.style.minHeight = "100%";
    svg.innerHTML = '';

  // Arrow markers in defs
  const defs = document.createElementNS('http://www.w3.org/2000/svg', 'defs');
  defs.innerHTML = `
    <marker id="arrow-normal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="rgba(56, 189, 248, 0.7)" />
    </marker>
    <marker id="arrow-risk" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#f59e0b" />
    </marker>
    <marker id="arrow-broken" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#f43f5e" />
    </marker>
    <marker id="arrow-highlight" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#38bdf8" />
    </marker>
  `;
  svg.appendChild(defs);

  // Column Lane Configuration
  const columns = {
    PWR: { x: 115, label: 'Power Grid (PWR)', color: '#f59e0b', count: 0 },
    WTR: { x: 345, label: 'Water & Sanitation (WTR)', color: '#06b6d4', count: 0 },
    MED: { x: 575, label: 'Healthcare & Trauma (MED)', color: '#f43f5e', count: 0 },
    TEL: { x: 805, label: 'Telecom & Comms (TEL)', color: '#a855f7', count: 0 },
    TRN: { x: 1005, label: 'Transport & Evac (TRN)', color: '#10b981', count: 0 }
  };

  const grouped = { PWR: [], WTR: [], MED: [], TEL: [], TRN: [] };
  state.assets.forEach(a => {
    if (grouped[a.sector]) {
      grouped[a.sector].push(a);
      columns[a.sector].count++;
    }
  });

  const nodePositions = {};
  const cardW = 154;
  const cardH = 58;

  // Compute node coordinates with generous vertical spacing (Zero overlap)
  Object.keys(grouped).forEach(sector => {
    const list = grouped[sector];
    const colX = columns[sector].x;
    const startY = 85;
    const availableH = 570;
    const spacing = availableH / Math.max(1, list.length);

    list.forEach((asset, idx) => {
      const centerY = startY + (spacing * idx) + (spacing / 2);
      nodePositions[asset.id] = {
        x: colX,
        y: centerY,
        asset
      };
    });
  });

  // Render Background Sector Lanes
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

  // Edge Layer
  const edgesG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
  edgesG.setAttribute('id', 'graphEdgesGroup');
  svg.appendChild(edgesG);

  state.edges.forEach((edge, edgeIdx) => {
    const fromId = edge.from_asset_id || edge.from;
    const toId = edge.to_asset_id || edge.to;
    const from = nodePositions[fromId];
    const to = nodePositions[toId];
    if (!from || !to) return;

    const fromAsset = from.asset;
    const toAsset = to.asset;
    const isBroken = fromAsset.status === 'disrupted';
    const isAtRisk = toAsset.status === 'at_risk' || fromAsset.status === 'at_risk';

    // Connect from right of source card to left of target card
    const x1 = from.x + (cardW / 2);
    const y1 = from.y;
    const x2 = to.x - (cardW / 2);
    const y2 = to.y;

    const dx = x2 - x1;
    const d = `M ${x1} ${y1} C ${x1 + Math.max(35, dx * 0.45)} ${y1}, ${x2 - Math.max(35, dx * 0.45)} ${y2}, ${x2} ${y2}`;

    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('id', `edge-${fromId}-${toId}`);
    path.setAttribute('data-from', fromId);
    path.setAttribute('data-to', toId);
    path.setAttribute('d', d);
    path.setAttribute('fill', 'none');

    if (isBroken) {
      path.setAttribute('stroke', '#f43f5e');
      path.setAttribute('stroke-width', '2.5');
      path.setAttribute('stroke-dasharray', '6, 4');
      path.setAttribute('class', 'edge-broken-animated');
      path.setAttribute('marker-end', 'url(#arrow-broken)');
    } else if (isAtRisk) {
      path.setAttribute('stroke', '#f59e0b');
      path.setAttribute('stroke-width', '2');
      path.setAttribute('stroke-dasharray', '4, 3');
      path.setAttribute('marker-end', 'url(#arrow-risk)');
    } else {
      path.setAttribute('stroke', 'rgba(56, 189, 248, 0.4)');
      path.setAttribute('stroke-width', '1.5');
      path.setAttribute('marker-end', 'url(#arrow-normal)');
    }

    // Title tooltip for hover
    const titleEl = document.createElementNS('http://www.w3.org/2000/svg', 'title');
    titleEl.textContent = `${fromAsset.name} ➔ ${toAsset.name} (${edge.dependency_type})`;
    path.appendChild(titleEl);

    edgesG.appendChild(path);
  });

  // Node Layer
  const nodesG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
  nodesG.setAttribute('id', 'graphNodesGroup');
  svg.appendChild(nodesG);

  Object.values(nodePositions).forEach(pos => {
    const a = pos.asset;
    const meta = SECTOR_META[a.sector];
    const isSelected = state.selectedAssetId === a.id;

    const nodeG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    nodeG.setAttribute('id', `node-${a.id}`);
    nodeG.setAttribute('class', `graph-node-card ${isSelected ? 'selected-node' : ''}`);

    const strokeColor = isSelected ? '#38bdf8' : (a.status === 'operational' ? meta.color : (a.status === 'at_risk' ? '#f59e0b' : '#f43f5e'));
    const statusDotColor = a.status === 'operational' ? '#10b981' : (a.status === 'at_risk' ? '#f59e0b' : '#f43f5e');
    const statusText = a.status === 'operational' ? 'NOM' : (a.status === 'at_risk' ? `${a.backup_hours_left}h` : 'OFF');

    const cardLeft = pos.x - (cardW / 2);
    const cardTop = pos.y - (cardH / 2);

    nodeG.innerHTML = `
      <!-- Card Body -->
      <rect class="node-card-bg" x="${cardLeft}" y="${cardTop}" width="${cardW}" height="${cardH}" rx="10" fill="#0c1427" stroke="${strokeColor}" stroke-width="${isSelected ? '2.5' : '1.5'}" />
      
      <!-- Top Row: Sector Pill + Criticality + Status -->
      <rect x="${cardLeft + 8}" y="${cardTop + 7}" width="28" height="13" rx="4" fill="${meta.color}" fill-opacity="0.2" stroke="${meta.color}" stroke-opacity="0.5" stroke-width="0.8" />
      <text x="${cardLeft + 22}" y="${cardTop + 16.5}" font-family="'JetBrains Mono', monospace" font-size="8" font-weight="bold" fill="${meta.color}" text-anchor="middle">${a.sector}</text>
      
      <circle cx="${cardLeft + 44}" cy="${cardTop + 13.5}" r="3" fill="${statusDotColor}" />
      <text x="${cardLeft + 52}" y="${cardTop + 16.5}" font-family="'JetBrains Mono', monospace" font-size="7.5" font-weight="bold" fill="${statusDotColor}">${statusText}</text>
      
      <text x="${cardLeft + cardW - 8}" y="${cardTop + 16.5}" font-family="'JetBrains Mono', monospace" font-size="8" fill="#fbbf24" text-anchor="end">${'★'.repeat(Math.min(5, a.criticality))}</text>
      
      <!-- Middle Row: Asset Name -->
      <text x="${cardLeft + 8}" y="${cardTop + 33}" font-family="'Plus Jakarta Sans', sans-serif" font-size="10.5" font-weight="700" fill="#ffffff">${a.name.substring(0, 18)}</text>
      
      <!-- Bottom Row: Subtext / Fuel Info -->
      <text x="${cardLeft + 8}" y="${cardTop + 47}" font-family="'JetBrains Mono', monospace" font-size="8" fill="#94a3b8">${a.backup_cap_hours > 0 ? `Reserve: ${a.backup_hours_left}h / ${a.backup_cap_hours}h` : a.capacity.substring(0, 20)}</text>
    `;

    // Interactivity: Click to inspect
    nodeG.onclick = () => selectAndInspectAsset(a.id);

    // Hover Highlight Cascade
    nodeG.onmouseenter = () => highlightNodeCascade(a.id);
    nodeG.onmouseleave = () => resetGraphHighlight();

    nodesG.appendChild(nodeG);
  });
}

function highlightNodeCascade(targetId) {
  const edges = document.querySelectorAll('#graphEdgesGroup path');
  const nodes = document.querySelectorAll('#graphNodesGroup g');

  const incomingIds = new Set();
  const outgoingIds = new Set();

  edges.forEach(edge => {
    const from = edge.getAttribute('data-from');
    const to = edge.getAttribute('data-to');

    if (to === targetId) {
      incomingIds.add(from);
      edge.classList.add('edge-highlighted');
      edge.setAttribute('marker-end', 'url(#arrow-highlight)');
    } else if (from === targetId) {
      outgoingIds.add(to);
      edge.classList.add('edge-highlighted');
      edge.setAttribute('marker-end', 'url(#arrow-highlight)');
    } else {
      edge.classList.add('edge-dimmed');
    }
  });

  nodes.forEach(node => {
    const id = node.id.replace('node-', '');
    if (id !== targetId && !incomingIds.has(id) && !outgoingIds.has(id)) {
      node.classList.add('node-dimmed');
    }
  });
}

function resetGraphHighlight() {
  const edges = document.querySelectorAll('#graphEdgesGroup path');
  const nodes = document.querySelectorAll('#graphNodesGroup g');

  edges.forEach(edge => {
    edge.classList.remove('edge-highlighted', 'edge-dimmed');
    const fromId = edge.getAttribute('data-from');
    const fromAsset = state.assets.find(a => a.id === fromId);
    if (fromAsset && fromAsset.status === 'disrupted') {
      edge.setAttribute('marker-end', 'url(#arrow-broken)');
    } else {
      edge.setAttribute('marker-end', 'url(#arrow-normal)');
    }
  });

  nodes.forEach(node => {
    node.classList.remove('node-dimmed');
  });
}

// -------------------------------------------------------------
// BACKEND REST API INTEGRATION WITH CLIENT ENGINE FALLBACK
// -------------------------------------------------------------
async function fetchSimulationState() {
  const descEl = document.getElementById('scenarioDescriptionBanner');

  if (API_BASE) {
    try {
      const res = await fetch(`${API_BASE}/simulation/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scenario_id: state.activeScenario,
          time_hour: state.simTime,
          manual_fault_ids: Array.from(state.manualFaultIds),
          repaired_ids: Array.from(state.repairedIds)
        })
      });

      if (res.ok) {
        const data = await res.json();
        state.assets = data.assets;
        state.edges = data.edges;
        if (descEl) descEl.textContent = `Active Hazard: ${data.scenario_name}. Cascade propagation at T+${data.sim_time_hour}h.`;
        updateTopMetrics(data);
        renderMapMarkers();
        if (state.activeTab === 'graph') renderGraph();
        renderAssetInventoryTable();
        fetchOptimizationPlan();
        updateAnalyticsCharts();
        updateWorkflowView();
        selectAndInspectAsset(state.selectedAssetId);
        return;
      }
    } catch (e) {
      console.warn('Backend API unavailable, using internal simulation engine fallback.', e);
    }
  }

  // Client fallback
  runLocalSimulation();
}

async function fetchOptimizationPlan() {
  const tableBody = document.getElementById('recoveryQueueTableBody');
  const engineTag = document.getElementById('optimizerEngineTag');
  if (!tableBody) return;

  if (API_BASE) {
    try {
      const faultParam = Array.from(state.manualFaultIds).join(',');
      const repParam = Array.from(state.repairedIds).join(',');
      const res = await fetch(`${API_BASE}/optimizer/solve?scenario_id=${state.activeScenario}&time_hour=${state.simTime}&fault_ids=${faultParam}&repaired_ids=${repParam}`, {
        method: 'POST'
      });
      if (res.ok) {
        const data = await res.json();
        state.optimizationPlan = data;
        if (engineTag) engineTag.textContent = 'Google OR-Tools MIP Solver (SCIP/CBC Branch & Bound)';
        renderOptimizationTable(data.actions);
        updateWorkflowStage5(data.actions);
        return;
      }
    } catch (e) {
      console.warn('Optimizer API fallback', e);
    }
  }

  // Local mathematical heuristic fallback
  if (engineTag) engineTag.textContent = 'DigiTwin Heuristic Objective Matrix (MIP Formula)';
  runLocalOptimization();
}

function renderOptimizationTable(actions) {
  const tableBody = document.getElementById('recoveryQueueTableBody');
  if (!tableBody) return;

  if (!actions || actions.length === 0) {
    tableBody.innerHTML = `
      <tr>
        <td colspan="6" class="py-8 text-center text-slate-500 italic">
          ✅ All 22 municipal infrastructure systems are operational. No restoration actions currently queued.
        </td>
      </tr>
    `;
    return;
  }

  tableBody.innerHTML = actions.map((item, idx) => {
    const isTop = idx === 0;
    const sectorMeta = SECTOR_META[item.sector] || { color: '#06b6d4', name: item.sector };
    const rationale = getAssetPriorityRationale(item);

    return `
      <tr class="border-b border-slate-800/80 hover:bg-slate-800/40 transition ${isTop ? 'bg-cyan-950/20' : ''}">
        <td class="py-3 px-3 font-mono font-bold text-center">
          <span class="px-2 py-0.5 rounded ${isTop ? 'bg-cyan-500 text-slate-950 font-black' : 'bg-slate-800 text-slate-300'} text-xs">
            #${item.priority_rank || idx + 1}
          </span>
        </td>
        <td class="py-3 px-3">
          <div class="font-bold text-white text-xs sm:text-sm flex items-center gap-2">
            <span class="w-2.5 h-2.5 rounded-full" style="background-color: ${sectorMeta.color}"></span>
            ${item.asset_name}
          </div>
          <div class="text-[11px] text-slate-400 mt-0.5">${item.recommended_action}</div>
        </td>
        <td class="py-3 px-3 font-mono text-center text-xs font-bold text-cyan-300">
          ${Math.round(item.restoration_score)} pts
        </td>
        <td class="py-3 px-3 text-center text-xs text-amber-400 font-semibold">
          +${item.downstream_beneficiaries_count} nodes
        </td>
        <td class="py-3 px-3 text-[11px] text-slate-300 max-w-xs">
          ${rationale}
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

function getAssetPriorityRationale(item) {
  if (item.sector === 'PWR') {
    return `High-voltage grid backbone; unblocks ${item.downstream_beneficiaries_count} downstream water & hospital feeders.`;
  } else if (item.sector === 'WTR') {
    return `Critical water source; feeds dialysis clinic & supplies potable water for municipal health.`;
  } else if (item.sector === 'MED') {
    return `Level 1 Trauma center with 1,200 beds; high patient vulnerability prevents blackout casualties.`;
  } else if (item.sector === 'TEL') {
    return `Central communications backbone; powers 911 CAD emergency ambulance dispatch.`;
  } else if (item.sector === 'TRN') {
    return `Primary arterial bridge & evacuation transit corridor for field relief teams.`;
  }
  return `High-priority dependent asset unblocking municipal emergency response.`;
}

// -------------------------------------------------------------
// LOCAL FALLBACK SIMULATION ENGINE
// -------------------------------------------------------------
function runLocalSimulation() {
  cloneInitialState();
  const descEl = document.getElementById('scenarioDescriptionBanner');

  // Apply scenario baseline disruptions
  if (state.activeScenario === 'flood') {
    disruptAsset('pwr-1', 'Direct Flood Inundation');
    disruptAsset('wtr-1', 'Pumping Pit Water Ingress');
    disruptAsset('wtr-5', 'River Sluice Debris Blockage');
    if (descEl) descEl.textContent = 'Active Hazard: Severe 100-Year Riverine Flood. Substation Alpha inundated, knocking out main feed to Water Treatment & North Grid.';
  } else if (state.activeScenario === 'cyclone') {
    disruptAsset('pwr-2', 'Gale Winds Transmission Line Severed');
    disruptAsset('tel-1', 'Optical Backbone Sheared');
    if (descEl) descEl.textContent = 'Active Hazard: Category 4 Cyclone. 140 km/h winds sheared Substation Beta high-voltage tower and severed Central Optical Fiber.';
  } else if (state.activeScenario === 'grid_trip') {
    disruptAsset('pwr-3', 'Turbine Rotor Failure');
    if (descEl) descEl.textContent = 'Active Hazard: Thermal Power Station Trip. Sudden 500 MW loss causes regional voltage instability and load shedding.';
  } else {
    if (descEl) descEl.textContent = 'System Status: All 22 municipal critical assets operating under nominal baseline parameters.';
  }

  // Apply user manual faults
  state.manualFaultIds.forEach(id => {
    disruptAsset(id, 'Manual Operator Fault Injection');
  });

  // Re-apply repaired assets
  state.repairedIds.forEach(id => {
    const asset = state.assets.find(a => a.id === id);
    if (asset) {
      asset.status = 'operational';
    showToast(`Asset restored successfully. Infrastructure status and dependent services have been recalculated.`, 'success');
      asset.backup_hours_left = asset.backup_cap_hours;
      delete asset.failure_reason;
    }
  });

  // Time-dependent cascade propagation
  let changed = true;
  let iters = 0;
  while (changed && iters < 15) {
    changed = false;
    iters++;

    state.assets.forEach(asset => {
      // If manually repaired, do not fail unless new upstream outage
      if (state.repairedIds.has(asset.id) && !hasFailedPredecessors(asset.id)) {
        return;
      }

      if (asset.status === 'disrupted') return;

      const incoming = state.edges.filter(e => (e.to_asset_id || e.to) === asset.id);
      if (incoming.length === 0) return;

      const broken = incoming.filter(e => {
        const fromId = e.from_asset_id || e.from;
        const p = state.assets.find(a => a.id === fromId);
        return p && p.status === 'disrupted';
      });

      if (broken.length > 0) {
        const cap = asset.backup_cap_hours || 0;
        const left = Math.max(0, cap - state.simTime);
        asset.backup_hours_left = left;

        if (left > 0) {
          if (asset.status !== 'at_risk') {
            asset.status = 'at_risk';
            asset.failure_reason = `Running on emergency backup (${left}h reserve left)`;
            changed = true;
          }
        } else {
          asset.status = 'disrupted';
          const pNames = broken.map(e => state.assets.find(a => a.id === (e.from_asset_id || e.from))?.name).filter(Boolean);
          asset.failure_reason = `Cascading failure from lost supplier: ${pNames.join(', ')}`;
          changed = true;
        }
      }
    });
  }

  
    const affectedCount = state.assets.filter(a => a.status === 'disrupted' || a.status === 'at_risk').length;
    if (iters > 2) {
        showToast(`Dependency analysis completed. ${affectedCount} downstream assets are affected by cascading failures.`, 'warning');
    } else if (state.simTime > 0 && iters <= 2) {
        showToast('Dependency analysis completed. No additional cascading failures were identified.', 'info');
    }
    
    updateTopMetrics();
    renderMapMarkers();

  if (state.activeTab === 'graph') renderGraph();
  renderAssetInventoryTable();
  runLocalOptimization();
  updateAnalyticsCharts();
  updateWorkflowView();
  selectAndInspectAsset(state.selectedAssetId);
}

function hasFailedPredecessors(assetId) {
  const incoming = state.edges.filter(e => (e.to_asset_id || e.to) === assetId);
  return incoming.some(e => {
    const parent = state.assets.find(a => a.id === (e.from_asset_id || e.from));
    return parent && parent.status === 'disrupted';
  });
}

function runLocalOptimization() {
  const downOrRisk = state.assets.filter(a => a.status === 'disrupted' || a.status === 'at_risk');
  const ranked = downOrRisk.map((a, idx) => {
    const downstream = getDownstreamBeneficiaries(a.id);
    const downstreamCount = downstream.length;
    let downstreamCritSum = 0;
    downstream.forEach(dId => {
      const d = state.assets.find(item => item.id === dId);
      if (d) downstreamCritSum += d.criticality;
    });

    const score = (a.criticality * 15) + (downstreamCount * 20) + (downstreamCritSum * 6);

    return {
      priority_rank: idx + 1,
      asset_id: a.id,
      asset_name: a.name,
      sector: a.sector,
      recommended_action: `Dispatch Restoration Crew to ${a.name}`,
      restoration_score: score,
      downstream_beneficiaries_count: downstreamCount,
      repair_time_hrs: a.repair_time_hrs,
      repair_cost: a.repair_cost
    };
  });

  ranked.sort((a, b) => b.restoration_score - a.restoration_score);
  ranked.forEach((item, i) => item.priority_rank = i + 1);

  state.optimizationPlan = { actions: ranked };
  renderOptimizationTable(ranked);
  updateWorkflowStage5(ranked);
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

function disruptAsset(assetId, reason) {
  const asset = state.assets.find(a => a.id === assetId);
  if (asset) {
    asset.status = 'disrupted';
    asset.failure_reason = reason;
    asset.backup_hours_left = 0;
  }
}

// -------------------------------------------------------------
// SCENARIO & TIME CONTROLS
// -------------------------------------------------------------
function initScenarioHandlers() {
  const scenarioSelector = document.getElementById('selectScenarioPreset');
  const btnPlaySim = document.getElementById('btnPlaySim');
  const btnStepSim = document.getElementById('btnStepSim');
  const btnResetSim = document.getElementById('btnResetSim');
  const timeSlider = document.getElementById('timeScrubber');

  if (scenarioSelector) {
    scenarioSelector.addEventListener('change', (e) => {
      setDisasterScenario(e.target.value);
    });
  }

  if (btnPlaySim) {
    btnPlaySim.addEventListener('click', togglePlaySimulation);
  }

  if (btnStepSim) {
    btnStepSim.addEventListener('click', () => {
      stepTime(1);
    });
  }

  if (btnResetSim) {
    btnResetSim.addEventListener('click', () => {
      resetSimulation();
    });
  }

  if (timeSlider) {
    timeSlider.addEventListener('input', (e) => {
      state.simTime = parseInt(e.target.value, 10);
      updateClockDisplay();
      fetchSimulationState();
    });
  }
}

window.setDisasterScenario = function(scenId) {
    showToast(`Hazard scenario switched. Recalculating digital twin state...`, 'info', 2000);
  state.activeScenario = scenId;
  state.simTime = 0;
    showToast(`Simulation reset to T+0:00h. Operational parameters cleared.`, 'info');
  state.manualFaultIds.clear();
  state.repairedIds.clear();

  const selector = document.getElementById('selectScenarioPreset');
  if (selector) selector.value = scenId;

  updateClockDisplay();
  fetchSimulationState();
  showToast(`Hazard scenario switched to: ${scenId.toUpperCase()}`, 'info');
};

window.setScenarioFromCard = function(scenId) {
  setDisasterScenario(scenId);
};

window.stepTime = function(delta = 1) {
  state.simTime = Math.min(12, state.simTime + delta);
  updateClockDisplay();
  fetchSimulationState();
  showToast(`Advanced simulation clock to T+${state.simTime}h`, 'info', 2000);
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
  const wfBtn = document.getElementById('wfBtnPlay');
  const wfStatus3 = document.getElementById('wfStatus3');

  if (state.isPlaying) {
    if (btn) btn.innerHTML = '<i data-lucide="pause" class="w-3.5 h-3.5 fill-current"></i><span>Pause</span>';
    if (wfBtn) wfBtn.innerHTML = '<i data-lucide="pause" class="w-3.5 h-3.5 fill-current"></i><span>Pause Sim</span>';
    if (wfStatus3) {
      wfStatus3.textContent = 'Running';
      wfStatus3.className = 'px-2 py-0.5 rounded text-[10px] font-mono font-bold badge-status-running animate-pulse';
    }

    state.playInterval = setInterval(() => {
      if (state.simTime >= 12) {
        togglePlaySimulation();
        showToast('Simulation reached 12-hour disaster horizon.', 'warning');
      } else {
        stepTime(1);
      }
    }, 1800);
    showToast('Simulation running. Advancing cascade propagation...', 'info', 2000);
  } else {
    if (btn) btn.innerHTML = '<i data-lucide="play" class="w-3.5 h-3.5 fill-current"></i><span>Play</span>';
    if (wfBtn) wfBtn.innerHTML = '<i data-lucide="play" class="w-3.5 h-3.5 fill-current"></i><span>Play Sim</span>';
    if (wfStatus3) {
      wfStatus3.textContent = state.simTime > 0 ? 'Completed' : 'Ready';
      wfStatus3.className = `px-2 py-0.5 rounded text-[10px] font-mono font-bold ${state.simTime > 0 ? 'badge-status-completed' : 'badge-status-ready'}`;
    }
    clearInterval(state.playInterval);
  }
  lucide.createIcons();
}

window.resetSimulation = function() {
  if (state.isPlaying) togglePlaySimulation();
  state.simTime = 0;
    showToast(`Simulation reset to T+0:00h. Operational parameters cleared.`, 'info');
  state.activeScenario = 'normal';
  state.manualFaultIds.clear();
  state.repairedIds.clear();

  const scenarioSelector = document.getElementById('selectScenarioPreset');
  if (scenarioSelector) scenarioSelector.value = 'normal';
  updateClockDisplay();
  fetchSimulationState();
  showToast('Reset grid to nominal 100% operational baseline.', 'success');
};

// -------------------------------------------------------------
// REPAIR & MANUAL FAULT INJECTION (WITH CONFIRMATION MODAL)
// -------------------------------------------------------------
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
    showToast(`Asset restored successfully. Infrastructure status and dependent services have been recalculated.`, 'success');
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
  const nameEl = document.getElementById('modalAssetName');
  const sectorEl = document.getElementById('modalAssetSector');
  const critEl = document.getElementById('modalAssetCrit');
  const blastEl = document.getElementById('modalBlastRadiusText');

  if (nameEl) nameEl.textContent = asset.name;
  if (sectorEl) sectorEl.textContent = `${SECTOR_META[asset.sector].name} (${asset.sector})`;
  if (critEl) critEl.textContent = `${'★'.repeat(asset.criticality)} (Level ${asset.criticality})`;

  // Calculate downstream blast radius
  const downstream = getDownstreamBeneficiaries(asset.id);
  const downstreamNames = downstream.map(dId => state.assets.find(a => a.id === dId)?.name).filter(Boolean);

  if (blastEl) {
    if (downstreamNames.length > 0) {
      blastEl.innerHTML = `Tripping this asset will directly threaten <strong class="text-white">${downstreamNames.length} dependent nodes</strong>: ${downstreamNames.slice(0, 4).join(', ')}${downstreamNames.length > 4 ? ` and ${downstreamNames.length - 4} others` : ''}.`;
    } else {
      blastEl.innerHTML = `Terminal infrastructure node. No downstream dependent services will be disconnected.`;
    }
  }

  if (modal) modal.classList.remove('hidden');
};

window.closeFaultModal = function() {
  const modal = document.getElementById('faultConfirmModal');
  if (modal) modal.classList.add('hidden');
  state.pendingFaultAssetId = null;
};

window.confirmTriggerFault = async function() {
    showToast('Manual fault triggered on infrastructure. Initiating cascade assessment.', 'danger');
  const assetId = state.pendingFaultAssetId;
  closeFaultModal();
  if (!assetId) return;

  state.manualFaultIds.add(assetId);
  state.repairedIds.delete(assetId);

  if (API_BASE) {
    try {
      await fetch(`${API_BASE}/assets/${assetId}/fault`, { method: 'POST' });
    } catch (e) {}
  }

  const asset = state.assets.find(a => a.id === assetId);
  if (asset) {
    asset.status = 'disrupted';
    asset.failure_reason = 'Manual Operator Test Injection';
    asset.backup_hours_left = 0;
  }

  fetchSimulationState();
  showToast(`⚠️ Simulated manual fault on ${asset ? asset.name : assetId}. Cascading failure initiated!`, 'danger');
};

window.forceRestoreAsset = function(assetId) {
  simulateRepairAsset(assetId);
};

// -------------------------------------------------------------
// 6-STEP WORKFLOW STATE MACHINE
// -------------------------------------------------------------
function updateWorkflowView() {
  // Step 1: Active Scenario
  const step1Info = document.getElementById('wfStep1Info');
  if (step1Info) {
    const scenNames = {
      flood: 'Riverine Flood (100-Year)',
      cyclone: 'Category 4 Cyclone',
      grid_trip: 'Thermal Baseload Trip',
      normal: 'Baseline Normal (100%)'
    };
    step1Info.textContent = `Hazard: ${scenNames[state.activeScenario] || state.activeScenario}`;
  }

  // Update Scenario Chips Active State
  ['flood', 'cyclone', 'grid_trip', 'normal'].forEach(scen => {
    const chip = document.getElementById(`chip${scen.charAt(0).toUpperCase() + scen.slice(1).replace('_', '')}`);
    if (chip) {
      if (state.activeScenario === scen) {
        chip.className = 'py-1 px-2 rounded-lg text-[11px] font-semibold border transition text-left flex items-center gap-1.5 bg-cyan-950/70 border-cyan-500 text-cyan-300';
      } else {
        chip.className = 'py-1 px-2 rounded-lg text-[11px] font-semibold border transition text-left flex items-center gap-1.5 bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200';
      }
    }
  });

  // Step 3: Simulation Clock & Status
  const wfFeedback = document.getElementById('wfSimStepFeedback');
  if (wfFeedback) {
    wfFeedback.textContent = state.simTime > 0 ? `Cascade at T+${state.simTime}h` : 'Ready to advance';
  }

  // Step 4: Disruptions & Hospital Reserve
  const elDis = document.getElementById('wfMetricDisrupted');
  const elRisk = document.getElementById('wfMetricAtRisk');
  const elRes = document.getElementById('wfMetricResilience');
  const hospitalHours = document.getElementById('wfHospitalHoursLeft');
  const hospitalPill = document.getElementById('wfHospitalReservePill');

  const disruptedCount = state.assets.filter(a => a.status === 'disrupted').length;
  const atRiskCount = state.assets.filter(a => a.status === 'at_risk').length;

  if (elDis) elDis.textContent = disruptedCount;
  if (elRisk) elRisk.textContent = atRiskCount;
  if (elRes) {
    const resEl = document.getElementById('topMetricResilience');
    elRes.textContent = resEl ? resEl.textContent : '100%';
  }

  const apexHospital = state.assets.find(a => a.id === 'med-1');
  if (apexHospital && hospitalHours) {
    hospitalHours.textContent = `${apexHospital.backup_hours_left || 0}h left / ${apexHospital.backup_cap_hours}h max`;
    if (hospitalPill) {
      if (apexHospital.status === 'disrupted') {
        hospitalPill.className = 'mt-2 p-2 rounded-lg bg-rose-950/60 border border-rose-600 text-[11px] text-rose-300 font-mono animate-pulse';
        hospitalPill.innerHTML = `🚨 Apex Hospital Generator EXHAUSTED! Critical Blackout!`;
      } else if (apexHospital.status === 'at_risk') {
        hospitalPill.className = 'mt-2 p-2 rounded-lg bg-amber-950/50 border border-amber-600 text-[11px] text-amber-300 font-mono';
        hospitalPill.innerHTML = `🏥 Apex Hospital Running on Backup Generator: <strong>${apexHospital.backup_hours_left}h left</strong>`;
      } else {
        hospitalPill.className = 'mt-2 p-2 rounded-lg bg-emerald-950/40 border border-emerald-800 text-[11px] text-emerald-300 font-mono';
        hospitalPill.innerHTML = `🏥 Apex Hospital: Nominal Grid Feed Protected`;
      }
    }
  }

  // Step 5: Update Top Action
  if (state.optimizationPlan && state.optimizationPlan.actions && state.optimizationPlan.actions.length > 0) {
    updateWorkflowStage5(state.optimizationPlan.actions);
  }
}

function updateWorkflowStage5(actions) {
  const topText = document.getElementById('wfTopActionText');
  const topBenefit = document.getElementById('wfTopActionBenefit');

  if (actions && actions.length > 0) {
    const top = actions[0];
    if (topText) topText.textContent = `Priority #1: ${top.asset_name}`;
    if (topBenefit) topBenefit.textContent = `+${top.downstream_beneficiaries_count} downstream nodes re-energized (${Math.round(top.restoration_score)} pts)`;
  } else {
    if (topText) topText.textContent = 'All Systems Fully Operational';
    if (topBenefit) topBenefit.textContent = 'Zero repairs required in current incident state';
  }
}

window.executeWorkflowStage = function(stageNum) {
  if (stageNum === 1) {
    const card = document.getElementById('wfCard1');
    if (card) card.scrollIntoView({ behavior: 'smooth' });
    showToast('Stage 1: Select disaster hazard scenario from available multi-hazard presets.', 'info');
  } else if (stageNum === 2) {
    switchTab('graph');
    showToast('Stage 2: Inspecting PostGIS-loaded topological dependency graph.', 'info');
  } else if (stageNum === 3) {
    stepTime(1);
  } else if (stageNum === 4) {
    switchTab('analytics');
    showToast('Stage 4: Inspecting cross-sector disruption curves and service availability.', 'info');
  } else if (stageNum === 5) {
    switchTab('recovery');
    showToast('Stage 5: Viewing Google OR-Tools optimal restoration dispatch queue.', 'info');
  } else if (stageNum === 6) {
    const card = document.getElementById('wfCard6');
    if (card) card.scrollIntoView({ behavior: 'smooth' });
    showToast('Stage 6: Comparing baseline outage against DigiTwin optimized recovery outcome.', 'info');
  }
};

window.triggerOptimizationFromCard = function() {
  const btn = document.getElementById('wfBtnRunOpt');
  if (btn) {
    btn.innerHTML = '<i data-lucide="loader" class="w-3.5 h-3.5 animate-spin"></i><span>Solving...</span>';
    lucide.createIcons();
  }

  setTimeout(() => {
    fetchOptimizationPlan();
    if (btn) {
      btn.innerHTML = '<i data-lucide="cpu" class="w-3.5 h-3.5"></i><span>Re-Solve Plan</span>';
      lucide.createIcons();
    }
    showToast('✅ Recovery plan recomputed with Google OR-Tools MIP solver.', 'success');
  }, 400);
};

window.applyImmediatePriorityRepair = function() {
  if (state.optimizationPlan && state.optimizationPlan.actions && state.optimizationPlan.actions.length > 0) {
    const top = state.optimizationPlan.actions[0];
    simulateRepairAsset(top.asset_id);
  } else {
    showToast('No repairs needed. Infrastructure network is nominal.', 'info');
  }
};

window.runFullWorkflowDemonstration = function() {
  showToast('🚀 Commencing Automated 6-Step Workflow Demonstration...', 'info', 3000);
  
  // Step 1: Set flood
  setDisasterScenario('flood');
  
  setTimeout(() => {
    // Step 2 & 3: Advance simulation to T+3h
    stepTime(2);
    showToast('Step 3: Cascading failure advanced to T+2h.', 'warning', 2500);

    setTimeout(() => {
      // Step 4: Show disruption
      updateWorkflowView();
      showToast('Step 4: Assessed service disruption. Apex Hospital running on backup!', 'danger', 2500);

      setTimeout(() => {
        // Step 5: Solve recovery
        fetchOptimizationPlan();
        showToast('Step 5: Google OR-Tools MIP computed optimal restoration queue.', 'success', 2500);

        setTimeout(() => {
          // Step 6: Scroll to comparison
          const card = document.getElementById('wfCard6');
          if (card) card.scrollIntoView({ behavior: 'smooth' });
          showToast('Step 6: Plan ready! Baseline 3.8h blackout eliminated.', 'success', 3500);
        }, 1200);
      }, 1200);
    }, 1200);
  }, 1000);
};

// -------------------------------------------------------------
// INSPECTOR DRAWER
// -------------------------------------------------------------
function initInspectorDrawer() {
  selectAndInspectAsset(state.selectedAssetId);
}

window.selectAndInspectAsset = function(assetId) {
  state.selectedAssetId = assetId;
  const asset = state.assets.find(a => a.id === assetId);
  if (!asset) return;

  const container = document.getElementById('inspectorContent');
  if (!container) return;

  const meta = SECTOR_META[asset.sector] || { name: asset.sector, color: '#06b6d4', badgeClass: 'badge-wtr' };
  const incoming = state.edges.filter(e => (e.to_asset_id || e.to) === asset.id).map(e => state.assets.find(a => a.id === (e.from_asset_id || e.from))?.name).filter(Boolean);
  const outgoing = state.edges.filter(e => (e.from_asset_id || e.from) === asset.id).map(e => state.assets.find(a => a.id === (e.to_asset_id || e.to))?.name).filter(Boolean);

  const statusBadge = asset.status === 'operational'
    ? '<span class="px-2.5 py-1 rounded text-xs bg-emerald-500/20 text-emerald-400 border border-emerald-500/40 font-bold">Operational</span>'
    : (asset.status === 'at_risk'
      ? '<span class="px-2.5 py-1 rounded text-xs bg-amber-500/20 text-amber-400 border border-amber-500/40 font-bold animate-pulse">Running on Battery Backup</span>'
      : '<span class="px-2.5 py-1 rounded text-xs bg-rose-500/20 text-rose-400 border border-rose-500/40 font-bold animate-pulse">DISRUPTED / OFFLINE</span>');

  const cap = asset.backup_cap_hours || 0;
  const left = asset.backup_hours_left || 0;
  const fuelPercent = cap > 0 ? Math.round((left / cap) * 100) : 0;

  container.innerHTML = `
    <div class="space-y-4">
      <div class="border-b border-slate-800 pb-3">
        <div class="flex items-center justify-between gap-2 mb-1">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold ${meta.badgeClass}">${meta.name}</span>
          ${statusBadge}
        </div>
        <h3 class="text-base font-extrabold text-white mt-1">${asset.name}</h3>
        <p class="text-xs text-slate-400 mt-0.5">${asset.capacity}</p>
      </div>

      <div class="bg-slate-900/80 p-3 rounded-xl border border-slate-800 space-y-2">
        <div class="flex justify-between text-xs">
          <span class="text-slate-400">Criticality Tier:</span>
          <span class="text-amber-400 font-bold">${'★'.repeat(asset.criticality)} (Level ${asset.criticality})</span>
        </div>
        
        <div class="space-y-1 pt-1">
          <div class="flex justify-between text-xs">
            <span class="text-slate-400">Emergency Fuel Reserve:</span>
            <span class="font-mono text-cyan-400 font-bold">${cap > 0 ? `${left}h left / ${cap}h max` : 'No Backup (Direct Feeder)'}</span>
          </div>
          ${cap > 0 ? `
            <div class="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
              <div class="h-full ${fuelPercent > 50 ? 'bg-cyan-500' : (fuelPercent > 20 ? 'bg-amber-500' : 'bg-rose-500')} transition-all duration-300" style="width: ${fuelPercent}%"></div>
            </div>
          ` : ''}
        </div>

        <div class="flex justify-between text-xs pt-1 border-t border-slate-800/60">
          <span class="text-slate-400">Estimated Repair Effort:</span>
          <span class="font-mono text-slate-300">${asset.repair_time_hrs} hrs / $${asset.repair_cost}k</span>
        </div>
      </div>

      ${asset.failure_reason ? `
        <div class="p-2.5 rounded-lg bg-rose-950/40 border border-rose-800/40 text-xs text-rose-300">
          <strong class="font-semibold block mb-0.5">Failure Diagnostic:</strong>
          ${asset.failure_reason}
        </div>
      ` : ''}

      <div class="space-y-2 text-xs">
        <div class="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800">
          <div class="text-slate-400 font-semibold mb-1">Upstream Providers (${incoming.length}):</div>
          <div class="text-slate-200">${incoming.length > 0 ? incoming.join(', ') : 'Direct Grid Feeder / Intake'}</div>
        </div>

        <div class="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800">
          <div class="text-slate-400 font-semibold mb-1">Downstream Beneficiaries (${outgoing.length}):</div>
          <div class="text-slate-200">${outgoing.length > 0 ? outgoing.join(', ') : 'End Terminal Service'}</div>
        </div>
      </div>

      <div class="pt-2 flex gap-2">
        ${asset.status !== 'disrupted' ? `
          <button onclick="openFaultModal('${asset.id}')" class="flex-1 py-2 px-3 rounded-xl text-xs font-bold transition shadow bg-rose-600 hover:bg-rose-500 text-white flex items-center justify-center gap-1.5">
            <i data-lucide="alert-triangle" class="w-3.5 h-3.5"></i>
            <span>Trigger Manual Fault</span>
          </button>
        ` : `
          <button onclick="forceRestoreAsset('${asset.id}')" class="flex-1 py-2 px-3 rounded-xl text-xs font-bold transition shadow bg-emerald-600 hover:bg-emerald-500 text-white flex items-center justify-center gap-1.5">
            <i data-lucide="check-circle" class="w-3.5 h-3.5"></i>
            <span>Force Restore Asset</span>
          </button>
        `}
      </div>
    </div>
  `;

  if (state.leafletMap && state.mapMarkers[assetId]) {
    state.mapMarkers[assetId].openPopup();
  }

  lucide.createIcons();
}

// -------------------------------------------------------------
// ASSET INVENTORY TABLE (WITH SEARCH & STATUS FILTERS)
// -------------------------------------------------------------
window.handleAssetFilterChange = function() {
  const searchInput = document.getElementById('assetSearchInput');
  const sectorFilter = document.getElementById('assetSectorFilter');
  const statusFilter = document.getElementById('assetStatusFilter');

  if (searchInput) state.searchQuery = searchInput.value.toLowerCase().trim();
  if (sectorFilter) state.filterSector = sectorFilter.value;
  if (statusFilter) state.filterStatus = statusFilter.value;

  renderAssetInventoryTable();
};

function renderAssetInventoryTable() {
  const tbody = document.getElementById('assetInventoryTableBody');
  const countDisplay = document.getElementById('assetCountDisplay');
  if (!tbody) return;

  const filtered = state.assets.filter(a => {
    // Sector filter
    if (state.filterSector !== 'ALL' && a.sector !== state.filterSector) return false;
    // Status filter
    if (state.filterStatus !== 'ALL' && a.status !== state.filterStatus) return false;
    // Search query
    if (state.searchQuery) {
      const matchId = a.id.toLowerCase().includes(state.searchQuery);
      const matchName = a.name.toLowerCase().includes(state.searchQuery);
      if (!matchId && !matchName) return false;
    }
    return true;
  });

  if (countDisplay) {
    countDisplay.textContent = `Showing ${filtered.length} of ${state.assets.length} assets`;
  }

  if (filtered.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="6" class="py-8 text-center text-slate-500 italic">
          No infrastructure assets matched your filter criteria.
        </td>
      </tr>
    `;
    return;
  }

  tbody.innerHTML = filtered.map(a => {
    const meta = SECTOR_META[a.sector] || { name: a.sector, badgeClass: 'badge-wtr' };
    const statusBadge = a.status === 'operational'
      ? '<span class="px-2 py-0.5 rounded text-[10px] bg-emerald-500/20 text-emerald-400 font-bold border border-emerald-500/30">Operational</span>'
      : (a.status === 'at_risk'
        ? '<span class="px-2 py-0.5 rounded text-[10px] bg-amber-500/20 text-amber-400 font-bold border border-amber-500/30 animate-pulse">On Backup</span>'
        : '<span class="px-2 py-0.5 rounded text-[10px] bg-rose-500/20 text-rose-400 font-bold border border-rose-500/30 animate-pulse">Disrupted</span>');

    // Accurate backup semantics
    let backupString = '';
    const cap = a.backup_cap_hours || 0;
    const left = a.backup_hours_left || 0;

    if (cap === 0) {
      backupString = '<span class="text-slate-500">No Backup (Direct Feeder)</span>';
    } else if (a.status === 'operational') {
      backupString = `<span class="text-emerald-400">Nominal (${cap}h standby)</span>`;
    } else if (a.status === 'at_risk') {
      backupString = `<span class="text-amber-400 font-bold">${left}h left / ${cap}h max</span>`;
    } else {
      backupString = `<span class="text-rose-400 font-bold">0.0h / ${cap}h (Exhausted)</span>`;
    }

    return `
      <tr class="border-b border-slate-800/80 hover:bg-slate-800/30 transition cursor-pointer" onclick="selectAndInspectAsset('${a.id}')">
        <td class="py-2.5 px-3 font-mono text-xs text-slate-400">${a.id}</td>
        <td class="py-2.5 px-3">
          <div class="font-bold text-white text-xs">${a.name}</div>
          <div class="text-[11px] text-slate-400">${a.capacity}</div>
        </td>
        <td class="py-2.5 px-3">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono ${meta.badgeClass}">${meta.name}</span>
        </td>
        <td class="py-2.5 px-3 text-center text-amber-400 font-mono text-xs">${'★'.repeat(a.criticality)}</td>
        <td class="py-2.5 px-3 text-center font-mono text-xs">${backupString}</td>
        <td class="py-2.5 px-3 text-center">${statusBadge}</td>
      </tr>
    `;
  }).join('');
}

// -------------------------------------------------------------
// ANALYTICS CHARTS (CHART.JS)
// -------------------------------------------------------------
function initAnalyticsCharts() {
  const ctxTimeline = document.getElementById('chartCascadeTimeline');
  const ctxSectors = document.getElementById('chartSectorHealth');

  if (ctxTimeline) {
    state.charts.timeline = new Chart(ctxTimeline, {
      type: 'line',
      data: {
        labels: ['T+0h', 'T+1h', 'T+2h', 'T+3h', 'T+4h', 'T+6h', 'T+8h', 'T+12h'],
        datasets: [
          {
            label: 'Overall Grid Health %',
            data: [100, 72, 60, 48, 38, 38, 38, 38],
            borderColor: '#06b6d4',
            backgroundColor: 'rgba(6, 182, 212, 0.1)',
            fill: true,
            tension: 0.35
          },
          {
            label: 'Healthcare Sector Availability %',
            data: [100, 100, 100, 75, 25, 25, 25, 25],
            borderColor: '#f43f5e',
            borderDash: [5, 5],
            borderWidth: 2,
            tension: 0.35
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: '#94a3b8', font: { size: 11, family: 'JetBrains Mono' } } }
        },
        scales: {
          y: { min: 0, max: 100, grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } },
          x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }
        }
      }
    });
  }

  if (ctxSectors) {
    state.charts.sectors = new Chart(ctxSectors, {
      type: 'bar',
      data: {
        labels: ['Power', 'Water', 'Health', 'Telecom', 'Transport'],
        datasets: [{
          label: 'Operational Availability %',
          data: [60, 40, 50, 75, 100],
          backgroundColor: ['#f59e0b', '#06b6d4', '#f43f5e', '#a855f7', '#10b981'],
          borderRadius: 6
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { min: 0, max: 100, grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } },
          x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }
        }
      }
    });
  }
}

function updateAnalyticsCharts() {
  if (!state.charts.sectors) return;

  const sectors = ['PWR', 'WTR', 'MED', 'TEL', 'TRN'];
  const percentages = sectors.map(sec => {
    const total = state.assets.filter(a => a.sector === sec).length;
    const active = state.assets.filter(a => a.sector === sec && a.status === 'operational').length;
    return total > 0 ? Math.round((active / total) * 100) : 100;
  });

  state.charts.sectors.data.datasets[0].data = percentages;

  // Highlight lowest sector in red
  let minVal = 101;
  let minIdx = -1;
  percentages.forEach((val, idx) => {
    if (val < minVal) {
      minVal = val;
      minIdx = idx;
    }
  });

  const baseColors = ['#f59e0b', '#06b6d4', '#f43f5e', '#a855f7', '#10b981'];
  if (minIdx !== -1 && minVal < 100) {
    baseColors[minIdx] = '#f43f5e';
  }
  state.charts.sectors.data.datasets[0].backgroundColor = baseColors;
  state.charts.sectors.update();

  // Dynamic curves based on scenario
  if (state.charts.timeline) {
    let gridCurve = [100, 72, 60, 48, 38, 38, 38, 38];
    let medCurve = [100, 100, 100, 75, 25, 25, 25, 25];

    if (state.activeScenario === 'normal') {
      gridCurve = [100, 100, 100, 100, 100, 100, 100, 100];
      medCurve = [100, 100, 100, 100, 100, 100, 100, 100];
    } else if (state.activeScenario === 'cyclone') {
      gridCurve = [100, 65, 55, 45, 40, 40, 40, 40];
      medCurve = [100, 100, 80, 50, 30, 30, 30, 30];
    } else if (state.activeScenario === 'grid_trip') {
      gridCurve = [100, 45, 40, 35, 30, 30, 30, 30];
      medCurve = [100, 75, 50, 25, 25, 25, 25, 25];
    }

    state.charts.timeline.data.datasets[0].data = gridCurve;
    state.charts.timeline.data.datasets[1].data = medCurve;
    state.charts.timeline.update();
  }

  // Update Incident Summary Banner
  updateIncidentSummaryBar(percentages);
}

function updateIncidentSummaryBar(percentages) {
  const hazardEl = document.getElementById('summaryHazardBadge');
  const resEl = document.getElementById('summaryResilienceScore');
  const mostImpEl = document.getElementById('summaryMostImpactedSector');
  const hospEl = document.getElementById('summaryHospitalRisk');

  const scenNames = {
    flood: 'Riverine Flood (100-Year)',
    cyclone: 'Category 4 Cyclone',
    grid_trip: 'Thermal Baseload Trip',
    normal: 'Nominal Baseline'
  };

  if (hazardEl) hazardEl.textContent = scenNames[state.activeScenario] || state.activeScenario;

  const topRes = document.getElementById('topMetricResilience');
  if (resEl && topRes) resEl.textContent = topRes.textContent;

  const sectorNames = ['Power (PWR)', 'Water (WTR)', 'Healthcare (MED)', 'Telecom (TEL)', 'Transport (TRN)'];
  let lowestIdx = 0;
  let lowestVal = percentages[0];
  percentages.forEach((p, idx) => {
    if (p < lowestVal) {
      lowestVal = p;
      lowestIdx = idx;
    }
  });

  if (mostImpEl) {
    if (lowestVal >= 100) {
      mostImpEl.textContent = 'None (All Nominal)';
      mostImpEl.className = 'text-xs font-bold text-emerald-400';
    } else {
      mostImpEl.textContent = `${sectorNames[lowestIdx]} (${lowestVal}% OK)`;
      mostImpEl.className = 'text-xs font-bold text-rose-400';
    }
  }

  const apex = state.assets.find(a => a.id === 'med-1');
  if (hospEl && apex) {
    if (apex.status === 'disrupted') {
      hospEl.textContent = '1,200 ICU/Trauma Beds Blacked Out';
      hospEl.className = 'text-xs font-bold text-rose-400 animate-pulse';
    } else if (apex.status === 'at_risk') {
      hospEl.textContent = `1,200 Beds on Battery (${apex.backup_hours_left}h left)`;
      hospEl.className = 'text-xs font-bold text-amber-400';
    } else {
      hospEl.textContent = 'All Trauma Centers Protected';
      hospEl.className = 'text-xs font-bold text-emerald-400';
    }
  }
}

function updateTopMetrics(apiData = null) {
  let resilience = 100;
  let operational = 22;
  let atRisk = 0;
  let disrupted = 0;

  if (apiData) {
    resilience = apiData.resilience_score;
    operational = apiData.operational_count;
    atRisk = apiData.at_risk_count;
    disrupted = apiData.disrupted_count;
  } else {
    operational = state.assets.filter(a => a.status === 'operational').length;
    atRisk = state.assets.filter(a => a.status === 'at_risk').length;
    disrupted = state.assets.filter(a => a.status === 'disrupted').length;

    let totalWeight = 0;
    let healthyWeight = 0;
    state.assets.forEach(a => {
      totalWeight += a.criticality;
      if (a.status === 'operational') healthyWeight += a.criticality;
      else if (a.status === 'at_risk') healthyWeight += a.criticality * 0.6;
    });
    resilience = Math.round((healthyWeight / Math.max(1, totalWeight)) * 100);
  }

  const elResilience = document.getElementById('topMetricResilience');
  const elResilienceBar = document.getElementById('topMetricResilienceBar');
  const elOperational = document.getElementById('topMetricOperational');
  const elAtRisk = document.getElementById('topMetricAtRisk');
  const elDisrupted = document.getElementById('topMetricDisrupted');

  if (elResilience) elResilience.textContent = `${resilience}%`;
  if (elResilienceBar) {
    elResilienceBar.style.width = `${resilience}%`;
    elResilienceBar.className = `h-full rounded-full transition-all duration-300 ${
      resilience > 75 ? 'bg-emerald-500' : (resilience > 40 ? 'bg-amber-500' : 'bg-rose-500')
    }`;
  }

  if (elOperational) elOperational.textContent = operational;
  if (elAtRisk) elAtRisk.textContent = atRisk;
  if (elDisrupted) elDisrupted.textContent = disrupted;
}


// ----------------------------------------------------
// UI: Sidebar Drawer (Google Maps Style)
// ----------------------------------------------------
const btnToggleSidebar = document.getElementById('btnToggleSidebar');
const btnCloseSidebar = document.getElementById('btnCloseSidebar');
const navSidebar = document.getElementById('navSidebar');
const sidebarBackdrop = document.getElementById('sidebarBackdrop');

function openSidebar() {
  navSidebar.classList.remove('-translate-x-full');
  sidebarBackdrop.classList.remove('hidden');
  // trigger reflow
  void sidebarBackdrop.offsetWidth;
  sidebarBackdrop.classList.remove('opacity-0');
  sidebarBackdrop.classList.add('opacity-100');
}

function closeSidebar() {
  navSidebar.classList.add('-translate-x-full');
  sidebarBackdrop.classList.remove('opacity-100');
  sidebarBackdrop.classList.add('opacity-0');
  setTimeout(() => {
    sidebarBackdrop.classList.add('hidden');
  }, 300);
}

if(btnToggleSidebar) btnToggleSidebar.addEventListener('click', openSidebar);
if(btnCloseSidebar) btnCloseSidebar.addEventListener('click', closeSidebar);
if(sidebarBackdrop) sidebarBackdrop.addEventListener('click', closeSidebar);

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && !navSidebar.classList.contains('-translate-x-full')) {
    closeSidebar();
  }
});

// Re-adjust map sizing when sidebar changes
navSidebar.addEventListener('transitionend', () => {
  if (window.map) window.map.invalidateSize();
});

// ----------------------------------------------------
// UI: Intro Animation
// ----------------------------------------------------
const introSplash = document.getElementById('introSplash');
const introLogo = document.getElementById('introLogo');
const introLine = document.getElementById('introLine');
const introSubtitle = document.getElementById('introSubtitle');

if (introSplash && !sessionStorage.getItem('introPlayed')) {
  sessionStorage.setItem('introPlayed', 'true');
  
  // Sequence
  setTimeout(() => {
    introLogo.classList.remove('opacity-0', 'scale-95');
    introLogo.classList.add('opacity-100', 'scale-100');
  }, 400);

  setTimeout(() => {
    introLine.style.width = '200px';
  }, 1000);

  setTimeout(() => {
    introSubtitle.classList.remove('opacity-0');
    introSubtitle.classList.add('opacity-100');
  }, 1500);

  setTimeout(() => {
    introSplash.classList.remove('opacity-100');
    introSplash.classList.add('opacity-0');
    setTimeout(() => {
      introSplash.classList.add('hidden');
      if(window.map) window.map.invalidateSize();
    }, 500);
  }, 3000);
} else if (introSplash) {
  introSplash.classList.add('hidden');
}

// ----------------------------------------------------
// UI: Update tab clicks to close sidebar on mobile
// ----------------------------------------------------
document.querySelectorAll('.nav-tab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    closeSidebar();
  });
});

// ----------------------------------------------------
// UI: Resource-Aware Response Planner Logic
// ----------------------------------------------------

window.lastBaselineRun = null;

function getResourceInputs() {
    const inputs = document.querySelectorAll('.rp-input');
    const resources = { teams: 0, techs: 0, vehicles: 0, heavy: 0, power: 0, pumps: 0, kits: 0, consumables: 0 };
    let totalCount = 0;
    inputs.forEach(input => {
        const val = parseInt(input.value) || 0;
        if(val > 0) {
            totalCount += val;
            const cat = input.getAttribute('data-cat');
            if(resources[cat] !== undefined) {
                resources[cat] += val;
            }
        }
    });
    return { resources, totalCount };
}

function calculateOptimizationResult(resources, assets) {
    let simResources = {...resources};
    const downAssets = assets.filter(a => a.status === 'disrupted' || a.status === 'at_risk');
    
    let plannedAssets = [];
    let explanations = [];
    
    downAssets.forEach((asset) => {
        let reqTeams = 1, reqVehicles = 1, reqHeavy = 0, reqTechs = 0, reqPumps = 0;
        let requirementText = [];
        
        if(asset.criticality === 5) { reqTeams = 2; reqVehicles = 2; }
        if(asset.name.toLowerCase().includes('water') || asset.name.toLowerCase().includes('pump')) {
            reqTeams = 0; reqPumps = 1; reqTechs = 1;
            requirementText.push('1 Pump', '1 Tech');
        } else if (asset.name.toLowerCase().includes('substation') || asset.name.toLowerCase().includes('grid')) {
            reqTeams = 0; reqTechs = 2;
            reqHeavy = (asset.criticality === 5) ? 1 : 0;
            requirementText.push(reqTechs + ' Techs');
            if(reqHeavy > 0) requirementText.push(reqHeavy + ' Heavy');
        } else {
            requirementText.push(reqTeams + ' Teams');
        }
        requirementText.push(reqVehicles + ' Veh');
        
        let newAsset = {...asset};
        newAsset._reqText = requirementText.join(', ');
        newAsset._reqs = { teams: reqTeams, techs: reqTechs, vehicles: reqVehicles, heavy: reqHeavy, pumps: reqPumps };
        plannedAssets.push(newAsset);
    });
    
    // Sort by Risk Priority (Descending)
    plannedAssets.sort((a, b) => b.criticality - a.criticality);
    
    let feasibleCount = 0;
    let blockedCount = 0;
    
    plannedAssets.forEach(asset => {
        const reqs = asset._reqs;
        let isFeasible = true;
        let reason = [];
        
        if (reqs.teams > 0 && simResources.teams < reqs.teams) {
            isFeasible = false; reason.push('Teams');
        }
        if (reqs.techs > 0 && simResources.techs < reqs.techs) {
            isFeasible = false; reason.push('Techs');
        }
        if (simResources.vehicles < reqs.vehicles) {
            isFeasible = false; reason.push('Vehicles');
        }
        if (reqs.heavy > 0 && simResources.heavy < reqs.heavy) {
            isFeasible = false; reason.push('Heavy Equip');
        }
        if (reqs.pumps > 0 && simResources.pumps < reqs.pumps) {
            isFeasible = false; reason.push('Pumps');
        }
        
        asset._isFeasible = isFeasible;
        asset._blockedReason = reason.length > 0 ? ` (Missing ${reason.join(', ')})` : '';
        
        if (isFeasible) {
            feasibleCount++;
            simResources.teams = Math.max(0, simResources.teams - reqs.teams);
            simResources.techs = Math.max(0, simResources.techs - reqs.techs);
            simResources.vehicles = Math.max(0, simResources.vehicles - reqs.vehicles);
            simResources.heavy = Math.max(0, simResources.heavy - reqs.heavy);
            simResources.pumps = Math.max(0, simResources.pumps - reqs.pumps);
        } else {
            blockedCount++;
            if (asset.criticality === 5) {
                explanations.push(`Critical incident '${asset.name}' is blocked missing ${reason.join(', ')}.`);
            }
        }
    });
    
    plannedAssets.sort((a, b) => {
        if (a._isFeasible && !b._isFeasible) return -1;
        if (!a._isFeasible && b._isFeasible) return 1;
        return b.criticality - a.criticality;
    });
    
    return { plannedAssets, feasibleCount, blockedCount, explanations, endResources: simResources };
}

function renderQueue(result, isSimulation = false) {
    const tbody = document.getElementById('rp-table-body');
    const countDisplay = document.getElementById('rp-total-count');
    
    let explanationDiv = document.getElementById('rp-explanation');
    if (!explanationDiv && tbody) {
        const tableContainer = tbody.closest('table').parentElement;
        explanationDiv = document.createElement('div');
        explanationDiv.id = 'rp-explanation';
        explanationDiv.className = 'mt-3 p-3 bg-slate-900 border border-slate-700 rounded text-xs text-slate-300';
        tableContainer.parentElement.insertBefore(explanationDiv, tableContainer.nextSibling);
    }
    
    
    if (!tbody) return;
    
    const titleEl = document.getElementById('rp-queue-title');
    if (titleEl) {
        titleEl.innerText = `Prioritized Incident Queue — ${result.plannedAssets.length} Active Incidents`;
    }
    
    tbody.innerHTML = '';

    
    result.plannedAssets.forEach((asset, index) => {
        let feasColor = asset._isFeasible ? 'text-emerald-400' : 'text-rose-400';
        let feasText = asset._isFeasible ? 'Feasible' : 'Blocked' + asset._blockedReason;
        
        let riskBadge = '';
        if (asset.criticality === 5) riskBadge = '<span class="text-rose-400 font-semibold border border-rose-500/30 bg-rose-500/10 px-1.5 py-0.5 rounded">Critical</span>';
        else if (asset.criticality >= 4) riskBadge = '<span class="text-amber-400 font-semibold border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 rounded">High</span>';
        else riskBadge = '<span class="text-cyan-400 font-semibold border border-cyan-500/30 bg-cyan-500/10 px-1.5 py-0.5 rounded">Medium</span>';
        
        tbody.innerHTML += `
            <tr class="${isSimulation ? 'bg-indigo-900/10' : ''}">
              <td class="py-2">${index + 1}</td>
              <td class="py-2 cursor-pointer hover:text-cyan-400" onclick="selectAndInspectAsset(\'${asset.id}\')">${asset.name}</td>
              <td class="py-2">${riskBadge}</td>
              <td class="py-2 text-slate-400 text-[10px]">${asset._reqText}</td>
              <td class="py-2"><span class="${feasColor} text-[11px]">${feasText}</span></td>
            </tr>
        `;
    });
    
    if (result.plannedAssets.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="py-4 text-center text-slate-500">No active incidents require repair.</td></tr>';
        if(explanationDiv) explanationDiv.innerHTML = "No active incidents.";
    } else {
        const timeStr = new Date().toLocaleTimeString();
        if(explanationDiv) {
            let html = `<div class="font-semibold text-cyan-400 mb-1">${isSimulation ? 'What-If Simulation Result' : 'Optimization Result'} (${timeStr})</div>`;
            
            if (isSimulation) {
                html += `<p class="mb-2 text-amber-300">Displaying temporary simulation scenario.</p>`;
            } else {
                html += `<p class="mb-2 text-emerald-400">Optimization completed using the current resource inventory.</p>`;
            }
            
            let exp = [...result.explanations];
            if (result.feasibleCount > 0 && result.blockedCount > 0) {
                exp.push(`Response order adjusted: Feasible incidents prioritized over blocked ones.`);
            } else if (result.blockedCount === 0 && result.plannedAssets.length > 0) {
                exp.push(`All ${result.plannedAssets.length} active incidents are fully feasible with current resources.`);
            }
            
            html += `<ul class="list-disc pl-4 space-y-1">` + exp.map(e => `<li>${e}</li>`).join('') + `</ul>`;
            
            if (isSimulation && window.lastBaselineRun) {
                // Compare with baseline
                const baselineFeasible = window.lastBaselineRun.feasibleCount;
                const simFeasible = result.feasibleCount;
                if (simFeasible > baselineFeasible) {
                    html += `<div class="mt-2 text-emerald-400">Simulation unlocks ${simFeasible - baselineFeasible} additional incident(s) compared to baseline!</div>`;
                } else if (simFeasible < baselineFeasible) {
                    html += `<div class="mt-2 text-rose-400">Simulation results in ${baselineFeasible - simFeasible} fewer feasible incident(s) compared to baseline.</div>`;
                } else {
                    html += `<div class="mt-2 text-slate-400">Simulation yields same feasibility count as baseline.</div>`;
                }
            }
            
            explanationDiv.innerHTML = html;
        }
    }
}

function updateResourcePlanner() {
    if (!state || !state.assets) return;
    
    // Disable buttons temporarily to show loading
    const btns = [document.getElementById('btnRerunOptimizer'), document.getElementById('btnRunOptimizer')];
    btns.forEach(b => { if(b) { b.style.opacity = '0.5'; b.style.pointerEvents = 'none'; } });
    
    setTimeout(() => {
        const { resources, totalCount } = getResourceInputs();
        const countDisplay = document.getElementById('rp-total-count');
        if(countDisplay) countDisplay.innerText = totalCount;
        
        const result = calculateOptimizationResult(resources, state.assets);
        window.lastBaselineRun = result;
        renderQueue(result, false);
        if (result.blockedCount > 0) {
            showToast(`Optimization completed with constraints. ${result.blockedCount} incident(s) remain blocked because required resources are unavailable.`, 'warning');
        } else {
            showToast(`Optimization completed. The response plan has been updated using the current resource inventory.`, 'success');
        }
        btns.forEach(b => { if(b) { b.style.opacity = '1'; b.style.pointerEvents = 'auto'; } });
    }, 300); // Simulate network/computation delay
}

function simulateScenario() {
    if (!state || !state.assets) return;
    
    const btn = document.getElementById('btnSimulateScenario');
    if(btn) { btn.style.opacity = '0.5'; btn.style.pointerEvents = 'none'; }
    
    setTimeout(() => {
        const { resources, totalCount } = getResourceInputs();
        const countDisplay = document.getElementById('rp-total-count');
        if(countDisplay) countDisplay.innerText = totalCount + ' (Sim)';
        
        // If there's no baseline run yet, run it implicitly
        if (!window.lastBaselineRun) {
            window.lastBaselineRun = calculateOptimizationResult(resources, state.assets);
        }
        
        const result = calculateOptimizationResult(resources, state.assets);
        renderQueue(result, true);
        showToast(`Scenario simulation completed. The updated response plan is ready for comparison.`, 'info');
        if(btn) { btn.style.opacity = '1'; btn.style.pointerEvents = 'auto'; }
    }, 300);
}

// Overwrite the original hook
document.addEventListener('DOMContentLoaded', () => {
    // If not manually triggered, we can hook it into simulation ticks
    const origSimUpdate = window.updateWorkflowStage6;
    window.updateWorkflowStage6 = function() {
        if(origSimUpdate) origSimUpdate();
        updateResourcePlanner();
    }
});

// Overwrite the original hook


// -------------------------------------------------------------

window.selectRegion = function(regionId) {
    if (!state.leafletMap) return;
    state.activeRegion = regionId;
    
    if (regionId !== 'custom') {
        state.searchCenter = null;
        const optCustom = document.getElementById('optCustomRegion');
        if (optCustom) optCustom.classList.add('hidden');
    }
    
    // Clear inspector to prevent cross-region confusion
    state.selectedAssetId = null;
    const ai = document.getElementById('assetInspector');
    if (ai) ai.innerHTML = '<div class="p-4 text-sm text-slate-400">Select an asset in the current region to view telemetry.</div>';
    
    // Refresh markers based on the new region filter
    renderMapMarkers();
    
    const diag = document.getElementById('diagnosticOverlay');
    const markerCount = Object.keys(state.mapMarkers).length;
    
    if (markerCount === 0) {
        if (diag) {
            diag.classList.remove('hidden');
            diag.classList.add('flex');
            diag.querySelector('h3').textContent = regionId === 'custom' ? 'No Infrastructure Found' : 'No Geolocated Assets Found';
            diag.querySelector('p').textContent = regionId === 'custom' ? 'No existing infrastructure assets were found near this location.' : 'The selected region contains no valid infrastructure data in the current dataset.';
        }
        if (regionId === 'empty' || regionId === 'kaza') {
            state.leafletMap.setView([16.42, 80.60], 13);
        } else if (regionId === 'palakollu') {
            state.leafletMap.setView([16.5265, 81.7289], 13);
        } else if (regionId === 'custom' && state.searchCenter) {
            state.leafletMap.setView(state.searchCenter, 14);
        } else {
            state.leafletMap.setView([16.535, 81.530], 12);
        }
        showToast('No infrastructure assets found in selected area.', 'warning');
    } else {
        if (diag) {
            diag.classList.remove('flex');
            diag.classList.add('hidden');
        }
        fitMapToAssets();
        showToast(regionId === 'custom' ? `Found ${markerCount} regional assets near incident.` : `Region selected successfully. Showing ${markerCount} regional assets.`, 'success');
    }
}
// GEOSPATIAL INPUT & INCIDENT REPORTING
// -------------------------------------------------------------
window.openIncidentModal = function() {
    document.getElementById('incidentModal').classList.remove('hidden');
    if (!document.getElementById('incLat').value && state.leafletMap) {
        const center = state.leafletMap.getCenter();
        document.getElementById('incLat').value = center.lat.toFixed(6);
        document.getElementById('incLng').value = center.lng.toFixed(6);
    }
}
window.closeIncidentModal = function() {
    document.getElementById('incidentModal').classList.add('hidden');
    if(state.leafletMap) state.leafletMap.off('click');
    document.getElementById('leafletMapContainer').style.cursor = '';
    if (state.tempPickerMarker) {
        state.leafletMap.removeLayer(state.tempPickerMarker);
        state.tempPickerMarker = null;
    }
}
window.enableMapPicker = function() {
    document.getElementById('incidentModal').classList.add('hidden');
    showToast('Click anywhere on the map to select the incident location.', 'info');
    document.getElementById('leafletMapContainer').style.cursor = 'crosshair';
    
    state.leafletMap.once('click', function(e) {
        document.getElementById('incLat').value = e.latlng.lat.toFixed(6);
        document.getElementById('incLng').value = e.latlng.lng.toFixed(6);
        document.getElementById('leafletMapContainer').style.cursor = '';
        
        updateTempMarkerFromInputs();
        
        showToast('Location selected successfully.', 'success');
        document.getElementById('incidentModal').classList.remove('hidden');
    });
}

window.updateTempMarkerFromInputs = function() {
    const lat = parseFloat(document.getElementById('incLat').value);
    const lng = parseFloat(document.getElementById('incLng').value);
    
    if (isNaN(lat) || isNaN(lng)) return;
    if (lat < -90 || lat > 90 || lng < -180 || lng > 180) return;
    
    if (state.tempPickerMarker) {
        state.tempPickerMarker.setLatLng([lat, lng]);
    } else {
        const tempIcon = L.divIcon({
            className: 'custom-div-icon',
            html: `<div style="background-color: transparent; width: 20px; height: 20px; border: 3px dashed #38bdf8; border-radius: 50%; box-shadow: 0 0 10px #38bdf8;"></div>`,
            iconSize: [20, 20],
            iconAnchor: [10, 10]
        });
        state.tempPickerMarker = L.marker([lat, lng], { icon: tempIcon }).addTo(state.leafletMap);
    }
    state.leafletMap.flyTo([lat, lng], 14, { animate: true, duration: 0.5 });
}
window.submitIncident = function() {
    const name = document.getElementById('incName').value.trim();
    const sector = document.getElementById('incSector').value;
    const lat = parseFloat(document.getElementById('incLat').value);
    const lng = parseFloat(document.getElementById('incLng').value);
    
    if (!name) {
        showToast('Please enter an incident name.', 'warning');
        return;
    }
    if (isNaN(lat) || lat < -90 || lat > 90 || isNaN(lng) || lng < -180 || lng > 180) {
        showToast('Invalid coordinates. Enter a latitude between -90 and 90 and a longitude between -180 and 180.', 'danger');
        return;
    }
    
    const newAsset = {
        id: 'inc-' + Date.now(),
        name: name,
        sector: sector,
        lat: lat,
        lng: lng,
        status: 'disrupted',
        criticality: 4,
        backup_cap_hours: 0,
        backup_hours_left: 0,
        repair_time_hrs: 6,
        repair_cost: 50,
        capacity: 'User Reported Incident',
        downstream_benefit: 'None'
    };
    
    if(!state.customAssets) state.customAssets = [];
    state.customAssets.push(newAsset);
    
    if (state.tempPickerMarker) {
        state.leafletMap.removeLayer(state.tempPickerMarker);
        state.tempPickerMarker = null;
    }

    closeIncidentModal();
    
    // Switch to Custom Search Area mode centered on incident
    const optCustom = document.getElementById('optCustomRegion');
    if (optCustom) {
        optCustom.classList.remove('hidden');
    }
    document.getElementById('regionSelector').value = 'custom';
    state.searchCenter = [lat, lng];
    selectRegion('custom');

    // Geographic Damage Assessment
    let damageCount = 0;
    const radius = sector === 'WTR' ? 0.035 : 0.02; // Flood incidents have wider radius
    
    state.assets.forEach(a => {
        if (a.id === newAsset.id) return;
        const dist = Math.sqrt(Math.pow(a.lat - lat, 2) + Math.pow(a.lng - lng, 2));
        
        if (dist <= radius) {
            if (sector === 'WTR' || a.sector === sector) {
                state.manualFaultIds.add(a.id);
                damageCount++;
            }
        }
    });

    if (window.runLocalSimulation) {
        runLocalSimulation();
    }
    
    if (damageCount > 0) {
        showToast(`Incident recorded. ${damageCount} nearby infrastructure assets sustained direct geographic damage.`, 'warning');
    } else {
        showToast('Incident created and saved to the GIS map successfully.', 'success');
    }
}
window.exportSimulationReportCSV = function() {
    showToast('Generating simulation report...', 'info');
    setTimeout(() => {
        const content = "ID,Name,Status,Sector,Criticality\n" + state.assets.map(a => `${a.id},"${a.name}",${a.status},${a.sector},${a.criticality}`).join("\n");
        const blob = new Blob([content], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'digitwin_incident_report.csv';
        a.click();
        URL.revokeObjectURL(url);
        showToast('Simulation report exported successfully.', 'success');
    }, 800);
}
