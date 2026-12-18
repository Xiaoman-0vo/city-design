"""Local AutoCAD Core Console adapter. No shell, external LISP or in-place edits."""

from __future__ import annotations
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

UNITS = {"mm": 4, "m": 6}
TYPES = {"LINE", "CIRCLE", "LWPOLYLINE", "TEXT"}
TOL = 1e-7


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def discover(explicit=None):
    override = explicit or os.getenv("CITY_DESIGN_ACCORECONSOLE")
    if override:
        candidates = [Path(override).expanduser()]
    elif sys.platform == "darwin":
        candidates = sorted(
            Path("/Applications/Autodesk").glob(
                "AutoCAD */AutoCAD *.app/Contents/Helpers/AcCoreConsole.app/Contents/MacOS/AcCoreConsole"
            ),
            reverse=True,
        )
    elif sys.platform == "win32" and os.getenv("ProgramFiles"):
        candidates = sorted(
            (Path(os.environ["ProgramFiles"]) / "Autodesk").glob("AutoCAD */accoreconsole.exe"),
            reverse=True,
        )
    else:
        candidates = []
    for p in candidates:
        if (
            p.is_absolute()
            and p.name.lower() in ("accoreconsole", "accoreconsole.exe")
            and p.is_file()
            and os.access(p, os.X_OK)
        ):
            return p.resolve()
    return None


def number(n):
    if type(n) not in (int, float) or not -1e10 < n < 1e10:
        raise ValueError("Expected a finite drawing coordinate within ±1e10")
    return float(n)


def point(p):
    if not isinstance(p, list) or len(p) != 2:
        raise ValueError("Expected [x,y]")
    return [number(v) for v in p]


def layer(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_\u4e00-\u9fff-]{1,64}", name):
        raise ValueError(
            "Use a simple layer name with 1-64 ASCII letters, digits, Chinese characters, - or _"
        )
    return name


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def entity(obj):
    require(isinstance(obj, dict), "Expected object")
    kind = obj.get("type")
    require(isinstance(kind, str) and kind in TYPES, "Unsupported entity type")
    item = {"type": kind, "layer": layer(obj.get("layer", "0"))}
    if kind in ("LINE", "LWPOLYLINE"):
        pts = obj.get("points")
        require(isinstance(pts, list) and 2 <= len(pts) <= 256, "Expected 2 to 256 points")
        pts = [point(p) for p in pts]
        if kind == "LINE":
            require(len(pts) == 2, "Line needs two endpoints")
        else:
            closed = obj.get("closed", False)
            require(type(closed) is bool, "Expected Boolean closed")
            if closed and pts[0] == pts[-1]:
                pts.pop()
            require(
                not closed or len(set(map(tuple, pts))) >= 3, "Closed polyline needs three vertices"
            )
            item.update(
                closed=closed, z=number(obj.get("z", 0)), thickness=number(obj.get("thickness", 0))
            )
        require(all(math.dist(p, q) > TOL for p, q in zip(pts, pts[1:])), "Duplicate vertices")
        item["points"] = pts
    elif kind == "CIRCLE":
        item.update(center=point(obj.get("center")), radius=number(obj.get("radius")))
        require(item["radius"] > TOL, "Invalid radius")
    else:
        value = obj.get("text")
        require(
            isinstance(value, str)
            and re.fullmatch(r"[A-Za-z0-9 _.,:+/=\u4e00-\u9fff，。·（）-]{1,120}", value)
            and value.strip(),
            "Use simple letters, numbers or Chinese labels",
        )
        item.update(at=point(obj.get("at")), height=number(obj.get("height")), text=value)
        require(item["height"] > TOL, "Invalid text height")
    require(not set(obj) - set(item), "Unknown entity fields")
    return item


