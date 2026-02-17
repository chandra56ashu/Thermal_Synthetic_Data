"""
Synthetic STEP generator (FreeCAD headless)

Generates N random B-Rep solids and injects "microscopic" features:
- holes (blind or through)
- fillets
- chamfers

Outputs:
out_dir/
  part_000001.step
  part_000001_labels.json
  ...
"""

import os
import json
import math
import random
import argparse
from datetime import datetime

# FreeCAD imports (must run with FreeCADCmd)
import FreeCAD as App
import Part
from FreeCAD import Base


# -----------------------------
# Utility math / geometry
# -----------------------------
def vec(x, y, z):
    return Base.Vector(float(x), float(y), float(z))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def unit(v: Base.Vector) -> Base.Vector:
    l = v.Length
    if l < 1e-12:
        return vec(0, 0, 1)
    return v.multiply(1.0 / l)


def rotation_from_z_to_dir(direction: Base.Vector) -> Base.Rotation:
    """
    Build rotation that maps +Z to the given direction.
    """
    d = unit(direction)
    z = vec(0, 0, 1)
    axis = z.cross(d)
    if axis.Length < 1e-12:
        # parallel or anti-parallel
        if z.dot(d) > 0:
            return Base.Rotation()
        # 180 deg flip around X
        return Base.Rotation(vec(1, 0, 0), 180)
    angle = math.degrees(math.acos(clamp(z.dot(d), -1.0, 1.0)))
    return Base.Rotation(axis, angle)


def bbox_diag(shape: Part.Shape) -> float:
    bb = shape.BoundBox
    return vec(bb.XLength, bb.YLength, bb.ZLength).Length


def pick_random_face(shape: Part.Shape, rng: random.Random):
    faces = shape.Faces
    if not faces:
        return None, None
    idx = rng.randrange(len(faces))
    return faces[idx], idx


def face_center(face: Part.Face) -> Base.Vector:
    # Use center of mass as a robust "point on face"
    try:
        return face.CenterOfMass
    except Exception:
        # fallback: bounding box center
        bb = face.BoundBox
        return vec(
            (bb.XMin + bb.XMax) / 2,
            (bb.YMin + bb.YMax) / 2,
            (bb.ZMin + bb.ZMax) / 2,
        )


def face_normal_approx(face: Part.Face) -> Base.Vector:
    """
    Try to get an approximate normal by sampling the param space.
    """
    try:
        umin, umax, vmin, vmax = face.ParameterRange
        u = (umin + umax) / 2
        v = (vmin + vmax) / 2
        n = face.normalAt(u, v)
        if n.Length > 1e-12:
            return unit(n)
    except Exception:
        pass
    # fallback
    return vec(0, 0, 1)


def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)


# -----------------------------
# Base solid generation
# -----------------------------
def make_random_base(rng: random.Random) -> Part.Shape:
    """
    Creates a "sane" random solid, not too degenerate.
    Mix of:
    - box
    - box + cylinder union
    - extruded polygon
    """
    # Base scale in mm-ish
    L = rng.uniform(40, 200)
    W = rng.uniform(40, 200)
    H = rng.uniform(15, 120)

    choice = rng.random()

    if choice < 0.45:
        # Simple box
        base = Part.makeBox(L, W, H)

    elif choice < 0.75:
        # Box + random cylinder union (a boss)
        base = Part.makeBox(L, W, H)
        r = rng.uniform(0.08, 0.25) * min(L, W)
        h = rng.uniform(0.3, 1.2) * H
        cx = rng.uniform(0.2 * L, 0.8 * L)
        cy = rng.uniform(0.2 * W, 0.8 * W)
        cyl = Part.makeCylinder(r, h)
        cyl.Placement = App.Placement(vec(cx, cy, H), Base.Rotation())
        base = base.fuse(cyl)
        base = base.removeSplitter()

    else:
        # Extruded polygon (random 2D profile)
        n = rng.randint(5, 9)
        # Random polygon around a center
        cx, cy = L / 2.0, W / 2.0
        pts = []
        for i in range(n):
            ang = (2 * math.pi * i / n) + rng.uniform(-0.2, 0.2)
            rad = rng.uniform(0.25, 0.50) * min(L, W)
            pts.append(vec(cx + rad * math.cos(ang), cy + rad * math.sin(ang), 0))
        wire = Part.makePolygon(pts + [pts[0]])
        face = Part.Face(wire)
        base = face.extrude(vec(0, 0, H))
        base = base.removeSplitter()

    # Slight random translation (so not always at origin)
    base.translate(vec(rng.uniform(-10, 10), rng.uniform(-10, 10), rng.uniform(-5, 5)))
    return base


