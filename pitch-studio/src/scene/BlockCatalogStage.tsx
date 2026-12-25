import React, { useMemo, useRef } from 'react';
import { useFrame, type ThreeEvent } from '@react-three/fiber';
import * as THREE from 'three';
import type {
  BlockCatalogNodeTransform,
  CatalogBlockNodeId,
  LayerInspectInfo,
  SceneState,
  TileMetrics,
} from '../types/pitch';
import { LAYER_INSPECT_CATALOG } from '../data/fallbackData';
import { createHexPrismGeometry, scadMmToGltfMeters } from './HexGeometryUtils';

export const CATALOG_CANONICAL_NODES: readonly CatalogBlockNodeId[] = [
  'cat_floor_block',
  'cat_wall_block',
  'cat_outlet_block',
  'cat_door_single',
  'cat_door_double',
  'cat_roof_block',
  'cat_plug_connectors',
] as const;

export const CATALOG_NODE_EMISSIVE: Record<CatalogBlockNodeId, string> = {
  cat_floor_block: '#94A3B8',
  cat_wall_block: '#38BDF8',
  cat_outlet_block: '#10B981',
  cat_door_single: '#38BDF8',
  cat_door_double: '#F59E0B',
  cat_roof_block: '#CBD5E1',
  cat_plug_connectors: '#10B981',
};

// Built-in fallback explode vectors in glTF meters (Y-up), matching tile_metrics.json["block_catalog_layout_mm"]
const DEFAULT_EXPLODE_VECTORS_M: Record<CatalogBlockNodeId, [number, number, number]> = {
  cat_floor_block: [0, -0.24, 0],
  cat_wall_block: [-0.38, 0, 0],
  cat_outlet_block: [-0.38, 0.24, 0],
  cat_door_single: [0, 0, 0],
  cat_door_double: [0.42, 0, 0],
  cat_roof_block: [0, 0.28, 0],
  cat_plug_connectors: [0, 0, 0.14],
};

const SORTED_CATALOG_NODES = [...CATALOG_CANONICAL_NODES].sort((a, b) => b.length - a.length);

export function resolveCatalogNodeName(obj: THREE.Object3D): CatalogBlockNodeId | null {
  let cur: THREE.Object3D | null = obj;
  while (cur) {
    if (cur.name) {
      const lower = cur.name.toLowerCase();
      for (const canonical of SORTED_CATALOG_NODES) {
        if (
          lower === canonical ||
          lower.startsWith(`${canonical}.`) ||
          lower.startsWith(`${canonical}_`)
        ) {
          return canonical;
        }
      }
      if (lower.includes('outlet')) return 'cat_outlet_block';
      if (lower.includes('door_double') || lower.includes('double_door')) return 'cat_door_double';
      if (lower.includes('door_single') || lower.includes('single_door')) return 'cat_door_single';
      if (lower.includes('plug') || lower.includes('connector')) return 'cat_plug_connectors';
      if (lower.includes('type1b') || lower.includes('cassette') || lower.includes('roof')) {
        return 'cat_roof_block';
      }
      if (lower.includes('floor')) return 'cat_floor_block';
      if (lower.includes('wall')) return 'cat_wall_block';
    }
    cur = cur.parent;
  }
  return null;
}

function resolveExplodeVectorM(
  canonical: CatalogBlockNodeId,
  metrics: TileMetrics,
): THREE.Vector3 {
  const layoutMap: Record<string, BlockCatalogNodeTransform> | undefined =
    metrics.block_catalog_layout_mm ?? metrics.block_catalog?.plug_assembly_transforms_mm;
  const entry = layoutMap?.[canonical];
  const rawMm = entry?.explode_mm ?? entry?.explode_vec_mm ?? entry?.explode_offset_mm;
  if (rawMm && rawMm.length === 3) {
    const [gx, gy, gz] = scadMmToGltfMeters(rawMm);
    return new THREE.Vector3(
      THREE.MathUtils.clamp(gx, -1.5, 1.5),
      THREE.MathUtils.clamp(gy, -1.0, 1.2),
      THREE.MathUtils.clamp(gz, -1.2, 1.2),
    );
  }
  const fb = DEFAULT_EXPLODE_VECTORS_M[canonical];
  return new THREE.Vector3(fb[0], fb[1], fb[2]);
}

interface CatalogNodeRecord {
  canonical: CatalogBlockNodeId;
  object: THREE.Object3D;
  basePos: THREE.Vector3;
  explodeVec: THREE.Vector3;
  baseBounds: THREE.Box3;
  materials: Array<{
    mat: THREE.MeshStandardMaterial;
    baseEmissive: THREE.Color;
    baseEmissiveIntensity: number;
  }>;
}

