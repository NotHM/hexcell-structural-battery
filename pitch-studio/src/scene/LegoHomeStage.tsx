import React, { useMemo, useRef } from 'react';
import { useFrame, type ThreeEvent } from '@react-three/fiber';
import * as THREE from 'three';
import type {
  DiverterMode,
  LayerInspectInfo,
  SceneState,
  TileMetrics,
} from '../types/pitch';
import { LAYER_INSPECT_CATALOG } from '../data/fallbackData';
import {
  createHexPrismGeometry,
  createHexRingGeometry,
  scadMmToGltfMeters,
} from './HexGeometryUtils';

export const HOME_CANONICAL_NODES = [
  'home_earth_cutaway',
  'home_level_underground',
  'home_level_ground',
  'home_level_upper',
  'home_swap_block',
  'home_carbon_vault',
  'home_carbon_blocks',
  'home_pellet_burner',
  'home_hvac_hot_air',
  'home_hvac_cooling',
  'home_solar_array',
  'home_wind_mast',
  'home_wind_rotor',
  'home_thermal_room_partition',
  'home_water_heater',
  'home_thermal_dampers',
  'home_outlet_blocks',
  'shipping_pallet_stack',
] as const;

export const HOME_NODE_EMISSIVE: Record<string, string> = {
  home_earth_cutaway: '#92400E',
  home_level_underground: '#64748B',
  home_level_ground: '#94A3B8',
  home_level_upper: '#CBD5E1',
  home_swap_block: '#F59E0B',
  home_carbon_vault: '#94A3B8',
  home_carbon_blocks: '#FF6B00',
  home_pellet_burner: '#EF4444',
  home_hvac_hot_air: '#F59E0B',
  home_hvac_cooling: '#38BDF8',
  home_solar_array: '#3B82F6',
  home_wind_mast: '#CBD5E1',
  home_wind_rotor: '#56B4E9',
  home_thermal_room_partition: '#F59E0B',
  home_water_heater: '#FB7185',
  home_thermal_dampers: '#38BDF8',
  home_outlet_blocks: '#10B981',
  shipping_pallet_stack: '#E69F00',
};

const SORTED_HOME_NODES = [...HOME_CANONICAL_NODES].sort((a, b) => b.length - a.length);

export function resolveHomeNodeName(obj: THREE.Object3D): string | null {
  let cur: THREE.Object3D | null = obj;
  while (cur) {
    if (cur.name) {
      const lower = cur.name.toLowerCase();
      for (const canonical of SORTED_HOME_NODES) {
        if (
          lower === canonical ||
          lower.startsWith(`${canonical}.`) ||
          lower.startsWith(`${canonical}_`)
        ) {
          return canonical;
        }
      }
      if (lower.includes('thermal_room') || lower.includes('partition')) return 'home_thermal_room_partition';
      if (lower.includes('water_heater') || lower.includes('dhw_tank')) return 'home_water_heater';
      if (lower.includes('damper')) return 'home_thermal_dampers';
      if (lower.includes('outlet')) return 'home_outlet_blocks';
      if (lower.includes('pallet')) return 'shipping_pallet_stack';
    }
    cur = cur.parent;
  }
  return null;
}

/**
 * Computes realistic blackbody-inspired thermal glow color & intensity for carbon blocks (250..1400 °C).
 */
export function carbonTempToGlow(tempC: number): { color: THREE.Color; intensity: number } {
  const norm = THREE.MathUtils.clamp((tempC - 250) / 1150, 0, 1);
  const color = new THREE.Color();
  if (norm < 0.35) {
    color.set('#5C1108').lerp(new THREE.Color('#D93800'), norm / 0.35);
  } else if (norm < 0.78) {
    color.set('#D93800').lerp(new THREE.Color('#FF8C1A'), (norm - 0.35) / 0.43);
  } else {
    color.set('#FF8C1A').lerp(new THREE.Color('#FFE07A'), (norm - 0.78) / 0.22);
  }
  const intensity = 0.18 + Math.pow(norm, 1.35) * 2.55;
  return { color, intensity };
}

interface HomeNodeRecord {
  canonical: string;
  object: THREE.Object3D;
  basePos: THREE.Vector3;
  baseRot: THREE.Euler;
  worldCenter: THREE.Vector3;
  spinAxis?: 'x' | 'y' | 'z';
  swapDir?: THREE.Vector3;
  materials: Array<{
    mat: THREE.MeshStandardMaterial;
    baseEmissive: THREE.Color;
    baseEmissiveIntensity: number;
    baseOpacity: number;
    baseTransparent: boolean;
    baseDepthWrite: boolean;
  }>;
}

/**
 * Rich architectural procedural fallback for the V3 3-Level Stacked LEGO Home
 * including the Partitioned R-42 Basement Thermal Room, 80-gal Indirect Water Heater,
 * Winter-Only Floor Damper + DHW Loop, and Ground Floor/Second Floor Built-In Outlet Blocks.
 */