def scene_entities(data):
    result = [dict(type="LWPOLYLINE", layer="P001_parcel", points=data["parcel"], closed=True)]
    step = number(data["storey_height"])
    require(
        step > 0 and data.get("unit") == "m",
        "Expected metre-based demo with positive storey height",
    )
    names = set()
    require(
        isinstance(data["buildings"], list) and 0 < len(data["buildings"]) <= 1000,
        "Invalid buildings",
    )
    for b in data["buildings"]:
        require(isinstance(b, dict), "Expected building record")
        name = layer(b["feature_id"])
        require(name.upper() not in names, "Duplicate feature ID")
        names.add(name.upper())
        x, y, w, d = map(number, (b["x"], b["y"], b["width"], b["depth"]))
        floors = b["floors"]
        require(w > 0 and d > 0 and type(floors) is int and 1 <= floors <= 300, "Invalid building")
        require(len(result) + floors + 2 <= 10000, "Too many objects")
        poly = dict(
            type="LWPOLYLINE", points=[[x, y], [x + w, y], [x + w, y + d], [x, y + d]], closed=True
        )
        result.append(dict(poly, layer=name + "_footprint", thickness=step * floors))
        for k in range(floors):
            result.append(dict(poly, layer=f"{name}_floor_{k + 1:03}", z=k * step))
        result.append(
            dict(type="TEXT", layer="CD_LABEL", at=[x, y - 3], text=f"{name} {floors}F", height=2)
        )
    return result


def plan(data, editing=False):
    require(isinstance(data, dict) and data.get("unit") in ("mm", "m"), "Choose unit mm or m")
    unit = data["unit"]
    if editing:
        require(
            set(data) == {"unit", "source_sha256", "edits"}
            and isinstance(data["source_sha256"], str)
            and re.fullmatch("[a-fA-F0-9]{64}", data["source_sha256"]),
            "Expected source_sha256, edits and unit",
        )
        rows = data["edits"]
        require(isinstance(rows, list) and 0 < len(rows) <= 10000, "Invalid edits")
        seen = set()
        edits = []
        for r in rows:
            require(isinstance(r, dict), "Expected edit object")
            if set(r) == {"add"}:
                edits.append({"add": entity(r["add"])})
                continue
            handle = r.get("handle")
            require(
                isinstance(handle, str)
                and re.fullmatch("[0-9A-Fa-f]{1,16}", handle)
                and not handle.startswith("0")
                and handle.upper() not in seen,
                "Missing or duplicate handle",
            )
            handle = handle.upper()
            seen.add(handle)
            change = {"handle": handle}
            if set(r) == {"handle", "delete"} and r["delete"] is True:
                change["delete"] = True
            elif set(r) - {"handle"} and set(r) <= {"handle", "move", "layer", "text", "radius"}:
                if "text" in r:
                    change["text"] = entity(
                        {"type": "TEXT", "text": r["text"], "at": [0, 0], "height": 1}
                    )["text"]
                if "radius" in r:
                    change["radius"] = entity(
                        {"type": "CIRCLE", "radius": r["radius"], "center": [0, 0]}
                    )["radius"]
                if "move" in r:
                    change["move"] = point(r["move"])
                if "layer" in r:
                    change["layer"] = layer(r["layer"])
            else:
                raise ValueError("Use add, move, layer, text, radius or explicit delete=true")
            edits.append(change)
        return {"unit": unit, "source_sha256": data["source_sha256"].lower(), "edits": edits}
    if data.get("synthetic") is True and "buildings" in data:
        rows = scene_entities(data)
    else:
        require(set(data) == {"unit", "entities"}, "Use unit and entities")
        rows = data["entities"]
    require(isinstance(rows, list) and 0 < len(rows) <= 10000, "Expected 1 to 10000 entities")
    return {"unit": unit, "entities": [entity(r) for r in rows]}


def literal(value):
    require(not any(ord(c) < 32 for c in value), "Invalid literal")
    return '"' + value.replace("\\", "/").replace('"', '\\"') + '"'


def num(n):
    return format(n, ".12f")


def xy(p):
    return " ".join(map(num, p))


