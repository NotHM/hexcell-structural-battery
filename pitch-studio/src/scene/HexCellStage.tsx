import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree, type ThreeEvent } from '@react-three/fiber';
import { ContactShadows, Environment, Lightformer, OrbitControls } from '@react-three/drei';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import type {
  CameraPose,
  CatalogBlockNodeId,
  ChemistryId,
  HotspotDefinition,
  LayerInspectInfo,
  ProjectedHotspot,
  SceneMode,
  SceneState,
  TileMetrics,
  Toolpath3DCP,
} from '../types/pitch';
import { LAYER_INSPECT_CATALOG } from '../data/fallbackData';
import {
  compileToolpath,
  createHexPrismGeometry,
  createHexRingGeometry,
  generateHexFlowerPositions,
  generateHexPatioPositions,
  sampleToolpath,
  type CompiledToolpath,
} from './HexGeometryUtils';
import {
  LegoHome3LevelAssembly,
  ShippingPalletAssembly,
  TileAirflowParticles,
} from './LegoHomeStage';
import { BlockCatalogAssembly } from './BlockCatalogStage';
import { FactoryChargeStage } from './FactoryChargeStage';
import { UniversalLogisticsStage } from './UniversalLogisticsStage';

// Singleton GLTF+Draco loader pointing at local offline /draco/ WASM decoders
let sharedLoader: GLTFLoader | null = null;
const glbCache = new Map<string, THREE.Group | null>();
const glbPending = new Map<string, Promise<THREE.Group | null>>();

function getGltfLoader(): GLTFLoader {
  if (!sharedLoader) {
    const draco = new DRACOLoader();
    draco.setDecoderPath('./draco/');
    sharedLoader = new GLTFLoader();
    sharedLoader.setDRACOLoader(draco);
  }
  return sharedLoader;
}

function loadGlbResilient(url: string): Promise<THREE.Group | null> {
  if (glbCache.has(url)) {
    return Promise.resolve(glbCache.get(url) ?? null);
  }
  const existing = glbPending.get(url);
  if (existing) return existing;

  const promise = new Promise<THREE.Group | null>((resolve) => {
    const loader = getGltfLoader();
    loader.load(
      url,
      (gltf) => {
        gltf.scene.traverse((obj) => {
          if ((obj as THREE.Mesh).isMesh) {
            const mesh = obj as THREE.Mesh;
            mesh.castShadow = true;
            mesh.receiveShadow = true;
          }
        });
        glbCache.set(url, gltf.scene);
        resolve(gltf.scene);
      },
      undefined,
      () => {
        // Asset not built yet or missing -> graceful procedural fallback
        glbCache.set(url, null);
        resolve(null);
      },
    );
  });

  glbPending.set(url, promise);
  return promise;
}

function useResilientGLB(url: string): THREE.Group | null {
  const [scene, setScene] = useState<THREE.Group | null>(() => glbCache.get(url) ?? null);

  useEffect(() => {
    let active = true;
    loadGlbResilient(url).then((loaded) => {
      if (active) setScene(loaded);
    });
    return () => {
      active = false;
    };
  }, [url]);

  return scene;
}

const NODE_EXPLODE_Y: Record<string, number> = {
  tile_base: 0.0,
  tile_epdm_gasket: 0.025,
  tile_walls: 0.044,
  tile_cf_anode: 0.088,
  tile_cf_anode_interdig: 0.092,
  tile_isolation_rings: 0.118,
  tile_electrolyte: 0.14,
  tile_cf_cathode: 0.184,
  tile_cf_cathode_interdig: 0.175,
  busbar_pos: 0.068,
  busbar_neg: 0.068,
  busbar_bridge: 0.096,
  tile_wear_cap: 0.236,
  tile_airflow_diverter: 0.268,
  mold_shell: 0.0,
  mold_jig: 0.135,
  curb_housing: 0.0,
  curb_electronics: 0.065,
};

const RADIAL_FLARE_NODES = new Set(['busbar_pos', 'busbar_neg', 'busbar_bridge', 'tile_epdm_gasket']);

const NODE_EMISSIVE_COLORS: Record<string, string> = {
  tile_cf_cathode: '#E69F00',
  tile_cf_cathode_interdig: '#E69F00',
  tile_cf_anode: '#56B4E9',
  tile_cf_anode_interdig: '#56B4E9',
  tile_electrolyte: '#009E73',
  tile_isolation_rings: '#F0E442',
  tile_epdm_gasket: '#38BDF8',
  tile_airflow_diverter: '#38BDF8',
  busbar_pos: '#E69F00',
  busbar_neg: '#56B4E9',
  busbar_bridge: '#F59E0B',
  tile_wear_cap: '#93C5FD',
  tile_base: '#94A3B8',
  nozzle_head: '#E69F00',
  mold_shell: '#38BDF8',
  mold_jig: '#009E73',
  curb_housing: '#56B4E9',
  curb_electronics: '#009E73',
};

const CANONICAL_NODE_NAMES = Object.keys(NODE_EXPLODE_Y).sort((a, b) => b.length - a.length);

function resolveCanonicalNodeName(obj: THREE.Object3D): string | null {
  let cur: THREE.Object3D | null = obj;
  while (cur) {
    if (cur.name) {
      const lower = cur.name.toLowerCase();
      for (const canonical of CANONICAL_NODE_NAMES) {
        if (lower === canonical || lower.startsWith(`${canonical}.`) || lower.startsWith(`${canonical}_`)) {
          return canonical;
        }
      }
      if (lower.includes('nozzle')) return 'nozzle_head';
      if (lower.includes('diverter')) return 'tile_airflow_diverter';
      if (lower.includes('curb_bms') || lower.includes('curb_housing')) return 'curb_housing';
    }
    cur = cur.parent;
  }
  return null;
}

interface NodeAnimRecord {
  canonical: string;
  object: THREE.Object3D;
  basePos: THREE.Vector3;
  baseRotY: number;
  baseScale: THREE.Vector3;
  materials: Array<{ mat: THREE.MeshStandardMaterial; baseEmissive: THREE.Color; baseEmissiveIntensity: number }>;
}

/**
 * Procedural fallback hero tile using exact canonical node names and dimensions
 * (300 mm flat-to-flat x 60 mm high), including plumber quarter-turn airflow diverter!
 */
