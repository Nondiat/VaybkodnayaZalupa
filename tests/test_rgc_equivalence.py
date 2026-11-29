"""Comprehensive AST, scope, parity, and side-by-side runtime equivalence tests
for plugins/RGC.plugin against references/extracted/Extera_Spist/RGC (1).plugin.
"""

import ast
import builtins
import importlib.util
import os
import pathlib
import sys
import tempfile
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
ORIG_PATH = ROOT / "references" / "extracted" / "Extera_Spist" / "RGC (1).plugin"
OPT_PATH = ROOT / "plugins" / "RGC.plugin"

INTENTIONALLY_REMOVED_CLASSES = {"CustomDialogSheet"}
INTENTIONALLY_REMOVED_METHODS = {("QuotePlugin", "render_bytes")}


class _DummyMeta(type):
    def __getattr__(cls, name):
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        return _DummyObj(f"{cls.__name__}.{name}")


class _DummyObj:
    def __init__(self, name="Dummy"):
        self._name = name

    def __getattr__(self, name):
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        return _DummyObj(f"{self._name}.{name}")

    def __call__(self, *args, **kwargs):
        return _DummyObj(f"{self._name}()")

    def __int__(self):
        return 0

    def __float__(self):
        return 0.0

    def __bool__(self):
        return True

    def __or__(self, other):
        return 0

    def __ror__(self, other):
        return 0

    def __and__(self, other):
        return 0

    def __add__(self, other):
        return other if isinstance(other, (int, float)) else 0

    def __radd__(self, other):
        return other if isinstance(other, (int, float)) else 0

    def __mul__(self, other):
        return 0

    def __rmul__(self, other):
        return 0

    def __iter__(self):
        return iter(())


class _DummyClass(metaclass=_DummyMeta):
    def __init__(self, *args, **kwargs):
        pass


class _RectF:
    def __init__(self, left=0.0, top=0.0, right=0.0, bottom=0.0):
        if isinstance(left, _RectF):
            self.left, self.top, self.right, self.bottom = left.left, left.top, left.right, left.bottom
        else:
            self.left = float(left)
            self.top = float(top)
            self.right = float(right)
            self.bottom = float(bottom)

    def width(self):
        return self.right - self.left

    def height(self):
        return self.bottom - self.top

    def centerX(self):
        return (self.left + self.right) / 2.0

    def centerY(self):
        return (self.top + self.bottom) / 2.0

    def __eq__(self, other):
        return isinstance(other, _RectF) and (
            round(self.left, 4), round(self.top, 4), round(self.right, 4), round(self.bottom, 4)
        ) == (round(other.left, 4), round(other.top, 4), round(other.right, 4), round(other.bottom, 4))


class _Color:
    BLACK = 0xFF000000
    WHITE = 0xFFFFFFFF
    TRANSPARENT = 0x00000000

    @staticmethod
    def alpha(c):
        return (int(c) >> 24) & 0xFF

    @staticmethod
    def red(c):
        return (int(c) >> 16) & 0xFF

    @staticmethod
    def green(c):
        return (int(c) >> 8) & 0xFF

    @staticmethod
    def blue(c):
        return int(c) & 0xFF

    @staticmethod
    def argb(a, r, g, b):
        return ((int(a) & 0xFF) << 24) | ((int(r) & 0xFF) << 16) | ((int(g) & 0xFF) << 8) | (int(b) & 0xFF)

    @staticmethod
    def rgb(r, g, b):
        return _Color.argb(255, r, g, b)

    @staticmethod
    def parseColor(s):
        s = str(s).strip().lstrip("#")
        if len(s) == 6:
            return 0xFF000000 | int(s, 16)
        if len(s) == 8:
            return int(s, 16)
        raise ValueError(f"bad color: {s}")


class _BitmapCompressFormat:
    PNG = "PNG"
    JPEG = "JPEG"
    WEBP = "WEBP"
    WEBP_LOSSY = "WEBP_LOSSY"


class _Bitmap(_DummyClass):
    CompressFormat = _BitmapCompressFormat


class _AndroidUtilities(_DummyClass):
    @staticmethod
    def dp(v):
        return int(round(float(v) * 2.0))

    @staticmethod
    def isDarkColor(c):
        return (_Color.red(c) + _Color.green(c) + _Color.blue(c)) < 384