function buildProceduralLegoHome3Level(): THREE.Group {
  const root = new THREE.Group();
  root.name = 'procedural_lego_home_3level';

  const makeHexFloorShell = (
    name: string,
    yBase: number,
    height: number,
    outerFlatM: number,
    wallThickM: number,
    color: string,
  ) => {
    const grp = new THREE.Group();
    grp.name = name;

    // Slab deck
    const slab = new THREE.Mesh(
      createHexPrismGeometry(outerFlatM, 0.22, 0.02),
      new THREE.MeshStandardMaterial({ color: '#64748B', roughness: 0.88, metalness: 0.06 }),
    );
    slab.position.y = yBase;
    slab.castShadow = true;
    slab.receiveShadow = true;
    grp.add(slab);

    // Cutaway 4-wall horseshoe of stacked concrete+CF hex blocks
    const wallMat = new THREE.MeshStandardMaterial({ color, roughness: 0.84, metalness: 0.06 });
    const R = outerFlatM / Math.sqrt(3);
    const sideLen = R;
    for (let side = 1; side <= 4; side++) {
      const a0 = (side * Math.PI) / 3;
      const a1 = ((side + 1) * Math.PI) / 3;
      const mx = ((Math.cos(a0) + Math.cos(a1)) * 0.5) * R;
      const mz = ((Math.sin(a0) + Math.sin(a1)) * 0.5) * R;
      const rotY = -Math.atan2(Math.sin(a1) - Math.sin(a0), Math.cos(a1) - Math.cos(a0));

      const wall = new THREE.Mesh(
        new THREE.BoxGeometry(sideLen * 0.96, height - 0.24, wallThickM),
        wallMat,
      );
      wall.position.set(mx * 0.94, yBase + 0.22 + (height - 0.24) * 0.5, mz * 0.94);
      wall.rotation.y = rotY;
      wall.castShadow = true;
      wall.receiveShadow = true;
      grp.add(wall);
    }

    const band = new THREE.Mesh(
      createHexRingGeometry(outerFlatM + 0.02, outerFlatM - 0.06, 0.06),
      new THREE.MeshStandardMaterial({ color: '#334155', roughness: 0.7, metalness: 0.25 }),
    );
    band.position.y = yBase + height - 0.06;
    grp.add(band);

    root.add(grp);
    return grp;
  };

  // 1. Cutaway earth/subsoil collar around Basement (Y = -2.7..0)
  const earth = new THREE.Group();
  earth.name = 'home_earth_cutaway';
  const earthMat = new THREE.MeshStandardMaterial({ color: '#3B2818', roughness: 0.95, metalness: 0.02 });
  const earthBack = new THREE.Mesh(new THREE.BoxGeometry(8.8, 2.7, 3.6), earthMat);
  earthBack.position.set(0, -1.35, -3.4);
  earthBack.receiveShadow = true;
  const earthLeft = new THREE.Mesh(new THREE.BoxGeometry(2.0, 2.7, 5.2), earthMat);
  earthLeft.position.set(-4.0, -1.35, -0.6);
  const turfTop = new THREE.Mesh(
    new THREE.BoxGeometry(8.8, 0.12, 3.6),
    new THREE.MeshStandardMaterial({ color: '#2E4A2E', roughness: 0.92 }),
  );
  turfTop.position.set(0, -0.02, -3.4);
  earth.add(earthBack, earthLeft, turfTop);
  root.add(earth);

  // 2. Three stacked structural LEGO levels: Basement, Ground Floor, Second Floor
  makeHexFloorShell('home_level_underground', -2.7, 2.7, 5.8, 0.34, '#6B7280');
  makeHexFloorShell('home_level_ground', 0.0, 2.7, 5.6, 0.3, '#94989B');
  makeHexFloorShell('home_level_upper', 2.7, 2.7, 5.6, 0.28, '#A5ABB2');

  // 3. Single swap-out wall block on Ground Floor front-right corner
  const swapBlock = new THREE.Mesh(
    new THREE.BoxGeometry(0.45, 0.38, 0.36),
    new THREE.MeshStandardMaterial({
      color: '#D97706',
      roughness: 0.45,
      metalness: 0.22,
      emissive: '#E69F00',
      emissiveIntensity: 0.25,
    }),
  );
  swapBlock.name = 'home_swap_block';
  swapBlock.position.set(2.55, 1.35, 1.15);
  swapBlock.castShadow = true;
  root.add(swapBlock);

  // 4. V3 Partitioned R-42 Insulated Basement Thermal Room Partition Wall + Type 3 Door
  const partition = new THREE.Group();
  partition.name = 'home_thermal_room_partition';
  const partConcreteMat = new THREE.MeshStandardMaterial({ color: '#78716C', roughness: 0.85, metalness: 0.06 });
  const rockwoolMat = new THREE.MeshStandardMaterial({ color: '#D97706', roughness: 0.92, metalness: 0.02 });
  const doorFrameMat = new THREE.MeshStandardMaterial({ color: '#334155', roughness: 0.55, metalness: 0.35 });

  // Left & right insulated wings at Z = +0.56 m separating front cool Main Basement from rear Thermal Room
  const partLeft = new THREE.Mesh(new THREE.BoxGeometry(1.75, 2.35, 0.22), partConcreteMat);
  partLeft.position.set(-1.55, -1.32, 0.45);
  const partRight = new THREE.Mesh(new THREE.BoxGeometry(1.75, 2.35, 0.22), partConcreteMat);
  partRight.position.set(1.55, -1.32, 0.45);
  const partCoreStrip = new THREE.Mesh(new THREE.BoxGeometry(4.8, 0.14, 0.12), rockwoolMat);
  partCoreStrip.position.set(0, -0.14, 0.45);
  // Type 3 Insulated Single Door Frame right in the Thermal Room partition
  const partHeader = new THREE.Mesh(new THREE.BoxGeometry(1.35, 0.32, 0.24), doorFrameMat);
  partHeader.position.set(0, -0.32, 0.45);
  const partDoorLeaf = new THREE.Mesh(
    new THREE.BoxGeometry(0.92, 1.98, 0.09),
    new THREE.MeshStandardMaterial({ color: '#475569', roughness: 0.5, metalness: 0.35 }),
  );
  partDoorLeaf.position.set(0, -1.46, 0.45);
  partition.add(partLeft, partRight, partCoreStrip, partHeader, partDoorLeaf);
  root.add(partition);

  // 5. Basement Superheated Carbon Thermal Vault (inside Thermal Room left bay)
  const vault = new THREE.Group();
  vault.name = 'home_carbon_vault';
  const vaultMat = new THREE.MeshStandardMaterial({ color: '#334155', roughness: 0.65, metalness: 0.48 });
  const vBack = new THREE.Mesh(new THREE.BoxGeometry(1.65, 1.55, 0.16), vaultMat);
  vBack.position.set(-1.05, -1.62, -1.35);
  const vSide = new THREE.Mesh(new THREE.BoxGeometry(0.16, 1.55, 1.35), vaultMat);
  vSide.position.set(-1.82, -1.62, -0.75);
  const vTop = new THREE.Mesh(new THREE.BoxGeometry(1.65, 0.16, 1.35), vaultMat);
  vTop.position.set(-1.05, -0.82, -0.75);
  vault.add(vBack, vSide, vTop);
  root.add(vault);

  // 6. Superheated Carbon/Graphite Thermal Blocks inside the Vault
  const carbon = new THREE.Group();
  carbon.name = 'home_carbon_blocks';
  const carbonMat = new THREE.MeshStandardMaterial({
    color: '#292524',
    roughness: 0.55,
    metalness: 0.35,
    emissive: '#FF6B00',
    emissiveIntensity: 1.65,
  });
  for (let row = 0; row < 4; row++) {
    for (let col = 0; col < 3; col++) {
      const blk = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.23, 0.85), carbonMat);
      blk.position.set(-1.45 + col * 0.42, -2.25 + row * 0.28, -0.75);
      carbon.add(blk);
    }
  }
  root.add(carbon);

  // 7. V3 80-Gallon Indirect Domestic Water Heater (inside Thermal Room center-rear bay)
  const waterHeater = new THREE.Group();
  waterHeater.name = 'home_water_heater';
  const tankMat = new THREE.MeshStandardMaterial({ color: '#CBD5E1', roughness: 0.28, metalness: 0.85 });
  const coilMat = new THREE.MeshStandardMaterial({
    color: '#B45309',
    roughness: 0.3,
    metalness: 0.85,
    emissive: '#F97316',
    emissiveIntensity: 0.2,
  });
  const tank = new THREE.Mesh(new THREE.CylinderGeometry(0.305, 0.305, 1.58, 24), tankMat);
  tank.position.set(0.18, -1.66, -1.18);
  const coil = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.032, 10, 24), coilMat);
  coil.rotation.x = Math.PI / 2;
  coil.position.set(0.18, -1.85, -1.18);
  const dhwRiser = new THREE.Mesh(
    new THREE.CylinderGeometry(0.045, 0.045, 5.4, 12),
    new THREE.MeshStandardMaterial({ color: '#E11D48', roughness: 0.42, metalness: 0.45 }),
  );
  dhwRiser.position.set(0.18, 1.55, -1.18);
  waterHeater.add(tank, coil, dhwRiser);
  root.add(waterHeater);

  // 8. V3 Winter-Only Floor Damper + On-Demand DHW Heat-Exchange Loop
  const dampers = new THREE.Group();
  dampers.name = 'home_thermal_dampers';
  const damperHousingMat = new THREE.MeshStandardMaterial({ color: '#475569', roughness: 0.38, metalness: 0.72 });
  const dhwLoopMat = new THREE.MeshStandardMaterial({ color: '#EA580C', roughness: 0.35, metalness: 0.65 });
  // Ceiling bulkhead Winter Floor Damper box right under Ground Floor slab
  const winterGate = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.22, 0.48), damperHousingMat);
  winterGate.position.set(-0.35, -0.18, -0.58);
  // Short insulated DHW exchanger loop linking Carbon Core & Pellet Burner to Water Heater
  const dhwBridgeLeft = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 1.15, 12), dhwLoopMat);
  dhwBridgeLeft.rotation.z = Math.PI / 2;
  dhwBridgeLeft.position.set(-0.42, -1.45, -1.0);
  const dhwBridgeRight = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 1.05, 12), dhwLoopMat);
  dhwBridgeRight.rotation.z = Math.PI / 2;
  dhwBridgeRight.position.set(0.82, -1.45, -1.0);
  dampers.add(winterGate, dhwBridgeLeft, dhwBridgeRight);
  root.add(dampers);

  // 9. High-Efficiency Biomass Pellet Burner + Hopper + Flue (inside Thermal Room right bay)
  const pellet = new THREE.Group();
  pellet.name = 'home_pellet_burner';
  const pelletBody = new THREE.Mesh(
    new THREE.BoxGeometry(0.72, 1.15, 0.7),
    new THREE.MeshStandardMaterial({
      color: '#1E293B',
      roughness: 0.5,
      metalness: 0.65,
      emissive: '#FF4500',
      emissiveIntensity: 0.35,
    }),
  );
  pelletBody.position.set(1.35, -1.88, -0.75);
  const hopper = new THREE.Mesh(
    new THREE.CylinderGeometry(0.3, 0.19, 0.85, 12),
    new THREE.MeshStandardMaterial({ color: '#92400E', roughness: 0.6, metalness: 0.35 }),
  );
  hopper.position.set(1.88, -1.65, -0.75);
  const flue = new THREE.Mesh(
    new THREE.CylinderGeometry(0.08, 0.08, 7.6, 16),
    new THREE.MeshStandardMaterial({ color: '#94A3B8', roughness: 0.3, metalness: 0.85 }),
  );
  flue.position.set(1.35, 2.1, -1.05);
  pellet.add(pelletBody, hopper, flue);
  root.add(pellet);

  // 10. Hot-Air Supply Plenum & Vertical Risers (downstream of Winter-Only Floor Damper)
  const hotAir = new THREE.Group();
  hotAir.name = 'home_hvac_hot_air';
  const hotMat = new THREE.MeshStandardMaterial({ color: '#D97706', roughness: 0.38, metalness: 0.62 });
  const riser = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.14, 5.2, 16), hotMat);
  riser.position.set(-0.35, 2.35, -0.58);
  const floorBranch1 = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.14, 0.22), hotMat);
  floorBranch1.position.set(0.2, 0.12, -0.2);
  const floorBranch2 = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.14, 0.22), hotMat);
  floorBranch2.position.set(0.2, 2.82, -0.2);
  hotAir.add(riser, floorBranch1, floorBranch2);
  root.add(hotAir);

  // 11. Underground Earth-Coupled Cooling Loop & Cold Ducts
  const cool = new THREE.Group();
  cool.name = 'home_hvac_cooling';
  const coolMat = new THREE.MeshStandardMaterial({ color: '#0284C7', roughness: 0.36, metalness: 0.55 });
  const earthTube1 = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 3.6, 16), coolMat);
  earthTube1.rotation.z = Math.PI / 2;
  earthTube1.position.set(-2.9, -2.15, 0.95);
  const coolRiser = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 6.1, 16), coolMat);
  coolRiser.position.set(-1.65, 0.95, 0.95);
  const coolFloorLoop = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.12, 0.18), coolMat);
  coolFloorLoop.position.set(-0.1, 0.08, 0.95);
  cool.add(earthTube1, coolRiser, coolFloorLoop);
  root.add(cool);

  // 12. V4 Ground Floor & Second Floor Built-In Interior Wall Outlet Blocks
  const outlets = new THREE.Group();
  outlets.name = 'home_outlet_blocks';
  const outletPlateMat = new THREE.MeshStandardMaterial({
    color: '#F1F5F9',
    roughness: 0.28,
    metalness: 0.18,
    emissive: '#10B981',
    emissiveIntensity: 0.35,
  });
  const outletCoords: Array<[number, number, number]> = [
    [-1.4, 0.72, -1.95],
    [1.2, 0.72, -1.95],
    [-1.4, 3.42, -1.95],
    [1.2, 3.42, -1.95],
  ];
  for (const [ox, oy, oz] of outletCoords) {
    const plate = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.24, 0.06), outletPlateMat);
    plate.position.set(ox, oy, oz);
    outlets.add(plate);
  }
  root.add(outlets);

  // 13. Rooftop Solar PV Array (on Second Floor roof at Y = 5.45 m)
  const solar = new THREE.Group();
  solar.name = 'home_solar_array';
  const pvMat = new THREE.MeshStandardMaterial({
    color: '#1D4ED8',
    roughness: 0.22,
    metalness: 0.55,
    emissive: '#0C2D6B',
    emissiveIntensity: 0.25,
  });
  for (let i = 0; i < 3; i++) {
    const panel = new THREE.Mesh(new THREE.BoxGeometry(1.15, 0.06, 2.2), pvMat);
    panel.position.set(-1.35 + i * 1.24, 5.75, -0.35);
    panel.rotation.x = 0.34;
    panel.castShadow = true;
    solar.add(panel);
  }
  root.add(solar);

  // 14. Rooftop Wind Turbine Mast + Nacelle
  const mast = new THREE.Group();
  mast.name = 'home_wind_mast';
  const towerMat = new THREE.MeshStandardMaterial({ color: '#E2E8F0', roughness: 0.32, metalness: 0.72 });
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.12, 1.75, 16), towerMat);
  pole.position.set(1.45, 6.25, 0.45);
  const nacelle = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.24, 0.58), towerMat);
  nacelle.position.set(1.45, 7.12, 0.45);
  mast.add(pole, nacelle);
  root.add(mast);

  // 15. 3-Blade Wind Rotor centered around local origin and placed at nacelle nose!
  const rotor = new THREE.Group();
  rotor.name = 'home_wind_rotor';
  rotor.position.set(1.45, 7.12, 0.78);
  const bladeMat = new THREE.MeshStandardMaterial({ color: '#F8FAFC', roughness: 0.28, metalness: 0.4 });
  const hub = new THREE.Mesh(new THREE.SphereGeometry(0.11, 14, 14), bladeMat);
  rotor.add(hub);
  for (let b = 0; b < 3; b++) {
    const bladeHolder = new THREE.Group();
    bladeHolder.rotation.z = (b * Math.PI * 2) / 3;
    const blade = new THREE.Mesh(new THREE.BoxGeometry(0.12, 1.05, 0.03), bladeMat);
    blade.position.y = 0.55;
    bladeHolder.add(blade);
    rotor.add(bladeHolder);
  }
  root.add(rotor);

  return root;
}