/**
 * Architectural procedural fallback for all 4 Standardized Block Types + Built-In Outlet Block
 * + Dual Isolated Blind-Mate Connectors (used gracefully until asset-v3 finishes baking
 * ./models/block_catalog_plug.glb).
 *
 * Layout in glTF Y-up meters (centered around X = 0, Y = 0..2.65 m):
 * - cat_floor_block:  X = -2.35..+2.35 m, Y = 0.00..0.08 m (Type 1 Floor Deck)
 * - cat_wall_block:   X = -2.20..-1.62 m, Y = 0.08..2.53 m (Type 2 Structural Wall stack)
 * - cat_outlet_block: X = -1.62..-1.04 m, Y = 0.08..2.53 m (Type 2-O Built-In Outlet Wall bay)
 * - cat_door_single:  X = -1.04..+0.12 m, Y = 0.08..2.55 m (Type 3 Single Door 914×2080 mm clear)
 * - cat_door_double:  X = +0.12..+2.44 m, Y = 0.08..2.55 m (Type 4 Double Door 1828×2080 mm clear)
 * - cat_roof_block:   X = -2.35..+2.55 m, Y = 2.55..2.63 m (Type 1 Roof Deck crown)
 * - cat_plug_connectors: Blind-mate 120V AC emerald plugs + 48V DC amber blades + lintel bridges
 */
