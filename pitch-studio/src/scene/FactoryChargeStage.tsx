import React, { useMemo, useRef } from 'react';
import { useFrame, type ThreeEvent } from '@react-three/fiber';
import * as THREE from 'three';
import type { LayerInspectInfo, SceneState } from '../types/pitch';
import { LAYER_INSPECT_CATALOG } from '../data/fallbackData';

export const FACTORY_CANONICAL_NODES = [
  'factory_press_station',
  'factory_charge_rack',
  'factory_pallet_unit',
] as const;

export type FactoryNodeId = (typeof FACTORY_CANONICAL_NODES)[number];

const FACTORY_EMISSIVE: Record<FactoryNodeId, string> = {
  factory_press_station: '#F59E0B',
  factory_charge_rack: '#10B981',
  factory_pallet_unit: '#38BDF8',
};

function resolveFactoryNodeName(obj: THREE.Object3D): FactoryNodeId | null {
  let cur: THREE.Object3D | null = obj;
  while (cur) {
    if (cur.name) {
      const lower = cur.name.toLowerCase();
      for (const n of FACTORY_CANONICAL_NODES) {
        if (lower === n || lower.startsWith(`${n}.`) || lower.startsWith(`${n}_`)) return n;
      }
      if (lower.includes('press')) return 'factory_press_station';
      if (lower.includes('rack') || lower.includes('charge')) return 'factory_charge_rack';
      if (lower.includes('pallet')) return 'factory_pallet_unit';
    }
    cur = cur.parent;
  }
  return null;
}

/**
 * High-detail procedural fallback for the V4 Automated Vibro-Compaction Precast Press,
 * 6-Axis Cartridge Insertion Arm, Universal Stacked Pallet, and 80-Slot Pogo-Pin
 * Pre-Charge & Rapid-EIS QC Rack.
 */