/**
 * Procedural fallback for standardized 1200x1000 mm freight shipping pallet stacked with HexCell blocks.
 */
function buildProceduralShippingPallet(): THREE.Group {
  const root = new THREE.Group();
  const stack = new THREE.Group();
  stack.name = 'shipping_pallet_stack';

  const woodMat = new THREE.MeshStandardMaterial({ color: '#9A6B3F', roughness: 0.86, metalness: 0.04 });
  const deck = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.04, 1.0), woodMat);
  deck.position.y = 0.11;
  deck.castShadow = true;
  deck.receiveShadow = true;
  stack.add(deck);

  for (const x of [-0.52, 0, 0.52]) {
    const runner = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.09, 0.98), woodMat);
    runner.position.set(x, 0.045, 0);
    runner.castShadow = true;
    runner.receiveShadow = true;
    stack.add(runner);
  }

  const blockGeom = createHexPrismGeometry(0.29, 0.06, 0.004);
  const blockMat = new THREE.MeshStandardMaterial({ color: '#94989B', roughness: 0.84, metalness: 0.06 });
  for (let layer = 0; layer < 8; layer++) {
    for (let r = -1; r <= 1; r++) {
      for (let c = -1; c <= 1; c++) {
        const blk = new THREE.Mesh(blockGeom, blockMat);
        blk.position.set(
          c * 0.32 + (r % 2 === 0 ? 0 : 0.08),
          0.135 + layer * 0.062,
          r * 0.3,
        );
        blk.castShadow = true;
        blk.receiveShadow = true;
        stack.add(blk);
      }
    }
  }

  const strapMat = new THREE.MeshStandardMaterial({
    color: '#E69F00',
    roughness: 0.3,
    metalness: 0.85,
  });
  for (const x of [-0.34, 0.34]) {
    const strap = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.54, 0.96), strapMat);
    strap.position.set(x, 0.39, 0);
    stack.add(strap);
  }

  root.add(stack);
  return root;
}

/**
 * V3 Dual HVAC + Strict Winter-Only Floor Heat Gating + Year-Round Isolated On-Demand DHW Loop
 * + Earth-Coupled Cooling + Rooftop Renewable Power Particles inside the 3-Level Stacked LEGO Home.
 */
