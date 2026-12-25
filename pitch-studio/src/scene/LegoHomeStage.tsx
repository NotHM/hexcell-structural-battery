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
  }>;
}

/**
 * Rich architectural procedural fallback for the 3-Level Stacked LEGO Home (Y = -2.7..+7.5 m, ~6 m wide)
 * used gracefully while asset-v2 is baking the Blender PBR GLB.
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

    // Cutaway 4-wall horseshoe of stacked concrete+CF hex blocks (leaving front open for clear cutaway view)
    const wallMat = new THREE.MeshStandardMaterial({ color, roughness: 0.84, metalness: 0.06 });
    const R = outerFlatM / Math.sqrt(3);
    const sideLen = R;
    // Build 4 of the 6 hex walls (back & sides) so interior cutaway is immediately visible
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

    // Subtle horizontal LEGO block course lines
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

  // 2. Three stacked structural LEGO levels: Basement, First Floor, Second Floor
  makeHexFloorShell('home_level_underground', -2.7, 2.7, 5.8, 0.34, '#6B7280');
  makeHexFloorShell('home_level_ground', 0.0, 2.7, 5.6, 0.3, '#94989B');
  makeHexFloorShell('home_level_upper', 2.7, 2.7, 5.6, 0.28, '#A5ABB2');

  // 3. Single swap-out wall block on First Floor front-right corner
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

  // 4. Basement Superheated Carbon Thermal Vault (cutaway)
  const vault = new THREE.Group();
  vault.name = 'home_carbon_vault';
  const vaultMat = new THREE.MeshStandardMaterial({ color: '#334155', roughness: 0.65, metalness: 0.48 });
  const vBack = new THREE.Mesh(new THREE.BoxGeometry(1.85, 1.65, 0.16), vaultMat);
  vBack.position.set(-0.55, -1.62, -1.15);
  const vSide = new THREE.Mesh(new THREE.BoxGeometry(0.16, 1.65, 1.45), vaultMat);
  vSide.position.set(-1.42, -1.62, -0.48);
  const vTop = new THREE.Mesh(new THREE.BoxGeometry(1.85, 0.16, 1.45), vaultMat);
  vTop.position.set(-0.55, -0.78, -0.48);
  vault.add(vBack, vSide, vTop);
  root.add(vault);

  // 5. Superheated Carbon/Graphite Thermal Blocks inside the Vault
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
      const blk = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.24, 0.92), carbonMat);
      blk.position.set(-1.02 + col * 0.48, -2.25 + row * 0.29, -0.45);
      carbon.add(blk);
    }
  }
  root.add(carbon);

  // 6. High-Efficiency Biomass Pellet Burner + Hopper + Flue in Basement
  const pellet = new THREE.Group();
  pellet.name = 'home_pellet_burner';
  const pelletBody = new THREE.Mesh(
    new THREE.BoxGeometry(0.75, 1.15, 0.72),
    new THREE.MeshStandardMaterial({
      color: '#1E293B',
      roughness: 0.5,
      metalness: 0.65,
      emissive: '#FF4500',
      emissiveIntensity: 0.35,
    }),
  );
  pelletBody.position.set(1.25, -1.88, -0.35);
  const hopper = new THREE.Mesh(
    new THREE.CylinderGeometry(0.32, 0.2, 0.85, 12),
    new THREE.MeshStandardMaterial({ color: '#92400E', roughness: 0.6, metalness: 0.35 }),
  );
  hopper.position.set(1.82, -1.65, -0.35);
  const flue = new THREE.Mesh(
    new THREE.CylinderGeometry(0.08, 0.08, 7.6, 16),
    new THREE.MeshStandardMaterial({ color: '#94A3B8', roughness: 0.3, metalness: 0.85 }),
  );
  flue.position.set(1.25, 2.1, -0.82);
  pellet.add(pelletBody, hopper, flue);
  root.add(pellet);

  // 7. Hot-Air Supply Plenum & Vertical Risers
  const hotAir = new THREE.Group();
  hotAir.name = 'home_hvac_hot_air';
  const hotMat = new THREE.MeshStandardMaterial({ color: '#D97706', roughness: 0.38, metalness: 0.62 });
  const riser = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.14, 6.2, 16), hotMat);
  riser.position.set(-0.25, 1.35, -0.45);
  const floorBranch1 = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.14, 0.22), hotMat);
  floorBranch1.position.set(0.3, 0.12, -0.2);
  const floorBranch2 = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.14, 0.22), hotMat);
  floorBranch2.position.set(0.3, 2.82, -0.2);
  hotAir.add(riser, floorBranch1, floorBranch2);
  root.add(hotAir);

  // 8. Underground Earth-Coupled Cooling Loop & Cold Ducts
  const cool = new THREE.Group();
  cool.name = 'home_hvac_cooling';
  const coolMat = new THREE.MeshStandardMaterial({ color: '#0284C7', roughness: 0.36, metalness: 0.55 });
  const earthTube1 = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 3.6, 16), coolMat);
  earthTube1.rotation.z = Math.PI / 2;
  earthTube1.position.set(-2.9, -2.15, 0.45);
  const coolRiser = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 6.1, 16), coolMat);
  coolRiser.position.set(-1.65, 0.95, 0.45);
  const coolFloorLoop = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.12, 0.18), coolMat);
  coolFloorLoop.position.set(-0.1, 0.08, 0.45);
  cool.add(earthTube1, coolRiser, coolFloorLoop);
  root.add(cool);

  // 9. Rooftop Solar PV Array (on Second Floor roof at Y = 5.45 m)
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

  // 10. Rooftop Wind Turbine Mast + Nacelle
  const mast = new THREE.Group();
  mast.name = 'home_wind_mast';
  const towerMat = new THREE.MeshStandardMaterial({ color: '#E2E8F0', roughness: 0.32, metalness: 0.72 });
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.12, 1.75, 16), towerMat);
  pole.position.set(1.45, 6.25, 0.45);
  const nacelle = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.24, 0.58), towerMat);
  nacelle.position.set(1.45, 7.12, 0.45);
  mast.add(pole, nacelle);
  root.add(mast);

  // 11. 3-Blade Wind Rotor centered around local origin and placed at nacelle nose!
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

  // Steel freight banding straps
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
 * Dual HVAC + Underfloor & Block-Cooling Airflow + Renewable DC Power Particles
 * inside the 3-Level Stacked LEGO Home.
 */
