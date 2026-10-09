/**
 * Digital Twin for Emergency Infrastructure - Simulation Engine
 * Code Flayer 2.0 - Team 18 (PS-19)
 * Vishnu Institute of Technology
 * 
 * Implements:
 * - 24 Synthetic Assets across 5 Critical Sectors (PWR, WTR, MED, TEL, TRN)
 * - Directed Inter-dependency Graph & Time-aware Cascading Failure Propagation
 * - Backup-capacity and time-to-exhaustion modeling
 * - Recovery Optimization ranking (inspired by Google OR-Tools priority scheduling)
 */

class InfrastructureDigitalTwin {
  constructor() {
    this.sectors = {
      PWR: { name: 'Power Grid', color: '#f59e0b', code: 'PWR', icon: 'zap' },
      WTR: { name: 'Water & Sanitation', color: '#06b6d4', code: 'WTR', icon: 'droplet' },
      MED: { name: 'Healthcare & Trauma', color: '#f43f5e', code: 'MED', icon: 'activity' },
      TEL: { name: 'Telecom & Comms', color: '#a855f7', code: 'TEL', icon: 'radio' },
      TRN: { name: 'Transport & Evac', color: '#10b981', code: 'TRN', icon: 'truck' }
    };

    this.assets = [];
    this.edges = [];
    this.simulationTime = 0; // in hours
    this.isSimulating = false;
    this.history = [];
    this.activeScenarioName = 'Baseline Normal';
    this.lastComputeTimeMs = 4.2;

    this.initDefaultNetwork();
  }

