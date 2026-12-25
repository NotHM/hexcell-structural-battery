import * as THREE from 'three';
import type { Toolpath3DCP } from '../types/pitch';

/**
 * Converts OpenSCAD Z-up millimeter coordinates into glTF/Three.js Y-up meters.
 * Matches Blender's default glTF export transform: (x, y, z)_mm -> (x, z, -y)_m * 0.001.
 */
export function scadMmToGltfMeters(pt: [number, number, number]): [number, number, number] {
  return [pt[0] * 0.001, pt[2] * 0.001, -pt[1] * 0.001];
}

export interface ToolpathSegment {
  layerIdx: number;
  material: string;
  cfActive: boolean;
  start: [number, number, number];
  end: [number, number, number];
  cumStartLen: number;
  cumEndLen: number;
  zMeters: number;
}

export interface CompiledToolpath {
  segments: ToolpathSegment[];
  totalLengthM: number;
  tileHeightM: number;
  layerHeightM: number;
}

export interface ToolpathSample {
  nozzlePos: [number, number, number];
  revealYM: number;
  activeLayerIdx: number;
  activeMaterial: string;
  cfActive: boolean;
  cfRibbonPoints: number[]; // flat xyz triplets for LineSegments
  mortarTrailPoints: number[]; // flat xyz triplets for active layer glow
}

export function compileToolpath(toolpath: Toolpath3DCP): CompiledToolpath {
  const segments: ToolpathSegment[] = [];
  let cumLen = 0;

  for (const layer of toolpath.layers) {
    const pts = layer.points;
    for (let i = 1; i < pts.length; i++) {
      const a = scadMmToGltfMeters(pts[i - 1]);
      const b = scadMmToGltfMeters(pts[i]);
      const dx = b[0] - a[0];
      const dy = b[1] - a[1];
      const dz = b[2] - a[2];
      const segLen = Math.hypot(dx, dy, dz);
      if (segLen < 1e-6) continue;
      // Skip giant inter-ring jump moves for continuous bead rendering, still advance nozzle cleanly
      const startLen = cumLen;
      cumLen += segLen;
      segments.push({
        layerIdx: layer.layer_idx,
        material: layer.material,
        cfActive: layer.cf_active,
        start: a,
        end: b,
        cumStartLen: startLen,
        cumEndLen: cumLen,
        zMeters: layer.z_mm * 0.001,
      });
    }
  }

  return {
    segments,
    totalLengthM: Math.max(cumLen, 1e-4),
    tileHeightM: (toolpath.tile_height_mm || 60) * 0.001,
    layerHeightM: (toolpath.layer_height_mm || 5) * 0.001,
  };
}

