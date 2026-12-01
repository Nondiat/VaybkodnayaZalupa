from src.env import (action_mode, call_private, deferred, ACTION_QUOTE_ID, ANON_STYLES, AUTO_MASK_MODES, AUTO_MASK_SOURCES, AUTO_MASK_WEB_MEDIA, AUTO_MASK_WEB_MODES, AUTO_WEB_PRESETS, Activity, AlertDialogBuilder, AndroidUtilities, ApplicationLoader, BG_SWATCHES, BUTTON_TAG, BasePlugin, Bitmap, BitmapFactory, BlurredRoundButton, Boolean, Build, Bulletin, BulletinHelper, Bundle, CUSTOM_AVATAR_REQUEST, CUSTOM_DIALOG_AVATAR_REQUEST, CUSTOM_FILE_REQUEST, CUSTOM_MEDIA_REQUEST, CUSTOM_ROUND_REQUEST, CUSTOM_STICKER_REQUEST, Canvas, ChatActionCell, ChatActivity, ChatAttachAlertClass, ChatAttachAlertViewDelegate, ChatMessageCell, CheckBoxBase, ClipData, Color, ColorPickerBottomSheet, Context, CubicBezierInterpolator, Custom, DecelerateInterpolator, DialogsActivity, Divider, EFFECT_PARAMS, EditTextBoldCursor, File, FileOutputStream, Float, FrameLayout, GALLERY_REQUEST, GalleryObserverExternal, GalleryObserverInternal, GradientDrawable, Gravity, HashMap, Header, HorizontalScrollView, ImageLoader, ImageView, Input, Integer, Intent, LOGO_LIMIT, LOGO_REQUEST, LaunchActivity, LayoutHelper, LinearLayout, MASK_IMAGE_LIMIT, MASK_IMAGE_MODES, MASK_IMAGE_REQUEST, MASK_SPAN_MODES, MAX_CUSTOM_MEDIA, MISSING, Manifest, MediaController, MediaStore, MenuItemData, MenuItemType, MessageBackgroundDrawable, MessageObject, OnClickListener, PLUGINS_QUEUE, POSITIONS, PackageManager, Paint, PhotoAlbumPickerClass, PhotoAlbumPickerDelegate, PhotoViewer, PorterDuff, PorterDuffColorFilter, R, RENDER_SCALE_LABELS, Runnable, SENDER_SCOPES, SHOT_KEYS, SHOT_REQUEST, SWATCHES, ScaleStateListAnimator, ScreenCaptureCallback, ScrollView, SeekBarView, Selector, SendMessagesHelper, SimpleSettingFactory, Switch, System, SystemClock, TLRPC, TMP_AGE, Text, TextView, Theme, ThreadPoolExecutor, TypedValue, UniversalView, UniversalViewDelegate, Uri, UserConfig, VIDEO_LIMIT, View, _avatar_widget_classes, _copy_file, _draw_preview_avatar, _draw_preview_bubble, _draw_preview_shell, _extract_msgs_from_holder, _focus_edit_dialog, _java_class, _rm, _sel_msg_key, _to_int, alpha, avatar_badge, background, box, dp, encode_bitmap, file_uri, find_class, fit_sticker, get_last_fragment, get_private_field, haptic, icon_res, is_service, jarray, jbyte, jint, json, label, linear, make_document, os, plural, preload, pressable, random, rescale, rounded, run_on_queue, run_on_ui_thread, safe, selected_messages, set_private_field, setting_row, suppress, tcolor, threading, time, tmp_dir, to_hex, toast, top_reply, topic_of, traceback, wallpaper, warn, write_webp)
from src.proxies import (ColorSink, Dismiss, Drawer, Hook, NoPipette, Picked, Saved, ScreenCallback, SimpleTextWatcher, Slider, attempt, make_album_picker_delegate, make_attach_delegate, make_attach_doc_delegate)
from src.redactions import (_collect_web_image_urls, _download_valid_web_image, has_capture_permission, has_media_permission, visible_messages)
from src.masks import (SPOILER_CACHE, draw_icon, draw_mask, pad_box, tight_image_box)
from src.anim import (detect_media_kind, encode_gif_plan, encode_mp4_plan, probe_media, recycle_anim_plan_overlays)
from src.peers import (cached_peer, classify_peer_input, parse_peer_query, peer_kind_and_id, peer_subtext, peer_title, peer_username, resolve_peer_async, search_peers_by_username_async, store_peer)
from src.custom_media import (CustomChatProxy, CustomParticipant)
from src.renderer import (Renderer)
from src.watermark import (Prefs, Stage)
from src.redact_pane import (create_formatted_editor, show_choice_dialog)
from src.sheet import (Sheet)
from src.custom_dialog import (CustomDialogBuilder)