def _install_mock_env():
    saved = {}
    auto_prefixes = ("android", "androidx", "java", "org", "com")

    def put(name, mod):
        if name not in saved:
            saved[name] = sys.modules.get(name)
        sys.modules[name] = mod

    class AutoModule(types.ModuleType):
        def __init__(self, name):
            super().__init__(name)
            self.__path__ = []

        def __getattr__(self, name):
            if name.startswith("__") and name.endswith("__"):
                raise AttributeError(name)
            return _DummyClass

    def mk(name, attrs=None):
        m = AutoModule(name)
        if attrs:
            for k, v in attrs.items():
                setattr(m, k, v)
        put(name, m)
        return m

    class _MockFinder:
        def find_spec(self, fullname, path, target=None):
            if any(fullname == p or fullname.startswith(p + ".") for p in auto_prefixes):
                return importlib.util.spec_from_loader(fullname, self, is_package=True)
            return None

        def create_module(self, spec):
            m = AutoModule(spec.name)
            put(spec.name, m)
            return m

        def exec_module(self, module):
            pass

    finder = _MockFinder()
    sys.meta_path.insert(0, finder)

    class _Matrix:
        def __init__(self):
            self._a = 0.0
        def setRotate(self, deg, px, py):
            self._a = float(deg)
        def mapRect(self, rf):
            if self._a:
                rf.left -= 1.0; rf.right += 1.0
            return True

    mk("android", {"R": _DummyClass})
    mk("android.graphics", {"Color": _Color, "RectF": _RectF, "Bitmap": _Bitmap, "Matrix": _Matrix})
    mk("androidx.core.graphics", {
        "ColorUtils": type("ColorUtils", (), {
            "setAlphaComponent": staticmethod(lambda c, a: ((int(a) & 0xFF) << 24) | (int(c) & 0x00FFFFFF))
        })
    })
    mk("android.os", {"Build": type("Build", (), {"VERSION": type("V", (), {"SDK_INT": 34})})})
    mk("android.view", {"Gravity": type("Gravity", (), {"CENTER": 17, "CENTER_VERTICAL": 16, "NO_GRAVITY": 0, "LEFT": 3, "RIGHT": 5, "TOP": 48, "BOTTOM": 80})})
    mk("java", {
        "jint": int, "jlong": int, "jfloat": float, "jboolean": bool,
        "jclass": lambda name: _DummyClass,
        "jarray": lambda t: (lambda vals: list(vals)),
        "dynamic_proxy": lambda *bases: _DummyClass,
    })
    mk("android_utils", {"log": lambda *a, **kw: None, "OnClickListener": _DummyClass, "run_on_ui_thread": lambda fn, *a, **kw: fn()})
    mk("base_plugin", {"BasePlugin": _DummyClass, "MethodHook": _DummyClass, "MenuItemData": _DummyClass, "MenuItemType": _DummyClass})
    mk("client_utils", {"get_last_fragment": lambda: None, "get_messages_controller": lambda *a: None, "get_user_config": lambda *a: None, "send_message": lambda *a: None})
    mk("hook_utils", {"find_class": lambda name: None, "get_private_field": lambda obj, name: getattr(obj, name, None), "set_private_field": lambda obj, name, val: setattr(obj, name, val)})
    mk("ui", {})
    mk("ui.alert", {"AlertDialogBuilder": _DummyClass})
    mk("ui.bulletin", {"BulletinHelper": _DummyClass})
    mk("ui.settings", {"Header": _DummyClass, "Switch": _DummyClass, "Selector": _DummyClass, "Divider": _DummyClass, "Text": _DummyClass, "Input": _DummyClass, "Custom": _DummyClass})
    class _MessageObject:
        pass
    mk("org.telegram.messenger", {"AndroidUtilities": _AndroidUtilities, "ApplicationLoader": _DummyClass, "ImageLoader": _DummyClass, "MediaController": _DummyClass, "MessageObject": _MessageObject, "Utilities": _DummyClass, "FileLoader": _DummyClass, "MessagesController": _DummyClass, "SendMessagesHelper": _DummyClass, "UserConfig": _DummyClass, "LocaleController": _DummyClass, "ChatObject": _DummyClass, "UserObject": _DummyClass, "R": _DummyClass})
    return saved, finder


def _restore_env(state):
    saved, finder = state
    if finder in sys.meta_path:
        sys.meta_path.remove(finder)
    for k, v in saved.items():
        if v is None:
            sys.modules.pop(k, None)
        else:
            sys.modules[k] = v