  initDefaultNetwork() {
    // 24 synthetic assets distributed realistically across spatial coords (0 to 1000 x, 0 to 650 y)
    this.assets = [
      // POWER SECTOR (Base Foundation)
      { id: 'pwr-1', name: 'Grid Substation Alpha', sector: 'PWR', x: 200, y: 150, status: 'operational', criticality: 5, backupCapHours: 0, backupHoursLeft: 0, repairTimeHrs: 6, repairCost: 80 },
      { id: 'pwr-2', name: 'Grid Substation Beta', sector: 'PWR', x: 260, y: 480, status: 'operational', criticality: 4, backupCapHours: 0, backupHoursLeft: 0, repairTimeHrs: 5, repairCost: 65 },
      { id: 'pwr-3', name: 'Thermal Power Plant', sector: 'PWR', x: 90, y: 310, status: 'operational', criticality: 5, backupCapHours: 0, backupHoursLeft: 0, repairTimeHrs: 12, repairCost: 150 },
      { id: 'pwr-4', name: 'Solar/BESS Microgrid', sector: 'PWR', x: 380, y: 280, status: 'operational', criticality: 3, backupCapHours: 8, backupHoursLeft: 8, repairTimeHrs: 4, repairCost: 40 },

      // WATER SECTOR
      { id: 'wtr-1', name: 'Central Water Treatment', sector: 'WTR', x: 440, y: 140, status: 'operational', criticality: 5, backupCapHours: 3, backupHoursLeft: 3, repairTimeHrs: 5, repairCost: 55 },
      { id: 'wtr-2', name: 'North Pumping Station', sector: 'WTR', x: 620, y: 120, status: 'operational', criticality: 4, backupCapHours: 2, backupHoursLeft: 2, repairTimeHrs: 4, repairCost: 35 },
      { id: 'wtr-3', name: 'South Water Reservoir', sector: 'WTR', x: 420, y: 520, status: 'operational', criticality: 3, backupCapHours: 6, backupHoursLeft: 6, repairTimeHrs: 3, repairCost: 30 },
      { id: 'wtr-4', name: 'District Water Distribution', sector: 'WTR', x: 740, y: 200, status: 'operational', criticality: 4, backupCapHours: 1, backupHoursLeft: 1, repairTimeHrs: 3, repairCost: 25 },

      // HEALTHCARE SECTOR (High Criticality Beneficiary)
      { id: 'med-1', name: 'City Apex Hospital', sector: 'MED', x: 680, y: 330, status: 'operational', criticality: 5, backupCapHours: 4, backupHoursLeft: 4, repairTimeHrs: 6, repairCost: 90 },
      { id: 'med-2', name: 'Trauma & Dialysis Center', sector: 'MED', x: 860, y: 260, status: 'operational', criticality: 4, backupCapHours: 3, backupHoursLeft: 3, repairTimeHrs: 4, repairCost: 50 },
      { id: 'med-3', name: 'District Community Clinic', sector: 'MED', x: 880, y: 440, status: 'operational', criticality: 3, backupCapHours: 2, backupHoursLeft: 2, repairTimeHrs: 3, repairCost: 30 },
      { id: 'med-4', name: 'Medical Cold Storage Hub', sector: 'MED', x: 530, y: 340, status: 'operational', criticality: 4, backupCapHours: 5, backupHoursLeft: 5, repairTimeHrs: 3, repairCost: 45 },

      // TELECOM SECTOR
      { id: 'tel-1', name: 'Central Fiber Exchange', sector: 'TEL', x: 380, y: 390, status: 'operational', criticality: 4, backupCapHours: 4, backupHoursLeft: 4, repairTimeHrs: 4, repairCost: 50 },
      { id: 'tel-2', name: 'Cell Tower North-Alpha', sector: 'TEL', x: 550, y: 220, status: 'operational', criticality: 3, backupCapHours: 2, backupHoursLeft: 2, repairTimeHrs: 2, repairCost: 20 },
      { id: 'tel-3', name: 'Cell Tower South-Beta', sector: 'TEL', x: 650, y: 500, status: 'operational', criticality: 3, backupCapHours: 2, backupHoursLeft: 2, repairTimeHrs: 2, repairCost: 20 },
      { id: 'tel-4', name: 'Emergency Dispatch Radio Trunk', sector: 'TEL', x: 780, y: 390, status: 'operational', criticality: 5, backupCapHours: 6, backupHoursLeft: 6, repairTimeHrs: 5, repairCost: 60 },

      // TRANSPORT SECTOR
      { id: 'trn-1', name: 'Emergency Services Transit Hub', sector: 'TRN', x: 500, y: 460, status: 'operational', criticality: 4, backupCapHours: 2, backupHoursLeft: 2, repairTimeHrs: 4, repairCost: 40 },
      { id: 'trn-2', name: 'Metro Signal Control Hub', sector: 'TRN', x: 330, y: 200, status: 'operational', criticality: 3, backupCapHours: 3, backupHoursLeft: 3, repairTimeHrs: 3, repairCost: 35 },
      { id: 'trn-3', name: 'North Evacuation Arterial Bridge', sector: 'TRN', x: 760, y: 100, status: 'operational', criticality: 4, backupCapHours: 0, backupHoursLeft: 0, repairTimeHrs: 7, repairCost: 85 },
      { id: 'trn-4', name: 'Harbor Logistics Yard', sector: 'TRN', x: 170, y: 600, status: 'operational', criticality: 3, backupCapHours: 1, backupHoursLeft: 1, repairTimeHrs: 4, repairCost: 40 },

      // EXTENDED NODES FOR COMPREHENSIVE 24-ASSET NETWORK
      { id: 'pwr-5', name: 'Industrial Substation Gamma', sector: 'PWR', x: 130, y: 450, status: 'operational', criticality: 3, backupCapHours: 0, backupHoursLeft: 0, repairTimeHrs: 4, repairCost: 45 },
      { id: 'wtr-5', name: 'Chemical Treatment Annex', sector: 'WTR', x: 530, y: 80, status: 'operational', criticality: 3, backupCapHours: 1, backupHoursLeft: 1, repairTimeHrs: 3, repairCost: 25 },
      { id: 'med-5', name: 'Emergency Blood Bank', sector: 'MED', x: 720, y: 460, status: 'operational', criticality: 4, backupCapHours: 4, backupHoursLeft: 4, repairTimeHrs: 3, repairCost: 40 },
      { id: 'tel-5', name: 'Satellite Uplink Station', sector: 'TEL', x: 260, y: 330, status: 'operational', criticality: 4, backupCapHours: 5, backupHoursLeft: 5, repairTimeHrs: 4, repairCost: 55 }
    ];

    // Directed Dependency Edges: from Source (Provider) to Target (Consumer/Dependent)
    // If Source fails, Target loses that feed!
    this.edges = [
      // Primary Power feeds to Substations & Microgrids
      { from: 'pwr-3', to: 'pwr-1', type: 'hvdc_feed', weight: 1.0 },
      { from: 'pwr-3', to: 'pwr-2', type: 'hvdc_feed', weight: 1.0 },
      { from: 'pwr-3', to: 'pwr-5', type: 'hvdc_feed', weight: 0.8 },
      { from: 'pwr-1', to: 'pwr-4', type: 'grid_sync', weight: 0.5 },

      // Substation Alpha Dependencies (North & Center)
      { from: 'pwr-1', to: 'wtr-1', type: 'primary_power', weight: 1.0 },
      { from: 'pwr-1', to: 'wtr-5', type: 'primary_power', weight: 0.9 },
      { from: 'pwr-1', to: 'tel-2', type: 'primary_power', weight: 0.8 },
      { from: 'pwr-1', to: 'trn-2', type: 'signaling_power', weight: 0.8 },
      { from: 'pwr-1', to: 'tel-5', type: 'primary_power', weight: 0.9 },

      // Substation Beta Dependencies (South & Emergency Core)
      { from: 'pwr-2', to: 'wtr-3', type: 'primary_power', weight: 0.9 },
      { from: 'pwr-2', to: 'tel-1', type: 'primary_power', weight: 1.0 },
      { from: 'pwr-2', to: 'trn-1', type: 'primary_power', weight: 0.8 },
      { from: 'pwr-2', to: 'tel-3', type: 'primary_power', weight: 0.8 },

      // Microgrid / Backup Power Feed to Medical Cold Storage & Hospital
      { from: 'pwr-4', to: 'med-4', type: 'solar_backup', weight: 0.7 },
      { from: 'pwr-1', to: 'med-4', type: 'primary_power', weight: 0.9 },

      // Water Dependencies
      { from: 'wtr-5', to: 'wtr-1', type: 'chemical_feed', weight: 0.8 },
      { from: 'wtr-1', to: 'wtr-2', type: 'treated_flow', weight: 1.0 },
      { from: 'wtr-2', to: 'wtr-4', type: 'potable_pipe', weight: 1.0 },
      { from: 'wtr-4', to: 'med-1', type: 'potable_water', weight: 1.0 }, // Hospital needs clean water!
      { from: 'wtr-4', to: 'med-2', type: 'dialysis_water', weight: 1.0 }, // Dialysis cannot operate without water!
      { from: 'wtr-3', to: 'trn-4', type: 'fire_suppression', weight: 0.6 },

      // Healthcare Dual Power Dependencies
      { from: 'pwr-4', to: 'med-1', type: 'aux_power', weight: 0.6 },
      { from: 'tel-2', to: 'med-1', type: 'telemetry', weight: 0.7 },
      { from: 'pwr-1', to: 'med-1', type: 'grid_feeder', weight: 1.0 },
      { from: 'pwr-2', to: 'med-2', type: 'grid_feeder', weight: 1.0 },
      { from: 'med-1', to: 'med-5', type: 'cryo_transfer', weight: 0.8 },
      { from: 'pwr-2', to: 'med-5', type: 'cold_chain_power', weight: 1.0 },
      { from: 'pwr-2', to: 'med-3', type: 'clinic_power', weight: 0.8 },

      // Telecom Dependencies
      { from: 'tel-5', to: 'tel-1', type: 'backbone_link', weight: 1.0 },
      { from: 'tel-1', to: 'tel-2', type: 'fiber_backhaul', weight: 0.9 },
      { from: 'tel-1', to: 'tel-3', type: 'fiber_backhaul', weight: 0.9 },
      { from: 'tel-1', to: 'tel-4', type: 'dispatch_trunk', weight: 1.0 },
      { from: 'tel-4', to: 'med-1', type: 'emergency_911', weight: 0.9 },
      { from: 'tel-4', to: 'trn-1', type: 'dispatch_comms', weight: 0.9 },

      // Transport Inter-dependencies
      { from: 'trn-2', to: 'trn-3', type: 'traffic_management', weight: 0.8 },
      { from: 'trn-1', to: 'med-1', type: 'ambulance_route', weight: 0.9 },
      { from: 'trn-1', to: 'trn-4', type: 'hazmat_freight', weight: 0.6 }
    ];
  }

