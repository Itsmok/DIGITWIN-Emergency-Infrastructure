import json

SEED_ASSETS = [
  # POWER SECTOR
  {"id": "pwr-3", "name": "Thermal Power Station", "sector": "PWR", "lat": 16.595, "lng": 81.440, "status": "operational", "criticality": 5, "backup_cap_hours": 0, "backup_hours_left": 0, "repair_time_hrs": 12, "repair_cost": 150, "capacity": "500 MW Baseload", "downstream_benefit": "Grid Intertie Feeder"},
  {"id": "pwr-1", "name": "Grid Substation Alpha", "sector": "PWR", "lat": 16.570, "lng": 81.490, "status": "operational", "criticality": 5, "backup_cap_hours": 0, "backup_hours_left": 0, "repair_time_hrs": 6, "repair_cost": 85, "capacity": "220 kV Primary Hub", "downstream_benefit": "Power for Central Water & North Grid"},
  {"id": "pwr-4", "name": "Solar/BESS Microgrid Hub", "sector": "PWR", "lat": 16.535, "lng": 81.470, "status": "operational", "criticality": 3, "backup_cap_hours": 8, "backup_hours_left": 8, "repair_time_hrs": 3, "repair_cost": 35, "capacity": "25 MW / 50 MWh BESS", "downstream_benefit": "Emergency Islanding Backup"},
  {"id": "pwr-2", "name": "Grid Substation Beta", "sector": "PWR", "lat": 16.495, "lng": 81.595, "status": "operational", "criticality": 4, "backup_cap_hours": 0, "backup_hours_left": 0, "repair_time_hrs": 5, "repair_cost": 65, "capacity": "132 kV Regional Feeder", "downstream_benefit": "South District & Hospital Feeder"},
  {"id": "pwr-5", "name": "West Harbor Substation", "sector": "PWR", "lat": 16.480, "lng": 81.450, "status": "operational", "criticality": 3, "backup_cap_hours": 0, "backup_hours_left": 0, "repair_time_hrs": 4, "repair_cost": 45, "capacity": "66 kV Harbor Feed", "downstream_benefit": "Port Pumping & Cranes"},

  # WATER SECTOR
  {"id": "wtr-5", "name": "River Intake Sluice Gate", "sector": "WTR", "lat": 16.590, "lng": 81.465, "status": "operational", "criticality": 4, "backup_cap_hours": 1, "backup_hours_left": 1, "repair_time_hrs": 4, "repair_cost": 30, "capacity": "Flood Control Gate", "downstream_benefit": "Hydraulic Head Pressure"},
  {"id": "wtr-1", "name": "Central Water Treatment Plant", "sector": "WTR", "lat": 16.555, "lng": 81.480, "status": "operational", "criticality": 5, "backup_cap_hours": 3, "backup_hours_left": 3, "repair_time_hrs": 5, "repair_cost": 60, "capacity": "120 MLD River Intake", "downstream_benefit": "Supplies 140,000 Citizens & Hospitals"},
  {"id": "wtr-2", "name": "North Booster Pumping Station", "sector": "WTR", "lat": 16.585, "lng": 81.520, "status": "operational", "criticality": 4, "backup_cap_hours": 2, "backup_hours_left": 2, "repair_time_hrs": 4, "repair_cost": 35, "capacity": "45 MLD Booster", "downstream_benefit": "Pressurizes North Medical Zone"},
  {"id": "wtr-3", "name": "South Water Reservoir & Tank", "sector": "WTR", "lat": 16.480, "lng": 81.530, "status": "operational", "criticality": 3, "backup_cap_hours": 6, "backup_hours_left": 6, "repair_time_hrs": 3, "repair_cost": 25, "capacity": "80 ML Gravity Tank", "downstream_benefit": "Gravity Backup for South Core"},
  {"id": "wtr-4", "name": "District Potable Distribution", "sector": "WTR", "lat": 16.520, "lng": 81.575, "status": "operational", "criticality": 4, "backup_cap_hours": 1, "backup_hours_left": 1, "repair_time_hrs": 3, "repair_cost": 30, "capacity": "Primary Pipeline Grid", "downstream_benefit": "Feeds Dialysis & Apex Hospital"},

  # HEALTHCARE SECTOR
  {"id": "med-1", "name": "Apex Multi-Specialty Hospital", "sector": "MED", "lat": 16.530, "lng": 81.550, "status": "operational", "criticality": 5, "backup_cap_hours": 4, "backup_hours_left": 4, "repair_time_hrs": 6, "repair_cost": 95, "capacity": "1,200 Beds / 80 ICU", "downstream_benefit": "Level 1 Trauma & Surgical Hub"},
  {"id": "med-2", "name": "Trauma & Dialysis Center", "sector": "MED", "lat": 16.550, "lng": 81.590, "status": "operational", "criticality": 4, "backup_cap_hours": 3, "backup_hours_left": 3, "repair_time_hrs": 4, "repair_cost": 45, "capacity": "350 Beds / 40 Dialysis", "downstream_benefit": "Emergency Dialysis Units"},
  {"id": "med-3", "name": "District Community Clinic", "sector": "MED", "lat": 16.485, "lng": 81.575, "status": "operational", "criticality": 3, "backup_cap_hours": 2, "backup_hours_left": 2, "repair_time_hrs": 3, "repair_cost": 25, "capacity": "150 Beds Clinic", "downstream_benefit": "First-aid triage & quarantine"},
  {"id": "med-4", "name": "Medical Cold Storage Facility", "sector": "MED", "lat": 16.525, "lng": 81.500, "status": "operational", "criticality": 4, "backup_cap_hours": 5, "backup_hours_left": 5, "repair_time_hrs": 3, "repair_cost": 40, "capacity": "10,000 Vaccine/Blood Units", "downstream_benefit": "Vaccine & Anti-venom bank"},

  # TELECOM SECTOR
  {"id": "tel-1", "name": "Central Optical Fiber Exchange", "sector": "TEL", "lat": 16.520, "lng": 81.525, "status": "operational", "criticality": 4, "backup_cap_hours": 4, "backup_hours_left": 4, "repair_time_hrs": 4, "repair_cost": 50, "capacity": "100 Gbps Backbone", "downstream_benefit": "Backhaul for Dispatch & Banks"},
  {"id": "tel-2", "name": "North Cellular Tower Alpha", "sector": "TEL", "lat": 16.565, "lng": 81.540, "status": "operational", "criticality": 3, "backup_cap_hours": 2, "backup_hours_left": 2, "repair_time_hrs": 2, "repair_cost": 20, "capacity": "5G/4G Cell Mast", "downstream_benefit": "Civilian Emergency Alerting"},
  {"id": "tel-3", "name": "South Cellular Tower Beta", "sector": "TEL", "lat": 16.470, "lng": 81.550, "status": "operational", "criticality": 3, "backup_cap_hours": 2, "backup_hours_left": 2, "repair_time_hrs": 2, "repair_cost": 20, "capacity": "5G/4G Cell Mast", "downstream_benefit": "South Sector Mobile Comms"},
  {"id": "tel-4", "name": "Emergency Dispatch Radio Trunk", "sector": "TEL", "lat": 16.538, "lng": 81.570, "status": "operational", "criticality": 5, "backup_cap_hours": 6, "backup_hours_left": 6, "repair_time_hrs": 5, "repair_cost": 55, "capacity": "TETRA Radio System", "downstream_benefit": "Ambulance, Police & Fire 911"},

  # TRANSPORT SECTOR
  {"id": "trn-1", "name": "Emergency Transit Depot", "sector": "TRN", "lat": 16.500, "lng": 81.515, "status": "operational", "criticality": 4, "backup_cap_hours": 2, "backup_hours_left": 2, "repair_time_hrs": 3, "repair_cost": 35, "capacity": "60 Ambulances & Buses", "downstream_benefit": "Evacuation Fleet Command"},
  {"id": "trn-2", "name": "Metro Traffic Signal Hub", "sector": "TRN", "lat": 16.540, "lng": 81.510, "status": "operational", "criticality": 3, "backup_cap_hours": 3, "backup_hours_left": 3, "repair_time_hrs": 3, "repair_cost": 30, "capacity": "120 Controlled Junctions", "downstream_benefit": "Green Corridor Traffic Routing"},
  {"id": "trn-3", "name": "North River Arterial Bridge", "sector": "TRN", "lat": 16.575, "lng": 81.505, "status": "operational", "criticality": 4, "backup_cap_hours": 0, "backup_hours_left": 0, "repair_time_hrs": 8, "repair_cost": 90, "capacity": "4-Lane Evacuation Span", "downstream_benefit": "Main North Evacuation Route"},
  {"id": "trn-4", "name": "Logistics Relief Yard", "sector": "TRN", "lat": 16.460, "lng": 81.610, "status": "operational", "criticality": 3, "backup_cap_hours": 2, "backup_hours_left": 2, "repair_time_hrs": 4, "repair_cost": 40, "capacity": "Heavy Truck Staging", "downstream_benefit": "Food & Relief Distribution"}
]