class CellFx:
    def __init__(self, cell, provider, msg_id):
        self.cell = cell; self.msg_id = msg_id; self.bg = MessageBackgroundDrawable(cell); self.cb = CheckBoxBase(cell, 21, provider)
        self.cb.onAttachedToWindow(); self.visible = False; self.progress = 0.0; self.animating = False
        self.last_time = 0
    def set_visible(self, visible, animated):
        if self.visible == visible:
            if not animated and self.animating: self.progress = 1.0 if visible else 0.0; self.animating = False
            return
        self.visible = visible; self.animating = animated
        if animated: self.last_time = SystemClock.elapsedRealtime()
        else: self.progress = 1.0 if visible else 0.0
        self.cell.invalidate()
    def set_selected(self, selected, animated, touch=None):
        if touch is not None: self.bg.setTouchCoords(float(touch[0]), float(touch[1]))
        self.bg.setSelected(selected, animated); self.cb.setChecked(selected, animated)
    def active(self):
        return (self.visible or self.animating or self.progress > 0.0
                or self.bg.isAnimationInProgress() or self.cb.isChecked()
                or self.cb.getProgress() > 0.0)
    def step(self):
        if not self.animating: return
        now = SystemClock.elapsedRealtime(); dt = min(20, max(0, now - self.last_time)); self.last_time = now; delta = dt / 220.0
        if self.visible:
            self.progress = min(1.0, self.progress + delta)
            if self.progress >= 1.0: self.animating = False
        else:
            self.progress = max(0.0, self.progress - delta)
            if self.progress <= 0.0: self.animating = False
        self.cell.invalidate()
    def draw_bg(self, canvas, cell, provider, dark, sel_paint, bg_view):
        w, h = cell.getWidth(), cell.getHeight()
        if w <= 0 or h <= 0: return
        if not dark and sel_paint is not None:
            if bg_view is not None: safe(lambda: Theme.applyServiceShaderMatrixForView(cell, bg_view, provider))
            self.bg.setCustomPaint(sel_paint)
        else: self.bg.setCustomPaint(None); self.bg.setColor(tcolor(Theme.key_chat_selectedBackground, provider))
        self.bg.setBounds(0, 0, w, h); self.bg.draw(canvas)
    def draw_cb(self, canvas, cell, provider):
        self.step()
        if self.progress <= 0.0: return
        eased = CubicBezierInterpolator.EASE_OUT_QUINT.getInterpolation(self.progress); size = dp(21)
        x = int(round(dp(8 - 35) + dp(35) * eased)); y = max(0, (cell.getHeight() - size) // 2); self.cb.setResourcesProvider(provider)
        self.cb.setBounds(x, y, size, size); self.cb.draw(canvas)

class QuotePlugin(BasePlugin):
    def __init__(self):
        super().__init__(); self.prefs = Prefs(self); self.stage = Stage(self); self.tmp = None
        self.btn = None; self.am_item = None; self.shot_bulletin = None; self.active_sheet = None
        self.bg_cache = None; self.logo_cache = None; self.mask_lock = threading.Lock(); self.col_lock = threading.Lock()
        self.profile_lock = threading.Lock(); self.mask_cache = {}; self.mask_seq = 0; self.peer_cache = {}
        self.peer_warming = set(); self.dialog_destroy_hook = None; self.activity_hook = None; self.permission_hook = None
        self.screen_cb = None; self.screen_act = None; self.seen_shots = set(); self.started_at = 0.0
        self.last_shot_at = 0.0; self.own_save_at = 0.0; self.shot_gen = 0; self.refs = {}
        self.held = {}; self.sliders = {}; self.previews = []; self.selected_ids = set()
        self.selecting = False; self.tracked_sel = {}; self._sel_depth = {}; self._cb_field_cache = {}
        self.cell_fx = {}; self.sel_theme = (None, True, None, None)
    def on_plugin_load(self):
        self.tmp = tmp_dir(); self.started_at = time.time(); self.seen_shots = set()
        add_hook = Hook(before=self._before_add_sel, after=self._after_add_sel); sel_hook = Hook(after=deferred(self.on_selection))
        if not self.hook_all_private(ChatActivity, "addToSelectedMessages", add_hook):
            if self.hook_private(ChatActivity, "addToSelectedMessages", (MessageObject, Boolean.TYPE, Boolean.TYPE), add_hook) is None:
                self.hook_private(ChatActivity, "addToSelectedMessages", (MessageObject, Boolean.TYPE), add_hook)
        self.hook_all_private(ChatActivity, "updateActionModeTitle", sel_hook)
        self.hook_all_private(ChatActivity, "showActionMode", sel_hook); hide_hook = Hook(after=self._on_action_hidden)
        if not self.hook_all_private(ChatActivity, "hideActionMode", hide_hook):
            self.hook_private(ChatActivity, "hideActionMode", (), hide_hook)
        self.hook_all_private(ChatActivity, "clearSelectionMode", hide_hook)
        self.hook_private(ChatActivity, "processRowSelect", (View, Boolean.TYPE, Float.TYPE, Float.TYPE), Hook(before=self.on_row_select))
        self.hook_private(ChatActionCell, "onDraw", (Canvas,), Hook(before=self.draw_sel_bg, after=self.draw_sel_cb))
        self.setup_screenshot()
        menu_defs = (
            MenuItemData(
                menu_type=MenuItemType.MESSAGE_CONTEXT_MENU,
                item_id="quotecreate_make_quote",
                text="Сделать цитату",
                icon="msg_screencast",
                condition="message != null",
                on_click=self.on_menu,
                priority=8,
            ),
            MenuItemData(
                menu_type=MenuItemType.MESSAGE_CONTEXT_MENU,
                item_id="quotecreate_custom_quote",
                text="Кастом цитата",
                icon="msg_edit",
                condition="message != null",
                on_click=self.on_custom_menu,
                priority=9,
            ),
            MenuItemData(
                menu_type=MenuItemType.MESSAGE_CONTEXT_MENU,
                item_id="quotecreate_custom_dialog",
                text="Кастом диалог",
                icon="msg_discussion",
                condition="message != null",
                on_click=self.on_custom_dialog_menu,
                priority=10,
            ),
            MenuItemData(
                menu_type=MenuItemType.CHAT_ACTION_MENU,
                item_id="quotecreate_chat_custom_quote",
                text="Кастом цитата",
                icon="msg_edit",
                on_click=self.on_custom_chat_menu,
                priority=9,
            ),
            MenuItemData(
                menu_type=MenuItemType.CHAT_ACTION_MENU,
                item_id="quotecreate_chat_custom_dialog",
                text="Кастом диалог",
                icon="msg_discussion",
                on_click=self.on_custom_dialog_chat_menu,
                priority=10,
            ),
        )
        for m_item in menu_defs:
            try: self.add_menu_item(m_item)
            except Exception as e: warn(f"menu item {m_item.item_id}", e)
        run_on_queue(self.sweep, PLUGINS_QUEUE)
    def on_plugin_unload(self):
        for mid in ("quotecreate_make_quote", "quotecreate_custom_quote", "quotecreate_custom_dialog",
                    "quotecreate_chat_custom_quote", "quotecreate_chat_custom_dialog"):
            if hasattr(self, "remove_menu_item"): safe(lambda i=mid: self.remove_menu_item(i))
        self.shot_gen += 1; run_on_ui_thread(self.teardown_ui); self.selected_ids = set(); self.selecting = False
        self.tracked_sel.clear(); self._sel_depth.clear(); self._cb_field_cache.clear(); self.seen_shots.clear()
        self.cell_fx.clear(); self.sel_theme = (None, True, None, None); self.refs.clear(); self.held.clear()
        self.sliders.clear(); self.previews = []; self.logo_cache = None; self.peer_cache.clear()
        self.peer_warming.clear()
        with self.mask_lock: self.mask_cache.clear()
        self.activity_hook = None; self.permission_hook = None
        if self.bg_cache is not None: safe(self.bg_cache[2].recycle); self.bg_cache = None
        SPOILER_CACHE.clear(); run_on_queue(lambda: self.sweep(0), PLUGINS_QUEUE)
    def teardown_ui(self):
        self.drop_button(True); self.drop_action_mode_item(); self.unbind_capture(); bulletin = self.shot_bulletin
        self.shot_bulletin = None
        if bulletin is not None: safe(lambda: bulletin.hide(False, 0))
        sheet = self.active_sheet; self.active_sheet = None
        if sheet is not None: sheet.dismiss()
    def hook_private(self, cls, name, types, hook):
        if cls is None: return None
        try:
            jcls = cls.getClass() if hasattr(cls, "getClass") else cls; method = jcls.getDeclaredMethod(name, *types)
            method.setAccessible(True); return self.hook_method(method, hook)
        except Exception as e: warn(f"hook {name} skipped", e); return None
    def hook_all_private(self, cls, name, hook):
        if cls is None: return []
        hooks = []
        try:
            jcls = cls.getClass() if hasattr(cls, "getClass") else cls; methods = safe(jcls.getDeclaredMethods) or ()
            for method in methods:
                if safe(method.getName, "") == name:
                    try:
                        method.setAccessible(True)
                        # Preserve None handles so void-returning hook_method still counts as hooked.
                        hooks.append(self.hook_method(method, hook))
                    except Exception as e: warn(f"hook {name} skipped", e)
        except Exception as e: warn(f"hook_all {name} skipped", e)
        return hooks
    def setup_screenshot(self):
        if GalleryObserverExternal is not None:
            self.hook_private(GalleryObserverExternal, "onChange", (Boolean.TYPE,), Hook(after=self.on_media_change))
        if GalleryObserverInternal is not None:
            self.hook_private(GalleryObserverInternal, "onChange", (Boolean.TYPE,), Hook(after=self.on_media_change))
        run_on_ui_thread(self.init_screenshot_ui)
    def init_screenshot_ui(self): safe(MediaController.getInstance); self.bind_capture()
    def bind_capture(self):
        if ScreenCaptureCallback is None or Build.VERSION.SDK_INT < 34: return
        fragment = safe(get_last_fragment); activity = safe(fragment.getParentActivity) if fragment is not None else None
        if activity is None or not has_capture_permission(activity): return
        if self.screen_act is activity and self.screen_cb is not None: return
        self.unbind_capture()
        try:
            cb = ScreenCallback(self.on_screenshot); activity.registerScreenCaptureCallback(activity.getMainExecutor(), cb)
            self.screen_cb, self.screen_act = cb, activity
        except Exception as e: warn("screen capture cb", e)
    def unbind_capture(self):
        cb, act = self.screen_cb, self.screen_act; self.screen_cb = self.screen_act = None
        if cb is not None and act is not None: safe(lambda: act.unregisterScreenCaptureCallback(cb))
    def on_media_change(self, param):
        if not self.prefs.flag("screenshot_intercept", True): return
        if getattr(ApplicationLoader, "mainInterfacePaused", False): return
        if time.monotonic() - self.own_save_at < 4.0: return
        self.shot_gen += 1; token = self.shot_gen; run_on_queue(lambda: self.scan_screenshot(token, 2), PLUGINS_QUEUE)
    def scan_screenshot(self, token, retries):
        if token != self.shot_gen or not self.prefs.flag("screenshot_intercept", True): return
        if getattr(ApplicationLoader, "mainInterfacePaused", False): return
        ctx = ApplicationLoader.applicationContext
        if ctx is None or not has_media_permission(ctx): return
        found = self.query_screenshot(ctx)
        if found: run_on_ui_thread(self.on_screenshot); return
        if retries > 0: delay = 450 if retries == 2 else 750; run_on_ui_thread(lambda: self.retry_scan(token, retries - 1), delay)
    def retry_scan(self, token, retries):
        if token != self.shot_gen: return
        run_on_queue(lambda: self.scan_screenshot(token, retries), PLUGINS_QUEUE)
    def query_screenshot(self, ctx):
        resolver = safe(ctx.getContentResolver)
        if resolver is None: return False
        cols = ["_id", "_data", "_display_name", "bucket_display_name", "date_added", "date_modified", "title"]
        if Build.VERSION.SDK_INT >= 29: cols.append("relative_path")
        str_arr = jarray(find_class("java.lang.String"))(cols); now = time.time()
        for uri in (MediaStore.Images.Media.EXTERNAL_CONTENT_URI, MediaStore.Images.Media.INTERNAL_CONTENT_URI):
            cursor = None
            try:
                cursor = resolver.query(uri, str_arr, None, None, "date_added DESC")
                if cursor is None: continue
                checked = 0; idx_id = cursor.getColumnIndex("_id"); idx_add = cursor.getColumnIndex("date_added")
                idx_mod = cursor.getColumnIndex("date_modified")
                text_cols = [i for i in (cursor.getColumnIndex(c) for c in
                                         ("_data", "_display_name", "bucket_display_name", "title", "relative_path"))
                             if i >= 0]
                while checked < 3 and cursor.moveToNext():
                    checked += 1; row_id = int(cursor.getLong(idx_id)) if idx_id >= 0 and not cursor.isNull(idx_id) else 0
                    if row_id and row_id in self.seen_shots: continue
                    t_add = float(cursor.getLong(idx_add)) if idx_add >= 0 and not cursor.isNull(idx_add) else 0.0
                    t_mod = float(cursor.getLong(idx_mod)) if idx_mod >= 0 and not cursor.isNull(idx_mod) else 0.0
                    if t_add > 1e12: t_add /= 1000.0
                    if t_mod > 1e12: t_mod /= 1000.0
                    stamp = max(t_add, t_mod)
                    if stamp < self.started_at - 2.0 or abs(now - stamp) > 12.0: continue
                    parts = []
                    for col_i in text_cols:
                        if not cursor.isNull(col_i):
                            val = cursor.getString(col_i)
                            if val: parts.append(str(val).lower())
                    joined = " ".join(parts)
                    if "quote_" in joined: continue
                    if any(key in joined for key in SHOT_KEYS):
                        if row_id:
                            if len(self.seen_shots) >= 32: self.seen_shots.clear()
                            self.seen_shots.add(row_id)
                        return True
            except Exception: pass
            finally:
                if cursor is not None: safe(cursor.close)
        return False
    def on_screenshot(self):
        if not self.prefs.flag("screenshot_intercept", True): return
        if getattr(ApplicationLoader, "mainInterfacePaused", False): return
        now = time.monotonic()
        if now - self.last_shot_at < 2.5: return
        if self.active_sheet is not None: return
        if safe(lambda: PhotoViewer.getInstance().isVisible(), False): return
        fragment = safe(get_last_fragment)
        if not isinstance(fragment, ChatActivity): return
        msgs = visible_messages(fragment)
        if not msgs: return
        self.last_shot_at = now; self.show_shot_bulletin(fragment, msgs)
    def clear_shot(self, target=None):
        if target is None or self.shot_bulletin is target: self.shot_bulletin = None
    def show_shot_bulletin(self, chat, msgs):
        try:
            ctx = chat.getParentActivity()
            if ctx is None: return
            provider = chat.getResourceProvider(); layout = Bulletin.LottieLayout(ctx, provider)
            raw = next((r for r in (getattr(R.raw, n, 0) for n in ("photo_spoiler", "ic_save_to_gallery", "photo_blur")) if r), 0,)
            fg = tcolor(Theme.key_undo_infoColor, provider)
            if raw:
                layout.imageView.setAutoRepeat(True); layout.imageView.setAnimation(raw, 32, 32)
                layout.imageView.setColorFilter(PorterDuffColorFilter(fg, PorterDuff.Mode.SRC_IN))
            else:
                res = icon_res("msg_photo_blur", "msg_screencast")
                if res:
                    layout.imageView.setImageResource(res)
                    layout.imageView.setColorFilter(PorterDuffColorFilter(fg, PorterDuff.Mode.SRC_IN))
            layout.textView.setText("Скрыть фрагменты?"); layout.textView.setSingleLine(True)
            opened = [False]; holder = [None]
            def trigger(view=None):
                if opened[0]: return
                opened[0] = True; haptic(view or layout)
                if holder[0] is not None: safe(holder[0].hide)
                self.show_sheet(chat, msgs, open_redact=True)
            btn = Bulletin.UndoButton(ctx, True, provider); btn.setText("Открыть"); btn.setUndoAction(Runnable(lambda: trigger(btn)))
            layout.setButton(btn)
            bulletin = Bulletin.make(chat, layout, 5000); holder[0] = bulletin; bulletin.setOnClickListener(OnClickListener(trigger))
            bulletin.setOnHideListener(Runnable(lambda b=bulletin: self.clear_shot(b))); self.shot_bulletin = bulletin
            safe(bulletin.allowBlur); bulletin.show()
        except Exception as e: warn("shot bulletin", e)
    def _before_add_sel(self, param):
        chat = getattr(param, "thisObject", None)
        if chat is not None: cid = System.identityHashCode(chat); self._sel_depth[cid] = self._sel_depth.get(cid, 0) + 1
    def _after_add_sel(self, param):
        try:
            chat = getattr(param, "thisObject", None)
            if chat is None: return
            cid = System.identityHashCode(chat); depth = self._sel_depth.get(cid, 1) - 1
            if depth > 0: self._sel_depth[cid] = depth; return
            self._sel_depth.pop(cid, None)
            if param.args and len(param.args) > 0:
                raw = param.args[0]; items = []; _extract_msgs_from_holder(raw, items, set(), 0)
                if items:
                    bucket = self.tracked_sel.setdefault(cid, {}); entering = not action_mode(chat) and not bucket
                    for msg in items:
                        k = _sel_msg_key(msg)
                        if entering or k not in bucket: bucket[k] = msg
                        else: bucket.pop(k, None)
            run_on_ui_thread(lambda c=chat: self.on_selection(c))
        except Exception as e: warn("track sel", e)
    def _on_action_hidden(self, param):
        chat = getattr(param, "thisObject", None)
        if chat is not None:
            cid = System.identityHashCode(chat); self.tracked_sel.pop(cid, None); self._sel_depth.pop(cid, None)
            run_on_ui_thread(lambda c=chat: self.on_action_hidden(c))
    def _cb_field_name(self, cell_cls):
        if cell_cls is None: return None
        key = safe(cell_cls.getName) or str(cell_cls); cached = self._cb_field_cache.get(key)
        if cached is not None: return cached or None
        cb_types = tuple(c for c in (
            _java_class("org.telegram.ui.Components.CheckBoxBase"),
            _java_class("org.telegram.ui.Components.CheckBox2"),
        ) if c is not None)
        found = None; cur = cell_cls
        for _ in range(3):
            if cur is None: break
            if safe(lambda c=cur: c.getDeclaredField("checkBox")) is not None: found = "checkBox"; break
            for fld in (safe(cur.getDeclaredFields) or ()):
                nm = safe(fld.getName, "") or ""; low = nm.lower()
                if "poll" in low or "vote" in low: continue
                ft = safe(fld.getType)
                if ft is not None and any(safe(lambda b=t, c=ft: b.isAssignableFrom(c), False) for t in cb_types): found = nm; break
            if found is not None: break
            cur = safe(cur.getSuperclass)
        self._cb_field_cache[key] = found or False; return found
    def _cell_checked(self, cell):
        if isinstance(cell, ChatActionCell):
            fx = self.cell_fx.get(System.identityHashCode(cell)); return bool(fx.cb.isChecked()) if fx is not None else None
        if isinstance(cell, ChatMessageCell):
            fname = self._cb_field_name(safe(cell.getClass))
            if not fname: return None
            cb = safe(lambda: get_private_field(cell, fname))
            if cb is None: return None
            checked = safe(cb.isChecked)
            if checked is None:
                base = safe(cb.getCheckBoxBase)
                if base is not None: checked = safe(base.isChecked)
            if checked is None: checked = safe(lambda: get_private_field(cb, "isChecked"))
            return None if checked is None else bool(checked)
        return None
    def _sync_tracked_sel(self, chat):
        if chat is None: return []
        cid = System.identityHashCode(chat)
        if not action_mode(chat): self.tracked_sel.pop(cid, None); return []
        msgs = selected_messages(chat)
        if msgs:
            bucket = {}
            for m in msgs:
                if m is not None: bucket[_sel_msg_key(m)] = m
            self.tracked_sel[cid] = bucket; return list(bucket.values())
        bucket = self.tracked_sel.setdefault(cid, {}); list_view = safe(chat.getChatListView)
        if list_view is not None:
            count = _to_int(safe(list_view.getChildCount, 0), 0)
            for idx in range(max(0, count)):
                cell = safe(lambda i=idx: list_view.getChildAt(i))
                if cell is None or not isinstance(cell, (ChatMessageCell, ChatActionCell)): continue
                msg = safe(cell.getMessageObject)
                if msg is None or getattr(msg, "isDateObject", False): continue
                state = self._cell_checked(cell)
                if state is True: bucket[_sel_msg_key(msg)] = msg
        return list(bucket.values())
    def on_selection(self, chat): self._sync_tracked_sel(chat); self.update_button(chat); self.sync_cells(chat)
    def on_action_hidden(self, chat):
        if chat is not None: self.tracked_sel.pop(System.identityHashCode(chat), None)
        self.drop_button(); self.sync_cells(chat)
    def ensure_action_mode_item(self, chat):
        try:
            if not action_mode(chat): return
            bar = safe(chat.getActionBar)
            if bar is None: return
            am = safe(bar.getActionMode) or get_private_field(bar, "actionMode")
            if am is None: return
            item = safe(lambda: am.getItem(jint(ACTION_QUOTE_ID)))
            if item is None:
                icon = icon_res("msg_screencast", "menu_select_quote", "formatting_quote")
                item = safe(lambda: am.addItem(jint(ACTION_QUOTE_ID), icon))
            if item is not None:
                item.setVisibility(View.VISIBLE); safe(lambda: item.setContentDescription("Сделать цитату"))
                safe(lambda: item.setOverrideMenuClick(True))
                item.setOnClickListener(OnClickListener(lambda _v: self.on_button(chat))); self.am_item = item
        except Exception as e: warn("action mode item", e)
    def drop_action_mode_item(self):
        item = getattr(self, "am_item", None); self.am_item = None
        if item is not None: safe(lambda: item.setVisibility(View.GONE))
    def _verify_button_visible(self, chat):
        if not action_mode(chat): return
        btn = self.btn
        ok = (btn is not None and safe(btn.isShown, False) and _to_int(safe(btn.getWidth, 0), 0) > 0 and _to_int(safe(btn.getHeight, 0), 0) > 0)
        if ok: self.drop_action_mode_item()
        else: self.ensure_action_mode_item(chat)
    def update_button(self, chat):
        try:
            if not action_mode(chat): return self.drop_button()
            container = get_private_field(chat, "actionsButtonsLayout")
            if container is None: self.drop_button(); self.ensure_action_mode_item(chat); return
            existing = container.findViewWithTag(BUTTON_TAG)
            if existing is not None:
                self.btn = existing; existing.setVisibility(View.VISIBLE); existing.setClickable(True); existing.setEnabled(True)
                existing.setOnClickListener(OnClickListener(lambda v: self.on_button(chat))); anim = existing.animate(); anim.cancel()
                anim.withEndAction(None); existing.setAlpha(1.0)
                anim.alpha(1.0).scaleX(1.0).scaleY(1.0).setDuration(160).setInterpolator(DecelerateInterpolator()).start()
                safe(existing.updateColors); run_on_ui_thread(lambda c=chat: self._verify_button_visible(c), 140); return
            factory = get_private_field(chat, "glassBackgroundDrawableFactory")
            colors = get_private_field(chat, "blurredBackgroundColorProvider"); provider = chat.getResourceProvider()
            icon = icon_res("msg_screencast", "menu_select_quote", "formatting_quote"); button = None
            if BlurredRoundButton is not None and factory is not None and colors is not None:
                try: button = BlurredRoundButton.create(chat.getParentActivity(), factory, colors, provider, icon, 48)
                except Exception:
                    try:
                        button = BlurredRoundButton.create(chat.getParentActivity(), factory, colors, provider)
                        button.setIcon(icon, 48); button.setIconColor(tcolor(Theme.key_glass_defaultIcon, provider))
                    except Exception as e: warn("blurred btn fallback", e); button = None
            if button is None:
                ctx = chat.getParentActivity()
                if ctx is None: self.ensure_action_mode_item(chat); return
                button = FrameLayout(ctx); bg_c = tcolor(Theme.key_chat_messagePanelBackground, provider)
                fg_c = tcolor(Theme.key_chat_messagePanelIcons, provider)
                button.setBackground(Theme.createSimpleSelectorCircleDrawable(dp(48), alpha(bg_c, 0.92), alpha(fg_c, 0.16)))
                iv = ImageView(ctx); iv.setScaleType(ImageView.ScaleType.CENTER_INSIDE); iv.setImageResource(icon)
                iv.setColorFilter(fg_c); button.addView(iv, LayoutHelper.createFrame(24, 24, Gravity.CENTER))
            button.setTag(BUTTON_TAG); button.setContentDescription("Сделать цитату"); button.setClickable(True)
            button.setFocusable(True); button.setVisibility(View.VISIBLE)
            button.setOnClickListener(OnClickListener(lambda v: self.on_button(chat)))
            safe(lambda: ScaleStateListAnimator.apply(button, 0.065, 2.0)); button.setAlpha(1.0); button.setScaleX(0.84)
            button.setScaleY(0.84)
            if isinstance(container, LinearLayout):
                params = LinearLayout.LayoutParams(dp(52), dp(52)); params.gravity = Gravity.CENTER_VERTICAL
                params.setMargins(dp(4), 0, dp(4), 0); idx = 1 if container.getChildCount() >= 2 else container.getChildCount()
                container.addView(button, idx, params)
            else:
                params = LayoutHelper.createFrame(52, 52, Gravity.CENTER); container.addView(button, container.getChildCount(), params)
                safe(button.bringToFront)
            button.animate().alpha(1.0).scaleX(1.0).scaleY(1.0).setDuration(200).setInterpolator(DecelerateInterpolator()).start()
            self.btn = button; run_on_ui_thread(lambda c=chat: self._verify_button_visible(c), 140)
        except Exception as e: warn("action button", traceback.format_exc()); self.ensure_action_mode_item(chat)
    def drop_button(self, instant=False):
        self.drop_action_mode_item(); button = self.btn; self.btn = None
        if button is None: return
        anim = button.animate(); anim.cancel(); anim.withEndAction(None)
        if instant: self.detach_button(button); return
        anim.alpha(0.0).scaleX(0.72).scaleY(0.72).setDuration(160).setInterpolator(DecelerateInterpolator()).withEndAction(
            Runnable(lambda: self.detach_button(button))).start()
    def detach_button(self, button):
        if self.btn is button: return
        parent = button.getParent()
        if parent is not None: parent.removeView(button)
    def on_row_select(self, param):
        try:
            chat, view = param.thisObject, param.args[0]
            if not action_mode(chat) or not isinstance(view, ChatActionCell): return
            msg = view.getMessageObject()
            if not is_service(msg): return
            touch = (float(param.args[2]), float(param.args[3]))
            call_private(chat, "addToSelectedMessages", (MessageObject, Boolean.TYPE), (msg, bool(param.args[1])))
            safe(lambda: call_private(chat, "updateActionModeTitle")); safe(chat.updateVisibleRows)
            self.sync_cells(chat, touched=(view, touch)); param.setResult(None)
        except Exception as e: warn("row select", e)
    def read_sel_theme(self, chat):
        provider = chat.getResourceProvider(); delegate = get_private_field(chat, "themeDelegate")
        dark = bool(getattr(delegate, "isDark", False)) if delegate is not None else bool(Theme.isCurrentThemeDark())
        sel_paint = (safe(lambda: provider.getPaint(Theme.key_paint_chatMessageBackgroundSelected))
                     if provider is not None else None) or safe(
            lambda: Theme.getThemePaint(Theme.key_paint_chatMessageBackgroundSelected))
        content = safe(chat.getContentView); bg_view = getattr(content, "backgroundView", None) if content is not None else None
        return provider, dark, sel_paint, bg_view
    def ensure_fx(self, cell, msg, provider, animated):
        key = System.identityHashCode(cell); fx = self.cell_fx.get(key); msg_id = msg.getId()
        if fx is None:
            fx = CellFx(cell, provider, msg_id); self.cell_fx[key] = fx; fx.set_visible(self.selecting, animated)
            fx.set_selected(msg_id in self.selected_ids, animated)
        elif fx.msg_id != msg_id:
            fx.msg_id = msg_id; fx.set_visible(self.selecting, False); fx.set_selected(msg_id in self.selected_ids, False)
        return fx
    def sync_cells(self, chat, touched=None):
        try:
            active = action_mode(chat); self.selecting = active
            if active:
                sel_msgs = selected_messages(chat)
                if not sel_msgs: sel_msgs = list(self.tracked_sel.get(System.identityHashCode(chat), {}).values())
                self.selected_ids = {msg.getId() for msg in sel_msgs if msg is not None and is_service(msg)}
            else: self.selected_ids = set()
            self.sel_theme = self.read_sel_theme(chat); provider = self.sel_theme[0]
            touched_cell, touch_xy = touched if touched is not None else (None, None)
            touched_id = System.identityHashCode(touched_cell) if touched_cell is not None else None; seen = set()
            list_view = chat.getChatListView()
            for index in range(list_view.getChildCount() if list_view is not None else 0):
                cell = list_view.getChildAt(index)
                if not isinstance(cell, ChatActionCell): continue
                msg = cell.getMessageObject()
                if not is_service(msg): continue
                key = System.identityHashCode(cell); seen.add(key)
                if active:
                    fx = self.ensure_fx(cell, msg, provider, True); fx.set_visible(True, True)
                    fx.set_selected(msg.getId() in self.selected_ids, True, touch=touch_xy if key == touched_id else None)
                elif key in self.cell_fx: fx = self.cell_fx[key]; fx.set_selected(False, True); fx.set_visible(False, True)
            if not active:
                for key, fx in list(self.cell_fx.items()):
                    if key not in seen: self.cell_fx.pop(key, None)
                run_on_ui_thread(self.clear_stale_fx, 400)
        except Exception as e: warn("service selection", e)
    def clear_stale_fx(self):
        if self.selecting: return
        for key, fx in list(self.cell_fx.items()):
            if not fx.active(): self.cell_fx.pop(key, None)
    def draw_sel_bg(self, param):
        if not self.selecting and not self.cell_fx: return
        try:
            cell, canvas = param.thisObject, param.args[0]
            if cell.getParent() is None: return
            msg = cell.getMessageObject()
            if not is_service(msg): return
            key = System.identityHashCode(cell)
            if not self.selecting and key not in self.cell_fx: return
            provider, dark, sel_paint, bg_view = self.sel_theme; fx = self.ensure_fx(cell, msg, provider, False)
            fx.draw_bg(canvas, cell, provider, dark, sel_paint, bg_view)
        except Exception: pass
    def draw_sel_cb(self, param):
        if not self.selecting and not self.cell_fx: return
        try:
            cell, canvas = param.thisObject, param.args[0]; key = System.identityHashCode(cell); fx = self.cell_fx.get(key)
            if fx is None: return
            fx.draw_cb(canvas, cell, self.sel_theme[0])
            if not self.selecting and not fx.active(): self.cell_fx.pop(key, None)
        except Exception: pass
    def on_button(self, chat):
        try:
            msgs = selected_messages(chat)
            if not msgs: msgs = self._sync_tracked_sel(chat)
            msgs = sorted([m for m in msgs if m is not None], key=lambda m: _to_int(safe(m.getId, 0), 0))
            if not msgs: return BulletinHelper.show_error("Нет сообщений")
            self.tracked_sel.pop(System.identityHashCode(chat), None); self._sel_depth.pop(System.identityHashCode(chat), None)
            safe(chat.clearSelectionMode); self.show_sheet(chat, msgs)
        except Exception as e: warn("on_button", traceback.format_exc()); BulletinHelper.show_error(f"Ошибка квоты: {str(e)[:80]}")
    def on_menu(self, context):
        try:
            msg, fragment = context.get("message"), context.get("fragment")
            if msg is None: return BulletinHelper.show_error("Не удалось получить сообщение")
            if not isinstance(fragment, ChatActivity): return BulletinHelper.show_error("Цитату можно создать только из чата")
            group = context.get("groupedMessages"); items = getattr(group, "messages", None) if group is not None else None
            msgs = [items.get(i) for i in range(items.size())] if items is not None and items.size() else [msg]
            self.show_sheet(fragment, sorted(msgs, key=lambda m: m.getId()))
        except Exception as e: warn("menu quote", e); BulletinHelper.show_error("Не удалось создать цитату")
    def make_sticker(self, msgs, chat, reply_to, redactions=None, need_preload=True,
                     target_account=None, target_dialog_id=None, frame_ms=0, frame_map=None, dialog_cfg=None):
        account = chat.getCurrentAccount() if target_account is None else target_account
        dialog_id = chat.getDialogId() if target_dialog_id is None else target_dialog_id
        dialog = AlertDialogBuilder(chat.getParentActivity(), AlertDialogBuilder.ALERT_TYPE_SPINNER).set_title("Рендер стикера...").show()
        def task():
            try:
                bmp, _ = self.render_preview(
                    msgs, chat, sticker=True, redactions=redactions, need_preload=need_preload,
                    frame_ms=frame_ms, frame_map=frame_map, dialog_cfg=dialog_cfg)
                if bmp is None: raise Exception("рендер вернул пустой результат")
                run_on_ui_thread(lambda: (dialog.dismiss(), self.send_quote(bmp, account, dialog_id, reply_to, "sticker")))
            except Exception as e:
                warn("render", traceback.format_exc()); error = str(e)[:120]
                run_on_ui_thread(lambda: (dialog.dismiss(), BulletinHelper.show_error(error)))
        run_on_queue(task, PLUGINS_QUEUE)
    def _with_renderer(self, msgs, chat, sticker=False, redactions=None, need_preload=True, collect=False, fn=None, dialog_cfg=None):
        opt = self.prefs.options(self.logo_image(), sticker, dialog_cfg=dialog_cfg)
        is_dlg = bool(dialog_cfg is not None and getattr(dialog_cfg, "enabled", False))
        bg = None if (not is_dlg and (opt.transparent or opt.bg_type != 0)) or (is_dlg and opt.bg_type == 2) else self.chat_background(chat)
        try:
            if need_preload and not opt.hide_media: safe(lambda: preload(msgs, chat.getCurrentAccount()))
            rend = Renderer(msgs, chat, opt, redactions=redactions, collect=collect,
                            img_loader=self.load_mask_image, media_loader=self.load_mask_info)
            return fn(rend, bg, opt)
        finally:
            if bg is not None: safe(bg.recycle)
    def render_preview_plan(self, msgs, chat, sticker=False, redactions=None, need_preload=True, frame_ms=0, frame_map=None, dialog_cfg=None):
        def _run(rend, bg, opt):
            plan, static_bmp = rend.render_plan(bg)
            if static_bmp is not None: return None, static_bmp, opt
            if plan is None: return None, None, opt
            return plan, rend.render_bitmap_from_plan(plan, t_ms=frame_ms, frame_map=frame_map), opt
        return self._with_renderer(msgs, chat, sticker, redactions, need_preload, False, _run, dialog_cfg=dialog_cfg)
    def render_preview(self, msgs, chat, sticker=False, redactions=None, need_preload=True, frame_ms=0, frame_map=None, dialog_cfg=None):
        def _run(rend, bg, opt):
            if frame_ms > 0 or frame_map:
                plan, static_bmp = rend.render_plan(bg)
                if static_bmp is not None: return static_bmp, opt
                if plan is None: return None, opt
                try: return rend.render_bitmap_from_plan(plan, t_ms=frame_ms, frame_map=frame_map), opt
                finally: recycle_anim_plan_overlays(plan); safe(plan.base_bmp.recycle)
            return rend.render_bitmap(bg), opt
        return self._with_renderer(msgs, chat, sticker, redactions, need_preload, False, _run, dialog_cfg=dialog_cfg)
    def render_dialog_feed(self, msgs, chat, redactions=None, need_preload=False, dialog_cfg=None):
        return self._with_renderer(
            msgs, chat, False, redactions, need_preload, False,
            lambda rend, bg, _opt: rend.render_dialog_feed(bg), dialog_cfg=dialog_cfg,
        )
    def render_editor(self, msgs, chat, redactions=None, need_preload=True):
        return self._with_renderer(msgs, chat, False, redactions, need_preload, True, lambda rend, bg, _opt: rend.render_editor(bg))
    def chat_background(self, chat):
        key = (chat.getDialogId(), AndroidUtilities.displaySize.x, AndroidUtilities.displaySize.y)
        now, cached = time.time(), self.bg_cache
        if not (cached and cached[0] == key and now - cached[1] < 4.0):
            bmp = safe(lambda: wallpaper(chat))
            if bmp is None: return None
            if cached: cached[2].recycle()
            self.bg_cache = cached = (key, now, bmp)
        return cached[2].copy(cached[2].getConfig(), False)
    def show_sheet(self, chat, msgs, open_redact=False, on_close=None, custom_builder=None, dialog_mode=False):
        try:
            account, dialog_id = chat.getCurrentAccount(), chat.getDialogId()
            reply_to = (safe(chat.getThreadMessage)
                        or top_reply(account, safe(chat.getTopicId, 0), dialog_id)
                        or (top_reply(account, topic_of(account, msgs[0], dialog_id), dialog_id) if dialog_id and msgs else None))
            Sheet(self, chat, msgs, reply_to, open_redact=open_redact, on_close=on_close,
                  custom_builder=custom_builder, dialog_mode=dialog_mode).show()
        except Exception as e:
            warn("preview sheet", traceback.format_exc()); BulletinHelper.show_error(f"Не удалось открыть предпросмотр: {str(e)[:60]}")
    def open_custom_dialog(self, chat, initial_msgs=None, dialog_mode=False):
        try:
            builder = CustomDialogBuilder(self, chat, initial_msgs=initial_msgs, dialog_mode=dialog_mode)
            msgs = builder.build_messages()
            self.show_sheet(chat, msgs, custom_builder=builder, dialog_mode=dialog_mode)
        except Exception as e:
            warn("custom dialog", traceback.format_exc())
            label_err = "кастом диалог" if dialog_mode else "кастом цитату"
            BulletinHelper.show_error(f"Не удалось открыть {label_err}: {str(e)[:60]}")
    def on_custom_menu(self, context):
        try:
            msg, fragment = context.get("message"), context.get("fragment")
            if not isinstance(fragment, ChatActivity): return self.on_custom_settings()
            msgs = []
            if msg is not None:
                group = context.get("groupedMessages"); items = getattr(group, "messages", None) if group is not None else None
                msgs = [items.get(i) for i in range(items.size())] if items is not None and items.size() else [msg]
                msgs = sorted(msgs, key=lambda m: m.getId())
            self.open_custom_dialog(fragment, initial_msgs=msgs, dialog_mode=False)
        except Exception as e: warn("custom menu", e); BulletinHelper.show_error("Не удалось открыть кастом цитату")
    def on_custom_chat_menu(self, context):
        try:
            fragment = context.get("fragment") if context else None
            if not isinstance(fragment, ChatActivity): fragment = get_last_fragment()
            if isinstance(fragment, ChatActivity): self.open_custom_dialog(fragment, dialog_mode=False)
            else: self.on_custom_settings()
        except Exception as e: warn("custom chat menu", e); BulletinHelper.show_error("Не удалось открыть кастом цитату")
    def on_custom_settings(self, *_):
        try:
            fragment = get_last_fragment()
            act = (safe(fragment.getParentActivity) if fragment is not None else None) or LaunchActivity.instance or ApplicationLoader.applicationContext
            if act is None: return BulletinHelper.show_error("Нет активного экрана")
            provider = safe(fragment.getResourceProvider) if fragment is not None else None
            acc = _to_int(
                safe(fragment.getCurrentAccount) if fragment is not None else None,
                _to_int(safe(lambda: UserConfig.selectedAccount), 0),
            )
            cur_user = safe(lambda: UserConfig.getInstance(jint(acc)).getCurrentUser())
            proxy = CustomChatProxy(act, provider, acc, cur_user=cur_user); self.open_custom_dialog(proxy, dialog_mode=False)
        except Exception as e:
            warn("custom settings", traceback.format_exc())
            BulletinHelper.show_error(f"Не удалось открыть кастом цитату: {str(e)[:60]}")
    def on_custom_dialog_menu(self, context):
        try:
            msg, fragment = context.get("message"), context.get("fragment")
            if not isinstance(fragment, ChatActivity): return self.on_custom_dialog_settings()
            msgs = []
            if msg is not None:
                group = context.get("groupedMessages"); items = getattr(group, "messages", None) if group is not None else None
                msgs = [items.get(i) for i in range(items.size())] if items is not None and items.size() else [msg]
                msgs = sorted(msgs, key=lambda m: m.getId())
            self.open_custom_dialog(fragment, initial_msgs=msgs, dialog_mode=True)
        except Exception as e: warn("custom dialog menu", e); BulletinHelper.show_error("Не удалось открыть кастом диалог")
    def on_custom_dialog_chat_menu(self, context):
        try:
            fragment = context.get("fragment") if context else None
            if not isinstance(fragment, ChatActivity): fragment = get_last_fragment()
            if isinstance(fragment, ChatActivity): self.open_custom_dialog(fragment, dialog_mode=True)
            else: self.on_custom_dialog_settings()
        except Exception as e: warn("custom dialog chat menu", e); BulletinHelper.show_error("Не удалось открыть кастом диалог")
    def on_custom_dialog_settings(self, *_):
        try:
            fragment = get_last_fragment()
            act = (safe(fragment.getParentActivity) if fragment is not None else None) or LaunchActivity.instance or ApplicationLoader.applicationContext
            if act is None: return BulletinHelper.show_error("Нет активного экрана")
            provider = safe(fragment.getResourceProvider) if fragment is not None else None
            acc = _to_int(
                safe(fragment.getCurrentAccount) if fragment is not None else None,
                _to_int(safe(lambda: UserConfig.selectedAccount), 0),
            )
            cur_user = safe(lambda: UserConfig.getInstance(jint(acc)).getCurrentUser())
            proxy = CustomChatProxy(act, provider, acc, cur_user=cur_user); self.open_custom_dialog(proxy, dialog_mode=True)
        except Exception as e:
            warn("custom dialog settings", traceback.format_exc())
            BulletinHelper.show_error(f"Не удалось открыть кастом диалог: {str(e)[:60]}")
    def export_anim_quote(self, msgs, chat, account, dialog_id, reply_to, mode, redactions=None, need_preload=True, activity=None, notify=None, dialog_cfg=None):
        ctx = activity or safe(chat.getParentActivity)
        if ctx is None: return BulletinHelper.show_error("Нет активного экрана")
        provider = safe(chat.getResourceProvider); is_gif_file = mode in ("file_gif", "save_gif", "share_gif")
        title = "Экспорт GIF..." if (mode == "gif" or is_gif_file) else "Экспорт видео..."; cancel_flag = [False]
        dlg = AlertDialogBuilder(ctx, AlertDialogBuilder.ALERT_TYPE_LOADING, resources_provider=provider); dlg.set_title(title)
        dlg.set_message("Подготовка кадров...")
        dlg.set_negative_button("Отмена", lambda d, _w: (cancel_flag.__setitem__(0, True), d.dismiss())); dlg.show()
        dlg.set_canceled_on_touch_outside(False); dlg.set_progress(0)
        def on_progress(pct): run_on_ui_thread(lambda p=max(0, min(100, int(pct))): safe(lambda: dlg.set_progress(p)))
        def task():
            plan = static_bmp = None
            try:
                plan, static_bmp, opt = self._with_renderer(
                    msgs, chat, False, redactions, need_preload, False,
                    lambda rend, bg, o: (*rend.render_plan(bg), o),
                    dialog_cfg=dialog_cfg,
                )
                if cancel_flag[0]: return
                if plan is None:
                    if static_bmp is None: raise Exception("не удалось отрендерить цитату")
                    data = encode_bitmap(static_bmp, opt); safe(static_bmp.recycle); static_bmp = None
                    if mode in ("gif", "video"):
                        run_on_ui_thread(lambda: (dlg.dismiss(), self.send_quote(data, account, dialog_id, reply_to, "photo")))
                    elif mode in ("file_gif", "file_video"):
                        run_on_ui_thread(lambda: (dlg.dismiss(), self.send_quote(data, account, dialog_id, reply_to, "file")))
                    elif mode in ("save_gif", "save_video"):
                        run_on_ui_thread(lambda: (dlg.dismiss(), self.save_image(data, ctx, None, notify or toast)))
                    else: run_on_ui_thread(lambda: (dlg.dismiss(), self.share_image(data, ctx, None)))
                    return
                stamp = int(time.time() * 1000)
                if is_gif_file:
                    out_path = self.tmp_path(f"q_{stamp}.gif")
                    w, h, dur_sec = encode_gif_plan(
                        plan, out_path, self.load_mask_info, chat=chat,
                        on_progress=on_progress, cancel_flag=cancel_flag)
                else:
                    out_path = self.tmp_path(f"q_{stamp}.mp4")
                    include_audio = mode in ("video", "file_video", "save_video", "share_video")
                    w, h, dur_sec = encode_mp4_plan(
                        plan, out_path, self.load_mask_info, chat=chat,
                        include_audio=include_audio, on_progress=on_progress, cancel_flag=cancel_flag)
                if cancel_flag[0]: _rm(out_path); return
                def finish_ui():
                    dlg.dismiss()
                    if mode in ("gif", "video", "file_video", "file_gif"):
                        self.send_anim_quote(out_path, mode, w, h, dur_sec, account, dialog_id, reply_to)
                    elif mode in ("save_gif", "save_video"): self.save_anim_media(out_path, mode, ctx, notify or toast)
                    else: self.share_anim_media(out_path, mode, ctx)
                run_on_ui_thread(finish_ui)
            except Exception as e:
                if cancel_flag[0]: return
                warn("anim export", traceback.format_exc()); err = str(e)[:110]
                run_on_ui_thread(lambda: (dlg.dismiss(), BulletinHelper.show_error(f"Ошибка: {err}")))
            finally:
                if plan is not None: recycle_anim_plan_overlays(plan); safe(plan.base_bmp.recycle)
                if static_bmp is not None: safe(static_bmp.recycle)
        threading.Thread(target=task, daemon=True).start()
    def send_anim_quote(self, path, mode, w, h, dur_sec, account, dialog_id, reply_to):
        def prepare():
            file = File(path); doc = TLRPC.TL_document(); doc.id = 0; doc.access_hash = 0
            doc.file_reference = bytearray(); doc.date = int(time.time())
            doc.mime_type = "image/gif" if mode == "file_gif" else "video/mp4"; doc.size = file.length(); doc.dc_id = 0
            fname = TLRPC.TL_documentAttributeFilename(); fname.file_name = file.getName(); doc.attributes.add(fname)
            if mode in ("gif", "video", "file_video"):
                av = TLRPC.TL_documentAttributeVideo(); av.round_message = False; av.supports_streaming = True; av.nosound = True
                av.w = int(w); av.h = int(h); av.duration = float(dur_sec); doc.attributes.add(av)
            if mode in ("gif", "file_gif"): doc.attributes.add(TLRPC.TL_documentAttributeAnimated())
            thumb_bmp = None
            if mode == "file_gif": thumb_bmp = safe(lambda: ImageLoader.loadBitmap(path, None, 90, 90, True))
            else:
                thumb_bmp = safe(lambda: SendMessagesHelper.createVideoThumbnailAtTime(path, 0))
                if thumb_bmp is None:
                    info = probe_media(path, "video/mp4")
                    if info is not None: thumb_bmp = info.preview_bmp
            if thumb_bmp is not None:
                side = 90.0 if mode == "file_gif" else 320.0; q = 55 if mode == "file_gif" else 80
                thumb = safe(lambda: ImageLoader.scaleAndSaveImage(thumb_bmp, side, side, q, False))
                if thumb is not None: doc.thumbs.add(thumb); doc.flags |= 1
                safe(thumb_bmp.recycle)
            def send_ui():
                try:
                    extra = HashMap(); extra.put("originalPath", path)
                    if mode in ("file_video", "file_gif"): extra.put("forceDocument", "1")
                    params = SendMessagesHelper.SendMessageParams.of(
                        doc, None, path, dialog_id, reply_to, reply_to, None, None, None, extra,
                        True, 0, 0, 0, None, None, False)
                    SendMessagesHelper.getInstance(account).sendMessage(params)
                    msg_txt = "GIF отправлена" if mode == "gif" else ("Видео отправлено" if mode == "video" else "Отправлено")
                    toast(msg_txt, "forward")
                except Exception as e:
                    warn("send anim", traceback.format_exc()); BulletinHelper.show_error(f"Ошибка отправки: {str(e)[:100]}")
            run_on_ui_thread(send_ui)
        background(prepare, "Ошибка отправки")
    def _ensure_perm_hook(self, err_msg):
        string_array = jarray(find_class("java.lang.String"))
        if self.permission_hook is None:
            self.permission_hook = self.hook_private(
                LaunchActivity, "onRequestPermissionsResult",
                (Integer.TYPE, string_array, jarray(jint)), Hook(after=self.on_gallery_permission))
        if self.permission_hook is None: BulletinHelper.show_error(err_msg); return None
        return string_array
    def _need_legacy_write_perm(self, activity, payload):
        if not (activity is not None and 23 <= Build.VERSION.SDK_INT < 29
                and activity.checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED):
            return False
        self.refs["gallery_permission"] = payload; string_array = self._ensure_perm_hook("Не удалось запросить доступ к хранилищу")
        if string_array is None: self.refs.pop("gallery_permission", None); return True
        activity.requestPermissions(string_array([Manifest.permission.WRITE_EXTERNAL_STORAGE]), GALLERY_REQUEST); return True
    def _save_to_gallery(self, path, name, mime, media_type, activity, notify):
        token = f"gallery_{int(time.time() * 1000)}"; callback = Saved(lambda uri: self.gallery_saved(token, notify))
        self.refs[token] = callback
        try:
            self.own_save_at = time.monotonic()
            MediaController.saveFile(path, activity or ApplicationLoader.applicationContext, media_type, name, mime, callback, False)
        except Exception: self.refs.pop(token, None); raise
    def _open_share_chooser(self, uri, mime, activity):
        try:
            intent = Intent(Intent.ACTION_SEND); intent.setType(mime); intent.putExtra(Intent.EXTRA_STREAM, uri)
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION); chooser = Intent.createChooser(intent, "Поделиться")
            if activity is None: chooser.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            (activity or ApplicationLoader.applicationContext).startActivity(chooser)
        except Exception as e: BulletinHelper.show_error(f"Ошибка отправки: {str(e)[:60]}")
    def _open_dialogs_picker(self, ref_key, extra_flags, on_dids, sheet=None, warn_tag="chat picker"):
        def open_picker():
            try:
                fragment = get_last_fragment()
                if fragment is None: return BulletinHelper.show_error("Нет активного экрана")
                args = Bundle(); args.putInt("dialogsType", 3); args.putBoolean("resetDelegate", False)
                for key in ("onlySelect", "closeFragment", "allowGlobalSearch", "allowUsers", "allowBots",
                            "allowGroups", "allowMegagroups", "allowLegacyGroups", "allowChannels") + tuple(extra_flags):
                    args.putBoolean(key, True)
                picker = DialogsActivity(args)
                if sheet is not None:
                    if self.dialog_destroy_hook is None:
                        self.dialog_destroy_hook = self.hook_private(
                            DialogsActivity, "onFragmentDestroy", (), Hook(after=self.on_picker_destroy))
                    self.refs["sender_picker_sheet"] = (picker, sheet); safe(sheet.hide)
                delegate = Picked(on_dids); self.refs[ref_key] = delegate; picker.setDelegate(delegate)
                fragment.presentFragment(picker)
            except Exception as e:
                warn(warn_tag, e)
                if sheet is not None:
                    pair = self.refs.pop("sender_picker_sheet", None)
                    if pair is not None: safe(pair[1].show)
                BulletinHelper.show_error("Не удалось открыть выбор чата")
        run_on_ui_thread(open_picker)
    def save_anim_media(self, path, mode, activity, notify):
        if self._need_legacy_write_perm(activity, ("anim", path, mode, activity, notify)): return
        def prepare():
            is_gif = mode == "save_gif"; stamp = int(time.time() * 1000)
            self._save_to_gallery(
                path, f"quote_{stamp}.{'gif' if is_gif else 'mp4'}",
                "image/gif" if is_gif else "video/mp4", 0 if is_gif else 1, activity, notify,
            )
        background(prepare, "Ошибка сохранения")
    def share_anim_media(self, path, mode, activity):
        try: self._open_share_chooser(file_uri(path), "image/gif" if mode == "share_gif" else "video/mp4", activity)
        except Exception as e: BulletinHelper.show_error(f"Ошибка отправки: {str(e)[:60]}")
    def pick_chat_target(self, on_target):
        self._open_dialogs_picker(
            "picker", ("canSelectTopics", "checkCanWrite"),
            lambda chosen, dids: self._on_target_picked(chosen, dids, on_target),
            warn_tag="chat target picker",
        )
    def _on_target_picked(self, fragment, dids, on_target):
        topic = dids.get(0) if dids is not None and dids.size() else None
        if topic is None or topic.dialogId == 0: return BulletinHelper.show_error("Чат не выбран")
        account = fragment.getCurrentAccount(); act = safe(fragment.getParentActivity) or ApplicationLoader.applicationContext
        self.refs.pop("picker", None); safe(fragment.finishFragment)
        on_target(account, topic.dialogId, top_reply(account, topic.topicId, topic.dialogId), act)
    def send_quote(self, data, account, dialog_id, reply_to, mode):
        fmt = self.prefs.format()
        def prepare():
            stamp = int(time.time() * 1000)
            if mode == "sticker":
                bmp = data if isinstance(data, Bitmap) else BitmapFactory.decodeByteArray(data, 0, len(data))
                if bmp is None: raise Exception("не удалось декодировать изображение")
                path = self.tmp_path(f"q_{stamp}.webp")
                try: bmp = fit_sticker(bmp); write_webp(bmp, path)
                finally: safe(bmp.recycle)
                media = make_document(path, "image/webp", sticker=True)
            else:
                path = self.write_tmp(f"q_{stamp}.{fmt.ext}", data)
                if mode == "file": media = make_document(path, fmt.mime)
                else:
                    media = SendMessagesHelper.getInstance(account).generatePhotoSizes(path, None)
                    if media is None: raise Exception("не удалось подготовить фото")
            run_on_ui_thread(lambda: self.deliver(media, path, account, dialog_id, reply_to, mode))
        background(prepare, "Ошибка отправки")
    def deliver(self, media, path, account, dialog_id, reply_to, mode):
        try:
            extra = HashMap(); extra.put("originalPath", path); build = SendMessagesHelper.SendMessageParams.of
            if mode == "photo":
                params = build(media, None, dialog_id, reply_to, reply_to, None, None, None, extra, True, 0, 0, 0, None, False, False)
            else:
                params = build(media, None, path, dialog_id, reply_to, reply_to, None, None, None, extra, True, 0, 0, 0, None, None, False)
            SendMessagesHelper.getInstance(account).sendMessage(params)
            if mode == "sticker": toast("Стикер отправлен", "smile_to_sticker")
            else: toast("Отправлено", "forward")
        except Exception as e: warn("send", traceback.format_exc()); BulletinHelper.show_error(f"Ошибка отправки: {str(e)[:100]}")
    def pick_chat(self, data): self.pick_chat_target(lambda acc, did, rto, _act: self.send_quote(data, acc, did, rto, "photo"))
    def on_picked(self, fragment, dids, data):
        self._on_target_picked(fragment, dids, lambda acc, did, rto, _act: self.send_quote(data, acc, did, rto, "photo"))
    def share_image(self, data, activity, view):
        if view is not None: haptic(view)
        fmt = self.prefs.format()
        background(lambda: run_on_ui_thread(lambda u=file_uri(self.write_tmp(f"share_{int(time.time() * 1000)}.{fmt.ext}", data)):
                                            self._open_share_chooser(u, fmt.mime, activity)), "Ошибка отправки")
    def save_image(self, data, activity, view, notify):
        if view is not None: haptic(view)
        if self._need_legacy_write_perm(activity, (data, activity, view, notify)): return
        fmt = self.prefs.format()
        def prepare():
            name = f"quote_{int(time.time() * 1000)}.{fmt.ext}"
            self._save_to_gallery(self.write_tmp(name, data), name, fmt.mime, 0, activity, notify)
        background(prepare, "Ошибка сохранения")
    def gallery_saved(self, token, notify): self.refs.pop(token, None); notify("Сохранено в галерею", "ic_save_to_gallery")
    def request_media_access(self, *_):
        fragment = safe(get_last_fragment); activity = safe(fragment.getParentActivity) if fragment is not None else None
        if activity is None: return BulletinHelper.show_error("Нет активного экрана")
        if has_media_permission(activity) or has_capture_permission(activity): return
        perm = Manifest.permission.READ_MEDIA_IMAGES if Build.VERSION.SDK_INT >= 33 else Manifest.permission.READ_EXTERNAL_STORAGE
        string_array = self._ensure_perm_hook("Не удалось запросить доступ к медиа")
        if string_array is not None: activity.requestPermissions(string_array([perm]), SHOT_REQUEST)
    def on_shot_toggle(self, value):
        self.set_setting("screenshot_intercept", bool(value), reload_settings=True)
        if value:
            ctx = ApplicationLoader.applicationContext
            if ctx is not None and not has_media_permission(ctx) and not has_capture_permission(ctx):
                run_on_ui_thread(self.request_media_access)
    def on_gallery_permission(self, param):
        try:
            req = int(param.args[0])
            if req == SHOT_REQUEST:
                granted = param.args[2]
                if granted is not None and len(granted) and int(granted[0]) == PackageManager.PERMISSION_GRANTED:
                    self.set_setting("screenshot_intercept", True, reload_settings=True)
                    toast("Перехват скриншотов активен", "ic_save_to_gallery")
                else: BulletinHelper.show_error("Для перехвата скриншотов нужен доступ к фото")
                return
            if req != GALLERY_REQUEST: return
            pending = self.refs.pop("gallery_permission", None)
            if pending is None: return
            granted = param.args[2]
            if granted is not None and len(granted) and int(granted[0]) == PackageManager.PERMISSION_GRANTED:
                if pending[0] == "anim": self.save_anim_media(*pending[1:])
                else: self.save_image(*pending)
            else: BulletinHelper.show_error("Для сохранения нужен доступ к хранилищу")
        except Exception as e: warn("gallery permission", e)
    def copy_image(self, data, view, notify):
        haptic(view); context = ApplicationLoader.applicationContext; ext = self.prefs.format().ext
        def copy():
            uri = file_uri(self.write_tmp(f"c_{int(time.time() * 1000)}.{ext}", data))
            clip = ClipData.newUri(context.getContentResolver(), "Image", uri)
            def set_clip():
                try: context.getSystemService(Context.CLIPBOARD_SERVICE).setPrimaryClip(clip); notify("Скопировано", "copy")
                except Exception as e: BulletinHelper.show_error(f"Ошибка копирования: {str(e)[:60]}")
            run_on_ui_thread(set_clip)
        background(copy, "Ошибка копирования")
    def tmp_path(self, name): os.makedirs(self.tmp, exist_ok=True); return os.path.join(self.tmp, name)
    def write_tmp(self, name, data):
        path = self.tmp_path(name)
        with open(path, "wb") as file: file.write(bytes(data))
        return path
    def sweep(self, max_age=TMP_AGE):
        if not self.tmp or not os.path.isdir(self.tmp): return
        keep = {os.path.abspath(p) for p in (self.logo_path(), self.mask_image_path()) if p}; sheet = self.active_sheet
        if sheet is not None:
            for p in list(sheet.redactions.span_images.values()) + list(sheet.redactions.msg_images.values()):
                if p: keep.add(os.path.abspath(p))
        try:
            now = time.time()
            for name in os.listdir(self.tmp):
                path = os.path.join(self.tmp, name)
                if os.path.abspath(path) not in keep and os.path.isfile(path) and now - os.path.getmtime(path) >= max_age: _rm(path)
        except Exception as e: warn("temp cleanup", e)
    def watermark_summary(self):
        prefs = self.prefs
        if not prefs.flag("watermark_enabled"): return "Выкл"
        raw = self.get_setting("watermark_text", "@username"); text = "" if raw is None else str(raw).strip()
        if prefs.flag("watermark_tile") and text: return f"Вкл · {text} · Замощение"
        parts = ["Вкл"]
        if text: parts.append(text); parts.append(POSITIONS[prefs.num("watermark_position", 0, 0, len(POSITIONS) - 1)])
        if self.logo_path(): parts.append("логотип")
        return " · ".join(parts)
    def cache_peer(self, account, kind, peer_id, obj):
        if obj is not None: self.peer_cache[(int(account), str(kind), int(peer_id))] = obj
    def global_sender_spec(self):
        raw = str(self.get_setting("fake_sender_spec", "") or "").strip()
        if not raw: return None
        parts = raw.split(":", 2)
        if len(parts) < 2: return None
        kind, sid = parts[0], parts[1]; pid = safe(lambda: int(sid), 0) or 0
        if pid <= 0: return None
        name = parts[2] if len(parts) > 2 else ""; return kind, pid, name
    def global_sender(self, account=None):
        if not self.prefs.flag("fake_sender_enabled"): return None
        spec = self.global_sender_spec()
        if spec is None: return None
        kind, pid, name = spec; acc = int(account if account is not None else safe(lambda: int(UserConfig.selectedAccount), 0) or 0)
        obj = self.peer_cache.get((acc, kind, pid)) or cached_peer(acc, kind, pid)
        if obj is not None: self.peer_cache[(acc, kind, pid)] = obj
        else:
            q = str(self.get_setting("fake_sender_query", "") or "").strip() or (
                f"-100{pid}" if kind == "channel" else (f"-{pid}" if kind == "chat" else str(pid)))
            wkey = (acc, kind, pid)
            if wkey not in self.peer_warming:
                self.peer_warming.add(wkey)
                resolve_peer_async(acc, q, force_chat=(kind in ("channel", "chat")), on_done=lambda o, _e: self.cache_peer(acc, kind, pid, o))
        return kind, pid, name, obj
    def global_sender_summary(self):
        spec = self.global_sender_spec()
        if spec is None: return "Нажмите, чтобы указать @username, ID, канал или группу"
        kind, pid, name = spec; acc = int(safe(lambda: int(UserConfig.selectedAccount), 0) or 0)
        obj = self.peer_cache.get((acc, kind, pid)) or cached_peer(acc, kind, pid); return peer_subtext(kind, pid, name, obj)
    def global_sender_icon(self):
        spec = self.global_sender_spec()
        if spec is None: return "msg_contacts_name"
        return {"channel": "msg_channel", "chat": "msg_groups"}.get(spec[0], "msg_contacts_name")
    def clear_global_sender(self, *_):
        self.set_setting("fake_sender_spec", ""); self.set_setting("fake_sender_query", "", reload_settings=True)
        toast("Отправитель сброшен", "msg_reset")
    def open_global_sender_picker(self):
        fragment = safe(get_last_fragment)
        ctx = (safe(fragment.getParentActivity) if fragment is not None else None) or ApplicationLoader.applicationContext
        if ctx is None: return BulletinHelper.show_error("Нет активного экрана")
        provider = safe(fragment.getResourceProvider) if fragment is not None else None
        acc = int(safe(fragment.getCurrentAccount, safe(lambda: int(UserConfig.selectedAccount), 0)) or 0)
        spec = self.global_sender_spec(); cur_q = str(self.get_setting("fake_sender_query", "") or "").strip()
        if not cur_q and spec is not None:
            k, pid, _ = spec; cur_q = f"-100{pid}" if k == "channel" else (f"-{pid}" if k == "chat" else str(pid))
        cur_sub = self.global_sender_summary() if spec is not None else ""
        def apply_obj(obj, raw_q):
            info = peer_kind_and_id(obj)
            if info is None: return BulletinHelper.show_error("Некорректный объект")
            kind, pid = info; title = peer_title(obj); self.cache_peer(acc, kind, pid, obj)
            self.set_setting("fake_sender_spec", f"{kind}:{pid}:{title}")
            self.set_setting("fake_sender_query", str(raw_q or "").strip())
            self.set_setting("fake_sender_enabled", True, reload_settings=True); toast(f"Выбран: {title}", "msg_contacts_name")
        self.open_peer_picker(
            ctx, provider, "Замена отправителя", acc,
            current_query=cur_q, current_sub=cur_sub, sheet=None,
            on_picked=apply_obj,
            on_reset=(lambda: self.clear_global_sender()) if spec is not None else None,
        )
    def open_peer_picker(self, ctx, provider, title, account, current_query="", current_sub="", sheet=None, on_picked=None, on_reset=None):
        try:
            black = tcolor(Theme.key_windowBackgroundWhiteBlackText, provider)
            gray = tcolor(Theme.key_windowBackgroundWhiteGrayText, provider)
            accent = tcolor(Theme.key_windowBackgroundWhiteBlueText, provider); red_col = tcolor(Theme.key_text_RedRegular, provider)
            card_bg = alpha(accent, 0.08)
            box_view = linear(ctx, vertical=True, gravity=Gravity.NO_GRAVITY); box_view.setPadding(dp(20), dp(6), dp(20), dp(4))
            if current_sub:
                cur_lbl = label(ctx, f"Сейчас: {current_sub}", 12.5, accent, bold=True); cur_lbl.setPadding(0, 0, 0, dp(6))
                box_view.addView(cur_lbl, LayoutHelper.createLinear(-1, -2))
            hint_lbl = label(ctx, "Введите @username (покажет 5 похожих) или Telegram ID (1 точный профиль)", 12, gray)
            hint_lbl.setSingleLine(False); hint_lbl.setPadding(0, 0, 0, dp(8)); box_view.addView(hint_lbl, LayoutHelper.createLinear(-1, -2))
            edit = EditTextBoldCursor(ctx); edit.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 16); edit.setTextColor(jint(black))
            edit.setHintTextColor(jint(gray)); edit.setHint("@username или Telegram ID"); edit.setSingleLine(True)
            safe(lambda: edit.setCursorColor(jint(accent)))
            safe(lambda: edit.setLineColors(jint(alpha(gray, 0.45)), jint(accent), jint(red_col)))
            if current_query: edit.setText(current_query); safe(lambda: edit.setSelection(len(current_query)))
            box_view.addView(edit, LayoutHelper.createLinear(-1, 42))
            status_lbl = label(ctx, "", 11.5, gray); status_lbl.setPadding(dp(2), dp(6), dp(2), dp(2))
            status_lbl.setVisibility(View.GONE); box_view.addView(status_lbl, LayoutHelper.createLinear(-1, -2))
            results_box = linear(ctx, vertical=True, gravity=Gravity.NO_GRAVITY)
            results_scroll = ScrollView(ctx); results_scroll.setVerticalScrollBarEnabled(False)
            results_scroll.addView(results_box, LayoutHelper.createFrame(-1, -2))
            results_scroll.setVisibility(View.GONE)
            box_view.addView(results_scroll, LayoutHelper.createLinear(-1, -2, 0, 2, 0, 4))
            is_chat = [str(current_query or "").strip().startswith("-")]; chk_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
            chk_row.setPadding(dp(2), dp(8), dp(2), dp(6))
            chk_row.setBackground(Theme.createSelectorDrawable(alpha(accent, 0.14), 2)); chk_badge = TextView(ctx)
            chk_badge.setGravity(Gravity.CENTER); chk_badge.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13)
            chk_row.addView(chk_badge, LayoutHelper.createLinear(20, 20, Gravity.CENTER_VERTICAL, 0, 0, 10, 0))
            chk_row.addView(label(ctx, "Числовой ID канала или группы", 14, black),
                            LayoutHelper.createLinear(0, -2, 1.0, Gravity.CENTER_VERTICAL))
            holder = [None]; closed = [False]; search_gen = [0]; timer_ref = [None]
            prev_len = [len(str(current_query or ""))]; resolved_single = [None]
            def make_peer_avatar(obj):
                biv_cls, av_cls = _avatar_widget_classes()
                if biv_cls is not None and av_cls is not None:
                    biv = safe(lambda: biv_cls(ctx)); av_dr = safe(av_cls)
                    if biv is not None and av_dr is not None:
                        rec = safe(biv.getImageReceiver)
                        if rec is not None: safe(lambda: rec.setCurrentAccount(jint(account)))
                        safe(lambda: biv.setRoundRadius(jint(dp(18))))
                        ok = safe(lambda: (av_dr.setInfo(jint(account), obj), True), False)
                        if not ok: ok = safe(lambda: (av_dr.setInfo(obj), True), False)
                        if not ok: av_dr = safe(lambda: av_cls(obj)) or av_dr
                        if safe(lambda: (biv.setForUserOrChat(obj, av_dr), True), False):
                            biv.setClickable(False); biv.setFocusable(False); return biv
                return avatar_badge(ctx, peer_title(obj), accent, size_dp=36, font_dp=14)
            def pick_item(obj, raw_q):
                if closed[0] or obj is None: return
                closed[0] = True
                if timer_ref[0] is not None: safe(timer_ref[0].cancel); timer_ref[0] = None
                store_peer(account, obj, from_cache=False)
                safe(lambda: holder[0] and holder[0].dismiss())
                if on_picked is not None: on_picked(obj, raw_q)
            def render_results(items, mode_tag="username", status_text="", single_query=""):
                if closed[0]: return
                results_box.removeAllViews()
                if status_text:
                    status_lbl.setText(status_text); status_lbl.setVisibility(View.VISIBLE)
                else:
                    status_lbl.setVisibility(View.GONE)
                if not items:
                    results_scroll.setVisibility(View.GONE); return
                limit_n = 1 if mode_tag == "id" else 5
                shown = items[:limit_n]
                for idx, obj in enumerate(shown):
                    row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
                    row.setPadding(dp(8), dp(7), dp(10), dp(7))
                    row.setBackground(pressable(card_bg if mode_tag == "id" else Color.TRANSPARENT, 10, alpha(accent, 0.16)))
                    av = make_peer_avatar(obj)
                    row.addView(av, LayoutHelper.createLinear(36, 36, Gravity.CENTER_VERTICAL, 0, 0, 10, 0))
                    col = linear(ctx, vertical=True, gravity=Gravity.CENTER_VERTICAL)
                    t_name = peer_title(obj) or "Профиль"
                    col.addView(label(ctx, t_name, 14.5, black, bold=True), LayoutHelper.createLinear(-1, -2))
                    uname = peer_username(obj); info = peer_kind_and_id(obj)
                    kind = info[0] if info else "user"; pid = info[1] if info else 0
                    sub_parts = []
                    if uname: sub_parts.append(f"@{uname}")
                    if kind == "channel": sub_parts.append("Канал")
                    elif kind == "chat": sub_parts.append("Группа")
                    if mode_tag == "id" and pid:
                        sub_parts.append(f"-100{pid}" if kind == "channel" else (f"-{pid}" if kind == "chat" else str(pid)))
                    sub_txt = " · ".join(sub_parts) if sub_parts else (f"ID {pid}" if pid else "Telegram")
                    col.addView(label(ctx, sub_txt, 12, accent if uname else gray), LayoutHelper.createLinear(-1, -2, 0, 1, 0, 0))
                    row.addView(col, LayoutHelper.createLinear(0, -2, 1.0, Gravity.CENTER_VERTICAL))
                    pick_q = f"@{uname}" if uname else (single_query or str(pid or ""))
                    row.setOnClickListener(OnClickListener(lambda v, o=obj, pq=pick_q: (haptic(v), pick_item(o, pq))))
                    rlp = LinearLayout.LayoutParams(-1, -2)
                    if idx > 0: rlp.topMargin = dp(2)
                    results_box.addView(row, rlp)
                max_h = dp(64) if mode_tag == "id" else dp(min(len(shown), 5) * 52 + 6)
                results_scroll.setLayoutParams(LayoutHelper.createLinear(-1, -2 if len(shown) <= 5 else int(max_h / dp(1)), 0, 2, 0, 4))
                results_scroll.setVisibility(View.VISIBLE)
            def trigger_search(raw_text, is_paste=False):
                if closed[0]: return
                if timer_ref[0] is not None: safe(timer_ref[0].cancel); timer_ref[0] = None
                search_gen[0] += 1; gen = search_gen[0]; resolved_single[0] = None
                raw = str(raw_text or "").strip()
                mode, val, hint = classify_peer_input(raw)
                if mode == "empty":
                    render_results([], "empty", ""); return
                if mode == "id":
                    if hint in ("channel", "chat") and not is_chat[0]:
                        is_chat[0] = True; sync_chk()
                    digits_len = len(str(val))
                    min_digits = 4 if (hint in ("channel", "chat") or is_chat[0]) else 5
                    if digits_len < min_digits:
                        render_results([], "id", ""); return
                    render_results([], "id", f"Поиск профиля по ID {raw}...")
                    delay = 0.08 if is_paste else 0.38
                    def run_id():
                        if closed[0] or search_gen[0] != gen: return
                        def on_id_res(obj, err):
                            if closed[0] or search_gen[0] != gen: return
                            if obj is None:
                                resolved_single[0] = None
                                render_results([], "id", err or "Профиль с таким ID не найден")
                            else:
                                resolved_single[0] = (obj, raw)
                                render_results([obj], "id", "Найден профиль (нажмите для выбора):", single_query=raw)
                        resolve_peer_async(account, raw, force_chat=is_chat[0], on_done=on_id_res)
                    tm = threading.Timer(delay, run_id); tm.daemon = True; timer_ref[0] = tm; tm.start()
                    return
                # Username search mode (top 5 closest like native Telegram @mentions)
                q_str = str(val)
                delay = 0.08 if is_paste else 0.24
                render_results([], "username", f"Поиск @{q_str}...")
                def run_uname():
                    if closed[0] or search_gen[0] != gen: return
                    def on_part(items):
                        if closed[0] or search_gen[0] != gen: return
                        if items: render_results(items, "username", f"Похожие профили ({len(items)}):")
                    def on_fin(items, _err):
                        if closed[0] or search_gen[0] != gen: return
                        if items:
                            if len(items) == 1 and peer_username(items[0]).lower() == q_str.lower():
                                resolved_single[0] = (items[0], f"@{q_str}")
                            render_results(items, "username", f"Похожие профили ({len(items)}):")
                        else:
                            render_results([], "username", f"По запросу @{q_str} ничего не найдено")
                    search_peers_by_username_async(account, q_str, limit=5, on_partial=on_part, on_done=on_fin)
                tm = threading.Timer(delay, run_uname); tm.daemon = True; timer_ref[0] = tm; tm.start()
            def sync_chk():
                on = is_chat[0]; chk_badge.setText("✓" if on else ""); chk_badge.setTextColor(jint(Color.WHITE))
                chk_badge.setBackground(rounded(accent if on else Color.TRANSPARENT, 5, stroke_color=accent if on else alpha(gray, 0.55)))
            sync_chk()
            def on_toggle_chk(v):
                haptic(v); is_chat[0] = not is_chat[0]; sync_chk()
                cur_t = str(edit.getText() or "").strip()
                if classify_peer_input(cur_t)[0] == "id": trigger_search(cur_t, is_paste=True)
            chk_row.setOnClickListener(OnClickListener(on_toggle_chk))
            box_view.addView(chk_row, LayoutHelper.createLinear(-1, -2, 0, 2, 0, 0))
            if on_reset is not None:
                rst_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL); rst_row.setPadding(dp(4), dp(9), dp(4), dp(6))
                rst_row.setBackground(Theme.createSelectorDrawable(alpha(red_col, 0.14), 2)); rst_ico = ImageView(ctx)
                rst_ico.setScaleType(ImageView.ScaleType.CENTER_INSIDE); rst_ico.setImageResource(icon_res("msg_delete", "msg_reset"))
                rst_ico.setColorFilter(jint(red_col))
                rst_row.addView(rst_ico, LayoutHelper.createLinear(18, 18, Gravity.CENTER_VERTICAL, 0, 0, 8, 0))
                rst_row.addView(label(ctx, "Сбросить замену", 14, red_col, bold=True),
                                LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL))
                rst_row.setOnClickListener(OnClickListener(lambda v: (haptic(v), safe(lambda: holder[0] and holder[0].dismiss()), on_reset())))
                box_view.addView(rst_row, LayoutHelper.createLinear(-1, -2, 0, 4, 0, 0))
            watcher = None
            if SimpleTextWatcher is not None:
                def on_txt_changed(txt):
                    s = str(txt or "")
                    pasted = (len(s) - prev_len[0]) >= 4
                    prev_len[0] = len(s)
                    trigger_search(s, is_paste=pasted)
                watcher = SimpleTextWatcher(on_txt_changed)
                safe(lambda: edit.addTextChangedListener(watcher))
            def on_apply(_dlg, _which):
                raw = str(edit.getText() or "").strip()
                if not raw: return BulletinHelper.show_error("Введите @username или ID")
                if resolved_single[0] is not None and resolved_single[0][1].lstrip("@").lower() == raw.lstrip("@").lower():
                    pick_item(resolved_single[0][0], raw); return
                if parse_peer_query(raw) is None: return BulletinHelper.show_error("Неверный формат (@username, t.me/... или ID)")
                spin = AlertDialogBuilder(ctx, AlertDialogBuilder.ALERT_TYPE_SPINNER, resources_provider=provider)
                spin.set_title("Загрузка профиля..."); prog = spin.show()
                def on_res(obj, err):
                    safe(prog.dismiss)
                    if obj is None: return BulletinHelper.show_error(err or "Не удалось найти")
                    if on_picked is not None: on_picked(obj, raw)
                resolve_peer_async(account, raw, force_chat=is_chat[0], on_done=on_res)
            def on_dismiss(*_a):
                closed[0] = True
                if timer_ref[0] is not None: safe(timer_ref[0].cancel); timer_ref[0] = None
            dismiss_proxy = Dismiss(on_dismiss)
            box_view.setTag((watcher, dismiss_proxy))
            dlg = AlertDialogBuilder(ctx, resources_provider=provider); dlg.set_title(title); dlg.set_view(box_view)
            dlg.set_positive_button("Применить", on_apply)
            dlg.set_neutral_button("Из чатов", lambda *_: self.pick_sender_dialog(account, sheet=sheet, on_picked=on_picked))
            dlg.set_negative_button("Отмена")
            if hasattr(dlg, "set_on_dismiss_listener"): safe(lambda: dlg.set_on_dismiss_listener(on_dismiss))
            shown_dlg = dlg.show(); holder[0] = shown_dlg
            java_dlg = safe(shown_dlg.get_dialog) if hasattr(shown_dlg, "get_dialog") else shown_dlg
            if java_dlg is not None and hasattr(java_dlg, "setOnDismissListener"):
                safe(lambda: java_dlg.setOnDismissListener(dismiss_proxy))
            if current_query: trigger_search(current_query, is_paste=True)
        except Exception as e:
            warn("peer picker dialog", traceback.format_exc()); BulletinHelper.show_error(f"Ошибка окна выбора: {str(e)[:60]}")
    def on_picker_destroy(self, param):
        pair = self.refs.get("sender_picker_sheet")
        if pair is not None and param.thisObject is pair[0]:
            self.refs.pop("sender_picker_sheet", None); self.refs.pop("sender_picker", None)
            run_on_ui_thread(lambda s=pair[1]: safe(s.show))
    def pick_sender_dialog(self, account, sheet=None, on_picked=None):
        self._open_dialogs_picker(
            "sender_picker", (),
            lambda chosen, dids: self.on_sender_picked(chosen, dids, on_picked),
            sheet=sheet, warn_tag="sender picker",
        )
    def on_sender_picked(self, fragment, dids, on_picked):
        topic = dids.get(0) if dids is not None and dids.size() else None
        if topic is None or topic.dialogId == 0: return BulletinHelper.show_error("Чат не выбран")
        did = int(topic.dialogId); acc = int(safe(fragment.getCurrentAccount, UserConfig.selectedAccount) or 0)
        self.refs.pop("sender_picker", None); safe(fragment.finishFragment)
        def finish(obj, q):
            if obj is None: return BulletinHelper.show_error("Не удалось загрузить профиль")
            store_peer(acc, obj, from_cache=True)
            if on_picked is not None: on_picked(obj, q)
        if did > 0:
            q = str(did); obj = cached_peer(acc, "user", did)
            if obj is not None: run_on_ui_thread(lambda: finish(obj, q))
            else: resolve_peer_async(acc, q, force_chat=False, on_done=lambda o, _e: finish(o, q))
        else:
            cid = abs(did); obj = cached_peer(acc, "channel", cid)
            if obj is not None:
                kind = peer_kind_and_id(obj)[0]; q = f"-100{cid}" if kind == "channel" else f"-{cid}"
                run_on_ui_thread(lambda: finish(obj, q))
            else: q = f"-{cid}"; resolve_peer_async(acc, q, force_chat=True, on_done=lambda o, _e: finish(o, q))
    def anon_summary(self):
        prefs = self.prefs; active = []
        if prefs.flag("anonymize_nickname"): active.append("подмена имени" if prefs.flag("anonymize_fake_name") else "имя")
        if prefs.flag("anonymize_avatar"): active.append("аватар")
        if prefs.flag("anonymize_usernames"): active.append("@юзернеймы")
        if prefs.flag("fake_sender_enabled") and self.global_sender_spec() is not None: active.append("отправитель")
        style_idx = prefs.num("anonymize_style", 0, 0, len(ANON_STYLES) - 1); style = ANON_STYLES[style_idx]
        if style_idx == 5: mode = "по разному" if prefs.choice("mask_image_mode") == 1 else "дефолт"; style = f"{style} ({mode})"
        return f"{', '.join(active).capitalize()} · {style}" if active else f"Выкл · {style}"
    def create_settings(self):
        self.held["main"] = []; prefs, slider = self.prefs, self.slider
        items = [
            Header("Кастом цитаты и диалоги"),
            Text("Кастом цитаты", subtext="Создать диалог между людьми с текстом, фото, GIF и видео",
                 icon="msg_edit", on_click=self.on_custom_settings),
            Text("Кастом диалог", subtext="Скриншот переписки или группы с шапкой, закрепами и панелью ввода",
                 icon="msg_discussion", on_click=self.on_custom_dialog_settings),
            Text("Сохранённые профили", subtext=self.saved_profiles_summary(),
                 icon="msg_contacts_name", on_click=self.on_profiles_settings),
            Divider(),
            Header("Фон"),
            Selector("bg_type", "Тип фона", 0, ["Тема чата", "Прозрачный", "Свой цвет"], icon="msg_background",
                     on_change=self.reloader("bg_type", 0)),
        ]
        if prefs.choice("bg_type") == 2:
            items.append(self.custom_row(self.palette_factory("bg_color", "#FF000000", "Цвет фона", BG_SWATCHES), "main"))
        items += [
            Switch("transparent_sticker", "Прозрачный фон для стикера", True, icon="media_sticker_stroke"),
            Divider(),
            Header("Изображение"),
            Selector("output_format", "Формат", 0, ["PNG", "JPEG"], icon="msg_photos",
                     on_change=self.reloader("output_format", 0)),
        ]
        jpeg = prefs.format().name == "JPEG"
        if jpeg: items.append(slider("jpeg_quality", "Качество JPEG", 92, 40, 100, "%"))
        items += [
            Selector("render_scale", "Масштаб", 0, RENDER_SCALE_LABELS, icon="msg_zoomin"),
            slider("image_padding", "Поля вокруг цитаты", 16, 0, 48, "dp"),
        ]
        if not jpeg: items.append(slider("corner_radius", "Скругление углов", 0, 0, 48, "dp"))
        items += [
            Divider(),
            Header("Оформление и приватность"),
            Text("Водяной знак", subtext=self.watermark_summary(), icon="msg_photo_text_framed",
                 create_sub_fragment=self.watermark_page),
            Text("Анонимизация", subtext=self.anon_summary(), icon="msg_photo_blur",
                 create_sub_fragment=self.anon_page),
            Divider(),
            Header("Скриншоты"),
            Switch("screenshot_intercept", "Перехват скриншотов", True,
                   subtext="Уведомление с кнопкой редактирования видимого фрагмента",
                   icon="msg_screencast", on_change=self.on_shot_toggle),
        ]
        ctx = ApplicationLoader.applicationContext
        if prefs.flag("screenshot_intercept", True) and ctx is not None and not has_media_permission(ctx) and not has_capture_permission(ctx):
            items.append(Text("Выдать доступ к фото", subtext="Нужен для отслеживания новых скриншотов",
                              icon="msg_photos", on_click=self.request_media_access))
        items += [
            Divider(),
            Header("Отображение"),
            Switch("show_pm_sender", "Ник и аватар в ЛС", False,
                   subtext="Показывать имя и аватар собеседника и свои в личных чатах", icon="msg_contacts_name"),
            Switch("hide_time", "Скрывать время", False, icon="msg_contacts_time"),
            Switch("hide_status", "Скрывать галочки и просмотры", False, icon="msg_markread"),
            Switch("hide_reactions", "Скрывать реакции", False, icon="msg_reactions"),
            Switch("hide_media", "Скрывать медиа", False, icon="menu_photo_off_24"),
        ]
        return items
    def watermark_page(self):
        self.held["watermark"] = []; self.sliders.clear(); self.previews = []
        prefs, slider, logo = self.prefs, self.slider, self.logo_path()
        items = [
            Header("Водяной знак"),
            Switch("watermark_enabled", "Включить водяной знак", False, icon="msg_photo_text_framed",
                   on_change=self.reloader("watermark_enabled", False)),
        ]
        if not prefs.flag("watermark_enabled"): return items
        items += [
            self.custom_row(self.preview_factory(), "watermark"),
            Divider(),
            Header("Текст"),
            Input("watermark_text", "Текст", "@username", subtext="{date}, {chat}, {count}",
                  icon="msg_photo_text_regular", on_change=self.reloader("watermark_text", "@username")),
            Selector("watermark_position", "Позиция", 0, list(POSITIONS), icon="msg_location",
                     on_change=self.on_pos_change("watermark_position", "watermark_x", "watermark_y", 0)),
            slider("watermark_size", "Размер текста", 13, 8, 48, "dp", scope="watermark"),
            slider("watermark_opacity", "Прозрачность текста", 72, 5, 100, "%", scope="watermark"),
            slider("watermark_padding", "Отступ от края", 12, 0, 64, "dp", scope="watermark"),
            slider("watermark_angle", "Наклон текста", 0, -45, 45, "°", snap=0, scope="watermark"),
            self.custom_row(self.palette_factory("watermark_color", "#FFFFFFFF", "Цвет текста", SWATCHES), "watermark"),
            Divider(),
            Header("Подложка"),
            Switch("watermark_tile", "Замостить по диагонали", False, icon="msg_media",
                   on_change=self.reloader("watermark_tile", False)),
        ]
        if not prefs.flag("watermark_tile"):
            items += [
                Switch("watermark_blur_bg", "Размытый фон под текстом", True, icon="msg_blur_radial",
                       on_change=lambda *_: self.refresh_previews()),
                slider("watermark_bg_opacity", "Прозрачность плашки", 36, 0, 100, "%", scope="watermark"),
                slider("watermark_bg_radius", "Скругление плашки", 12, 0, 32, "dp", scope="watermark"),
            ]
        items += [Divider(), Header("Логотип"), self.custom_row(self.logo_factory(), "watermark"),]
        if logo:
            items += [
                Selector("watermark_logo_position", "Позиция логотипа", 3, list(POSITIONS), icon="msg_location",
                         on_change=self.on_pos_change("watermark_logo_position", "watermark_logo_x", "watermark_logo_y", 3)),
                slider("watermark_logo_size", "Размер логотипа", 28, 12, 96, "dp", scope="watermark"),
                slider("watermark_logo_opacity", "Прозрачность логотипа", 80, 5, 100, "%", scope="watermark"),
                Text("Убрать логотип", icon="msg_delete", red=True, on_click=self.clear_logo),
            ]
        return items
    def on_pos_change(self, pos_key, x_key, y_key, default):
        def handler(*_):
            val = safe(lambda: int(self.get_setting(pos_key, default)), default)
            for k in (pos_key, x_key, y_key): self.prefs.live.pop(k, None)
            if val != 5: self.set_setting(x_key, ""); self.set_setting(y_key, "")
            self.set_setting(pos_key, val, reload_settings=True)
        return handler
    def sync_slider(self, key, value):
        entry = self.sliders.get(key)
        if entry is None: return
        value_view, seek, caption, low, high = entry; safe(lambda: value_view.setText(caption(value)))
        safe(lambda: seek.setProgress(float(value - low) / (high - low)))
    def anon_page(self):
        self.held["anon"] = []; self.previews = []; prefs = self.prefs; style = prefs.choice("anonymize_style")
        items = [
            Header("Стиль скрытия"),
            self.custom_row(self.anon_preview_factory(), "anon"),
            Selector("anonymize_style", "Эффект", 0, list(ANON_STYLES),
                     icon="msg_photo_blur", on_change=self.reloader("anonymize_style", 0)),
        ]
        for key, title, default, low, high, suffix in EFFECT_PARAMS.get(style, ()):
            items.append(self.slider(key, title, default, low, high, suffix, scope="anon"))
            if style == 5:
                items += [
                    Selector("mask_image_mode", "Режим медиа", 0, list(MASK_IMAGE_MODES),
                             icon="msg_gallery", on_change=self.reloader("mask_image_mode", 0)),
                    Selector("mask_image_span", "Многострочная замазка", 0, list(MASK_SPAN_MODES),
                             icon="msg_gallery", on_change=self.reloader("mask_image_span", 0)),
                    self.custom_row(self.mask_image_factory(), "anon"),
                ]
            if self.mask_image_path(): items.append(Text("Убрать медиа", icon="msg_delete", red=True, on_click=self.clear_mask_image))
        items += [
            Divider(),
            Header("Авто-замазка"),
            Text("Авто-замазка", subtext=self.auto_mask_summary(), icon="msg_gallery",
                 create_sub_fragment=self.auto_mask_page),
            Divider(),
            Header("Что скрывать"),
            Switch("anonymize_nickname", "Скрывать никнейм", False, icon="msg_contacts_name",
                   on_change=self.reloader("anonymize_nickname", False)),
            Switch("anonymize_avatar", "Скрывать аватар", False, icon="msg_openprofile",
                   on_change=self.reloader("anonymize_avatar", False)),
            Switch("anonymize_usernames", "Скрывать @юзернеймы в тексте", False, icon="msg_mention",
                   on_change=self.reloader("anonymize_usernames", False)),
            Divider(),
            Header("Подмена имени"),
            Switch("anonymize_fake_name", "Подменять имя вместо закраски", False, icon="msg_replace",
                   on_change=self.reloader("anonymize_fake_name", False)),
        ]
        if prefs.flag("anonymize_fake_name"): items.append(Input("anonymize_fake_text", "Подставляемое имя", "Аноним", icon="msg_edit"))
        items += [
            Divider(),
            Header("Замена отправителя"),
            Switch("fake_sender_enabled", "Заменять отправителя", False,
                   subtext="Подставлять другого человека, канал или группу",
                   icon="msg_openprofile", on_change=self.reloader("fake_sender_enabled", False)),
        ]
        if prefs.flag("fake_sender_enabled"):
            items += [
                Text("Выбрать отправителя", subtext=self.global_sender_summary(),
                     icon=self.global_sender_icon(), on_click=lambda *_: self.open_global_sender_picker()),
                Selector("fake_sender_scope", "Для каких сообщений", 0, list(SENDER_SCOPES), icon="msg_groups"),
            ]
            if self.global_sender_spec() is not None:
                items.append(Text("Сбросить отправителя", icon="msg_delete", red=True, on_click=self.clear_global_sender))
        return items
    def reloader(self, key, default): return lambda *_: self.set_setting(key, self.get_setting(key, default), reload_settings=True)
    def custom_row(self, factory, scope="main"):
        self.held.setdefault(scope, []).append(factory); return Custom(factory=factory.instance.java)
    def refresh_previews(self):
        for view in self.previews: safe(view.postInvalidate)
    def slider(self, key, title, default, low, high, suffix, snap=None, scope="main"):
        prefs = self.prefs
        def current(): return prefs.num(key, default, low, high)
        def caption(value): return f"{value}{suffix}" if suffix in ("%", "°") else f"{value} {suffix}"
        def flush():
            value = prefs.live.pop(key, None)
            if value is not None: self.set_setting(key, str(value))
        def create_view(context, list_view, account, class_guid, provider):
            root, body, line = setting_row(context, provider, pad_v=(10, 10)); row = linear(context)
            row.addView(label(context, title, 16, tcolor(Theme.key_windowBackgroundWhiteBlackText, provider)),
                        LinearLayout.LayoutParams(0, -2, 1.0))
            accent = tcolor(Theme.key_windowBackgroundWhiteBlueText, provider)
            value_view = label(context, caption(current()), 13, accent, bold=True)
            value_view.setBackground(rounded(alpha(accent, 0.12), 8)); value_view.setPadding(dp(8), dp(3), dp(8), dp(3))
            value_view.setMinWidth(dp(46)); value_view.setGravity(Gravity.CENTER)
            safe(lambda: value_view.setFontFeatureSettings("tnum"))
            row.addView(value_view, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 8, 0, 0, 0))
            body.addView(row, LayoutHelper.createLinear(-1, -2)); seek = SeekBarView(context, provider); seek.setReportChanges(True)
            body.addView(seek, LayoutHelper.createLinear(-1, 38, 0, 2, 0, 0)); last = [current()]
            def on_drag(stop, progress):
                raw = max(low, min(high, int(round(low + (high - low) * progress))))
                value = snap if snap is not None and abs(raw - snap) <= 2 else raw
                if snap is not None and value == snap and last[0] != snap: haptic(seek)
                last[0] = value; value_view.setText(caption(value)); prefs.live[key] = value
                if stop:
                    if snap is not None and value == snap and raw != snap: seek.setProgress(float(snap - low) / (high - low))
                    flush()
                self.refresh_previews()
            delegate = Slider(on_drag, flush, lambda: f"{title}: {caption(current())}", high - low)
            self.held.setdefault(scope, []).append(delegate); seek.setDelegate(delegate); return root
        def bind_view(view, item, divider, adapter, list_view):
            value = current(); body, line = view.getChildAt(0), view.getChildAt(1)
            value_view, seek = body.getChildAt(0).getChildAt(1), body.getChildAt(1)
            if scope == "watermark": self.sliders[key] = (value_view, seek, caption, low, high)
            safe(lambda: value_view.setText(caption(value))); safe(lambda: seek.setProgress(float(value - low) / (high - low)))
            safe(lambda: line.setVisibility(View.VISIBLE if divider else View.GONE))
        return self.custom_row(SimpleSettingFactory(create_view, bind_view, is_clickable=False, is_shadow=False), scope)
    def palette_factory(self, key, default, title, swatches):
        prefs, provider_ref, swatch_hex = self.prefs, [None], {to_hex(color) for color in swatches}
        check_res = icon_res("ic_ab_done", "list_check", "account_check")
        def paint_circle(view, color, selected, custom_btn=False):
            ink = tcolor(Theme.key_windowBackgroundWhiteBlackText, provider_ref[0])
            fill = color if (not custom_btn or selected) else alpha(ink, 0.08); circle = GradientDrawable()
            circle.setShape(GradientDrawable.OVAL); circle.setColor(fill)
            stroke_color = (tcolor(Theme.key_windowBackgroundWhiteBlueText, provider_ref[0]) if selected else alpha(ink, 0.16))
            circle.setStroke(dp(2 if selected else 1), stroke_color); view.setBackground(circle); icon = view.getChildAt(0)
            contrast = Color.WHITE if AndroidUtilities.isDarkColor(color) else Color.BLACK
            if custom_btn:
                tint = contrast if selected else tcolor(Theme.key_windowBackgroundWhiteGrayText2, provider_ref[0])
                icon.setColorFilter(tint)
            else: icon.setVisibility(View.VISIBLE if selected else View.GONE); icon.setColorFilter(contrast)
        def refresh(root):
            body = root.getChildAt(0); hex_view = body.getChildAt(0).getChildAt(1); row = body.getChildAt(1).getChildAt(0)
            current = prefs.hex(key, default); hex_view.setText(current)
            for index, color in enumerate(swatches): paint_circle(row.getChildAt(index), color, to_hex(color) == current)
            custom = current not in swatch_hex
            paint_circle(row.getChildAt(len(swatches)), prefs.color(key, current), custom, custom_btn=True); self.refresh_previews()
        def create_view(context, list_view, account, class_guid, provider):
            provider_ref[0] = provider; root, body, line = setting_row(context, provider, pad_v=(10, 12)); header = linear(context)
            header.addView(label(context, title, 16, tcolor(Theme.key_windowBackgroundWhiteBlackText, provider)),
                           LinearLayout.LayoutParams(0, -2, 1.0))
            gray = tcolor(Theme.key_windowBackgroundWhiteGrayText2, provider)
            hex_view = label(context, prefs.hex(key, default), 12, gray, bold=True)
            hex_view.setBackground(rounded(alpha(gray, 0.12), 7)); hex_view.setPadding(dp(7), dp(3), dp(7), dp(3))
            safe(lambda: hex_view.setFontFeatureSettings("tnum"))
            header.addView(hex_view, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 8, 0, 0, 0))
            body.addView(header, LayoutHelper.createLinear(-1, -2))
            scroller = HorizontalScrollView(context); scroller.setHorizontalScrollBarEnabled(False)
            scroller.setOverScrollMode(View.OVER_SCROLL_NEVER); row = linear(context)
            def add_circle(res, size, on_click):
                circle = FrameLayout(context); circle.setClickable(True); circle.setFocusable(True)
                circle.setOnClickListener(OnClickListener(lambda v: (haptic(v), on_click(v))))
                safe(lambda: ScaleStateListAnimator.apply(circle, 0.08, 1.5)); icon = ImageView(context)
                icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE)
                if res: icon.setImageResource(res)
                circle.addView(icon, LayoutHelper.createFrame(size, size, Gravity.CENTER))
                params = LinearLayout.LayoutParams(dp(34), dp(34))
                if row.getChildCount(): params.leftMargin = dp(10)
                row.addView(circle, params); return circle
            def select(color): self.set_setting(key, to_hex(color)); refresh(root)
            for color in swatches: add_circle(check_res, 16, lambda v, color=color: select(color))
            add_circle(R.drawable.msg_palette, 18, lambda v: self.pick_color(key, default, lambda: refresh(root)))
            scroller.addView(row, LayoutHelper.createFrame(-2, -2))
            body.addView(scroller, LayoutHelper.createLinear(-1, -2, 0, 10, 0, 0)); return root
        def bind_view(view, item, divider, adapter, list_view):
            safe(lambda: view.getChildAt(1).setVisibility(View.VISIBLE if divider else View.GONE)); safe(lambda: refresh(view))
        return SimpleSettingFactory(create_view, bind_view, is_clickable=False, is_shadow=False)
    def image_row_factory(self, title, get_bmp, on_click):
        def create_view(context, list_view, account, class_guid, provider):
            root, body, line = setting_row(context, provider, pad_v=(10, 10)); body.setClickable(True); body.setFocusable(True)
            body.setBackground(Theme.getSelectorDrawable(False, provider)); body.setOnClickListener(OnClickListener(on_click))
            row = linear(context, gravity=Gravity.CENTER_VERTICAL); ink = tcolor(Theme.key_windowBackgroundWhiteBlackText, provider)
            box_view = FrameLayout(context); box_view.setBackground(rounded(alpha(ink, 0.06), 10, alpha(ink, 0.12)))
            box_view.setClipToOutline(True); thumb = ImageView(context); thumb.setScaleType(ImageView.ScaleType.CENTER_INSIDE)
            thumb.setPadding(dp(4), dp(4), dp(4), dp(4)); box_view.addView(thumb, LayoutHelper.createFrame(-1, -1))
            placeholder = ImageView(context); placeholder.setScaleType(ImageView.ScaleType.CENTER_INSIDE)
            placeholder.setImageResource(R.drawable.msg_addphoto)
            placeholder.setColorFilter(tcolor(Theme.key_windowBackgroundWhiteGrayIcon, provider))
            box_view.addView(placeholder, LayoutHelper.createFrame(22, 22, Gravity.CENTER))
            row.addView(box_view, LayoutHelper.createLinear(40, 40, Gravity.CENTER_VERTICAL, 0, 0, 14, 0))
            col = linear(context, vertical=True, gravity=Gravity.CENTER_VERTICAL)
            col.addView(label(context, title, 16, ink), LayoutHelper.createLinear(-1, -2))
            sub = label(context, "", 13, tcolor(Theme.key_windowBackgroundWhiteGrayText2, provider))
            col.addView(sub, LayoutHelper.createLinear(-1, -2, 0, 2, 0, 0)); row.addView(col, LinearLayout.LayoutParams(0, -2, 1.0))
            body.addView(row, LayoutHelper.createLinear(-1, -2)); return root
        def bind_view(view, item, divider, adapter, list_view):
            body, line = view.getChildAt(0), view.getChildAt(1); row = body.getChildAt(0)
            box_view, col = row.getChildAt(0), row.getChildAt(1)
            thumb, placeholder, sub = box_view.getChildAt(0), box_view.getChildAt(1), col.getChildAt(1)
            safe(lambda: line.setVisibility(View.VISIBLE if divider else View.GONE)); bmp = get_bmp()
            if bmp is not None and not safe(bmp.isRecycled, True):
                thumb.setImageBitmap(bmp); thumb.setVisibility(View.VISIBLE); placeholder.setVisibility(View.GONE)
                sub.setText(f"{bmp.getWidth()}×{bmp.getHeight()} · Нажмите, чтобы заменить")
            else:
                thumb.setImageBitmap(None); thumb.setVisibility(View.GONE); placeholder.setVisibility(View.VISIBLE)
                sub.setText("Нажмите, чтобы выбрать изображение")
        return SimpleSettingFactory(create_view, bind_view, is_clickable=False, is_shadow=False)
    def logo_factory(self): return self.image_row_factory("Логотип", self.logo_image, self.pick_logo)
    def mask_image_factory(self):
        title = "Медиа по умолчанию" if self.prefs.choice("mask_image_mode") == 1 else "Фото / GIF / Видео для замазки"
        return self.image_row_factory(title, self.mask_image, lambda *_: self.pick_mask_image())
    def _preview_setting_factory(self, hold_key, height_dp, draw_fn, touch_fn=None, hint_text=None):
        def create_view(context, list_view, account, class_guid, provider):
            root, body, _line = setting_row(context, provider, pad_v=(12, 10), pad_h=16)
            if UniversalView is None or UniversalViewDelegate is None: return root
            holder = [None]
            delegate = Drawer(
                lambda canvas: attempt(f"{hold_key} preview", lambda: draw_fn(canvas, provider)),
                (lambda event: touch_fn(holder[0], event) if holder[0] is not None else False) if touch_fn else (lambda _e: False),
            )
            preview = UniversalView(context, delegate); holder[0] = preview; preview.setWillNotDraw(False)
            if touch_fn: preview.setClickable(True)
            preview.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO)
            self.held.setdefault(hold_key, []).append(delegate); self.previews.append(preview)
            body.addView(preview, LayoutHelper.createLinear(-1, height_dp))
            if hint_text:
                hint = label(context, hint_text, 12, tcolor(Theme.key_windowBackgroundWhiteGrayText2, provider))
                hint.setGravity(Gravity.CENTER); body.addView(hint, LayoutHelper.createLinear(-1, -2, 0, 8, 0, 0))
            return root
        def bind_view(view, item, divider, adapter, list_view):
            body = view.getChildAt(0); preview = body.getChildAt(0) if body.getChildCount() else None
            if preview is not None:
                if preview not in self.previews: self.previews.append(preview)
                preview.invalidate()
        return SimpleSettingFactory(create_view, bind_view, is_clickable=False, is_shadow=False)
    def preview_factory(self):
        return self._preview_setting_factory(
            "watermark", 192, self.stage.draw, self.stage.touch,
            "Перетаскивайте текст и логотип · тяните за угол для размера",
        )
    def draw_anon_preview(self, canvas, provider):
        def body(bc, buf, width, height, _color):
            style = self.prefs.choice("anonymize_style"); cfg = self.prefs.mask_cfg()
            mask_img = self.load_mask_image(cfg.image_path) if style == 5 else None
            medium = AndroidUtilities.getTypeface("fonts/rmedium.ttf"); bubble_col = tcolor(Theme.key_chat_inBubble, provider)
            text_col = tcolor(Theme.key_chat_messageTextIn, provider)
            accent_text = tcolor(Theme.key_windowBackgroundWhiteBlueText, provider)
            ink = Paint(Paint.ANTI_ALIAS_FLAG); ink.setTextSize(float(dp(14))); ink.setColor(jint(text_col))
            name_paint = Paint(Paint.ANTI_ALIAS_FLAG); name_paint.setTextSize(float(dp(12.5))); name_paint.setTypeface(medium)
            name_paint.setColor(jint(accent_text)); time_paint = Paint(Paint.ANTI_ALIAS_FLAG); time_paint.setTextSize(float(dp(10.5)))
            time_paint.setColor(jint(alpha(tcolor(Theme.key_chat_inTimeText, provider), 0.85)))
            name_text, sample_a, sample_b, sample_c = "Алексей", "Пример ", "скрытого", " текста"
            full_text = sample_a + sample_b + sample_c; in_h = dp(56); in_top = max(dp(10), (height - in_h) // 2)
            in_bottom = in_top + in_h; av_size, av_left = dp(36), dp(12); av_top = in_bottom - av_size
            in_left = av_left + av_size + dp(8)
            in_w = min(width - in_left - dp(12), max(dp(190), int(ink.measureText(full_text) + dp(56))))
            if style != 4:
                _draw_preview_avatar(bc, av_left, av_top, av_size, accent_text, medium, 15)
                av_box = box(av_left, av_top, av_left + av_size, av_top + av_size)
                if av_box:
                    draw_mask(bc, buf, av_box, style, text_col, circle=True,
                              bg=bubble_col if style in (2, 3, 5) else None, cfg=cfg, img=mask_img)
            paint = Paint(Paint.ANTI_ALIAS_FLAG); paint.setColor(jint(bubble_col))
            _draw_preview_bubble(bc, in_left, in_top, in_left + in_w, in_bottom, paint, outgoing=False)
            name_x, name_y = float(in_left + dp(12)), float(in_top + dp(19)); nm = name_paint.getFontMetrics()
            bc.drawText(name_text, name_x, name_y, name_paint); n_px, n_py = (0, 0) if style == 5 else (dp(2), dp(1))
            orig_n_box = box(name_x - n_px, name_y + nm.ascent - n_py,
                             name_x + name_paint.measureText(name_text) + n_px, name_y + nm.descent + n_py)
            n_box = (tight_image_box(orig_n_box, cfg.image_thickness, cfg.image_width) or orig_n_box) if (style == 5 and orig_n_box) else orig_n_box
            if n_box:
                draw_mask(bc, buf, n_box, style, text_col, bg=bubble_col, cfg=cfg, img=mask_img,
                          erase_bounds=pad_box(orig_n_box, 1, dp(1)) if style == 5 else None, allow_sample=False)
            tx, ty = float(in_left + dp(12)), float(in_top + dp(41)); tm = ink.getFontMetrics(); bc.drawText(full_text, tx, ty, ink)
            w_left = tx + ink.measureText(sample_a); w_right = w_left + ink.measureText(sample_b)
            w_px, w_py = (0, 0) if style == 5 else (dp(2), dp(1))
            orig_w_box = box(w_left - w_px, ty + tm.ascent - w_py, w_right + w_px, ty + tm.descent + w_py)
            w_box = (tight_image_box(orig_w_box, cfg.image_thickness, cfg.image_width) or orig_w_box) if (style == 5 and orig_w_box) else orig_w_box
            if w_box:
                draw_mask(bc, buf, w_box, style, text_col, bg=bubble_col, cfg=cfg, img=mask_img,
                          erase_bounds=pad_box(orig_w_box, 1, dp(1)) if style == 5 else None, allow_sample=False)
                if style == 5 and mask_img is None:
                    draw_icon(bc, ApplicationLoader.applicationContext, icon_res("msg_photos", "msg_gallery"),
                              (w_box[0] + w_box[2]) / 2.0, (w_box[1] + w_box[3]) / 2.0, float(dp(13)), alpha(text_col, 0.55))
            bc.drawText("12:34", float(in_left + in_w - dp(36)), float(in_bottom - dp(8)), time_paint)
        _draw_preview_shell(canvas, provider, body)
    def anon_preview_factory(self): return self._preview_setting_factory("anon", 96, self.draw_anon_preview)
    def pick_color(self, key, default, on_pick):
        try:
            fragment = get_last_fragment(); activity = fragment.getParentActivity() if fragment is not None else None
            if activity is None: return BulletinHelper.show_error("Не удалось открыть палитру")
            def accept(color): self.set_setting(key, to_hex(color)); on_pick()
            pipette, sink = NoPipette(), ColorSink(accept); self.refs[key] = (pipette, sink)
            sheet = ColorPickerBottomSheet(activity, fragment.getResourceProvider()); sheet.setPipetteDelegate(pipette)
            sheet.setColor(self.prefs.color(key, default)); sheet.setColorListener(sink); run_on_ui_thread(sheet.show)
        except Exception as e: warn("color picker", e); BulletinHelper.show_error("Не удалось открыть палитру")
    def logo_path(self):
        path = str(self.get_setting("watermark_logo_path", "") or "").strip(); return path if path and os.path.exists(path) else ""
    def logo_image(self):
        path = self.logo_path()
        if not path: return None
        stamp = (path, safe(lambda: os.path.getmtime(path), 0)); cached = self.logo_cache
        if cached is None or cached[0] != stamp: self.logo_cache = cached = (stamp, safe(lambda: BitmapFactory.decodeFile(path)))
        return cached[1]
    def mask_image_path(self):
        path = str(self.get_setting("mask_image_path", "") or "").strip(); return path if path and os.path.exists(path) else ""
    def mask_image_stamp(self, path=None):
        path = self.mask_image_path() if path is None else path
        if not path: return 0
        return (safe(lambda: os.path.getmtime(path), 0), safe(lambda: os.path.getsize(path), 0))
    def load_mask_info(self, path=None):
        target = self.mask_image_path() if path is None else str(path or "").strip()
        if not target or not os.path.exists(target): return None
        stamp = (target, safe(lambda: os.path.getmtime(target), 0), safe(lambda: os.path.getsize(target), 0))
        with self.mask_lock:
            cached = self.mask_cache.get(target)
            if cached is not None and cached[0] == stamp:
                info = cached[1]
                if info is not None and info.preview_bmp is not None and not safe(info.preview_bmp.isRecycled, True): return info
        info = probe_media(target)
        if info is None or info.preview_bmp is None: return None
        with self.mask_lock:
            if target not in self.mask_cache and len(self.mask_cache) >= 24: self.mask_cache.pop(next(iter(self.mask_cache)), None)
            self.mask_cache[target] = (stamp, info)
        return info
    def is_animated_mask(self, path=None): info = self.load_mask_info(path); return info is not None and info.kind in ("gif", "video")
    def load_mask_image(self, path=None): info = self.load_mask_info(path); return info.preview_bmp if info is not None else None
    def mask_image(self): return self.load_mask_image()
    def _deliver_picked_media(self, req_code, source, pending=None):
        if source is None: return
        if req_code == CUSTOM_MEDIA_REQUEST:
            cb = self.refs.pop("custom_media_cb", None)
            if cb is not None: cb(source if isinstance(source, (list, tuple)) else [source])
            return
        if req_code in (CUSTOM_ROUND_REQUEST, CUSTOM_STICKER_REQUEST, CUSTOM_FILE_REQUEST):
            cb = self.refs.pop(f"custom_pick_{req_code}", None)
            if cb is not None: cb(source if isinstance(source, (list, tuple)) else [source])
            return
        if req_code == CUSTOM_AVATAR_REQUEST:
            cb = self.refs.pop("custom_avatar_cb", None)
            if cb is not None:
                dst = self.tmp_path(f"ca_{int(time.time() * 1000)}.png")
                background(lambda s=source, d=dst: (self._stage_media_source(s, d, LOGO_LIMIT), cb(d)), "Не удалось загрузить аватар")
            return
        if req_code == CUSTOM_DIALOG_AVATAR_REQUEST:
            cb = self.refs.pop("custom_dialog_avatar_cb", None)
            if cb is not None:
                dst = self.tmp_path(f"cda_{int(time.time() * 1000)}.png")
                background(lambda s=source, d=dst: (self._stage_media_source(s, d, LOGO_LIMIT), cb(d)), "Не удалось загрузить аватар")
            return
        if req_code == LOGO_REQUEST: background(lambda s=source: self.import_logo(s), "Не удалось добавить логотип")
        elif pending is not None:
            kind, cb = pending
            if kind == "default": background(lambda s=source: self.import_mask_default(s, cb), "Не удалось добавить медиа")
            elif kind == "collection":
                _, cid, col_cb = pending
                background(lambda s=source: self.import_collection_media(cid, s, col_cb), "Не удалось добавить в коллекцию")
            else:
                self.mask_seq += 1; prefix = f"mask_item_{int(time.time() * 1000)}_{self.mask_seq}"
                background(lambda s=source: self.import_mask_custom(s, prefix, cb), "Не удалось добавить медиа")
    def open_custom_file_picker(self, req_code, mime_types=("*/*",), on_picked=None):
        if on_picked is not None: self.refs[f"custom_pick_{req_code}"] = on_picked
        try:
            fragment = get_last_fragment()
            if fragment is None: BulletinHelper.show_error("Не удалось открыть выбор файла"); return False
            intent = Intent(Intent.ACTION_OPEN_DOCUMENT); intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("*/*")
            if mime_types and not (len(mime_types) == 1 and mime_types[0] == "*/*"):
                intent.putExtra(Intent.EXTRA_MIME_TYPES, jarray(find_class("java.lang.String"))(list(mime_types)))
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            if self.activity_hook is None:
                self.activity_hook = self.hook_private(
                    LaunchActivity, "onActivityResult", (Integer.TYPE, Integer.TYPE, Intent),
                    Hook(after=self.on_activity_result))
            run_on_ui_thread(lambda: fragment.startActivityForResult(intent, req_code)); return True
        except Exception as e:
            warn("custom file picker", e); BulletinHelper.show_error("Не удалось открыть выбор файла"); return False
    def _open_system_image_picker(self, req_code, allow_video=False, max_select=1):
        try:
            fragment = get_last_fragment()
            if fragment is None: BulletinHelper.show_error("Не удалось открыть выбор файла"); return False
            intent = Intent(Intent.ACTION_OPEN_DOCUMENT); intent.addCategory(Intent.CATEGORY_OPENABLE)
            if allow_video:
                intent.setType("*/*"); mime_types = jarray(find_class("java.lang.String"))(["image/*", "video/*"])
                intent.putExtra(Intent.EXTRA_MIME_TYPES, mime_types)
            else: intent.setType("image/*")
            if max_select > 1: intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, True)
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            if self.activity_hook is None:
                self.activity_hook = self.hook_private(
                    LaunchActivity, "onActivityResult", (Integer.TYPE, Integer.TYPE, Intent),
                    Hook(after=self.on_activity_result))
            run_on_ui_thread(lambda: fragment.startActivityForResult(intent, req_code)); return True
        except Exception as e: warn("system picker", e); BulletinHelper.show_error("Не удалось открыть выбор файла"); return False
    def _open_tg_album_picker(self, req_code, allow_video=False, max_select=1):
        try:
            fragment = get_last_fragment(); cls, pdel = PhotoAlbumPickerClass, PhotoAlbumPickerDelegate
            if fragment is None or cls is None or pdel is None: return False
            pending = self.refs.get("mask_pick") if req_code == MASK_IMAGE_REQUEST else None
            sel_type = int(getattr(cls, "SELECT_TYPE_ALL", 0))
            chat_arg = fragment if isinstance(ChatActivity, type) and isinstance(fragment, ChatActivity) else None
            picker = cls(jint(sel_type), bool(allow_video), False, chat_arg)
            safe(lambda: picker.setMaxSelectedPhotos(jint(max(1, int(max_select))), False))
            def on_photos(photos):
                if req_code == MASK_IMAGE_REQUEST: self.refs.pop("mask_pick", None)
                picked_val = self._extract_photo_paths(photos, max_select)
                if picked_val: self._deliver_picked_media(req_code, picked_val, pending)
            def on_external(): self._open_system_image_picker(req_code, allow_video=allow_video, max_select=max_select)
            delegate = make_album_picker_delegate(on_photos, on_external); self.refs[f"album_{req_code}"] = (picker, delegate)
            picker.setDelegate(delegate); run_on_ui_thread(lambda: fragment.presentFragment(picker)); return True
        except Exception as e: warn("tg album picker", traceback.format_exc() if e else ""); return False
    def open_image_picker(self, req_code, allow_video=False, max_select=1, on_multi_picked=None):
        if on_multi_picked is not None:
            if req_code == CUSTOM_MEDIA_REQUEST: self.refs["custom_media_cb"] = on_multi_picked
            elif req_code in (CUSTOM_ROUND_REQUEST, CUSTOM_STICKER_REQUEST, CUSTOM_FILE_REQUEST):
                self.refs[f"custom_pick_{req_code}"] = on_multi_picked
        try:
            fragment = get_last_fragment(); ctx = safe(fragment.getParentActivity) if fragment is not None else None
            if fragment is None or ctx is None: BulletinHelper.show_error("Не удалось открыть галерею Telegram"); return False
            cls = ChatAttachAlertClass; vdel = ChatAttachAlertViewDelegate
            if cls is None or vdel is None:
                if self._open_tg_album_picker(req_code, allow_video=allow_video, max_select=max_select): return True
                BulletinHelper.show_error("Галерея Telegram недоступна"); return False
            provider = safe(fragment.getResourceProvider)
            def make_alert():
                attempts = []
                if provider is not None:
                    attempts.extend((
                        lambda: cls(ctx, fragment, False, False, True, provider),
                        lambda: cls(ctx, fragment, False, True, True, provider),
                    ))
                attempts.extend((
                    lambda: cls(ctx, fragment, False, False),
                    lambda: cls(ctx, fragment, False, True),
                    lambda: cls(ctx, fragment, False, False, True, None),
                ))
                last_err = None
                for fn in attempts:
                    try: return fn()
                    except Exception as err: last_err = err
                raise last_err
            def launch():
                try:
                    safe(lambda: MediaController.loadGalleryPhotosAlbums(0)); alert = make_alert()
                    if hasattr(cls, "LAYOUT_TYPE_PHOTO") and hasattr(alert, "enablePollAttachMode"):
                        allowed = (1 << int(cls.LAYOUT_TYPE_PHOTO)) | (1 << int(cls.LAYOUT_TYPE_DOCUMENTS))
                        safe(lambda: alert.enablePollAttachMode(jint(allowed)))
                    else: safe(alert.enableDefaultMode)
                    safe(lambda: alert.setMaxSelectedPhotos(jint(max(1, int(max_select))), bool(max_select > 1)))
                    safe(lambda: alert.setAllowEnterCaption(False)); picked = [False]
                    pending = self.refs.get("mask_pick") if req_code == MASK_IMAGE_REQUEST else None
                    def accept_path(src):
                        if not src or picked[0]: return
                        picked[0] = True
                        if req_code == MASK_IMAGE_REQUEST: self.refs.pop("mask_pick", None)
                        safe(lambda: alert.dismiss(True))
                        if isinstance(src, (list, tuple)): self._deliver_picked_media(req_code, [str(x) for x in src if x], pending)
                        else: self._deliver_picked_media(req_code, str(src), pending)
                    def on_attach_btn(button):
                        if button == 0: return
                        pl = safe(alert.getPhotoLayout)
                        if pl is None: return
                        photos = safe(pl.getSelectedPhotos); order = safe(pl.getSelectedPhotosOrder); selected_objs = []
                        if photos is not None and order is not None and order.size() > 0:
                            for i in range(order.size()):
                                o = safe(lambda idx=i: photos.get(order.get(idx)))
                                if o is not None: selected_objs.append(o)
                        if not selected_objs and photos is not None and safe(photos.size, 0) > 0:
                            vals = safe(lambda: photos.values().toArray())
                            if vals: selected_objs.extend(vals)
                        if not selected_objs and button == 8:
                            cam = safe(lambda: get_private_field(pl, "cameraPhotos"))
                            if cam is not None and safe(cam.size, 0) > 0:
                                o = safe(lambda: cam.get(0))
                                if o is not None: selected_objs.append(o)
                        paths = []
                        for o in selected_objs[:max(1, int(max_select))]:
                            p = (getattr(o, "imagePath", None) or getattr(o, "path", None)
                                 or getattr(o, "localUrl", None) or getattr(o, "thumbPath", None))
                            if p: paths.append(str(p))
                        if paths: accept_path(paths if max_select > 1 else paths[0])
                    def on_files(files):
                        if files is not None and files.size() > 0:
                            if max_select > 1: accept_path([files.get(i) for i in range(min(int(max_select), files.size()))])
                            else: accept_path(files.get(0))
                    def on_photos(photos):
                        picked_val = self._extract_photo_paths(photos, max_select)
                        if picked_val: accept_path(picked_val)
                    def on_external():
                        picked[0] = True; safe(lambda: alert.dismiss(True))
                        self._open_system_image_picker(req_code, allow_video=allow_video, max_select=max_select)
                    def on_hide():
                        self.refs.pop(f"attach_{req_code}", None)
                        if not picked[0] and req_code == MASK_IMAGE_REQUEST: self.refs.pop("mask_pick", None)
                    a_del = make_attach_delegate(on_attach_btn); d_del = make_attach_doc_delegate(on_files, on_photos, on_external)
                    h_del = Dismiss(on_hide); self.refs[f"attach_{req_code}"] = (alert, a_del, d_del, h_del)
                    if a_del is not None: alert.setDelegate(a_del)
                    if d_del is not None: safe(lambda: alert.setDocumentsDelegate(d_del))
                    pl = safe(alert.getPhotoLayout)
                    if pl is not None: safe(pl.loadGalleryPhotos)
                    alert.init(); safe(lambda: set_private_field(alert, "photosEnabled", True))
                    safe(lambda: set_private_field(alert, "videosEnabled", bool(allow_video)))
                    safe(lambda: set_private_field(alert, "documentsEnabled", True))
                    if pl is not None:
                        safe(lambda: pl.setIncludeVideosInGallery(bool(allow_video)))
                        safe(lambda: pl.onInit(bool(allow_video), True, True))
                        safe(lambda: pl.setMaxSelectedPhotos(jint(max(1, int(max_select))), bool(max_select > 1)))
                        safe(pl.loadGalleryPhotos)
                    safe(lambda: alert.setMaxSelectedPhotos(jint(max(1, int(max_select))), bool(max_select > 1)))
                    safe(lambda: getattr(get_private_field(alert, "buttonsAdapter"), "notifyDataSetChanged", lambda: None)())
                    safe(lambda: alert.getSelectedTextView().setText("Выберите медиа" if allow_video else "Выберите картинку"))
                    if safe(lambda: alert.setOnHideListener(h_del), MISSING) is MISSING: safe(lambda: alert.setOnDismissListener(h_del))
                    alert.show()
                except Exception as e:
                    warn("telegram picker", traceback.format_exc()); self.refs.pop(f"attach_{req_code}", None)
                    if not self._open_tg_album_picker(req_code, allow_video=allow_video, max_select=max_select):
                        BulletinHelper.show_error(f"Не удалось открыть галерею Telegram: {e}")
            run_on_ui_thread(launch); return True
        except Exception as e:
            warn("image picker", traceback.format_exc())
            if not self._open_tg_album_picker(req_code, allow_video=allow_video, max_select=max_select):
                BulletinHelper.show_error(f"Не удалось открыть галерею Telegram: {e}")
            return False
    @staticmethod
    def _extract_photo_paths(photos, max_select):
        if photos is None or photos.size() <= 0: return None
        paths = []
        for i in range(min(max(1, int(max_select)), photos.size())):
            info = photos.get(i); p = getattr(info, "imagePath", None) or getattr(info, "path", None)
            if p: paths.append(str(p))
        if not paths: return None
        return paths if max_select > 1 else paths[0]
    def pick_logo(self, *_): self.open_image_picker(LOGO_REQUEST)
    def pick_mask_image(self, on_picked=None):
        self.refs["mask_pick"] = ("default", on_picked)
        if not self.open_image_picker(MASK_IMAGE_REQUEST, allow_video=True): self.refs.pop("mask_pick", None)
    def pick_custom_mask_image(self, on_picked=None):
        self.refs["mask_pick"] = ("custom", on_picked)
        if not self.open_image_picker(MASK_IMAGE_REQUEST, allow_video=True): self.refs.pop("mask_pick", None)
    def on_activity_result(self, param):
        try:
            request, result, data = param.args; req, res = int(request), int(result)
            if req not in (LOGO_REQUEST, MASK_IMAGE_REQUEST, CUSTOM_MEDIA_REQUEST, CUSTOM_AVATAR_REQUEST,
                           CUSTOM_DIALOG_AVATAR_REQUEST, CUSTOM_STICKER_REQUEST, CUSTOM_FILE_REQUEST, CUSTOM_ROUND_REQUEST): return
            pending = self.refs.pop("mask_pick", None) if req == MASK_IMAGE_REQUEST else None
            if res != Activity.RESULT_OK or data is None: return
            clip = safe(data.getClipData)
            if req == CUSTOM_MEDIA_REQUEST and clip is not None and clip.getItemCount() > 0:
                uris = [clip.getItemAt(i).getUri() for i in range(min(MAX_CUSTOM_MEDIA, clip.getItemCount()))]
                uris = [u for u in uris if u is not None]
                if uris: self._deliver_picked_media(req, uris, pending); return
            uri = data.getData()
            if uri is None: return
            self._deliver_picked_media(req, uri, pending)
        except Exception as e: warn("activity result", e)
    def _stage_media_source(self, source, dst_path, limit):
        if isinstance(source, str):
            if source.startswith(("content://", "file://")): source = Uri.parse(source)
            else:
                if not os.path.isfile(source): raise Exception("файл не найден")
                return _copy_file(source, dst_path, limit), ""
        resolver = ApplicationLoader.applicationContext.getContentResolver()
        mime_hint = str(safe(lambda: resolver.getType(source), "") or ""); stream = resolver.openInputStream(source)
        if stream is None: raise Exception("нет доступа к файлу")
        total, buf, out = 0, jarray(jbyte)(65536), FileOutputStream(dst_path)
        try:
            while (count := stream.read(buf)) > 0:
                total += count
                if total > limit: raise Exception("файл больше допустимого размера")
                out.write(buf, 0, count)
        except Exception: safe(out.close); _rm(dst_path); raise
        finally: safe(stream.close)
        safe(out.close)
        if total == 0: _rm(dst_path); raise Exception("пустой файл")
        return total, mime_hint
    def _finalize_scaled_image(self, src_path, dst_path, max_side, err_bounds="не изображение"):
        opts = BitmapFactory.Options(); opts.inJustDecodeBounds = True; BitmapFactory.decodeFile(src_path, opts)
        w, h = int(opts.outWidth), int(opts.outHeight)
        if w <= 0 or h <= 0: _rm(src_path); raise Exception(err_bounds)
        dec = BitmapFactory.Options()
        if max_side and max(w, h) > max_side:
            sample = 1
            while max(w // sample, h // sample) >= max_side * 2: sample *= 2
            dec.inSampleSize = sample
        probe = BitmapFactory.decodeFile(src_path, dec)
        if probe is None: _rm(src_path); raise Exception("не изображение")
        try:
            pw, ph = probe.getWidth(), probe.getHeight()
            if max_side and max(pw, ph) > max_side:
                scaled = rescale(probe, max_side / float(max(pw, ph)))
                try:
                    fout = FileOutputStream(dst_path)
                    try: scaled.compress(Bitmap.CompressFormat.PNG, 100, fout)
                    finally: fout.close()
                finally:
                    if scaled is not probe: safe(scaled.recycle)
                if os.path.abspath(src_path) != os.path.abspath(dst_path): _rm(src_path)
            elif os.path.abspath(src_path) != os.path.abspath(dst_path):
                if os.path.exists(dst_path): _rm(dst_path)
                os.replace(src_path, dst_path)
        finally: safe(probe.recycle)
    def import_mask_file(self, uri, prefix, max_side=MASK_IMAGE_LIMIT):
        stage_path = self.tmp_path(f"{prefix}.tmp")
        try: total, mime_hint = self._stage_media_source(uri, stage_path, VIDEO_LIMIT)
        except Exception as e: _rm(stage_path); raise Exception("файл больше 64 МБ") if "размера" in str(e) else e
        kind, ext = detect_media_kind(stage_path, mime_hint)
        if kind == "image":
            if total > LOGO_LIMIT: _rm(stage_path); raise Exception("изображение больше 8 МБ")
            final_path = self.tmp_path(f"{prefix}.png")
            self._finalize_scaled_image(stage_path, final_path, max_side, err_bounds="неподдерживаемый файл")
            with self.mask_lock: self.mask_cache.pop(final_path, None)
            return final_path, "image"
        final_path = self.tmp_path(f"{prefix}.{ext}")
        if os.path.exists(final_path) and os.path.abspath(final_path) != os.path.abspath(stage_path): _rm(final_path)
        os.replace(stage_path, final_path); info = probe_media(final_path, mime_hint)
        if info is None or info.preview_bmp is None: _rm(final_path); raise Exception("не удалось прочитать видео или GIF")
        with self.mask_lock:
            stamp = (final_path, safe(lambda: os.path.getmtime(final_path), 0), safe(lambda: os.path.getsize(final_path), 0))
            self.mask_cache[final_path] = (stamp, info)
        return final_path, info.kind
    def import_image(self, uri, filename, max_side=0):
        path = self.tmp_path(filename)
        try: self._stage_media_source(uri, path, LOGO_LIMIT)
        except Exception as e: _rm(path); raise Exception("файл больше 8 МБ") if "размера" in str(e) else e
        self._finalize_scaled_image(path, path, max_side); return path
    def import_logo(self, uri):
        path = self.import_image(uri, "watermark_logo.png"); self.logo_cache = None
        run_on_ui_thread(lambda: (self.set_setting("watermark_logo_path", path, reload_settings=True), toast("Логотип добавлен", "tab_colors")))
    def import_mask_default(self, uri, cb=None):
        old_path = self.mask_image_path(); path, kind = self.import_mask_file(uri, "mask_default", max_side=MASK_IMAGE_LIMIT)
        if old_path and os.path.abspath(old_path) != os.path.abspath(path):
            with self.mask_lock: self.mask_cache.pop(old_path, None)
            _rm(old_path)
        def apply_ui():
            self.set_setting("mask_image_path", path, reload_settings=True); self.refresh_previews()
            msg = "Видео установлено" if kind == "video" else ("GIF установлена" if kind == "gif" else "Картинка установлена")
            toast(msg, "tab_gallery")
            if cb is not None: safe(lambda: cb(path))
        run_on_ui_thread(apply_ui)
    def import_mask_custom(self, uri, prefix, cb=None):
        path, _ = self.import_mask_file(uri, prefix, max_side=MASK_IMAGE_LIMIT)
        if cb is not None: run_on_ui_thread(lambda: safe(lambda: cb(path)))
    def clear_logo(self, *_):
        path = self.logo_path()
        if path: _rm(path)
        self.logo_cache = None; self.set_setting("watermark_logo_path", "", reload_settings=True); toast("Логотип убран", "tab_colors")
    def clear_mask_image(self, *_):
        path = self.mask_image_path()
        if path:
            with self.mask_lock: self.mask_cache.pop(path, None)
            _rm(path)
        self.set_setting("mask_image_path", "", reload_settings=True); self.refresh_previews(); toast("Медиа убрано", "tab_gallery")
    def profiles_dir(self): return self._sub_dir("custom_profiles")
    def profiles_path(self): return os.path.join(self.profiles_dir(), "profiles.json")
    def _load_json_list(self, lock, path, tag):
        with lock:
            if not os.path.exists(path): return []
            try:
                with open(path, "r", encoding="utf-8") as f: data = json.load(f)
                return data if isinstance(data, list) else []
            except Exception as e: warn(tag, e); return []
    def _save_json_list(self, lock, path, items):
        with lock:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f: json.dump(list(items), f, ensure_ascii=False, indent=2)
    def get_saved_profiles(self):
        out = []
        for item in self._load_json_list(self.profile_lock, self.profiles_path(), "profiles load"):
            if not isinstance(item, dict) or not item.get("id"): continue
            av = str(item.get("avatar_path") or "").strip()
            out.append({
                "id": str(item["id"]),
                "name": str(item.get("name") or "Участник").strip() or "Участник",
                "kind": str(item.get("kind") or "user"),
                "peer_id": _to_int(item.get("peer_id"), 0),
                "out": bool(item.get("out", False)),
                "avatar_path": av if (av and os.path.isfile(av)) else "",
                "is_tg": bool(item.get("is_tg", False)),
            })
        return out
    def save_saved_profiles(self, items): self._save_json_list(self.profile_lock, self.profiles_path(), items)
    def _copy_profile_avatar(self, src_path, prof_id):
        if not src_path or not os.path.isfile(src_path): return ""
        dst = os.path.join(self.profiles_dir(), f"{prof_id}.png")
        if os.path.abspath(src_path) == os.path.abspath(dst): return dst
        try: _copy_file(src_path, dst); return dst
        except Exception as e: warn("copy profile avatar", e); return src_path
    def save_participant_profile(self, participant, profile_id=None):
        profiles = self.get_saved_profiles(); pid_key = str(profile_id or "")
        existing = next((x for x in profiles if x["id"] == pid_key), None) if pid_key else None
        if existing is None: pid_key = f"prof_{int(time.time() * 1000)}_{random.randint(100, 999)}"
        is_tg = getattr(participant, "peer_obj", None) is not None or (
            existing is not None and existing.get("is_tg", False)
            and _to_int(getattr(participant, "peer_id", 0), 0) == _to_int(existing.get("peer_id"), 0)
        )
        av_src = getattr(participant, "avatar_path", None) or ""
        rec = {
            "id": pid_key,
            "name": str(getattr(participant, "name", "") or "Участник").strip() or "Участник",
            "kind": str(getattr(participant, "kind", "user") or "user"),
            "peer_id": _to_int(getattr(participant, "peer_id", 0), 0) if is_tg else 0,
            "out": bool(getattr(participant, "out", False)),
            "avatar_path": self._copy_profile_avatar(av_src, pid_key) if av_src else "",
            "is_tg": bool(is_tg),
        }
        if existing is not None: profiles[profiles.index(existing)] = rec
        else: profiles.append(rec)
        self.save_saved_profiles(profiles); return rec
    def delete_saved_profile(self, profile_id):
        profiles = self.get_saved_profiles(); target = next((x for x in profiles if x["id"] == profile_id), None)
        kept = [x for x in profiles if x["id"] != profile_id]; self.save_saved_profiles(kept)
        if target and target.get("avatar_path"):
            used = {os.path.abspath(x["avatar_path"]) for x in kept if x.get("avatar_path")}
            ap = os.path.abspath(target["avatar_path"])
            if ap not in used: _rm(ap)
    def saved_profiles_summary(self):
        profiles = self.get_saved_profiles()
        if not profiles: return "Нет сохранённых · добавляйте из редактора или здесь"
        names = ", ".join(p["name"] for p in profiles[:3]); extra = f" +{len(profiles) - 3}" if len(profiles) > 3 else ""
        return f"{len(profiles)} {plural(len(profiles), 'профиль', 'профиля', 'профилей')}: {names}{extra}"
    def on_profiles_settings(self, *_):
        fragment = get_last_fragment()
        ctx = (safe(fragment.getParentActivity) if fragment is not None else None) or LaunchActivity.instance
        if ctx is None: return BulletinHelper.show_error("Нет активного экрана")
        provider = safe(fragment.getResourceProvider) if fragment is not None else None
        acc = _to_int(safe(fragment.getCurrentAccount) if fragment is not None else None, _to_int(safe(lambda: UserConfig.selectedAccount), 0))
        self.open_saved_profiles_sheet(
            ctx, provider, acc,
            on_reload=lambda: self.set_setting("custom_profiles_rev", str(int(time.time())), reload_settings=True),
        )
    def _prompt_profile_name(self, ctx, provider, title, initial, on_ok):
        ink = tcolor(Theme.key_dialogTextBlack, provider) if provider is not None else safe(lambda: Theme.getColor(Theme.key_dialogTextBlack), Color.WHITE)
        accent = tcolor(Theme.key_featuredStickers_addButton, provider) if provider is not None else Color.rgb(0x33, 0x90, 0xEC)
        wrap, edit, get_value = create_formatted_editor(
            ctx, provider, initial, "Имя профиля...", ink, accent, multiline=False, allow_formatting=False)
        wrap.setPadding(dp(20), dp(8), dp(20), dp(4)); dlg = AlertDialogBuilder(ctx, resources_provider=provider); dlg.set_title(title)
        dlg.set_view(wrap)
        def save_click(_d, _w):
            val = get_value()[0].strip()
            if not val: return BulletinHelper.show_error("Введите имя")
            safe(lambda: AndroidUtilities.hideKeyboard(edit)); dlg.dismiss(); on_ok(val)
        dlg.set_positive_button("Сохранить", save_click)
        dlg.set_negative_button("Отмена", lambda d, _w: (safe(lambda: AndroidUtilities.hideKeyboard(edit)), d.dismiss()))
        _focus_edit_dialog(dlg, edit)
    def open_saved_profiles_sheet(self, ctx, provider, account, on_pick=None, sheet=None, on_reload=None):
        profiles = self.get_saved_profiles()
        def reopen(pick_mode=False):
            if on_reload is not None: safe(on_reload)
            self.open_saved_profiles_sheet(ctx, provider, account, on_pick=(on_pick if pick_mode else None), sheet=sheet, on_reload=on_reload)
        def _update_rec(rid, mutate):
            all_p = self.get_saved_profiles()
            for r in all_p:
                if r["id"] == rid: mutate(r); break
            self.save_saved_profiles(all_p)
        by_id = {f"p:{rec['id']}": rec for rec in profiles}
        options = [
            (f"p:{rec['id']}", f"{'→' if rec['out'] else '←'} {rec['name']} · {'Telegram' if rec['is_tg'] else ('с аватаром' if rec['avatar_path'] else 'свой')}",
             ("msg_contacts_name",))
            for rec in profiles
        ]
        if on_pick is not None and profiles:
            options.append(("manage", "⚙️ Управление сохранёнными профилями...", ("msg_settings", "msg_edit")))
            return show_choice_dialog(
                ctx, provider, "Сохранённые профили", options,
                lambda act: reopen(pick_mode=False) if act == "manage" else (on_pick(by_id[act]) if act in by_id else None),
            )
        options.extend([
            ("add_custom", "+ Создать профиль", ("msg_edit",)),
            ("add_tg", "+ Добавить из Telegram", ("msg_openprofile", "msg_contacts_name")),
        ])
        def edit_profile(rec):
            p_opts = [
                ("rename", "Переименовать", ("msg_edit",)),
                ("avatar", "Установить аватар", ("msg_photos",)),
                ("side", f"Сделать {'входящим ←' if rec['out'] else 'исходящим →'}", ("msg_forward",)),
                ("delete", "Удалить из БД", ("msg_delete",)),
            ]
            if on_pick is not None: p_opts.insert(0, ("use", "Добавить в диалог", ("msg_add", "msg_contacts_name")))
            def p_act(act):
                if act == "use" and on_pick is not None: on_pick(rec)
                elif act == "rename":
                    self._prompt_profile_name(
                        ctx, provider, "Имя профиля", rec["name"],
                        lambda nm: (_update_rec(rec["id"], lambda r: r.update(name=nm, is_tg=False, peer_id=0)), reopen(pick_mode=bool(on_pick))),
                    )
                elif act == "avatar":
                    self.refs["custom_avatar_cb"] = lambda path: (
                        _update_rec(rec["id"], lambda r: r.__setitem__("avatar_path", self._copy_profile_avatar(path, rec["id"]))),
                        run_on_ui_thread(lambda: reopen(pick_mode=False)),
                    )
                    self.open_image_picker(CUSTOM_AVATAR_REQUEST, allow_video=False)
                elif act == "side": _update_rec(rec["id"], lambda r: r.__setitem__("out", not r["out"])); reopen(pick_mode=False)
                elif act == "delete": self.delete_saved_profile(rec["id"]); reopen(pick_mode=bool(on_pick))
            show_choice_dialog(ctx, provider, rec["name"], p_opts, p_act)
        def m_chosen(act):
            if act == "add_custom":
                def do_create(name):
                    created = self.save_participant_profile(CustomParticipant(0, "user", 0, name, out=False))
                    on_pick(created) if on_pick is not None else reopen(pick_mode=False)
                self._prompt_profile_name(ctx, provider, "Новый профиль", "", do_create)
            elif act == "add_tg":
                def on_tg(obj, _q):
                    kind, pid = peer_kind_and_id(obj)
                    if not kind or not pid: return
                    created = self.save_participant_profile(
                        CustomParticipant(0, kind, pid, peer_title(obj) or "Участник", out=False, peer_obj=obj))
                    run_on_ui_thread(lambda: on_pick(created) if on_pick is not None else reopen(pick_mode=False))
                self.open_peer_picker(
                    ctx, provider, "Добавить профиль из Telegram", account,
                    sheet=sheet, on_picked=on_tg,
                )
            elif act in by_id: edit_profile(by_id[act])
        show_choice_dialog(ctx, provider, "База профилей", options, m_chosen)
    def _sub_dir(self, name): d = os.path.join(self.tmp or tmp_dir(), name); os.makedirs(d, exist_ok=True); return d
    def collections_dir(self): return self._sub_dir("collections")
    def web_cache_dir(self): return self._sub_dir("web_cache")
    def collections_path(self): return os.path.join(self.collections_dir(), "collections.json")
    def get_collections(self):
        return [
            {"id": str(c["id"]), "name": str(c.get("name") or "Коллекция"),
             "items": [str(x) for x in (c.get("items") or ()) if x and os.path.exists(str(x))]}
            for c in self._load_json_list(self.col_lock, self.collections_path(), "collections load")
            if isinstance(c, dict) and c.get("id")
        ]
    def save_collections(self, cols): self._save_json_list(self.col_lock, self.collections_path(), cols)
    def create_collection(self, name):
        clean = str(name or "").strip() or f"Коллекция {len(self.get_collections()) + 1}"
        cid = f"c_{int(time.time() * 1000)}_{random.randint(100, 999)}"; cols = self.get_collections()
        cols.append({"id": cid, "name": clean, "items": []}); self.save_collections(cols)
        self.set_setting("auto_mask_collection", cid); return cid
    def rename_collection(self, cid, name):
        clean = str(name or "").strip()
        if not clean: return
        cols = self.get_collections()
        for c in cols:
            if c["id"] == cid: c["name"] = clean; break
        self.save_collections(cols)
    def delete_collection(self, cid):
        cols = self.get_collections(); kept = [c for c in cols if c["id"] != cid]
        used = {os.path.abspath(x) for c in kept for x in c.get("items", ())}
        for c in cols:
            if c["id"] == cid:
                for p in c.get("items", ()):
                    if os.path.abspath(p) not in used: _rm(p)
        self.save_collections(kept)
        if str(self.get_setting("auto_mask_collection", "") or "") == cid:
            self.set_setting("auto_mask_collection", kept[0]["id"] if kept else "")
    def active_collection(self):
        cols = self.get_collections()
        if not cols: return None
        cur_id = str(self.get_setting("auto_mask_collection", "") or "")
        for c in cols:
            if c["id"] == cur_id: return c
        return cols[0]
    def remove_media_from_collection(self, cid, item_path):
        cols = self.get_collections()
        for c in cols:
            if c["id"] == cid: c["items"] = [x for x in c["items"] if x != item_path]; break
        used = {os.path.abspath(x) for c in cols for x in c.get("items", ())}
        if os.path.abspath(item_path) not in used: _rm(item_path)
        self.save_collections(cols)
    def import_collection_media(self, cid, source, cb=None):
        cdir = self.collections_dir(); self.mask_seq += 1; stem = f"col_{cid}_{int(time.time() * 1000)}_{self.mask_seq}"
        tmp_path, _ = self.import_mask_file(source, stem, max_side=MASK_IMAGE_LIMIT); ext = os.path.splitext(tmp_path)[1] or ".png"
        dst = os.path.join(cdir, f"{stem}{ext}"); os.replace(tmp_path, dst); cols = self.get_collections(); found = False
        for c in cols:
            if c["id"] == cid: c["items"].append(dst); found = True; break
        if not found: cols.append({"id": cid, "name": "Коллекция", "items": [dst]})
        self.save_collections(cols)
        def done_ui():
            toast("Добавлено в коллекцию", "tab_gallery")
            if cb is not None: safe(lambda: cb(dst))
        run_on_ui_thread(done_ui)
    def pick_collection_media(self, cid, on_picked=None):
        self.refs["mask_pick"] = ("collection", str(cid), on_picked)
        if not self.open_image_picker(MASK_IMAGE_REQUEST, allow_video=True): self.refs.pop("mask_pick", None)
    def fetch_web_random_batch(self, category="", count=8, filter_text=True, media_filter=0):
        cdir = self.web_cache_dir(); rng = random.Random(); urls = _collect_web_image_urls(category=category, rng=rng)
        rng.shuffle(urls); target_n = max(1, min(24, int(count or 8))); downloaded = []
        if urls:
            pool_urls = urls[:min(len(urls), target_n * 3)]
            with ThreadPoolExecutor(max_workers=6) as ex:
                for res in ex.map(lambda u: _download_valid_web_image(u, cdir, filter_text=filter_text, media_filter=media_filter), pool_urls):
                    if res and res not in downloaded: downloaded.append(res)
                    if len(downloaded) >= target_n: break
        # Trim web_cache to max 150 files (FIFO by mtime)
        with suppress(OSError):
            entries = sorted(
                (os.path.join(cdir, f) for f in os.listdir(cdir) if os.path.isfile(os.path.join(cdir, f))),
                key=lambda p: os.path.getmtime(p),
            )
            for old in entries[:-150]: _rm(old)
        if downloaded: return downloaded
        # Fallback to existing web cache if temporarily offline
        with suppress(OSError):
            cached = [os.path.join(cdir, f) for f in os.listdir(cdir) if os.path.isfile(os.path.join(cdir, f))]
            if cached: rng.shuffle(cached); return cached[:target_n]
        return []
    def _prompt_text(self, ctx, provider, title, initial, on_ok):
        edit = EditTextBoldCursor(ctx); edit.setText(str(initial or "")); edit.setSelection(edit.getText().length())
        edit.setSingleLine(True); wrap = FrameLayout(ctx); wrap.setPadding(dp(22), dp(8), dp(22), dp(2))
        wrap.addView(edit, LayoutHelper.createFrame(-1, -2)); dlg = AlertDialogBuilder(ctx, resources_provider=provider)
        dlg.set_title(title); dlg.set_view(wrap)
        dlg.set_positive_button("Сохранить", lambda d, _w: (on_ok(str(edit.getText() or "").strip()), d.dismiss()))
        dlg.set_negative_button("Отмена"); _focus_edit_dialog(dlg, edit, keep_open=False)
    @staticmethod
    def _resolve_ctx_prov(activity=None, provider=None):
        frag = get_last_fragment(); ctx = activity or (safe(frag.getParentActivity) if frag is not None else None)
        prov = provider if provider is not None else (safe(frag.getResourceProvider) if frag is not None else None); return ctx, prov
    def open_collection_editor(self, cid, activity=None, provider=None, on_done=None):
        ctx, prov = self._resolve_ctx_prov(activity, provider)
        if ctx is None: return
        cols = self.get_collections(); col = next((c for c in cols if c["id"] == cid), None)
        if col is None: return
        self.set_setting("auto_mask_collection", cid); items = col.get("items", [])
        options = [
            ("add", "Добавить фото / GIF / видео", ("msg_addphoto",)),
            ("rename", f"Переименовать ({col['name']})", ("msg_edit",)),
            ("delete_col", "Удалить коллекцию", ("msg_delete",)),
        ]
        for idx, p in enumerate(items[:25]): options.append((f"rm:{idx}", f"Убрать: {os.path.basename(p)}", ("msg_delete",)))
        def picked(act):
            if act == "add": self.pick_collection_media(cid, lambda _p: self.open_collection_editor(cid, ctx, prov, on_done))
            elif act == "rename":
                self._prompt_text(
                    ctx, prov, "Название коллекции", col["name"],
                    lambda nm: (nm and self.rename_collection(cid, nm), self.open_collection_editor(cid, ctx, prov, on_done)),
                )
            elif act == "delete_col": self.delete_collection(cid); self.open_collections_manager(ctx, prov, on_done)
            elif act.startswith("rm:"):
                idx = int(act.split(":", 1)[1])
                if 0 <= idx < len(items): self.remove_media_from_collection(cid, items[idx])
                self.open_collection_editor(cid, ctx, prov, on_done)
        show_choice_dialog(ctx, prov, f"{col['name']} ({len(items)})", options, picked)
    def open_collections_manager(self, activity=None, provider=None, on_done=None):
        ctx, prov = self._resolve_ctx_prov(activity, provider)
        if ctx is None: return
        cols = self.get_collections(); cur_id = str(self.get_setting("auto_mask_collection", "") or "")
        options = [("new", "Создать новую коллекцию", ("msg_addphoto",))]
        for c in cols:
            mark = " · активна" if c["id"] == cur_id or (not cur_id and c is cols[0]) else ""
            options.append((f"open:{c['id']}", f"{c['name']} ({len(c['items'])}{mark})", ("msg_gallery",)))
        if on_done is not None: options.append(("back", "Назад", ("msg_arrow_back",)))
        def picked(act):
            if act == "new":
                self._prompt_text(
                    ctx, prov, "Новая коллекция", f"Коллекция {len(cols) + 1}",
                    lambda nm: (cid := self.create_collection(nm), self.open_collection_editor(cid, ctx, prov, on_done)),
                )
            elif act.startswith("open:"): cid = act.split(":", 1)[1]; self.open_collection_editor(cid, ctx, prov, on_done)
            elif act == "back" and on_done is not None: on_done()
        show_choice_dialog(ctx, prov, "Мои коллекции", options, picked)
    def open_web_auto_config_dialog(self, activity=None, provider=None, on_done=None):
        ctx, prov = self._resolve_ctx_prov(activity, provider)
        if ctx is None: return
        web_mode = self.prefs.choice("auto_mask_web_mode"); flt = self.prefs.flag("auto_mask_web_filter", True)
        med = self.prefs.choice("auto_mask_web_media")
        cat = str(self.get_setting("auto_mask_web_category", "shitpost, cursed, hmmm") or "").strip() or "shitpost, cursed, hmmm"
        options = [
            ("cat", f"По категориям ({cat})" + (" ✓" if web_mode == 0 else ""), ("msg_search",)),
            ("chaos", "Полный хаос (любые сайты и щитпост)" + (" ✓" if web_mode == 1 else ""), ("msg_media",)),
            ("presets", "Выбрать готовые категории / пресет", ("msg_gallery",)),
            ("edit_cat", f"Свои теги через запятую: {cat}", ("msg_edit",)),
            ("filter", f"Отсев стен текста: {'Вкл' if flt else 'Выкл'}", ("msg_photo_text_regular",)),
            ("media", f"Тип медиа: {AUTO_MASK_WEB_MEDIA[med]}", ("msg_photos",)),
        ]
        if on_done is not None: options.append(("back", "Назад", ("msg_arrow_back",)))
        def picked(act):
            if act == "cat":
                self.set_setting("auto_mask_web_mode", 0)
                if on_done is not None: on_done()
            elif act == "chaos":
                self.set_setting("auto_mask_web_mode", 1)
                if on_done is not None: on_done()
            elif act == "presets":
                p_opts = [(val, lbl, ("msg_gallery",)) for val, lbl in AUTO_WEB_PRESETS]
                show_choice_dialog(
                    ctx, prov, "Категории картинок", p_opts,
                    lambda v: (self.set_setting("auto_mask_web_category", v),
                               self.set_setting("auto_mask_web_mode", 0),
                               self.open_web_auto_config_dialog(ctx, prov, on_done)),
                )
            elif act == "edit_cat":
                self._prompt_text(
                    ctx, prov, "Теги через запятую (shitpost, frog, коты...)", cat,
                    lambda v: (self.set_setting("auto_mask_web_category", v or "shitpost, cursed, hmmm"),
                               self.set_setting("auto_mask_web_mode", 0),
                               self.open_web_auto_config_dialog(ctx, prov, on_done)),
                )
            elif act == "filter": self.set_setting("auto_mask_web_filter", not flt); self.open_web_auto_config_dialog(ctx, prov, on_done)
            elif act == "media":
                m_opts = [(i, lbl, ("msg_photos",)) for i, lbl in enumerate(AUTO_MASK_WEB_MEDIA)]
                show_choice_dialog(
                    ctx, prov, "Какие файлы подбирать", m_opts,
                    lambda m: (self.set_setting("auto_mask_web_media", int(m)),
                               self.open_web_auto_config_dialog(ctx, prov, on_done)),
                )
            elif act == "back" and on_done is not None: on_done()
        show_choice_dialog(ctx, prov, "Рандом с сайтов (бесплатно)", options, picked)
    def auto_mask_summary(self):
        prefs = self.prefs; mode = AUTO_MASK_MODES[prefs.choice("auto_mask_mode")]; src = prefs.choice("auto_mask_source")
        if src == 0: col = self.active_collection(); src_txt = col["name"] if col else "нет коллекций"
        else:
            wm = prefs.choice("auto_mask_web_mode")
            cat = str(self.get_setting("auto_mask_web_category", "shitpost, cursed, hmmm") or "").strip()
            src_txt = f"сайты ({cat or 'shitpost'})" if wm == 0 else "сайты (хаос)"
        return f"{mode} · {src_txt}"
    def auto_mask_page(self):
        self.held["auto"] = []; prefs, slider = self.prefs, self.slider; mode = prefs.choice("auto_mask_mode")
        source = prefs.choice("auto_mask_source"); web_mode = prefs.choice("auto_mask_web_mode")
        items = [
            Header("Режим подстановки"),
            Selector("auto_mask_mode", "Логика слов", 0, list(AUTO_MASK_MODES),
                     icon="msg_photo_text_regular", on_change=self.reloader("auto_mask_mode", 0)),
        ]
        if mode == 1: items.append(slider("auto_mask_step", "Через сколько слов", 3, 1, 20, " сл.", scope="auto"))
        items += [
            Divider(),
            Header("Источник картинок"),
            Selector("auto_mask_source", "Источник", 0, list(AUTO_MASK_SOURCES),
                     icon="msg_gallery", on_change=self.reloader("auto_mask_source", 0)),
        ]
        if source == 0:
            cols = self.get_collections(); cur = self.active_collection()
            items.append(Text(
                "Создать коллекцию", subtext="Любое число коллекций со своими картинками/GIF/видео",
                icon="msg_addphoto", on_click=lambda *_: self._prompt_text(
                    get_last_fragment().getParentActivity(), get_last_fragment().getResourceProvider(),
                    "Новая коллекция", f"Коллекция {len(cols) + 1}",
                    lambda nm: (cid := self.create_collection(nm), self.open_collection_editor(cid, on_done=lambda: self.reloader("auto_mask_source", 0)())),
                ),
            ))
            for c in cols:
                active_tag = " · активна" if cur and c["id"] == cur["id"] else ""
                items.append(Text(
                    c["name"], subtext=f"Файлов: {len(c['items'])}{active_tag}",
                    icon="msg_gallery", on_click=lambda *_, cid=c["id"]: self.open_collection_editor(cid),
                ))
        else:
            items += [
                Selector("auto_mask_web_mode", "Подбор с сайтов", 0, list(AUTO_MASK_WEB_MODES),
                         icon="msg_search", on_change=self.reloader("auto_mask_web_mode", 0)),
                Switch("auto_mask_web_filter", "Отсев стен текста", True,
                       subtext="Отбрасывать вертикальные скриншоты и белые текстовые мемы", icon="msg_photo_text_regular"),
                Selector("auto_mask_web_media", "Тип медиа с сайтов", 0, list(AUTO_MASK_WEB_MEDIA), icon="msg_photos"),
            ]
            if web_mode == 0:
                items.append(Input("auto_mask_web_category", "Категории (через запятую)", "shitpost, cursed, hmmm",
                                   subtext="Например: shitpost, cursed, hmmm, коты, лягушки", icon="msg_edit"))
        return items