  // Pre-configured Disaster Scenarios
  getScenarios() {
    return [
      {
        id: 'scenario-flood-pwr',
        name: 'Scenario A: Flood + Substation Alpha Inundation',
        description: 'Heavy precipitation triggers localized riverbank overflow, flooding Grid Substation Alpha and knocking out Water Treatment & North Pumping.',
        initialDisruptions: ['pwr-1', 'wtr-5']
      },
      {
        id: 'scenario-cyclone-grid',
        name: 'Scenario B: Severe Cyclone & Telemetry Outage',
        description: 'Category 3 gale force winds topple high-voltage feeder at Substation Beta and sever fiber backhaul at Central Fiber Exchange.',
        initialDisruptions: ['pwr-2', 'tel-1']
      },
      {
        id: 'scenario-plant-trip',
        name: 'Scenario C: Thermal Plant Cascading Trip',
        description: 'Turbine failure trips Thermal Power Plant completely, causing widespread load shedding across all substations.',
        initialDisruptions: ['pwr-3']
      },
      {
        id: 'scenario-multi-compound',
        name: 'Scenario D: Compound Multi-Hazard Crisis',
        description: 'Earthquake tremors induce simultaneous grid transformer fires, pipeline fractures, and transit hub structural closure.',
        initialDisruptions: ['pwr-1', 'wtr-1', 'trn-1']
      }
    ];
  }