function buildProceduralBlockCatalog(): THREE.Group {
  const root = new THREE.Group();
  root.name = 'procedural_block_catalog_plug';

  const concreteLight = new THREE.MeshStandardMaterial({ color: '#9CA3AF', roughness: 0.84, metalness: 0.06 });
  const concreteMid = new THREE.MeshStandardMaterial({ color: '#87909B', roughness: 0.86, metalness: 0.06 });
  const concreteDark = new THREE.MeshStandardMaterial({ color: '#64748B', roughness: 0.88, metalness: 0.08 });
  const cfLintelMat = new THREE.MeshStandardMaterial({ color: '#1F2937', roughness: 0.36, metalness: 0.58 });
  const epdmMat = new THREE.MeshStandardMaterial({ color: '#111827', roughness: 0.82, metalness: 0.08 });
  const brassMat = new THREE.MeshStandardMaterial({ color: '#D4A346', roughness: 0.28, metalness: 0.86 });
  const faceplateMat = new THREE.MeshStandardMaterial({ color: '#F1F5F9', roughness: 0.26, metalness: 0.14 });
  const recessBoxMat = new THREE.MeshStandardMaterial({ color: '#0F172A', roughness: 0.45, metalness: 0.25 });
  const acPlugMat = new THREE.MeshStandardMaterial({
    color: '#10B981',
    roughness: 0.28,
    metalness: 0.45,
    emissive: '#059669',
    emissiveIntensity: 0.35,
  });
  const dcPlugMat = new THREE.MeshStandardMaterial({
    color: '#F59E0B',
    roughness: 0.26,
    metalness: 0.65,
    emissive: '#D97706',
    emissiveIntensity: 0.35,
  });

  // 1. TYPE 1 — Floor Deck Block Assembly (cat_floor_block)
  const floorGrp = new THREE.Group();
  floorGrp.name = 'cat_floor_block';
  const floorSlab = new THREE.Mesh(new THREE.BoxGeometry(4.95, 0.075, 0.92), concreteDark);
  floorSlab.position.set(0.1, 0.0375, 0.02);
  floorSlab.castShadow = true;
  floorSlab.receiveShadow = true;
  floorGrp.add(floorSlab);

  // Decorative foreground hexagonal Type 1 floor tiles showing interlocking seam & diverter
  const hexTileGeom = createHexPrismGeometry(0.3, 0.062, 0.003);
  for (let i = 0; i < 12; i++) {
    const hex = new THREE.Mesh(hexTileGeom, i % 2 === 0 ? concreteMid : concreteLight);
    hex.position.set(-2.05 + i * 0.37, 0.015, 0.34);
    hex.castShadow = true;
    hex.receiveShadow = true;
    floorGrp.add(hex);
  }
  // Vertical LEGO alignment bosses along wall landing strip
  const bossGeom = new THREE.CylinderGeometry(0.032, 0.036, 0.028, 16);
  for (let bx = -2.1; bx <= 2.3; bx += 0.29) {
    const boss = new THREE.Mesh(bossGeom, concreteLight);
    boss.position.set(bx, 0.088, 0);
    floorGrp.add(boss);
  }
  // Plumber quarter-turn airflow diverter port visible on front floor block
  const diverter = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, 0.022, 16), brassMat);
  diverter.position.set(-1.32, 0.082, 0.34);
  floorGrp.add(diverter);
  // EPDM perimeter seal
  const floorSeal = new THREE.Mesh(new THREE.BoxGeometry(4.98, 0.012, 0.02), epdmMat);
  floorSeal.position.set(0.1, 0.04, 0.48);
  floorGrp.add(floorSeal);
  root.add(floorGrp);

  // Helper for Type 2 wall course block (580 × 350 × 280 mm)
  const addWallBlockCourse = (
    parent: THREE.Group,
    cx: number,
    cy: number,
    withOutlet: boolean,
  ) => {
    const body = new THREE.Mesh(
      new THREE.BoxGeometry(0.574, 0.344, 0.28),
      withOutlet ? concreteLight : concreteMid,
    );
    body.position.set(cx, cy, 0);
    body.castShadow = true;
    body.receiveShadow = true;
    parent.add(body);

    // Top LEGO vertical bosses
    for (const dx of [-0.145, 0.145]) {
      const b = new THREE.Mesh(bossGeom, concreteLight);
      b.position.set(cx + dx, cy + 0.184, 0);
      parent.add(b);
    }

    // Side dovetail shear key (right mating face)
    const key = new THREE.Mesh(new THREE.BoxGeometry(0.026, 0.24, 0.07), concreteDark);
    key.position.set(cx + 0.296, cy, 0);
    parent.add(key);

    if (withOutlet) {
      // Flush recessed NEMA dual-gang electrical box pocket on front (+Z) interior face
      const boxPocket = new THREE.Mesh(new THREE.BoxGeometry(0.148, 0.148, 0.036), recessBoxMat);
      boxPocket.position.set(cx, cy, 0.13);
      parent.add(boxPocket);

      // Matte-white/brushed-nickel dual-gang faceplate
      const plate = new THREE.Mesh(new THREE.BoxGeometry(0.138, 0.138, 0.012), faceplateMat);
      plate.position.set(cx, cy, 0.148);
      parent.add(plate);

      // Left gang: 120V GFCI Duplex Receptacle (two outlet faces + emerald LED)
      for (const dy of [-0.026, 0.026]) {
        const recep = new THREE.Mesh(new THREE.BoxGeometry(0.036, 0.032, 0.008), concreteDark);
        recep.position.set(cx - 0.032, cy + dy, 0.154);
        parent.add(recep);
      }
      const acLed = new THREE.Mesh(new THREE.BoxGeometry(0.014, 0.008, 0.008), acPlugMat);
      acLed.position.set(cx - 0.032, cy + 0.054, 0.156);
      parent.add(acLed);

      // Right gang: Dual 100W USB-C PD DC Ports + amber 48V->USB-C status LED
      for (const dy of [-0.018, 0.018]) {
        const usbc = new THREE.Mesh(new THREE.BoxGeometry(0.026, 0.01, 0.008), recessBoxMat);
        usbc.position.set(cx + 0.032, cy + dy, 0.155);
        parent.add(usbc);
      }
      const dcLed = new THREE.Mesh(new THREE.BoxGeometry(0.014, 0.008, 0.008), dcPlugMat);
      dcLed.position.set(cx + 0.032, cy + 0.054, 0.156);
      parent.add(dcLed);
    }
  };

  // 2. TYPE 2 — Structural Wall Block Stack (cat_wall_block)
  const wallGrp = new THREE.Group();
  wallGrp.name = 'cat_wall_block';
  for (let course = 0; course < 7; course++) {
    addWallBlockCourse(wallGrp, -1.91, 0.08 + 0.175 + course * 0.352, false);
  }
  root.add(wallGrp);

  // 3. TYPE 2-O — Built-In Household Outlet Wall Block Bay (cat_outlet_block)
  const outletGrp = new THREE.Group();
  outletGrp.name = 'cat_outlet_block';
  for (let course = 0; course < 7; course++) {
    // Course 1 (waist/outlet height ~0.60 m) & Course 3 (countertop height ~1.30 m) hold live outlets!
    addWallBlockCourse(outletGrp, -1.33, 0.08 + 0.175 + course * 0.352, course === 1 || course === 3);
  }
  root.add(outletGrp);

  // 4. TYPE 3 — Single Door Frame Assembly (cat_door_single: 914×2080 mm clear, 1160×2475 mm outer)
  const singleDoorGrp = new THREE.Group();
  singleDoorGrp.name = 'cat_door_single';
  const sdX = -0.46; // Spans -1.04 .. +0.12 m
  const sdJambW = 0.123;
  const sdClearW = 0.914;
  const sdClearH = 2.08;
  const sdLintelH = 0.315;
  const sdBaseY = 0.08;

  const sdThreshold = new THREE.Mesh(new THREE.BoxGeometry(1.16, 0.08, 0.29), concreteDark);
  sdThreshold.position.set(sdX, sdBaseY + 0.04, 0);
  const sdLeftJamb = new THREE.Mesh(new THREE.BoxGeometry(sdJambW, sdClearH, 0.28), concreteMid);
  sdLeftJamb.position.set(sdX - sdClearW * 0.5 - sdJambW * 0.5, sdBaseY + 0.08 + sdClearH * 0.5, 0);
  const sdRightJamb = new THREE.Mesh(new THREE.BoxGeometry(sdJambW, sdClearH, 0.28), concreteMid);
  sdRightJamb.position.set(sdX + sdClearW * 0.5 + sdJambW * 0.5, sdBaseY + 0.08 + sdClearH * 0.5, 0);
  const sdLintel = new THREE.Mesh(new THREE.BoxGeometry(1.16, sdLintelH, 0.28), concreteLight);
  sdLintel.position.set(sdX, sdBaseY + 0.08 + sdClearH + sdLintelH * 0.5, 0);
  // Continuous CF tension reinforcement rib embedded along single-door lintel
  const sdCfRib = new THREE.Mesh(new THREE.BoxGeometry(1.12, 0.055, 0.295), cfLintelMat);
  sdCfRib.position.set(sdX, sdBaseY + 0.08 + sdClearH + 0.075, 0);
  [sdThreshold, sdLeftJamb, sdRightJamb, sdLintel, sdCfRib].forEach((m) => {
    m.castShadow = true;
    m.receiveShadow = true;
    singleDoorGrp.add(m);
  });
  root.add(singleDoorGrp);

  // 5. TYPE 4 — Double Door Frame Assembly (cat_door_double: 1828×2080 mm clear, 2320×2475 mm outer)
  const doubleDoorGrp = new THREE.Group();
  doubleDoorGrp.name = 'cat_door_double';
  const ddX = 1.28; // Spans +0.12 .. +2.44 m
  const ddJambW = 0.246;
  const ddClearW = 1.828;
  const ddClearH = 2.08;
  const ddLintelH = 0.395; // Strictly deeper box-beam lintel than Single Door!
  const ddBaseY = 0.08;

  const ddThreshold = new THREE.Mesh(new THREE.BoxGeometry(2.32, 0.08, 0.3), concreteDark);
  ddThreshold.position.set(ddX, ddBaseY + 0.04, 0);
  const ddLeftJamb = new THREE.Mesh(new THREE.BoxGeometry(ddJambW, ddClearH, 0.28), concreteMid);
  ddLeftJamb.position.set(ddX - ddClearW * 0.5 - ddJambW * 0.5, ddBaseY + 0.08 + ddClearH * 0.5, 0);
  const ddRightJamb = new THREE.Mesh(new THREE.BoxGeometry(ddJambW, ddClearH, 0.28), concreteMid);
  ddRightJamb.position.set(ddX + ddClearW * 0.5 + ddJambW * 0.5, ddBaseY + 0.08 + ddClearH * 0.5, 0);
  const ddLintel = new THREE.Mesh(new THREE.BoxGeometry(2.32, ddLintelH, 0.28), concreteLight);
  ddLintel.position.set(ddX, ddBaseY + 0.08 + ddClearH + ddLintelH * 0.5 - 0.04, 0);
  // Deepened CF box-beam structural reinforcement bars on Double Door header
  const ddCfRibBot = new THREE.Mesh(new THREE.BoxGeometry(2.26, 0.07, 0.298), cfLintelMat);
  ddCfRibBot.position.set(ddX, ddBaseY + 0.08 + ddClearH + 0.055, 0);
  const ddCfRibTop = new THREE.Mesh(new THREE.BoxGeometry(2.26, 0.055, 0.298), cfLintelMat);
  ddCfRibTop.position.set(ddX, ddBaseY + 0.08 + ddClearH + 0.24, 0);
  [ddThreshold, ddLeftJamb, ddRightJamb, ddLintel, ddCfRibBot, ddCfRibTop].forEach((m) => {
    m.castShadow = true;
    m.receiveShadow = true;
    doubleDoorGrp.add(m);
  });
  root.add(doubleDoorGrp);

  // 6. TYPE 1 — Roof Deck Block Crown (cat_roof_block)
  const roofGrp = new THREE.Group();
  roofGrp.name = 'cat_roof_block';
  const roofSlab = new THREE.Mesh(new THREE.BoxGeometry(4.95, 0.085, 0.68), concreteLight);
  roofSlab.position.set(0.1, 2.6, 0);
  roofSlab.castShadow = true;
  roofSlab.receiveShadow = true;
  const roofSeal = new THREE.Mesh(new THREE.BoxGeometry(4.98, 0.018, 0.7), epdmMat);
  roofSeal.position.set(0.1, 2.555, 0);
  roofGrp.add(roofSlab, roofSeal);
  root.add(roofGrp);

  // 7. DUAL ISOLATED BLIND-MATE ELECTRICAL PLUGS & LINTEL JUMPERS (cat_plug_connectors)
  const plugGrp = new THREE.Group();
  plugGrp.name = 'cat_plug_connectors';
  const seamXs = [-1.62, -1.04, 0.12];
  for (const sx of seamXs) {
    for (const sy of [0.58, 1.3]) {
      // Emerald 120V AC Wieland-style quick-connect plug (front track)
      const acPlug = new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.036, 0.038), acPlugMat);
      acPlug.position.set(sx, sy + 0.035, 0.135);
      // Amber <= 56 V SELV DC blade plug (isolated >= 24.0 mm grounded steel barrier below AC chase)
      const dcPlug = new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.032, 0.034), dcPlugMat);
      dcPlug.position.set(sx, sy - 0.035, 0.135);
      plugGrp.add(acPlug, dcPlug);
    }
  }
  // Vertical floor-to-wall blind-mate feeder plugs
  for (const fx of [-1.91, -1.33]) {
    const dcFeed = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.08, 12), dcPlugMat);
    dcFeed.position.set(fx - 0.05, 0.09, 0.12);
    const acFeed = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.08, 12), acPlugMat);
    acFeed.position.set(fx + 0.05, 0.09, 0.12);
    plugGrp.add(dcFeed, acFeed);
  }
  // Exposed lintel electrical bridge busbars over Single & Double Doors
  const sdBridgeAc = new THREE.Mesh(new THREE.BoxGeometry(1.06, 0.022, 0.024), acPlugMat);
  sdBridgeAc.position.set(sdX, 2.38, 0.148);
  const sdBridgeDc = new THREE.Mesh(new THREE.BoxGeometry(1.06, 0.02, 0.022), dcPlugMat);
  sdBridgeDc.position.set(sdX, 2.32, 0.148);
  const ddBridgeAc = new THREE.Mesh(new THREE.BoxGeometry(2.18, 0.024, 0.024), acPlugMat);
  ddBridgeAc.position.set(ddX, 2.41, 0.148);
  const ddBridgeDc = new THREE.Mesh(new THREE.BoxGeometry(2.18, 0.02, 0.022), dcPlugMat);
  ddBridgeDc.position.set(ddX, 2.34, 0.148);
  plugGrp.add(sdBridgeAc, sdBridgeDc, ddBridgeAc, ddBridgeDc);
  root.add(plugGrp);

  return root;
}