function buildProceduralHeroTile(interdigitated: boolean): THREE.Group {
  const root = new THREE.Group();
  root.name = interdigitated ? 'procedural_hex_interdigitated' : 'procedural_hex_hero';

  const makeMesh = (name: string, geom: THREE.BufferGeometry, matProps: THREE.MeshStandardMaterialParameters, y = 0) => {
    const mat = new THREE.MeshStandardMaterial({ ...matProps, side: THREE.DoubleSide });
    const mesh = new THREE.Mesh(geom, mat);
    mesh.name = name;
    mesh.position.y = y;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    root.add(mesh);
    return mesh;
  };

  makeMesh('tile_base', createHexPrismGeometry(0.3, 0.01, 0.0012), { color: '#6E7379', roughness: 0.88, metalness: 0.04 }, 0);
  makeMesh('tile_walls', createHexRingGeometry(0.3, 0.252, 0.038), { color: '#94989B', roughness: 0.85, metalness: 0.05 }, 0.01);
  makeMesh('tile_epdm_gasket', createHexRingGeometry(0.303, 0.296, 0.006), { color: '#181C22', roughness: 0.82, metalness: 0.08 }, 0.014);
  makeMesh('tile_isolation_rings', createHexRingGeometry(0.252, 0.242, 0.032), { color: '#D97706', roughness: 0.45, metalness: 0.1 }, 0.013);
  makeMesh('tile_electrolyte', createHexPrismGeometry(0.24, 0.016, 0.0005), { color: '#47505A', roughness: 0.9, metalness: 0.06 }, 0.021);
  makeMesh(
    interdigitated ? 'tile_cf_anode_interdig' : 'tile_cf_anode',
    createHexPrismGeometry(0.236, 0.004, 0.0004),
    { color: '#1D2430', roughness: 0.42, metalness: 0.45 },
    0.015,
  );
  makeMesh(
    interdigitated ? 'tile_cf_cathode_interdig' : 'tile_cf_cathode',
    createHexPrismGeometry(0.236, 0.004, 0.0004),
    { color: '#A5B2C5', roughness: 0.3, metalness: 0.8 },
    0.039,
  );
  makeMesh('tile_wear_cap', createHexPrismGeometry(0.3, 0.012, 0.002), { color: '#A2A6A8', roughness: 0.82, metalness: 0.04 }, 0.048);

  // Plumber-accessible quarter-turn airflow diverter manifold port & vane
  const diverterGrp = new THREE.Group();
  diverterGrp.name = 'tile_airflow_diverter';
  diverterGrp.position.set(0.085, 0.012, 0.085);
  const brassMat = new THREE.MeshStandardMaterial({ color: '#D4A346', roughness: 0.28, metalness: 0.88 });
  const port = new THREE.Mesh(new THREE.CylinderGeometry(0.019, 0.019, 0.016, 18), brassMat);
  const vane = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.008, 0.005), brassMat);
  vane.position.y = 0.009;
  diverterGrp.add(port, vane);
  root.add(diverterGrp);

  // 6 alternating poka-yoke edge busbars
  const posGroup = new THREE.Group();
  posGroup.name = 'busbar_pos';
  const negGroup = new THREE.Group();
  negGroup.name = 'busbar_neg';
  const bridgeGroup = new THREE.Group();
  bridgeGroup.name = 'busbar_bridge';

  const barGeom = new THREE.BoxGeometry(0.034, 0.016, 0.012);
  const posMat = new THREE.MeshStandardMaterial({ color: '#D8DEE6', roughness: 0.24, metalness: 0.92, emissive: '#E69F00', emissiveIntensity: 0.14 });
  const negMat = new THREE.MeshStandardMaterial({ color: '#C6D1DE', roughness: 0.26, metalness: 0.9, emissive: '#56B4E9', emissiveIntensity: 0.14 });
  const bridgeMat = new THREE.MeshStandardMaterial({ color: '#F59E0B', roughness: 0.35, metalness: 0.72 });

  for (let i = 0; i < 6; i++) {
    const angle = (i * Math.PI) / 3 + Math.PI / 6;
    const dist = 0.151;
    const bar = new THREE.Mesh(barGeom, i % 2 === 0 ? posMat : negMat);
    bar.position.set(Math.cos(angle) * dist, 0.03, Math.sin(angle) * dist);
    bar.rotation.y = -angle + Math.PI / 2;
    if (i % 2 === 0) posGroup.add(bar);
    else negGroup.add(bar);

    if (i === 0 || i === 2) {
      const clip = new THREE.Mesh(new THREE.BoxGeometry(0.022, 0.008, 0.024), bridgeMat);
      clip.position.set(Math.cos(angle) * (dist + 0.006), 0.042, Math.sin(angle) * (dist + 0.006));
      clip.rotation.y = -angle + Math.PI / 2;
      bridgeGroup.add(clip);
    }
  }
  root.add(posGroup, negGroup, bridgeGroup);
  return root;
}

function buildProceduralNozzle(): THREE.Group {
  const g = new THREE.Group();
  g.name = 'nozzle_head';
  const steelMat = new THREE.MeshStandardMaterial({ color: '#D0D6DE', roughness: 0.25, metalness: 0.9 });
  const accentMat = new THREE.MeshStandardMaterial({ color: '#E69F00', roughness: 0.35, metalness: 0.45 });
  const tip = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.006, 0.035, 20), steelMat);
  tip.position.y = 0.0175;
  const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.018, 0.095, 24), steelMat);
  barrel.position.y = 0.082;
  const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, 0.018, 24), accentMat);
  collar.position.y = 0.052;
  const cfGuide = new THREE.Mesh(new THREE.CylinderGeometry(0.003, 0.003, 0.07, 12), accentMat);
  cfGuide.position.set(0.022, 0.035, 0);
  cfGuide.rotation.z = 0.36;
  g.add(tip, barrel, collar, cfGuide);
  return g;
}

function buildProceduralMoldKit(): THREE.Group {
  const root = new THREE.Group();
  const shell = new THREE.Mesh(
    createHexRingGeometry(0.34, 0.302, 0.07),
    new THREE.MeshStandardMaterial({ color: '#0284C7', roughness: 0.42, metalness: 0.12, side: THREE.DoubleSide }),
  );
  shell.name = 'mold_shell';
  shell.castShadow = true;
  shell.receiveShadow = true;

  const jig = new THREE.Mesh(
    createHexRingGeometry(0.285, 0.245, 0.012),
    new THREE.MeshStandardMaterial({ color: '#009E73', roughness: 0.38, metalness: 0.15, side: THREE.DoubleSide }),
  );
  jig.name = 'mold_jig';
  jig.position.y = 0.068;
  jig.castShadow = true;

  root.add(shell, jig);
  return root;
}

function buildProceduralCurbBms(): THREE.Group {
  const root = new THREE.Group();
  const housing = new THREE.Mesh(
    new THREE.BoxGeometry(0.36, 0.09, 0.14),
    new THREE.MeshStandardMaterial({ color: '#64748B', roughness: 0.78, metalness: 0.15 }),
  );
  housing.name = 'curb_housing';
  housing.position.y = 0.045;
  housing.castShadow = true;
  housing.receiveShadow = true;

  const elec = new THREE.Mesh(
    new THREE.BoxGeometry(0.26, 0.024, 0.085),
    new THREE.MeshStandardMaterial({
      color: '#0F172A',
      roughness: 0.3,
      metalness: 0.75,
      emissive: '#009E73',
      emissiveIntensity: 0.45,
    }),
  );
  elec.name = 'curb_electronics';
  elec.position.y = 0.092;
  root.add(housing, elec);
  return root;
}

/**
 * Animated ion-flow particle system migrating through the cement electrolyte
 * between anode and cathode during charge/discharge visualization.
 */
function IonFlowParticles({
  intensity,
  explode,
  chemistry,
  visible,
}: {
  intensity: number;
  explode: number;
  chemistry: ChemistryId;
  visible: boolean;
}) {
  const pointsRef = useRef<THREE.Points>(null);
  const count = 180;

  const { positions, seeds } = useMemo(() => {
    const pos = new Float32Array(count * 3);
    const s = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const angle = ((i * 137.508) % 360) * (Math.PI / 180);
      const rad = 0.015 + Math.sqrt((i + 0.5) / count) * 0.105;
      pos[i * 3] = Math.cos(angle) * rad;
      pos[i * 3 + 1] = 0.02 + ((i * 0.17) % 1) * 0.024;
      pos[i * 3 + 2] = Math.sin(angle) * rad;
      s[i * 3] = angle;
      s[i * 3 + 1] = rad;
      s[i * 3 + 2] = (i % 29) / 29;
    }
    return { positions: pos, seeds: s };
  }, []);

  useFrame(({ clock }) => {
    if (!pointsRef.current || !visible || intensity <= 0.02) return;
    const t = clock.getElapsedTime();
    const speed = chemistry === 'mit_ec3' ? 0.95 : chemistry === 'interdigitated_3dcp' ? 0.65 : 0.42;
    const minY = 0.015 + explode * 0.088;
    const maxY = 0.044 + explode * 0.184;
    const span = Math.max(0.02, maxY - minY);

    const attr = pointsRef.current.geometry.getAttribute('position') as THREE.BufferAttribute;
    const arr = attr.array as Float32Array;
    for (let i = 0; i < count; i++) {
      const phase = (seeds[i * 3 + 2] + t * speed) % 1;
      const angle = seeds[i * 3] + Math.sin(t * 1.4 + i) * 0.06;
      const rad = seeds[i * 3 + 1];
      arr[i * 3] = Math.cos(angle) * rad;
      arr[i * 3 + 1] = minY + phase * span;
      arr[i * 3 + 2] = Math.sin(angle) * rad;
    }
    attr.needsUpdate = true;
  });

  if (!visible || intensity <= 0.02) return null;

  const color = chemistry === 'mit_ec3' ? '#56B4E9' : chemistry === 'interdigitated_3dcp' ? '#F0E442' : '#00D09C';

  return (
    <points ref={pointsRef}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <pointsMaterial
        color={color}
        size={0.0085}
        transparent
        opacity={Math.min(0.95, 0.25 + intensity * 0.7)}
        blending={THREE.AdditiveBlending}
        depthWrite={false}
        sizeAttenuation
      />
    </points>
  );
}