function HomeHvacAirflowParticles({
  sceneState,
  carbonCenter,
  pelletCenter,
  waterHeaterCenter,
  damperCenter,
  hotCenter,
  coolCenter,
  solarCenter,
  windCenter,
}: {
  sceneState: SceneState;
  carbonCenter: THREE.Vector3;
  pelletCenter: THREE.Vector3;
  waterHeaterCenter: THREE.Vector3;
  damperCenter: THREE.Vector3;
  hotCenter: THREE.Vector3;
  coolCenter: THREE.Vector3;
  solarCenter: THREE.Vector3;
  windCenter: THREE.Vector3;
}) {
  const hotRef = useRef<THREE.Points>(null);
  const dhwHeatRef = useRef<THREE.Points>(null);
  const dhwRiserRef = useRef<THREE.Points>(null);
  const coolRef = useRef<THREE.Points>(null);
  const powerRef = useRef<THREE.Points>(null);

  const hotCount = 220;
  const dhwHeatCount = 110;
  const dhwRiserCount = 64;
  const coolCount = 220;
  const powerCount = 72;

  const {
    hotPositions,
    hotSeeds,
    dhwHeatPositions,
    dhwHeatSeeds,
    dhwRiserPositions,
    dhwRiserSeeds,
    coolPositions,
    coolSeeds,
    powerPositions,
    powerSeeds,
  } = useMemo(() => {
    const hp = new Float32Array(hotCount * 3);
    const hs = new Float32Array(hotCount * 3);
    const dhp = new Float32Array(dhwHeatCount * 3);
    const dhs = new Float32Array(dhwHeatCount * 3);
    const drp = new Float32Array(dhwRiserCount * 3);
    const drs = new Float32Array(dhwRiserCount * 3);
    const cp = new Float32Array(coolCount * 3);
    const cs = new Float32Array(coolCount * 3);
    const pp = new Float32Array(powerCount * 3);
    const ps = new Float32Array(powerCount * 3);

    for (let i = 0; i < hotCount; i++) {
      hs[i * 3] = (i % 37) / 37;
      hs[i * 3 + 1] = ((i * 137.5) % 360) * (Math.PI / 180);
      hs[i * 3 + 2] = i % 3;
    }
    for (let i = 0; i < dhwHeatCount; i++) {
      dhs[i * 3] = (i % 29) / 29;
      dhs[i * 3 + 1] = ((i * 113.7) % 360) * (Math.PI / 180);
      dhs[i * 3 + 2] = i % 2; // 0=supply leg to water heater, 1=return coil swirl inside tank
    }
    for (let i = 0; i < dhwRiserCount; i++) {
      drs[i * 3] = (i % 32) / 32;
      drs[i * 3 + 1] = ((i * 73.1) % 360) * (Math.PI / 180);
      drs[i * 3 + 2] = i % 2;
    }
    for (let i = 0; i < coolCount; i++) {
      cs[i * 3] = (i % 41) / 41;
      cs[i * 3 + 1] = ((i * 97.3) % 360) * (Math.PI / 180);
      cs[i * 3 + 2] = i % 3;
    }
    for (let i = 0; i < powerCount; i++) {
      ps[i * 3] = (i % 24) / 24;
      ps[i * 3 + 1] = i % 2;
      ps[i * 3 + 2] = ((i * 19) % 10) / 10;
    }
    return {
      hotPositions: hp,
      hotSeeds: hs,
      dhwHeatPositions: dhp,
      dhwHeatSeeds: dhs,
      dhwRiserPositions: drp,
      dhwRiserSeeds: drs,
      coolPositions: cp,
      coolSeeds: cs,
      powerPositions: pp,
      powerSeeds: ps,
    };
  }, []);

  // STRICT WINTER-ONLY FLOOR HEAT GATING:
  // In summer_cool mode, Winter Floor Damper is SEALED CLOSED => ZERO warm air particles enter living floors!
  const showFloorHeat =
    sceneState.season_mode === 'winter_heat' || sceneState.season_mode === 'dual_flow';

  // Year-round On-Demand Water Heater loop runs strictly inside the insulated Thermal Room!
  const showDhw = sceneState.dhw_demand_active;

  const showCool =
    sceneState.season_mode === 'summer_cool' ||
    sceneState.season_mode === 'dual_flow' ||
    sceneState.diverter_mode === 'cool_floor_blocks' ||
    sceneState.highlight_nodes.includes('home_hvac_cooling');

  const showPower = sceneState.solar_pv_kw + sceneState.wind_turbine_kw > 0.2;

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    const peelYFirst = sceneState.home_peel * 0.9;
    const peelYSecond = sceneState.home_peel * 1.8;

    // 1. Winter-Only Floor Heat Particles (strictly gated OFF in summer_cool!)
    if (hotRef.current && showFloorHeat) {
      const attr = hotRef.current.geometry.getAttribute('position') as THREE.BufferAttribute;
      const arr = attr.array as Float32Array;
      const tempFactor = THREE.MathUtils.clamp((sceneState.carbon_temp_c - 250) / 950, 0.3, 1.4);
      const speed = 0.28 + 0.22 * tempFactor + (sceneState.pellet_burner_active ? 0.1 : 0);
      const floorHeatingBoost =
        sceneState.season_mode === 'winter_heat' || sceneState.diverter_mode === 'heat_floor';
      const rx = damperCenter.x;
      const rz = damperCenter.z;

      for (let i = 0; i < hotCount; i++) {
        const phase = (hotSeeds[i * 3] + t * speed) % 1;
        const ang = hotSeeds[i * 3 + 1];
        const lane = hotSeeds[i * 3 + 2];

        if (lane === 0 || !floorHeatingBoost) {
          // Rising warm plume from Thermal Room ceiling bulkhead damper up through hot-air riser
          const startY = Math.min(-0.25, damperCenter.y);
          const endY = sceneState.home_level_second ? 4.8 + peelYSecond : 2.1 + peelYFirst;
          const y = THREE.MathUtils.lerp(startY, endY, phase);
          const swirlR = 0.14 + 0.15 * Math.sin(phase * Math.PI);
          arr[i * 3] = THREE.MathUtils.lerp(rx, hotCenter.x, phase * 0.5) + Math.cos(ang + t * 2.2) * swirlR;
          arr[i * 3 + 1] = y;
          arr[i * 3 + 2] = THREE.MathUtils.lerp(rz, hotCenter.z, phase * 0.5) + Math.sin(ang + t * 2.2) * swirlR;
        } else if (lane === 1 && sceneState.home_level_ground) {
          // Underfloor radiant hot-air sweep beneath Ground Floor slab
          const rad = 0.25 + phase * 2.25;
          arr[i * 3] = Math.cos(ang) * rad;
          arr[i * 3 + 1] = 0.14 + peelYFirst + Math.sin(phase * Math.PI) * 0.12;
          arr[i * 3 + 2] = Math.sin(ang) * rad;
        } else if (sceneState.home_level_second) {
          // Underfloor hot-air sweep beneath Second Floor slab
          const rad = 0.25 + phase * 2.2;
          arr[i * 3] = Math.cos(ang) * rad;
          arr[i * 3 + 1] = 2.84 + peelYSecond + Math.sin(phase * Math.PI) * 0.12;
          arr[i * 3 + 2] = Math.sin(ang) * rad;
        } else {
          // Stay strictly inside Thermal Room if upper floors hidden
          arr[i * 3] = THREE.MathUtils.lerp(carbonCenter.x, damperCenter.x, phase);
          arr[i * 3 + 1] = THREE.MathUtils.lerp(carbonCenter.y, -0.35, phase);
          arr[i * 3 + 2] = THREE.MathUtils.lerp(carbonCenter.z, damperCenter.z, phase);
        }
      }
      attr.needsUpdate = true;
    }

    // 2. Year-Round On-Demand DHW Heat-Exchange Loop (STRICTLY INSIDE INSULATED THERMAL ROOM!)
    if (dhwHeatRef.current && showDhw) {
      const attr = dhwHeatRef.current.geometry.getAttribute('position') as THREE.BufferAttribute;
      const arr = attr.array as Float32Array;
      const usePelletSource = sceneState.carbon_temp_c < 300;
      const src = usePelletSource ? pelletCenter : carbonCenter;
      const dst = waterHeaterCenter;
      const speed = 0.48;

      for (let i = 0; i < dhwHeatCount; i++) {
        const phase = (dhwHeatSeeds[i * 3] + t * speed) % 1;
        const ang = dhwHeatSeeds[i * 3 + 1];
        const leg = dhwHeatSeeds[i * 3 + 2];

        if (leg === 0) {
          // Tight insulated duct flow strictly between Carbon Core (or Pellet Burner if < 300 °C) and Water Heater!
          const arch = Math.sin(phase * Math.PI) * 0.16;
          arr[i * 3] = THREE.MathUtils.lerp(src.x, dst.x, phase) + Math.cos(ang) * 0.05;
          arr[i * 3 + 1] = Math.min(-0.45, THREE.MathUtils.lerp(src.y, dst.y, phase) + arch);
          arr[i * 3 + 2] = THREE.MathUtils.lerp(src.z, dst.z, phase) + Math.sin(ang) * 0.05;
        } else {
          // Helical internal coil heat-exchange swirl strictly inside the 80-gal stainless Water Heater tank!
          const coilAngle = ang + phase * Math.PI * 6;
          const coilR = 0.21;
          arr[i * 3] = dst.x + Math.cos(coilAngle) * coilR;
          arr[i * 3 + 1] = Math.min(-0.65, dst.y - 0.55 + phase * 1.05);
          arr[i * 3 + 2] = dst.z + Math.sin(coilAngle) * coilR;
        }
      }
      attr.needsUpdate = true;
    }

    // 3. Insulated Domestic Hot-Water Supply Riser Pulses (tight vertical pipe straight to taps — 0 floor heat spread!)
    if (dhwRiserRef.current && showDhw) {
      const attr = dhwRiserRef.current.geometry.getAttribute('position') as THREE.BufferAttribute;
      const arr = attr.array as Float32Array;
      const speed = 0.34;
      const topTapY = sceneState.home_level_second
        ? 3.85 + peelYSecond
        : sceneState.home_level_ground
          ? 1.45 + peelYFirst
          : -0.35;

      for (let i = 0; i < dhwRiserCount; i++) {
        const phase = (dhwRiserSeeds[i * 3] + t * speed) % 1;
        const ang = dhwRiserSeeds[i * 3 + 1];
        const pipeR = 0.045;
        arr[i * 3] = waterHeaterCenter.x + Math.cos(ang) * pipeR;
        arr[i * 3 + 1] = THREE.MathUtils.lerp(waterHeaterCenter.y + 0.55, topTapY, phase);
        arr[i * 3 + 2] = waterHeaterCenter.z + Math.sin(ang) * pipeR;
      }
      attr.needsUpdate = true;
    }

    // 4. Cool Cyan Earth-Coupled Cooling & Block-Cooling Particles (flows cleanly in Cool Main Basement & Floors)
    if (coolRef.current && showCool) {
      const attr = coolRef.current.geometry.getAttribute('position') as THREE.BufferAttribute;
      const arr = attr.array as Float32Array;
      const blockCooling = sceneState.diverter_mode === 'cool_floor_blocks';
      const speed = blockCooling ? 0.42 : 0.3;

      for (let i = 0; i < coolCount; i++) {
        const phase = (coolSeeds[i * 3] + t * speed) % 1;
        const ang = coolSeeds[i * 3 + 1];
        const lane = coolSeeds[i * 3 + 2];

        if (lane === 0) {
          arr[i * 3] = THREE.MathUtils.lerp(-4.2, coolCenter.x, phase);
          arr[i * 3 + 1] = -2.15 + Math.sin(phase * Math.PI * 2) * 0.08;
          arr[i * 3 + 2] = coolCenter.z + Math.cos(ang) * 0.16;
        } else if (lane === 1) {
          const rad = 0.2 + phase * 2.35;
          const onSecond = i % 2 === 1 && sceneState.home_level_second;
          arr[i * 3] = Math.cos(ang) * rad;
          arr[i * 3 + 1] = onSecond ? 2.78 + peelYSecond : 0.08 + peelYFirst;
          arr[i * 3 + 2] = Math.sin(ang) * rad;
        } else if (blockCooling) {
          const wallR = 2.55;
          const wallY = THREE.MathUtils.lerp(
            -0.2,
            sceneState.home_level_second ? 4.9 + peelYSecond : 2.4 + peelYFirst,
            phase,
          );
          arr[i * 3] = Math.cos(ang) * wallR;
          arr[i * 3 + 1] = wallY;
          arr[i * 3 + 2] = Math.sin(ang) * wallR;
        } else {
          arr[i * 3] = coolCenter.x + Math.cos(ang) * 0.16;
          arr[i * 3 + 1] = THREE.MathUtils.lerp(-2.1, 2.5 + peelYFirst, phase);
          arr[i * 3 + 2] = coolCenter.z + Math.sin(ang) * 0.16;
        }
      }
      attr.needsUpdate = true;
    }

    // 5. Rooftop Solar + Wind Power Conduit Pulses descending into Basement Carbon Core
    if (powerRef.current && showPower) {
      const attr = powerRef.current.geometry.getAttribute('position') as THREE.BufferAttribute;
      const arr = attr.array as Float32Array;
      const kwNorm = THREE.MathUtils.clamp((sceneState.solar_pv_kw + sceneState.wind_turbine_kw) / 14, 0.2, 1.4);
      const speed = 0.24 + 0.34 * kwNorm;

      for (let i = 0; i < powerCount; i++) {
        const phase = (powerSeeds[i * 3] + t * speed) % 1;
        const isWind = powerSeeds[i * 3 + 1] === 1;
        const topX = isWind ? windCenter.x : solarCenter.x;
        const topZ = isWind ? windCenter.z : solarCenter.z;
        const topY = (isWind ? windCenter.y : solarCenter.y) + peelYSecond;

        arr[i * 3] = THREE.MathUtils.lerp(topX, carbonCenter.x, Math.pow(phase, 1.5));
        arr[i * 3 + 1] = THREE.MathUtils.lerp(topY, carbonCenter.y + 0.2, phase);
        arr[i * 3 + 2] = THREE.MathUtils.lerp(topZ, carbonCenter.z, Math.pow(phase, 1.5));
      }
      attr.needsUpdate = true;
    }
  });

  return (
    <group>
      {/* Winter-Only Radiant Floor Heat Particles (0 particles rendered in summer_cool!) */}
      {showFloorHeat && (
        <points ref={hotRef}>
          <bufferGeometry>
            <bufferAttribute attach="attributes-position" args={[hotPositions, 3]} />
          </bufferGeometry>
          <pointsMaterial
            color="#FF7A18"
            size={0.14}
            transparent
            opacity={0.9}
            blending={THREE.AdditiveBlending}
            depthWrite={false}
            sizeAttenuation
          />
        </points>
      )}

      {/* Year-Round On-Demand DHW Heat-Exchange Loop (Strictly inside Insulated Thermal Room!) */}
      {showDhw && (
        <>
          <points ref={dhwHeatRef}>
            <bufferGeometry>
              <bufferAttribute attach="attributes-position" args={[dhwHeatPositions, 3]} />
            </bufferGeometry>
            <pointsMaterial
              color="#FFA51F"
              size={0.145}
              transparent
              opacity={0.95}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
              sizeAttenuation
            />
          </points>
          <points ref={dhwRiserRef}>
            <bufferGeometry>
              <bufferAttribute attach="attributes-position" args={[dhwRiserPositions, 3]} />
            </bufferGeometry>
            <pointsMaterial
              color="#FB7185"
              size={0.12}
              transparent
              opacity={0.9}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
              sizeAttenuation
            />
          </points>
        </>
      )}

      {/* Cool 14.5 °C Earth-Coupled Subsoil Cooling Particles */}
      {showCool && (
        <points ref={coolRef}>
          <bufferGeometry>
            <bufferAttribute attach="attributes-position" args={[coolPositions, 3]} />
          </bufferGeometry>
          <pointsMaterial
            color="#38BDF8"
            size={0.135}
            transparent
            opacity={0.9}
            blending={THREE.AdditiveBlending}
            depthWrite={false}
            sizeAttenuation
          />
        </points>
      )}

      {/* Rooftop Solar + Wind Charging Pulses */}
      {showPower && (
        <points ref={powerRef}>
          <bufferGeometry>
            <bufferAttribute attach="attributes-position" args={[powerPositions, 3]} />
          </bufferGeometry>
          <pointsMaterial
            color="#FACC15"
            size={0.11}
            transparent
            opacity={0.75}
            blending={THREE.AdditiveBlending}
            depthWrite={false}
            sizeAttenuation
          />
        </points>
      )}
    </group>
  );
}

