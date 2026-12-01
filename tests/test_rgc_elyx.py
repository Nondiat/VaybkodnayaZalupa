import ast
import builtins
import math
import os
import random
import re
import tempfile
import threading
import types
import unittest
import zipfile
from collections import namedtuple
from contextlib import suppress
from pathlib import Path
from types import SimpleNamespace

REPO_ROOT = Path(__file__).resolve().parent.parent
ELYX_SRC = REPO_ROOT / "rgc_elyx"
ELYX_ARCHIVE = REPO_ROOT / "plugins" / "ROFLquotecreate.elyx"


def _extract_defs(file_path: Path, names: set[str], extra_globals: dict | None = None) -> dict:
    """Compile and execute selected top-level function/class/assign definitions from a module in isolation."""
    src = file_path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(file_path))
    selected = []
    found = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names:
            selected.append(node)
            found.add(node.name)
        elif isinstance(node, ast.Assign):
            assigned = {t.id for t in node.targets if isinstance(t, ast.Name)}
            if assigned & names:
                selected.append(node)
                found |= (assigned & names)
    missing = names - found
    if missing:
        raise AssertionError(f"Missing definitions {missing} in {file_path}")
    mod = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod)
    ns = dict(extra_globals or {})
    exec(compile(mod, str(file_path), "exec"), ns)
    return ns


def _parse_simple_yaml(text: str) -> dict:
    """Minimal parser for flat + list YAML keys used in refmap.yml and metainfo.yml."""
    out = {}
    cur_list_key = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- ") and cur_list_key is not None:
            out[cur_list_key].append(line[2:].strip().strip('"').strip("'"))
            continue
        cur_list_key = None
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip()
            if not v:
                out[k] = []
                cur_list_key = k
            else:
                out[k] = v.strip('"').strip("'")
    return out