export function sampleToolpath(compiled: CompiledToolpath, progressRaw: number): ToolpathSample {
  const progress = Math.max(0, Math.min(1, progressRaw));
  const { segments, totalLengthM, tileHeightM, layerHeightM } = compiled;

  if (segments.length === 0) {
    const y = progress * tileHeightM;
    return {
      nozzlePos: [0, y, 0],
      revealYM: y + 0.003,
      activeLayerIdx: 0,
      activeMaterial: 'concrete_wall',
      cfActive: false,
      cfRibbonPoints: [],
      mortarTrailPoints: [],
    };
  }

  const targetDist = progress * totalLengthM;
  let nozzlePos: [number, number, number] = segments[0].start;
  let activeLayerIdx = segments[0].layerIdx;
  let activeMaterial = segments[0].material;
  let cfActive = segments[0].cfActive;
  let revealYM = segments[0].zMeters + layerHeightM * 0.5;

  const cfRibbonPoints: number[] = [];
  const mortarTrailPoints: number[] = [];

  for (let i = 0; i < segments.length; i++) {
    const seg = segments[i];
    const segLen = seg.cumEndLen - seg.cumStartLen;
    const isJump = segLen > 0.085;

    if (seg.cumEndLen <= targetDist) {
      if (seg.cfActive && !isJump) {
        cfRibbonPoints.push(
          seg.start[0],
          seg.start[1] + 0.001,
          seg.start[2],
          seg.end[0],
          seg.end[1] + 0.001,
          seg.end[2],
        );
      }
      if (i === segments.length - 1) {
        nozzlePos = seg.end;
        activeLayerIdx = seg.layerIdx;
        activeMaterial = seg.material;
        cfActive = seg.cfActive;
        revealYM = tileHeightM + 0.005;
      }
    } else if (seg.cumStartLen <= targetDist) {
      const f = segLen > 1e-6 ? (targetDist - seg.cumStartLen) / segLen : 0;
      const px = seg.start[0] + (seg.end[0] - seg.start[0]) * f;
      const py = seg.start[1] + (seg.end[1] - seg.start[1]) * f;
      const pz = seg.start[2] + (seg.end[2] - seg.start[2]) * f;
      nozzlePos = [px, py, pz];
      activeLayerIdx = seg.layerIdx;
      activeMaterial = seg.material;
      cfActive = seg.cfActive;
      revealYM = seg.zMeters + layerHeightM * 0.52;

      if (seg.cfActive && !isJump) {
        cfRibbonPoints.push(seg.start[0], seg.start[1] + 0.001, seg.start[2], px, py + 0.001, pz);
      }
      break;
    } else {
      break;
    }
  }

  // Gather active layer's completed mortar bead glow segments
  for (let i = 0; i < segments.length; i++) {
    const seg = segments[i];
    if (seg.layerIdx !== activeLayerIdx) continue;
    const segLen = seg.cumEndLen - seg.cumStartLen;
    if (segLen > 0.085) continue;
    if (seg.cumEndLen <= targetDist) {
      mortarTrailPoints.push(
        seg.start[0],
        seg.start[1] + 0.0015,
        seg.start[2],
        seg.end[0],
        seg.end[1] + 0.0015,
        seg.end[2],
      );
    } else if (seg.cumStartLen <= targetDist) {
      mortarTrailPoints.push(
        seg.start[0],
        seg.start[1] + 0.0015,
        seg.start[2],
        nozzlePos[0],
        nozzlePos[1] + 0.0015,
        nozzlePos[2],
      );
      break;
    }
  }

  return {
    nozzlePos,
    revealYM,
    activeLayerIdx,
    activeMaterial,
    cfActive,
    cfRibbonPoints,
    mortarTrailPoints,
  };
}

export interface HexTilePlacement {
  x: number;
  z: number;
  q: number;
  r: number;
  stringIndex: number; // Which 48V (13S) string
  posInString: number; // 0..12
  isCenter: boolean;
}

/**
 * Generates exact hexagonal tessellation positions in XZ (Y-up glTF meters).
 * Flat-to-flat pitch = 0.303 m (300 mm tile + 3 mm EPDM joint gap).
 * Orientation matches flat-top OpenSCAD hex (vertices at 0, 60, 120... deg).
 */
export function generateHexFlowerPositions(rings: number, pitchM = 0.303): HexTilePlacement[] {
  const out: HexTilePlacement[] = [];
  const dxStep = pitchM * (Math.sqrt(3) / 2);
  let idx = 0;

  for (let q = -rings; q <= rings; q++) {
    const r1 = Math.max(-rings, -q - rings);
    const r2 = Math.min(rings, -q + rings);
    for (let r = r1; r <= r2; r++) {
      // Pointy/flat conversion matching flat-to-flat = 300mm across +/-Y in OpenSCAD => +/-Z in glTF
      const x = q * dxStep;
      const z = (r + q * 0.5) * pitchM;
      out.push({
        x,
        z,
        q,
        r,
        stringIndex: Math.floor(idx / 13),
        posInString: idx % 13,
        isCenter: q === 0 && r === 0,
      });
      idx++;
    }
  }
  return out;
}

/**
 * Generates a centered rectangular architectural patio/plaza of N hexagonal tiles.
 * Supports smoothly scaling from 7 tiles up to 14,000+ tiles (1,000 m² plaza) at 60 fps.
 */
