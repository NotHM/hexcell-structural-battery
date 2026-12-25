import React, { useMemo, useRef } from 'react';
import { useFrame, type ThreeEvent } from '@react-three/fiber';
import * as THREE from 'three';
import type { LayerInspectInfo, SceneState } from '../types/pitch';
import { LAYER_INSPECT_CATALOG } from '../data/fallbackData';

export const LOGISTICS_CANONICAL_NODES = [
  'logistics_rail_car',
  'logistics_semi_flatbed',
  'logistics_pickup_truck',
  'logistics_transfer_pallet',
] as const;

export type LogisticsNodeId = (typeof LOGISTICS_CANONICAL_NODES)[number];

const LOGISTICS_EMISSIVE: Record<LogisticsNodeId, string> = {
  logistics_rail_car: '#38BDF8',
  logistics_semi_flatbed: '#F59E0B',
  logistics_pickup_truck: '#10B981',
  logistics_transfer_pallet: '#E69F00',
};

function resolveLogisticsNodeName(obj: THREE.Object3D): LogisticsNodeId | null {
  let cur: THREE.Object3D | null = obj;
  while (cur) {
    if (cur.name) {
      const lower = cur.name.toLowerCase();
      for (const n of LOGISTICS_CANONICAL_NODES) {
        if (lower === n || lower.startsWith(`${n}.`) || lower.startsWith(`${n}_`)) return n;
      }
      if (lower.includes('rail') || lower.includes('iso') || lower.includes('container')) return 'logistics_rail_car';
      if (lower.includes('semi') || lower.includes('flatbed')) return 'logistics_semi_flatbed';
      if (lower.includes('pickup') || lower.includes('truck')) return 'logistics_pickup_truck';
      if (lower.includes('pallet')) return 'logistics_transfer_pallet';
    }
    cur = cur.parent;
  }
  return null;
}

function addWheelSet(parent: THREE.Group, x: number, z: number, r = 0.24, w = 0.14) {
  const mat = new THREE.MeshStandardMaterial({ color: '#111827', roughness: 0.9, metalness: 0.1 });
  const rim = new THREE.MeshStandardMaterial({ color: '#94A3B8', roughness: 0.3, metalness: 0.85 });
  const tire = new THREE.Mesh(new THREE.CylinderGeometry(r, r, w, 18), mat);
  tire.rotation.x = Math.PI / 2;
  tire.position.set(x, r, z);
  const hub = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.55, r * 0.55, w + 0.02, 12), rim);
  hub.rotation.x = Math.PI / 2;
  hub.position.set(x, r, z);
  parent.add(tire, hub);
}

/**
 * Clean architectural procedural fallback displaying all 3 intermodal freight tiers
 * side-by-side sharing ONE unified 1,200×1,000 mm zero-overhang pallet standard:
 * - logistics_rail_car (Z = -2.9 m): 40-ft ISO High-Cube Rail Container (2,585 mm door)
 * - logistics_semi_flatbed (Z = 0.0 m): 53-ft Flatbed Semi Trailer (32 floor spots, <= 20.4 t)
 * - logistics_pickup_truck (Z = +2.8 m): Half-Ton Pickup Truck (<= 712 kg max pallet)
 * - logistics_transfer_pallet: Animated pallet gliding smoothly across Rail -> Semi -> Pickup!
 */