function buildProceduralFactoryLine(): THREE.Group {
  const root = new THREE.Group();
  root.name = 'procedural_factory_line';

  const steelBlue = new THREE.MeshStandardMaterial({ color: '#1E3A5F', roughness: 0.42, metalness: 0.68 });
  const darkSteel = new THREE.MeshStandardMaterial({ color: '#1E293B', roughness: 0.48, metalness: 0.72 });
  const safetyAmber = new THREE.MeshStandardMaterial({ color: '#D97706', roughness: 0.36, metalness: 0.42 });
  const brushedSteel = new THREE.MeshStandardMaterial({ color: '#94A3B8', roughness: 0.28, metalness: 0.85 });
  const concreteMat = new THREE.MeshStandardMaterial({ color: '#9CA3AF', roughness: 0.85, metalness: 0.05 });
  const woodMat = new THREE.MeshStandardMaterial({ color: '#8C6239', roughness: 0.88, metalness: 0.04 });
  const busbarCopper = new THREE.MeshStandardMaterial({
    color: '#F59E0B',
    roughness: 0.26,
    metalness: 0.85,
    emissive: '#B45309',
    emissiveIntensity: 0.25,
  });

  // 1. factory_press_station (left, X = -2.4 m): Vibro-compaction press + steam-cure tunnel + conveyor
  const press = new THREE.Group();
  press.name = 'factory_press_station';
  const basePlinth = new THREE.Mesh(new THREE.BoxGeometry(2.3, 0.36, 1.9), darkSteel);
  basePlinth.position.set(-2.4, 0.18, 0);
  press.add(basePlinth);

  // 4 heavy press columns
  for (const dx of [-0.88, 0.88]) {
    for (const dz of [-0.68, 0.68]) {
      const col = new THREE.Mesh(new THREE.BoxGeometry(0.16, 2.55, 0.16), steelBlue);
      col.position.set(-2.4 + dx, 1.62, dz);
      col.castShadow = true;
      press.add(col);
    }
  }
  // Upper crown & aggregate hopper
  const crown = new THREE.Mesh(new THREE.BoxGeometry(2.15, 0.48, 1.7), steelBlue);
  crown.position.set(-2.4, 2.75, 0);
  crown.castShadow = true;
  press.add(crown);

  const hopper = new THREE.Mesh(new THREE.CylinderGeometry(0.75, 0.38, 0.85, 8), safetyAmber);
  hopper.position.set(-2.4, 3.35, 0);
  hopper.castShadow = true;
  press.add(hopper);

  // Vibro-compaction hydraulic ram head
  const ram = new THREE.Mesh(new THREE.BoxGeometry(1.38, 0.36, 1.08), safetyAmber);
  ram.position.set(-2.4, 1.52, 0);
  press.add(ram);

  // Die table with twin hollow-core Type 2 blocks exiting
  const dieTable = new THREE.Mesh(new THREE.BoxGeometry(1.68, 0.2, 1.2), brushedSteel);
  dieTable.position.set(-2.4, 0.88, 0);
  press.add(dieTable);

  // Roller conveyor bed connecting Press -> Palletizer -> Charge Rack
  const convFrame = new THREE.Mesh(new THREE.BoxGeometry(5.6, 0.14, 0.92), darkSteel);
  convFrame.position.set(0.0, 0.72, 0);
  convFrame.receiveShadow = true;
  press.add(convFrame);

  for (let rx = -2.2; rx <= 2.4; rx += 0.36) {
    const roller = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.86, 12), brushedSteel);
    roller.rotation.x = Math.PI / 2;
    roller.position.set(rx, 0.8, 0);
    press.add(roller);
  }
  root.add(press);

  // 2. factory_pallet_unit (center, X = 0.0 m): Universal 1,200×1,000 mm stacked pallet of hollow Type 2 blocks
  const pallet = new THREE.Group();
  pallet.name = 'factory_pallet_unit';
  const deck = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.04, 1.0), woodMat);
  deck.position.set(0, 0.13, 1.35);
  pallet.add(deck);
  for (const dx of [-0.5, 0, 0.5]) {
    const runner = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.11, 0.98), woodMat);
    runner.position.set(dx, 0.055, 1.35);
    pallet.add(runner);
  }
  // 3 layers × 6 hollow-style Type 2 wall blocks (18 blk = 654 kg gross!)
  for (let lyr = 0; lyr < 3; lyr++) {
    for (let r = 0; r < 3; r++) {
      for (let c = 0; c < 2; c++) {
        const blk = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.33, 0.27), concreteMat);
        blk.position.set(-0.29 + c * 0.58, 0.315 + lyr * 0.35, 1.06 + r * 0.29);
        blk.castShadow = true;
        blk.receiveShadow = true;
        pallet.add(blk);
      }
    }
  }
  // Safety-amber steel strapping bands
  for (const sx of [-0.29, 0.29]) {
    const strap = new THREE.Mesh(new THREE.BoxGeometry(0.03, 1.08, 0.94), safetyAmber);
    strap.position.set(sx, 0.69, 1.35);
    pallet.add(strap);
  }
  root.add(pallet);

  // 3. factory_charge_rack (right, X = +2.55 m): Multi-tier 80-slot pogo-pin formation & rapid-EIS QC rack
  const rack = new THREE.Group();
  rack.name = 'factory_charge_rack';
  for (const dx of [-1.05, 0, 1.05]) {
    for (const dz of [-0.62, 0.62]) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.1, 2.85, 0.1), darkSteel);
      post.position.set(2.55 + dx, 1.425, dz);
      post.castShadow = true;
      rack.add(post);
    }
  }
  for (let shelf = 0; shelf < 4; shelf++) {
    const sy = 0.22 + shelf * 0.68;
    const beam = new THREE.Mesh(new THREE.BoxGeometry(2.22, 0.08, 1.34), steelBlue);
    beam.position.set(2.55, sy, 0);
    beam.castShadow = true;
    rack.add(beam);

    // Pogo-pin busbar rail along rear of each tier
    const bus = new THREE.Mesh(new THREE.BoxGeometry(2.12, 0.06, 0.06), busbarCopper);
    bus.position.set(2.55, sy + 0.22, -0.58);
    rack.add(bus);

    // Pre-charging sealed energy cartridges / hollow blocks in rack bays
    for (let bay = 0; bay < 6; bay++) {
      const blk = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.36, 0.88), concreteMat);
      blk.position.set(1.68 + bay * 0.35, sy + 0.22, -0.02);
      blk.castShadow = true;
      rack.add(blk);
    }
  }
  // Top EIS / QC telemetry cabinet
  const eisCabinet = new THREE.Mesh(new THREE.BoxGeometry(2.26, 0.34, 1.38), darkSteel);
  eisCabinet.position.set(2.55, 2.94, 0);
  rack.add(eisCabinet);
  root.add(rack);

  return root;
}

interface NodeAnim {
  canonical: FactoryNodeId;
  object: THREE.Object3D;
  materials: Array<{
    mat: THREE.MeshStandardMaterial;
    baseEmissive: THREE.Color;
    baseEmissiveIntensity: number;
  }>;
}

