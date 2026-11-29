from src.env import (ANON_STYLES, AUTO_MASK_MODES, AUTO_MASK_SOURCES, ActionBarPopupWindow, AlertDialogBuilder, AndroidUtilities, BackgroundColorSpan, BulletinFactory, BulletinHelper, Canvas, Color, CornerPathEffect, CubicBezierInterpolator, DashPathEffect, EFFECT_PARAMS, EXACTLY, EditTextBoldCursor, ForegroundColorSpan, FrameLayout, Gravity, HorizontalScrollView, ImageView, InputType, LayoutHelper, LinearLayout, MASK_IMAGE_MODES, MASK_SPAN_MODES, MessageObject, MotionEvent, OnClickListener, PLUGINS_QUEUE, Paint, Path, PorterDuff, PorterDuffXfermode, R, RadialProgressView, Rect, RectF, ScaleStateListAnimator, ScrollView, SeekBarView, Spanned, StrikethroughSpan, StyleSpan, SystemClock, TLRPC, Theme, TypedValue, Typeface, TypefaceSpan, UNSPECIFIED, UnderlineSpan, UniversalView, View, _focus_edit_dialog, alpha, background, box, checker, dp, haptic, icon_res, is_action, jarray, jfloat, jint, label, linear, math, new_bitmap, os, param_text, pressable, random, rounded, run_on_queue, run_on_ui_thread, safe, tcolor, toast, traceback, warn)
from src.proxies import (Drawer, HoldSeek, LongClick, ScrollSync, Slider)
from src.redactions import (from_utf16, geom_span_boxes, msg_key, pick_auto_mask_targets, utf16, word_bounds)
from src.masks import (bubble_rad, draw_icon, draw_mask, draw_mask_boxes, erase_mask_area, expand_bubble_for_boxes, merge_span_boxes, pad_box, round_path, scale_path, split_mask_rects, style_icon, tight_image_box)
from src.entities import (_iter_entities, clone_entity, entity_kind_and_extra, entity_signature, extract_entities_from_spans, inner_entities, msg_reply_text_state, normalize_entities, project_spans_to_reply, shift_entities)
from src.peers import (peer_kind_and_id, peer_subtext, peer_title)

class EffectPanel:
    def __init__(self, plugin, ctx, provider, ink, surface, on_style, on_param, on_layout=None, on_image=None):
        self.plugin = plugin; self.ctx = ctx; self.provider = provider; self.ink = ink
        self.surface = surface; self.on_style = on_style; self.on_param = on_param; self.on_layout = on_layout
        self.on_image = on_image; self.root = self.sliders_box = None; self.style_views = []; self.slider_rows = {}
        self.img_mode_views = []; self.img_span_views = []; self.img_picker_views = None; self.delegates = []
        self.hold_seek = HoldSeek(); self.built_style = None
    def color(self, key): return tcolor(key, self.provider)
    def ripple(self, fill, radius): return pressable(fill, radius, alpha(self.color(Theme.key_listSelector), 0.2))
    def build(self):
        ctx = self.ctx; card = linear(ctx, vertical=True, gravity=Gravity.NO_GRAVITY); card.setPadding(dp(10), dp(8), dp(10), dp(8))
        card.setBackground(rounded(self.surface, 14, alpha(self.ink, 0.08)))
        scroller = HorizontalScrollView(ctx); scroller.setHorizontalScrollBarEnabled(False)
        scroller.setHorizontalFadingEdgeEnabled(True); scroller.setFadingEdgeLength(dp(14))
        scroller.setOverScrollMode(View.OVER_SCROLL_NEVER); row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        self.style_views = []
        for idx, title in enumerate(ANON_STYLES):
            pill = linear(ctx, gravity=Gravity.CENTER_VERTICAL); pill.setPadding(dp(10), dp(5), dp(11), dp(5))
            pill.setMinimumHeight(dp(30)); pill.setClickable(True); pill.setFocusable(True); pill.setContentDescription(title)
            pill.setOnClickListener(OnClickListener(lambda v, idx=idx: self.pick_style(idx, v)))
            safe(lambda p=pill: ScaleStateListAnimator.apply(p, 0.05, 1.5))
            icon = ImageView(ctx); icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE); res = style_icon(idx)
            if res: icon.setImageResource(res)
            pill.addView(icon, LayoutHelper.createLinear(15, 15, Gravity.CENTER_VERTICAL, 0, 0, 5, 0))
            cap = label(ctx, title, 12.5, self.ink, bold=True)
            pill.addView(cap, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL))
            params = LinearLayout.LayoutParams(-2, -2)
            if idx: params.leftMargin = dp(6)
            row.addView(pill, params); self.style_views.append((pill, icon, cap))
        scroller.addView(row, LayoutHelper.createFrame(-2, -2)); card.addView(scroller, LayoutHelper.createLinear(-1, -2))
        sliders_box = linear(ctx, vertical=True, gravity=Gravity.NO_GRAVITY); self.sliders_box = sliders_box
        card.addView(sliders_box, LayoutHelper.createLinear(-1, -2))
        self.root = card; self.sync(force=True); return card
    def pick_style(self, idx, view):
        haptic(view)
        if self.on_style is not None: self.on_style(idx)
    def build_sliders(self, style):
        box_view = self.sliders_box
        if box_view is None: return
        box_view.removeAllViews(); self.slider_rows.clear(); self.delegates.clear(); self.img_mode_views.clear()
        self.img_span_views.clear(); self.img_picker_views = None
        if style == 5: self.build_image_controls(box_view); return
        specs = EFFECT_PARAMS.get(style, ())
        if not specs: box_view.setVisibility(View.GONE); return
        box_view.setVisibility(View.VISIBLE); ctx, prefs = self.ctx, self.plugin.prefs
        accent = self.color(Theme.key_featuredStickers_addButton); accent_text = self.color(Theme.key_windowBackgroundWhiteBlueText)
        track = alpha(self.ink, 0.16); title_ink = alpha(self.ink, 0.78)
        for idx, (key, title, default, low, high, suffix) in enumerate(specs):
            wrap = linear(ctx, vertical=True, gravity=Gravity.NO_GRAVITY); head = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
            head.setPadding(dp(4), 0, dp(4), 0)
            head.addView(label(ctx, title, 12.5, title_ink), LinearLayout.LayoutParams(0, -2, 1.0))
            cur = prefs.num(key, default, low, high); val_view = label(ctx, param_text(cur, suffix), 11.5, accent_text, bold=True)
            val_view.setBackground(rounded(alpha(accent_text, 0.12), 7)); val_view.setPadding(dp(6), dp(2), dp(6), dp(2))
            val_view.setMinWidth(dp(42)); val_view.setGravity(Gravity.CENTER)
            safe(lambda v=val_view: v.setFontFeatureSettings("tnum"))
            head.addView(val_view, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 8, 0, 0, 0))
            wrap.addView(head, LayoutHelper.createLinear(-1, -2))
            seek = SeekBarView(ctx, self.provider); seek.setReportChanges(True); safe(lambda s=seek: s.setColors(track, accent))
            seek.setOnTouchListener(self.hold_seek); seek.setProgress(float(cur - low) / (high - low))
            last = [cur]
            def make_handlers(k=key, t=title, d=default, lo=low, hi=high, suf=suffix, vv=val_view, lst=last):
                def on_drag(stop, progress):
                    val = max(lo, min(hi, int(round(lo + (hi - lo) * progress)))); vv.setText(param_text(val, suf))
                    if stop:
                        prefs.live.pop(k, None); self.plugin.set_setting(k, str(val)); lst[0] = val
                        if self.on_param is not None: self.on_param(k, val, True)
                    elif val != lst[0]:
                        lst[0] = val; prefs.live[k] = val
                        if self.on_param is not None: self.on_param(k, val, False)
                def on_release():
                    val = prefs.live.pop(k, None)
                    if val is not None:
                        self.plugin.set_setting(k, str(val)); lst[0] = val
                        if self.on_param is not None: self.on_param(k, val, True)
                return on_drag, on_release, lambda: f"{t}: {param_text(prefs.num(k, d, lo, hi), suf)}"
            on_drag, on_release, desc = make_handlers(); delegate = Slider(on_drag, on_release, desc, high - low)
            self.delegates.append(delegate); seek.setDelegate(delegate); wrap.addView(seek, LayoutHelper.createLinear(-1, 30))
            box_view.addView(wrap, LayoutHelper.createLinear(-1, -2, 0, 4 if idx else 7, 0, 0))
            self.slider_rows[key] = (val_view, seek, default, low, high, suffix, last)
    def _build_pill_row(self, box_view, items, top_margin, target_list, on_pick):
        row = linear(self.ctx, gravity=Gravity.CENTER_VERTICAL)
        for idx, title in enumerate(items):
            pill = linear(self.ctx, gravity=Gravity.CENTER); pill.setPadding(dp(10), dp(6), dp(10), dp(6))
            pill.setMinimumHeight(dp(32)); pill.setClickable(True); pill.setFocusable(True); pill.setContentDescription(title)
            pill.setOnClickListener(OnClickListener(lambda v, m=idx: on_pick(m, v)))
            safe(lambda p=pill: ScaleStateListAnimator.apply(p, 0.04, 1.4)); cap = label(self.ctx, title, 12.5, self.ink, bold=True)
            pill.addView(cap, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL))
            params = LinearLayout.LayoutParams(0, -2, 1.0)
            if idx: params.leftMargin = dp(6)
            row.addView(pill, params); target_list.append((pill, cap))
        box_view.addView(row, LayoutHelper.createLinear(-1, -2, 0, top_margin, 0, 0))
    def build_image_controls(self, box_view):
        box_view.setVisibility(View.VISIBLE); ctx = self.ctx
        self._build_pill_row(box_view, MASK_IMAGE_MODES, 8, self.img_mode_views, self.pick_image_mode)
        self._build_pill_row(box_view, MASK_SPAN_MODES, 6, self.img_span_views, self.pick_image_span)
        pick_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL); pick_btn = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        pick_btn.setPadding(dp(8), dp(6), dp(12), dp(6)); pick_btn.setMinimumHeight(dp(36)); pick_btn.setClickable(True)
        pick_btn.setFocusable(True); pick_btn.setOnClickListener(OnClickListener(self.pick_default_image))
        safe(lambda: ScaleStateListAnimator.apply(pick_btn, 0.04, 1.4))
        thumb_box = FrameLayout(ctx); thumb_box.setBackground(rounded(alpha(self.ink, 0.08), 7)); thumb_box.setClipToOutline(True)
        thumb = ImageView(ctx); thumb.setScaleType(ImageView.ScaleType.CENTER_CROP)
        thumb_box.addView(thumb, LayoutHelper.createFrame(-1, -1)); add_ico = ImageView(ctx)
        add_ico.setScaleType(ImageView.ScaleType.CENTER_INSIDE); add_ico.setImageResource(icon_res("msg_addphoto", "msg_photos"))
        thumb_box.addView(add_ico, LayoutHelper.createFrame(18, 18, Gravity.CENTER))
        pick_btn.addView(thumb_box, LayoutHelper.createLinear(26, 26, Gravity.CENTER_VERTICAL, 0, 0, 8, 0))
        cap = label(ctx, "", 12.5, self.ink, bold=True); pick_btn.addView(cap, LinearLayout.LayoutParams(0, -2, 1.0))
        pick_row.addView(pick_btn, LinearLayout.LayoutParams(0, -2, 1.0))
        clear_btn = FrameLayout(ctx); clear_btn.setClickable(True); clear_btn.setFocusable(True)
        clear_btn.setContentDescription("Убрать картинку"); clear_btn.setOnClickListener(OnClickListener(self.clear_default_image))
        safe(lambda: ScaleStateListAnimator.apply(clear_btn, 0.06, 1.4)); del_ico = ImageView(ctx)
        del_ico.setScaleType(ImageView.ScaleType.CENTER_INSIDE); del_ico.setImageResource(icon_res("msg_delete"))
        del_ico.setColorFilter(self.color(Theme.key_text_RedRegular))
        clear_btn.addView(del_ico, LayoutHelper.createFrame(18, 18, Gravity.CENTER))
        pick_row.addView(clear_btn, LayoutHelper.createLinear(36, 36, Gravity.CENTER_VERTICAL, 6, 0, 0, 0))
        box_view.addView(pick_row, LayoutHelper.createLinear(-1, -2, 0, 6, 0, 0))
        self.img_picker_views = (pick_btn, thumb, add_ico, cap, clear_btn)
    def _pick_image_opt(self, key, tag, mode, view):
        haptic(view)
        if self.plugin.prefs.choice(key) == mode: return
        self.plugin.set_setting(key, mode); self.sync()
        if self.on_image is not None: self.on_image(tag)
    def pick_image_mode(self, mode, view): self._pick_image_opt("mask_image_mode", "mode", mode, view)
    def pick_image_span(self, mode, view): self._pick_image_opt("mask_image_span", "span", mode, view)
    def pick_default_image(self, view):
        haptic(view); self.plugin.pick_mask_image(lambda _p: (self.sync(), self.on_image and self.on_image("pick")))
    def clear_default_image(self, view):
        haptic(view); self.plugin.clear_mask_image(); self.sync()
        if self.on_image is not None: self.on_image("clear")
    def sync_image_controls(self):
        mode = self.plugin.prefs.num("mask_image_mode", 0, 0, len(MASK_IMAGE_MODES) - 1)
        span_mode = self.plugin.prefs.num("mask_image_span", 0, 0, len(MASK_SPAN_MODES) - 1)
        accent = self.color(Theme.key_featuredStickers_addButton); accent_ink = self.color(Theme.key_featuredStickers_buttonText)
        idle_fill, idle_ink = alpha(self.ink, 0.06), alpha(self.ink, 0.78)
        for views, active in ((self.img_mode_views, mode), (self.img_span_views, span_mode)):
            for idx, (pill, cap) in enumerate(views):
                on = idx == active; pill.setBackground(self.ripple(accent if on else idle_fill, 12))
                cap.setTextColor(accent_ink if on else idle_ink)
        if self.img_picker_views is not None:
            pick_btn, thumb, add_ico, cap, clear_btn = self.img_picker_views; pick_btn.setBackground(self.ripple(idle_fill, 12))
            clear_btn.setBackground(self.ripple(alpha(self.color(Theme.key_text_RedRegular), 0.10), 12))
            info = self.plugin.load_mask_info(); bmp = info.preview_bmp if info is not None else None
            has_img = bmp is not None and not safe(bmp.isRecycled, True)
            if has_img:
                thumb.setImageBitmap(bmp); thumb.setVisibility(View.VISIBLE); add_ico.setVisibility(View.GONE)
                if info.kind == "video": kind_tag = f"Видео · {info.duration_ms / 1000.0:.1f}с"
                elif info.kind == "gif": kind_tag = f"GIF · {info.duration_ms / 1000.0:.1f}с"
                else: kind_tag = "По умолчанию" if mode == 1 else "Картинка"
                cap.setText(f"{kind_tag} · {bmp.getWidth()}×{bmp.getHeight()} · Заменить"); cap.setTextColor(self.ink)
                clear_btn.setVisibility(View.VISIBLE)
            else:
                thumb.setImageBitmap(None); thumb.setVisibility(View.GONE); add_ico.setVisibility(View.VISIBLE)
                add_ico.setColorFilter(idle_ink)
                cap.setText("Выбрать фото/GIF/видео по умолчанию" if mode == 1 else "Выбрать фото, GIF или видео")
                cap.setTextColor(idle_ink); clear_btn.setVisibility(View.GONE)
    def sync(self, force=False):
        if self.root is None: return
        prefs = self.plugin.prefs; style = prefs.choice("anonymize_style"); accent = self.color(Theme.key_featuredStickers_addButton)
        accent_ink = self.color(Theme.key_featuredStickers_buttonText); idle_fill = alpha(self.ink, 0.06)
        idle_ink = alpha(self.ink, 0.78)
        for idx, (pill, icon, cap) in enumerate(self.style_views):
            on = idx == style; fill = accent if on else idle_fill; fg = accent_ink if on else idle_ink
            pill.setBackground(self.ripple(fill, 15)); icon.setColorFilter(fg); cap.setTextColor(fg)
        if force or self.built_style != style:
            prev = self.built_style; self.built_style = style; self.build_sliders(style)
            if not force and prev is not None and self.on_layout is not None: safe(self.on_layout)
        elif style != 5:
            for key, (val_view, seek, default, low, high, suffix, last) in self.slider_rows.items():
                val = prefs.num(key, default, low, high); val_view.setText(param_text(val, suffix))
                if key not in prefs.live: last[0] = val; safe(lambda s=seek, p=float(val - low) / (high - low): s.setProgress(p))
        if style == 5: self.sync_image_controls()
    def destroy(self):
        prefs = self.plugin.prefs
        for specs in EFFECT_PARAMS.values():
            for key, *_ in specs:
                val = prefs.live.pop(key, None)
                if val is not None: self.plugin.set_setting(key, str(val))
        self.delegates.clear(); self.slider_rows.clear(); self.style_views.clear(); self.img_mode_views.clear()
        self.img_picker_views = None; self.hold_seek = None; self.root = self.sliders_box = None; self.built_style = None