# -----------------------------
# Feature injection: holes / fillets / chamfers
# -----------------------------
def add_random_hole(shape: Part.Shape, rng: random.Random, scale: float):
    """
    Drill a hole (blind or through) by cutting a cylinder from a random face.
    Returns updated shape and label dict for this hole.
    """
    face, face_idx = pick_random_face(shape, rng)
    if face is None:
        return shape, None

    c = face_center(face)
    n = face_normal_approx(face)

    # microscopic radius: 0.2% to 1.0% of scale
    r = rng.uniform(0.002, 0.010) * scale

    # depth: blind or through
    through = rng.random() < 0.40
    if through:
        depth = 1.5 * scale  # long enough to fully pass through
    else:
        depth = rng.uniform(0.02, 0.15) * scale

    # Place cylinder so it cuts inward; offset a bit outside the face
    # Start slightly outside: -n * (small)
    start = c.add(n.multiply(-0.02 * scale))
    cyl = Part.makeCylinder(r, depth)

    rot = rotation_from_z_to_dir(n)
    cyl.Placement = App.Placement(start, rot)

    try:
        new_shape = shape.cut(cyl)
        new_shape = new_shape.removeSplitter()
    except Exception:
        return shape, None

    label = {
        "type": "hole",
        "through": bool(through),
        "radius": float(r),
        "depth": float(depth),
        "face_index": int(face_idx),
        "axis_origin": [float(start.x), float(start.y), float(start.z)],
        "axis_dir": [float(n.x), float(n.y), float(n.z)],
        "approx_location": [float(c.x), float(c.y), float(c.z)],
    }
    return new_shape, label


def add_random_fillet(shape: Part.Shape, rng: random.Random, scale: float):
    """
    Apply a fillet on one or multiple random edges.
    Returns updated shape and label dict.
    """
    edges = shape.Edges
    if not edges:
        return shape, None

    # Choose 1-3 edges
    k = rng.randint(1, 3)
    idxs = [rng.randrange(len(edges)) for _ in range(k)]
    chosen_edges = [edges[i] for i in idxs]

    # microscopic radius: 0.1% to 0.8% of scale
    r = rng.uniform(0.001, 0.008) * scale

    try:
        new_shape = shape.makeFillet(r, chosen_edges)
        new_shape = new_shape.removeSplitter()
    except Exception:
        return shape, None

    # approximate location = average edge midpoints
    mids = []
    for e in chosen_edges:
        try:
            p = e.valueAt((e.FirstParameter + e.LastParameter) / 2.0)
        except Exception:
            bb = e.BoundBox
            p = vec((bb.XMin + bb.XMax) / 2, (bb.YMin + bb.YMax) / 2, (bb.ZMin + bb.ZMax) / 2)
        mids.append(p)

    if mids:
        avg = vec(
            sum(p.x for p in mids) / len(mids),
            sum(p.y for p in mids) / len(mids),
            sum(p.z for p in mids) / len(mids),
        )
    else:
        avg = vec(0, 0, 0)

    label = {
        "type": "fillet",
        "radius": float(r),
        "edge_indices": [int(i) for i in idxs],
        "approx_location": [float(avg.x), float(avg.y), float(avg.z)],
    }
    return new_shape, label


def add_random_chamfer(shape: Part.Shape, rng: random.Random, scale: float):
    """
    Apply a chamfer on one or multiple random edges.
    Returns updated shape and label dict.
    """
    edges = shape.Edges
    if not edges:
        return shape, None

    # Choose 1-3 edges
    k = rng.randint(1, 3)
    idxs = [rng.randrange(len(edges)) for _ in range(k)]
    chosen_edges = [edges[i] for i in idxs]

    # microscopic chamfer distances: 0.2% to 1.0% of scale
    d1 = rng.uniform(0.002, 0.010) * scale
    # small variation for asym chamfer
    d2 = d1 * rng.uniform(0.8, 1.2)

    try:
        new_shape = shape.makeChamfer(d1, d2, chosen_edges)
        new_shape = new_shape.removeSplitter()
    except Exception:
        return shape, None

    # approximate location
    mids = []
    for e in chosen_edges:
        try:
            p = e.valueAt((e.FirstParameter + e.LastParameter) / 2.0)
        except Exception:
            bb = e.BoundBox
            p = vec((bb.XMin + bb.XMax) / 2, (bb.YMin + bb.YMax) / 2, (bb.ZMin + bb.ZMax) / 2)
        mids.append(p)

    if mids:
        avg = vec(
            sum(p.x for p in mids) / len(mids),
            sum(p.y for p in mids) / len(mids),
            sum(p.z for p in mids) / len(mids),
        )
    else:
        avg = vec(0, 0, 0)

    label = {
        "type": "chamfer",
        "dist_1": float(d1),
        "dist_2": float(d2),
        "edge_indices": [int(i) for i in idxs],
        "approx_location": [float(avg.x), float(avg.y), float(avg.z)],
    }
    return new_shape, label