/**
 * Interactive Single Hero Tile + Plumber Quarter-Turn Airflow Diverter + Act 3 Live 3DCP Print Animator + Mold Kit.
 */
function HeroTileAssembly({
  sceneState,
  heroGlb,
  interdigGlb,
  nozzleGlb,
  moldGlb,
  compiledToolpath,
  hoveredNode,
  onHoverNode,
  anchorMapRef,
  thicknessScale,
}: {
  sceneState: SceneState;
  heroGlb: THREE.Group | null;
  interdigGlb: THREE.Group | null;
  nozzleGlb: THREE.Group | null;
  moldGlb: THREE.Group | null;
  compiledToolpath: CompiledToolpath;
  hoveredNode: string | null;
  onHoverNode: (info: LayerInspectInfo | null) => void;
  anchorMapRef: React.MutableRefObject<Record<string, THREE.Vector3>>;
  thicknessScale: number;
}) {
  const isMold = sceneState.mode === 'mold_kit';
  const isPrinting = sceneState.mode === 'printing_3dcp';
  const useInterdig = sceneState.chemistry === 'interdigitated_3dcp';

  const cutawayPlane = useMemo(() => new THREE.Plane(new THREE.Vector3(-0.866, 0, -0.5).normalize(), 0.25), []);
  const printClipPlane = useMemo(() => new THREE.Plane(new THREE.Vector3(0, -1, 0), 0.1), []);

  // Clone loaded GLB (or build procedural fallback) and index canonical named nodes
  const { tileRoot, nodeRecords } = useMemo(() => {
    const source = useInterdig ? interdigGlb ?? heroGlb : heroGlb;
    const root = source ? source.clone(true) : buildProceduralHeroTile(useInterdig);
    root.updateMatrixWorld(true);
    const records: NodeAnimRecord[] = [];
    const seenObjects = new Set<THREE.Object3D>();
    const bbox = new THREE.Box3();
    const bcenter = new THREE.Vector3();

    root.traverse((obj) => {
      const canonical = resolveCanonicalNodeName(obj);
      if (canonical && !seenObjects.has(obj)) {
        const parentCanonical = obj.parent ? resolveCanonicalNodeName(obj.parent) : null;
        if (parentCanonical !== canonical) {
          seenObjects.add(obj);

          // Center tile_airflow_diverter locally around its manifold port so quarter-turn rotation spins cleanly in place!
          if (canonical === 'tile_airflow_diverter') {
            bbox.setFromObject(obj);
            if (!bbox.isEmpty()) {
              bbox.getCenter(bcenter);
              const offset = bcenter.clone().sub(obj.position);
              if (offset.length() > 0.008) {
                obj.position.copy(bcenter);
                obj.traverse((child) => {
                  if ((child as THREE.Mesh).isMesh) {
                    const mesh = child as THREE.Mesh;
                    mesh.geometry = mesh.geometry.clone();
                    mesh.geometry.translate(-offset.x, -offset.y, -offset.z);
                  }
                });
              }
            }
          }

          const mats: NodeAnimRecord['materials'] = [];
          obj.traverse((child) => {
            if ((child as THREE.Mesh).isMesh) {
              const mesh = child as THREE.Mesh;
              const rawMats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
              const clonedMats = rawMats.map((m) => {
                const cloned = m.clone() as THREE.MeshStandardMaterial;
                if (cloned.isMeshStandardMaterial) {
                  cloned.clipShadows = true;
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
            baseRotY: obj.rotation.y,
            baseScale: obj.scale.clone(),
            materials: mats,
          });
        }
      }
    });

    return { tileRoot: root, nodeRecords: records };
  }, [heroGlb, interdigGlb, useInterdig]);

  const { moldRoot, moldRecords } = useMemo(() => {
    const root = moldGlb ? moldGlb.clone(true) : buildProceduralMoldKit();
    const records: NodeAnimRecord[] = [];
    const seen = new Set<THREE.Object3D>();
    root.traverse((obj) => {
      const canonical = resolveCanonicalNodeName(obj);
      if (canonical && !seen.has(obj)) {
        const parentCanonical = obj.parent ? resolveCanonicalNodeName(obj.parent) : null;
        if (parentCanonical !== canonical) {
          seen.add(obj);
          const mats: NodeAnimRecord['materials'] = [];
          obj.traverse((child) => {
            if ((child as THREE.Mesh).isMesh) {
              const mesh = child as THREE.Mesh;
              const m = (mesh.material as THREE.MeshStandardMaterial).clone();
              mesh.material = m;
              if (m.isMeshStandardMaterial) {
                mats.push({
                  mat: m,
                  baseEmissive: m.emissive ? m.emissive.clone() : new THREE.Color('#000000'),
                  baseEmissiveIntensity: m.emissiveIntensity ?? 0,
                });
              }
            }
          });
          records.push({
            canonical,
            object: obj,
            basePos: obj.position.clone(),
            baseRotY: obj.rotation.y,
            baseScale: obj.scale.clone(),
            materials: mats,
          });
        }
      }
    });
    return { moldRoot: root, moldRecords: records };
  }, [moldGlb]);

  const nozzleRoot = useMemo(() => {
    return nozzleGlb ? nozzleGlb.clone(true) : buildProceduralNozzle();
  }, [nozzleGlb]);

  const nozzleGroupRef = useRef<THREE.Group>(null);
  const cfLinesRef = useRef<THREE.LineSegments>(null);
  const mortarLinesRef = useRef<THREE.LineSegments>(null);
  const nozzleGlowRef = useRef<THREE.Mesh>(null);
  const lastPrintProgressRef = useRef(-1);
  const tempBox = useMemo(() => new THREE.Box3(), []);
  const tempCenter = useMemo(() => new THREE.Vector3(), []);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    const pulse = 0.55 + 0.45 * Math.sin(t * 4.5);
    const activeHighlightSet = new Set(sceneState.highlight_nodes);
    if (hoveredNode) activeHighlightSet.add(hoveredNode);

    const printSample = isPrinting
      ? sampleToolpath(compiledToolpath, sceneState.print_progress)
      : null;

    const activePlanes: THREE.Plane[] = [];
    if (!isMold && sceneState.cutaway > 0.01) {
      cutawayPlane.constant = THREE.MathUtils.lerp(0.175, -0.01, sceneState.cutaway);
      activePlanes.push(cutawayPlane);
    }
    if (isPrinting && printSample && sceneState.print_progress < 0.995) {
      printClipPlane.constant = printSample.revealYM;
      activePlanes.push(printClipPlane);
    }

    // Quarter-turn target angle for plumber-accessible tile_airflow_diverter
    const diverterTargetAngle =
      sceneState.diverter_mode === 'cool_floor_blocks'
        ? Math.PI * 0.5
        : sceneState.diverter_mode === 'bypass'
          ? -Math.PI * 0.25
          : 0;

    if (!isMold) {
      for (const rec of nodeRecords) {
        const yTarget = rec.basePos.y + (NODE_EXPLODE_Y[rec.canonical] ?? 0) * sceneState.explode;
        rec.object.position.y = THREE.MathUtils.lerp(rec.object.position.y, yTarget, 0.18);

        if (rec.canonical === 'tile_airflow_diverter') {
          rec.object.rotation.y = THREE.MathUtils.lerp(
            rec.object.rotation.y,
            rec.baseRotY + diverterTargetAngle,
            0.16,
          );
        }

        if (RADIAL_FLARE_NODES.has(rec.canonical)) {
          const flare = 1 + 0.13 * sceneState.explode;
          rec.object.scale.set(
            THREE.MathUtils.lerp(rec.object.scale.x, rec.baseScale.x * flare, 0.18),
            rec.baseScale.y,
            THREE.MathUtils.lerp(rec.object.scale.z, rec.baseScale.z * flare, 0.18),
          );
        }

        const isHighlighted = activeHighlightSet.has(rec.canonical);
        const isHovered = hoveredNode === rec.canonical;
        const isBusbarGlow =
          (rec.canonical === 'busbar_pos' || rec.canonical === 'busbar_neg' || rec.canonical === 'busbar_bridge') &&
          sceneState.glow_seams > 0.25;

        for (const entry of rec.materials) {
          entry.mat.clippingPlanes = activePlanes;
          entry.mat.side = activePlanes.length > 0 ? THREE.DoubleSide : THREE.FrontSide;
          if (rec.canonical === 'tile_airflow_diverter') {
            const hex =
              sceneState.diverter_mode === 'heat_floor'
                ? '#F59E0B'
                : sceneState.diverter_mode === 'cool_floor_blocks'
                  ? '#38BDF8'
                  : '#10B981';
            entry.mat.emissive.set(hex);
            entry.mat.emissiveIntensity = isHovered ? 0.68 : isHighlighted ? 0.35 + 0.25 * pulse : 0.22;
          } else if (isHovered || isHighlighted) {
            const hex = NODE_EMISSIVE_COLORS[rec.canonical] ?? '#56B4E9';
            entry.mat.emissive.set(hex);
            entry.mat.emissiveIntensity = isHovered ? 0.58 : 0.24 + 0.22 * pulse;
          } else if (isBusbarGlow) {
            const hex = rec.canonical === 'busbar_neg' ? '#56B4E9' : '#E69F00';
            entry.mat.emissive.set(hex);
            entry.mat.emissiveIntensity = 0.12 + 0.24 * sceneState.glow_seams * pulse;
          } else {
            entry.mat.emissive.copy(entry.baseEmissive);
            entry.mat.emissiveIntensity = entry.baseEmissiveIntensity;
          }
        }

        tempBox.setFromObject(rec.object);
        if (!tempBox.isEmpty()) {
          tempBox.getCenter(tempCenter);
          anchorMapRef.current[rec.canonical] = tempCenter.clone();
        }
      }
    } else {
      for (const rec of moldRecords) {
        const yTarget = rec.basePos.y + (NODE_EXPLODE_Y[rec.canonical] ?? 0) * sceneState.explode;
        rec.object.position.y = THREE.MathUtils.lerp(rec.object.position.y, yTarget, 0.18);
        const isHighlighted = activeHighlightSet.has(rec.canonical);
        for (const entry of rec.materials) {
          if (isHighlighted) {
            entry.mat.emissive.set(NODE_EMISSIVE_COLORS[rec.canonical] ?? '#38BDF8');
            entry.mat.emissiveIntensity = 0.2 + 0.2 * pulse;
          } else {
            entry.mat.emissive.copy(entry.baseEmissive);
            entry.mat.emissiveIntensity = entry.baseEmissiveIntensity;
          }
        }
      }
    }

    if (isPrinting && printSample && nozzleGroupRef.current) {
      const [nx, ny, nz] = printSample.nozzlePos;
      nozzleGroupRef.current.position.set(nx, ny, nz);
      anchorMapRef.current.nozzle_head = new THREE.Vector3(nx, ny + 0.055, nz);

      if (nozzleGlowRef.current) {
        nozzleGlowRef.current.position.set(nx, ny + 0.002, nz);
        const s = 0.85 + 0.3 * pulse;
        nozzleGlowRef.current.scale.set(s, 1, s);
      }

      if (Math.abs(lastPrintProgressRef.current - sceneState.print_progress) > 0.0005) {
        lastPrintProgressRef.current = sceneState.print_progress;
        if (cfLinesRef.current) {
          const geom = cfLinesRef.current.geometry;
          geom.setAttribute(
            'position',
            new THREE.Float32BufferAttribute(printSample.cfRibbonPoints, 3),
          );
          geom.computeBoundingSphere();
        }
        if (mortarLinesRef.current) {
          const geom = mortarLinesRef.current.geometry;
          geom.setAttribute(
            'position',
            new THREE.Float32BufferAttribute(printSample.mortarTrailPoints, 3),
          );
          geom.computeBoundingSphere();
        }
      }
    }
  });

  const handlePointerOver = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    const canonical = resolveCanonicalNodeName(e.object);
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
    <group>
      {!isMold && (
        <group
          scale={[1, thicknessScale, 1]}
          onPointerOver={handlePointerOver}
          onPointerOut={handlePointerOut}
        >
          <primitive object={tileRoot} />
          <IonFlowParticles
            intensity={sceneState.ion_flow}
            explode={sceneState.explode}
            chemistry={sceneState.chemistry}
            visible={!isPrinting}
          />
          <TileAirflowParticles
            diverterMode={sceneState.diverter_mode}
            explode={sceneState.explode}
            visible={!isPrinting}
          />
        </group>
      )}

      {isMold && (
        <group onPointerOver={handlePointerOver} onPointerOut={handlePointerOut}>
          <primitive object={moldRoot} />
        </group>
      )}

      {isPrinting && (
        <group>
          <group ref={nozzleGroupRef}>
            <primitive object={nozzleRoot} />
          </group>
          <mesh ref={nozzleGlowRef} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[0.004, 0.011, 24]} />
            <meshBasicMaterial color="#E69F00" transparent opacity={0.85} blending={THREE.AdditiveBlending} />
          </mesh>
          <lineSegments ref={cfLinesRef}>
            <bufferGeometry />
            <lineBasicMaterial color="#56B4E9" transparent opacity={0.95} />
          </lineSegments>
          <lineSegments ref={mortarLinesRef}>
            <bufferGeometry />
            <lineBasicMaterial color="#F59E0B" transparent opacity={0.8} />
          </lineSegments>
        </group>
      )}
    </group>
  );
}