/**
 * Single-Tile Underfloor & Through-Block Airflow Particles driven by the Plumber Diverter Toggle.
 */
export function TileAirflowParticles({
  diverterMode,
  explode,
  visible,
}: {
  diverterMode: DiverterMode;
  explode: number;
  visible: boolean;
}) {
  const pointsRef = useRef<THREE.Points>(null);
  const count = 96;

  const { positions, seeds } = useMemo(() => {
    const pos = new Float32Array(count * 3);
    const s = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      s[i * 3] = (i % 24) / 24;
      s[i * 3 + 1] = ((i * 60) % 360) * (Math.PI / 180);
      s[i * 3 + 2] = i % 2;
    }
    return { positions: pos, seeds: s };
  }, []);

  useFrame(({ clock }) => {
    if (!pointsRef.current || !visible) return;
    const t = clock.getElapsedTime();
    const speed = diverterMode === 'bypass' ? 0.22 : 0.65;
    const attr = pointsRef.current.geometry.getAttribute('position') as THREE.BufferAttribute;
    const arr = attr.array as Float32Array;

    for (let i = 0; i < count; i++) {
      const phase = (seeds[i * 3] + t * speed) % 1;
      const laneAngle = seeds[i * 3 + 1];
      const kind = seeds[i * 3 + 2];

      if (diverterMode === 'bypass') {
        arr[i * 3] = Math.cos(laneAngle) * 0.025;
        arr[i * 3 + 1] = 0.005;
        arr[i * 3 + 2] = -0.17 + phase * 0.34;
      } else if (kind === 0 || diverterMode === 'heat_floor') {
        const r = 0.02 + phase * 0.155;
        arr[i * 3] = Math.cos(laneAngle + phase * 0.4) * r;
        arr[i * 3 + 1] = 0.007 + Math.sin(phase * Math.PI) * 0.006;
        arr[i * 3 + 2] = Math.sin(laneAngle + phase * 0.4) * r;
      } else {
        const r = 0.132 + 0.014 * Math.sin(phase * Math.PI);
        arr[i * 3] = Math.cos(laneAngle) * r;
        arr[i * 3 + 1] = 0.008 + phase * (0.048 + explode * 0.14);
        arr[i * 3 + 2] = Math.sin(laneAngle) * r;
      }
    }
    attr.needsUpdate = true;
  });

  if (!visible) return null;

  const color =
    diverterMode === 'heat_floor'
      ? '#FF7A18'
      : diverterMode === 'cool_floor_blocks'
        ? '#38BDF8'
        : '#34D399';

  return (
    <points ref={pointsRef}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial
        color={color}
        size={0.009}
        transparent
        opacity={diverterMode === 'bypass' ? 0.45 : 0.9}
        blending={THREE.AdditiveBlending}
        depthWrite={false}
        sizeAttenuation
      />
    </points>
  );
}

/**
 * Interactive V3 3-Level Stacked LEGO Home + Partitioned R-42 Basement Thermal Room
 * + 80-gal Indirect Water Heater + Strict Winter-Only Floor Damper + On-Demand DHW Loop
 * + Interior Built-In Wall Outlets + Spinning Wind Rotor + Animated Wall Swap-Out.
 */