def _load_plugin(path: pathlib.Path, mod_name: str):
    code = path.read_text(encoding="utf-8")
    mod = types.ModuleType(mod_name)
    mod.__file__ = str(path)
    exec(compile(code, str(path), "exec"), mod.__dict__)
    return mod


def _collect_top_level_names(tree: ast.Module):
    """Collect all module-level bindings, including inside top-level if/try/for blocks."""
    names = set()

    def walk_top(node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
            return
        if isinstance(node, ast.Import):
            for a in node.names:
                names.add(a.asname or a.name.split(".")[0])
            return
        if isinstance(node, ast.ImportFrom):
            for a in node.names:
                names.add(a.asname or a.name)
            return
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
            return
        if isinstance(node, ast.ExceptHandler) and node.name:
            names.add(node.name)
        for child in ast.iter_child_nodes(node):
            walk_top(child)

    for stmt in tree.body:
        walk_top(stmt)
    return names


def _find_undefined_names(tree: ast.Module):
    builtin_names = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__package__", "__builtins__"}
    top_names = _collect_top_level_names(tree) | builtin_names
    errors = []

    def check_func(node, enclosing):
        local_defs = set()
        for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
            local_defs.add(a.arg)
        if node.args.vararg:
            local_defs.add(node.args.vararg.arg)
        if node.args.kwarg:
            local_defs.add(node.args.kwarg.arg)

        def collect_stores(n):
            if n is not node and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                local_defs.add(n.name)
                return
            if n is not node and isinstance(n, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                # Walrus (:=) inside comprehensions binds in enclosing function scope
                for sub in ast.walk(n):
                    if isinstance(sub, ast.NamedExpr) and isinstance(sub.target, ast.Name):
                        local_defs.add(sub.target.id)
                return
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                local_defs.add(n.id)
            elif isinstance(n, ast.ExceptHandler) and n.name:
                local_defs.add(n.name)
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                for a in n.names:
                    local_defs.add(a.asname or a.name.split(".")[0])
            for child in ast.iter_child_nodes(n):
                collect_stores(child)

        collect_stores(node)
        avail = enclosing | local_defs

        def walk_loads(n, comp_locals=frozenset()):
            if n is not node and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                for d in n.args.defaults + [x for x in n.args.kw_defaults if x is not None]:
                    walk_loads(d, comp_locals)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    for dec in n.decorator_list:
                        walk_loads(dec, comp_locals)
                check_func(n, avail | comp_locals)
                return
            if n is not node and isinstance(n, ast.ClassDef):
                for b in n.bases:
                    walk_loads(b, comp_locals)
                for kw in n.keywords:
                    walk_loads(kw.value, comp_locals)
                for dec in n.decorator_list:
                    walk_loads(dec, comp_locals)
                cls_defs = set()
                for item in n.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        cls_defs.add(item.name)
                    elif isinstance(item, ast.Assign):
                        for t in item.targets:
                            for x in ast.walk(t):
                                if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store):
                                    cls_defs.add(x.id)
                for item in n.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        for d in item.args.defaults + [x for x in item.args.kw_defaults if x is not None]:
                            walk_loads(d, comp_locals | cls_defs)
                        check_func(item, avail)
                    else:
                        walk_loads(item, comp_locals | cls_defs)
                return
            if isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                cl = set(comp_locals)
                for g in n.generators:
                    walk_loads(g.iter, frozenset(cl))
                    for x in ast.walk(g.target):
                        if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store):
                            cl.add(x.id)
                    for cond in g.ifs:
                        walk_loads(cond, frozenset(cl))
                if isinstance(n, ast.DictComp):
                    walk_loads(n.key, frozenset(cl))
                    walk_loads(n.value, frozenset(cl))
                else:
                    walk_loads(n.elt, frozenset(cl))
                return
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                if n.id not in avail and n.id not in comp_locals:
                    errors.append((n.lineno, n.id))
                return
            for child in ast.iter_child_nodes(n):
                walk_loads(child, comp_locals)

        for child in ast.iter_child_nodes(node):
            if child is node.args:
                continue
            walk_loads(child)

    def walk_module(node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            check_func(node, top_names)
            return
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    check_func(item, top_names)
            return
        for child in ast.iter_child_nodes(node):
            walk_module(child)

    for stmt in tree.body:
        walk_module(stmt)
    return errors


class TestRGCEquivalence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orig_src = ORIG_PATH.read_text(encoding="utf-8")
        cls.opt_src = OPT_PATH.read_text(encoding="utf-8")
        cls.orig_tree = ast.parse(cls.orig_src, filename=str(ORIG_PATH))
        cls.opt_tree = ast.parse(cls.opt_src, filename=str(OPT_PATH))
        cls._saved_mods = _install_mock_env()
        cls.orig_mod = _load_plugin(ORIG_PATH, "rgc_orig")
        cls.opt_mod = _load_plugin(OPT_PATH, "rgc_opt")

    @classmethod
    def tearDownClass(cls):
        _restore_env(cls._saved_mods)

    def test_01_syntax_and_line_reduction(self):
        compile(self.opt_src, str(OPT_PATH), "exec")
        orig_lines = len(self.orig_src.splitlines())
        opt_lines = len(self.opt_src.splitlines())
        self.assertLess(opt_lines, orig_lines * 0.65, f"Expected >35% line reduction, got {opt_lines}/{orig_lines}")

    def test_02_zero_undefined_names(self):
        errs = _find_undefined_names(self.opt_tree)
        self.assertEqual(errs, [], f"Undefined names found in optimized RGC.plugin: {errs}")

    def test_03_metadata_identical(self):
        keys = ("__id__", "__name__", "__description__", "__author__", "__version__", "__min_version__", "__icon__")
        for k in keys:
            self.assertEqual(getattr(self.opt_mod, k), getattr(self.orig_mod, k), f"Metadata mismatch for {k}")

    def test_04_class_and_method_parity(self):
        def extract_classes(tree):
            out = {}
            for n in tree.body:
                if isinstance(n, ast.ClassDef):
                    out[n.name] = {m.name for m in n.body if isinstance(m, ast.FunctionDef)}
            return out

        orig_cls = extract_classes(self.orig_tree)
        opt_cls = extract_classes(self.opt_tree)

        for cname, methods in orig_cls.items():
            if cname in INTENTIONALLY_REMOVED_CLASSES:
                self.assertNotIn(cname, opt_cls)
                continue
            self.assertIn(cname, opt_cls, f"Missing class {cname}")
            for mname in methods:
                if (cname, mname) in INTENTIONALLY_REMOVED_METHODS:
                    self.assertNotIn(mname, opt_cls[cname])
                    continue
                self.assertIn(mname, opt_cls[cname], f"Missing method {cname}.{mname}")

    def test_05_nine_history_fixes_preserved(self):
        # Fix #6 & #9: multiselect holder extraction & tracked selection sync
        self.assertTrue(hasattr(self.opt_mod, "_extract_msgs_from_holder"))
        self.assertTrue(hasattr(self.opt_mod, "selected_messages"))
        self.assertTrue(hasattr(self.opt_mod.QuotePlugin, "_sync_tracked_sel"))
        # Fix #2 & #5: frame picker & animated/photo toggle
        self.assertTrue(hasattr(self.opt_mod.Sheet, "open_frame_picker"))
        self.assertTrue(hasattr(self.opt_mod.Sheet, "apply_static_frame"))
        # Fix #4: scrollable custom editor height sync
        self.assertTrue(hasattr(self.opt_mod.Sheet, "_sync_custom_scroll_height"))
        # Fix #8: `red` must be initialized before first Load in draw_message & draw_action
        renderer_cls = next(n for n in self.opt_tree.body if isinstance(n, ast.ClassDef) and n.name == "Renderer")
        for mname in ("draw_message", "draw_action"):
            fn = next(m for m in renderer_cls.body if isinstance(m, ast.FunctionDef) and m.name == mname)
            first_store = min((n.lineno for n in ast.walk(fn) if isinstance(n, ast.Name) and n.id == "red" and isinstance(n.ctx, ast.Store)), default=10**9)
            first_load = min((n.lineno for n in ast.walk(fn) if isinstance(n, ast.Name) and n.id == "red" and isinstance(n.ctx, ast.Load)), default=10**9)
            self.assertLessEqual(first_store, first_load, f"Fix #8 regressed in Renderer.{mname}: red loaded before store")

    def test_06_pure_helpers_equivalence(self):
        o, n = self.orig_mod, self.opt_mod

        # plural
        for cnt in (0, 1, 2, 4, 5, 11, 12, 14, 21, 22, 25, 111, -3):
            self.assertEqual(n.plural(cnt, "слово", "слова", "слов"), o.plural(cnt, "слово", "слова", "слов"))

        # size_text & param_text
        for sz in (0, 512, 1024, 15360, 2 * 1024 * 1024, 5 * 1024 * 1024):
            self.assertEqual(n.size_text(sz), o.size_text(sz))
        for val, suf in ((50, "%"), (12, "dp"), (0, "°"), (3, "px")):
            self.assertEqual(n.param_text(val, suf), o.param_text(val, suf))

        # alpha & to_hex
        for c, f in ((0xFF336699, 0.5), (0x80AABBCC, 0.25), (0xFFFFFFFF, 0.0), (0xFF000000, 1.0)):
            self.assertEqual(n.alpha(c, f), o.alpha(c, f))
            self.assertEqual(n.to_hex(c), o.to_hex(c))

        # box, shift, pad_box, handle_point, rotated_aabb
        self.assertEqual(n.box(10, 20, 50, 80), o.box(10, 20, 50, 80))
        self.assertEqual(n.box(50, 20, 10, 80), o.box(50, 20, 10, 80))
        self.assertEqual(n.shift((1, 2, 3, 4), 15), o.shift((1, 2, 3, 4), 15))
        self.assertEqual(n.pad_box((10, 20, 30, 40), 4, 5), o.pad_box((10, 20, 30, 40), 4, 5))
        r = _RectF(10, 20, 110, 80)
        self.assertEqual(n.rotated_aabb(r, 30.0), o.rotated_aabb(r, 30.0))
        self.assertEqual(n.handle_point(r, 200, 200), o.handle_point(r, 200, 200))

        # merge_ranges & word_bounds
        for ranges in ([], [(1, 5), (3, 7), (10, 12)], [(5, 8), (1, 5), (9, 10)]):
            self.assertEqual(n.merge_ranges(ranges), o.merge_ranges(ranges))
        sample = "Привет, мир! hello_world 123"
        for idx in range(len(sample)):
            self.assertEqual(n.word_bounds(sample, idx), o.word_bounds(sample, idx))

        # utf16 / from_utf16 / _to_int
        for s in ("", "hello", "Привет 🚀🔥 тест", "a\U0001F600b"):
            u_o, u_n = o.utf16(s), n.utf16(s)
            self.assertEqual(u_n, u_o)
            self.assertEqual(n.from_utf16(u_n), o.from_utf16(u_o))
        for v in (None, 0, 42, "123", "-7", "bad", 3.9):
            self.assertEqual(n._to_int(v, -1), o._to_int(v, -1))

        # parse_peer_query
        for q in ("", "@durov", "https://t.me/telegram/123", "t.me/c/123456/7", "123456789", "-1001234567890", "channel_name"):
            self.assertEqual(n.parse_peer_query(q), o.parse_peer_query(q))

        # web url helpers
        for u in ("https://i.redd.it/abc.jpg", "https://example.com/a.webp?x=1", "https://example.com/page.html", ""):
            self.assertEqual(n._is_direct_image_url(u), o._is_direct_image_url(u))
        for t in ("  Hello   world!  ", "[OC] Some title", ""):
            self.assertEqual(n._clean_post_title(t), o._clean_post_title(t))

    def test_07_extract_msgs_from_holder_multiselect_parity(self):
        o, n = self.orig_mod, self.opt_mod

        class FakeMsg(o.MessageObject):
            def __init__(self, mid, did=100):
                self._mid = mid
                self._did = did
                self.messageOwner = types.SimpleNamespace(id=mid, date=1700000000 + mid)

            def getId(self):
                return self._mid

            def getDialogId(self):
                return self._did

        class FakeSparseArray:
            def __init__(self, items):
                self._items = items

            def size(self):
                return len(self._items)

            def valueAt(self, i):
                return self._items[i]

        m1, m2, m3 = FakeMsg(10), FakeMsg(11), FakeMsg(12)
        holder = [FakeSparseArray([m1, m2, m1]), [m3]]
        out_o, out_n = [], []
        o._extract_msgs_from_holder(holder, out_o, set())
        n._extract_msgs_from_holder(holder, out_n, set())
        self.assertEqual([m.getId() for m in out_n], [m.getId() for m in out_o])
        self.assertEqual([m.getId() for m in out_n], [10, 11, 12])

    def test_08_redactions_and_entities_equivalence(self):
        o, n = self.orig_mod, self.opt_mod
        r_o, r_n = o.Redactions(), n.Redactions()
        for r in (r_o, r_n):
            r.add_span((1, 10), "text", 0, 5)
            r.add_span((1, 10), "text", 3, 9, img_path="/tmp/a.png")
            r.add_span((1, 10), "caption", 2, 6)
            r.set_text_edit((1, 10), "text", "new text", [])
            r.set_reply_edit((1, 10), "new reply", [])
            r.toggle_hidden((2, 20))
            r.toggle_excluded((3, 30), 5)
        self.assertEqual(r_n.spans, r_o.spans)
        self.assertEqual(r_n.span_images, r_o.span_images)
        self.assertEqual(r_n.hidden_msgs, r_o.hidden_msgs)
        self.assertEqual(r_n.excluded_msgs, r_o.excluded_msgs)
        self.assertEqual(r_n.text_edits, r_o.text_edits)
        self.assertEqual(r_n.reply_edits, r_o.reply_edits)
        self.assertEqual(r_n.find_span((1, 10), "text", 4), r_o.find_span((1, 10), "text", 4))

        # quote mapping & reply projection
        orig_t = n.utf16("Привет, замечательный мир!")
        new_t = n.utf16("Привет, удивительный мир!")
        q_u = n.utf16("замечательный")
        self.assertEqual(
            n.map_quote_edit(orig_t, new_t, q_u, 8),
            o.map_quote_edit(orig_t, new_t, q_u, 8),
        )
        self.assertEqual(
            n.project_spans_to_reply(orig_t, [("text", 0, 6, None), ("text", 8, 21, "/tmp/x.png")], orig_t, False, "", -1),
            o.project_spans_to_reply(orig_t, [("text", 0, 6, None), ("text", 8, 21, "/tmp/x.png")], orig_t, False, "", -1),
        )

    def test_09_prefs_and_new_dedup_helpers_behavior(self):
        o, n = self.orig_mod, self.opt_mod

        class FakePlugin:
            def __init__(self):
                self._s = {"bg_type": 2, "bg_color": "#FF112233", "jpeg_quality": "85", "output_format": 1, "anonymize_style": 5}
            def get_setting(self, k, d=None):
                return self._s.get(k, d)
            def logo_path(self):
                return ""
            def mask_image_path(self):
                return ""
            def mask_image_stamp(self, path=None):
                return 0

        po, pn = o.Prefs(FakePlugin()), n.Prefs(FakePlugin())
        self.assertEqual(pn.choice("bg_type"), po.choice("bg_type"))
        self.assertEqual(pn.num("jpeg_quality", 92, 40, 100), po.num("jpeg_quality", 92, 40, 100))
        self.assertEqual(pn.hex("bg_color", "#FF000000"), po.hex("bg_color", "#FF000000"))
        self.assertEqual(pn.color("bg_color", "#FF000000"), po.color("bg_color", "#FF000000"))
        self.assertEqual(pn.format(), po.format())
        self.assertEqual(pn.mask_cfg(), po.mask_cfg())

        import threading
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "src.bin")
            dst = os.path.join(td, "dst.bin")
            with open(src, "wb") as f:
                f.write(b"abcdef123456")
            n._copy_file(src, dst)
            self.assertEqual(pathlib.Path(dst).read_bytes(), b"abcdef123456")
            with self.assertRaises(Exception):
                n._copy_file(src, dst + ".lim", limit=4)
            n._rm(dst)
            self.assertFalse(os.path.exists(dst))
            n._rm(dst)  # idempotent on missing path

            class FakeList:
                def __init__(self, items):
                    self._items = items
                def size(self):
                    return len(self._items)
                def get(self, i):
                    return self._items[i]

            photos = FakeList([
                types.SimpleNamespace(imagePath="/a.jpg"),
                types.SimpleNamespace(path="/b.png"),
            ])
            self.assertEqual(n.QuotePlugin._extract_photo_paths(photos, 1), "/a.jpg")
            self.assertEqual(n.QuotePlugin._extract_photo_paths(photos, 5), ["/a.jpg", "/b.png"])
            self.assertIsNone(n.QuotePlugin._extract_photo_paths(FakeList([]), 1))

            p = n.QuotePlugin()
            p.tmp = td
            lock = threading.Lock()
            jp = os.path.join(td, "list.json")
            self.assertEqual(p._load_json_list(lock, jp, "test"), [])
            p._save_json_list(lock, jp, [{"id": "1", "name": "A"}])
            self.assertEqual(p._load_json_list(lock, jp, "test"), [{"id": "1", "name": "A"}])
            self.assertTrue(os.path.isdir(p.profiles_dir()))
            self.assertTrue(os.path.isdir(p.collections_dir()))
            self.assertTrue(os.path.isdir(p.web_cache_dir()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