function buildProceduralUniversalLogistics(): THREE.Group {
  const root = new THREE.Group();
  root.name = 'procedural_universal_logistics';

  const steelDark = new THREE.MeshStandardMaterial({ color: '#1E293B', roughness: 0.55, metalness: 0.72 });
  const railBlue = new THREE.MeshStandardMaterial({ color: '#0369A1', roughness: 0.45, metalness: 0.45 });
  const cabWhite = new THREE.MeshStandardMaterial({ color: '#E2E8F0', roughness: 0.32, metalness: 0.25 });
  const pickupGreen = new THREE.MeshStandardMaterial({ color: '#047857', roughness: 0.38, metalness: 0.42 });
  const concreteMat = new THREE.MeshStandardMaterial({ color: '#9CA3AF', roughness: 0.85, metalness: 0.06 });
  const woodMat = new THREE.MeshStandardMaterial({ color: '#9A6B3F', roughness: 0.88, metalness: 0.04 });
  const strapMat = new THREE.MeshStandardMaterial({ color: '#F59E0B', roughness: 0.32, metalness: 0.6 });

  const makePalletStack = (x: number, y: number, z: number, height = 0.72) => {
    const p = new THREE.Group();
    const wood = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.08, 0.8), woodMat);
    wood.position.set(x, y + 0.04, z);
    const blk = new THREE.Mesh(new THREE.BoxGeometry(0.9, height, 0.76), concreteMat);
    blk.position.set(x, y + 0.08 + height * 0.5, z);
    blk.castShadow = true;
    const strap = new THREE.Mesh(new THREE.BoxGeometry(0.04, height + 0.04, 0.79), strapMat);
    strap.position.set(x, y + 0.08 + height * 0.5, z);
    p.add(wood, blk, strap);
    return p;
  };

  // 1. logistics_rail_car (rear lane Z = -2.9 m)
  const rail = new THREE.Group();
  rail.name = 'logistics_rail_car';
  // Steel rails
  for (const rz of [-3.35, -2.45]) {
    const track = new THREE.Mesh(new THREE.BoxGeometry(10.8, 0.08, 0.08), steelDark);
    track.position.set(0, 0.04, rz);
    rail.add(track);
  }
  const flatcarDeck = new THREE.Mesh(new THREE.BoxGeometry(8.2, 0.22, 1.85), steelDark);
  flatcarDeck.position.set(0, 0.56, -2.9);
  flatcarDeck.castShadow = true;
  rail.add(flatcarDeck);
  for (const bx of [-3.0, -2.3, 2.3, 3.0]) {
    addWheelSet(rail, bx, -2.42, 0.26, 0.14);
    addWheelSet(rail, bx, -3.38, 0.26, 0.14);
  }
  // Cutaway 40-ft ISO HC container (back/roof/end walls opaque so pallets inside shine!)
  const contBack = new THREE.Mesh(new THREE.BoxGeometry(7.2, 1.88, 0.08), railBlue);
  contBack.position.set(0, 1.62, -3.72);
  const contRoof = new THREE.Mesh(new THREE.BoxGeometry(7.2, 0.08, 1.72), railBlue);
  contRoof.position.set(0, 2.54, -2.9);
  const contEndL = new THREE.Mesh(new THREE.BoxGeometry(0.08, 1.88, 1.72), railBlue);
  contEndL.position.set(-3.56, 1.62, -2.9);
  const contEndR = new THREE.Mesh(new THREE.BoxGeometry(0.08, 1.88, 1.72), railBlue);
  contEndR.position.set(3.56, 1.62, -2.9);
  rail.add(contBack, contRoof, contEndL, contEndR);
  // Double-stacked pallets inside 40' HC rail container
  for (let px = -2.8; px <= 2.8; px += 1.12) {
    rail.add(makePalletStack(px, 0.67, -2.9, 0.72));
    rail.add(makePalletStack(px, 1.48, -2.9, 0.72));
  }
  root.add(rail);

  // 2. logistics_semi_flatbed (middle lane Z = 0.0 m)
  const semi = new THREE.Group();
  semi.name = 'logistics_semi_flatbed';
  const trailerDeck = new THREE.Mesh(new THREE.BoxGeometry(6.9, 0.2, 1.85), steelDark);
  trailerDeck.position.set(-0.55, 0.68, 0);
  trailerDeck.castShadow = true;
  trailerDeck.receiveShadow = true;
  semi.add(trailerDeck);
  // Semi tractor cab
  const cabBody = new THREE.Mesh(new THREE.BoxGeometry(1.55, 1.65, 1.7), cabWhite);
  cabBody.position.set(3.55, 1.42, 0);
  cabBody.castShadow = true;
  const cabHood = new THREE.Mesh(new THREE.BoxGeometry(0.85, 0.92, 1.5), cabWhite);
  cabHood.position.set(4.55, 1.05, 0);
  const windshield = new THREE.Mesh(
    new THREE.BoxGeometry(0.08, 0.62, 1.46),
    new THREE.MeshStandardMaterial({ color: '#0F172A', roughness: 0.12, metalness: 0.9 }),
  );
  windshield.position.set(4.32, 1.78, 0);
  semi.add(cabBody, cabHood, windshield);
  for (const wx of [-3.2, -2.4, 2.75, 4.45]) {
    addWheelSet(semi, wx, 0.88, 0.34, 0.18);
    addWheelSet(semi, wx, -0.88, 0.34, 0.18);
  }
  // Flatbed pallet rows (31 spots SKU A / 60 pallets across 2 semis SKU A+B)
  for (let px = -3.35; px <= 2.15; px += 1.08) {
    semi.add(makePalletStack(px, 0.78, -0.44, 0.62));
    semi.add(makePalletStack(px, 0.78, 0.44, 0.62));
  }
  root.add(semi);

  // 3. logistics_pickup_truck (front lane Z = +2.85 m)
  const pickup = new THREE.Group();
  pickup.name = 'logistics_pickup_truck';
  const chassis = new THREE.Mesh(new THREE.BoxGeometry(3.7, 0.24, 1.42), steelDark);
  chassis.position.set(0, 0.56, 2.85);
  const bedFloor = new THREE.Mesh(new THREE.BoxGeometry(1.75, 0.1, 1.38), steelDark);
  bedFloor.position.set(-0.92, 0.72, 2.85);
  const bedSideL = new THREE.Mesh(new THREE.BoxGeometry(1.75, 0.42, 0.08), pickupGreen);
  bedSideL.position.set(-0.92, 0.92, 2.2);
  const bedSideR = new THREE.Mesh(new THREE.BoxGeometry(1.75, 0.42, 0.08), pickupGreen);
  bedSideR.position.set(-0.92, 0.92, 3.5);
  const pCab = new THREE.Mesh(new THREE.BoxGeometry(1.2, 1.15, 1.4), pickupGreen);
  pCab.position.set(0.55, 1.24, 2.85);
  pCab.castShadow = true;
  const pHood = new THREE.Mesh(new THREE.BoxGeometry(0.85, 0.66, 1.34), pickupGreen);
  pHood.position.set(1.52, 0.96, 2.85);
  const pGlass = new THREE.Mesh(
    new THREE.BoxGeometry(0.06, 0.48, 1.22),
    new THREE.MeshStandardMaterial({ color: '#0F172A', roughness: 0.14, metalness: 0.9 }),
  );
  pGlass.position.set(1.15, 1.46, 2.85);
  pickup.add(chassis, bedFloor, bedSideL, bedSideR, pCab, pHood, pGlass);
  for (const wx of [-1.05, 1.32]) {
    addWheelSet(pickup, wx, 2.18, 0.28, 0.16);
    addWheelSet(pickup, wx, 3.52, 0.28, 0.16);
  }
  root.add(pickup);

  // 4. logistics_transfer_pallet (animated hero pallet gliding Rail <-> Semi <-> Pickup!)
  const transfer = new THREE.Group();
  transfer.name = 'logistics_transfer_pallet';
  const tDeck = new THREE.Mesh(new THREE.BoxGeometry(1.04, 0.1, 0.88), woodMat);
  tDeck.position.y = 0.05;
  const tBlk = new THREE.Mesh(
    new THREE.BoxGeometry(0.98, 0.68, 0.82),
    new THREE.MeshStandardMaterial({
      color: '#CBD5E1',
      roughness: 0.68,
      metalness: 0.12,
      emissive: '#E69F00',
      emissiveIntensity: 0.32,
    }),
  );
  tBlk.position.y = 0.44;
  tBlk.castShadow = true;
  const tHalo = new THREE.Mesh(
    new THREE.BoxGeometry(1.08, 0.06, 0.92),
    new THREE.MeshStandardMaterial({
      color: '#F59E0B',
      emissive: '#F59E0B',
      emissiveIntensity: 0.95,
      roughness: 0.2,
    }),
  );
  tHalo.position.y = 0.81;
  transfer.add(tDeck, tBlk, tHalo);
  transfer.position.set(-0.92, 0.78, 2.85);
  root.add(transfer);

  return root;
}