interface PolylineSampler {
  points: THREE.Vector3[];
  cumLen: number[];
  totalLen: number;
}

function buildPolylineSampler(pts: THREE.Vector3[]): PolylineSampler {
  const cumLen: number[] = [0];
  let total = 0;
  for (let i = 1; i < pts.length; i++) {
    total += pts[i].distanceTo(pts[i - 1]);
    cumLen.push(total);
  }
  return { points: pts, cumLen, totalLen: Math.max(0.001, total) };
}

function samplePolyline(sampler: PolylineSampler, normT: number, out: THREE.Vector3): THREE.Vector3 {
  const d = THREE.MathUtils.clamp(normT, 0, 1) * sampler.totalLen;
  const { points, cumLen } = sampler;
  for (let i = 1; i < points.length; i++) {
    if (d <= cumLen[i] || i === points.length - 1) {
      const seg = Math.max(1e-5, cumLen[i] - cumLen[i - 1]);
      const frac = THREE.MathUtils.clamp((d - cumLen[i - 1]) / seg, 0, 1);
      return out.lerpVectors(points[i - 1], points[i], frac);
    }
  }
  return out.copy(points[0]);
}

/**
 * Interactive 4-Type Plug-Together Block Catalog Stage (`mode === 'block_catalog_plug'`):
 * - Smoothly slides all 4 standardized block types + Built-In Outlet Block apart/together (`plug_explode`)
 * - Animates isolated Amber 48V DC & Emerald 120V AC power pulses jumping cleanly over BOTH door lintels
 *   and lighting up the Built-In Outlet Wall Block (`show_outlet_power`)
 * - Click any block to highlight & inspect its architectural/electrical spec card!
 */