SEED_EDGES = [
  {"from": "pwr-3", "to": "pwr-1", "type": "HVDC Grid", "weight": 1.0},
  {"from": "pwr-3", "to": "pwr-2", "type": "HVDC Grid", "weight": 1.0},
  {"from": "pwr-3", "to": "pwr-5", "type": "66kV Line", "weight": 0.8},
  {"from": "pwr-1", "to": "wtr-1", "type": "High Voltage Feed", "weight": 1.0},
  {"from": "pwr-1", "to": "wtr-2", "type": "Pump Power", "weight": 0.9},
  {"from": "pwr-1", "to": "tel-2", "type": "Mast Power", "weight": 0.8},
  {"from": "pwr-1", "to": "trn-2", "type": "Signals Power", "weight": 0.8},
  {"from": "pwr-2", "to": "med-1", "type": "Primary Feeder", "weight": 1.0},
  {"from": "pwr-2", "to": "wtr-3", "type": "Pump Power", "weight": 0.9},
  {"from": "pwr-2", "to": "tel-1", "type": "Exchange Feed", "weight": 1.0},
  {"from": "pwr-2", "to": "tel-3", "type": "Mast Power", "weight": 0.8},
  {"from": "pwr-4", "to": "med-1", "type": "Microgrid Auxiliary", "weight": 0.7},
  {"from": "pwr-4", "to": "med-4", "type": "Cold Storage Feeder", "weight": 0.9},
  {"from": "wtr-5", "to": "wtr-1", "type": "Raw Water Intake", "weight": 1.0},
  {"from": "wtr-1", "to": "wtr-2", "type": "Main Conduit", "weight": 1.0},
  {"from": "wtr-2", "to": "wtr-4", "type": "Distribution Pipe", "weight": 1.0},
  {"from": "wtr-4", "to": "med-1", "type": "Clean Water Feed", "weight": 1.0},
  {"from": "wtr-4", "to": "med-2", "type": "Dialysis Water Supply", "weight": 1.0},
  {"from": "wtr-3", "to": "trn-1", "type": "Depot Supply", "weight": 0.6},
  {"from": "tel-1", "to": "tel-4", "type": "Dispatch Backbone", "weight": 1.0},
  {"from": "tel-1", "to": "tel-2", "type": "Fiber Trunk", "weight": 0.9},
  {"from": "tel-4", "to": "med-1", "type": "911 Emergency Line", "weight": 0.9},
  {"from": "tel-4", "to": "trn-1", "type": "CAD Telemetry", "weight": 0.8},
  {"from": "tel-2", "to": "med-2", "type": "Telemetry", "weight": 0.7},
  {"from": "trn-2", "to": "trn-3", "type": "Corridor Control", "weight": 0.8},
  {"from": "trn-1", "to": "med-1", "type": "Ambulance Route", "weight": 0.9}
]