export function LegoHome3LevelAssembly({
  sceneState,
  homeGlb,
  metrics,
  hoveredNode,
  onHoverNode,
  anchorMapRef,
}: {
  sceneState: SceneState;
  homeGlb: THREE.Group | null;
  metrics: TileMetrics;
  hoveredNode: string | null;
  onHoverNode: (info: LayerInspectInfo | null) => void;
  anchorMapRef: React.MutableRefObject<Record<string, THREE.Vector3>>;
}) {
  const {
    homeRoot,
    nodeRecords,
    carbonCenter,
    pelletCenter,
    waterHeaterCenter,
    damperCenter,
    hotCenter,
    coolCenter,
    solarCenter,
    windCenter,
    outletIndicatorSpots,
    swapOrigin,
    swapDir,
  } = useMemo(() => {
    const root = homeGlb ? homeGlb.clone(true) : buildProceduralLegoHome3Level();
    root.updateMatrixWorld(true);

    const records: HomeNodeRecord[] = [];
    const seen = new Set<THREE.Object3D>();
    const box = new THREE.Box3();
    const size = new THREE.Vector3();
    const center = new THREE.Vector3();

    let carbonPos = new THREE.Vector3(-1.05, -1.65, -0.75);
    let pelletPos = new THREE.Vector3(1.35, -1.65, -0.75);
    let waterPos = new THREE.Vector3(0.18, -1.66, -1.18);
    let damperPos = new THREE.Vector3(-0.35, -0.18, -0.58);
    let hotPos = new THREE.Vector3(-0.35, -0.4, -0.58);
    let coolPos = new THREE.Vector3(-1.65, -1.6, 0.95);
    let solarPos = new THREE.Vector3(-0.6, 5.7, -0.35);
    let windPos = new THREE.Vector3(1.65, 6.8, -1.08);
    let swapOrig = new THREE.Vector3(2.916, 1.34, 0.829);
    let swapNorm = new THREE.Vector3(0.866, 0, 0.5).normalize();
    let outletSpots: Array<{ pos: THREE.Vector3; level: 'ground' | 'second' }> = [
      { pos: new THREE.Vector3(-1.4, 0.72, -1.86), level: 'ground' },
      { pos: new THREE.Vector3(1.2, 0.72, -1.86), level: 'ground' },
      { pos: new THREE.Vector3(-1.4, 3.42, -1.86), level: 'second' },
      { pos: new THREE.Vector3(1.2, 3.42, -1.86), level: 'second' },
    ];

    const windHubGltf = metrics.home_3level?.wind_hub_mm
      ? new THREE.Vector3(...scadMmToGltfMeters(metrics.home_3level.wind_hub_mm))
      : null;

    const declaredWindAxis = metrics.home_3level?.wind_rotor_axis_gltf;
    const declaredSwapDirGltf = metrics.home_3level?.swap_block_slide_dir
      ? new THREE.Vector3(
          metrics.home_3level.swap_block_slide_dir[0],
          metrics.home_3level.swap_block_slide_dir[2],
          -metrics.home_3level.swap_block_slide_dir[1],
        ).normalize()
      : null;

    root.traverse((obj) => {
      const canonical = resolveHomeNodeName(obj);
      if (!canonical || seen.has(obj)) return;
      const parentCanonical = obj.parent ? resolveHomeNodeName(obj.parent) : null;
      if (parentCanonical === canonical) return;
      seen.add(obj);

      box.setFromObject(obj);
      if (!box.isEmpty()) {
        box.getCenter(center);
        box.getSize(size);
      } else {
        center.copy(obj.position);
        size.set(0.5, 0.5, 0.5);
      }

      let spinAxis: 'x' | 'y' | 'z' | undefined;
      if (canonical === 'home_wind_rotor') {
        const localOffset = center.clone().sub(obj.position);
        if (localOffset.length() > 0.15) {
          const pivot = windHubGltf ? windHubGltf.clone() : center.clone();
          const delta = pivot.clone().sub(obj.position);
          obj.position.copy(pivot);
          obj.traverse((child) => {
            if ((child as THREE.Mesh).isMesh) {
              const mesh = child as THREE.Mesh;
              mesh.geometry = mesh.geometry.clone();
              mesh.geometry.translate(-delta.x, -delta.y, -delta.z);
            }
          });
          center.copy(pivot);
        }
        if (declaredWindAxis) {
          const [ax, ay, az] = declaredWindAxis;
          if (Math.abs(ax) >= Math.abs(ay) && Math.abs(ax) >= Math.abs(az)) spinAxis = 'x';
          else if (Math.abs(ay) >= Math.abs(ax) && Math.abs(ay) >= Math.abs(az)) spinAxis = 'y';
          else spinAxis = 'z';
        } else if (size.x <= size.y && size.x <= size.z) spinAxis = 'x';
        else if (size.y <= size.x && size.y <= size.z) spinAxis = 'y';
        else spinAxis = 'z';
      }

      let sDir: THREE.Vector3 | undefined;
      if (canonical === 'home_swap_block') {
        swapOrig = center.clone();
        if (declaredSwapDirGltf && declaredSwapDirGltf.lengthSq() > 0.01) {
          sDir = declaredSwapDirGltf.clone();
        } else {
          const radial = new THREE.Vector3(center.x, 0, center.z);
          sDir = radial.lengthSq() > 0.01 ? radial.normalize() : new THREE.Vector3(1, 0, 0);
        }
        swapNorm = sDir.clone();
      }

      if (canonical === 'home_carbon_blocks') carbonPos = center.clone();
      if (canonical === 'home_pellet_burner') pelletPos = center.clone();
      if (canonical === 'home_water_heater') waterPos = center.clone();
      if (canonical === 'home_thermal_dampers') damperPos = center.clone();
      if (canonical === 'home_hvac_hot_air') hotPos = center.clone();
      if (canonical === 'home_hvac_cooling') coolPos = center.clone();
      if (canonical === 'home_solar_array') solarPos = center.clone();
      if (canonical === 'home_wind_rotor') windPos = center.clone();
      if (canonical === 'home_outlet_blocks' && !box.isEmpty()) {
        // Derive subtle live status dot anchors from the real home_outlet_blocks bounding box
        const ox1 = THREE.MathUtils.lerp(box.min.x, box.max.x, 0.2);
        const ox2 = THREE.MathUtils.lerp(box.min.x, box.max.x, 0.8);
        const oz = box.max.z + 0.06;
        const yGround = Math.max(0.35, Math.min(1.6, box.min.y + 0.35));
        const ySecond = Math.max(3.0, box.max.y - 0.35);
        outletSpots = [
          { pos: new THREE.Vector3(ox1, yGround, oz), level: 'ground' },
          { pos: new THREE.Vector3(ox2, yGround, oz), level: 'ground' },
          { pos: new THREE.Vector3(ox1, ySecond, oz), level: 'second' },
          { pos: new THREE.Vector3(ox2, ySecond, oz), level: 'second' },
        ];
      }

      const mats: HomeNodeRecord['materials'] = [];
      obj.traverse((child) => {
        if ((child as THREE.Mesh).isMesh) {
          const mesh = child as THREE.Mesh;
          const rawMats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
          const clonedMats = rawMats.map((m) => {
            const cloned = m.clone() as THREE.MeshStandardMaterial;
            if (cloned.isMeshStandardMaterial) {
              mats.push({
                mat: cloned,
                baseEmissive: cloned.emissive ? cloned.emissive.clone() : new THREE.Color('#000000'),
                baseEmissiveIntensity: cloned.emissiveIntensity ?? 0,
                baseOpacity: cloned.opacity ?? 1,
                baseTransparent: cloned.transparent ?? false,
                baseDepthWrite: cloned.depthWrite ?? true,
              });
            }
            return cloned;
          });
          mesh.material = Array.isArray(mesh.material) ? clonedMats : clonedMats[0];
          mesh.castShadow = true;
          mesh.receiveShadow = true;
        }
      });

      records.push({
        canonical,
        object: obj,
        basePos: obj.position.clone(),
        baseRot: obj.rotation.clone(),
        worldCenter: center.clone(),
        spinAxis,
        swapDir: sDir,
        materials: mats,
      });
    });

    return {
      homeRoot: root,
      nodeRecords: records,
      carbonCenter: carbonPos,
      pelletCenter: pelletPos,
      waterHeaterCenter: waterPos,
      damperCenter: damperPos,
      hotCenter: hotPos,
      coolCenter: coolPos,
      solarCenter: solarPos,
      windCenter: windPos,
      outletIndicatorSpots: outletSpots,
      swapOrigin: swapOrig,
      swapDir: swapNorm,
    };
  }, [
    homeGlb,
    metrics.home_3level?.wind_hub_mm,
    metrics.home_3level?.wind_rotor_axis_gltf,
    metrics.home_3level?.swap_block_slide_dir,
  ]);

  const carbonLightRef = useRef<THREE.PointLight>(null);
  const pelletLightRef = useRef<THREE.PointLight>(null);
  const dhwLightRef = useRef<THREE.PointLight>(null);
  const damperBeaconRef = useRef<THREE.Mesh>(null);
  const swapGuideRef = useRef<THREE.Mesh>(null);
  const outletDotsGroupRef = useRef<THREE.Group>(null);
  const tempBox = useMemo(() => new THREE.Box3(), []);
  const tempCenter = useMemo(() => new THREE.Vector3(), []);
  const rotorAngleRef = useRef(0);
  // Track smooth modular room-by-room drop-in animation offsets (Basement -> Ground Floor -> Second Floor)
  const roomDropOffsetsRef = useRef({ basement: 0, ground: 0, second: 0 });
  const prevVisibleRef = useRef({
    basement: sceneState.home_level_basement,
    ground: sceneState.home_level_ground,
    second: sceneState.home_level_second,
  });

  useFrame(({ clock }, delta) => {
    const dt = Math.min(0.05, delta);
    const t = clock.getElapsedTime();
    const pulse = 0.55 + 0.45 * Math.sin(t * 4.2);
    const flicker = 0.85 + 0.15 * Math.sin(t * 17.5) * Math.cos(t * 9.3);

    const activeHighlightSet = new Set(sceneState.highlight_nodes);
    if (hoveredNode) activeHighlightSet.add(hoveredNode);

    const swapAmt = THREE.MathUtils.clamp(
      Math.max(sceneState.home_swap_offset, sceneState.hotswap_lift),
      0,
      1,
    );
    const peelYFirst = sceneState.home_peel * 0.9;
    const peelYSecond = sceneState.home_peel * 1.8;

    const pelletFiring =
      sceneState.pellet_burner_active || (sceneState.dhw_demand_active && sceneState.carbon_temp_c < 300);
    const floorHeatOpen = sceneState.season_mode !== 'summer_cool';

    if (sceneState.wind_turbine_kw > 0.05) {
      rotorAngleRef.current += dt * (0.65 + sceneState.wind_turbine_kw * 1.55);
    }

    const thermalGlow = carbonTempToGlow(sceneState.carbon_temp_c);

    if (carbonLightRef.current) {
      carbonLightRef.current.color.copy(thermalGlow.color);
      carbonLightRef.current.intensity = thermalGlow.intensity * (1.8 + 0.25 * Math.sin(t * 2.6));
    }
    if (pelletLightRef.current) {
      pelletLightRef.current.intensity = pelletFiring ? 1.65 * flicker : 0;
    }
    if (dhwLightRef.current) {
      dhwLightRef.current.intensity = sceneState.dhw_demand_active ? 1.15 + 0.35 * pulse : 0;
    }

    // Bulkhead Winter Floor Damper status ring: cyan-blue SEALED in Summer, warm amber OPEN in Winter!
    if (damperBeaconRef.current) {
      const mat = damperBeaconRef.current.material as THREE.MeshBasicMaterial;
      mat.color.set(floorHeatOpen ? '#F59E0B' : '#38BDF8');
      mat.opacity = floorHeatOpen ? 0.55 + 0.35 * pulse : 0.72;
      const sc = floorHeatOpen ? 0.95 + 0.16 * pulse : 0.9;
      damperBeaconRef.current.scale.set(sc, sc, sc);
    }

    if (swapGuideRef.current) {
      swapGuideRef.current.visible = sceneState.home_level_ground && swapAmt > 0.04;
      swapGuideRef.current.position.set(
        swapOrigin.x + swapDir.x * (swapAmt * 0.48),
        swapOrigin.y + peelYFirst,
        swapOrigin.z + swapDir.z * (swapAmt * 0.48),
      );
      swapGuideRef.current.rotation.y = -Math.atan2(swapDir.z, swapDir.x);
      swapGuideRef.current.scale.set(Math.max(0.05, swapAmt * 1.0), 1, 1);
    }

    if (outletDotsGroupRef.current) {
      outletDotsGroupRef.current.children.forEach((child, idx) => {
        const spot = outletIndicatorSpots[idx];
        if (!spot) return;
        const isSecond = spot.level === 'second';
        child.visible = isSecond ? sceneState.home_level_second : sceneState.home_level_ground;
        child.position.set(
          spot.pos.x,
          spot.pos.y + (isSecond ? peelYSecond : peelYFirst),
          spot.pos.z,
        );
      });
    }

    // Trigger smooth vertical drop-in animation when each modular room appears in the Build Stepper
    if (sceneState.home_level_basement && !prevVisibleRef.current.basement) {
      roomDropOffsetsRef.current.basement = 2.6;
    }
    if (sceneState.home_level_ground && !prevVisibleRef.current.ground) {
      roomDropOffsetsRef.current.ground = 3.2;
    }
    if (sceneState.home_level_second && !prevVisibleRef.current.second) {
      roomDropOffsetsRef.current.second = 3.6;
    }
    prevVisibleRef.current.basement = sceneState.home_level_basement;
    prevVisibleRef.current.ground = sceneState.home_level_ground;
    prevVisibleRef.current.second = sceneState.home_level_second;

    const dropDamp = 1 - Math.exp(-5.2 * dt);
    roomDropOffsetsRef.current.basement = THREE.MathUtils.lerp(roomDropOffsetsRef.current.basement, 0, dropDamp);
    roomDropOffsetsRef.current.ground = THREE.MathUtils.lerp(roomDropOffsetsRef.current.ground, 0, dropDamp);
    roomDropOffsetsRef.current.second = THREE.MathUtils.lerp(roomDropOffsetsRef.current.second, 0, dropDamp);

    for (const rec of nodeRecords) {
      const c = rec.canonical;

      let visible = true;
      let targetOffsetY = 0;
      let targetOffsetX = 0;
      let targetOffsetZ = 0;

      if (
        c === 'home_level_upper' ||
        c === 'home_solar_array' ||
        c === 'home_wind_mast' ||
        c === 'home_wind_rotor'
      ) {
        visible = sceneState.home_level_second;
        targetOffsetY = peelYSecond + roomDropOffsetsRef.current.second;
      } else if (c === 'home_level_ground') {
        visible = sceneState.home_level_ground;
        targetOffsetY = peelYFirst + roomDropOffsetsRef.current.ground;
      } else if (c === 'home_outlet_blocks') {
        visible = sceneState.home_level_ground || sceneState.home_level_second;
        targetOffsetY = peelYFirst + roomDropOffsetsRef.current.ground;
      } else if (c === 'home_swap_block') {
        visible = sceneState.home_level_ground;
        targetOffsetY = peelYFirst + roomDropOffsetsRef.current.ground;
        if (rec.swapDir) {
          targetOffsetX = rec.swapDir.x * swapAmt * 0.95;
          targetOffsetZ = rec.swapDir.z * swapAmt * 0.95;
        }
      } else if (
        c === 'home_level_underground' ||
        c === 'home_earth_cutaway' ||
        c === 'home_thermal_room_partition'
      ) {
        visible = sceneState.home_level_basement;
        targetOffsetY = roomDropOffsetsRef.current.basement;
      }

      rec.object.visible = visible;

      rec.object.position.x = THREE.MathUtils.lerp(rec.object.position.x, rec.basePos.x + targetOffsetX, 0.14);
      rec.object.position.y = THREE.MathUtils.lerp(rec.object.position.y, rec.basePos.y + targetOffsetY, 0.14);
      rec.object.position.z = THREE.MathUtils.lerp(rec.object.position.z, rec.basePos.z + targetOffsetZ, 0.14);

      if (c === 'home_wind_rotor' && visible) {
        const ax = rec.spinAxis ?? 'z';
        rec.object.rotation.set(
          ax === 'x' ? rec.baseRot.x + rotorAngleRef.current : rec.baseRot.x,
          ax === 'y' ? rec.baseRot.y + rotorAngleRef.current : rec.baseRot.y,
          ax === 'z' ? rec.baseRot.z + rotorAngleRef.current : rec.baseRot.z,
        );
      }

      const isHovered = hoveredNode === c;
      const isHighlighted = activeHighlightSet.has(c);

      for (const entry of rec.materials) {
        // Thermal Room Partition X-Ray toggle: solid R-42 wall vs 35% translucent X-ray
        if (c === 'home_thermal_room_partition') {
          const wantXray = sceneState.thermal_room_xray;
          const targetOpacity = wantXray ? 0.35 : entry.baseOpacity;
          const needsUpdate = entry.mat.transparent !== (wantXray || entry.baseTransparent);
          entry.mat.transparent = wantXray || entry.baseTransparent;
          entry.mat.depthWrite = wantXray ? false : entry.baseDepthWrite;
          entry.mat.opacity = THREE.MathUtils.lerp(entry.mat.opacity, targetOpacity, 0.18);
          if (needsUpdate) entry.mat.needsUpdate = true;

          if (isHovered || isHighlighted) {
            entry.mat.emissive.set('#F59E0B');
            entry.mat.emissiveIntensity = isHovered ? 0.45 : 0.18 + 0.14 * pulse;
          } else if (wantXray) {
            entry.mat.emissive.set('#38BDF8');
            entry.mat.emissiveIntensity = 0.16;
          } else {
            entry.mat.emissive.copy(entry.baseEmissive);
            entry.mat.emissiveIntensity = entry.baseEmissiveIntensity;
          }
          continue;
        }

        if (c === 'home_carbon_blocks') {
          entry.mat.emissive.copy(thermalGlow.color);
          entry.mat.emissiveIntensity =
            thermalGlow.intensity * (0.9 + 0.15 * pulse) + (isHovered ? 0.5 : 0);
        } else if (c === 'home_pellet_burner') {
          if (pelletFiring) {
            entry.mat.emissive.set('#FF4D1A');
            entry.mat.emissiveIntensity = 0.45 + 0.35 * flicker + (isHovered ? 0.35 : 0);
          } else if (isHovered || isHighlighted) {
            entry.mat.emissive.set('#EF4444');
            entry.mat.emissiveIntensity = 0.28;
          } else {
            entry.mat.emissive.copy(entry.baseEmissive);
            entry.mat.emissiveIntensity = 0.02;
          }
        } else if (c === 'home_water_heater') {
          if (sceneState.dhw_demand_active) {
            entry.mat.emissive.set('#FB7185');
            entry.mat.emissiveIntensity = (isHovered ? 0.6 : 0.24 + 0.2 * pulse);
          } else if (isHovered || isHighlighted) {
            entry.mat.emissive.set('#FB7185');
            entry.mat.emissiveIntensity = 0.32;
          } else {
            entry.mat.emissive.copy(entry.baseEmissive);
            entry.mat.emissiveIntensity = entry.baseEmissiveIntensity;
          }
        } else if (c === 'home_thermal_dampers') {
          entry.mat.emissive.set(floorHeatOpen ? '#F59E0B' : '#38BDF8');
          entry.mat.emissiveIntensity = isHovered ? 0.65 : isHighlighted ? 0.36 : 0.18 + 0.12 * pulse;
        } else if (c === 'home_outlet_blocks') {
          entry.mat.emissive.set('#10B981');
          entry.mat.emissiveIntensity = isHovered ? 0.72 : isHighlighted ? 0.42 + 0.2 * pulse : 0.2 + 0.1 * pulse;
        } else if (c === 'home_swap_block' && swapAmt > 0.08) {
          entry.mat.emissive.set('#F59E0B');
          entry.mat.emissiveIntensity = 0.38 + 0.32 * pulse;
        } else if (c === 'home_hvac_hot_air') {
          if (floorHeatOpen) {
            entry.mat.emissive.set('#F59E0B');
            entry.mat.emissiveIntensity = isHovered ? 0.65 : 0.22 + 0.16 * pulse;
          } else {
            // Sealed cold in summer_cool!
            entry.mat.emissive.copy(entry.baseEmissive);
            entry.mat.emissiveIntensity = 0.01;
          }
        } else if (
          c === 'home_hvac_cooling' &&
          (sceneState.season_mode !== 'winter_heat' || sceneState.diverter_mode === 'cool_floor_blocks')
        ) {
          entry.mat.emissive.set('#38BDF8');
          entry.mat.emissiveIntensity = isHovered ? 0.65 : 0.26 + 0.2 * pulse;
        } else if (isHovered || isHighlighted) {
          entry.mat.emissive.set(HOME_NODE_EMISSIVE[c] ?? '#56B4E9');
          entry.mat.emissiveIntensity = isHovered ? 0.55 : 0.22 + 0.18 * pulse;
        } else {
          entry.mat.emissive.copy(entry.baseEmissive);
          entry.mat.emissiveIntensity = entry.baseEmissiveIntensity;
        }
      }

      if (visible) {
        tempBox.setFromObject(rec.object);
        if (!tempBox.isEmpty()) {
          tempBox.getCenter(tempCenter);
          anchorMapRef.current[c] = tempCenter.clone();
        }
      }
    }
  });

  const handlePointerOver = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    const canonical = resolveHomeNodeName(e.object);
    if (canonical && LAYER_INSPECT_CATALOG[canonical]) {
      onHoverNode(LAYER_INSPECT_CATALOG[canonical]);
      document.body.style.cursor = 'pointer';
    }
  };

  const handlePointerOut = () => {
    onHoverNode(null);
    document.body.style.cursor = 'auto';
  };

  return (
    <group onPointerOver={handlePointerOver} onPointerOut={handlePointerOut}>
      <primitive object={homeRoot} />

      {/* Dynamic Basement Superheated Carbon Thermal Core Glow Light */}
      <pointLight
        ref={carbonLightRef}
        position={[carbonCenter.x, carbonCenter.y + 0.25, carbonCenter.z + 0.45]}
        color="#FF7A18"
        intensity={2.4}
        distance={7.5}
      />

      {/* Dynamic Basement Pellet Burner Firebox Light */}
      <pointLight
        ref={pelletLightRef}
        position={[pelletCenter.x, pelletCenter.y, pelletCenter.z + 0.35]}
        color="#FF4500"
        intensity={1.5}
        distance={4.5}
      />

      {/* Active On-Demand 80-Gal Water Heater Glow Light (Strictly inside Thermal Room) */}
      <pointLight
        ref={dhwLightRef}
        position={[waterHeaterCenter.x, waterHeaterCenter.y + 0.2, waterHeaterCenter.z + 0.4]}
        color="#FB7185"
        intensity={0}
        distance={3.8}
      />

      {/* Winter Floor Damper Bulkhead Status Ring (Cyan SEALED in Summer / Amber OPEN in Winter) */}
      <mesh
        ref={damperBeaconRef}
        position={[damperCenter.x, Math.min(-0.14, damperCenter.y), damperCenter.z + 0.26]}
      >
        <ringGeometry args={[0.16, 0.22, 24]} />
        <meshBasicMaterial color="#38BDF8" transparent opacity={0.75} side={THREE.DoubleSide} />
      </mesh>

      {/* Subtle Emerald/Amber Household Outlet Live Status Indicators on Ground Floor & Second Floor */}
      <group ref={outletDotsGroupRef}>
        {outletIndicatorSpots.map((_, idx) => (
          <group key={idx}>
            <mesh position={[-0.045, 0, 0]}>
              <sphereGeometry args={[0.045, 12, 12]} />
              <meshBasicMaterial color="#10B981" />
            </mesh>
            <mesh position={[0.045, 0, 0]}>
              <sphereGeometry args={[0.04, 12, 12]} />
              <meshBasicMaterial color="#F59E0B" />
            </mesh>
          </group>
        ))}
      </group>

      {/* Amber Wall Swap-Out Slide Guide Rail */}
      <mesh ref={swapGuideRef} visible={false}>
        <boxGeometry args={[0.96, 0.04, 0.04]} />
        <meshBasicMaterial color="#F59E0B" transparent opacity={0.85} />
      </mesh>

      {/* Strict Winter-Only Floor Heat + Isolated Thermal Room On-Demand DHW + Cooling + Renewables */}
      <HomeHvacAirflowParticles
        sceneState={sceneState}
        carbonCenter={carbonCenter}
        pelletCenter={pelletCenter}
        waterHeaterCenter={waterHeaterCenter}
        damperCenter={damperCenter}
        hotCenter={hotCenter}
        coolCenter={coolCenter}
        solarCenter={solarCenter}
        windCenter={windCenter}
      />
    </group>
  );
}

