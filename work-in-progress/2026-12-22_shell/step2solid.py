"""STEP を立体ごとに三角形へ割り、manifold の立体にする。"""
import numpy as np, trimesh
from OCP.STEPControl import STEPControl_Reader
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRep import BRep_Tool
from OCP.TopLoc import TopLoc_Location
from manifold3d import Manifold, Mesh
def solids(path, tol=0.02):
    r = STEPControl_Reader(); assert r.ReadFile(str(path)) == 1; r.TransferRoots(); sh = r.OneShape()
    BRepMesh_IncrementalMesh(sh, tol, False, 0.2, True); out = []; e = TopExp_Explorer(sh, TopAbs_SOLID)
    while e.More():
        v, t = [], []; f = TopExp_Explorer(e.Current(), TopAbs_FACE)
        while f.More():
            face = TopoDS.Face(f.Current()); loc = TopLoc_Location(); tr = BRep_Tool.Triangulation_s(face, loc); T = loc.Transformation(); n = len(v)
            for i in range(1, tr.NbNodes()+1): p = tr.Node(i).Transformed(T); v.append((p.X(), p.Y(), p.Z()))
            for i in range(1, tr.NbTriangles()+1):
                a, b, c = tr.Triangle(i).Get(); t.append((n+a-1, n+b-1, n+c-1) if face.Orientation() != TopAbs_REVERSED else (n+a-1, n+c-1, n+b-1))
            f.Next()
        q = trimesh.Trimesh(np.asarray(v), np.asarray(t), process=False); q.merge_vertices(digits_vertex=4); q.update_faces(q.nondegenerate_faces()); q.remove_unreferenced_vertices()
        if q.volume < 0: q.invert()
        try: out.append(Manifold(Mesh(np.asarray(q.vertices, np.float32), np.asarray(q.faces, np.uint32))))
        except Exception: out.append(q)                 # 閉じていない立体は三角形のまま返す
        e.Next()
    return out