def create_lisp(o):
    k = o["type"]
    fields = f'(0 . "{k}") (100 . "AcDbEntity") (8 . "{o["layer"]}") '
    if k == "LWPOLYLINE":
        fields += f'(100 . "AcDbPolyline") (90 . {len(o["points"])}) (70 . {int(o["closed"])}) (38 . {num(o["z"])}) (39 . {num(o["thickness"])}) '
        fields += " ".join("(10 " + xy(p) + ")" for p in o["points"])
    elif k == "LINE":
        fields += f'(100 . "AcDbLine") (10 {xy(o["points"][0])} 0.0) (11 {xy(o["points"][1])} 0.0)'
    elif k == "CIRCLE":
        fields += f'(100 . "AcDbCircle") (10 {xy(o["center"])} 0.0) (40 . {num(o["radius"])})'
    else:
        fields += f"(10 {xy(o['at'])} 0.0) (40 . {num(o['height'])}) (1 . {literal(o['text'])})"
    return "(entmakex '(" + fields + "))"


AUDIT = r"""
(setvar "DIMZIN" 0)
(defun cdn (a) (rtos a 2 12))
(defun cdp (p) (strcat (cdn (car p)) "|" (cdn (cadr p)) "|" (cdn (if (caddr p) (caddr p) 0.0))))
(defun cdv (key def / val) (if (setq val (assoc key d)) (cdr val) def))
(setq f (open @AUDIT@ "w"))
(write-line (strcat "CODEPAGE|" (getvar "DWGCODEPAGE")) f)
(write-line (strcat "DWG|" (getvar "DWGNAME") "|" (itoa (getvar "INSUNITS"))) f)
(setq rec (tblnext "LAYER" T))
(while rec (write-line (strcat "LAYER|" (cdr (assoc 2 rec))) f) (setq rec (tblnext "LAYER")))
(setq ss (ssget "_X" '((410 . "Model"))) n 0)
(if ss (repeat (sslength ss) (setq d (entget (ssname ss n)) k (cdv 0 "") n (1+ n)) (write-line (strcat "OBJ|" (cdv 5 "") "|" k "|" (cdv 8 "")) f) (if (member k '("LINE" "CIRCLE" "LWPOLYLINE" "TEXT")) (progn (write-line (strcat "NORMAL|" (cdp (cdv 210 '(0.0 0.0 1.0)))) f) (foreach p d (if (or (= (car p) 10) (and (= k "LINE") (= (car p) 11))) (write-line (strcat "P|" (cdp (cdr p))) f))) (cond ((= k "LWPOLYLINE") (write-line (strcat "POLY|" (itoa (logand (cdv 70 0) 1)) "|" (cdn (cdv 38 0.0)) "|" (cdn (cdv 39 0.0)) "|" (itoa (cdv 90 0))) f)) ((= k "CIRCLE") (write-line (strcat "R|" (cdn (cdv 40 0))) f)) ((= k "TEXT") (write-line (strcat "TEXT|" (cdn (cdv 40 0)) "|" (cdv 1 "")) f)))))))
(write-line (strcat "END|" (itoa n)) f)
(close f)
(command "_.QUIT" "_Y")
"""