/**
 * Factory-Printed Shipping Pallet Assembly (1200x1000 mm pickup/semi freight stack).
 */
export function ShippingPalletAssembly({
  sceneState,
  palletGlb,
  hoveredNode,
  onHoverNode,
  anchorMapRef,
}: {
  sceneState: SceneState;
  palletGlb: THREE.Group | null;
  hoveredNode: string | null;
  onHoverNode: (info: LayerInspectInfo | null) => void;
  anchorMapRef: React.MutableRefObject<Record<string, THREE.Vector3>>;
}) {
  const { palletRoot, materials } = useMemo(() => {
    const root = palletGlb ? palletGlb.clone(true) : buildProceduralShippingPallet();
    const mats: Array<{
      mat: THREE.MeshStandardMaterial;
      baseEmissive: THREE.Color;
      baseEmissiveIntensity: number;
    }> = [];

    root.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        const raw = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
        const cloned = raw.map((m) => {
          const c = m.clone() as THREE.MeshStandardMaterial;
          if (c.isMeshStandardMaterial) {
            mats.push({
              mat: c,
              baseEmissive: c.emissive ? c.emissive.clone() : new THREE.Color('#000000'),
              baseEmissiveIntensity: c.emissiveIntensity ?? 0,
            });
          }
          return c;
        });
        mesh.material = Array.isArray(mesh.material) ? cloned : cloned[0];
        mesh.castShadow = true;
        mesh.receiveShadow = true;
      }
    });

    return { palletRoot: root, materials: mats };
  }, [palletGlb]);

  const groupRef = useRef<THREE.Group>(null);
  const tempBox = useMemo(() => new THREE.Box3(), []);
  const tempCenter = useMemo(() => new THREE.Vector3(), []);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    const pulse = 0.55 + 0.45 * Math.sin(t * 3.5);
    const highlighted =
      hoveredNode === 'shipping_pallet_stack' ||
      sceneState.highlight_nodes.includes('shipping_pallet_stack');

    for (const entry of materials) {
      if (highlighted) {
        entry.mat.emissive.set('#E69F00');
        entry.mat.emissiveIntensity = hoveredNode === 'shipping_pallet_stack' ? 0.35 : 0.08 + 0.1 * pulse;
      } else {
        entry.mat.emissive.copy(entry.baseEmissive);
        entry.mat.emissiveIntensity = entry.baseEmissiveIntensity;
      }
    }

    if (groupRef.current) {
      tempBox.setFromObject(groupRef.current);
      if (!tempBox.isEmpty()) {
        tempBox.getCenter(tempCenter);
        anchorMapRef.current.shipping_pallet_stack = tempCenter.clone();
      } else {
        anchorMapRef.current.shipping_pallet_stack = new THREE.Vector3(0, 0.45, 0);
      }
    }
  });

  return (
    <group
      ref={groupRef}
      onPointerOver={(e) => {
        e.stopPropagation();
        onHoverNode(LAYER_INSPECT_CATALOG.shipping_pallet_stack);
        document.body.style.cursor = 'pointer';
      }}
      onPointerOut={() => {
        onHoverNode(null);
        document.body.style.cursor = 'auto';
      }}
    >
      <primitive object={palletRoot} />
    </group>
  );
}