class RedactPane:
    def __init__(self, plugin, chat, msgs, redactions, sheet, on_done, initial=False, start_height=0, need_preload=False, on_preloaded=None):
        self.plugin, self.chat, self.msgs = plugin, chat, msgs; self.red = redactions.copy(); self.sheet = sheet
        self.on_done = on_done; self.initial = initial; self.start_height = start_height; self.need_preload = need_preload
        self.on_preloaded = on_preloaded; self.activity = chat.getParentActivity(); self.provider = chat.getResourceProvider()
        self.root = self.shell = self.scroller = self.holder = self.canvas_view = self.spinner = None
        self.sub = self.back_btn = self.auto_btn = self.reset_btn = self.done_btn = self.drawer = self.hold = None
        self.fx_panel = None; self.base_bmp = self.disp_bmp = self.disp_canvas = self.copy_paint = self.checker_bmp = None
        self.geoms = []; self.geom_map = {}; self.sel_text = None; self.sel_msg = None
        self.handles = None; self.popup = self.popup_layout = self.popup_anchor = self.scroll_sync = None; self.sel_t0 = 0
        self.msg_t0 = 0; self.anim_rects = None; self.anim_ts = 0; self.drag_mode = None
        self.down_pos = None; self.last_off = None; self.lp_token = 0; self.lp_fired = False
        self.last_rebuild = 0; self.rebuild_pending = False; self.scale = 1.0; self.busy = True
        self.closed = False; self.done_called = False; self.gen = 0; self.ink = self.color(Theme.key_dialogTextBlack)
        self.surface = alpha(self.ink, 0.05 if AndroidUtilities.isDarkColor(self.ink) else 0.08)
    def color(self, key): return tcolor(key, self.provider)
    def ripple(self, fill, radius): return pressable(fill, radius, alpha(self.color(Theme.key_listSelector), 0.2))
    def finish(self, apply):
        if self.done_called: return
        self.done_called = True
        if self.on_done is not None: safe(lambda: self.on_done(self.red if apply else None))
    def destroy(self):
        if self.closed: return
        self.closed = True; self.gen += 1; self.lp_token += 1; self.rebuild_pending = False
        self.hide_popup(False)
        if self.fx_panel is not None: self.fx_panel.destroy(); self.fx_panel = None
        if self.scroller is not None:
            safe(lambda: self.scroller.setOnScrollChangeListener(None)); safe(lambda: self.scroller.setBackground(None))
        self.root = self.sheet = self.shell = self.scroller = self.holder = self.canvas_view = self.spinner = None
        self.sub = self.back_btn = self.auto_btn = self.reset_btn = self.done_btn = self.drawer = self.hold = self.scroll_sync = None
        self.geoms = []; self.geom_map.clear(); self.anim_rects = None; self.disp_canvas = self.copy_paint = None
        for attr in ("disp_bmp", "base_bmp", "checker_bmp"):
            bmp = getattr(self, attr)
            if bmp is not None: safe(bmp.recycle); setattr(self, attr, None)
    def build(self):
        ctx = self.activity; root = linear(ctx, vertical=True, gravity=Gravity.CENTER_HORIZONTAL)
        root.setPadding(dp(12), dp(2), dp(12), dp(12))
        header = linear(ctx, gravity=Gravity.CENTER_VERTICAL); header.setPadding(dp(2), 0, dp(2), dp(8))
        back_ico = icon_res("ic_ab_back", "msg_arrow_back")
        if not self.initial and back_ico:
            back = FrameLayout(ctx)
            back.setBackground(Theme.createSelectorDrawable(alpha(self.color(Theme.key_listSelector), 0.22), 1))
            back.setClickable(True); back.setFocusable(True); back.setContentDescription("Назад")
            back.setOnClickListener(OnClickListener(self.on_back)); safe(lambda: ScaleStateListAnimator.apply(back, 0.06, 1.5))
            b_iv = ImageView(ctx); b_iv.setScaleType(ImageView.ScaleType.CENTER_INSIDE); b_iv.setImageResource(back_ico)
            b_iv.setColorFilter(self.ink); back.addView(b_iv, LayoutHelper.createFrame(22, 22, Gravity.CENTER)); self.back_btn = back
            header.addView(back, LayoutHelper.createLinear(34, 34, Gravity.CENTER_VERTICAL, 0, 0, 4, 0))
        titles = linear(ctx, vertical=True, gravity=Gravity.NO_GRAVITY)
        titles.addView(label(ctx, "Скрытие фрагментов", 16, self.ink, bold=True), LayoutHelper.createLinear(-1, -2))
        self.sub = label(ctx, "Нажмите на текст или сообщение", 12, alpha(self.ink, 0.55))
        titles.addView(self.sub, LayoutHelper.createLinear(-1, -2, 0, 2, 0, 0))
        header.addView(titles, LinearLayout.LayoutParams(0, -2, 1.0))
        auto_btn = label(ctx, "Авто", 13, self.color(Theme.key_windowBackgroundWhiteBlueText), bold=True)
        auto_btn.setPadding(dp(9), dp(6), dp(9), dp(6))
        auto_btn.setBackground(self.ripple(alpha(self.color(Theme.key_featuredStickers_addButton), 0.14), 14))
        auto_btn.setClickable(True); auto_btn.setFocusable(True)
        auto_btn.setOnClickListener(OnClickListener(self.open_auto_mask_dialog))
        safe(lambda: auto_btn.setOnLongClickListener(LongClick(lambda v: (haptic(v), self.run_auto_mask(), True)[-1])))
        safe(lambda: ScaleStateListAnimator.apply(auto_btn, 0.05, 1.5)); self.auto_btn = auto_btn
        header.addView(auto_btn, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 4, 0, 0, 0))
        reset = label(ctx, "Сбросить", 13, self.color(Theme.key_text_RedRegular), bold=True)
        reset.setPadding(dp(8), dp(6), dp(8), dp(6))
        reset.setBackground(self.ripple(alpha(self.color(Theme.key_text_RedRegular), 0.10), 14)); reset.setClickable(True)
        reset.setFocusable(True); reset.setOnClickListener(OnClickListener(self.on_reset))
        safe(lambda: ScaleStateListAnimator.apply(reset, 0.05, 1.5)); self.reset_btn = reset
        header.addView(reset, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 6, 0, 0, 0))
        done_ink = self.color(Theme.key_featuredStickers_buttonText); done = label(ctx, "Готово", 13, done_ink, bold=True)
        done.setPadding(dp(12), dp(7), dp(12), dp(7))
        done.setBackground(self.ripple(self.color(Theme.key_featuredStickers_addButton), 16)); done.setClickable(True)
        done.setFocusable(True); done.setOnClickListener(OnClickListener(self.on_confirm))
        safe(lambda: ScaleStateListAnimator.apply(done, 0.05, 1.5)); self.done_btn = done
        header.addView(done, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 6, 0, 0, 0))
        root.addView(header, LayoutHelper.createLinear(-1, -2))
        shell = FrameLayout(ctx); shell.setBackground(rounded(self.surface, 14)); shell.setClipToOutline(True); self.shell = shell
        scroller = ScrollView(ctx); scroller.setVerticalScrollBarEnabled(True)
        scroller.setScrollBarStyle(View.SCROLLBARS_INSIDE_OVERLAY); scroller.setVerticalFadingEdgeEnabled(True)
        scroller.setFadingEdgeLength(dp(20)); scroller.setOverScrollMode(View.OVER_SCROLL_NEVER)
        if self.plugin.prefs.choice("bg_type") == 1: bg, tile = checker(ctx, self.ink); self.checker_bmp = tile; scroller.setBackground(bg)
        self.drawer = Drawer(self.on_draw, self.on_touch); view = UniversalView(ctx, self.drawer); view.setWillNotDraw(False)
        view.setClickable(True); view.setMinimumHeight(dp(220)); self.canvas_view = view; holder = FrameLayout(ctx)
        holder.addView(view, FrameLayout.LayoutParams(-1, dp(220), Gravity.TOP)); self.holder = holder
        scroller.addView(holder, FrameLayout.LayoutParams(-1, dp(220))); self.scroll_sync = ScrollSync(self.sync_popup)
        safe(lambda: scroller.setOnScrollChangeListener(self.scroll_sync)); self.scroller = scroller
        shell.addView(scroller, LayoutHelper.createFrame(-1, -1))
        border = View(ctx); border.setBackground(rounded(0, 14, alpha(self.ink, 0.10)))
        border.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO)
        shell.addView(border, LayoutHelper.createFrame(-1, -1))
        spinner = FrameLayout(ctx); spinner.setBackgroundColor(alpha(self.color(Theme.key_dialogBackground), 0.55))
        spinner.setClickable(True); progress = RadialProgressView(ctx, self.provider); progress.setSize(dp(28))
        progress.setProgressColor(self.color(Theme.key_featuredStickers_addButton))
        spinner.addView(progress, LayoutHelper.createFrame(40, 40, Gravity.CENTER)); self.spinner = spinner
        shell.addView(spinner, LayoutHelper.createFrame(-1, -1, Gravity.CENTER))
        self.fx_panel = EffectPanel(
            self.plugin, ctx, self.provider, self.ink, self.surface,
            self.pick_style, self.on_fx_param, self.on_fx_layout, self.on_fx_image,
        )
        fx_view = self.fx_panel.build()
        self.root = root; cap = self.max_height()
        init_h = min(cap, max(dp(180), self.start_height)) if self.start_height > 0 else min(dp(300), cap)
        root.addView(shell, LinearLayout.LayoutParams(-1, init_h))
        root.addView(fx_view, LayoutHelper.createLinear(-1, -2, 0, 10, 0, 0)); self.sync_ui(); return root
    def pick_style(self, idx): self.hide_popup(True); self.plugin.set_setting("anonymize_style", idx); self.sync_ui(); self.rebuild()
    def on_fx_param(self, key, val, done): self.schedule_rebuild(immediate=done)
    def on_fx_layout(self): self.fit()
    def on_fx_image(self, kind):
        if self.closed: return
        if self.popup is not None and (self.sel_text is not None or self.sel_msg is not None): self.show_actions()
        self.sync_ui(); self.rebuild()
    def schedule_rebuild(self, immediate=False):
        if self.closed or self.base_bmp is None: return
        now = int(SystemClock.uptimeMillis())
        if immediate or now - self.last_rebuild >= 16: self.rebuild_pending = False; self.rebuild()
        elif not self.rebuild_pending: self.rebuild_pending = True; run_on_ui_thread(self.flush_rebuild, 16)
    def flush_rebuild(self):
        if self.closed or not self.rebuild_pending: return
        self.rebuild_pending = False; self.rebuild()
    def on_reset(self, view):
        haptic(view); self.hide_popup(True); had_edits = bool(self.red.text_edits or self.red.reply_edits); self.red.clear()
        self.sel_text = None; self.sel_msg = None; self.anim_rects = None
        if had_edits: self.load()
        else: self.sync_ui(); self.rebuild()
    def on_back(self, view): haptic(view); self.hide_popup(False); self.finish(False)
    def on_confirm(self, view): haptic(view); self.hide_popup(False); self.finish(True)
    def sync_ui(self):
        if self.fx_panel is not None: self.fx_panel.sync()
        count = self.red.count()
        if self.sub is not None:
            if self.busy: self.sub.setText("Подготовка фрагмента...")
            elif count:
                prefix = "Правок" if (self.red.text_edits or self.red.reply_edits or self.red.sender_edits) else "Скрыто"
                self.sub.setText(f"{prefix}: {count} · нажмите на текст или блок")
            else: self.sub.setText("Нажмите на слово или блок · тяните маркеры")
        if self.reset_btn is not None: self.reset_btn.setVisibility(View.VISIBLE if count and not self.busy else View.GONE)
        if self.spinner is not None: self.spinner.setVisibility(View.VISIBLE if self.busy else View.GONE)
    def load(self):
        self.gen += 1; token = self.gen; self.busy = True; self.sync_ui()
        red_snap = self.red.copy()
        def task():
            bmp = geoms = error = None
            try:
                need = self.need_preload and not self.plugin.prefs.flag("hide_media")
                bmp, geoms = self.plugin.render_editor(self.msgs, self.chat, redactions=red_snap, need_preload=need)
                if need:
                    self.need_preload = False
                    if self.on_preloaded is not None: safe(self.on_preloaded)
                if bmp is None: error = "не удалось подготовить фрагмент"
            except Exception as e: warn("editor render", traceback.format_exc()); error = str(e)
            run_on_ui_thread(lambda: self.on_loaded(bmp, geoms or [], error, token))
        run_on_queue(task, PLUGINS_QUEUE)
    def on_loaded(self, bmp, geoms, error, token):
        if self.closed or self.sheet is None or token != self.gen:
            if bmp is not None: safe(bmp.recycle)
            return
        self.busy = False
        if error or bmp is None:
            if bmp is not None: safe(bmp.recycle)
            BulletinHelper.show_error(f"Ошибка редактора: {(error or '')[:80]}"); self.finish(False); return
        old = self.base_bmp; self.base_bmp = bmp
        if old is not None: safe(old.recycle)
        self.geoms = geoms; self.geom_map = {g.key: g for g in geoms}; self.sync_ui(); self.rebuild()
        self.fit()
    def panel_height(self):
        panel = self.fx_panel.root if self.fx_panel is not None else None
        if panel is None or panel.getVisibility() != View.VISIBLE: return 0
        width = (self.root.getWidth() - dp(24)) if (self.root is not None and self.root.getWidth() > dp(24)) else (AndroidUtilities.displaySize.x - dp(24))
        panel.measure(View.MeasureSpec.makeMeasureSpec(max(1, width), EXACTLY), View.MeasureSpec.makeMeasureSpec(0, UNSPECIFIED))
        return panel.getMeasuredHeight() + dp(10)
    def max_height(self):
        sheet, shell = self.sheet, self.shell; extra = self.panel_height()
        cont = safe(sheet.getContainer) if sheet is not None else None
        cview = safe(sheet.getContainerView) if sheet is not None else None; ch = cont.getHeight() if cont is not None else 0
        if ch > 0 and shell is not None and shell.getTop() > 0:
            status_h = int(safe(sheet.getStatusBarHeight, AndroidUtilities.statusBarHeight) or AndroidUtilities.statusBarHeight)
            bot_pad = int(safe(sheet.getBottomInset, 0) or 0); top_off = 0; cur = shell
            while isinstance(cur, View) and cur != cview: top_off += cur.getTop(); cur = safe(cur.getParent)
            cv_bot = cview.getPaddingBottom() if cview is not None else dp(12)
            root_bot = self.root.getPaddingBottom() if self.root is not None else dp(12)
            return max(dp(150), ch - status_h - dp(12) - bot_pad - top_off - root_bot - cv_bot - extra)
        disp_y = int(AndroidUtilities.displaySize.y); return max(dp(150), disp_y - dp(168) - extra)
    def fit(self):
        shell, view, holder, scroller, bmp = self.shell, self.canvas_view, self.holder, self.scroller, self.base_bmp
        if self.closed or shell is None or view is None or holder is None or scroller is None or bmp is None: return
        width = scroller.getWidth() or shell.getWidth() or AndroidUtilities.displaySize.x - dp(40)
        bw, bh = max(1, bmp.getWidth()), max(1, bmp.getHeight()); vh = max(dp(120), int(math.ceil(width * bh / float(bw))))
        view.setMinimumHeight(vh); vp = view.getLayoutParams(); vp.width = -1; vp.height = vh
        view.setLayoutParams(vp); hp = holder.getLayoutParams(); hp.width = -1; hp.height = vh
        holder.setLayoutParams(hp); shp = shell.getLayoutParams(); target_h = min(vh, self.max_height())
        if shp.height != target_h:
            if self.sheet is not None: safe(self.sheet.smoothContainerViewLayout)
            shp.height = target_h; shell.setLayoutParams(shp)
        view.requestLayout(); holder.requestLayout(); scroller.requestLayout(); shell.requestLayout()
        view.invalidate()
        if scroller.getWidth() == 0 or shell.getTop() == 0: run_on_ui_thread(self.fit, 60)
    def rebuild(self):
        base = self.base_bmp
        if base is None: return
        self.last_rebuild = int(SystemClock.uptimeMillis()); bw, bh = base.getWidth(), base.getHeight(); disp = self.disp_bmp
        if disp is None or disp.isRecycled() or disp.getWidth() != bw or disp.getHeight() != bh:
            if disp is not None: safe(disp.recycle)
            disp = new_bitmap(bw, bh); self.disp_bmp = disp; self.disp_canvas = Canvas(disp)
        if self.copy_paint is None: paint = Paint(); paint.setXfermode(PorterDuffXfermode(PorterDuff.Mode.SRC)); self.copy_paint = paint
        canvas = self.disp_canvas; canvas.drawBitmap(base, 0.0, 0.0, self.copy_paint)
        style = self.plugin.prefs.choice("anonymize_style"); cfg = self.plugin.prefs.mask_cfg()
        default_img = self.plugin.load_mask_image(cfg.image_path) if style == 5 else None
        body_by_key = {g.key: g.reply_meta[0] for g in self.geoms if g.reply_meta}
        def prop_reply_items(g):
            meta = g.reply_meta
            if not meta or g.key in self.red.excluded_msgs or g.key in self.red.hidden_msgs: return None, ()
            _, tkey, reply_u, is_q, q_u, q_off = meta
            if tkey is None or tkey == g.key or tkey in self.red.excluded_msgs: return None, ()
            if tkey in self.red.hidden_msgs: c_img = self.red.msg_image(tkey) if cfg.image_mode == 1 else None; return (True, c_img), ()
            if g.key in self.red.reply_edits: return None, ()
            t_body = body_by_key.get(tkey) or ""
            t_spans = [
                (src, s, e, self.red.span_image(tkey, src, s, e) if cfg.image_mode == 1 else None)
                for src, s, e in self.red.spans.get(tkey, ()) if src in ("text", "caption")
            ]
            if not t_body or not t_spans or not reply_u: return None, ()
            return None, project_spans_to_reply(t_body, t_spans, reply_u, is_quote=is_q, quote_u=q_u, quote_off=q_off)
        if style == 5:
            erases = []; draws = []
            def queue_img_boxes(g, boxes, img, rad=None):
                sh = g.shape if g.bg is not None else None
                for eb in boxes: erases.append((pad_box(eb, 1, dp(1)), g.ink, rad, g.bg, sh, True))
                if cfg.image_span_mode == 1:
                    merged = merge_span_boxes(boxes, cfg.image_thickness, cfg.image_width); img_boxes = [merged] if merged else []
                    if g.bubble is not None and g.bg is not None and img_boxes:
                        _, sh = expand_bubble_for_boxes(canvas, g.bubble, sh, img_boxes, g.bg)
                else: img_boxes = [tight_image_box(b, cfg.image_thickness, cfg.image_width) or b for b in boxes]
                for bounds, src_rect in split_mask_rects(img_boxes, img): draws.append((bounds, g.ink, rad, g.bg, sh, img, src_rect, True))
            for g in self.geoms:
                if g.key in self.red.hidden_msgs:
                    if g.bubble:
                        custom = self.red.msg_image(g.key) if cfg.image_mode == 1 else None
                        img = self.plugin.load_mask_image(custom) if custom else default_img
                        erases.append((g.bubble, g.ink, bubble_rad(), g.bg, g.shape, g.bg is None))
                        draws.append((g.bubble, g.ink, bubble_rad(), g.bg, g.shape, img, None, g.bg is None))
                else:
                    for src, start, end in self.red.spans.get(g.key, ()):
                        orig_boxes = geom_span_boxes(g.lines, src, start, end, pad=0)
                        if not orig_boxes: continue
                        custom = self.red.span_image(g.key, src, start, end) if cfg.image_mode == 1 else None
                        img = self.plugin.load_mask_image(custom) if custom else default_img; queue_img_boxes(g, orig_boxes, img)
                    hide_all, proj_spans = prop_reply_items(g)
                    if hide_all is not None:
                        _, c_img = hide_all; img = self.plugin.load_mask_image(c_img) if c_img else default_img
                        r_boxes = [b for l in g.lines if l.source == "reply" and l.xs
                                   for b in (box(int(min(l.xs)), int(l.top), int(max(l.xs)), int(l.bottom)),) if b]
                        if r_boxes: queue_img_boxes(g, r_boxes, img)
                        if g.reply_img:
                            sh = g.shape if g.bg is not None else None; erases.append((g.reply_img, g.ink, dp(6), g.bg, sh, True))
                            draws.append((g.reply_img, g.ink, dp(6), g.bg, sh, img, None, True))
                    for rs, re_, p_img in proj_spans:
                        orig_boxes = geom_span_boxes(g.lines, "reply", rs, re_, pad=0)
                        if not orig_boxes: continue
                        img = self.plugin.load_mask_image(p_img) if p_img else default_img; queue_img_boxes(g, orig_boxes, img)
            for eb, m_ink, rad, fill_bg, sh, allow_s in erases:
                erase_mask_area(canvas, disp, eb, ink=m_ink, bg=fill_bg, shape=sh, radius=rad, allow_sample=allow_s)
            for bounds, m_ink, rad, fill_bg, sh, img, src_rect, allow_s in draws:
                draw_mask(canvas, disp, bounds, style, m_ink, radius=rad, bg=fill_bg, shape=sh,
                          cfg=cfg, img=img, src_rect=src_rect, erase_bounds=False, draw_image=True, allow_sample=allow_s)
        else:
            for g in self.geoms:
                if g.key in self.red.hidden_msgs:
                    if g.bubble: draw_mask(canvas, disp, g.bubble, style, g.ink, radius=bubble_rad(), shape=g.shape, cfg=cfg, img=None)
                else:
                    for src, start, end in self.red.spans.get(g.key, ()):
                        boxes = geom_span_boxes(g.lines, src, start, end, pad=dp(2))
                        if boxes: draw_mask_boxes(canvas, disp, boxes, style, g.ink, cfg=cfg, img=None)
                    hide_all, proj_spans = prop_reply_items(g)
                    if hide_all is not None:
                        r_boxes = [b for l in g.lines if l.source == "reply" and l.xs
                                   for b in (box(int(min(l.xs)) - dp(2), int(l.top) - dp(2),
                                                 int(max(l.xs)) + dp(2), int(l.bottom) + dp(2)),) if b]
                        if g.reply_img: r_boxes.append(g.reply_img)
                        if r_boxes: draw_mask_boxes(canvas, disp, r_boxes, style, g.ink, cfg=cfg, img=None)
                    for rs, re_, _ in proj_spans:
                        boxes = geom_span_boxes(g.lines, "reply", rs, re_, pad=dp(2))
                        if boxes: draw_mask_boxes(canvas, disp, boxes, style, g.ink, cfg=cfg, img=None)
        if self.canvas_view is not None: self.canvas_view.invalidate()
    def msg_path(self, g, s):
        if g.shape is not None: return scale_path(g.shape, s)
        box_s = (g.bubble[0] * s, g.bubble[1] * s, g.bubble[2] * s, g.bubble[3] * s)
        rad = min(float(dp(16)), (box_s[3] - box_s[1]) / 2.0) if g.action else float(bubble_rad()) * s; return round_path(box_s, rad)
    def disallow(self, view, flag):
        parent = safe(view.getParent)
        while parent is not None: safe(lambda p=parent: p.requestDisallowInterceptTouchEvent(flag)); parent = safe(parent.getParent)
    def sel_rects(self, s):
        if self.sel_text is None: return []
        mkey, source, start, end, _ = self.sel_text; g = self.geom_map.get(mkey)
        if g is None: return []
        rects = []
        for line in g.lines:
            if line.source != source: continue
            ls, le = max(start, line.start), min(end, line.end)
            if le <= ls: continue
            x1, x2 = line.xs[ls - line.start], line.xs[le - line.start]; left, right = sorted((x1, x2))
            rects.append(RectF(left * s, line.top * s, right * s, line.bottom * s))
        return rects
    def on_draw(self, canvas):
        try: self.draw_content(canvas)
        except Exception: warn("redact draw", traceback.format_exc())
    def draw_content(self, canvas):
        bmp, view = self.disp_bmp, self.canvas_view
        if bmp is None or view is None: return
        vw, vh = view.getWidth(), view.getHeight()
        if vw <= 0 or vh <= 0: return
        bw, bh = max(1, bmp.getWidth()), max(1, bmp.getHeight()); s = vw / float(bw); self.scale = s
        want_h = max(dp(120), int(math.ceil(bh * s)))
        if abs(vh - want_h) > 2: run_on_ui_thread(self.fit)
        paint = Paint(Paint.ANTI_ALIAS_FLAG); paint.setFilterBitmap(True)
        canvas.drawBitmap(bmp, Rect(0, 0, bw, bh), RectF(0.0, 0.0, float(vw), float(bh * s)), paint)
        accent = self.color(Theme.key_featuredStickers_addButton); red_ink = self.color(Theme.key_text_RedRegular)
        style = self.plugin.prefs.choice("anonymize_style")
        if self.red.hidden_msgs:
            badge_bg = Paint(Paint.ANTI_ALIAS_FLAG); badge_bg.setColor(jint(Color.argb(0xB4, 18, 22, 34)))
            badge_ring = Paint(Paint.ANTI_ALIAS_FLAG); badge_ring.setStyle(Paint.Style.STROKE)
            badge_ring.setStrokeWidth(float(max(1, dp(0.8)))); badge_ring.setColor(jint(Color.argb(0x2E, 255, 255, 255)))
            dash_hide = Paint(Paint.ANTI_ALIAS_FLAG); dash_hide.setStyle(Paint.Style.STROKE); dash_hide.setStrokeWidth(float(dp(1.25)))
            dash_hide.setPathEffect(DashPathEffect(jarray(jfloat)([float(dp(4)), float(dp(4))]), 0.0)); hide_ico = style_icon(style)
            for g in self.geoms:
                if g.key in self.red.hidden_msgs and g.key not in self.red.excluded_msgs and g.bubble:
                    br = RectF(g.bubble[0] * s, g.bubble[1] * s, g.bubble[2] * s, g.bubble[3] * s)
                    if style == 4:
                        dash_hide.setColor(jint(Theme.multAlpha(g.ink if g.ink is not None else self.ink, 0.28)))
                        canvas.drawPath(self.msg_path(g, s), dash_hide)
                    if br.width() >= dp(28) and br.height() >= dp(24):
                        rad_b = float(dp(10)); bx = max(br.left + rad_b + dp(4), br.right - rad_b - dp(6))
                        by = min(br.bottom - rad_b - dp(4), br.top + rad_b + dp(6)); canvas.drawCircle(bx, by, rad_b, badge_bg)
                        canvas.drawCircle(bx, by, rad_b, badge_ring)
                        draw_icon(canvas, self.activity, hide_ico, bx, by, float(dp(12)), Color.WHITE)
        if self.red.excluded_msgs:
            dim = Paint(Paint.ANTI_ALIAS_FLAG); dim.setColor(jint(Color.argb(0xA4, 16, 20, 30))); dash = Paint(Paint.ANTI_ALIAS_FLAG)
            dash.setStyle(Paint.Style.STROKE); dash.setStrokeWidth(float(dp(1.5)))
            dash.setColor(jint(Color.argb(0x78, 255, 255, 255)))
            dash.setPathEffect(DashPathEffect(jarray(jfloat)([float(dp(5)), float(dp(4))]), 0.0))
            pill_bg = Paint(Paint.ANTI_ALIAS_FLAG); pill_bg.setColor(jint(Color.argb(0xDC, 20, 24, 36)))
            pill_ring = Paint(Paint.ANTI_ALIAS_FLAG); pill_ring.setStyle(Paint.Style.STROKE)
            pill_ring.setStrokeWidth(float(max(1, dp(0.8)))); pill_ring.setColor(jint(Color.argb(0x28, 255, 255, 255)))
            txt = Paint(Paint.ANTI_ALIAS_FLAG); txt.setColor(jint(Color.WHITE)); txt.setTextSize(float(dp(12)))
            txt.setTypeface(AndroidUtilities.getTypeface("fonts/rmedium.ttf")); fm = txt.getFontMetrics(); label_s = "Убрано"
            lw = txt.measureText(label_s); del_ico = icon_res("msg_delete"); ico_w = float(dp(14)) if del_ico else 0.0
            ico_gap = float(dp(5)) if del_ico else 0.0
            for g in self.geoms:
                if g.key in self.red.excluded_msgs and g.bubble:
                    br = RectF(g.bubble[0] * s, g.bubble[1] * s, g.bubble[2] * s, g.bubble[3] * s); mp = self.msg_path(g, s)
                    canvas.drawPath(mp, dim); canvas.drawPath(mp, dash); pw, ph = lw + ico_w + ico_gap + dp(20), dp(26)
                    pl, pt = br.centerX() - pw / 2.0, br.centerY() - ph / 2.0; pr = RectF(pl, pt, pl + pw, pt + ph)
                    canvas.drawRoundRect(pr, float(dp(13)), float(dp(13)), pill_bg)
                    canvas.drawRoundRect(pr, float(dp(13)), float(dp(13)), pill_ring)
                    if del_ico: draw_icon(canvas, self.activity, del_ico, pl + dp(10) + ico_w / 2.0, pt + ph / 2.0, ico_w, red_ink)
                    canvas.drawText(label_s, pl + dp(10) + ico_w + ico_gap, pt + ph / 2.0 - (fm.ascent + fm.descent) / 2.0, txt)
        self.handles = None; now = int(SystemClock.uptimeMillis()); dt = max(1, min(64, now - self.anim_ts)) if self.anim_ts else 16
        self.anim_ts = now; need_anim = False
        if self.sel_text is not None:
            rects = self.sel_rects(s)
            if rects:
                g = self.geom_map.get(self.sel_text[0]); out = bool(g.outgoing) if g is not None else False
                hl_key = Theme.key_chat_outTextSelectionHighlight if out else Theme.key_chat_inTextSelectionHighlight
                cur_key = Theme.key_chat_outTextSelectionCursor if out else Theme.key_chat_TextSelectionCursor
                hl_col = self.color(hl_key)
                if not (hl_col & 0xFF000000): hl_col = Theme.multAlpha(accent, 0.28)
                cur_col = self.color(cur_key) or accent
                ep_raw = min(1.0, max(0.0, (now - self.sel_t0) / 220.0)); hp_raw = min(1.0, max(0.0, (now - self.sel_t0) / 250.0))
                ep = float(CubicBezierInterpolator.EASE_OUT_QUINT.getInterpolation(ep_raw))
                hp = float(CubicBezierInterpolator.EASE_OUT_QUINT.getInterpolation(hp_raw))
                if ep_raw < 1.0 or hp_raw < 1.0: need_anim = True
                drawn = []
                if self.anim_rects is not None and len(self.anim_rects) == len(rects):
                    k = 1.0 - math.exp(-dt / 28.0); nxt = []
                    for (cl, cr), r in zip(self.anim_rects, rects):
                        nl = cl + (r.left - cl) * k; nr = cr + (r.right - cr) * k
                        if abs(nl - r.left) > 0.5 or abs(nr - r.right) > 0.5: need_anim = True
                        else: nl, nr = r.left, r.right
                        nxt.append((nl, nr)); drawn.append(RectF(nl, r.top, nr, r.bottom))
                    self.anim_rects = nxt
                else: self.anim_rects = [(r.left, r.right) for r in rects]; drawn = rects
                cr_pad = float(dp(3)); sel_path = Path()
                for r in drawn:
                    if ep < 1.0:
                        cx_r = (r.left + r.right) / 2.0; hw = (r.right - r.left) * (0.35 + 0.65 * ep) / 2.0
                        l_x, r_x = cx_r - hw, cx_r + hw
                    else: l_x, r_x = r.left, r.right
                    sel_path.addRect(l_x - cr_pad, r.top - dp(1), r_x + cr_pad, r.bottom + dp(1), Path.Direction.CW)
                hi = Paint(Paint.ANTI_ALIAS_FLAG); hi.setColor(jint(Theme.multAlpha(hl_col, ep)))
                hi.setPathEffect(CornerPathEffect(float(dp(6)))); canvas.drawPath(sel_path, hi)
                r0, rn = drawn[0], drawn[-1]; hs = float(dp(22)); cur = Paint(Paint.ANTI_ALIAS_FLAG); cur.setColor(jint(cur_col))
                sv = hp * (1.14 if self.drag_mode == "start" else 1.0); ev = hp * (1.14 if self.drag_mode == "end" else 1.0)
                canvas.save(); canvas.translate(r0.left - hs, r0.bottom); canvas.scale(sv, sv, hs / 2.0, hs / 2.0); sp_l = Path()
                sp_l.addCircle(hs / 2.0, hs / 2.0, hs / 2.0, Path.Direction.CCW)
                sp_l.addRect(hs / 2.0, 0.0, hs, hs / 2.0, Path.Direction.CCW); canvas.drawPath(sp_l, cur); canvas.restore()
                canvas.save(); canvas.translate(rn.right, rn.bottom); canvas.scale(ev, ev, hs / 2.0, hs / 2.0); sp_r = Path()
                sp_r.addCircle(hs / 2.0, hs / 2.0, hs / 2.0, Path.Direction.CCW)
                sp_r.addRect(0.0, 0.0, hs / 2.0, hs / 2.0, Path.Direction.CCW); canvas.drawPath(sp_r, cur); canvas.restore()
                self.handles = ((r0.left - hs / 2.0, r0.bottom + hs / 2.0), (rn.right + hs / 2.0, rn.bottom + hs / 2.0))
        elif self.sel_msg is not None:
            g = self.geom_map.get(self.sel_msg)
            if g is not None and g.bubble:
                mp_raw = min(1.0, max(0.0, (now - self.msg_t0) / 200.0))
                mp_p = float(CubicBezierInterpolator.EASE_OUT_QUINT.getInterpolation(mp_raw))
                if mp_raw < 1.0: need_anim = True
                mp = self.msg_path(g, s); tint = Paint(Paint.ANTI_ALIAS_FLAG)
                tint.setColor(jint(Theme.multAlpha(accent, 0.14 * mp_p))); canvas.drawPath(mp, tint)
                glow = Paint(Paint.ANTI_ALIAS_FLAG); glow.setStyle(Paint.Style.STROKE); glow.setStrokeJoin(Paint.Join.ROUND)
                glow.setStrokeCap(Paint.Cap.ROUND); glow.setStrokeWidth(float(dp(5.5)))
                glow.setColor(jint(Theme.multAlpha(accent, 0.28 * mp_p))); canvas.drawPath(mp, glow)
                outline = Paint(Paint.ANTI_ALIAS_FLAG); outline.setStyle(Paint.Style.STROKE); outline.setStrokeJoin(Paint.Join.ROUND)
                outline.setStrokeCap(Paint.Cap.ROUND); outline.setStrokeWidth(float(dp(2.2)))
                outline.setColor(jint(Theme.multAlpha(accent, mp_p))); canvas.drawPath(mp, outline)
        if need_anim: view.postInvalidateOnAnimation()
    def hide_popup(self, animated=True):
        pop = self.popup; self.popup = None; self.popup_layout = None; self.popup_anchor = None
        if pop is not None: safe(lambda: pop.dismiss(bool(animated)))
    def popup_coords(self, pw, ph):
        view, scroller, anchor = self.canvas_view, self.scroller, self.popup_anchor
        if view is None or scroller is None or anchor is None: return None
        ax, top, bot, extra_bot = anchor; vloc = jarray(jint)([0, 0]); sloc = jarray(jint)([0, 0]); view.getLocationInWindow(vloc)
        scroller.getLocationInWindow(sloc); top_w = vloc[1] + top; bot_w = vloc[1] + bot
        st, sb = sloc[1], sloc[1] + scroller.getHeight()
        if bot_w < st or top_w > sb: return None
        above = (top_w - ph - dp(4)) >= st; y = top_w - ph - dp(2) if above else min(sb - ph - dp(4), bot_w + extra_bot)
        x = max(sloc[0] + dp(4), min(sloc[0] + scroller.getWidth() - pw - dp(4), vloc[0] + ax - pw / 2.0))
        return int(round(x)), int(round(y)), above
    def sync_popup(self):
        if self.popup is None or self.popup_layout is None or not safe(self.popup.isShowing, False): return
        pw = self.popup_layout.getMeasuredWidth(); ph = self.popup_layout.getMeasuredHeight()
        if pw <= 0 or ph <= 0: return
        pos = self.popup_coords(pw, ph)
        if pos is None: self.hide_popup(True); return
        safe(lambda: self.popup.update(pos[0], pos[1], -1, -1))
    def msg_by_key(self, mkey):
        for m in self.msgs:
            if msg_key(m) == mkey: return m
        return None
    def can_edit_msg(self, g):
        if g is None: return False
        msg = self.msg_by_key(g.key)
        if msg is None: return False
        if g.action: return bool(g.lines)
        if safe(lambda: msg.type == MessageObject.TYPE_STORY or msg.isSticker() or msg.isRoundVideo(), False): return False
        if any(l.source != "reply" for l in g.lines): return True
        return msg.type in (MessageObject.TYPE_TEXT, MessageObject.TYPE_EMOJIS, MessageObject.TYPE_PHOTO,
                            MessageObject.TYPE_VIDEO, MessageObject.TYPE_GIF, MessageObject.TYPE_FILE,
                            MessageObject.TYPE_VOICE)
    def can_edit_reply(self, g):
        if g is None or g.action: return False
        if any(l.source == "reply" for l in g.lines): return True
        msg = self.msg_by_key(g.key)
        if msg is None: return False
        return bool(msg_reply_text_state(msg)[0] or getattr(msg, "replyMessageObject", None) is not None)
    def source_text_state(self, mkey, source):
        orig = self.msg_by_key(mkey)
        if source == "reply":
            r_edited = self.red.reply_edit(mkey)
            if r_edited is not None: return utf16(r_edited[0]), r_edited[1], False
            ru, r_ents, _, _ = msg_reply_text_state(orig); return ru, r_ents, False
        allow_empty = False
        if orig is not None and not is_action(orig):
            media = safe(lambda: MessageObject.getMedia(orig.messageOwner))
            allow_empty = (orig.type not in (MessageObject.TYPE_TEXT, MessageObject.TYPE_EMOJIS)
                           or (media is not None and not isinstance(media, TLRPC.TL_messageMediaEmpty)))
        edited = self.red.text_edit(mkey)
        if edited is not None and edited[0] == source: return utf16(edited[1]), edited[2], allow_empty
        if orig is None: return "", None, allow_empty
        if source == "action": return utf16(getattr(orig, "messageText", None) or ""), None, False
        owner = getattr(orig, "messageOwner", None); owner_u = utf16(getattr(owner, "message", None) or "")
        disp_u = utf16((orig.caption if source == "caption" else orig.messageText) or "")
        if owner_u == disp_u or not disp_u: return owner_u, getattr(owner, "entities", None), allow_empty
        return disp_u, None, allow_empty
    def open_text_editor(self, title, initial_text, allow_empty, has_reset, on_apply, on_reset, initial_entities=None, with_format=True):
        try:
            ctx = self.activity
            if ctx is None: return
            ink = self.color(Theme.key_dialogTextBlack); accent = self.color(Theme.key_windowBackgroundWhiteBlueText4)
            lcols = (
                self.color(Theme.key_dialogInputField),
                self.color(Theme.key_dialogInputFieldActivated),
                self.color(Theme.key_text_RedRegular),
            )
            wrap, edit, get_value = create_formatted_editor(
                ctx, self.provider, initial_text, "Введите текст...", ink, accent,
                initial_entities=initial_entities, multiline=True, allow_formatting=with_format,
                max_lines=6, line_colors=lcols,
            )
            wrap.setPadding(dp(20), dp(8), dp(20), dp(4)); edit.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 17.0)
            hint_txt = ("Выделите фрагмент (или примените ко всему тексту) · переносы строк поддерживаются"
                        if with_format else "Любое количество символов · переносы строк поддерживаются")
            hint = label(ctx, hint_txt, 11.5, self.color(Theme.key_dialogTextHint)); hint.setSingleLine(False)
            wrap.addView(hint, LayoutHelper.createLinear(-1, -2, 0, 8, 0, 0))
            dlg = AlertDialogBuilder(ctx, resources_provider=self.provider); dlg.set_title(title); dlg.set_view(wrap)
            def apply_click(_d, _w):
                val, ents, sig = get_value(); res = on_apply(val, ents, sig)
                if res is False: return
                safe(lambda: AndroidUtilities.hideKeyboard(edit)); dlg.dismiss()
            def cancel_click(_d, _w): safe(lambda: AndroidUtilities.hideKeyboard(edit)); dlg.dismiss()
            dlg.set_positive_button("Применить", apply_click); dlg.set_negative_button("Отмена", cancel_click)
            if has_reset and on_reset is not None:
                def reset_click(_d, _w): safe(lambda: AndroidUtilities.hideKeyboard(edit)); dlg.dismiss(); on_reset()
                dlg.set_neutral_button("Сбросить", reset_click); dlg.make_button_red(AlertDialogBuilder.BUTTON_NEUTRAL)
            _focus_edit_dialog(dlg, edit)
        except Exception as e:
            warn("text editor", traceback.format_exc()); BulletinHelper.show_error(f"Не удалось открыть редактор: {str(e)[:60]}")
    def _reload_clear(self): self.sel_text = self.sel_msg = self.anim_rects = None; self.load()
    def open_text_editor_span(self, mkey, source, start, end):
        base_u, base_ents, allow_empty = self.source_text_state(mkey, source); start = max(0, min(len(base_u), int(start)))
        end = max(start, min(len(base_u), int(end)))
        def on_apply(replacement, rep_ents, _sig):
            repl_u = utf16(replacement); new_full_u = base_u[:start] + repl_u + base_u[end:]; new_full = from_utf16(new_full_u)
            if not new_full and not allow_empty: BulletinHelper.show_error("Текст не может быть пустым"); return False
            outer_ents, _ = shift_entities(base_ents, start, end, len(repl_u))
            merged = normalize_entities(list(outer_ents or ()) + [
                clone_entity(e, start + int(getattr(e, "offset", 0) or 0), int(getattr(e, "length", 0) or 0))
                for e in (rep_ents or ())
            ], len(new_full_u))
            self.red.edit_span(mkey, source, start, end, replacement, new_full, entities=merged, sig=entity_signature(merged))
            self._reload_clear(); return True
        is_rep = source == "reply"
        on_reset = lambda: (self.red.drop_reply_edit(mkey) if is_rep else self.red.drop_text_edit(mkey)) and self._reload_clear()
        self.open_text_editor(
            "Изменить фрагмент ответа" if is_rep else "Изменить фрагмент",
            from_utf16(base_u[start:end]), True, mkey in (self.red.reply_edits if is_rep else self.red.text_edits),
            on_apply, on_reset, initial_entities=inner_entities(base_ents, start, end),
        )
    def _open_full_text_editor(self, mkey, source, is_reply):
        base_u, base_ents, allow_empty = self.source_text_state(mkey, source)
        def on_apply(new_text, new_ents, new_sig):
            if not new_text and not allow_empty: BulletinHelper.show_error("Введите текст"); return False
            if is_reply: self.red.set_reply_edit(mkey, new_text, entities=new_ents, sig=new_sig)
            else: self.red.set_text_edit(mkey, source, new_text, entities=new_ents, sig=new_sig)
            self._reload_clear(); return True
        on_reset = lambda: (self.red.drop_reply_edit(mkey) if is_reply else self.red.drop_text_edit(mkey)) and self._reload_clear()
        self.open_text_editor(
            "Изменить текст ответа" if is_reply else "Изменить текст",
            from_utf16(base_u), allow_empty, mkey in (self.red.reply_edits if is_reply else self.red.text_edits),
            on_apply, on_reset, initial_entities=base_ents,
        )
    def open_text_editor_reply(self, mkey): self._open_full_text_editor(mkey, "reply", True)
    def open_text_editor_msg(self, mkey):
        g, orig = self.geom_map.get(mkey), self.msg_by_key(mkey)
        body_lines = [l for l in g.lines if l.source != "reply"] if g is not None else []
        if g is not None and g.action: source = "action"
        elif body_lines: source = body_lines[0].source
        elif orig is not None and orig.type not in (MessageObject.TYPE_TEXT, MessageObject.TYPE_EMOJIS): source = "caption"
        else: source = "text"
        self._open_full_text_editor(mkey, source, False)
    def show_actions(self):
        self.hide_popup(False); view, scroller = self.canvas_view, self.scroller
        if view is None or scroller is None or self.busy or not safe(view.isAttachedToWindow, True): return
        s = self.scale; accent = self.color(Theme.key_featuredStickers_addButton)
        sub_ink = self.color(Theme.key_actionBarDefaultSubmenuItem); red_ink = self.color(Theme.key_text_RedRegular)
        style = self.plugin.prefs.choice("anonymize_style"); img_mode = self.plugin.prefs.choice("mask_image_mode")
        has_def = bool(self.plugin.mask_image_path()); img_ico = icon_res("msg_addphoto", "msg_photos", "msg_gallery")
        rnd_ico = icon_res("msg_media", "msg_gallery", "msg_photos"); edit_ico = icon_res("msg_edit"); actions = None
        if self.sel_text is not None and self.drag_mode is None:
            rects = self.sel_rects(s)
            if not rects: return
            is_hidden = self.sel_text[4]; edit_item = ("edit_text", "Изменить", edit_ico, sub_ink)
            rand_item = ("rand_text_img", "Р-медиа", rnd_ico, sub_ink)
            if style == 5 and img_mode == 1:
                if is_hidden:
                    actions = (
                        ("pick_text_img", "Медиа", img_ico, sub_ink),
                        rand_item,
                        edit_item,
                        ("unhide_text", "Показать", icon_res("msg_spoiler_off", "msg_photo_blur"), sub_ink),
                    )
                elif has_def:
                    actions = (
                        ("pick_text_img", "Медиа", img_ico, sub_ink),
                        rand_item,
                        ("hide_text", "Скрыть", style_icon(style), sub_ink),
                        edit_item,
                    )
                else: actions = (("pick_text_img", "Медиа", img_ico, sub_ink), rand_item, edit_item)
            elif is_hidden: actions = (("unhide_text", "Показать", icon_res("msg_spoiler_off", "msg_photo_blur"), sub_ink), edit_item,)
            else: actions = (("hide_text", "Скрыть", style_icon(style), sub_ink), edit_item,)
            sel_l = min(r.left for r in rects); sel_r = max(r.right for r in rects); sel_t = min(r.top for r in rects)
            sel_b = max(r.bottom for r in rects); self.popup_anchor = ((sel_l + sel_r) / 2.0, sel_t, sel_b, float(dp(24)))
        elif self.sel_msg is not None:
            g = self.geom_map.get(self.sel_msg)
            if g is None or not g.bubble: return
            is_hid = g.key in self.red.hidden_msgs; is_exc = g.key in self.red.excluded_msgs; can_edit = self.can_edit_msg(g)
            can_reply = self.can_edit_reply(g); has_sender = g.key in self.red.sender_edits
            has_rep_edit = g.key in self.red.reply_edits
            edit_msg_item = (("edit_msg", "Текст", edit_ico, sub_ink),) if can_edit else ()
            reply_item = ((
                "edit_reply",
                "Ответ ·" if has_rep_edit else "Ответ",
                icon_res("msg_reply", "msg_edit"),
                accent if has_rep_edit else sub_ink,
            ),) if can_reply else ()
            sender_item = ((
                "edit_sender",
                "Автор ·" if has_sender else "Автор",
                icon_res("msg_contacts_name", "msg_openprofile"),
                accent if has_sender else sub_ink,
            ),) if not g.action else ()
            excl_item = (
                "toggle_excl", "Вернуть" if is_exc else "Убрать",
                icon_res("msg_reset", "msg_edit") if is_exc else icon_res("msg_delete"),
                accent if is_exc else red_ink,
            )
            rand_msg_item = ("rand_msg_img", "Р-медиа", rnd_ico, sub_ink)
            if style == 5 and img_mode == 1:
                if is_hid:
                    actions = (
                        ("toggle_msg", "Показать", icon_res("msg_spoiler_off", "msg_photo_blur"), sub_ink),
                        ("pick_msg_img", "Медиа", img_ico, sub_ink),
                        rand_msg_item,
                    ) + edit_msg_item + reply_item + sender_item + (excl_item,)
                elif has_def:
                    actions = (
                        ("toggle_msg", "Скрыть", style_icon(style), sub_ink),
                        ("pick_msg_img", "Медиа", img_ico, sub_ink),
                        rand_msg_item,
                    ) + edit_msg_item + reply_item + sender_item + (excl_item,)
                else:
                    actions = (("pick_msg_img", "Медиа", img_ico, sub_ink), rand_msg_item) + edit_msg_item + reply_item + sender_item + (excl_item,)
            else:
                actions = (
                    ("toggle_msg", "Показать" if is_hid else "Скрыть",
                     icon_res("msg_spoiler_off", "msg_photo_blur") if is_hid else style_icon(style), sub_ink),
                ) + edit_msg_item + reply_item + sender_item + (excl_item,)
            br = RectF(g.bubble[0] * s, g.bubble[1] * s, g.bubble[2] * s, g.bubble[3] * s)
            self.popup_anchor = (br.centerX(), br.top, br.bottom, float(dp(6)))
        if not actions: return
        try:
            ctx = self.activity; pop_res = icon_res("popup_fixed_alert2", "popup_fixed_alert")
            layout = ActionBarPopupWindow.ActionBarPopupWindowLayout(ctx, pop_res, self.provider)
            layout.setBackgroundColor(self.color(Theme.key_actionBarDefaultSubmenuBackground))
            rows_items = ([actions] if len(actions) <= 3 else ([actions[:2], actions[2:]] if len(actions) == 4 else [actions[:3], actions[3:]]))
            multi_row = len(rows_items) > 1; sel_bg = alpha(self.color(Theme.key_listSelector), 0.22)
            pad_x = dp(10) if (len(actions) >= 3 or multi_row) else dp(14); txt_sz = 13 if (len(actions) >= 3 or multi_row) else 14
            grid = linear(ctx, vertical=True, gravity=Gravity.NO_GRAVITY)
            for r_idx, row_actions in enumerate(rows_items):
                if r_idx:
                    h_div = View(ctx); h_div.setBackgroundColor(alpha(self.ink, 0.12))
                    grid.addView(h_div, LayoutHelper.createLinear(-1, 1))
                row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
                for idx, (act, title, ico, col) in enumerate(row_actions):
                    if idx:
                        div = View(ctx); div.setBackgroundColor(alpha(self.ink, 0.12))
                        row.addView(div, LayoutHelper.createLinear(1, 20, Gravity.CENTER_VERTICAL))
                    btn = linear(ctx, gravity=Gravity.CENTER_VERTICAL); btn.setPadding(pad_x, dp(11), pad_x, dp(11))
                    btn.setBackground(Theme.createSelectorDrawable(sel_bg, 2)); btn.setClickable(True); btn.setFocusable(True)
                    if ico:
                        iv = ImageView(ctx); iv.setScaleType(ImageView.ScaleType.CENTER_INSIDE); iv.setImageResource(ico)
                        iv.setColorFilter(col)
                        btn.addView(iv, LayoutHelper.createLinear(18, 18, Gravity.CENTER_VERTICAL, 0, 0, 6 if (len(actions) >= 3 or multi_row) else 7, 0))
                    btn.addView(label(ctx, title, txt_sz, col, bold=True), LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL))
                    btn.setOnClickListener(OnClickListener(lambda v, act=act: self.run_action(act, v)))
                    row.addView(btn, LinearLayout.LayoutParams(0, -2, 1.0) if multi_row else LayoutHelper.createLinear(-2, -2))
                grid.addView(row, LayoutHelper.createLinear(-1 if multi_row else -2, -2))
            layout.addView(grid, LinearLayout.LayoutParams(-2, -2)); layout.measure(UNSPECIFIED, UNSPECIFIED)
            pw, ph = layout.getMeasuredWidth(), layout.getMeasuredHeight(); pos = self.popup_coords(pw, ph)
            if pos is None: return
            layout.setShownFromBottom(pos[2]); popup = ActionBarPopupWindow(layout, -2, -2); popup.setAnimationEnabled(True)
            safe(lambda: popup.setAnimationStyle(R.style.PopupContextAnimation)); popup.setOutsideTouchable(False)
            popup.setFocusable(False); popup.showAtLocation(view, Gravity.TOP | Gravity.LEFT, pos[0], pos[1]); popup.startAnimation()
            self.popup = popup; self.popup_layout = layout
        except Exception as e: warn("actions popup", e)
    def hit_text(self, bx, by):
        for g in self.geoms:
            if g.key in self.red.excluded_msgs or g.key in self.red.hidden_msgs: continue
            for line in g.lines:
                if line.top - dp(4) <= by <= line.bottom + dp(4):
                    x_min, x_max = min(line.xs), max(line.xs)
                    if x_min - dp(8) <= bx <= x_max + dp(8) and line.text:
                        best_i, best_d = 0, 1e9
                        for i in range(len(line.text)):
                            mid = (line.xs[i] + line.xs[i + 1]) / 2.0; d = abs(bx - mid)
                            if d < best_d: best_d, best_i = d, i
                        return g, line, line.start + best_i
        return None
    def hit_bubble(self, bx, by):
        for g in self.geoms:
            if g.bubble and g.bubble[0] - dp(4) <= bx <= g.bubble[2] + dp(4) and g.bubble[1] - dp(4) <= by <= g.bubble[3] + dp(4): return g
        return None
    def nearest_offset(self, g, source, bx, by):
        lines = [l for l in g.lines if l.source == source]
        if not lines: return None
        best, best_dy = lines[0], 1e9
        for l in lines:
            dy = 0.0 if l.top <= by <= l.bottom else min(abs(by - l.top), abs(by - l.bottom))
            if dy < best_dy: best_dy, best = dy, l
        best_i, best_dx = 0, 1e9
        for i, x in enumerate(best.xs):
            if 0 < i < len(best.text) and 0xDC00 <= ord(best.text[i]) <= 0xDFFF: continue
            dx = abs(bx - x)
            if dx < best_dx: best_dx, best_i = dx, i
        return best.start + best_i
    def run_action(self, act, view):
        haptic(view); self.hide_popup(True); style = self.plugin.prefs.choice("anonymize_style")
        img_mode = self.plugin.prefs.choice("mask_image_mode")
        if act == "hide_text" and self.sel_text is not None:
            mkey, source, start, end, _ = self.sel_text; self.sel_text = None; self.anim_rects = None
            if style == 5 and img_mode == 0 and not self.plugin.mask_image_path():
                if self.canvas_view is not None: self.canvas_view.invalidate()
                self.plugin.pick_mask_image(lambda _p: not self.closed and (
                    self.red.add_span(mkey, source, start, end),
                    self.fx_panel and self.fx_panel.sync(),
                    self.sync_ui(),
                    self.rebuild(),
                ))
                return
            self.red.add_span(mkey, source, start, end)
        elif act in ("pick_text_img", "rand_text_img") and self.sel_text is not None:
            mkey, source, start, end, _ = self.sel_text; self.sel_text = None; self.anim_rects = None
            if self.canvas_view is not None: self.canvas_view.invalidate()
            picker = self.plugin.pick_custom_mask_image if act == "pick_text_img" else self._pick_random_media_one
            picker(lambda path: not self.closed and (
                self.red.add_span(mkey, source, start, end, img_path=path),
                self.sync_ui(),
                self.rebuild(),
            ))
            return
        elif act == "edit_text" and self.sel_text is not None:
            mkey, source, start, end, _ = self.sel_text; self.open_text_editor_span(mkey, source, start, end); return
        elif act == "edit_msg" and self.sel_msg is not None: self.open_text_editor_msg(self.sel_msg); return
        elif act == "edit_reply" and self.sel_msg is not None: self.open_text_editor_reply(self.sel_msg); return
        elif act == "edit_sender" and self.sel_msg is not None: self.open_sender_picker(self.sel_msg); return
        elif act == "unhide_text" and self.sel_text is not None:
            mkey, source, start, end, _ = self.sel_text; self.red.drop_span(mkey, source, start, end); self.sel_text = None
            self.anim_rects = None
        elif act == "toggle_msg" and self.sel_msg is not None:
            mkey = self.sel_msg; self.sel_msg = None
            if mkey not in self.red.hidden_msgs and style == 5 and img_mode == 0 and not self.plugin.mask_image_path():
                if self.canvas_view is not None: self.canvas_view.invalidate()
                self.plugin.pick_mask_image(lambda _p: not self.closed and (
                    self.red.toggle_hidden(mkey),
                    self.fx_panel and self.fx_panel.sync(),
                    self.sync_ui(),
                    self.rebuild(),
                ))
                return
            self.red.toggle_hidden(mkey)
        elif act == "pick_msg_img" and self.sel_msg is not None:
            mkey = self.sel_msg; self.sel_msg = None
            if self.canvas_view is not None: self.canvas_view.invalidate()
            self.plugin.pick_custom_mask_image(lambda path: not self.closed and (
                self.red.set_msg_image(mkey, path),
                self.sync_ui(),
                self.rebuild(),
            ))
            return
        elif act == "rand_msg_img" and self.sel_msg is not None:
            mkey = self.sel_msg; self.sel_msg = None
            if self.canvas_view is not None: self.canvas_view.invalidate()
            self._pick_random_media_one(lambda path: not self.closed and (self.red.set_msg_image(mkey, path), self.sync_ui(), self.rebuild(),))
            return
        elif act == "toggle_excl" and self.sel_msg is not None:
            res = self.red.toggle_excluded(self.sel_msg, max(1, len(self.geoms)))
            if res is None: BulletinHelper.show_error("Нельзя убрать последнее сообщение")
            self.sel_msg = None
        self.sync_ui(); self.rebuild()
    def open_sender_picker(self, mkey):
        cur = self.red.sender_edit(mkey); cur_query = ""; cur_sub = ""
        if cur is not None:
            kind, pid, cname, cobj = cur
            cur_query = f"-100{pid}" if kind == "channel" else (f"-{pid}" if kind == "chat" else str(pid))
            cur_sub = peer_subtext(kind, pid, cname, cobj)
        account = self.chat.getCurrentAccount()
        def apply_obj(obj, raw_q):
            if self.closed or obj is None: return
            info = peer_kind_and_id(obj)
            if info is None: return BulletinHelper.show_error("Некорректный объект")
            kind, pid = info; self.plugin.cache_peer(account, kind, pid, obj)
            self.red.set_sender(mkey, kind, pid, peer_title(obj), obj); self.sync_ui(); self.load()
            toast(f"Автор: {peer_title(obj)}", "msg_contacts_name")
        def reset_sender():
            if self.closed: return
            if self.red.drop_sender(mkey): self.sync_ui(); self.load(); toast("Автор сброшен", "msg_reset")
        self.plugin.open_peer_picker(
            self.activity, self.provider, "Автор сообщения", account,
            current_query=cur_query, current_sub=cur_sub, sheet=self.sheet,
            on_picked=apply_obj, on_reset=reset_sender if cur is not None else None,
        )
    def on_long_press(self, token, x, y):
        view = self.canvas_view
        if view is None or token != self.lp_token or self.drag_mode is not None: return
        bg = self.hit_bubble(x / self.scale, y / self.scale)
        if bg is None: return
        self.lp_fired = True; self.sel_text = None; self.anim_rects = None; self.sel_msg = bg.key
        self.msg_t0 = int(SystemClock.uptimeMillis()); haptic(view); self.show_actions(); view.postInvalidateOnAnimation()
    def on_touch(self, event):
        view = self.canvas_view
        if view is None or self.disp_bmp is None or self.busy: return False
        action = event.getActionMasked(); x, y = float(event.getX()), float(event.getY())
        if action == MotionEvent.ACTION_DOWN:
            self.down_pos = (x, y); self.drag_mode = None; self.last_off = None; self.lp_fired = False
            self.lp_token += 1
            if self.handles is not None and self.sel_text is not None:
                (sx, sy), (ex, ey) = self.handles; ds, de = math.hypot(x - sx, y - sy), math.hypot(x - ex, y - ey)
                limit = float(dp(30))
                if min(ds, de) <= limit:
                    self.drag_mode = "start" if ds <= de else "end"; self.disallow(view, True); self.hide_popup(True); haptic(view)
                    view.postInvalidateOnAnimation(); return True
            token = self.lp_token; run_on_ui_thread(lambda: self.on_long_press(token, x, y), 380)
            if self.scroller is not None and (self.scroller.canScrollVertically(1) or self.scroller.canScrollVertically(-1)):
                parent = safe(self.scroller.getParent)
                if parent is not None: safe(lambda: parent.requestDisallowInterceptTouchEvent(True))
            return True
        if action == MotionEvent.ACTION_MOVE:
            if self.down_pos is not None and math.hypot(x - self.down_pos[0], y - self.down_pos[1]) > dp(10): self.lp_token += 1
            if self.drag_mode is not None and self.sel_text is not None:
                mkey, source, start, end, is_hidden = self.sel_text; g = self.geom_map.get(mkey)
                if g is not None:
                    hs = float(dp(22)); sample_x = x + hs * 0.35 if self.drag_mode == "start" else x - hs * 0.35
                    sample_y = y - hs * 0.85; off = self.nearest_offset(g, source, sample_x / self.scale, sample_y / self.scale)
                    if off is not None and off != self.last_off:
                        self.last_off = off
                        if self.drag_mode == "start":
                            if off < end: start = off
                            elif off > end: start, end = end, off; self.drag_mode = "end"
                        else:
                            if off > start: end = off
                            elif off < start: start, end = off, start; self.drag_mode = "start"
                        if end > start:
                            if (start, end) != (self.sel_text[2], self.sel_text[3]): haptic(view)
                            self.sel_text = (mkey, source, start, end, False); view.postInvalidateOnAnimation()
                return True
            return False
        if action == MotionEvent.ACTION_UP:
            self.lp_token += 1
            if self.lp_fired: self.lp_fired = False; return True
            if self.drag_mode is not None:
                self.drag_mode = None; self.disallow(view, False); self.show_actions(); view.postInvalidateOnAnimation()
                return True
            if self.down_pos is not None and math.hypot(x - self.down_pos[0], y - self.down_pos[1]) <= dp(12):
                bx, by = x / self.scale, y / self.scale; hit = self.hit_text(bx, by)
                if hit is not None:
                    g, line, pos = hit; existing = self.red.find_span(g.key, line.source, pos)
                    if existing is not None: self.sel_text = (g.key, line.source, existing[0], existing[1], True)
                    else:
                        ws, we = word_bounds(line.text, pos - line.start)
                        self.sel_text = (g.key, line.source, line.start + ws, line.start + we, False)
                    self.sel_msg = None; self.sel_t0 = int(SystemClock.uptimeMillis()); self.anim_rects = None; haptic(view)
                    self.show_actions(); view.postInvalidateOnAnimation(); return True
                bg = self.hit_bubble(bx, by)
                if bg is not None:
                    self.sel_text = None; self.anim_rects = None; self.sel_msg = None if self.sel_msg == bg.key else bg.key
                    haptic(view)
                    if self.sel_msg is not None:
                        self.msg_t0 = int(SystemClock.uptimeMillis()); self.show_actions(); view.postInvalidateOnAnimation()
                    else: self.hide_popup(True); view.invalidate()
                    return True
                if self.sel_text is not None or self.sel_msg is not None:
                    self.sel_text = None; self.sel_msg = None; self.anim_rects = None; self.hide_popup(True)
                    view.invalidate()
                return True
            return False
        if action == MotionEvent.ACTION_CANCEL:
            self.lp_token += 1; self.lp_fired = False; self.drag_mode = None; self.disallow(view, False)
            view.invalidate(); return False
        return False
    def _pick_chaos_step_dialog(self, on_done=None):
        cur = self.plugin.prefs.num("auto_mask_step", 3, 1, 20)
        opts = [(n, f"Каждое {n}-е слово" if n > 1 else "Каждое слово (1)", ("msg_edit",)) for n in (1, 2, 3, 4, 5, 7, 10)]
        opts.append(("custom", f"Своё число (сейчас {cur})", ("msg_edit",)))
        def picked(val):
            if val == "custom":
                def apply_n(txt):
                    s = txt.strip()
                    if not s.isdigit() or not (1 <= int(s) <= 20): BulletinHelper.show_error("Введите число от 1 до 20"); return
                    self.plugin.set_setting("auto_mask_step", int(s))
                    if on_done is not None: on_done()
                self.plugin._prompt_text(self.activity, self.provider, "Через сколько слов (1–20)", str(cur), apply_n); return
            self.plugin.set_setting("auto_mask_step", int(val))
            if on_done is not None: on_done()
        show_choice_dialog(self.activity, self.provider, "Шаг слов (Фулл хаос)", opts, picked)
    def open_auto_mask_dialog(self, view=None):
        if view is not None: haptic(view)
        if self.closed or self.busy: return
        self.hide_popup(True); prefs = self.plugin.prefs; mode = prefs.choice("auto_mask_mode")
        step = prefs.num("auto_mask_step", 3, 1, 20); source = prefs.choice("auto_mask_source")
        web_mode = prefs.choice("auto_mask_web_mode")
        cat = str(self.plugin.get_setting("auto_mask_web_category", "shitpost, cursed, hmmm") or "").strip()
        col = self.plugin.active_collection(); cols = self.plugin.get_collections()
        n_words = len(pick_auto_mask_targets(self.geoms, self.red, mode=mode, chaos_step=step))
        mode_desc = AUTO_MASK_MODES[mode] + (f" ({step} сл.)" if mode == 1 else "")
        src_desc = (col["name"] if col else "нет коллекций") if source == 0 else (f"сайты: {cat or 'shitpost'}" if web_mode == 0 else "сайты: хаос")
        options = [
            ("run", f"Запустить ({n_words} сл.) · {src_desc}", ("msg_photos", "msg_gallery")),
            ("mode", f"Режим: {mode_desc}", ("msg_photo_text_regular",)),
            ("source", f"Источник: {AUTO_MASK_SOURCES[source]}", ("msg_gallery",)),
            ("collections", f"Мои коллекции ({len(cols)})", ("msg_addphoto",)),
            ("web", "Настроить сайты (категория / хаос)", ("msg_search",)),
        ]
        if mode == 1: options.insert(2, ("step", f"Через сколько слов: {step}", ("msg_edit",)))
        def chosen(act):
            if act == "run": self.run_auto_mask()
            elif act == "mode":
                show_choice_dialog(
                    self.activity, self.provider, "Режим авто-замазки",
                    [(0, "С логикой (по грамматике и смыслу)", ("msg_photo_text_regular",)),
                     (1, f"Фулл хаос (через каждые N слов)", ("msg_media",))],
                    lambda m: (self.plugin.set_setting("auto_mask_mode", int(m)),
                               self._pick_chaos_step_dialog(self.open_auto_mask_dialog) if int(m) == 1 else self.open_auto_mask_dialog()),
                )
            elif act == "step": self._pick_chaos_step_dialog(self.open_auto_mask_dialog)
            elif act == "source":
                show_choice_dialog(
                    self.activity, self.provider, "Откуда брать картинки",
                    [(0, "Свои коллекции", ("msg_addphoto",)),
                     (1, "Абсолютный рандом с сайтов (API)", ("msg_search",))],
                    lambda s: (self.plugin.set_setting("auto_mask_source", int(s)), self.open_auto_mask_dialog()),
                )
            elif act == "collections":
                self.plugin.open_collections_manager(activity=self.activity, provider=self.provider, on_done=self.open_auto_mask_dialog)
            elif act == "web":
                self.plugin.open_web_auto_config_dialog(activity=self.activity, provider=self.provider, on_done=self.open_auto_mask_dialog)
        show_choice_dialog(self.activity, self.provider, "Авто-замазка", options, chosen)
    def _fetch_auto_mask_pool(self, count, err_msg, on_pool):
        prefs = self.plugin.prefs; source = prefs.choice("auto_mask_source"); web_mode = prefs.choice("auto_mask_web_mode")
        cat = str(self.plugin.get_setting("auto_mask_web_category", "shitpost, cursed, hmmm") or "").strip() if web_mode == 0 else ""
        flt = prefs.flag("auto_mask_web_filter", True); med = prefs.choice("auto_mask_web_media")
        if source == 0:
            col = self.plugin.active_collection()
            pool = [p for p in (col.get("items") or ()) if p and os.path.exists(p)] if col else []
            if not pool:
                BulletinHelper.show_error("Коллекция пуста — добавьте картинки")
                self.plugin.open_collections_manager(activity=self.activity, provider=self.provider); return
            on_pool(pool); return
        self.busy = True; self.sync_ui(); token = self.gen
        def fetch_task():
            pool = err = None
            try: pool = self.plugin.fetch_web_random_batch(category=cat, count=count, filter_text=flt, media_filter=med)
            except Exception as e: err = str(e); warn("auto web fetch", traceback.format_exc())
            def finish_ui():
                if self.closed or token != self.gen: return
                self.busy = False
                if pool: on_pool(pool)
                else: self.sync_ui(); BulletinHelper.show_error(err or err_msg)
            run_on_ui_thread(finish_ui)
        background(fetch_task, err_msg)
    def run_auto_mask(self, view=None):
        if view is not None: haptic(view)
        if self.closed or self.busy or not self.geoms: return
        prefs = self.plugin.prefs
        targets = pick_auto_mask_targets(self.geoms, self.red, mode=prefs.choice("auto_mask_mode"), chaos_step=prefs.num("auto_mask_step", 3, 1, 20))
        if not targets: BulletinHelper.show_error("Нет слов для авто-замазки"); return
        def apply_pool(pool):
            if self.closed or not pool: return
            for mkey in {t[0] for t in targets}: self.red.clear_source_spans(mkey, "text"); self.red.clear_source_spans(mkey, "caption")
            unique = list(dict.fromkeys(pool)); deck = []; last_pick = None
            for mkey, src, s, e in targets:
                if not deck:
                    deck = list(unique); random.shuffle(deck)
                    if len(deck) > 1 and deck[0] == last_pick: deck[0], deck[-1] = deck[-1], deck[0]
                img_p = deck.pop(0); last_pick = img_p; self.red.add_span(mkey, src, s, e, img_path=img_p)
            self.plugin.set_setting("anonymize_style", 5); self.plugin.set_setting("mask_image_mode", 1); self.sync_ui()
            self.rebuild(); toast(f"Авто-замазка: {len(targets)}", "tab_gallery")
        self._fetch_auto_mask_pool(min(max(6, len(targets)), 24), "Не удалось загрузить картинки с сайтов", apply_pool)
    def _pick_random_media_one(self, on_ready):
        if self.closed or self.busy: return
        self._fetch_auto_mask_pool(1, "Не удалось подобрать картинку", lambda pool: on_ready(random.choice(pool)))