  // Apply a scenario
  applyScenario(scenarioId) {
    const startTime = performance.now();
    this.resetNetwork();

    const scenario = this.getScenarios().find(s => s.id === scenarioId);
    if (!scenario) return;

    this.activeScenarioName = scenario.name;
    scenario.initialDisruptions.forEach(assetId => {
      const asset = this.assets.find(a => a.id === assetId);
      if (asset) {
        asset.status = 'disrupted';
        asset.disruptionReason = 'Direct Hazard Damage';
        asset.failedAtHour = 0;
      }
    });

    this.simulationTime = 0;
    this.calculateCascades();
    this.lastComputeTimeMs = Math.round((performance.now() - startTime) * 100) / 100;
  }

  // Toggle single node status manually (Sandbox Mode)
  toggleAssetDisruption(assetId) {
    const startTime = performance.now();
    const asset = this.assets.find(a => a.id === assetId);
    if (!asset) return;

    if (asset.status === 'operational') {
      asset.status = 'disrupted';
      asset.disruptionReason = 'Manual Operator Injection';
      asset.failedAtHour = this.simulationTime;
    } else {
      asset.status = 'operational';
      asset.backupHoursLeft = asset.backupCapHours;
      delete asset.disruptionReason;
      delete asset.failedAtHour;
    }

    this.calculateCascades();
    this.lastComputeTimeMs = Math.round((performance.now() - startTime) * 100) / 100;
  }

  // Step simulation time forward by 1 hour (Time-aware backup degradation)
  stepTime(hours = 1) {
    const startTime = performance.now();
    this.simulationTime += hours;

    // Degrade backup batteries/generators for nodes currently relying on backup
    this.assets.forEach(asset => {
      if (asset.status === 'at_risk' || (asset.status === 'operational' && this.isRelyingOnBackup(asset.id))) {
        if (asset.backupHoursLeft > 0) {
          asset.backupHoursLeft = Math.max(0, asset.backupHoursLeft - hours);
          if (asset.backupHoursLeft === 0) {
            asset.status = 'disrupted';
            asset.disruptionReason = `Backup Exhausted (T+${this.simulationTime}h)`;
            asset.failedAtHour = this.simulationTime;
          }
        }
      }
    });

    this.calculateCascades();
    this.lastComputeTimeMs = Math.round((performance.now() - startTime) * 100) / 100;
  }