/**
 * Instanced Hexagonal Tile Array (7-tile flower, Hot-Swap array, and 20–1,000 m²
 * live Patio/Plaza calculator up to 14,000 tiles at locked 60 fps!) with Curb BMS.
 */
function HexArrayAssembly({
  sceneState,
  metrics,
  heroGlb,
  curbGlb,
  thicknessScale,
  anchorMapRef,
  onHoverNode,
}: {
  sceneState: SceneState;
  metrics: TileMetrics;
  heroGlb: THREE.Group | null;
  curbGlb: THREE.Group | null;
  thicknessScale: number;
  anchorMapRef: React.MutableRefObject<Record<string, THREE.Vector3>>;
  onHoverNode: (info: LayerInspectInfo | null) => void;
}) {
  const isPatio = sceneState.mode === 'patio_calculator';
  const isHotSwap = sceneState.mode === 'hotswap_array';
  const pitchM = (metrics.tile_flat_to_flat_mm + metrics.tile_joint_gap_mm) * 0.001;

  const targetTileCount = useMemo(() => {
    if (!isPatio) return isHotSwap ? 19 : 7;
    return Math.max(19, Math.min(14000, Math.round(sceneState.patio_area_m2 / metrics.tile_area_m2)));
  }, [isPatio, isHotSwap, sceneState.patio_area_m2, metrics.tile_area_m2]);

  const layout = useMemo(() => {
    if (!isPatio) {
      const rings = isHotSwap ? 2 : 1;
      const tiles = generateHexFlowerPositions(rings, pitchM);
      const span = (rings * 2 + 1) * pitchM;
      return { tiles, widthM: span, depthM: span };
    }
    return generateHexPatioPositions(targetTileCount, pitchM);
  }, [isPatio, isHotSwap, targetTileCount, pitchM]);

  const hexGeom = useMemo(
    () => createHexPrismGeometry(metrics.tile_flat_to_flat_mm * 0.001, metrics.tile_height_mm * 0.001, 0.0025),
    [metrics.tile_flat_to_flat_mm, metrics.tile_height_mm],
  );
  const seamGeom = useMemo(
    () => createHexRingGeometry(metrics.tile_flat_to_flat_mm * 0.001 + 0.002, metrics.tile_flat_to_flat_mm * 0.001 - 0.007, 0.002),
    [metrics.tile_flat_to_flat_mm],
  );

  const instancedRef = useRef<THREE.InstancedMesh>(null);
  const seamInstancedRef = useRef<THREE.InstancedMesh>(null);
  const heroCenterRef = useRef<THREE.Group>(null);
  const replacementRef = useRef<THREE.Group>(null);
  const pulsePointsRef = useRef<THREE.Points>(null);

  const heroCenterModel = useMemo(() => {
    return heroGlb ? heroGlb.clone(true) : buildProceduralHeroTile(false);
  }, [heroGlb]);

  const replacementModel = useMemo(() => {
    return heroGlb ? heroGlb.clone(true) : buildProceduralHeroTile(false);
  }, [heroGlb]);

  const curbModel = useMemo(() => {
    return curbGlb ? curbGlb.clone(true) : buildProceduralCurbBms();
  }, [curbGlb]);

  const dummy = useMemo(() => new THREE.Object3D(), []);
  const colorTmp = useMemo(() => new THREE.Color(), []);

  useEffect(() => {
    const mesh = instancedRef.current;
    const seamMesh = seamInstancedRef.current;
    if (!mesh) return;

    const paletteBase =
      sceneState.chemistry === 'mit_ec3'
        ? '#7D8996'
        : sceneState.chemistry === 'interdigitated_3dcp'
          ? '#8A8D8B'
          : '#95989B';

    let i = 0;
    for (const tile of layout.tiles) {
      if (tile.isCenter && !isPatio) {
        dummy.position.set(0, -10, 0);
        dummy.scale.set(0.0001, 0.0001, 0.0001);
      } else {
        dummy.position.set(tile.x, 0, tile.z);
        dummy.scale.set(1, thicknessScale, 1);
      }
      dummy.rotation.set(0, 0, 0);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);

      const shade = 0.94 + (((tile.q * 17 + tile.r * 31) & 7) / 7) * 0.11;
      colorTmp.set(paletteBase).multiplyScalar(shade);
      mesh.setColorAt(i, colorTmp);

      if (seamMesh) {
        if (tile.isCenter && !isPatio) {
          dummy.position.set(0, -10, 0);
          dummy.scale.set(0.0001, 0.0001, 0.0001);
        } else {
          dummy.position.set(tile.x, metrics.tile_height_mm * 0.001 * thicknessScale + 0.0008, tile.z);
          dummy.scale.set(1, 1, 1);
        }
        dummy.updateMatrix();
        seamMesh.setMatrixAt(i, dummy.matrix);
      }
      i++;
    }

    mesh.count = layout.tiles.length;
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;

    if (seamMesh) {
      seamMesh.count = layout.tiles.length;
      seamMesh.instanceMatrix.needsUpdate = true;
    }
  }, [layout, thicknessScale, sceneState.chemistry, isPatio, dummy, colorTmp, metrics.tile_height_mm]);

  const pulseCount = 96;
  const pulsePositions = useMemo(() => new Float32Array(pulseCount * 3), []);

  const curbZ = layout.depthM * 0.5 + 0.12;
  const curbScale = isPatio ? Math.min(2.6, Math.max(1.1, layout.widthM / 4.2)) : 1.0;

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    const lift = sceneState.hotswap_lift;

    if (heroCenterRef.current && !isPatio) {
      if (isHotSwap && lift > 0.05) {
        const phase = (t * 0.28) % 1;
        let yLift = lift * 0.22;
        let xShift = 0;
        if (lift > 0.65) {
          if (phase < 0.35) {
            yLift = (phase / 0.35) * 0.24;
            xShift = 0;
          } else if (phase < 0.65) {
            yLift = 0.24;
            xShift = ((phase - 0.35) / 0.3) * 0.38;
          } else {
            yLift = 0.24;
            xShift = 0.38;
          }
        }
        heroCenterRef.current.position.set(
          THREE.MathUtils.lerp(heroCenterRef.current.position.x, xShift, 0.14),
          THREE.MathUtils.lerp(heroCenterRef.current.position.y, yLift, 0.14),
          0,
        );

        if (replacementRef.current) {
          const dropIn = lift > 0.65 && phase >= 0.5 ? Math.min(1, (phase - 0.5) / 0.42) : 0;
          replacementRef.current.visible = dropIn > 0.01;
          replacementRef.current.position.set(0, (1 - dropIn) * 0.34, 0);
        }
      } else {
        heroCenterRef.current.position.set(
          THREE.MathUtils.lerp(heroCenterRef.current.position.x, 0, 0.15),
          THREE.MathUtils.lerp(heroCenterRef.current.position.y, lift * 0.16, 0.15),
          0,
        );
        if (replacementRef.current) replacementRef.current.visible = false;
      }
      anchorMapRef.current.tile_wear_cap = new THREE.Vector3(
        heroCenterRef.current.position.x,
        heroCenterRef.current.position.y + 0.065,
        0,
      );
      anchorMapRef.current.busbar_pos = new THREE.Vector3(
        heroCenterRef.current.position.x + 0.15,
        heroCenterRef.current.position.y + 0.032,
        0.04,
      );
    } else if (isPatio) {
      anchorMapRef.current.tile_wear_cap = new THREE.Vector3(0, 0.08, 0);
    }

    anchorMapRef.current.curb_bms = new THREE.Vector3(0, 0.1 * curbScale, curbZ);

    if (pulsePointsRef.current) {
      const attr = pulsePointsRef.current.geometry.getAttribute('position') as THREE.BufferAttribute;
      const arr = attr.array as Float32Array;
      const halfW = Math.max(0.4, layout.widthM * 0.46);
      const halfD = Math.max(0.4, layout.depthM * 0.46);
      const yPos = metrics.tile_height_mm * 0.001 * thicknessScale + 0.012;
      const speed = sceneState.chemistry === 'mit_ec3' ? 0.52 : 0.3;

      for (let i = 0; i < pulseCount; i++) {
        const lane = (i % 8) / 7;
        const prog = ((i * 0.113) + t * speed) % 1;
        const x = (lane - 0.5) * 2 * halfW;
        const z = -halfD + prog * (curbZ + halfD);
        arr[i * 3] = x * (1 - Math.max(0, prog - 0.85) * 2.5);
        arr[i * 3 + 1] = yPos;
        arr[i * 3 + 2] = z;
      }
      attr.needsUpdate = true;
    }
  });

  const seamColor =
    sceneState.chemistry === 'mit_ec3'
      ? '#56B4E9'
      : sceneState.chemistry === 'interdigitated_3dcp'
        ? '#F0E442'
        : '#E69F00';

  return (
    <group>
      <instancedMesh
        ref={instancedRef}
        args={[hexGeom, undefined, 14000]}
        castShadow={!isPatio}
        receiveShadow
        frustumCulled={false}
      >
        <meshStandardMaterial roughness={0.84} metalness={0.05} />
      </instancedMesh>

      <instancedMesh
        ref={seamInstancedRef}
        args={[seamGeom, undefined, 14000]}
        visible={sceneState.glow_seams > 0.08}
        frustumCulled={false}
      >
        <meshBasicMaterial
          color={seamColor}
          transparent
          opacity={Math.min(0.85, sceneState.glow_seams * 0.72)}
        />
      </instancedMesh>

      {!isPatio && (
        <>
          <group ref={heroCenterRef} scale={[1, thicknessScale, 1]}>
            <primitive object={heroCenterModel} />
            {isHotSwap && sceneState.hotswap_lift > 0.25 && (
              <mesh position={[0, 0.068, 0]} rotation={[-Math.PI / 2, 0, 0]}>
                <ringGeometry args={[0.145, 0.165, 6]} />
                <meshBasicMaterial color="#D55E00" transparent opacity={0.9} side={THREE.DoubleSide} />
              </mesh>
            )}
          </group>
          <group ref={replacementRef} visible={false} scale={[1, thicknessScale, 1]}>
            <primitive object={replacementModel} />
            <mesh position={[0, 0.068, 0]} rotation={[-Math.PI / 2, 0, 0]}>
              <ringGeometry args={[0.145, 0.165, 6]} />
              <meshBasicMaterial color="#009E73" transparent opacity={0.9} side={THREE.DoubleSide} />
            </mesh>
          </group>
        </>
      )}

      <group
        position={[0, 0, curbZ]}
        scale={[curbScale, curbScale, curbScale]}
        onPointerOver={(e) => {
          e.stopPropagation();
          onHoverNode(LAYER_INSPECT_CATALOG.curb_housing);
        }}
        onPointerOut={() => onHoverNode(null)}
      >
        <primitive object={curbModel} />
      </group>

      <points ref={pulsePointsRef} visible={sceneState.glow_seams > 0.15 || sceneState.ion_flow > 0.15}>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[pulsePositions, 3]} />
        </bufferGeometry>
        <pointsMaterial
          color={sceneState.chemistry === 'mit_ec3' ? '#56B4E9' : '#00D09C'}
          size={isPatio ? Math.min(0.14, 0.025 + layout.widthM * 0.008) : 0.018}
          transparent
          opacity={0.88}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
          sizeAttenuation
        />
      </points>
    </group>
  );
}