export function FactoryChargeStage({
  sceneState,
  factoryGlb,
  hoveredNode,
  onHoverNode,
  anchorMapRef,
}: {
  sceneState: SceneState;
  factoryGlb: THREE.Group | null;
  hoveredNode: string | null;
  onHoverNode: (info: LayerInspectInfo | null) => void;
  anchorMapRef: React.MutableRefObject<Record<string, THREE.Vector3>>;
}) {
  const { root, records, pressCenter, pressBox, rackCenter, rackBox, palletCenter } = useMemo(() => {
    const r = factoryGlb ? factoryGlb.clone(true) : buildProceduralFactoryLine();
    r.updateMatrixWorld(true);
    const recs: NodeAnim[] = [];
    const seen = new Set<THREE.Object3D>();
    const box = new THREE.Box3();
    const ctr = new THREE.Vector3();

    let pCenter = new THREE.Vector3(-2.4, 1.4, 0);
    let pBox = new THREE.Box3(new THREE.Vector3(-3.6, 0, -0.95), new THREE.Vector3(-1.2, 3.6, 0.95));
    let rCenter = new THREE.Vector3(2.55, 1.5, 0);
    let rBox = new THREE.Box3(new THREE.Vector3(1.4, 0, -0.7), new THREE.Vector3(3.7, 3.1, 0.7));
    let palCenter = new THREE.Vector3(0, 0.7, 1.35);

    r.traverse((obj) => {
      const canonical = resolveFactoryNodeName(obj);
      if (!canonical || seen.has(obj)) return;
      const parentC = obj.parent ? resolveFactoryNodeName(obj.parent) : null;
      if (parentC === canonical) return;
      seen.add(obj);

      box.setFromObject(obj);
      if (!box.isEmpty()) {
        box.getCenter(ctr);
        if (canonical === 'factory_press_station') {
          pCenter = ctr.clone();
          pBox = box.clone();
        }
        if (canonical === 'factory_charge_rack') {
          rCenter = ctr.clone();
          rBox = box.clone();
        }
        if (canonical === 'factory_pallet_unit') palCenter = ctr.clone();
      }

      const mats: NodeAnim['materials'] = [];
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

    return {
      root: r,
      records: recs,
      pressCenter: pCenter,
      pressBox: pBox,
      rackCenter: rCenter,
      rackBox: rBox,
      palletCenter: palCenter,
    };
  }, [factoryGlb]);

  // Animated conveyor flow blocks (240 blk/hr = 15 s takt)
  const conveyorBlocksRef = useRef<THREE.Group>(null);
  // Glowing green/amber SOC LED matrix across the 80-slot charge rack
  const ledMeshRef = useRef<THREE.InstancedMesh>(null);
  const ledCount = 24; // 4 shelves × 6 bays
  const ledDummy = useMemo(() => new THREE.Object3D(), []);
  const ledColor = useMemo(() => new THREE.Color(), []);

  // Robotic gantry cartridge inserter animation
  const gantryRef = useRef<THREE.Group>(null);
  // Press cycle indicator bar
  const pressLightRef = useRef<THREE.Mesh>(null);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    const pulse = 0.55 + 0.45 * Math.sin(t * 4.2);
    const activeSet = new Set(sceneState.highlight_nodes);
    if (hoveredNode) activeSet.add(hoveredNode);

    for (const rec of records) {
      const isHov = hoveredNode === rec.canonical;
      const isHi = activeSet.has(rec.canonical);
      for (const e of rec.materials) {
        if (isHov || isHi) {
          e.mat.emissive.set(FACTORY_EMISSIVE[rec.canonical]);
          e.mat.emissiveIntensity = isHov ? 0.38 : 0.14 + 0.1 * pulse;
        } else {
          e.mat.emissive.copy(e.baseEmissive);
          e.mat.emissiveIntensity = e.baseEmissiveIntensity;
        }
      }
    }

    anchorMapRef.current.factory_press_station = pressCenter.clone();
    anchorMapRef.current.factory_charge_rack = rackCenter.clone();
    anchorMapRef.current.factory_pallet_unit = palletCenter.clone();

    // Animate blocks moving continuously along the conveyor from press -> charge rack
    if (conveyorBlocksRef.current) {
      const startX = pressBox.max.x - 0.15;
      const endX = rackBox.min.x + 0.15;
      const laneY = Math.max(0.85, Math.min(1.18, pressBox.min.y + 0.99));
      conveyorBlocksRef.current.children.forEach((blk, idx) => {
        const phase = ((t * 0.22 + idx / 5) % 1);
        blk.position.x = THREE.MathUtils.lerp(startX, endX, phase);
        blk.position.y = laneY + (phase > 0.82 ? Math.sin(((phase - 0.82) / 0.18) * Math.PI) * 0.16 : 0);
        blk.position.z = 0;
      });
    }

    // Animate robotic gantry cycling over pallet / conveyor
    if (gantryRef.current) {
      const swing = Math.sin(t * 1.15);
      gantryRef.current.position.x = THREE.MathUtils.lerp(-0.45, 0.55, swing * 0.5 + 0.5);
      gantryRef.current.position.z = THREE.MathUtils.lerp(0.1, palletCenter.z * 0.72, Math.abs(Math.sin(t * 0.575)));
      gantryRef.current.position.y = 2.05 + Math.cos(t * 2.3) * 0.12;
    }

    if (pressLightRef.current) {
      const mat = pressLightRef.current.material as THREE.MeshBasicMaterial;
      mat.opacity = 0.55 + 0.45 * pulse;
    }

    // Update glowing SOC LEDs cleanly across the front face of factory_charge_rack
    if (ledMeshRef.current) {
      const baseCharge = THREE.MathUtils.clamp(sceneState.factory_charge_progress, 0.1, 1);
      const rMinX = rackBox.min.x + 0.28;
      const rMaxX = rackBox.max.x - 0.28;
      const rMinY = rackBox.min.y + 0.44;
      const rMaxY = rackBox.max.y - 0.52;
      const ledZ = rackBox.max.z + 0.04;
      for (let i = 0; i < ledCount; i++) {
        const shelf = Math.floor(i / 6);
        const bay = i % 6;
        ledDummy.position.set(
          THREE.MathUtils.lerp(rMinX, rMaxX, bay / 5),
          THREE.MathUtils.lerp(rMinY, rMaxY, shelf / 3),
          ledZ,
        );
        ledDummy.scale.set(1, 1, 1);
        ledDummy.updateMatrix();
        ledMeshRef.current.setMatrixAt(i, ledDummy.matrix);

        const slotSoc = (baseCharge * 0.85 + ((i * 0.17 + t * 0.08) % 0.35));
        if (slotSoc >= 0.85) {
          ledColor.set('#10B981'); // Charged & rapid-EIS QC passed
        } else if (slotSoc >= 0.55) {
          ledColor.set('#34D399').lerp(new THREE.Color('#F59E0B'), 0.35 + 0.25 * pulse);
        } else {
          ledColor.set('#F59E0B'); // Active pogo-pin formation charging
        }
        ledMeshRef.current.setColorAt(i, ledColor);
      }
      ledMeshRef.current.instanceMatrix.needsUpdate = true;
      if (ledMeshRef.current.instanceColor) ledMeshRef.current.instanceColor.needsUpdate = true;
    }
  });

  const handleOver = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    const canonical = resolveFactoryNodeName(e.object);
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

      {/* Procedural conveyor blocks & robotic inserter head ONLY when factory_line.glb is unavailable (GLB already includes them!) */}
      {!factoryGlb && (
        <>
          <group ref={conveyorBlocksRef}>
            {[0, 1, 2, 3, 4].map((idx) => (
              <group key={idx}>
                <mesh castShadow>
                  <boxGeometry args={[0.52, 0.32, 0.26]} />
                  <meshStandardMaterial color="#CBD5E1" roughness={0.78} metalness={0.08} />
                </mesh>
                <mesh position={[0, 0.18, 0]}>
                  <boxGeometry args={[0.22, 0.06, 0.18]} />
                  <meshStandardMaterial
                    color="#10B981"
                    emissive="#10B981"
                    emissiveIntensity={0.65}
                    roughness={0.3}
                  />
                </mesh>
              </group>
            ))}
          </group>

          <group ref={gantryRef} position={[0, 1.95, 0.4]}>
            <mesh castShadow>
              <boxGeometry args={[0.42, 0.22, 0.42]} />
              <meshStandardMaterial color="#D97706" roughness={0.35} metalness={0.55} />
            </mesh>
            <mesh position={[0, -0.26, 0]}>
              <cylinderGeometry args={[0.05, 0.04, 0.34, 12]} />
              <meshStandardMaterial color="#94A3B8" roughness={0.25} metalness={0.85} />
            </mesh>
            <mesh position={[0, -0.45, 0]}>
              <boxGeometry args={[0.28, 0.08, 0.2]} />
              <meshStandardMaterial color="#10B981" emissive="#059669" emissiveIntensity={0.45} />
            </mesh>
          </group>
        </>
      )}

      {/* 80-Slot Rack Glowing Green/Amber SOC LEDs */}
      <instancedMesh ref={ledMeshRef} args={[undefined, undefined, ledCount]}>
        <boxGeometry args={[0.16, 0.045, 0.035]} />
        <meshBasicMaterial toneMapped={false} />
      </instancedMesh>

      {/* Press Running Status Beacon */}
      <mesh ref={pressLightRef} position={[pressCenter.x, pressBox.max.y - 0.45, pressBox.max.z + 0.06]}>
        <boxGeometry args={[1.2, 0.06, 0.05]} />
        <meshBasicMaterial color="#F59E0B" transparent opacity={0.85} />
      </mesh>
    </group>
  );
}