export function generateHexPatioPositions(tileCount: number, pitchM = 0.303): {
  tiles: HexTilePlacement[];
  widthM: number;
  depthM: number;
} {
  const safeCount = Math.max(7, Math.min(14000, Math.round(tileCount)));
  const cols = Math.max(3, Math.round(Math.sqrt(safeCount * 1.45)));
  const rows = Math.max(2, Math.ceil(safeCount / cols));
  const dx = pitchM * (Math.sqrt(3) / 2);
  const dz = pitchM;

  const tiles: HexTilePlacement[] = [];
  let minX = Infinity;
  let maxX = -Infinity;
  let minZ = Infinity;
  let maxZ = -Infinity;

  let count = 0;
  for (let row = 0; row < rows && count < safeCount; row++) {
    for (let col = 0; col < cols && count < safeCount; col++) {
      const x = col * dx;
      const z = row * dz + (col % 2 === 1 ? dz * 0.5 : 0);
      minX = Math.min(minX, x);
      maxX = Math.max(maxX, x);
      minZ = Math.min(minZ, z);
      maxZ = Math.max(maxZ, z);
      tiles.push({
        x,
        z,
        q: col,
        r: row,
        stringIndex: row,
        posInString: col % 13,
        isCenter: row === Math.floor(rows / 2) && col === Math.floor(cols / 2),
      });
      count++;
    }
  }

  const cx = (minX + maxX) * 0.5;
  const cz = (minZ + maxZ) * 0.5;
  for (const t of tiles) {
    t.x -= cx;
    t.z -= cz;
  }

  return {
    tiles,
    widthM: maxX - minX + pitchM,
    depthM: maxZ - minZ + pitchM,
  };
}

/**
 * Creates a clean extruded flat-top hexagonal prism BufferGeometry centered at XZ=(0,0),
 * bottom at Y=0, height=heightM. Used for 60 fps InstancedMesh patios & fallback geometry.
 */
export function createHexPrismGeometry(
  flatToFlatM = 0.3,
  heightM = 0.06,
  bevelM = 0.0025,
): THREE.BufferGeometry {
  const R = flatToFlatM / Math.sqrt(3);
  const shape = new THREE.Shape();
  for (let i = 0; i < 6; i++) {
    const a = (i * Math.PI) / 3;
    const x = Math.cos(a) * R;
    const y = Math.sin(a) * R;
    if (i === 0) shape.moveTo(x, y);
    else shape.lineTo(x, y);
  }
  shape.closePath();

  const extrude = new THREE.ExtrudeGeometry(shape, {
    depth: Math.max(0.004, heightM - bevelM * 2),
    bevelEnabled: bevelM > 0,
    bevelThickness: bevelM,
    bevelSize: bevelM,
    bevelSegments: 2,
    curveSegments: 1,
  });
  // Rotate from XY-extrude(+Z) to XZ-hex(+Y) and shift bottom to Y=0
  extrude.rotateX(-Math.PI / 2);
  extrude.translate(0, bevelM, 0);
  extrude.computeVertexNormals();
  return extrude;
}

/**
 * Creates a hollow hexagonal containment ring geometry for fallback shell/gasket/isolation rendering.
 */
export function createHexRingGeometry(
  outerFlatM: number,
  innerFlatM: number,
  heightM: number,
): THREE.BufferGeometry {
  const Ro = outerFlatM / Math.sqrt(3);
  const Ri = innerFlatM / Math.sqrt(3);
  const shape = new THREE.Shape();
  for (let i = 0; i < 6; i++) {
    const a = (i * Math.PI) / 3;
    const x = Math.cos(a) * Ro;
    const y = Math.sin(a) * Ro;
    if (i === 0) shape.moveTo(x, y);
    else shape.lineTo(x, y);
  }
  shape.closePath();

  const hole = new THREE.Path();
  for (let i = 0; i < 6; i++) {
    const a = (i * Math.PI) / 3;
    const x = Math.cos(a) * Ri;
    const y = Math.sin(a) * Ri;
    if (i === 0) hole.moveTo(x, y);
    else hole.lineTo(x, y);
  }
  hole.closePath();
  shape.holes.push(hole);

  const geom = new THREE.ExtrudeGeometry(shape, {
    depth: heightM,
    bevelEnabled: false,
  });
  geom.rotateX(-Math.PI / 2);
  geom.computeVertexNormals();
  return geom;
}