const MODE_DEFAULT_CAMERAS: Record<SceneMode, CameraPose> = {
  factory_line: { pos: [2.2, 4.8, 13.8], target: [-1.1, 1.8, 0.2], fov: 40 },
  universal_logistics: { pos: [12.4, 5.2, 14.2], target: [0, 1.2, 0], fov: 38 },
  single_tile: { pos: [0.42, 0.3, 0.46], target: [0, 0.06, 0], fov: 34 },
  array_7tile: { pos: [0.95, 0.62, 1.08], target: [0, 0.04, 0], fov: 36 },
  printing_3dcp: { pos: [0.4, 0.32, 0.42], target: [0, 0.05, 0], fov: 35 },
  hotswap_array: { pos: [0.88, 0.58, 0.96], target: [0, 0.07, 0], fov: 35 },
  patio_calculator: { pos: [1.85, 1.35, 2.05], target: [0, 0.04, 0], fov: 40 },
  mold_kit: { pos: [0.44, 0.34, 0.48], target: [0, 0.04, 0], fov: 35 },
  shipping_pallet: { pos: [1.85, 1.25, 2.15], target: [0, 0.42, 0], fov: 36 },
  lego_home_3level: { pos: [13.2, 5.2, 16.0], target: [0, 1.65, 0], fov: 40 },
  basement_thermal_hvac: { pos: [5.4, -0.5, 6.2], target: [0, -1.35, -0.3], fov: 38 },
  block_catalog_plug: { pos: [4.8, 2.3, 5.9], target: [-0.35, 1.2, 0], fov: 38 },
};