  // Check if asset is currently missing primary upstream feed but supported by local backup
  isRelyingOnBackup(assetId) {
    const incoming = this.edges.filter(e => e.to === assetId);
    if (incoming.length === 0) return false;

    const brokenPrimary = incoming.some(edge => {
      const parent = this.assets.find(a => a.id === edge.from);
      return parent && parent.status === 'disrupted';
    });

    return brokenPrimary;
  }

  // Core BFS Dependency Propagation Engine (Time-Aware Cascades)
  calculateCascades() {
    let changed = true;
    let iterations = 0;
    const maxIterations = 20;

    while (changed && iterations < maxIterations) {
      changed = false;
      iterations++;

      this.assets.forEach(asset => {
        if (asset.status === 'disrupted') return; // already down

        // Inspect upstream dependencies
        const incomingEdges = this.edges.filter(e => e.to === asset.id);
        if (incomingEdges.length === 0) return; // Independent root asset

        let primaryFeedDown = false;
        let downStreamProviders = [];

        incomingEdges.forEach(edge => {
          const provider = this.assets.find(a => a.id === edge.from);
          if (provider && provider.status === 'disrupted') {
            primaryFeedDown = true;
            downStreamProviders.push(provider.name);
          }
        });

        if (primaryFeedDown) {
          // Check if backup capacity exists and has hours remaining
          if (asset.backupHoursLeft > 0) {
            if (asset.status !== 'at_risk') {
              asset.status = 'at_risk';
              asset.disruptionReason = `Running on Backup (${asset.backupHoursLeft}h left; lost ${downStreamProviders[0]})`;
              changed = true;
            }
          } else {
            // No backup or backup exhausted -> Cascading Failure!
            asset.status = 'disrupted';
            asset.disruptionReason = `Cascading loss: ${downStreamProviders.join(', ')}`;
            asset.failedAtHour = this.simulationTime;
            changed = true;
          }
        }
      });
    }
  }

  // Recovery Optimizer: Google OR-Tools inspired Priority Heuristic
  // Evaluates downstream cascade impact score, asset criticality weight, and repair feasibility
  generateRecoveryPlan() {
    const disruptedAssets = this.assets.filter(a => a.status === 'disrupted' || a.status === 'at_risk');
    if (disruptedAssets.length === 0) return [];

    const candidates = disruptedAssets.map(asset => {
      // Calculate how many downstream assets directly or transitively depend on this node
      const reachableDownstream = this.getDownstreamBeneficiaries(asset.id);
      
      // Calculate projected restoration score
      // Score = (Criticality * 10) + (Downstream count * 15) + (downstream criticality sum * 5)
      const downstreamCriticalitySum = reachableDownstream.reduce((acc, curr) => acc + curr.criticality, 0);
      const restorationScore = (asset.criticality * 12) + (reachableDownstream.length * 18) + (downstreamCriticalitySum * 6);
      
      // Efficiency ratio = Score / repairCost
      const efficiencyRatio = Math.round((restorationScore / (asset.repairCost || 1)) * 10) / 10;

      return {
        asset,
        reachableDownstream,
        downstreamCount: reachableDownstream.length,
        restorationScore,
        efficiencyRatio,
        repairTimeHrs: asset.repairTimeHrs,
        repairCost: asset.repairCost,
        recommendedAction: this.getRecoveryActionName(asset)
      };
    });

    // Sort by restoration score descending (Greedy optimal queue)
    candidates.sort((a, b) => b.restorationScore - a.restorationScore);

    return candidates;
  }

  getRecoveryActionName(asset) {
    switch (asset.sector) {
      case 'PWR':
        return `Dispatch Grid Repair Unit to ${asset.name} (Substation Feeder Re-route)`;
      case 'WTR':
        return `Activate Auxiliary Pump bypass & sanitize line at ${asset.name}`;
      case 'MED':
        return `Deploy Mobile Generator Trailer & Emergency Water Tanker to ${asset.name}`;
      case 'TEL':
        return `Splice Optical Trunk & Deploy Satellite Emergency Van to ${asset.name}`;
      case 'TRN':
        return `Clear debris & establish emergency corridor for ${asset.name}`;
      default:
        return `Rapid Response Team assigned to ${asset.name}`;
    }
  }