def read_audit(path, required_name):
    # The script reader recognizes a UTF-8 BOM. Legacy AutoLISP file output
    # uses the host's code page, even when the input script is Unicode.
    raw = path.read_bytes()
    header_line, _, body = raw.partition(b"\n")
    require(header_line.startswith(b"CODEPAGE|"), "No code page in audit")
    codepage = header_line.decode("ascii").strip().split("|", 1)[1].upper()
    if codepage in ("UTF-8", "UTF8", "ANSI_65001"):
        encoding = "utf-8-sig"
    elif re.fullmatch("ANSI_[0-9]{3,4}", codepage):
        encoding = "cp" + codepage[5:]
    elif body.isascii():
        encoding = "ascii"
    else:
        raise ValueError("Unsupported audit codepage: " + codepage)
    try:
        rows = body.decode(encoding).splitlines()
    except LookupError as exc:
        raise ValueError("Unsupported audit encoding") from exc
    header = rows[0].split("|") if rows else []
    require(
        len(header) == 3
        and header[0] == "DWG"
        and header[1].casefold() == required_name.casefold(),
        "Wrong drawing or missing audit header",
    )
    objects = {}
    layers = []
    o = None
    for line in rows[1:-1]:
        kind, _, rest = line.partition("|")
        if kind == "LAYER":
            require(o is None, "Unexpected layer after entities")
            layers.append(rest)
        elif kind == "OBJ":
            handle, k, lay = rest.split("|", 2)
            require(re.fullmatch("[0-9A-F]+", handle) and handle not in objects, "Invalid handle")
            o = objects[handle] = {"type": k, "layer": lay}
        elif o is None:
            raise ValueError("Missing entity header")
        elif kind in ("P", "NORMAL"):
            values = [number(float(i)) for i in rest.split("|")]
            require(len(values) == 3, "Wrong point dimension")
            if kind == "P":
                o.setdefault("points", []).append(values)
            else:
                o["normal"] = values
        elif kind == "POLY":
            closed, z, h, count = rest.split("|")
            require(len(o.get("points", [])) == int(count), "Incomplete polyline")
            o.update(closed=bool(int(closed)), z=number(float(z)), thickness=number(float(h)))
        elif kind == "R":
            o["radius"] = number(float(rest))
        elif kind == "TEXT":
            height, txt = rest.split("|", 1)
            o.update(text=txt, height=number(float(height)))
        else:
            raise ValueError("Unexpected audit data")
    require(rows[-1] == f"END|{len(objects)}" and layers, "Incomplete native readback")
    for o in objects.values():
        k = o["type"]
        if k in TYPES:
            require(
                "normal" in o
                and len(o.get("points", []))
                == {"CIRCLE": 1, "TEXT": 1, "LINE": 2}.get(k, len(o.get("points", []))),
                "Incomplete geometry",
            )
            require(
                {
                    "LINE": set(),
                    "LWPOLYLINE": {"closed", "z", "thickness"},
                    "TEXT": {"text", "height"},
                    "CIRCLE": {"radius"},
                }[k]
                <= o.keys(),
                "Missing entity properties",
            )
    return {"insunits": int(header[2]), "layers": layers, "entities": objects}


def expected(o):
    row = dict(o)
    pts = row.pop("points", None)
    if pts is None:
        pts = [row.pop("center" if "center" in row else "at")]
    row.update(points=[[*p, 0.0] for p in pts], normal=[0, 0, 1])
    return row


def same(a, b):
    if isinstance(a, dict):
        return (
            isinstance(b, dict)
            and a.keys() == b.keys()
            and all(same(v, b[k]) for k, v in a.items())
        )
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if type(a) in (int, float):
        return type(b) in (int, float) and abs(a - b) <= TOL
    return a == b


def instructions(job, before):
    import copy

    edits = job.get("edits") or [{"add": o} for o in job["entities"]]
    want = copy.deepcopy(before["entities"])
    layers = {n.upper(): n for n in before["layers"]}
    additions = []
    lines = []
    for e in edits:
        new = e.get("add", e).get("layer")
        if new:
            if new.upper() in layers:
                require(layers[new.upper()] == new, "Use the exact existing layer case")
            else:
                layers[new.upper()] = new
                lines.append(
                    f"""(if (not (tblsearch "LAYER" "{new}")) (entmake '((0 . "LAYER") (100 . "AcDbSymbolTableRecord") (100 . "AcDbLayerTableRecord") (2 . "{new}") (70 . 0) (62 . 7) (6 . "Continuous"))))"""
                )
        if "add" in e:
            additions.append(expected(e["add"]))
            lines.append(f"(setq obj {create_lisp(e['add'])})")
            lines.append(
                '(if obj (write-line (cdr (assoc 5 (entget obj))) f) (write-line "ERROR" f))'
            )
            continue
        h = e["handle"]
        o = want.get(h)
        require(
            o and o["type"] in TYPES and same(o["normal"], [0, 0, 1]),
            "Missing or unsupported target " + h,
        )
        lines.append(f'(setq obj (handent "{h}") d (entget obj))')
        if "delete" in e:
            del want[h]
            lines.append("(entdel obj)")
            continue
        if "move" in e:
            dx, dy = e["move"]
            for pt in o["points"]:
                pt[0] += dx
                pt[1] += dy
            lines.append(
                f"""(setq d (mapcar '(lambda (p) (if (member (car p) '(10 11)) (cons (car p) (mapcar '+ (cdr p) '({num(dx)} {num(dy)} 0.0))) p)) d))"""
            )
        if new:
            o["layer"] = new
            lines.append(f"""(setq d (subst '(8 . "{new}") (assoc 8 d) d))""")
        for field, kind, code in [("text", "TEXT", 1), ("radius", "CIRCLE", 40)]:
            if field not in e:
                continue
            require(o["type"] == kind, "Incompatible change for " + h)
            o[field] = e[field]
            val = literal(e[field]) if field == "text" else num(e[field])
            lines.append(f"(setq d (subst (cons {code} {val}) (assoc {code} d) d))")
        lines.append("(entmod d)")
    return lines, want, additions