def show_sheet_error(sheet, provider, text):
    if sheet is not None and safe(sheet.isShowing, False):
        cont = safe(sheet.getContainer)
        if cont is not None:
            ok = safe(lambda: (BulletinFactory.of(cont, provider).createErrorBulletin(text).show(), True), False)
            if ok: return
            res = getattr(R.raw, "error", 0)
            if res:
                ok = safe(lambda: (BulletinFactory.of(cont, provider).createSimpleBulletin(res, text).show(), True), False)
                if ok: return
    BulletinHelper.show_error(text)

def show_sheet_info(sheet, provider, text, icon_name="contact_check"):
    if sheet is not None and safe(sheet.isShowing, False):
        cont = safe(sheet.getContainer)
        if cont is not None:
            res = getattr(R.raw, icon_name, 0) or getattr(R.raw, "done", 0)
            if res:
                ok = safe(lambda: (BulletinFactory.of(cont, provider).createSimpleBulletin(res, text).show(), True), False)
                if ok: return
            ok = safe(lambda: (BulletinFactory.of(cont, provider).createSuccessBulletin(text).show(), True), False)
            if ok: return
    toast(text, icon_name)

def show_choice_dialog(ctx, provider, title, options, on_pick):
    try:
        dlg = AlertDialogBuilder(ctx, resources_provider=provider); dlg.set_title(title); labels = [lbl for _, lbl, _ in options]
        icons = [icon_res(*ico) for _, _, ico in options]
        dlg.set_items(labels, lambda d, idx: (d.dismiss(), on_pick(options[idx][0])), icons=icons if all(icons) else None)
        dlg.set_negative_button("Отмена"); dlg.show()
    except Exception as e: warn("choice dialog", e)