  // Execute the top recommended recovery action
  applyTopRecoveryAction() {
    const plan = this.generateRecoveryPlan();
    if (plan.length === 0) return null;

    const top = plan[0];
    const asset = this.assets.find(a => a.id === top.asset.id);
    if (asset) {
      asset.status = 'operational';
      asset.backupHoursLeft = asset.backupCapHours;
      delete asset.disruptionReason;
      delete asset.failedAtHour;
    }

    // Re-evaluate network downstream: if upstream is restored, downstream may recover
    this.recomputeHealthAfterRepair();
    return top;
  }

  recomputeHealthAfterRepair() {
    // Reset all non-initiator nodes that can now receive power/services
    // For simplicity, let's re-run cascade from remaining disrupted base nodes
    const baseDisrupted = this.assets.filter(a => a.status === 'disrupted' && (a.disruptionReason?.includes('Direct Hazard') || a.disruptionReason?.includes('Manual Operator')));
    
    // Set all others to operational initially
    this.assets.forEach(a => {
      if (!baseDisrupted.some(b => b.id === a.id)) {
        a.status = 'operational';
        a.backupHoursLeft = a.backupCapHours;
        delete a.disruptionReason;
        delete a.failedAtHour;
      }
    });

    this.calculateCascades();
  }

  // Transitively find downstream beneficiaries
  getDownstreamBeneficiaries(assetId) {
    const visited = new Set();
    const queue = [assetId];

    while (queue.length > 0) {
      const current = queue.shift();
      const outgoing = this.edges.filter(e => e.from === current);
      outgoing.forEach(edge => {
        if (!visited.has(edge.to) && edge.to !== assetId) {
          visited.add(edge.to);
          queue.push(edge.to);
        }
      });
    }

    return Array.from(visited).map(id => this.assets.find(a => a.id === id)).filter(Boolean);
  }

  // Reset entire network to baseline operational state
  resetNetwork() {
    this.simulationTime = 0;
    this.activeScenarioName = 'Baseline Normal';
    this.assets.forEach(asset => {
      asset.status = 'operational';
      asset.backupHoursLeft = asset.backupCapHours;
      delete asset.disruptionReason;
      delete asset.failedAtHour;
    });
    this.lastComputeTimeMs = 3.5;
  }

  // Get current system resilience score (0 to 100%)
  getMetrics() {
    const totalAssets = this.assets.length;
    const operationalCount = this.assets.filter(a => a.status === 'operational').length;
    const atRiskCount = this.assets.filter(a => a.status === 'at_risk').length;
    const disruptedCount = this.assets.filter(a => a.status === 'disrupted').length;

    // Weighted Resilience calculation based on criticality
    let totalWeight = 0;
    let healthyWeight = 0;

    this.assets.forEach(a => {
      totalWeight += a.criticality;
      if (a.status === 'operational') healthyWeight += a.criticality;
      else if (a.status === 'at_risk') healthyWeight += a.criticality * 0.6; // partial capacity
    });

    const resilienceIndex = Math.round((healthyWeight / totalWeight) * 100);
    const criticalMedDisrupted = this.assets.filter(a => a.sector === 'MED' && a.status === 'disrupted').length;
    const cascadeRatio = disruptedCount > 0 ? Math.round(((disruptedCount - 1) / Math.max(1, disruptedCount)) * 100) : 0;

    return {
      totalAssets,
      operationalCount,
      atRiskCount,
      disruptedCount,
      resilienceIndex,
      criticalMedDisrupted,
      cascadeRatio,
      simulationTimeHrs: this.simulationTime,
      computeLatencyMs: this.lastComputeTimeMs
    };
  }
}

// Export for browser
window.InfrastructureDigitalTwin = InfrastructureDigitalTwin;