def native(core, root, stage, script, source, timeout):
    scr = root / (stage + ".scr")
    scr.write_text(script.strip() + "\n", encoding="utf-8-sig")
    cmd = [str(core), "/s", str(scr)]
    if source:
        cmd.extend(["/i", str(source)])
    with (root / (stage + ".log")).open("xb") as log:
        subprocess.run(
            cmd,
            check=True,
            timeout=timeout,
            cwd=root,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
        )


def audit(core, root, stage, source, timeout):
    path = root / (stage + ".txt")
    # The host may touch its opened file even during an inventory.
    # Give the auditing process its own disposable snapshot.
    snapshot = root / (stage + ".dwg")
    prev = digest(source)
    shutil.copyfile(source, snapshot)
    require(prev == digest(snapshot), "Audit snapshot mismatch")
    native(core, root, stage, AUDIT.replace("@AUDIT@", literal(path.as_posix())), snapshot, timeout)
    require(prev == digest(source), "Drawing changed during audit")
    return read_audit(path, snapshot.name)


def run_native(core, root, job, source, timeout):
    dwg = root / "design.dwg"
    if source:
        shutil.copyfile(source, dwg)
        require(digest(source) == digest(dwg), "Source changed during copy")
        if job:
            require(job["source_sha256"] == digest(dwg), "Stale source SHA-256")
        before = audit(core, root, "before", dwg, timeout)
        if not job:
            return before
        require(before["insunits"] == UNITS[job["unit"]], "Drawing unit mismatch")
    else:
        before = {"entities": {}, "layers": ["0"]}
    lines, want, additions = instructions(job, before)
    handles = root / "created.txt"
    setup = ['(setvar "CMDECHO" 0)', f'(setq f (open {literal(handles.as_posix())} "w"))']
    if not source:
        setup.append(f'(setvar "INSUNITS" {UNITS[job["unit"]]})')
    save = (
        ["(close f)", '(command "_.QSAVE")']
        if source
        else [
            "(close f)",
            '(command "_.ZOOM" "_E")',
            f'(command "_.QSAVE" {literal(dwg.as_posix())})',
        ]
    )
    script = "\n".join(setup + lines + save + ['(command "_.QUIT")'])
    native(core, root, "write", script, dwg if source else None, timeout)
    ids = handles.read_text().splitlines()
    require(len(ids) == len(additions), "Missing creation receipt")
    for k, record in zip(ids, additions):
        require(
            re.fullmatch("[0-9A-F]+", k) and k not in before["entities"] and k not in want,
            "Invalid created handle",
        )
        want[k] = record
    require(dwg.is_file() and dwg.stat().st_size > 0, "DWG not saved")
    after = audit(core, root, "reopen", dwg, timeout)
    require(after["insunits"] == UNITS[job["unit"]], "Saved units differ")
    require(set(before["layers"]) <= set(after["layers"]), "Lost existing layers")
    require({o["layer"] for o in want.values()} <= set(after["layers"]), "Missing output layer")
    require(want.keys() == after["entities"].keys(), "Model-space handle set mismatch")
    for k, o in want.items():
        require(same(o, after["entities"][k]), "Readback mismatch on handle " + k)
    return dict(after, created=ids)