export function BlockCatalogAssembly({
  sceneState,
  catalogGlb,
  metrics,
  hoveredNode,
  selectedBlock,
  onHoverNode,
  onSelectBlock,
  anchorMapRef,
}: {
  sceneState: SceneState;
  catalogGlb: THREE.Group | null;
  metrics: TileMetrics;
  hoveredNode: string | null;
  selectedBlock: CatalogBlockNodeId | null;
  onHoverNode: (info: LayerInspectInfo | null) => void;
  onSelectBlock: (nodeId: CatalogBlockNodeId) => void;
  anchorMapRef: React.MutableRefObject<Record<string, THREE.Vector3>>;
}) {
  const { catalogRoot, nodeRecords } = useMemo(() => {
    const root = catalogGlb ? catalogGlb.clone(true) : buildProceduralBlockCatalog();
    root.updateMatrixWorld(true);

    const records: CatalogNodeRecord[] = [];
    const seen = new Set<THREE.Object3D>();
    const box = new THREE.Box3();

    root.traverse((obj) => {
      const canonical = resolveCatalogNodeName(obj);
      if (!canonical || seen.has(obj)) return;
      const parentCanonical = obj.parent ? resolveCatalogNodeName(obj.parent) : null;
      if (parentCanonical === canonical) return;
      seen.add(obj);

      box.setFromObject(obj);
      const baseBounds = box.isEmpty()
        ? new THREE.Box3(new THREE.Vector3(-0.3, 0, -0.2), new THREE.Vector3(0.3, 0.5, 0.2))
        : box.clone();

      const mats: CatalogNodeRecord['materials'] = [];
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
        explodeVec: resolveExplodeVectorM(canonical, metrics),
        baseBounds,
        materials: mats,
      });
    });

    return { catalogRoot: root, nodeRecords: records };
  }, [catalogGlb, metrics]);

  // Build dual isolated electrical trace polylines (Amber 48V DC + Emerald 120V AC)
  // routed dynamically from the real bounding boxes of Floor -> Wall -> Outlet -> OVER Single Door -> OVER Double Door!
  const { acLineObj, dcLineObj, acSampler, dcSampler, outletBeaconPos } = useMemo(() => {
    const byName = new Map<CatalogBlockNodeId, THREE.Box3>();
    for (const rec of nodeRecords) {
      const existing = byName.get(rec.canonical);
      if (rec.canonical === 'cat_floor_block' && existing) {
        if (rec.baseBounds.min.y < existing.min.y) byName.set(rec.canonical, rec.baseBounds);
      } else {
        byName.set(rec.canonical, rec.baseBounds);
      }
    }

    const floorB = byName.get('cat_floor_block');
    const wallB = byName.get('cat_wall_block');
    const outletB = byName.get('cat_outlet_block');
    const sdB = byName.get('cat_door_single');
    const ddB = byName.get('cat_door_double');

    const frontZ = Math.max(
      wallB?.max.z ?? 0.14,
      outletB?.max.z ?? 0.14,
      sdB?.max.z ?? 0.14,
      ddB?.max.z ?? 0.14,
    ) + 0.032;

    const floorY = (floorB?.max.y ?? 0.08) + 0.03;
    const outletSpanY = outletB ? outletB.max.y - outletB.min.y : 0.35;
    const outletY = outletB
      ? outletSpanY < 0.75
        ? (outletB.min.y + outletB.max.y) * 0.5
        : THREE.MathUtils.lerp(outletB.min.y, outletB.max.y, 0.28)
      : 0.585;
    const wallLeftX = wallB ? (wallB.min.x + wallB.max.x) * 0.5 : -1.74;
    const outletX = outletB ? (outletB.min.x + outletB.max.x) * 0.5 : -1.74;

    const sdLeftX = sdB ? sdB.min.x + 0.07 : -1.38;
    const sdRightX = sdB ? sdB.max.x - 0.07 : -0.36;
    const sdTopY = sdB ? sdB.max.y - 0.14 : 2.38;

    const ddLeftX = ddB ? ddB.min.x + 0.11 : -0.18;
    const ddRightX = ddB ? ddB.max.x - 0.11 : 1.92;
    const ddTopY = ddB ? ddB.max.y - 0.14 : 2.42;

    const makeTraceWaypoints = (yOff: number, zOff: number): THREE.Vector3[] => [
      new THREE.Vector3(wallLeftX - 0.22, floorY + yOff, frontZ + zOff),
      new THREE.Vector3(wallLeftX, floorY + yOff, frontZ + zOff),
      new THREE.Vector3(wallLeftX, outletY + yOff, frontZ + zOff),
      new THREE.Vector3(outletX, outletY + yOff, frontZ + zOff),
      // Enter Single Door left jamb -> climb UP -> bridge OVER Single Door lintel -> drop down right jamb
      new THREE.Vector3(sdLeftX, outletY + yOff, frontZ + zOff),
      new THREE.Vector3(sdLeftX, sdTopY + yOff, frontZ + zOff),
      new THREE.Vector3(sdRightX, sdTopY + yOff, frontZ + zOff),
      new THREE.Vector3(sdRightX, outletY + yOff, frontZ + zOff),
      // Cross into Double Door left jamb -> climb UP -> bridge OVER Double Door box lintel -> drop down right jamb
      new THREE.Vector3(ddLeftX, outletY + yOff, frontZ + zOff),
      new THREE.Vector3(ddLeftX, ddTopY + yOff, frontZ + zOff),
      new THREE.Vector3(ddRightX, ddTopY + yOff, frontZ + zOff),
      new THREE.Vector3(ddRightX, outletY + yOff, frontZ + zOff),
    ];

    const acPts = makeTraceWaypoints(0.032, 0.008);
    const dcPts = makeTraceWaypoints(-0.032, 0.0);

    const acGeom = new THREE.BufferGeometry().setFromPoints(acPts);
    const dcGeom = new THREE.BufferGeometry().setFromPoints(dcPts);

    const acMat = new THREE.LineBasicMaterial({ color: '#10B981', transparent: true, opacity: 0.85 });
    const dcMat = new THREE.LineBasicMaterial({ color: '#F59E0B', transparent: true, opacity: 0.85 });

    return {
      acLineObj: new THREE.Line(acGeom, acMat),
      dcLineObj: new THREE.Line(dcGeom, dcMat),
      acSampler: buildPolylineSampler(acPts),
      dcSampler: buildPolylineSampler(dcPts),
      outletBeaconPos: new THREE.Vector3(outletX, outletY, frontZ + 0.025),
    };
  }, [nodeRecords]);

  const pulseCount = 88;
  const acPositions = useMemo(() => new Float32Array(pulseCount * 3), []);
  const dcPositions = useMemo(() => new Float32Array(pulseCount * 3), []);
  const acPointsRef = useRef<THREE.Points>(null);
  const dcPointsRef = useRef<THREE.Points>(null);
  const outletBeaconRef = useRef<THREE.Group>(null);
  const outletLightRef = useRef<THREE.PointLight>(null);

  const tempBox = useMemo(() => new THREE.Box3(), []);
  const tempCenter = useMemo(() => new THREE.Vector3(), []);
  const tempSample = useMemo(() => new THREE.Vector3(), []);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    const pulse = 0.55 + 0.45 * Math.sin(t * 4.6);
    const explodeAmt = THREE.MathUtils.clamp(sceneState.plug_explode, 0, 1);

    const activeHighlightSet = new Set(sceneState.highlight_nodes);
    if (hoveredNode) activeHighlightSet.add(hoveredNode);
    if (selectedBlock) activeHighlightSet.add(selectedBlock);

    let outletShift = new THREE.Vector3();

    for (const rec of nodeRecords) {
      const c = rec.canonical;
      const tx = rec.basePos.x + rec.explodeVec.x * explodeAmt;
      const ty = rec.basePos.y + rec.explodeVec.y * explodeAmt;
      const tz = rec.basePos.z + rec.explodeVec.z * explodeAmt;

      rec.object.position.x = THREE.MathUtils.lerp(rec.object.position.x, tx, 0.14);
      rec.object.position.y = THREE.MathUtils.lerp(rec.object.position.y, ty, 0.14);
      rec.object.position.z = THREE.MathUtils.lerp(rec.object.position.z, tz, 0.14);

      if (c === 'cat_outlet_block') {
        outletShift.set(
          rec.object.position.x - rec.basePos.x,
          rec.object.position.y - rec.basePos.y,
          rec.object.position.z - rec.basePos.z,
        );
      }

      const isHovered = hoveredNode === c;
      const isSelected = selectedBlock === c;
      const isHighlighted = activeHighlightSet.has(c);

      for (const entry of rec.materials) {
        if (c === 'cat_plug_connectors' && (sceneState.show_outlet_power || explodeAmt > 0.15)) {
          entry.mat.emissive.set(isSelected ? '#34D399' : '#10B981');
          entry.mat.emissiveIntensity = (isHovered || isSelected ? 0.85 : 0.35 + 0.25 * pulse);
        } else if (c === 'cat_outlet_block' && sceneState.show_outlet_power && !isHovered && !isSelected) {
          entry.mat.emissive.set('#10B981');
          entry.mat.emissiveIntensity = 0.14 + 0.12 * pulse;
        } else if (isHovered || isSelected || isHighlighted) {
          entry.mat.emissive.set(CATALOG_NODE_EMISSIVE[c] ?? '#38BDF8');
          entry.mat.emissiveIntensity = isSelected ? 0.52 : isHovered ? 0.45 : 0.18 + 0.15 * pulse;
        } else {
          entry.mat.emissive.copy(entry.baseEmissive);
          entry.mat.emissiveIntensity = entry.baseEmissiveIntensity;
        }
      }

      tempBox.setFromObject(rec.object);
      if (!tempBox.isEmpty()) {
        tempBox.getCenter(tempCenter);
        anchorMapRef.current[c] = tempCenter.clone();
      }
    }

    // Animate dual isolated electrical power trace pulses (Emerald 120V AC + Amber 48V DC)
    if (sceneState.show_outlet_power) {
      if (acPointsRef.current) {
        const attr = acPointsRef.current.geometry.getAttribute('position') as THREE.BufferAttribute;
        const arr = attr.array as Float32Array;
        for (let i = 0; i < pulseCount; i++) {
          const normT = ((i / pulseCount) + t * 0.22) % 1;
          samplePolyline(acSampler, normT, tempSample);
          arr[i * 3] = tempSample.x;
          arr[i * 3 + 1] = tempSample.y;
          arr[i * 3 + 2] = tempSample.z;
        }
        attr.needsUpdate = true;
      }

      if (dcPointsRef.current) {
        const attr = dcPointsRef.current.geometry.getAttribute('position') as THREE.BufferAttribute;
        const arr = attr.array as Float32Array;
        for (let i = 0; i < pulseCount; i++) {
          const normT = ((i / pulseCount) + t * 0.17 + 0.5) % 1;
          samplePolyline(dcSampler, normT, tempSample);
          arr[i * 3] = tempSample.x;
          arr[i * 3 + 1] = tempSample.y;
          arr[i * 3 + 2] = tempSample.z;
        }
        attr.needsUpdate = true;
      }
    }

    // Track live Outlet Block status LED halo
    if (outletBeaconRef.current) {
      outletBeaconRef.current.visible = sceneState.show_outlet_power;
      outletBeaconRef.current.position.set(
        outletBeaconPos.x + outletShift.x,
        outletBeaconPos.y + outletShift.y,
        outletBeaconPos.z + outletShift.z,
      );
      const s = 0.88 + 0.24 * pulse;
      outletBeaconRef.current.scale.set(s, s, 1);
    }
    if (outletLightRef.current) {
      outletLightRef.current.intensity = sceneState.show_outlet_power ? 0.9 + 0.35 * pulse : 0;
      outletLightRef.current.position.set(
        outletBeaconPos.x + outletShift.x,
        outletBeaconPos.y + outletShift.y,
        outletBeaconPos.z + outletShift.z + 0.25,
      );
    }
  });

  const handlePointerOver = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    const canonical = resolveCatalogNodeName(e.object);
    if (canonical && LAYER_INSPECT_CATALOG[canonical]) {
      onHoverNode(LAYER_INSPECT_CATALOG[canonical]);
      document.body.style.cursor = 'pointer';
    }
  };

  const handlePointerOut = () => {
    onHoverNode(null);
    document.body.style.cursor = 'auto';
  };

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    const canonical = resolveCatalogNodeName(e.object);
    if (canonical) {
      onSelectBlock(canonical);
    }
  };

  return (
    <group
      onPointerOver={handlePointerOver}
      onPointerOut={handlePointerOut}
      onClick={handleClick}
    >
      <primitive object={catalogRoot} />

      {/* Live Dual-Bus Electrical Trace Overlay (jumps cleanly over BOTH Single & Double Door lintels!) */}
      {sceneState.show_outlet_power && (
        <group>
          <primitive object={acLineObj} />
          <primitive object={dcLineObj} />

          {/* Emerald 120V AC Quick-Connect Pulses */}
          <points ref={acPointsRef}>
            <bufferGeometry>
              <bufferAttribute attach="attributes-position" args={[acPositions, 3]} />
            </bufferGeometry>
            <pointsMaterial
              color="#10B981"
              size={0.075}
              transparent
              opacity={0.95}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
              sizeAttenuation
            />
          </points>

          {/* Amber 48V SELV Structural DC Pulses */}
          <points ref={dcPointsRef}>
            <bufferGeometry>
              <bufferAttribute attach="attributes-position" args={[dcPositions, 3]} />
            </bufferGeometry>
            <pointsMaterial
              color="#F59E0B"
              size={0.07}
              transparent
              opacity={0.95}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
              sizeAttenuation
            />
          </points>
        </group>
      )}

      {/* Live Glowing Outlet Block Status Beacon (120V AC Emerald + 100W USB-C PD Amber) */}
      <group ref={outletBeaconRef} visible={sceneState.show_outlet_power}>
        <mesh position={[-0.036, 0, 0]}>
          <ringGeometry args={[0.042, 0.06, 24]} />
          <meshBasicMaterial color="#10B981" transparent opacity={0.9} side={THREE.DoubleSide} />
        </mesh>
        <mesh position={[0.036, 0, 0]}>
          <ringGeometry args={[0.042, 0.06, 24]} />
          <meshBasicMaterial color="#F59E0B" transparent opacity={0.9} side={THREE.DoubleSide} />
        </mesh>
      </group>

      <pointLight ref={outletLightRef} color="#10B981" intensity={0.9} distance={2.8} />
    </group>
  );
}