class TestRGCElyx(unittest.TestCase):
    def test_01_elyx_archive_structure_and_metadata(self):
        self.assertTrue(ELYX_ARCHIVE.is_file(), f"Archive missing: {ELYX_ARCHIVE}")
        with zipfile.ZipFile(ELYX_ARCHIVE, "r") as zf:
            names = set(zf.namelist())
            for req in ("refmap.yml", "metainfo.yml", "main.py", "src/__init__.py"):
                self.assertIn(req, names)
            for n in names:
                self.assertNotIn("__pycache__", n)
                self.assertFalse(n.endswith(".pyc"))
            expected_modules = {
                "src/anim.py", "src/custom_dialog.py", "src/custom_media.py",
                "src/dialog_chrome.py", "src/entities.py", "src/env.py", "src/masks.py",
                "src/peers.py", "src/plugin.py", "src/proxies.py", "src/redact_pane.py",
                "src/redactions.py", "src/renderer.py", "src/sheet.py",
                "src/watermark.py",
            }
            self.assertTrue(expected_modules.issubset(names), f"Missing modules: {expected_modules - names}")

            refmap = _parse_simple_yaml(zf.read("refmap.yml").decode("utf-8"))
            self.assertEqual(refmap.get("metainfo"), "metainfo.yml")
            self.assertEqual(refmap.get("main"), "main.py")

            meta = _parse_simple_yaml(zf.read("metainfo.yml").decode("utf-8"))
            self.assertEqual(meta.get("id"), "ROFLquotecreate")
            self.assertRegex(meta["id"], r"^[a-zA-Z0-9_]{2,32}$")
            self.assertEqual(meta.get("name"), "ROFL giga quote")
            self.assertEqual(meta.get("version"), "4.0")
            self.assertEqual(meta.get("author"), "@itskotovski & @JasonVurhyz & @Nondiat & 4 Neon & 4 hydrogen")
            self.assertTrue(meta.get("min_version"))

            main_src = zf.read("main.py").decode("utf-8")
            self.assertIn("QuotePlugin", main_src)

    def test_02_ast_imports_zero_undefined_and_acyclic(self):
        py_files = sorted(ELYX_SRC.rglob("*.py"))
        py_files = [p for p in py_files if p.name != "build_elyx.py" and "__pycache__" not in p.parts]
        self.assertEqual(len(py_files), 17)

        exports = {}
        trees = {}
        edges = {}
        for fp in py_files:
            rel = fp.relative_to(ELYX_SRC).as_posix()
            mod_name = rel[:-3].replace("/", ".")
            if mod_name.endswith(".__init__"):
                mod_name = mod_name[:-9]
            tree = ast.parse(fp.read_text(encoding="utf-8"), filename=rel)
            trees[mod_name] = (fp, tree)
            defined = set()
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    defined.add(node.name)
                elif isinstance(node, ast.Assign):
                    for t in node.targets:
                        for n in ast.walk(t):
                            if isinstance(n, ast.Name):
                                defined.add(n.id)
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                    defined.add(node.target.id)
                elif isinstance(node, ast.Import):
                    for a in node.names:
                        defined.add(a.asname or a.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom):
                    for a in node.names:
                        defined.add(a.asname or a.name)
            exports[mod_name] = defined

        # Verify internal imports exist and build dependency graph
        for mod_name, (fp, tree) in trees.items():
            deps = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("src."):
                    target = node.module
                    self.assertIn(target, exports, f"{mod_name} imports unknown module {target}")
                    deps.add(target)
                    for a in node.names:
                        self.assertIn(
                            a.name, exports[target],
                            f"{mod_name} imports missing symbol '{a.name}' from {target}",
                        )
            edges[mod_name] = deps

        # Detect cycles via DFS
        visiting, visited = set(), set()

        def dfs(u):
            visiting.add(u)
            for v in edges.get(u, ()):
                self.assertNotIn(v, visiting, f"Circular import detected involving {u} -> {v}")
                if v not in visited:
                    dfs(v)
            visiting.remove(u)
            visited.add(u)

        for m in edges:
            if m not in visited:
                dfs(m)

        # Verify zero unresolved global names using symtable-equivalent AST scope check
        builtin_names = set(dir(builtins)) | {"__name__", "__file__", "__doc__", "__package__", "__all__"}

        def check_scope(node, enclosing_bound):
            local_bound = set()
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                args = node.args
                for a in args.posonlyargs + args.args + args.kwonlyargs:
                    local_bound.add(a.arg)
                if args.vararg:
                    local_bound.add(args.vararg.arg)
                if args.kwarg:
                    local_bound.add(args.kwarg.arg)
            if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                for gen in node.generators:
                    for n in ast.walk(gen.target):
                        if isinstance(n, ast.Name):
                            local_bound.add(n.id)

            # Collect assignments in current scope without descending into nested scopes
            def collect_locals(stmts):
                for s in stmts:
                    if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        local_bound.add(s.name)
                    elif isinstance(s, ast.Import):
                        for a in s.names:
                            local_bound.add(a.asname or a.name.split(".")[0])
                    elif isinstance(s, ast.ImportFrom):
                        for a in s.names:
                            local_bound.add(a.asname or a.name)
                    elif isinstance(s, ast.ExceptHandler):
                        if s.name:
                            local_bound.add(s.name)
                        collect_locals(s.body)
                    elif isinstance(s, (ast.Name,)) and isinstance(s.ctx, (ast.Store, ast.Del)):
                        local_bound.add(s.id)
                    elif not isinstance(s, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                        for child in ast.iter_child_nodes(s):
                            collect_locals([child])

            body_nodes = (
                [node.body] if isinstance(node, ast.Lambda)
                else list(ast.iter_child_nodes(node))
            )
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                collect_locals(node.body)
            elif isinstance(node, ast.Lambda):
                collect_locals([node.body])

            bound = enclosing_bound | local_bound
            unresolved = []

            def walk_expr(cur):
                if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    for d in cur.decorator_list:
                        walk_expr(d)
                    for d in cur.args.defaults + [x for x in cur.args.kw_defaults if x is not None]:
                        walk_expr(d)
                    unresolved.extend(check_scope(cur, bound))
                    return
                if isinstance(cur, ast.ClassDef):
                    for b in cur.bases + cur.decorator_list:
                        walk_expr(b)
                    unresolved.extend(check_scope(cur, bound))
                    return
                if isinstance(cur, ast.Lambda):
                    for d in cur.args.defaults + [x for x in cur.args.kw_defaults if x is not None]:
                        walk_expr(d)
                    unresolved.extend(check_scope(cur, bound))
                    return
                if isinstance(cur, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                    unresolved.extend(check_scope(cur, bound))
                    return
                if isinstance(cur, ast.Name) and isinstance(cur.ctx, ast.Load):
                    if cur.id not in bound and cur.id not in builtin_names:
                        unresolved.append((cur.lineno, cur.id))
                    return
                for ch in ast.iter_child_nodes(cur):
                    walk_expr(ch)

            if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                for stmt in node.body:
                    walk_expr(stmt)
            else:
                for ch in body_nodes:
                    walk_expr(ch)
            return unresolved

        for mod_name, (fp, tree) in trees.items():
            missing = check_scope(tree, set())
            self.assertEqual(missing, [], f"Unresolved names in {mod_name}: {missing}")

    def test_03_chaquopy_and_xposed_hygiene(self):
        proxies_src = (ELYX_SRC / "src" / "proxies.py").read_text(encoding="utf-8")
        # Hook methods must clean up param in finally block to avoid JNI global ref leaks
        self.assertIn("del param", proxies_src)
        self.assertIn("SimpleTextWatcher", proxies_src)

        # Strong refs for proxies / dialogs & lifecycle hooks present
        sheet_src = (ELYX_SRC / "src" / "sheet.py").read_text(encoding="utf-8")
        self.assertIn("make_scaled_anim_plan", sheet_src)
        self.assertIn("recycle_anim_plan_overlays", sheet_src)
        self.assertIn("setTag(", sheet_src)

        dialog_src = (ELYX_SRC / "src" / "custom_dialog.py").read_text(encoding="utf-8")
        self.assertIn("open_sticker_picker", dialog_src)
        self.assertIn("SimpleTextWatcher", dialog_src)
        self.assertIn("prompt_voice_message", dialog_src)
        self.assertIn("pick_round_video", dialog_src)
        self.assertIn("prompt_document_message", dialog_src)

        plugin_src = (ELYX_SRC / "src" / "plugin.py").read_text(encoding="utf-8")
        self.assertIn("def on_plugin_load(", plugin_src)
        self.assertIn("def on_plugin_unload(", plugin_src)

        # Ensure no unsafe eval/os.system calls anywhere in plugin code
        for fp in ELYX_SRC.rglob("*.py"):
            if fp.name == "build_elyx.py":
                continue
            txt = fp.read_text(encoding="utf-8")
            self.assertNotIn("os.system(", txt, f"Unsafe os.system in {fp}")

    def test_04_compute_sticker_time_layout(self):
        ns = _extract_defs(ELYX_SRC / "src" / "renderer.py", {"compute_sticker_time_layout"})
        fn = ns["compute_sticker_time_layout"]
        dp_fn = lambda v: int(round(v * 3))  # xxhdpi (density=3)

        # 1. Wide incoming sticker: timestamp pill fits inside sticker cleanly
        tx, pl, pr, pb = fn(
            p_l=40, p_t=20, p_r=540, p_b=520,
            time_x=560, time_w=90, outgoing=False,
            cell_w=600, cell_h=540, dp_fn=dp_fn,
        )
        self.assertGreaterEqual(pl, 40)
        self.assertLessEqual(pr, 540)
        self.assertGreater(tx, 40)
        self.assertEqual(pb, 540)

        # 2. Wide outgoing sticker (needs extra 24dp check mark space): still fits inside
        tx_o, pl_o, pr_o, pb_o = fn(
            p_l=40, p_t=20, p_r=540, p_b=520,
            time_x=550, time_w=90, outgoing=True,
            cell_w=600, cell_h=540, dp_fn=dp_fn,
        )
        self.assertGreaterEqual(pl_o, 40)
        self.assertLessEqual(pr_o, 540)
        self.assertLess(tx_o, tx)  # shifted left to accommodate check marks

        # 3. Narrow sticker: pill cannot fit inside sticker, bounds expand safely without clipping
        tx_n, pl_n, pr_n, pb_n = fn(
            p_l=20, p_t=10, p_r=110, p_b=160,
            time_x=130, time_w=100, outgoing=True,
            cell_w=320, cell_h=170, dp_fn=dp_fn,
        )
        self.assertGreaterEqual(pl_n, 0)
        self.assertLessEqual(pr_n, 320)
        self.assertGreater(pr_n - pl_n, 100)  # full pill width preserved

        # 4. Bottom overflow: photo_bottom near bottom of cell expands pill_b
        _, _, _, pb_ov = fn(
            p_l=20, p_t=10, p_r=400, p_b=400,
            time_x=300, time_w=80, outgoing=False,
            cell_w=420, cell_h=380, dp_fn=dp_fn,
            photo_bottom=410, time_h=dp_fn(22),
        )
        self.assertGreater(pb_ov, 380)

    def test_05_generate_voice_waveform(self):
        ns = _extract_defs(
            ELYX_SRC / "src" / "custom_media.py",
            {"generate_voice_waveform"},
            {"random": random, "math": math},
        )
        gen = ns["generate_voice_waveform"]
        wf1 = gen(duration_sec=12, seed=42, samples=100)
        wf2 = gen(duration_sec=12, seed=42, samples=100)
        wf3 = gen(duration_sec=12, seed=99, samples=100)
        self.assertEqual(len(wf1), 63)  # ceil(100 * 5 / 8) == 63
        self.assertEqual(wf1, wf2)      # deterministic
        self.assertNotEqual(wf1, wf3)   # different seed -> different wave

        # Unpack all 100 5-bit samples and verify bounds [2..31]
        for idx in range(100):
            bit_pos = idx * 5
            byte_idx = bit_pos // 8
            bit_off = bit_pos % 8
            val = (wf1[byte_idx] >> bit_off) & 0x1F
            if bit_off > 3:
                val |= (wf1[byte_idx + 1] << (8 - bit_off)) & 0x1F
            self.assertGreaterEqual(val, 2)
            self.assertLessEqual(val, 31)

    def test_06_detect_media_kind(self):
        ns = _extract_defs(
            ELYX_SRC / "src" / "anim.py",
            {"detect_media_kind"},
            {
                "os": os,
                "suppress": suppress,
                "safe_pil": lambda: None,
                "VIDEO_EXTS": {"mp4", "mov", "mkv", "webm", "m4v", "3gp", "avi"},
            },
        )
        detect = ns["detect_media_kind"]
        with tempfile.TemporaryDirectory() as td:
            cases = [
                ("sticker.tgs", b"\x1f\x8b\x08\x00" + b"\x00" * 12, "", ("tgs", "tgs")),
                ("video.webm", b"\x1a\x45\xdf\xa3" + b"\x00" * 12, "", ("video", "webm")),
                ("clip.mp4", b"\x00\x00\x00\x18ftypisom" + b"\x00" * 4, "", ("video", "mp4")),
                ("anim.gif", b"GIF89a" + b"\x00" * 10, "image/gif", ("gif", "gif")),
                ("pic.webp", b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 4, "", ("image", "webp")),
                ("img.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 8, "", ("image", "png")),
            ]
            for name, payload, mime, expected in cases:
                fp = os.path.join(td, name)
                with open(fp, "wb") as f:
                    f.write(payload)
                self.assertEqual(detect(fp, mime), expected, f"Failed for {name}")

    def test_07_anim_slots_shift_scale_and_overlay_cleanup(self):
        class FakePath:
            def __init__(self, ops=None):
                self.ops = list(ops or [])

        slot_ns = _extract_defs(
            ELYX_SRC / "src" / "env.py",
            {"AnimSlot", "AnimPlan", "BmpRef"},
            {
                "namedtuple": namedtuple,
                "threading": threading,
                "safe": lambda fn, default=None: fn() if callable(fn) else default,
            },
        )
        AnimSlot = slot_ns["AnimSlot"]
        AnimPlan = slot_ns["AnimPlan"]
        BmpRef = slot_ns["BmpRef"]

        mask_ns = _extract_defs(
            ELYX_SRC / "src" / "masks.py",
            {"_shift_overlay", "_scale_overlay", "_shift_clip_rect", "_scale_clip_rect", "shift_anim_slots", "scale_anim_slots"},
            {
                "AnimSlot": AnimSlot,
                "box": lambda l, t, r, b: (int(l), int(t), int(r), int(b)) if r > l and b > t else None,
                "shift_path": lambda p, dx, dy: FakePath(p.ops + [("shift", dx, dy)]) if p else None,
                "Matrix": type("Matrix", (), {"setScale": lambda self, sx, sy: None}),
                "Path": lambda p: FakePath(p.ops),
                "jfloat": float,
            },
        )
        anim_ns = _extract_defs(
            ELYX_SRC / "src" / "anim.py",
            {"recycle_anim_plan_overlays"},
            {"safe": lambda fn, default=None: fn() if callable(fn) else default},
        )

        class FakeBmp:
            def __init__(self, w=100, h=100):
                self.w, self.h = w, h
                self.recycled = 0
            def isRecycled(self):
                return self.recycled > 0
            def recycle(self):
                self.recycled += 1

        ov_bmp = FakeBmp(60, 24)
        ov = (40.0, 80.0, 60.0, 24.0, ov_bmp)
        s0 = AnimSlot(
            bounds=(10, 20, 110, 120), erase_bounds=(10, 20, 110, 120),
            media_path="/tmp/sticker.webm", src_rect=None, circle=False, radius=0.0,
            bg=0, shape=None, is_media=True, slot_key=("k", 1),
            fit_mode="contain", overlay_bmp=ov,
        )
        shifted = mask_ns["shift_anim_slots"]([s0], 15, 25)
        self.assertEqual(len(shifted), 1)
        s1 = shifted[0]
        self.assertEqual(s1.bounds, (25, 45, 125, 145))
        self.assertEqual(s1.fit_mode, "contain")
        self.assertEqual(s1.overlay_bmp[:4], (55.0, 105.0, 60.0, 24.0))
        self.assertIs(s1.overlay_bmp[4], ov_bmp)
        self.assertTrue(s1.is_media)
        self.assertEqual(s1.slot_key, ("k", 1))

        scaled = mask_ns["scale_anim_slots"]([s1], 0.5)
        s2 = scaled[0]
        self.assertEqual(s2.bounds, (12, 22, 62, 72))
        self.assertEqual(s2.fit_mode, "contain")
        self.assertEqual(s2.overlay_bmp[:4], (27.5, 52.5, 30.0, 12.0))
        self.assertIs(s2.overlay_bmp[4], ov_bmp)
        self.assertTrue(s2.is_media)
        self.assertEqual(s2.slot_key, ("k", 1))

        # Test overlay recycling
        base = FakeBmp(500, 500)
        plan = AnimPlan(base, [s2], 1, SimpleNamespace(), 0)
        anim_ns["recycle_anim_plan_overlays"](plan)
        self.assertEqual(ov_bmp.recycled, 1)
        # Idempotent second call must not recycle again (isRecycled() is True)
        anim_ns["recycle_anim_plan_overlays"](plan)
        self.assertEqual(ov_bmp.recycled, 1)

        # Test BmpRef refcount lifecycle (retain/release without double-free)
        b = FakeBmp(200, 200)
        ref = BmpRef(b)
        self.assertIs(ref.retain(), b)
        ref.release()
        self.assertEqual(b.recycled, 0)
        ref.release()
        self.assertEqual(b.recycled, 1)
        self.assertIsNone(ref.retain())
        # Extra release after zero must not double-recycle
        ref.release()
        self.assertEqual(b.recycled, 1)

    def test_08_rescale_clamp_keeps_gif_slots_aligned(self):
        """Regression test: >3 GIFs at 3x scale hits rescale()'s 8192px cap; slots must use actual (sx, sy)."""
        class FakeBmp:
            def __init__(self, w, h):
                self.w, self.h = int(w), int(h)
                self.recycled = 0
            def getWidth(self): return self.w
            def getHeight(self): return self.h
            def recycle(self): self.recycled += 1

        class FakeBitmap:
            @staticmethod
            def createScaledBitmap(bmp, w, h, filt):
                return FakeBmp(w, h)

        env_ns = _extract_defs(
            ELYX_SRC / "src" / "env.py",
            {"AnimSlot", "AnimPlan", "rescale", "swap"},
            {
                "namedtuple": namedtuple,
                "math": math,
                "Bitmap": FakeBitmap,
                "safe": lambda fn, default=None: fn() if callable(fn) else default,
            },
        )
        AnimSlot = env_ns["AnimSlot"]
        AnimPlan = env_ns["AnimPlan"]
        rescale = env_ns["rescale"]
        swap = env_ns["swap"]

        mask_ns = _extract_defs(
            ELYX_SRC / "src" / "masks.py",
            {"_shift_overlay", "_scale_overlay", "_shift_clip_rect", "_scale_clip_rect", "shift_anim_slots", "scale_anim_slots"},
            {
                "AnimSlot": AnimSlot,
                "box": lambda l, t, r, b: (int(l), int(t), int(r), int(b)) if r > l and b > t else None,
                "shift_path": lambda p, dx, dy: p,
                "Matrix": type("Matrix", (), {"setScale": lambda self, sx, sy: None}),
                "Path": lambda p: p,
                "jfloat": float,
            },
        )
        scale_anim_slots = mask_ns["scale_anim_slots"]

        # Simulate 4 GIFs stacked vertically (1080 x 3600) at 3x scale -> clamped to 8192px height
        old_w, old_h = 1080, 3600
        final = FakeBmp(old_w, old_h)
        slots = [
            AnimSlot(
                bounds=(80, 100 + i * 860, 780, 820 + i * 860),
                erase_bounds=None, media_path=f"/tmp/g{i}.mp4", src_rect=None,
                circle=False, radius=18, bg=None, shape=None,
                is_media=True, slot_key=("g", i), fit_mode="cover",
            )
            for i in range(4)
        ]

        # Run the exact render_plan scaling logic
        factor = 3.0
        final = swap(final, rescale(final, factor))
        sx = final.getWidth() / float(old_w)
        sy = final.getHeight() / float(old_h)
        eff = min(sx, sy)
        scaled_slots = scale_anim_slots(slots, sx, sy)

        self.assertEqual(final.getHeight(), 8192)
        self.assertLess(eff, 2.3)  # clamped well below 3.0
        for orig, sc in zip(slots, scaled_slots):
            self.assertAlmostEqual(sc.bounds[0], orig.bounds[0] * sx, delta=1)
            self.assertAlmostEqual(sc.bounds[1], orig.bounds[1] * sy, delta=1)
            self.assertAlmostEqual(sc.bounds[2], orig.bounds[2] * sx, delta=1)
            self.assertAlmostEqual(sc.bounds[3], orig.bounds[3] * sy, delta=1)
            self.assertLessEqual(sc.bounds[2], final.getWidth())
            self.assertLessEqual(sc.bounds[3], final.getHeight())

        # Verify renderer.py actually uses final.getWidth()/old_w and not raw scale_anim_slots(slots, factor)
        renderer_src = (ELYX_SRC / "src" / "renderer.py").read_text(encoding="utf-8")
        self.assertNotIn("scale_anim_slots(slots, factor)", renderer_src)
        self.assertIn("scale_anim_slots(slots, sx, sy)", renderer_src)
        self.assertIn("ph_rec.setAlpha(0.0)", renderer_src)

    def test_09_peer_picker_callsites_and_search_ranking(self):
        # 1. Verify every open_peer_picker(...) call passes (ctx, provider, title, account) + on_picked=
        found_calls = 0
        for fp in sorted((ELYX_SRC / "src").rglob("*.py")):
            tree = ast.parse(fp.read_text(encoding="utf-8"), filename=str(fp))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "open_peer_picker":
                    found_calls += 1
                    self.assertGreaterEqual(
                        len(node.args), 4,
                        f"open_peer_picker at {fp.name}:{node.lineno} must pass (ctx, provider, title, account)",
                    )
                    kw_names = {kw.arg for kw in node.keywords}
                    self.assertIn(
                        "on_picked", kw_names,
                        f"open_peer_picker at {fp.name}:{node.lineno} must pass on_picked=",
                    )
        self.assertGreaterEqual(found_calls, 5)

        # 2. Test classify_peer_input and score_peer_match
        class FakeUser:
            def __init__(self, uid, username="", first_name="", last_name="", deleted=False):
                self.id = uid
                self.username = username
                self.first_name = first_name
                self.last_name = last_name
                self.deleted = deleted

        class FakeChat:
            def __init__(self, cid, username="", title=""):
                self.id = cid
                self.username = username
                self.title = title

        FakeTLRPC = SimpleNamespace(User=FakeUser, Chat=FakeChat)
        peers_ns = _extract_defs(
            ELYX_SRC / "src" / "peers.py",
            {"peer_username", "peer_title", "classify_peer_input", "score_peer_match"},
            {
                "re": re,
                "TLRPC": FakeTLRPC,
                "UserObject": SimpleNamespace(getUserName=lambda u: f"{u.first_name} {u.last_name}".strip()),
                "safe": lambda fn, default=None: fn() if callable(fn) else default,
            },
        )
        classify = peers_ns["classify_peer_input"]
        score = peers_ns["score_peer_match"]

        self.assertEqual(classify(""), ("empty", "", None))
        self.assertEqual(classify("  @  "), ("empty", "", None))
        self.assertEqual(classify("@duro"), ("username", "duro", None))
        self.assertEqual(classify("https://t.me/durov"), ("username", "durov", None))
        self.assertEqual(classify("tg://resolve?domain=durov"), ("username", "durov", None))
        self.assertEqual(classify("123456789"), ("id", 123456789, None))
        self.assertEqual(classify("-1001234567890"), ("id", 1234567890, "channel"))
        self.assertEqual(classify("-987654"), ("id", 987654, "chat"))
        self.assertEqual(classify("tg://user?id=555555"), ("id", 555555, "user"))
        self.assertEqual(classify("t.me/c/999888/12"), ("id", 999888, "channel"))

        u_exact = FakeUser(1, username="durov", first_name="Pavel")
        u_pref_short = FakeUser(2, username="durov1", first_name="Pavel 1")
        u_pref_long = FakeUser(3, username="durov_official_fan", first_name="Fan")
        u_sub = FakeUser(4, username="real_durov", first_name="Real")
        u_name = FakeUser(5, username="other", first_name="Durov Channel")
        u_deleted = FakeUser(6, username="durov", first_name="Deleted", deleted=True)
        c_exact = FakeChat(7, username="durov", title="Durov")

        self.assertEqual(score(u_deleted, "durov"), 0)
        self.assertGreater(score(u_exact, "durov"), score(c_exact, "durov"))
        self.assertGreater(score(u_exact, "durov"), score(u_pref_short, "durov"))
        self.assertGreater(score(u_pref_short, "durov"), score(u_pref_long, "durov"))
        self.assertGreater(score(u_pref_long, "durov"), score(u_sub, "durov"))
        self.assertGreater(score(u_sub, "durov"), score(u_name, "durov"))

    def test_10_custom_dialog_viewport_pins_and_entry_points(self):
        env_ns = _extract_defs(
            ELYX_SRC / "src" / "env.py",
            {"AnimSlot", "plural", "_to_int"},
            {"namedtuple": namedtuple},
        )
        AnimSlot = env_ns["AnimSlot"]
        mask_ns = _extract_defs(
            ELYX_SRC / "src" / "masks.py",
            {"_shift_overlay", "_shift_clip_rect", "shift_anim_slots"},
            {
                "AnimSlot": AnimSlot,
                "box": lambda l, t, r, b: (int(l), int(t), int(r), int(b)) if r > l and b > t else None,
                "shift_path": lambda p, dx, dy: p,
            },
        )
        dlg_ns = _extract_defs(
            ELYX_SRC / "src" / "dialog_chrome.py",
            {"DialogChromeConfig", "compute_dialog_viewport", "compute_aspect_fit_bounds", "clip_and_shift_anim_slots"},
            {
                "os": os,
                "safe": lambda fn, default=None: fn() if callable(fn) else default,
                "plural": env_ns["plural"],
                "_to_int": env_ns["_to_int"],
                "peer_title": lambda o: getattr(o, "title", ""),
                "shift_anim_slots": mask_ns["shift_anim_slots"],
            },
        )
        DialogChromeConfig = dlg_ns["DialogChromeConfig"]
        compute_vp = dlg_ns["compute_dialog_viewport"]
        aspect_fit = dlg_ns["compute_aspect_fit_bounds"]
        clip_slots = dlg_ns["clip_and_shift_anim_slots"]

        # 0. Aspect-ratio-preserving icon fit (tall 12x24 overflow icon must NOT stretch to 24x24)
        il, it, ir, ib = aspect_fit(100, 50, 24, 12, 24)
        self.assertEqual(ir - il, 12)
        self.assertEqual(ib - it, 24)
        self.assertEqual((il + ir) // 2, 100)
        self.assertEqual((it + ib) // 2, 50)

        # 1. Screen mode: short feed is bottom-anchored; tall feed clips top naturally
        ch, top_h, view_h, draw_y = compute_vp(
            feed_h=400, header_h=168, pin_h=0, footer_h=144, screen_h=1920, frame_mode="screen"
        )
        self.assertEqual(ch, 1920)
        self.assertEqual(top_h, 168)
        self.assertEqual(view_h, 1920 - 168 - 144)
        self.assertEqual(draw_y, top_h + view_h - 400)

        ch_tall, top_tall, view_tall, draw_y_tall = compute_vp(
            feed_h=3000, header_h=168, pin_h=144, footer_h=144, screen_h=1920, frame_mode="screen"
        )
        self.assertEqual(ch_tall, 1920)
        self.assertEqual(top_tall, 312)
        self.assertEqual(view_tall, 1920 - 312 - 144)
        self.assertLess(draw_y_tall, top_tall)  # older messages scroll above header/pin bar

        # 2. Full mode: expands canvas to fit entire feed + header + pin + footer
        ch_full, top_full, view_full, draw_y_full = compute_vp(
            feed_h=3200, header_h=168, pin_h=144, footer_h=144, screen_h=1920, frame_mode="full"
        )
        self.assertEqual(view_full, 3200)
        self.assertEqual(ch_full, 3200 + 168 + 144 + 144)
        self.assertEqual(draw_y_full, 312)

        # 3. Custom mode: respects crop_top/crop_bottom and enforces minimum viewport height
        ch_c, top_c, view_c, draw_y_c = compute_vp(
            feed_h=2000, header_h=168, pin_h=0, footer_h=144, screen_h=1920,
            frame_mode="custom", crop_top=0.25, crop_bottom=0.75,
        )
        self.assertEqual(view_c, 1000)
        self.assertEqual(ch_c, 1000 + 168 + 144)
        self.assertEqual(draw_y_c, 168 - 500)

        _, _, view_min, _ = compute_vp(
            feed_h=2000, header_h=168, pin_h=0, footer_h=144, screen_h=1920,
            frame_mode="custom", crop_top=0.90, crop_bottom=0.91,
        )
        self.assertGreaterEqual(view_min, int(round((1920 - 168 - 144) * 0.2)))

        # 4. Animation slot clipping & off-screen pruning + overlay recycling
        class FakeBmp:
            def __init__(self):
                self.recycled = 0
            def isRecycled(self):
                return self.recycled > 0
            def recycle(self):
                self.recycled += 1

        ov_out = FakeBmp()
        ov_in = FakeBmp()
        s_above = AnimSlot(
            bounds=(10, 0, 200, 100), erase_bounds=None, media_path="/tmp/a.mp4", src_rect=None,
            circle=False, radius=0.0, bg=None, shape=None, is_media=True, slot_key=("a", 1),
            overlay_bmp=(20.0, 20.0, 50.0, 20.0, ov_out),
        )
        s_partial = AnimSlot(
            bounds=(10, 250, 200, 450), erase_bounds=None, media_path="/tmp/b.mp4", src_rect=None,
            circle=False, radius=0.0, bg=None, shape=None, is_media=True, slot_key=("b", 2),
            overlay_bmp=(20.0, 300.0, 50.0, 20.0, ov_in),
        )
        clipped = clip_slots([s_above, s_partial], 0, -100, (0, 200, 1080, 1600))
        self.assertEqual(len(clipped), 1)
        self.assertEqual(clipped[0].slot_key, ("b", 2))
        self.assertEqual(clipped[0].bounds, (10, 150, 200, 350))
        self.assertEqual(clipped[0].clip_rect, (0, 200, 1080, 1600))
        self.assertEqual(ov_out.recycled, 1)
        self.assertEqual(ov_in.recycled, 0)

        # 5. DialogChromeConfig pinned messages count/ordinal, panel_style, blur_mode, and signature
        cfg = DialogChromeConfig(enabled=True)
        self.assertEqual(cfg.effective_status(), "был(а) недавно")
        self.assertEqual(cfg.effective_pin_title(), "Закреплённое сообщение")

        sig0 = cfg.signature()
        cfg.chat_type = "group"
        cfg.members_count = 42
        cfg.online_count = 7
        self.assertEqual(cfg.effective_status(), "42 участника, 7 в сети")
        self.assertNotEqual(cfg.signature(), sig0)

        cfg.pin_enabled = True
        cfg.pin_text = "Сбор в 20:00"
        cfg.set_pin_count(4)
        self.assertEqual(cfg.pin_index, 4)
        self.assertEqual(cfg.effective_pin_title(), "Закреплённое сообщение #4")
        cfg.set_pin_count(4, index=2)
        self.assertEqual(cfg.effective_pin_title(), "Закреплённое сообщение #2")

        sig1 = cfg.signature()
        cfg.draft_text = "Уже бегу"
        self.assertNotEqual(cfg.signature(), sig1)
        self.assertEqual(cfg.panel_style, "auto")
        self.assertEqual(cfg.panel_label(), "Как в клиенте")
        sig2 = cfg.signature()
        cfg.panel_style = "floating"
        self.assertNotEqual(cfg.signature(), sig2)
        sig3 = cfg.signature()
        cfg.blur_mode = "off"
        self.assertNotEqual(cfg.signature(), sig3)

        # 6. Verify all 4 entry points and live UI capture wiring exist in sources
        plugin_src = (ELYX_SRC / "src" / "plugin.py").read_text(encoding="utf-8")
        sheet_src = (ELYX_SRC / "src" / "sheet.py").read_text(encoding="utf-8")
        chrome_src = (ELYX_SRC / "src" / "dialog_chrome.py").read_text(encoding="utf-8")
        renderer_src = (ELYX_SRC / "src" / "renderer.py").read_text(encoding="utf-8")
        self.assertIn('item_id="quotecreate_custom_dialog"', plugin_src)
        self.assertIn('item_id="quotecreate_chat_custom_dialog"', plugin_src)
        self.assertIn('Text("Кастом диалог"', plugin_src)
        self.assertIn("def toggle_dialog_mode(", sheet_src)
        self.assertIn("def capture_live_header(", chrome_src)
        self.assertIn("def capture_live_footer(", chrome_src)
        self.assertIn("capture_live_header(", renderer_src)
        self.assertIn("capture_live_footer(", renderer_src)


if __name__ == "__main__":
    unittest.main()