def configure(parser):
    parser.add_argument("action", choices=["doctor", "create", "inspect", "edit"])
    parser.add_argument("--input", type=Path, help="Drawing JSON or edit request")
    parser.add_argument("--source", type=Path, help="Existing trusted DWG to copy")
    parser.add_argument("--output", type=Path, help="New directory")
    parser.add_argument("--console", help="Absolute Core Console executable path")
    parser.add_argument("--execute", action="store_true", help="Launch native software")
    parser.add_argument("--timeout", type=int, default=90)


def run(args):
    core = discover(args.console)
    if args.action == "doctor":
        return {
            "status": "FOUND" if core else "NOT_FOUND",
            "executable": str(core) if core else None,
            "native_tested": False,
        }
    source = args.source
    require(
        bool(source) == (args.action in ("inspect", "edit")), "Use --source only for inspect/edit"
    )
    require(
        bool(args.input) == (args.action in ("create", "edit")), "Use --input only for create/edit"
    )
    require(1 <= args.timeout <= 600, "Timeout must be 1 to 600 seconds per process")
    if source:
        require(source.is_file() and source.suffix.lower() == ".dwg", "Expected a DWG file")
        source = source.resolve()
    prev = digest(source) if source else None
    job = None
    if args.input:
        require(args.input.is_file(), "Expected JSON file")
        job = plan(json.loads(args.input.read_text(encoding="utf-8-sig")), args.action == "edit")
        if source:
            require(prev == job["source_sha256"], "Stale source SHA-256")
    receipt = {
        "action": args.action,
        "source_sha256": prev,
        "status": "PLAN_ONLY",
        "native_verified": False,
    }
    if job:
        receipt.update(unit=job["unit"], operations=len(job.get("entities", job.get("edits"))))
    if not args.execute:
        if job:
            receipt["plan"] = job
        return receipt
    require(core, "Core Console unavailable. Provide --console or CITY_DESIGN_ACCORECONSOLE")
    require(args.output, "Use --output with a fresh directory")
    out = args.output.expanduser().absolute()
    out.mkdir(parents=True, exist_ok=False, mode=0o700)

    def write(name, obj):
        with (out / name).open("x", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)

    write("plan.json", job or receipt)
    receipt["plan_sha256"] = digest(out / "plan.json")
    receipt["scope"] = "Top-level Model space handles, type, layer and supported properties only"
    receipt["status"] = "FAILED"
    try:
        with tempfile.TemporaryDirectory(prefix="citycad-") as tmp:
            root = Path(tmp).resolve()
            try:
                result = run_native(core, root, job, source, args.timeout)
                if source:
                    require(prev == digest(source), "Original DWG changed")
                write("entities.json", result)
                if job:
                    path = out / "design.dwg"
                    with path.open("xb") as dst, (root / "design.dwg").open("rb") as src:
                        shutil.copyfileobj(src, dst)
                    require(digest(path) == digest(root / "design.dwg"), "DWG transfer failed")
                    receipt["dwg_sha256"] = digest(path)
                receipt.update(
                    status="READBACK_PASSED",
                    native_verified=True,
                    entity_count=len(result["entities"]),
                    layer_count=len(result["layers"]),
                    insunits=result["insunits"],
                )
            finally:
                for file in root.iterdir():
                    if (
                        file.suffix in (".scr", ".log", ".txt")
                        and file.is_file()
                        and not file.is_symlink()
                    ):
                        with file.open("rb") as src, (out / file.name).open("xb") as dst:
                            shutil.copyfileobj(src, dst)
    except subprocess.TimeoutExpired as e:
        receipt.update(status="TIMEOUT_UNCERTAIN", native_verified=False)
        raise RuntimeError("TIMEOUT_UNCERTAIN: inspect logs before retrying") from e
    except (OSError, ValueError, RuntimeError) as e:
        receipt["reason"] = str(e)
        raise
    except subprocess.CalledProcessError as e:
        receipt["exit_code"] = e.returncode
        raise RuntimeError(f"Core Console exited with code {e.returncode}") from e
    finally:
        write("verification.json", receipt)
    return receipt