SEED_SCENARIOS = [
  {
    "id": "flood",
    "name": "Scenario 1: Riverine Flood + Substation Alpha Inundation",
    "description": "Severe 100-Year Riverine Flood. Substation Alpha flooded, knocking out main feed to Water Treatment & North Grid.",
    "initial_disruptions": ["pwr-1", "wtr-1", "wtr-5"]
  },
  {
    "id": "cyclone",
    "name": "Scenario 2: Category 4 Cyclone (215 km/h • Saffir-Simpson Scale)",
    "description": "Category 4 Cyclone (215 km/h / 135 mph Sustained Winds • Saffir-Simpson Scale) sheared Substation Beta high-voltage tower and severed Central Optical Fiber.",
    "initial_disruptions": ["pwr-2", "tel-1"]
  },
  {
    "id": "grid_trip",
    "name": "Scenario 3: Baseload Thermal Plant Trip",
    "description": "Sudden 500 MW loss causes regional voltage instability and extensive cascading load shedding.",
    "initial_disruptions": ["pwr-3"]
  },
  {
    "id": "normal",
    "name": "Scenario 4: Baseline Normal (Nominal 100%)",
    "description": "All 22 municipal critical infrastructure assets operating under nominal baseline conditions.",
    "initial_disruptions": []
  }
]