function HomeHvacAirflowParticles({
  sceneState,
  carbonCenter,
  hotCenter,
  coolCenter,
  solarCenter,
  windCenter,
}: {
  sceneState: SceneState;
  carbonCenter: THREE.Vector3;
  hotCenter: THREE.Vector3;
  coolCenter: THREE.Vector3;
  solarCenter: THREE.Vector3;
  windCenter: THREE.Vector3;
}) {
  const hotRef = useRef<THREE.Points>(null);
  const coolRef = useRef<THREE.Points>(null);
  const powerRef = useRef<THREE.Points>(null);

  const hotCount = 220;
  const coolCount = 220;
  const powerCount = 72;

  const { hotPositions, hotSeeds, coolPositions, coolSeeds, powerPositions, powerSeeds } = useMemo(() => {
    const hp = new Float32Array(hotCount * 3);
    const hs = new Float32Array(hotCount * 3);
    const cp = new Float32Array(coolCount * 3);
    const cs = new Float32Array(coolCount * 3);
    const pp = new Float32Array(powerCount * 3);
    const ps = new Float32Array(powerCount * 3);

    for (let i = 0; i < hotCount; i++) {
      hs[i * 3] = (i % 37) / 37; // phase
      hs[i * 3 + 1] = ((i * 137.5) % 360) * (Math.PI / 180); // azimuth
      hs[i * 3 + 2] = i % 3; // lane: 0=vertical riser, 1=First Floor underfloor, 2=Second Floor underfloor
    }
    for (let i = 0; i < coolCount; i++) {
      cs[i * 3] = (i % 41) / 41;
      cs[i * 3 + 1] = ((i * 97.3) % 360) * (Math.PI / 180);
      cs[i * 3 + 2] = i % 3; // lane: 0=earth tube intake, 1=underfloor cooling, 2=battery block wall cooling
    }
    for (let i = 0; i < powerCount; i++) {
      ps[i * 3] = (i % 24) / 24;
      ps[i * 3 + 1] = i % 2; // 0=solar conduit, 1=wind conduit
      ps[i * 3 + 2] = ((i * 19) % 10) / 10;
    }
    return {
      hotPositions: hp,
      hotSeeds: hs,
      coolPositions: cp,
      coolSeeds: cs,
      powerPositions: pp,
      powerSeeds: ps,
    };
  }, []);

  const showHot =
    sceneState.season_mode === 'winter_heat' ||
    sceneState.season_mode === 'dual_flow' ||
    sceneState.diverter_mode === 'heat_floor' ||
    sceneState.highlight_nodes.includes('home_hvac_hot_air');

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

    // 1. Warm Amber/Red Hot-Air Heating Particles
    if (hotRef.current && showHot) {
      const attr = hotRef.current.geometry.getAttribute('position') as THREE.BufferAttribute;
      const arr = attr.array as Float32Array;
      const tempFactor = THREE.MathUtils.clamp((sceneState.carbon_temp_c - 250) / 950, 0.3, 1.4);
      const speed = (0.28 + 0.22 * tempFactor + (sceneState.pellet_burner_active ? 0.1 : 0));
      const floorHeatingBoost = sceneState.diverter_mode === 'heat_floor';
      const rx = hotCenter.x;
      const rz = hotCenter.z;

      for (let i = 0; i < hotCount; i++) {
        const phase = (hotSeeds[i * 3] + t * speed) % 1;
        const ang = hotSeeds[i * 3 + 1];
        const lane = hotSeeds[i * 3 + 2];

        if (lane === 0 || !floorHeatingBoost) {
          // Rising thermal plume from Basement carbon core up through hot-air riser
          const y = THREE.MathUtils.lerp(-1.9, sceneState.home_level_second ? 4.8 + peelYSecond : 2.1 + peelYFirst, phase);
          const swirlR = 0.16 + 0.18 * Math.sin(phase * Math.PI);
          arr[i * 3] = rx + Math.cos(ang + t * 2.2) * swirlR;
          arr[i * 3 + 1] = y;
          arr[i * 3 + 2] = rz + Math.sin(ang + t * 2.2) * swirlR;
        } else if (lane === 1 && sceneState.home_level_first) {
          // Underfloor radiant hot-air sweep beneath First Floor slab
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
          // Basement heat exchanger loop when upper floors hidden
          const rad = 0.2 + phase * 1.4;
          arr[i * 3] = carbonCenter.x + Math.cos(ang) * rad;
          arr[i * 3 + 1] = -1.6 + phase * 1.3;
          arr[i * 3 + 2] = carbonCenter.z + Math.sin(ang) * rad;
        }
      }
      attr.needsUpdate = true;
    }

    // 2. Cool Cyan Earth-Coupled Cooling & Block-Cooling Particles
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
          // Underground 14.5 °C subsoil earth-tube intake into Basement bypass plenum
          arr[i * 3] = THREE.MathUtils.lerp(-4.2, coolCenter.x, phase);
          arr[i * 3 + 1] = -2.15 + Math.sin(phase * Math.PI * 2) * 0.08;
          arr[i * 3 + 2] = coolCenter.z + Math.cos(ang) * 0.16;
        } else if (lane === 1) {
          // Underfloor cooling channels sweeping beneath First Floor / Second Floor
          const rad = 0.2 + phase * 2.35;
          const onSecond = i % 2 === 1 && sceneState.home_level_second;
          arr[i * 3] = Math.cos(ang) * rad;
          arr[i * 3 + 1] = onSecond ? 2.78 + peelYSecond : 0.08 + peelYFirst;
          arr[i * 3 + 2] = Math.sin(ang) * rad;
        } else if (blockCooling) {
          // Active structural battery block perimeter wall cooling!
          const wallR = 2.55;
          const wallY = THREE.MathUtils.lerp(-0.2, sceneState.home_level_second ? 4.9 + peelYSecond : 2.4 + peelYFirst, phase);
          arr[i * 3] = Math.cos(ang) * wallR;
          arr[i * 3 + 1] = wallY;
          arr[i * 3 + 2] = Math.sin(ang) * wallR;
        } else {
          // Cool riser into Basement & living floor
          arr[i * 3] = coolCenter.x + Math.cos(ang) * 0.16;
          arr[i * 3 + 1] = THREE.MathUtils.lerp(-2.1, 2.5 + peelYFirst, phase);
          arr[i * 3 + 2] = coolCenter.z + Math.sin(ang) * 0.16;
        }
      }
      attr.needsUpdate = true;
    }

    // 3. Rooftop Solar + Wind Power Conduit Pulses descending into Basement Carbon Core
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
      {showHot && (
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
      s[i * 3 + 2] = i % 2; // 0=underfloor channel, 1=through-block perimeter cooling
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
        // Straight direct bypass line along Z beneath tile base
        arr[i * 3] = (Math.cos(laneAngle) * 0.025);
        arr[i * 3 + 1] = 0.005;
        arr[i * 3 + 2] = -0.17 + phase * 0.34;
      } else if (kind === 0 || diverterMode === 'heat_floor') {
        // Underfloor heating/cooling radial sweep beneath tile base
        const r = 0.02 + phase * 0.155;
        arr[i * 3] = Math.cos(laneAngle + phase * 0.4) * r;
        arr[i * 3 + 1] = 0.007 + Math.sin(phase * Math.PI) * 0.006;
        arr[i * 3 + 2] = Math.sin(laneAngle + phase * 0.4) * r;
      } else {
        // Cool Floor & Blocks: cool air rises up through block perimeter cooling ducts!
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
 * Interactive 3-Level Stacked LEGO Home + Underground Superheated Carbon Thermal Vault
 * + Pellet Furnace + Earth-Coupled Cooling Loop + Spinning Wind Rotor + Animated Wall Swap-Out.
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
    hotCenter,
    coolCenter,
    solarCenter,
    windCenter,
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

    let carbonPos = new THREE.Vector3(-0.55, -1.65, -0.45);
    let pelletPos = new THREE.Vector3(1.25, -1.6, -0.35);
    let hotPos = new THREE.Vector3(-0.25, -0.5, -0.45);
    let coolPos = new THREE.Vector3(-1.65, -1.6, 0.45);
    let solarPos = new THREE.Vector3(-0.6, 5.7, -0.35);
    let windPos = new THREE.Vector3(1.65, 6.8, -1.08);
    let swapOrig = new THREE.Vector3(2.916, 1.34, 0.829);
    let swapNorm = new THREE.Vector3(0.866, 0, 0.5).normalize();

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

      // If wind rotor geometry was baked in world coordinates (obj.position ~ 0 while bbox center is high on roof),
      // re-pivot cleanly at its hub so rotating spins the blades smoothly in place!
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
        // Use exact declared glTF rotor axis if provided, else detect thinnest disc axis!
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
      if (canonical === 'home_hvac_hot_air') hotPos = center.clone();
      if (canonical === 'home_hvac_cooling') coolPos = center.clone();
      if (canonical === 'home_solar_array') solarPos = center.clone();
      if (canonical === 'home_wind_rotor') windPos = center.clone();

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
      hotCenter: hotPos,
      coolCenter: coolPos,
      solarCenter: solarPos,
      windCenter: windPos,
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
  const swapGuideRef = useRef<THREE.Mesh>(null);
  const tempBox = useMemo(() => new THREE.Box3(), []);
  const tempCenter = useMemo(() => new THREE.Vector3(), []);
  const rotorAngleRef = useRef(0);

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

    // Spin speed proportional to Wind Turbine kW slider (0..5 kW)
    if (sceneState.wind_turbine_kw > 0.05) {
      rotorAngleRef.current += dt * (0.65 + sceneState.wind_turbine_kw * 1.55);
    }

    const thermalGlow = carbonTempToGlow(sceneState.carbon_temp_c);

    // Update Basement dynamic point lights
    if (carbonLightRef.current) {
      carbonLightRef.current.color.copy(thermalGlow.color);
      carbonLightRef.current.intensity = thermalGlow.intensity * (1.8 + 0.25 * Math.sin(t * 2.6));
    }
    if (pelletLightRef.current) {
      pelletLightRef.current.intensity = sceneState.pellet_burner_active ? 1.65 * flicker : 0;
    }

    // Show amber guide rail when First Floor swap block is slid out
    if (swapGuideRef.current) {
      swapGuideRef.current.visible = sceneState.home_level_first && swapAmt > 0.04;
      swapGuideRef.current.position.set(
        swapOrigin.x + swapDir.x * (swapAmt * 0.48),
        swapOrigin.y + peelYFirst,
        swapOrigin.z + swapDir.z * (swapAmt * 0.48),
      );
      swapGuideRef.current.rotation.y = -Math.atan2(swapDir.z, swapDir.x);
      swapGuideRef.current.scale.set(Math.max(0.05, swapAmt * 1.0), 1, 1);
    }

    for (const rec of nodeRecords) {
      const c = rec.canonical;

      // 1. Floor Visibility Toggles (Second Floor / First Floor / Basement)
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
        targetOffsetY = peelYSecond;
      } else if (c === 'home_level_ground') {
        visible = sceneState.home_level_first;
        targetOffsetY = peelYFirst;
      } else if (c === 'home_swap_block') {
        visible = sceneState.home_level_first;
        targetOffsetY = peelYFirst;
        if (rec.swapDir) {
          targetOffsetX = rec.swapDir.x * swapAmt * 0.95;
          targetOffsetZ = rec.swapDir.z * swapAmt * 0.95;
        }
      } else if (c === 'home_level_underground' || c === 'home_earth_cutaway') {
        visible = sceneState.home_level_basement;
      }

      rec.object.visible = visible;

      // Smoothly interpolate vertical floor peel & swap-block outward slide
      rec.object.position.x = THREE.MathUtils.lerp(rec.object.position.x, rec.basePos.x + targetOffsetX, 0.14);
      rec.object.position.y = THREE.MathUtils.lerp(rec.object.position.y, rec.basePos.y + targetOffsetY, 0.14);
      rec.object.position.z = THREE.MathUtils.lerp(rec.object.position.z, rec.basePos.z + targetOffsetZ, 0.14);

      // Continuous rooftop wind rotor rotation around detected shaft axis
      if (c === 'home_wind_rotor' && visible) {
        const ax = rec.spinAxis ?? 'z';
        rec.object.rotation.set(
          ax === 'x' ? rec.baseRot.x + rotorAngleRef.current : rec.baseRot.x,
          ax === 'y' ? rec.baseRot.y + rotorAngleRef.current : rec.baseRot.y,
          ax === 'z' ? rec.baseRot.z + rotorAngleRef.current : rec.baseRot.z,
        );
      }

      // Dynamic material emissive responses
      const isHovered = hoveredNode === c;
      const isHighlighted = activeHighlightSet.has(c);

      for (const entry of rec.materials) {
        if (c === 'home_carbon_blocks') {
          entry.mat.emissive.copy(thermalGlow.color);
          entry.mat.emissiveIntensity =
            thermalGlow.intensity * (0.9 + 0.15 * pulse) + (isHovered ? 0.5 : 0);
        } else if (c === 'home_pellet_burner') {
          if (sceneState.pellet_burner_active) {
            entry.mat.emissive.set('#FF4D1A');
            entry.mat.emissiveIntensity = (0.45 + 0.35 * flicker) + (isHovered ? 0.35 : 0);
          } else if (isHovered || isHighlighted) {
            entry.mat.emissive.set('#EF4444');
            entry.mat.emissiveIntensity = 0.28;
          } else {
            entry.mat.emissive.copy(entry.baseEmissive);
            entry.mat.emissiveIntensity = 0.02;
          }
        } else if (c === 'home_swap_block' && swapAmt > 0.08) {
          entry.mat.emissive.set('#F59E0B');
          entry.mat.emissiveIntensity = 0.38 + 0.32 * pulse;
        } else if (c === 'home_hvac_hot_air' && (sceneState.season_mode !== 'summer_cool' || sceneState.diverter_mode === 'heat_floor')) {
          entry.mat.emissive.set('#F59E0B');
          entry.mat.emissiveIntensity = (isHovered ? 0.65 : 0.22 + 0.16 * pulse);
        } else if (c === 'home_hvac_cooling' && (sceneState.season_mode !== 'winter_heat' || sceneState.diverter_mode === 'cool_floor_blocks')) {
          entry.mat.emissive.set('#38BDF8');
          entry.mat.emissiveIntensity = (isHovered ? 0.65 : 0.26 + 0.2 * pulse);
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

      {/* Amber Wall Swap-Out Slide Guide Rail */}
      <mesh ref={swapGuideRef} visible={false}>
        <boxGeometry args={[0.96, 0.04, 0.04]} />
        <meshBasicMaterial color="#F59E0B" transparent opacity={0.85} />
      </mesh>

      {/* Dual HVAC Hot-Air / Earth-Coupled Cooling / Block Cooling / Solar+Wind Power Particles */}
      <HomeHvacAirflowParticles
        sceneState={sceneState}
        carbonCenter={carbonCenter}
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