FORMAT_TOOLBAR_ITEMS = (
    ("bold", "Ж"),
    ("italic", "К"),
    ("underline", "Ч"),
    ("strike", "S"),
    ("spoiler", "Спойлер"),
    ("quote", "Цитата"),
    ("quote_collapsed", "Цитата ▾"),
    ("code", "Моно"),
    ("pre", "Код"),
    ("text_url", "Ссылка"),
    ("clear", "Сброс"),
)

def create_formatted_editor(ctx, provider, initial_text, hint, ink, accent, initial_entities=None,
                            multiline=True, allow_formatting=True, max_lines=6, on_error=None, line_colors=None):
    surface = alpha(ink, 0.08 if AndroidUtilities.isDarkColor(ink) else 0.09)
    wrap = linear(ctx, vertical=True, gravity=Gravity.NO_GRAVITY); tracked = []
    def _visual_spans(kind, extra=None):
        if kind == "bold": return (StyleSpan(Typeface.BOLD),)
        if kind == "italic": return (StyleSpan(Typeface.ITALIC),)
        if kind == "underline": return (UnderlineSpan(),)
        if kind == "strike": return (StrikethroughSpan(),)
        if kind == "code": return (TypefaceSpan("monospace"), BackgroundColorSpan(alpha(ink, 0.14)))
        if kind == "pre": return (TypefaceSpan("monospace"), BackgroundColorSpan(alpha(accent, 0.16)))
        if kind == "spoiler": return (BackgroundColorSpan(alpha(ink, 0.30)), ForegroundColorSpan(alpha(ink, 0.55)))
        if kind == "quote": return (BackgroundColorSpan(alpha(accent, 0.15)), ForegroundColorSpan(accent))
        if kind == "quote_collapsed": return (BackgroundColorSpan(alpha(accent, 0.28)), ForegroundColorSpan(accent))
        if kind == "text_url": return (UnderlineSpan(), ForegroundColorSpan(accent))
        return ()
    def _attach(editable, kind, extra, s, e):
        if editable is None or not hasattr(editable, "setSpan"): return
        max_len = int(editable.length()); s, e = max(0, min(max_len, int(s))), max(0, min(max_len, int(e)))
        if e <= s: return
        if kind is None:
            anchor = clone_entity(extra, s, e - s)
            if safe(lambda: (editable.setSpan(anchor, jint(s), jint(e), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE), True), False):
                if int(safe(lambda: editable.getSpanStart(anchor), -1)) >= 0: tracked.append([None, extra, (anchor,), anchor])
            return
        vspans = _visual_spans(kind, extra)
        if not vspans: return
        for sp in vspans: safe(lambda x=sp: editable.setSpan(x, jint(s), jint(e), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE))
        tracked.append([kind, extra, vspans, vspans[0]])
    def _carve(editable, a, b, kinds=None):
        kept = []
        for entry in tracked:
            t_kind, t_extra, spans, anchor = entry
            if kinds is not None and t_kind not in kinds: kept.append(entry); continue
            if kinds is None and t_kind is None: kept.append(entry); continue
            sp_s = int(safe(lambda an=anchor: editable.getSpanStart(an), -1))
            sp_e = int(safe(lambda an=anchor: editable.getSpanEnd(an), -1))
            if sp_s < 0 or sp_e <= sp_s or sp_e <= a or sp_s >= b: kept.append(entry); continue
            for sp in spans: safe(lambda x=sp: editable.removeSpan(x))
            if sp_s < a:
                vspans = _visual_spans(t_kind, t_extra)
                if vspans:
                    for sp in vspans: safe(lambda x=sp: editable.setSpan(x, jint(sp_s), jint(a), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE))
                    kept.append([t_kind, t_extra, vspans, vspans[0]])
            if sp_e > b:
                vspans = _visual_spans(t_kind, t_extra)
                if vspans:
                    for sp in vspans: safe(lambda x=sp: editable.setSpan(x, jint(b), jint(sp_e), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE))
                    kept.append([t_kind, t_extra, vspans, vspans[0]])
        tracked[:] = kept
    def _covered(editable, a, b, kind):
        for t_kind, _, _, anchor in tracked:
            if t_kind == kind:
                sp_s = int(safe(lambda an=anchor: editable.getSpanStart(an), -1))
                sp_e = int(safe(lambda an=anchor: editable.getSpanEnd(an), -1))
                if 0 <= sp_s <= a and b <= sp_e and sp_e > sp_s: return True
        return False
    edit = EditTextBoldCursor(ctx); edit.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 16.5); edit.setText(str(initial_text or ""))
    edit.setTextColor(ink); edit.setHintColor(alpha(ink, 0.45)); edit.setHintText(hint); edit.setCursorColor(accent)
    edit.setCursorSize(dp(20)); edit.setCursorWidth(1.5)
    if line_colors is not None: edit.setLineColors(line_colors[0], line_colors[1], line_colors[2])
    else:
        c_idle = tcolor(Theme.key_dialogInputField, provider); c_act = tcolor(Theme.key_dialogInputFieldActivated, provider)
        c_err = tcolor(Theme.key_text_RedRegular, provider); edit.setLineColors(c_idle, c_act, c_err)
    if multiline:
        edit.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES)
        edit.setMaxLines(max_lines); edit.setVerticalScrollBarEnabled(True)
    else: edit.setSingleLine(True)
    edit.setFocusable(True); edit.setFocusableInTouchMode(True)
    editable_init = edit.getText()
    if initial_entities and editable_init is not None and hasattr(editable_init, "setSpan"):
        for ent in _iter_entities(initial_entities):
            es = int(getattr(ent, "offset", 0) or 0); el = int(getattr(ent, "length", 0) or 0)
            if el > 0: ek, ex = entity_kind_and_extra(ent); _attach(editable_init, ek, ex, es, es + el)
    safe(lambda: edit.setSelection(edit.length()))
    if allow_formatting:
        tb_scroll = HorizontalScrollView(ctx); tb_scroll.setHorizontalScrollBarEnabled(False)
        tb_scroll.setOverScrollMode(View.OVER_SCROLL_NEVER); tb_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        def _prompt_link_url(a, b, cur_url=""):
            u_wrap = linear(ctx, vertical=True); u_wrap.setPadding(dp(20), dp(8), dp(20), dp(4)); u_edit = EditTextBoldCursor(ctx)
            u_edit.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 15.0); u_edit.setText(cur_url); u_edit.setHintText("https://...")
            u_edit.setTextColor(ink); u_edit.setHintColor(alpha(ink, 0.45)); u_edit.setSingleLine(True)
            u_wrap.addView(u_edit, LayoutHelper.createLinear(-1, -2)); u_dlg = AlertDialogBuilder(ctx, resources_provider=provider)
            u_dlg.set_title("Ссылка"); u_dlg.set_view(u_wrap)
            def save_url(_d, _w):
                val = str(u_edit.getText() or "").strip(); ed = edit.getText()
                if ed is not None and hasattr(ed, "setSpan"):
                    _carve(ed, a, b, kinds={"text_url"})
                    if val: _attach(ed, "text_url", val, a, b)
                safe(lambda: AndroidUtilities.hideKeyboard(u_edit)); _d.dismiss()
            u_dlg.set_positive_button("Применить", save_url)
            if cur_url:
                def clear_url(_d, _w):
                    ed = edit.getText()
                    if ed is not None and hasattr(ed, "setSpan"): _carve(ed, a, b, kinds={"text_url"})
                    safe(lambda: AndroidUtilities.hideKeyboard(u_edit)); _d.dismiss()
                u_dlg.set_neutral_button("Убрать", clear_url)
            u_dlg.set_negative_button("Отмена", lambda d, _w: (safe(lambda: AndroidUtilities.hideKeyboard(u_edit)), d.dismiss()))
            u_dlg.show()
        def apply_style(kind):
            ed = edit.getText()
            if ed is None or not hasattr(ed, "setSpan"): return
            total = int(ed.length())
            if total <= 0:
                if on_error is not None: on_error("Сначала введите текст")
                else: BulletinHelper.show_error("Сначала введите текст")
                return
            s0 = int(safe(edit.getSelectionStart, 0) or 0); e0 = int(safe(edit.getSelectionEnd, 0) or 0)
            a, b = min(s0, e0), max(s0, e0)
            if a == b: a, b = 0, total
            a, b = max(0, min(total, a)), max(0, min(total, b))
            if b <= a: return
            if kind == "clear": _carve(ed, a, b, kinds=None)
            elif kind == "text_url":
                cur_url = ""
                for t_k, t_ex, _, anchor in tracked:
                    if t_k == "text_url":
                        sp_s = int(safe(lambda an=anchor: ed.getSpanStart(an), -1))
                        sp_e = int(safe(lambda an=anchor: ed.getSpanEnd(an), -1))
                        if sp_s < b and sp_e > a: cur_url = str(t_ex or ""); break
                _prompt_link_url(a, b, cur_url); return
            elif _covered(ed, a, b, kind): _carve(ed, a, b, kinds={kind})
            else:
                if kind in ("quote", "quote_collapsed"): _carve(ed, a, b, kinds={"quote", "quote_collapsed"})
                elif kind in ("code", "pre"): _carve(ed, a, b, kinds={"code", "pre"})
                _attach(ed, kind, None, a, b)
            safe(lambda: edit.setSelection(jint(a), jint(b)))
        for idx, (fkind, flbl) in enumerate(FORMAT_TOOLBAR_ITEMS):
            btn = label(ctx, flbl, 12.5, ink if fkind != "clear" else alpha(ink, 0.72), bold=(fkind in ("bold", "quote_collapsed")))
            btn.setPadding(dp(10), dp(7), dp(10), dp(7))
            btn.setBackground(pressable(alpha(accent, 0.16) if fkind == "quote_collapsed" else surface, 10, alpha(accent, 0.25)))
            btn.setFocusable(False); btn.setFocusableInTouchMode(False); btn.setClickable(True)
            btn.setOnClickListener(OnClickListener(lambda _v, k=fkind: apply_style(k))); lp = LinearLayout.LayoutParams(-2, -2)
            if idx: lp.leftMargin = dp(6)
            tb_row.addView(btn, lp)
        tb_scroll.addView(tb_row, LayoutHelper.createFrame(-2, -2))
        wrap.addView(tb_scroll, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 10))
    wrap.addView(edit, LayoutHelper.createLinear(-1, -2))
    def get_value():
        raw_txt = edit.getText(); val = str(raw_txt) if raw_txt is not None else ""
        if not allow_formatting: ents = normalize_entities(initial_entities, len(utf16(val))); return val, ents, entity_signature(ents)
        if raw_txt is None or not hasattr(raw_txt, "getSpanStart"): return val, [], ()
        records = []
        for t_kind, t_extra, _, anchor in tracked:
            sp_s = int(safe(lambda an=anchor: raw_txt.getSpanStart(an), -1))
            sp_e = int(safe(lambda an=anchor: raw_txt.getSpanEnd(an), -1))
            if sp_s >= 0 and sp_e > sp_s: records.append((t_kind, t_extra, sp_s, sp_e))
        return (val, *extract_entities_from_spans(records, len(utf16(val))))
    return wrap, edit, get_value