const LOGISTICS_FOCUS_CAMERAS: Record<string, CameraPose> = {
  flow: { pos: [12.4, 5.2, 14.2], target: [0, 1.2, 0], fov: 38 },
  rail: { pos: [8.8, 3.8, 3.6], target: [0, 1.6, -3.6], fov: 36 },
  semi: { pos: [8.6, 3.2, 7.2], target: [0, 1.2, 0], fov: 36 },
  pickup: { pos: [5.4, 2.5, 8.6], target: [-0.2, 1.0, 3.4], fov: 35 },
};

/**
 * Smooth critically-damped director camera rig + smart mode override framing + OrbitControls yield + 3D hotspot projector.
 */
function CameraAndProjectorRig({
  cameraPose,
  nativeMode,
  cameraOverride,
  sceneState,
  hotspots,
  leftDrawerOpen,
  rightDrawerOpen,
  anchorMapRef,
  onUserCameraStart,
  onProjectHotspots,
}: {
  cameraPose: CameraPose;
  nativeMode: SceneMode;
  cameraOverride: boolean;
  sceneState: SceneState;
  hotspots: HotspotDefinition[];
  leftDrawerOpen: boolean;
  rightDrawerOpen: boolean;
  anchorMapRef: React.MutableRefObject<Record<string, THREE.Vector3>>;
  onUserCameraStart: () => void;
  onProjectHotspots: (projected: ProjectedHotspot[]) => void;
}) {
  const controlsRef = useRef<OrbitControlsImpl>(null);
  const { camera } = useThree();
  const targetPos = useMemo(() => new THREE.Vector3(), []);
  const targetLook = useMemo(() => new THREE.Vector3(), []);
  const projVec = useMemo(() => new THREE.Vector3(), []);
  const lastProjPush = useRef(0);

  const isHomeMode =
    sceneState.mode === 'lego_home_3level' || sceneState.mode === 'basement_thermal_hvac';
  const isCatalogMode = sceneState.mode === 'block_catalog_plug';
  const isFactoryMode = sceneState.mode === 'factory_line';
  const isLogisticsMode = sceneState.mode === 'universal_logistics';

  // Frame mode overrides cleanly AND handle logistics_focus camera presets & full-home framing!
  const effectivePose = useMemo<CameraPose>(() => {
    if (isLogisticsMode && sceneState.logistics_focus) {
      return LOGISTICS_FOCUS_CAMERAS[sceneState.logistics_focus] ?? MODE_DEFAULT_CAMERAS.universal_logistics;
    }

    if (isFactoryMode) {
      // factory_line.glb spans ~12.1 m wide x 4.4 m tall; frame press, pallet & full 80-slot rack cleanly right of the left HUD card!
      return {
        pos: [2.2, 4.8, 13.8],
        target: [-1.1, 1.8, 0.2],
        fov: 40,
      };
    }

    const basePose =
      sceneState.mode !== nativeMode ? MODE_DEFAULT_CAMERAS[sceneState.mode] : cameraPose;

    if (sceneState.mode === 'lego_home_3level') {
      const dx = basePose.pos[0] - basePose.target[0];
      const dy = basePose.pos[1] - basePose.target[1];
      const dz = basePose.pos[2] - basePose.target[2];
      const dist = Math.hypot(dx, dy, dz);
      // Full-house overview range (12–18 m targeting mid-building): pull back ~1.4x so Y=-3.05..+8.02 m fits between header & footer.
      // Preserves close-up swap-out shots (dist < 11 m) and rooftop close-ups (target.y >= 3.0)!
      if (dist >= 12.0 && dist <= 18.0 && basePose.target[1] < 3.0) {
        const pull = 1.4;
        const tY = 1.65;
        return {
          pos: [
            basePose.target[0] + dx * pull,
            tY + (basePose.pos[1] - tY) * 1.25 + 0.6,
            basePose.target[2] + dz * pull,
          ],
          target: [basePose.target[0], tY, basePose.target[2]],
          fov: Math.max(basePose.fov, 40),
        };
      }
      return basePose;
    }

    if (sceneState.mode === 'block_catalog_plug') {
      // Frame all 4 block types (including 37-tile hex Floor Deck & Roof Deck) cleanly above the
      // bottom Q&A bar and clear of the left 4-Type Plug-Together spec card.
      const dx = basePose.pos[0] - basePose.target[0];
      const dy = basePose.pos[1] - basePose.target[1];
      const dz = basePose.pos[2] - basePose.target[2];
      const tX = basePose.target[0] - 0.55;
      const tY = basePose.target[1] - 0.42;
      return {
        pos: [tX + dx * 1.14, tY + dy * 1.14 + 0.25, basePose.target[2] + dz * 1.14],
        target: [tX, tY, basePose.target[2]],
        fov: Math.max(basePose.fov, 38),
      };
    }

    if (sceneState.mode === 'basement_thermal_hvac') {
      // Frame the Basement Thermal Room cleanly in the upper-left open viewport (above bottom captions & left of right Simulator drawer)
      return {
        pos: [basePose.pos[0] * 1.08, Math.min(basePose.pos[1], -0.45), basePose.pos[2] * 1.12],
        target: [basePose.target[0] + 0.55, Math.min(basePose.target[1], -1.65), basePose.target[2]],
        fov: Math.max(basePose.fov, 38),
      };
    }

    if (sceneState.mode !== 'patio_calculator') return basePose;
    const areaFactor = Math.sqrt(Math.max(20, sceneState.patio_area_m2) / 100);
    return {
      pos: [
        basePose.pos[0] * (0.45 + 0.85 * areaFactor),
        basePose.pos[1] * (0.45 + 0.85 * areaFactor),
        basePose.pos[2] * (0.45 + 0.85 * areaFactor),
      ],
      target: basePose.target,
      fov: basePose.fov,
    };
  }, [cameraPose, nativeMode, isLogisticsMode, sceneState.mode, sceneState.logistics_focus, sceneState.patio_area_m2]);

  useFrame(({ clock }, delta) => {
    if (!cameraOverride) {
      const dt = Math.min(0.1, Math.max(0.001, delta));
      const damp = 1 - Math.exp(-5.5 * dt);
      targetPos.set(effectivePose.pos[0], effectivePose.pos[1], effectivePose.pos[2]);
      targetLook.set(effectivePose.target[0], effectivePose.target[1], effectivePose.target[2]);

      camera.position.lerp(targetPos, damp);
      if ((camera as THREE.PerspectiveCamera).isPerspectiveCamera) {
        const persp = camera as THREE.PerspectiveCamera;
        if (Math.abs(persp.fov - effectivePose.fov) > 0.05) {
          persp.fov = THREE.MathUtils.lerp(persp.fov, effectivePose.fov, damp);
          persp.updateProjectionMatrix();
        }
      }
      if (controlsRef.current) {
        controlsRef.current.target.lerp(targetLook, damp);
        controlsRef.current.update();
      } else {
        camera.lookAt(targetLook);
      }
    }

    // Project active 3D hotspot anchors to viewport coordinates (~20 Hz throttle) with strict HUD-safe bounds & sibling de-overlap!
    const now = clock.getElapsedTime();
    if (now - lastProjPush.current > 0.05) {
      lastProjPush.current = now;
      const minX = leftDrawerOpen ? 0.38 : 0.18;
      const maxX = rightDrawerOpen ? 0.56 : 0.82;
      const minY = isHomeMode || isLogisticsMode ? 0.21 : 0.16;
      const maxY = 0.50;

      const projected: ProjectedHotspot[] = hotspots.map((h, idx) => {
        const anchor =
          anchorMapRef.current[h.anchor_node] ??
          new THREE.Vector3((idx - 0.5) * (isHomeMode ? 1.8 : 0.14), isHomeMode ? 0.5 + idx * 1.4 : 0.06 + idx * 0.03, 0.05);
        projVec.copy(anchor).project(camera);
        const visible = projVec.z >= -1 && projVec.z <= 1;
        const x = projVec.x * 0.5 + 0.5;
        const y = -projVec.y * 0.5 + 0.5;
        return {
          id: h.detour_id ?? h.id,
          label: h.label,
          anchorNode: h.anchor_node,
          x: Math.max(minX, Math.min(maxX, x)),
          y: Math.max(minY, Math.min(maxY, y)),
          visible,
        };
      });

      // Multi-pass sibling de-overlap so floating hotspot pills never stack on top of each other
      const minSepX = 0.28;
      const minSepY = 0.095;
      const visList = projected.filter((p) => p.visible).sort((a, b) => a.y - b.y || a.x - b.x);
      for (let pass = 0; pass < 4; pass++) {
        for (let i = 0; i < visList.length; i++) {
          for (let j = i + 1; j < visList.length; j++) {
            const a = visList[i];
            const b = visList[j];
            const dx = Math.abs(b.x - a.x);
            const dy = Math.abs(b.y - a.y);
            if (dx < minSepX && dy < minSepY) {
              const push = (minSepY - dy) * 0.55 + 0.008;
              a.y = Math.max(minY, a.y - push);
              b.y = Math.min(maxY, b.y + push);
              // If still cramped vertically near ceiling/floor, stagger cleanly into distinct vertical lanes
              if (Math.abs(b.y - a.y) < minSepY * 0.85) {
                const span = maxY - minY;
                const step = span / Math.max(1, visList.length);
                visList.forEach((item, k) => {
                  item.y = Math.min(maxY, minY + 0.02 + k * Math.max(minSepY, step));
                });
              }
            }
          }
        }
      }

      onProjectHotspots(projected);
    }
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping
      dampingFactor={0.08}
      minDistance={isHomeMode || isLogisticsMode || isFactoryMode ? 1.5 : isCatalogMode ? 1.0 : 0.18}
      maxDistance={isHomeMode || isLogisticsMode || isFactoryMode ? 65 : isCatalogMode ? 32 : 45}
      maxPolarAngle={isHomeMode ? Math.PI * 0.62 : Math.PI * 0.485}
      onStart={onUserCameraStart}
    />
  );
}

export interface HexCellStageProps {
  cameraPose: CameraPose;
  nativeMode: SceneMode;
  sceneState: SceneState;
  cameraOverride: boolean;
  leftDrawerOpen: boolean;
  rightDrawerOpen: boolean;
  metrics: TileMetrics;
  toolpath: Toolpath3DCP;
  thicknessMm: number;
  hotspots: HotspotDefinition[];
  selectedCatalogBlock: CatalogBlockNodeId | null;
  onSelectCatalogBlock: (nodeId: CatalogBlockNodeId) => void;
  onUserCameraStart: () => void;
  onHoverLayer: (info: LayerInspectInfo | null) => void;
  onProjectHotspots: (projected: ProjectedHotspot[]) => void;
}

function StageContent({
  cameraPose,
  nativeMode,
  sceneState,
  cameraOverride,
  leftDrawerOpen,
  rightDrawerOpen,
  metrics,
  toolpath,
  thicknessMm,
  hotspots,
  selectedCatalogBlock,
  onSelectCatalogBlock,
  onUserCameraStart,
  onHoverLayer,
  onProjectHotspots,
}: HexCellStageProps) {
  const heroGlb = useResilientGLB('./models/hex_tile_hero.glb');
  const interdigGlb = useResilientGLB('./models/hex_tile_interdigitated.glb');
  const nozzleGlb = useResilientGLB('./models/printer_nozzle_head.glb');
  const moldGlb = useResilientGLB('./models/formwork_mold_kit.glb');
  const curbGlb = useResilientGLB('./models/curb_bms_tile.glb');
  const homeGlb = useResilientGLB('./models/lego_home_3level.glb');
  const palletGlb = useResilientGLB('./models/shipping_pallet.glb');
  const catalogGlb = useResilientGLB('./models/block_catalog_plug.glb');
  const factoryGlb = useResilientGLB('./models/factory_line.glb');
  const logisticsGlb = useResilientGLB('./models/universal_logistics.glb');

  const compiledToolpath = useMemo(() => compileToolpath(toolpath), [toolpath]);
  const [hoveredNode, setHoveredNode] = useState<string | null>(null);
  const anchorMapRef = useRef<Record<string, THREE.Vector3>>({});

  const thicknessScale = Math.max(0.7, Math.min(2.0, thicknessMm / metrics.tile_height_mm));
  const isFactoryMode = sceneState.mode === 'factory_line';
  const isLogisticsMode = sceneState.mode === 'universal_logistics';
  const isHomeMode =
    sceneState.mode === 'lego_home_3level' || sceneState.mode === 'basement_thermal_hvac';
  const isCatalogMode = sceneState.mode === 'block_catalog_plug';
  const isPalletMode = sceneState.mode === 'shipping_pallet';
  const isArrayMode =
    sceneState.mode === 'array_7tile' ||
    sceneState.mode === 'hotswap_array' ||
    sceneState.mode === 'patio_calculator';

  const handleHover = (info: LayerInspectInfo | null) => {
    setHoveredNode(info?.nodeName ?? null);
    onHoverLayer(info);
  };

  const floorY = isHomeMode ? -3.08 : -0.002;
  const wideStage = isHomeMode || isLogisticsMode || isFactoryMode;

  return (
    <>
      <color attach="background" args={['#080C14']} />
      <fog
        attach="fog"
        args={[
          '#080C14',
          wideStage ? 24 : isCatalogMode ? 14 : 8,
          wideStage ? 96 : isCatalogMode ? 60 : 52,
        ]}
      />

      {/* 100% offline procedural HDR studio softbox environment */}
      <Environment resolution={256}>
        <Lightformer form="rect" intensity={2.2} position={[2, 4, 2]} scale={[6, 3, 1]} color="#F8FAFC" />
        <Lightformer form="rect" intensity={1.3} position={[-3, 2, -2]} scale={[5, 3, 1]} color="#BAE6FD" />
        <Lightformer form="ring" intensity={0.9} position={[0, 3, -4]} scale={4} color="#FDE68A" />
      </Environment>

      <ambientLight intensity={wideStage || isCatalogMode ? 0.44 : 0.34} />
      <directionalLight
        position={wideStage ? [10, 14, 11] : isCatalogMode ? [5.5, 7.5, 6.5] : [3.5, 5.2, 3.8]}
        intensity={2.15}
        castShadow
        shadow-mapSize={[1024, 1024]}
        shadow-bias={-0.0004}
        shadow-camera-left={wideStage ? -12 : isCatalogMode ? -7 : -4}
        shadow-camera-right={wideStage ? 12 : isCatalogMode ? 7 : 4}
        shadow-camera-top={wideStage ? 12 : isCatalogMode ? 7 : 4}
        shadow-camera-bottom={wideStage ? -12 : isCatalogMode ? -7 : -4}
        color="#FFFDF8"
      />
      <directionalLight
        position={wideStage ? [-9, 6, -8] : isCatalogMode ? [-5, 4.5, -4] : [-3.2, 2.2, -2.6]}
        intensity={0.85}
        color="#7DD3FC"
      />
      {isFactoryMode && (
        <>
          <pointLight position={[5.2, 4.4, 7.2]} intensity={3.2} color="#F8FAFC" distance={26} decay={1.0} />
          <pointLight position={[3.8, 2.2, 6.0]} intensity={2.0} color="#BAE6FD" distance={20} decay={1.2} />
          <pointLight position={[-3.4, 3.8, 5.8]} intensity={1.6} color="#FDE68A" distance={20} decay={1.2} />
        </>
      )}

      {!wideStage && !isCatalogMode && (
        <pointLight position={[0, 0.45, 0.35]} intensity={0.35} color="#FDE68A" distance={2.5} />
      )}

      {/* Architectural studio floor plane & calibration grid (dropped below Basement in 3-Level Home mode!) */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, floorY, 0]} receiveShadow>
        <circleGeometry args={[wideStage ? 55 : 36, 64]} />
        <meshStandardMaterial color="#0B111C" roughness={0.92} metalness={0.08} />
      </mesh>
      <gridHelper
        args={[wideStage ? 44 : 24, wideStage ? 44 : 48, '#1E293B', '#111A28']}
        position={[0, floorY + 0.002, 0]}
      />

      {sceneState.mode !== 'patio_calculator' && (
        <ContactShadows
          position={[0, floorY + 0.004, 0]}
          opacity={0.5}
          scale={wideStage ? 18 : isCatalogMode ? 10 : isPalletMode ? 4.2 : 3.2}
          blur={2.2}
          far={wideStage ? 10 : isCatalogMode ? 5 : 1.5}
        />
      )}

      {isFactoryMode ? (
        <FactoryChargeStage
          sceneState={sceneState}
          factoryGlb={factoryGlb}
          hoveredNode={hoveredNode}
          onHoverNode={handleHover}
          anchorMapRef={anchorMapRef}
        />
      ) : isLogisticsMode ? (
        <UniversalLogisticsStage
          sceneState={sceneState}
          logisticsGlb={logisticsGlb}
          hoveredNode={hoveredNode}
          onHoverNode={handleHover}
          anchorMapRef={anchorMapRef}
        />
      ) : isCatalogMode ? (
        <BlockCatalogAssembly
          sceneState={sceneState}
          catalogGlb={catalogGlb}
          metrics={metrics}
          hoveredNode={hoveredNode}
          selectedBlock={selectedCatalogBlock}
          onHoverNode={handleHover}
          onSelectBlock={onSelectCatalogBlock}
          anchorMapRef={anchorMapRef}
        />
      ) : isHomeMode ? (
        <LegoHome3LevelAssembly
          sceneState={sceneState}
          homeGlb={homeGlb}
          metrics={metrics}
          hoveredNode={hoveredNode}
          onHoverNode={handleHover}
          anchorMapRef={anchorMapRef}
        />
      ) : isPalletMode ? (
        <ShippingPalletAssembly
          sceneState={sceneState}
          palletGlb={palletGlb}
          hoveredNode={hoveredNode}
          onHoverNode={handleHover}
          anchorMapRef={anchorMapRef}
        />
      ) : isArrayMode ? (
        <HexArrayAssembly
          sceneState={sceneState}
          metrics={metrics}
          heroGlb={heroGlb}
          curbGlb={curbGlb}
          thicknessScale={thicknessScale}
          anchorMapRef={anchorMapRef}
          onHoverNode={handleHover}
        />
      ) : (
        <HeroTileAssembly
          sceneState={sceneState}
          heroGlb={heroGlb}
          interdigGlb={interdigGlb}
          nozzleGlb={nozzleGlb}
          moldGlb={moldGlb}
          compiledToolpath={compiledToolpath}
          hoveredNode={hoveredNode}
          onHoverNode={handleHover}
          anchorMapRef={anchorMapRef}
          thicknessScale={thicknessScale}
        />
      )}

      <CameraAndProjectorRig
        cameraPose={cameraPose}
        nativeMode={nativeMode}
        cameraOverride={cameraOverride}
        sceneState={sceneState}
        hotspots={hotspots}
        leftDrawerOpen={leftDrawerOpen}
        rightDrawerOpen={rightDrawerOpen}
        anchorMapRef={anchorMapRef}
        onUserCameraStart={onUserCameraStart}
        onProjectHotspots={onProjectHotspots}
      />
    </>
  );
}

export const HexCellStage: React.FC<HexCellStageProps> = (props) => {
  return (
    <div className="absolute inset-0 w-full h-full" data-testid="hexcell-3d-canvas">
      <Canvas
        shadows
        dpr={[1, 2]}
        camera={{ position: [2.2, 4.8, 13.8], fov: 40, near: 0.02, far: 160 }}
        gl={{
          antialias: true,
          localClippingEnabled: true,
          powerPreference: 'high-performance',
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.08,
        }}
      >
        <StageContent {...props} />
      </Canvas>
    </div>
  );
};