interface LogNodeRecord {
  canonical: LogisticsNodeId;
  object: THREE.Object3D;
  materials: Array<{
    mat: THREE.MeshStandardMaterial;
    baseEmissive: THREE.Color;
    baseEmissiveIntensity: number;
  }>;
}

export function UniversalLogisticsStage({
  sceneState,
  logisticsGlb,
  hoveredNode,
  onHoverNode,
  anchorMapRef,
}: {
  sceneState: SceneState;
  logisticsGlb: THREE.Group | null;
  hoveredNode: string | null;
  onHoverNode: (info: LayerInspectInfo | null) => void;
  anchorMapRef: React.MutableRefObject<Record<string, THREE.Vector3>>;
}) {
  const { root, records, railPos, semiPos, pickupPos, transferObj } = useMemo(() => {
    const r = logisticsGlb ? logisticsGlb.clone(true) : buildProceduralUniversalLogistics();
    r.updateMatrixWorld(true);
    const recs: LogNodeRecord[] = [];
    const seen = new Set<THREE.Object3D>();
    const box = new THREE.Box3();
    const ctr = new THREE.Vector3();

    let rPos = new THREE.Vector3(0, 1.35, -2.9);
    let sPos = new THREE.Vector3(0, 1.15, 0);
    let pPos = new THREE.Vector3(-0.92, 1.12, 2.85);
    let tObj: THREE.Object3D | null = null;

    r.traverse((obj) => {
      const canonical = resolveLogisticsNodeName(obj);
      if (!canonical || seen.has(obj)) return;
      const parentC = obj.parent ? resolveLogisticsNodeName(obj.parent) : null;
      if (parentC === canonical) return;
      seen.add(obj);

      box.setFromObject(obj);
      if (!box.isEmpty()) {
        box.getCenter(ctr);
        if (canonical === 'logistics_rail_car') rPos = ctr.clone();
        if (canonical === 'logistics_semi_flatbed') sPos = ctr.clone();
        if (canonical === 'logistics_pickup_truck') pPos = ctr.clone();
      }
      if (canonical === 'logistics_transfer_pallet') tObj = obj;

      const mats: LogNodeRecord['materials'] = [];
      obj.traverse((child) => {
        if ((child as THREE.Mesh).isMesh) {
          const mesh = child as THREE.Mesh;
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
      recs.push({ canonical, object: obj, materials: mats });
    });

    return { root: r, records: recs, railPos: rPos, semiPos: sPos, pickupPos: pPos, transferObj: tObj };
  }, [logisticsGlb]);

  const guideRef = useRef<THREE.Line>(null);
  const focusWaypoints = useMemo(() => {
    const railDock = new THREE.Vector3(railPos.x - 0.1, railPos.y + 0.1, railPos.z + 1.05);
    const semiDock = new THREE.Vector3(semiPos.x - 0.3, semiPos.y + 0.1, semiPos.z + 0.45);
    const pickupDock = new THREE.Vector3(pickupPos.x - 0.65, pickupPos.y - 0.18, pickupPos.z);
    return { railDock, semiDock, pickupDock };
  }, [railPos, semiPos, pickupPos]);

  const guideLine = useMemo(() => {
    const pts = [
      focusWaypoints.railDock,
      new THREE.Vector3(focusWaypoints.railDock.x, Math.max(focusWaypoints.railDock.y, focusWaypoints.semiDock.y) + 1.05, (focusWaypoints.railDock.z + focusWaypoints.semiDock.z) * 0.5),
      focusWaypoints.semiDock,
      new THREE.Vector3(focusWaypoints.semiDock.x - 0.2, Math.max(focusWaypoints.semiDock.y, focusWaypoints.pickupDock.y) + 0.95, (focusWaypoints.semiDock.z + focusWaypoints.pickupDock.z) * 0.5),
      focusWaypoints.pickupDock,
    ];
    const curve = new THREE.QuadraticBezierCurve3(pts[0], pts[1], pts[2]);
    const curve2 = new THREE.QuadraticBezierCurve3(pts[2], pts[3], pts[4]);
    const sampled = [...curve.getPoints(18), ...curve2.getPoints(18)];
    return new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(sampled),
      new THREE.LineBasicMaterial({ color: '#F59E0B', transparent: true, opacity: 0.65 }),
    );
  }, [focusWaypoints]);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    const pulse = 0.55 + 0.45 * Math.sin(t * 4.0);
    const focus = sceneState.logistics_focus;
    const activeSet = new Set(sceneState.highlight_nodes);
    if (hoveredNode) activeSet.add(hoveredNode);
    if (focus === 'rail') activeSet.add('logistics_rail_car');
    if (focus === 'semi') activeSet.add('logistics_semi_flatbed');
    if (focus === 'pickup') activeSet.add('logistics_pickup_truck');

    for (const rec of records) {
      const isHov = hoveredNode === rec.canonical;
      const isHi = activeSet.has(rec.canonical);
      for (const e of rec.materials) {
        if (rec.canonical === 'logistics_transfer_pallet') {
          e.mat.emissive.set('#F59E0B');
          e.mat.emissiveIntensity = isHov ? 0.65 : 0.28 + 0.2 * pulse;
        } else if (isHov || isHi) {
          e.mat.emissive.set(LOGISTICS_EMISSIVE[rec.canonical]);
          e.mat.emissiveIntensity = isHov ? 0.36 : 0.14 + 0.1 * pulse;
        } else {
          e.mat.emissive.copy(e.baseEmissive);
          e.mat.emissiveIntensity = e.baseEmissiveIntensity;
        }
      }
    }

    // Animate transfer pallet cleanly sliding across Rail <-> Semi <-> Pickup (or parking at selected mode)
    if (transferObj) {
      const obj = transferObj as THREE.Object3D;
      const { railDock, semiDock, pickupDock } = focusWaypoints;
      if (focus === 'rail') {
        obj.position.lerp(railDock, 0.1);
      } else if (focus === 'semi') {
        obj.position.lerp(semiDock, 0.1);
      } else if (focus === 'pickup') {
        obj.position.lerp(pickupDock, 0.1);
      } else {
        // Intermodal Flow loop: Rail -> Semi -> Pickup -> Rail
        const phase = (t * 0.2) % 3;
        if (phase < 1) {
          const u = THREE.MathUtils.smoothstep(phase, 0, 1);
          obj.position.lerpVectors(railDock, semiDock, u);
          obj.position.y += Math.sin(u * Math.PI) * 1.1;
        } else if (phase < 2) {
          const u = THREE.MathUtils.smoothstep(phase - 1, 0, 1);
          obj.position.lerpVectors(semiDock, pickupDock, u);
          obj.position.y += Math.sin(u * Math.PI) * 0.95;
        } else {
          const u = THREE.MathUtils.smoothstep(phase - 2, 0, 1);
          obj.position.lerpVectors(pickupDock, railDock, u);
          obj.position.y += Math.sin(u * Math.PI) * 1.25;
        }
      }
      anchorMapRef.current.logistics_transfer_pallet = obj.position.clone().add(new THREE.Vector3(0, 0.5, 0));
    }

    anchorMapRef.current.logistics_rail_car = railPos.clone();
    anchorMapRef.current.logistics_semi_flatbed = semiPos.clone();
    anchorMapRef.current.logistics_pickup_truck = pickupPos.clone();

    if (guideRef.current) {
      guideRef.current.visible = true;
    }
  });

  const handleOver = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    const canonical = resolveLogisticsNodeName(e.object);
    if (canonical && LAYER_INSPECT_CATALOG[canonical]) {
      onHoverNode(LAYER_INSPECT_CATALOG[canonical]);
      document.body.style.cursor = 'pointer';
    }
  };

  const handleOut = () => {
    onHoverNode(null);
    document.body.style.cursor = 'auto';
  };

  return (
    <group onPointerOver={handleOver} onPointerOut={handleOut}>
      <primitive object={root} />
      <primitive object={guideLine} ref={guideRef} />
    </group>
  );
}