def inject_features(shape: Part.Shape, rng: random.Random):
    """
    Inject a random number of features with random mix.
    """
    scale = bbox_diag(shape)
    if scale < 1e-6:
        return shape, []

    labels = []

    # Number of features: 2 to 10
    n_feat = rng.randint(2, 10)

    for _ in range(n_feat):
        # Choose feature type with some weights
        p = rng.random()
        if p < 0.40:
            shape, lab = add_random_hole(shape, rng, scale)
        elif p < 0.75:
            shape, lab = add_random_fillet(shape, rng, scale)
        else:
            shape, lab = add_random_chamfer(shape, rng, scale)

        if lab is not None:
            labels.append(lab)

    return shape, labels


# -----------------------------
# Export helpers
# -----------------------------
def export_step(shape: Part.Shape, filepath: str):
    """
    Export shape to STEP using a temporary FreeCAD document object.
    """
    doc = App.newDocument()
    obj = doc.addObject("Part::Feature", "Part")
    obj.Shape = shape
    doc.recompute()

    Part.export([obj], filepath)
    App.closeDocument(doc.Name)


# -----------------------------
# Main generation loop
# -----------------------------
def generate_dataset(out_dir: str, n: int, seed: int):
    ensure_dir(out_dir)

    meta = {
        "created_at": datetime.utcnow().isoformat() + "Z",
        "n_parts": int(n),
        "seed": int(seed),
        "notes": "Synthetic B-Rep STEP dataset with microscopic holes/fillets/chamfers. Labels are approximate locations and parameters.",
    }
    with open(os.path.join(out_dir, "_dataset_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    rng = random.Random(seed)

    for i in range(1, n + 1):
        part_id = f"{i:06d}"
        step_path = os.path.join(out_dir, f"part_{part_id}.step")
        label_path = os.path.join(out_dir, f"part_{part_id}_labels.json")

        # Keep trying if we hit a geometry failure
        attempts = 0
        while True:
            attempts += 1
            base = make_random_base(rng)
            base_scale = bbox_diag(base)

            # Inject features
            shaped, labels = inject_features(base, rng)

            # Basic sanity: must remain a solid
            ok = True
            try:
                ok = shaped.Solids and len(shaped.Solids) >= 1
            except Exception:
                ok = False

            if ok or attempts >= 8:
                # Export even if feature list is small; but must be at least a valid solid
                try:
                    export_step(shaped, step_path)
                    payload = {
                        "part_id": part_id,
                        "attempts": attempts,
                        "base_bbox_diag": float(base_scale),
                        "final_bbox_diag": float(bbox_diag(shaped)),
                        "n_features": int(len(labels)),
                        "features": labels,
                    }
                    with open(label_path, "w", encoding="utf-8") as f:
                        json.dump(payload, f, indent=2)
                except Exception as e:
                    # If export fails, retry
                    if attempts < 8:
                        continue
                    # Final fallback: write error label
                    with open(label_path, "w", encoding="utf-8") as f:
                        json.dump({"part_id": part_id, "error": str(e)}, f, indent=2)
                break

        if i % 50 == 0:
            App.Console.PrintMessage(f"Generated {i}/{n}\n")


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="Output directory")
    ap.add_argument("--n", type=int, default=1000, help="Number of parts to generate")
    ap.add_argument("--seed", type=int, default=42, help="Random seed")
    return ap.parse_args()


if __name__ == "__main__":
    args = parse_args()
    generate_dataset(args.out, args.n, args.seed)
    App.Console.PrintMessage("Done.\n")
