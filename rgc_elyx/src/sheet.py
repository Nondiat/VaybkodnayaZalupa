from src.env import (ANIM_MAX_MS, AlertDialogBuilder, AndroidUtilities, ArrayList, Bitmap, BmpRef, BottomSheet, BulletinFactory, BulletinHelper, ButtonWithCounterView, CUSTOM_DIALOG_AVATAR_REQUEST, Canvas, Color, CubicBezierInterpolator, DecelerateInterpolator, EXACTLY, FrameLayout, Gravity, HorizontalScrollView, ImageView, LayoutHelper, LinearLayout, MediaController, MessagesController, OnClickListener, PLUGINS_QUEUE, PREVIEW_SHARE, Paint, PhotoViewer, PorterDuff, PorterDuffXfermode, R, RadialProgressView, Rect, Runnable, ScaleStateListAnimator, ScrollView, SeekBarView, SimpleNamespace, TOGGLES, TextUtils, Theme, UNSPECIFIED, UniversalView, UniversalViewDelegate, VIDEO_FPS, View, WindowManager, _to_int, alpha, cap_preview, checker, dp, encode_bitmap, haptic, icon_res, jint, jlong, label, linear, mask_key, new_bitmap, os, plural, pressable, round_bitmap, rounded, run_on_queue, run_on_ui_thread, safe, set_private_field, size_text, tcolor, threading, time, toast, traceback, warn)
from src.proxies import (Dismiss, GlobalLayout, Hold, HoldSeek, SheetDelegate, Slider)
from src.redactions import (Redactions, msg_key)
from src.masks import (scale_anim_slots)
from src.anim import (AnimCursor, _plan_duration_fps, detect_media_kind, draw_anim_slots, make_scaled_anim_plan, recycle_anim_plan_overlays, render_plan_bitmap_at)
from src.peers import (peer_title)
from src.dialog_chrome import (DialogChromeConfig, GROUP_STATUS_PRESETS, PM_STATUS_PRESETS, open_dialog_crop_picker)
from src.redact_pane import (RedactPane, show_choice_dialog, show_sheet_error)
from src.custom_dialog import (CustomDialogBuilder)

class Sheet:
    def __init__(self, plugin, chat, msgs, reply_to, open_redact=False, on_close=None, custom_builder=None, dialog_mode=False):
        self.plugin, self.chat, self.msgs, self.reply_to = plugin, chat, msgs, reply_to; self.orig_msgs = list(msgs or [])
        self.open_redact_on_show = open_redact; self.on_close_cb = on_close; self.custom_builder = custom_builder; self.custom_tab = 0
        self.dialog_cfg = (custom_builder.dialog_cfg if custom_builder is not None
                           else DialogChromeConfig(enabled=bool(dialog_mode)).init_from_chat(chat))
        self.tab_buttons = (); self.mode_switch_btns = (); self.dialog_bar = None; self.dialog_bar_btns = ()
        self.content_box = None; self.header_box = None; self.header_title = None
        self.tabs_box = None; self.builder_holder = None; self.builder_box = None; self.export_box = None
        self.custom_chip = None; self.preview_anim_bar = None; self.mode_pill = None; self.frame_pill = None
        self.anim_chip = None; self.frame_chip = None; self.frame_ms = 0; self.slot_frames = {}
        self.empty_hint = None; self._custom_render_gen = 0; self.redactions = Redactions(); self.activity = chat.getParentActivity()
        self.provider = chat.getResourceProvider(); self.account = chat.getCurrentAccount(); self.dialog_id = chat.getDialogId()
        self.data = self.sheet = self.bitmap = self.checker_bmp = None
        self.view_ref = self.full_ref = self.encode_job = self.dims = None; self.anim_plan = self.anim_ref = self.anim_stop = None
        self.anim_gen = 0; self.deck = self.page_wrap = self.main_page = self.redact = self.sheet_delegate = None
        self.image = self.spinner = self.meta = self.viewport = self.zoom = self.redact_btn = self.retry = None
        self.redact_chip = None; self.send = self.actions_box = self.hold = self.page_hold = self._layout_cb = None
        self.preview_path = None; self.busy = bool(self.msgs); self.closing = False; self.preloaded = False
        self.opening = self.dirty = self.failed = self.retry_shown = False; self.last_error = None; self.gen = 0; self.toggles = {}
        self.applied = self.toggle_state(); self.applied_mask = self.plugin.prefs.mask_state()
        self.ink = self.color(Theme.key_dialogTextBlack)
        self.surface = alpha(self.ink, 0.05 if AndroidUtilities.isDarkColor(self.ink) else 0.08)
    def active_dialog_cfg(self):
        return self.dialog_cfg if (self.dialog_cfg is not None and self.dialog_cfg.enabled) else None
    def _sheet_title(self):
        is_dlg = bool(self.dialog_cfg is not None and self.dialog_cfg.enabled)
        if self.custom_builder is not None:
            if is_dlg: return "Кастом диалог" if self.custom_tab == 0 else "Экспорт диалога"
            return "Кастом цитата" if self.custom_tab == 0 else "Экспорт цитаты"
        return "Скриншот диалога" if is_dlg else "Цитата"
    def toggle_dialog_mode(self, enabled, view=None):
        if self.busy or self.dialog_cfg is None or bool(enabled) == bool(self.dialog_cfg.enabled): return
        if view is not None: haptic(view)
        self.dialog_cfg.enabled = bool(enabled)
        if self.custom_builder is not None:
            self.custom_builder.refresh_chrome_card()
            self._sync_custom_scroll_height()
        if self.msgs: self.start_render()
        else: self.sync()
    def open_dialog_crop(self):
        if self.busy or self.sheet is None or self.dialog_cfg is None: return
        if not self.msgs: return show_sheet_error(self.sheet, self.provider, "Добавьте хотя бы одно сообщение")
        dlg = AlertDialogBuilder(self.activity, AlertDialogBuilder.ALERT_TYPE_SPINNER, resources_provider=self.provider)
        dlg.set_title("Подготовка ленты..."); dlg.show()
        msgs, chat, snap = list(self.msgs), self.chat, self.redactions.copy()
        need_p, dcfg = not self.preloaded, self.dialog_cfg
        def task():
            feed = err = None
            try:
                raw_feed = self.plugin.render_dialog_feed(msgs, chat, redactions=snap, need_preload=need_p, dialog_cfg=dcfg)
                if raw_feed is None: err = "Не удалось построить ленту"
                else:
                    feed = cap_preview(raw_feed, limit=1280)
                    if feed is not raw_feed: safe(raw_feed.recycle)
            except Exception as e:
                warn("dialog crop feed", traceback.format_exc()); err = str(e)[:80]
            def show_ui():
                safe(dlg.dismiss)
                if self.sheet is None:
                    if feed is not None: safe(feed.recycle)
                    return
                if err or feed is None: return show_sheet_error(self.sheet, self.provider, err or "Ошибка ленты")
                parts = self.custom_builder.participants if self.custom_builder is not None else None
                def on_apply(mode, ct, cb):
                    self.dialog_cfg.frame_mode = mode; self.dialog_cfg.crop_top = float(ct); self.dialog_cfg.crop_bottom = float(cb)
                    if self.custom_builder is not None: self.custom_builder.refresh_chrome_card()
                    self.start_render()
                open_dialog_crop_picker(self.activity, self.provider, feed, self.dialog_cfg, parts, self.chat, on_apply=on_apply)
            run_on_ui_thread(show_ui)
        run_on_queue(task, PLUGINS_QUEUE)
    def open_dialog_chrome_quick_menu(self):
        if self.dialog_cfg is None: return
        if self.custom_builder is not None:
            options = (
                ("hdr", "Шапка (ЛС/Группа, имя, статус, аватар)", ("msg_edit",)),
                ("pin", "Закреплённое сообщение (#N)", ("msg_pin",)),
                ("draft", "Нижняя панель, черновик и блюр", ("msg_discussion", "msg_edit")),
                ("crop", "Настроить границы скриншота...", ("msg_photo_crop", "msg_screencast")),
            )
            def chosen(act):
                if act == "hdr": self.custom_builder.open_header_editor()
                elif act == "pin": self.custom_builder.open_pin_editor()
                elif act == "draft": self.custom_builder.open_draft_editor()
                elif act == "crop": self.open_dialog_crop()
            return show_choice_dialog(self.activity, self.provider, "Настройки диалога", options, chosen)
        cfg = self.dialog_cfg; is_grp = (cfg.chat_type == "group")
        cur_t = cfg.effective_title(None, self.chat); cur_s = cfg.effective_status(None, self.chat)
        pin_s = (f"Вкл (#{cfg.pin_index}/{cfg.pin_count})" if cfg.pin_enabled else "Выкл")
        options = [
            ("type", f"Тип: {'Группа → ЛС' if is_grp else 'ЛС → Группа'}", ("msg_groups" if is_grp else "msg_contacts_name",)),
            ("title", f"Название: {cur_t[:26]}", ("msg_edit",)),
            ("status", f"Статус: {(cur_s or 'скрыт')[:26]}", ("msg_contacts_time",)),
            ("avatar", "Аватар шапки", ("msg_photos",)),
            ("pin", f"Закреплённое сообщение: {pin_s}", ("msg_pin",)),
            ("draft", f"Черновик: {(cfg.draft_text or 'пусто')[:24]}", ("msg_discussion", "msg_edit")),
            ("panel", f"Панель ввода: {cfg.panel_label()} → {'Классика' if cfg.panel_style == 'floating' else 'Плавающая'}", ("msg_photos",)),
            ("blur", f"Блюр шапки и панели: {cfg.blur_label()}", ("msg_photo_blur", "msg_edit")),
        ]
        def apply_rerender():
            if self.msgs: self.start_render()
            else: self.sync()
        def chosen(act):
            if act == "type":
                cfg.chat_type = "pm" if is_grp else "group"
                if not cfg.status_manual: cfg.status = ""
                apply_rerender()
            elif act == "title":
                self.plugin._prompt_text(
                    self.activity, self.provider, "Название в шапке", cur_t,
                    lambda v: (setattr(cfg, "title", v), setattr(cfg, "title_manual", bool(v)), apply_rerender()),
                )
            elif act == "status":
                presets = GROUP_STATUS_PRESETS if cfg.chat_type == "group" else PM_STATUS_PRESETS
                s_opts = [(f"p:{i}", txt, ("msg_contacts_time",)) for i, txt in enumerate(presets)]
                s_opts += [("custom", "Ввести свой текст...", ("msg_edit",)), ("hide", "Скрыть статус", ("msg_delete",))]
                def on_s(sa):
                    if sa == "custom":
                        self.plugin._prompt_text(
                            self.activity, self.provider, "Статус в шапке", cur_s,
                            lambda v: (setattr(cfg, "status", v), setattr(cfg, "status_manual", True), apply_rerender()),
                        )
                    elif sa == "hide":
                        cfg.status = ""; cfg.status_manual = True; apply_rerender()
                    elif sa.startswith("p:"):
                        idx = _to_int(sa.split(":", 1)[1], 0)
                        if cfg.chat_type == "group" and idx == 0: cfg.status = ""; cfg.status_manual = False
                        else: cfg.status = presets[idx]; cfg.status_manual = True
                        apply_rerender()
                show_choice_dialog(self.activity, self.provider, "Статус в шапке", s_opts, on_s)
            elif act == "avatar":
                av_opts = (
                    ("tg", "Выбрать профиль / чат Telegram", ("msg_contacts_name",)),
                    ("gallery", "Выбрать фото из галереи", ("msg_photos",)),
                    ("auto", "Авто (как у текущего чата)", ("msg_reset", "msg_edit")),
                )
                def on_av(aa):
                    if aa == "tg":
                        self.plugin.open_peer_picker(
                            self.activity, self.provider, "Аватар шапки", self.account, sheet=self.sheet,
                            on_picked=lambda o, _q: (setattr(cfg, "avatar_peer", o), setattr(cfg, "avatar_path", ""),
                                                     setattr(cfg, "avatar_manual", True), run_on_ui_thread(apply_rerender)),
                        )
                    elif aa == "gallery":
                        self.plugin.refs["custom_dialog_avatar_cb"] = lambda path: (
                            setattr(cfg, "avatar_path", path), setattr(cfg, "avatar_peer", None),
                            setattr(cfg, "avatar_manual", True), run_on_ui_thread(apply_rerender))
                        self.plugin.open_image_picker(CUSTOM_DIALOG_AVATAR_REQUEST, allow_video=False)
                    elif aa == "auto":
                        cfg.avatar_path = ""; cfg.avatar_peer = None; cfg.avatar_manual = False
                        cfg.init_from_chat(self.chat); apply_rerender()
                show_choice_dialog(self.activity, self.provider, "Аватар шапки", av_opts, on_av)
            elif act == "pin":
                p_opts = [
                    ("toggle", "Выключить закреп" if cfg.pin_enabled else "Включить закреп", ("msg_pin",)),
                    ("text", f"Текст: {(cfg.pin_text or 'не задан')[:26]}", ("msg_edit",)),
                    ("count", f"Количество закрепов: {cfg.pin_count} (#{cfg.pin_index})", ("msg_list", "msg_pin")),
                ]
                if cfg.pin_count >= 2:
                    p_opts.append(("index", f"Порядковый номер: #{cfg.pin_index}", ("msg_contacts_time", "msg_pin")))
                def on_p(pa):
                    if pa == "toggle":
                        cfg.pin_enabled = not cfg.pin_enabled
                        if cfg.pin_enabled and not cfg.pin_text and self.msgs:
                            raw = str(getattr(getattr(self.msgs[-1], "messageOwner", None), "message", "") or "").strip()
                            cfg.pin_text = raw or "Сообщение"
                        apply_rerender()
                    elif pa == "text":
                        self.plugin._prompt_text(
                            self.activity, self.provider, "Текст закреплённого сообщения", cfg.pin_text,
                            lambda v: (setattr(cfg, "pin_text", v), setattr(cfg, "pin_thumb_path", ""), setattr(cfg, "pin_enabled", True), apply_rerender()),
                        )
                    elif pa == "count":
                        self.plugin._prompt_text(
                            self.activity, self.provider, "Количество закрепов (1–99)", str(cfg.pin_count),
                            lambda v: (cfg.set_pin_count(_to_int(v, 1)), setattr(cfg, "pin_enabled", True), apply_rerender()),
                        )
                    elif pa == "index":
                        self.plugin._prompt_text(
                            self.activity, self.provider, f"Номер закрепа (1–{cfg.pin_count})", str(cfg.pin_index),
                            lambda v: (setattr(cfg, "pin_index", max(1, min(cfg.pin_count, _to_int(v, cfg.pin_count)))),
                                       setattr(cfg, "pin_enabled", True), apply_rerender()),
                        )
                show_choice_dialog(self.activity, self.provider, "Закреплённое сообщение", p_opts, on_p)
            elif act == "draft":
                self.plugin._prompt_text(
                    self.activity, self.provider, "Черновик в нижней панели", cfg.draft_text,
                    lambda v: (setattr(cfg, "draft_text", v), apply_rerender()),
                )
            elif act == "panel":
                cfg.panel_style = "classic" if cfg.panel_style == "floating" else "floating"
                apply_rerender()
            elif act == "blur":
                cfg.blur_mode = {"auto": "on", "on": "off", "off": "auto"}.get(cfg.blur_mode, "auto")
                apply_rerender()
        show_choice_dialog(self.activity, self.provider, "Настройки диалога", options, chosen)
    def color(self, key): return tcolor(key, self.provider)
    def ripple(self, fill, radius): return pressable(fill, radius, alpha(self.color(Theme.key_listSelector), 0.2))
    def notify(self, text, icon):
        res = getattr(R.raw, icon, 0)
        if self.sheet is not None and res and self.sheet.isShowing():
            try: return BulletinFactory.of(self.sheet.getContainer(), self.provider).createSimpleBulletin(res, text).show()
            except Exception as e: warn("sheet bulletin", e)
        toast(text, icon)
    def dismiss(self):
        self.closing = True; self.stop_anim_preview(restore=False)
        if self.sheet is not None: safe(self.sheet.dismiss)
    def can_dismiss(self):
        if self.closing or self.redact is None: return True
        if self.redact.initial: return True
        self.close_redact(None); return False
    def _sheet_metrics(self):
        disp_h = _to_int(safe(lambda: AndroidUtilities.displaySize.y, 0), 0) or dp(780)
        status_h = _to_int(safe(lambda: AndroidUtilities.statusBarHeight, 0), 0) or dp(28)
        usable_h = max(dp(460), disp_h - status_h - dp(24)); sheet_h = max(dp(380), int(usable_h * 0.67))
        return disp_h, usable_h, sheet_h
    def show(self):
        try:
            sheet = BottomSheet(self.activity, bool(self.custom_builder is not None), self.provider)
            fill = self.color(Theme.key_dialogBackground); sheet.setBackgroundColor(fill); sheet.fixNavigationBar(fill)
            sheet.setOnHideListener(Dismiss(self.on_hide))
            if self.custom_builder is not None:
                safe(lambda: sheet.setCanDismissWithSwipe(False)); win = safe(sheet.getWindow)
                if win is not None: safe(lambda: win.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE))
            self.sheet_delegate = SheetDelegate(self.can_dismiss); safe(lambda: sheet.setDelegate(self.sheet_delegate))
            self.sheet = sheet; self.plugin.active_sheet = self
            if self.custom_builder is not None: self.custom_builder.attach_sheet(self)
            sheet.setCustomView(self.build())
            if self.custom_builder is not None: self.custom_builder.refresh_all()
            if self.open_redact_on_show and self.msgs:
                self.open_redact_on_show = False; started = self.open_redact(initial=True, defer_load=True); sheet.show()
                if started and self.redact is not None: self.redact.load()
                else: self.start_render()
            else:
                self.open_redact_on_show = False; sheet.show()
                if self.msgs: self.start_render()
                else: self.busy = False; self.sync()
        except Exception: self.on_hide(); raise
    def stop_anim_preview(self, restore=True):
        self.anim_gen += 1; ev = self.anim_stop; self.anim_stop = None
        if ev is not None: ev.set()
        if restore and self.image is not None and self.bitmap is not None and not safe(self.bitmap.isRecycled, True):
            safe(lambda: self.image.setImageBitmap(self.bitmap))
    def release_anim_plan(self):
        self.stop_anim_preview(restore=False)
        old_plan, self.anim_plan = self.anim_plan, None
        ref, self.anim_ref = self.anim_ref, None
        if ref is not None: ref.release()
        if old_plan is not None:
            run_on_ui_thread(lambda p=old_plan: recycle_anim_plan_overlays(p), 300)
    def start_anim_preview(self, plan, plan_ref):
        self.stop_anim_preview(restore=False)
        if plan is None or not plan.slots or self.sheet is None: return
        if plan_ref.retain() is None: return
        self.anim_gen += 1; token = self.anim_gen; stop_ev = threading.Event(); self.anim_stop = stop_ev
        def loop():
            bw, bh = plan.base_bmp.getWidth(), plan.base_bmp.getHeight(); scale = min(1.0, 540.0 / float(max(1, bw, bh)))
            pw = max(1, int(round(bw * scale))); ph = max(1, int(round(bh * scale)))
            slots = scale_anim_slots(plan.slots, pw / float(max(1, bw)), ph / float(max(1, bh))); opt = plan.opt
            dur_ms, fps = _plan_duration_fps(plan, self.plugin.load_mask_info, ANIM_MAX_MS, 15); fps = min(fps, 15); step_s = 1.0 / fps
            base_scaled = new_bitmap(pw, ph); ring = [new_bitmap(pw, ph), new_bitmap(pw, ph), new_bitmap(pw, ph)]; cursors = {}
            try:
                bp = Paint(Paint.ANTI_ALIAS_FLAG); bp.setFilterBitmap(True)
                Canvas(base_scaled).drawBitmap(plan.base_bmp, Rect(0, 0, bw, bh), Rect(0, 0, pw, ph), bp)
                for s in slots:
                    if s.media_path not in cursors: cursors[s.media_path] = AnimCursor(s.media_path, max_side=480)
                copy_paint = Paint(); copy_paint.setXfermode(PorterDuffXfermode(PorterDuff.Mode.SRC))
                base_eff = getattr(plan, "eff_scale", None)
                wm_scale = (pw / float(max(1, bw))) * (base_eff if base_eff is not None else (1.0 if opt.sticker else opt.scale))
                corner_px = int(dp(opt.corner) * wm_scale) if (not opt.sticker and opt.corner > 0 and opt.fmt.name != "JPEG") else 0
                idx = 0; t0 = time.monotonic()
                while not stop_ev.is_set() and self.sheet is not None and self.anim_gen == token:
                    t_ms = int((time.monotonic() - t0) * 1000.0) % max(1, dur_ms); buf = ring[idx % 3]; c = Canvas(buf)
                    c.drawBitmap(base_scaled, 0.0, 0.0, copy_paint); draw_anim_slots(c, buf, slots, cursors, t_ms, opt)
                    opt.watermark.draw(c, buf, self.chat, plan.count, wm_scale)
                    if corner_px > 0:
                        rb = round_bitmap(buf, corner_px)
                        if rb is not buf: c.drawBitmap(rb, 0.0, 0.0, copy_paint); safe(rb.recycle)
                    def post_frame(b=buf, tok=token):
                        if self.sheet is None or self.anim_gen != tok or self.image is None or stop_ev.is_set(): return
                        if not safe(b.isRecycled, True): self.image.setImageBitmap(b)
                    run_on_ui_thread(post_frame); idx += 1; stop_ev.wait(step_s)
            except Exception as e: warn("anim preview", e)
            finally:
                for cur in cursors.values(): safe(cur.close)
                safe(base_scaled.recycle); plan_ref.release()
                run_on_ui_thread(lambda r=ring: [safe(b.recycle) for b in r if b is not self.bitmap], 250)
        threading.Thread(target=loop, daemon=True).start()
    def on_hide(self):
        self.gen += 1; self.release_anim_plan()
        if self.plugin.active_sheet is self: self.plugin.active_sheet = None
        if self.redact is not None: self.redact.destroy(); self.redact = None
        if self.image is not None: safe(lambda: self.image.setImageBitmap(None))
        if self.viewport is not None: safe(lambda: self.viewport.setBackground(None))
        if self._layout_cb is not None and self.page_wrap is not None:
            vto = safe(self.page_wrap.getViewTreeObserver)
            if vto is not None and safe(vto.isAlive, False): safe(lambda: vto.removeOnGlobalLayoutListener(self._layout_cb))
        self.deck = self.page_wrap = self.main_page = self.sheet_delegate = None
        self.image = self.sheet = self.viewport = self.zoom = self.redact_btn = self.retry = self.spinner = None
        self.redact_chip = self.custom_chip = self.anim_chip = self.frame_chip = None
        self.preview_anim_bar = self.mode_pill = self.frame_pill = None
        self.meta = self.send = self.actions_box = self.hold = self.page_hold = self._layout_cb = None; self.preview_path = None
        self.encode_job = None; self.data = None; self.dims = None; self.bitmap = None
        self.opening = False; self.toggles.clear()
        if self.view_ref is not None: self.view_ref.release(); self.view_ref = None
        if self.full_ref is not None: self.full_ref.release(); self.full_ref = None
        if self.checker_bmp is not None: self.checker_bmp.recycle(); self.checker_bmp = None
        if self.custom_builder is not None: safe(self.custom_builder.cleanup)
        self.tab_buttons = (); self.mode_switch_btns = (); self.dialog_bar = None; self.dialog_bar_btns = ()
        self.content_box = self.header_box = self.header_title = None
        self.tabs_box = self.builder_holder = self.builder_box = self.export_box = self.empty_hint = None
        cb, self.on_close_cb = self.on_close_cb, None
        if cb is not None: run_on_ui_thread(cb)
    def mark_preloaded(self): self.preloaded = True
    def has_animated_masks(self):
        if self.anim_plan is not None and bool(self.anim_plan.slots): return True
        prefs = self.plugin.prefs
        if prefs.choice("anonymize_style") != 5: return False
        cfg = prefs.mask_cfg(); def_anim = bool(cfg.image_path and self.plugin.is_animated_mask(cfg.image_path))
        if cfg.image_mode == 1:
            for m in self.msgs:
                mk = msg_key(m)
                if mk in self.redactions.excluded_msgs: continue
                if mk in self.redactions.hidden_msgs:
                    p = self.redactions.msg_image(mk) or (cfg.image_path if def_anim else "")
                    if p and self.plugin.is_animated_mask(p): return True
                else:
                    for src, s, e in self.redactions.spans.get(mk, ()):
                        p = self.redactions.span_image(mk, src, s, e) or (cfg.image_path if def_anim else "")
                        if p and self.plugin.is_animated_mask(p): return True
            if def_anim and (prefs.flag("anonymize_nickname") or prefs.flag("anonymize_avatar") or prefs.flag("anonymize_usernames")):
                return True
            return False
        if not def_anim: return False
        has_visible_red = any(
            mk not in self.redactions.excluded_msgs and (mk in self.redactions.hidden_msgs or bool(self.redactions.spans.get(mk)))
            for mk in (msg_key(m) for m in self.msgs)
        )
        return has_visible_red or prefs.flag("anonymize_nickname") or prefs.flag("anonymize_avatar") or prefs.flag("anonymize_usernames")
    def use_anim_export(self): return self.has_animated_masks() and not self.plugin.prefs.flag("static_render")
    def _media_slots(self, plan=None):
        p = plan or self.anim_plan
        if p is None or not p.slots: return []
        return [s for s in p.slots if getattr(s, "is_media", False) and getattr(s, "slot_key", None) is not None]
    def _effective_frame_map(self): return dict(self.slot_frames) if self.slot_frames else None
    def _frame_badge_text(self):
        m_slots = self._media_slots()
        if len(m_slots) > 1:
            set_cnt = sum(1 for s in m_slots if self.slot_frames.get(s.slot_key, 0) > 0)
            return f"{set_cnt}/{len(m_slots)}" if set_cnt else f"{len(m_slots)} медиа"
        if m_slots: ms = self.slot_frames.get(m_slots[0].slot_key, self.frame_ms); return f"{ms / 1000.0:.1f}с"
        return f"{self.frame_ms / 1000.0:.1f}с"
    def _slot_label(self, idx, slot):
        sk = getattr(slot, "slot_key", None)
        msg = next((m for m in (self.msgs or ()) if msg_key(m) == sk), None) if sk is not None else None; name = ""
        if msg is not None:
            name = str(getattr(msg, "customName", None) or "").strip()
            if not name:
                fid = _to_int(safe(msg.getFromChatId, 0), 0)
                if fid > 0:
                    obj = safe(lambda s=fid: MessagesController.getInstance(jint(self.account)).getUser(jlong(s)))
                    name = peer_title(obj) if obj is not None else ""
                elif fid < 0:
                    obj = safe(lambda s=-fid: MessagesController.getInstance(jint(self.account)).getChat(jlong(s)))
                    name = peer_title(obj) if obj is not None else ""
                else:
                    obj = safe(self.chat.getCurrentUser) or safe(self.chat.getCurrentChat)
                    name = peer_title(obj) if obj is not None else ""
        if len(name) > 13: name = name[:12].rstrip() + "…"
        kind = None
        if msg is not None:
            if safe(msg.isRoundVideo, False): kind = "Кружок"
            elif safe(msg.isGif, False): kind = "GIF"
            elif safe(msg.isSticker, False): kind = "Стикер"
            elif safe(msg.isVideo, False): kind = "Видео"
        if kind is None:
            mk = detect_media_kind(slot.media_path)[0]; kind = {"tgs": "Стикер", "gif": "GIF", "video": "Видео"}.get(mk, "Медиа")
        return f"{idx + 1}. {name} · {kind}" if name else f"{idx + 1}. {kind}"
    def toggle_static_render(self, view=None):
        if self.busy: return
        if view is not None: haptic(view)
        new_static = not self.plugin.prefs.flag("static_render"); self.plugin.set_setting("static_render", new_static)
        if self.anim_plan is not None and self.anim_ref is not None:
            if not new_static:
                self.sync(); self.start_anim_preview(self.anim_plan, self.anim_ref)
                if self.meta is not None: self.meta.setText(self.meta_text())
            else: self.apply_static_frame(self.frame_ms, slot_frames=self.slot_frames)
        else: self.start_render()
    def apply_static_frame(self, t_ms=None, slot_frames=None):
        if t_ms is not None: self.frame_ms = max(0, int(t_ms))
        if slot_frames is not None: self.slot_frames = {k: max(0, int(v)) for k, v in slot_frames.items() if v is not None}
        if self.sheet is None: return
        plan, pref = self.anim_plan, self.anim_ref
        if plan is None or pref is None: return self.start_render()
        if pref.retain() is None: return self.start_render()
        self.gen += 1; token = self.gen; self.stop_anim_preview(restore=False); self.busy = True
        self.failed = False; self.last_error = None; self.sync(); f_ms = self.frame_ms
        f_map = self._effective_frame_map()
        def task():
            view_ref = full_ref = dims = error = None
            try:
                bmp = render_plan_bitmap_at(plan, self.chat, t_ms=f_ms, frame_map=f_map)
                if bmp is None: error = "пустой кадр"
                elif self.sheet is None or token != self.gen: safe(bmp.recycle); pref.release(); return
                else:
                    dims = (bmp.getWidth(), bmp.getHeight()); full_ref = BmpRef(bmp); vb = cap_preview(bmp)
                    if vb is bmp: full_ref.retain(); view_ref = full_ref
                    else: view_ref = BmpRef(vb)
            except Exception as e:
                if view_ref is not None: view_ref.release(); view_ref = None
                if full_ref is not None: full_ref.release(); full_ref = None
                warn("static frame", traceback.format_exc()); error = str(e)
            run_on_ui_thread(lambda: self.apply(view_ref, full_ref, plan.opt, dims, error, token, plan, pref))
        run_on_queue(task, PLUGINS_QUEUE)
    def open_frame_picker(self, focus_key=None, on_picked=None):
        plan, pref = self.anim_plan, self.anim_ref
        if self.sheet is None or plan is None or pref is None or not plan.slots:
            return BulletinHelper.show_error("Нет видео, GIF или аним. стикера")
        if pref.retain() is None: return
        ctx = self.activity
        preview_plan, owns_preview = make_scaled_anim_plan(plan, max_side=720)
        media_indices = [i for i, s in enumerate(plan.slots)
                         if getattr(s, "is_media", False) and getattr(s, "slot_key", None) is not None]
        if media_indices:
            targets = [
                (plan.slots[i].slot_key, self._slot_label(pos, plan.slots[i]), preview_plan.slots[i])
                for pos, i in enumerate(media_indices)
            ]
        else:
            targets = [(None, "Анимированный элемент", preview_plan.slots[0])]
        def _slot_dur_ms(mpath):
            info = safe(lambda: self.plugin.load_mask_info(mpath))
            d = int(getattr(info, "duration_ms", 0) or 0) if info is not None else 0
            if d <= 0:
                c_tmp = safe(lambda: AnimCursor(mpath, max_side=128))
                if c_tmp is not None: d = int(getattr(c_tmp, "total_ms", 0) or 0); safe(c_tmp.close)
            return max(200, d or 3000)
        durations = [_slot_dur_ms(s.media_path) for _, _, s in targets]; local_frames = dict(self.slot_frames)
        for i, (sk, _, _) in enumerate(targets):
            if sk is not None: local_frames[sk] = max(0, min(durations[i], int(local_frames.get(sk, self.frame_ms))))
        start_idx = 0
        if focus_key is not None:
            for i, (sk, _, _) in enumerate(targets):
                if sk == focus_key: start_idx = i; break
        active_idx = [start_idx]; cur_key0 = targets[start_idx][0]
        sel_ms = [local_frames[cur_key0] if cur_key0 is not None else max(0, min(durations[0], int(self.frame_ms)))]
        zoom_slot = [bool(focus_key is not None and len(targets) > 1)]
        cursors = {}; state_lock = threading.Lock(); req_lock = threading.Lock(); pending = [None]
        worker_active = [False]; closed = [False]; last_bmp = [None]
        strip_bmps = {}; strip_gen = [0]; strip_cells = []
        wrap = linear(ctx, vertical=True); wrap.setPadding(dp(18), dp(8), dp(18), dp(4))
        accent = self.color(Theme.key_featuredStickers_addButton); btn_ink = self.color(Theme.key_featuredStickers_buttonText)
        chip_views = []
        if len(targets) > 1:
            slot_scroll = HorizontalScrollView(ctx); slot_scroll.setHorizontalScrollBarEnabled(False)
            slot_scroll.setHorizontalFadingEdgeEnabled(True); slot_scroll.setFadingEdgeLength(dp(12))
            slot_scroll.setOverScrollMode(View.OVER_SCROLL_NEVER); slot_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
            for idx_s, (sk, t_lbl, _) in enumerate(targets):
                chip = linear(ctx, gravity=Gravity.CENTER_VERTICAL); chip.setPadding(dp(10), dp(5), dp(10), dp(5))
                chip.setMinimumHeight(dp(30)); cap_tv = label(ctx, "", 12, self.ink, bold=True)
                chip.addView(cap_tv, LayoutHelper.createLinear(-2, -2)); clp = LinearLayout.LayoutParams(-2, -2)
                if idx_s: clp.leftMargin = dp(6)
                slot_row.addView(chip, clp); chip_views.append((chip, cap_tv, sk, t_lbl))
            slot_scroll.addView(slot_row, LayoutHelper.createFrame(-2, -2))
            wrap.addView(slot_scroll, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 8))
        pv_box = FrameLayout(ctx); pv_box.setBackground(rounded(self.surface, 12)); pv_box.setClipToOutline(True)
        pv_iv = ImageView(ctx); pv_iv.setScaleType(ImageView.ScaleType.FIT_CENTER)
        if self.bitmap is not None and not safe(self.bitmap.isRecycled, True): safe(lambda: pv_iv.setImageBitmap(self.bitmap))
        pv_box.addView(pv_iv, LayoutHelper.createFrame(-1, -1, Gravity.CENTER))
        pv_spin = RadialProgressView(ctx, self.provider); pv_spin.setSize(dp(22)); pv_spin.setProgressColor(accent)
        pv_spin.setVisibility(View.VISIBLE)
        pv_box.addView(pv_spin, LayoutHelper.createFrame(28, 28, Gravity.CENTER))
        zoom_pill = linear(ctx, gravity=Gravity.CENTER_VERTICAL); zoom_pill.setPadding(dp(9), dp(4), dp(9), dp(4))
        zoom_pill.setBackground(pressable(Color.argb(0x96, 0, 0, 0), 12, Color.argb(0xC0, 0, 0, 0)))
        zoom_lbl = label(ctx, "🖼 Вся цитата" if zoom_slot[0] else "🔍 Крупно", 11, Color.WHITE, bold=True)
        zoom_pill.addView(zoom_lbl, LayoutHelper.createLinear(-2, -2))
        pv_box.addView(zoom_pill, LayoutHelper.createFrame(-2, -2, Gravity.TOP | Gravity.END, 0, 8, 8, 0))
        wrap.addView(pv_box, LayoutHelper.createLinear(-1, 210, 0, 0, 0, 8))
        strip_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        strip_fracs = (0.0, 0.2, 0.4, 0.6, 0.8, 0.98)
        for fi, frac in enumerate(strip_fracs):
            cell_f = FrameLayout(ctx); cell_f.setBackground(rounded(self.surface, 7)); cell_f.setClipToOutline(True)
            cell_f.setPadding(dp(2), dp(2), dp(2), dp(2))
            cell_iv = ImageView(ctx); cell_iv.setScaleType(ImageView.ScaleType.CENTER_CROP)
            cell_iv.setBackground(rounded(alpha(self.ink, 0.08), 5)); cell_iv.setClipToOutline(True)
            cell_f.addView(cell_iv, LayoutHelper.createFrame(-1, -1))
            cell_t = label(ctx, "", 9, Color.WHITE, bold=True); cell_t.setPadding(dp(3), dp(1), dp(3), dp(1))
            cell_t.setBackground(rounded(Color.argb(0x96, 0, 0, 0), 4))
            cell_f.addView(cell_t, LayoutHelper.createFrame(-2, -2, Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL, 0, 0, 0, 2))
            flp = LinearLayout.LayoutParams(0, dp(46), 1.0)
            if fi: flp.leftMargin = dp(4)
            strip_row.addView(cell_f, flp); strip_cells.append((cell_f, cell_iv, cell_t, frac))
        wrap.addView(strip_row, LayoutHelper.createLinear(-1, 46, 0, 0, 0, 8))
        t_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        pos_title = label(ctx, targets[start_idx][1] if len(targets) == 1 else "Позиция кадра", 13, self.ink, bold=True)
        pos_title.setMaxLines(1); pos_title.setEllipsize(TextUtils.TruncateAt.END)
        t_row.addView(pos_title, LinearLayout.LayoutParams(0, -2, 1.0)); time_lbl = label(ctx, "", 12.5, accent, bold=True)
        t_row.addView(time_lbl, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 8, 0, 0, 0))
        wrap.addView(t_row, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 4))
        seek = SeekBarView(ctx, self.provider); seek.setReportChanges(True)
        safe(lambda: seek.setColors(alpha(self.ink, 0.25), accent)); hold_seek = HoldSeek(); seek.setOnTouchListener(hold_seek)
        def sync_chips():
            ai = active_idx[0]
            for ci, (chip, cap_tv, sk, t_lbl) in enumerate(chip_views):
                ms_c = sel_ms[0] if ci == ai else local_frames.get(sk, 0); cap_tv.setText(f"{t_lbl} · {ms_c / 1000.0:.1f}с")
                is_on = (ci == ai); chip.setBackground(self.ripple(accent if is_on else self.surface, 15))
                cap_tv.setTextColor(btn_ink if is_on else alpha(self.ink, 0.80))
        def sync_strip_highlight():
            d_cur = max(1, durations[active_idx[0]])
            best_i = min(range(len(strip_cells)), key=lambda i: abs(sel_ms[0] - int(round(d_cur * strip_cells[i][3]))))
            for i, (cf, _, ct, frac) in enumerate(strip_cells):
                t_at = int(round(d_cur * frac))
                ct.setText(f"{t_at / 1000.0:.1f}с")
                cf.setBackground(rounded(accent if i == best_i else self.surface, 7))
        def sync_time_ui(update_seek=False):
            d_cur = max(1, durations[active_idx[0]]); time_lbl.setText(f"{sel_ms[0] / 1000.0:.2f}с / {d_cur / 1000.0:.2f}с")
            if update_seek: seek.setProgress(min(1.0, max(0.0, sel_ms[0] / float(d_cur))))
            zoom_lbl.setText("🖼 Вся цитата" if zoom_slot[0] else "🔍 Крупно")
            has_b = getattr(targets[active_idx[0]][2], "bounds", None) is not None
            zoom_pill.setVisibility(View.VISIBLE if has_b else View.GONE); sync_chips(); sync_strip_highlight()
        def load_filmstrip(slot_idx):
            strip_gen[0] += 1; tok = strip_gen[0]
            mpath = targets[slot_idx][2].media_path; d_est = durations[slot_idx]
            def _bg():
                cur_s = None
                try:
                    cur_s = AnimCursor(mpath, max_side=160)
                    real_dur = max(200, int(getattr(cur_s, "total_ms", 0) or d_est))
                    if abs(real_dur - durations[slot_idx]) > 150:
                        durations[slot_idx] = real_dur
                        def _upd_d(si=slot_idx, rd=real_dur):
                            if closed[0] or active_idx[0] != si: return
                            if sel_ms[0] > rd: sel_ms[0] = rd
                            sync_time_ui(update_seek=True)
                        run_on_ui_thread(_upd_d)
                    for fi, frac in enumerate(strip_fracs):
                        if closed[0] or strip_gen[0] != tok: return
                        t_at = int(round(real_dur * frac))
                        fb = cur_s.frame_at(t_at, clamp=True)
                        if fb is None or safe(fb.isRecycled, True): continue
                        cp = safe(lambda b=fb: b.copy(Bitmap.Config.ARGB_8888, False))
                        if cp is None: continue
                        def _set_cell(idx_f=fi, bmp_c=cp, t_tok=tok):
                            if closed[0] or strip_gen[0] != t_tok: safe(bmp_c.recycle); return
                            old = strip_bmps.get(idx_f); strip_bmps[idx_f] = bmp_c
                            safe(lambda: strip_cells[idx_f][1].setImageBitmap(bmp_c))
                            if old is not None and old is not bmp_c: safe(old.recycle)
                        run_on_ui_thread(_set_cell)
                except Exception as e: warn("filmstrip", e)
                finally:
                    if cur_s is not None: safe(cur_s.close)
            threading.Thread(target=_bg, daemon=True).start()
        def worker_loop():
            while True:
                with req_lock:
                    if closed[0] or pending[0] is None: worker_active[0] = False; return
                    idx_w, ms_w, fmap_w, zoom_w = pending[0]; pending[0] = None
                if closed[0]:
                    with req_lock: worker_active[0] = False
                    return
                disp_bmp = None
                with state_lock:
                    if closed[0]:
                        with req_lock: worker_active[0] = False
                        return
                    try:
                        raw_bmp = render_plan_bitmap_at(
                            preview_plan, self.chat, t_ms=ms_w, cursors=cursors,
                            frame_map=(fmap_w if targets[0][0] is not None else None),
                            max_cursor_side=480, skip_post=True,
                        )
                        mpath_w = targets[idx_w][2].media_path
                        cur_w = cursors.get(mpath_w)
                        if cur_w is not None and int(getattr(cur_w, "total_ms", 0) or 0) > 200:
                            rd = int(cur_w.total_ms)
                            if abs(rd - durations[idx_w]) > 150:
                                durations[idx_w] = rd
                                run_on_ui_thread(lambda si=idx_w: (not closed[0] and active_idx[0] == si and sync_time_ui(update_seek=True)))
                        if raw_bmp is not None:
                            slot_w = targets[idx_w][2]; b_w = getattr(slot_w, "bounds", None)
                            if zoom_w and b_w is not None:
                                rw, rh = raw_bmp.getWidth(), raw_bmp.getHeight(); pad = dp(18); x1 = max(0, int(b_w[0]) - pad)
                                y1 = max(0, int(b_w[1]) - pad); x2 = min(rw, int(b_w[2]) + pad); y2 = min(rh, int(b_w[3]) + pad)
                                cw, ch = max(1, x2 - x1), max(1, y2 - y1)
                                if cw < rw or ch < rh:
                                    cropped = Bitmap.createBitmap(raw_bmp, x1, y1, cw, ch)
                                    if cropped is not None and cropped is not raw_bmp: safe(raw_bmp.recycle); raw_bmp = cropped
                            disp_bmp = cap_preview(raw_bmp, limit=720)
                            if disp_bmp is not raw_bmp: safe(raw_bmp.recycle)
                    except Exception as e: warn("frame picker render", e); disp_bmp = None
                if disp_bmp is not None:
                    def show_ui(bmp_ref=disp_bmp):
                        if closed[0]: safe(bmp_ref.recycle); return
                        old_b = last_bmp[0]; last_bmp[0] = bmp_ref; safe(lambda: pv_iv.setImageBitmap(bmp_ref))
                        safe(lambda: pv_spin.setVisibility(View.GONE))
                        if old_b is not None and old_b is not bmp_ref: safe(old_b.recycle)
                    run_on_ui_thread(show_ui)
        def schedule_preview():
            if closed[0]: return
            ai = active_idx[0]; sk = targets[ai][0]
            if sk is not None: local_frames[sk] = sel_ms[0]
            snap = (ai, sel_ms[0], dict(local_frames), zoom_slot[0])
            with req_lock:
                pending[0] = snap
                if not worker_active[0]: worker_active[0] = True; threading.Thread(target=worker_loop, daemon=True).start()
        def set_time_ms(new_ms, update_seek=False):
            d_cur = max(1, durations[active_idx[0]]); clamped = max(0, min(d_cur, int(new_ms))); sel_ms[0] = clamped
            sk = targets[active_idx[0]][0]
            if sk is not None: local_frames[sk] = clamped
            sync_time_ui(update_seek=update_seek); schedule_preview()
        def select_slot(new_idx):
            old_sk = targets[active_idx[0]][0]
            if old_sk is not None: local_frames[old_sk] = sel_ms[0]
            active_idx[0] = new_idx; new_sk = targets[new_idx][0]; d_cur = durations[new_idx]
            sel_ms[0] = max(0, min(d_cur, int(local_frames.get(new_sk, self.frame_ms)))); sync_time_ui(update_seek=True)
            schedule_preview(); load_filmstrip(new_idx)
        def toggle_zoom(_v=None):
            if _v is not None: haptic(_v)
            zoom_slot[0] = not zoom_slot[0]; sync_time_ui(update_seek=False); schedule_preview()
        for ci, (chip, _, _, _) in enumerate(chip_views): self.clickable(chip, lambda _v, idx_c=ci: (haptic(_v), select_slot(idx_c)))
        for fi, (cf, _, _, frac) in enumerate(strip_cells):
            self.clickable(cf, lambda _v, fr=frac: (haptic(_v), set_time_ms(int(round(durations[active_idx[0]] * fr)), update_seek=True)))
        self.clickable(zoom_pill, toggle_zoom); pv_iv.setOnClickListener(OnClickListener(toggle_zoom))
        self.clickable(time_lbl, lambda _v: (haptic(_v), set_time_ms(0, update_seek=True)))
        steps = max(30, min(300, max(durations) // 33))
        delegate = Slider(
            lambda stop, prog: set_time_ms(int(round(durations[active_idx[0]] * prog)), update_seek=False),
            lambda: schedule_preview(),
            lambda: f"Кадр: {sel_ms[0] / 1000.0:.2f}с",
            steps,
        )
        seek.setDelegate(delegate); sync_time_ui(update_seek=True); wrap.addView(seek, LayoutHelper.createLinear(-1, 32, 0, 0, 0, 6))
        nudge_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        for idx_n, (n_lbl, delta) in enumerate((("-1с", -1000), ("-0.2с", -200), ("-50м", -50), ("0с", None), ("+50м", 50), ("+0.2с", 200), ("+1с", 1000))):
            btn = label(ctx, n_lbl, 11, self.ink, bold=True); btn.setGravity(Gravity.CENTER)
            btn.setPadding(dp(2), dp(6), dp(2), dp(6)); btn.setBackground(self.ripple(self.surface, 8))
            self.clickable(btn, lambda _v, d=delta: set_time_ms(0 if d is None else sel_ms[0] + d, update_seek=True))
            nlp = LinearLayout.LayoutParams(0, -2, 1.0)
            if idx_n: nlp.leftMargin = dp(4)
            nudge_row.addView(btn, nlp)
        wrap.addView(nudge_row, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 4))
        dlg = AlertDialogBuilder(ctx, resources_provider=self.provider)
        dlg.set_title("Выбор кадра" if len(targets) == 1 else "Выбор кадров по сообщениям"); dlg.set_view(wrap)
        def on_cleanup():
            if closed[0]: return
            closed[0] = True; strip_gen[0] += 1
            with req_lock: pending[0] = None
            safe(lambda: pv_iv.setImageBitmap(None))
            for _, civ, _, _ in strip_cells: safe(lambda v=civ: v.setImageBitmap(None))
            for b in list(strip_bmps.values()): safe(b.recycle)
            strip_bmps.clear()
            if last_bmp[0] is not None: safe(last_bmp[0].recycle); last_bmp[0] = None
            def _free_cursors():
                with state_lock:
                    for cur in cursors.values(): safe(cur.close)
                    cursors.clear()
                if owns_preview and preview_plan.base_bmp is not None: safe(preview_plan.base_bmp.recycle)
                pref.release()
            threading.Thread(target=_free_cursors, daemon=True).start()
        def on_ok(_d, _w):
            cur_k = targets[active_idx[0]][0]
            if cur_k is not None: local_frames[cur_k] = sel_ms[0]
            self.slot_frames = {k: max(0, int(v)) for k, v in local_frames.items()} if targets[0][0] is not None else {}
            first_k = targets[0][0]; chosen_ms = self.slot_frames.get(first_k, sel_ms[0]) if first_k is not None else sel_ms[0]
            self.frame_ms = chosen_ms; self.plugin.set_setting("static_render", True); _d.dismiss()
            self.apply_static_frame(chosen_ms, slot_frames=self.slot_frames)
            if self.custom_builder is not None: self.custom_builder.refresh_messages()
            on_cleanup()
            if on_picked is not None: on_picked(chosen_ms)
        def on_cancel(d, _w): d.dismiss(); on_cleanup()
        dismiss_listener = Dismiss(on_cleanup)
        wrap.setTag((dismiss_listener, hold_seek, delegate))
        dlg.set_positive_button("Применить", on_ok)
        dlg.set_negative_button("Отмена", on_cancel); shown = dlg.show()
        java_dlg = safe(dlg.get_dialog) or getattr(dlg, "_dialog", None) or getattr(dlg, "dialog", None) or shown
        if java_dlg is not None:
            if hasattr(java_dlg, "setOnDismissListener"): safe(lambda: java_dlg.setOnDismissListener(dismiss_listener))
            elif hasattr(java_dlg, "set_on_dismiss_listener"): safe(lambda: java_dlg.set_on_dismiss_listener(on_cleanup))
        schedule_preview(); load_filmstrip(start_idx)
    def show_choice_dialog(self, title, options, on_pick): show_choice_dialog(self.activity, self.provider, title, options, on_pick)
    def deliver_static(self, fn):
        f_map = self._effective_frame_map()
        if not self.plugin.prefs.flag("static_render") and (self.frame_ms > 0 or f_map) and self.anim_plan is not None:
            plan, pref = self.anim_plan, self.anim_ref
            if pref is not None and pref.retain() is not None:
                job = SimpleNamespace(done=threading.Event(), data=None, error=None)
                f_ms, chat, opt = self.frame_ms, self.chat, plan.opt
                def _enc():
                    bmp = None
                    try:
                        bmp = render_plan_bitmap_at(plan, chat, t_ms=f_ms, frame_map=f_map)
                        if bmp is not None: job.data = encode_bitmap(bmp, opt)
                        else: job.error = "пустой кадр"
                    except Exception as e: job.error = str(e)
                    finally:
                        if bmp is not None: safe(bmp.recycle)
                        pref.release(); job.done.set()
                threading.Thread(target=_enc, daemon=True).start(); self.deliver(None, job, fn); return
        self.deliver(self.data, self.encode_job, fn)
    def _deliver_frame_detached(self, msgs, chat, snap, preloaded, f_ms, f_map, data, job, fn, dialog_cfg=None):
        if f_ms > 0 or f_map:
            new_job = SimpleNamespace(done=threading.Event(), data=None, error=None); plugin = self.plugin
            def _enc():
                bmp = None
                try:
                    bmp, opt = plugin.render_preview(
                        msgs, chat, redactions=snap, need_preload=not preloaded,
                        frame_ms=f_ms, frame_map=f_map, dialog_cfg=dialog_cfg,
                    )
                    if bmp is not None: new_job.data = encode_bitmap(bmp, opt)
                    else: new_job.error = "пустой кадр"
                except Exception as e: new_job.error = str(e)
                finally:
                    if bmp is not None: safe(bmp.recycle)
                    new_job.done.set()
            threading.Thread(target=_enc, daemon=True).start(); self.deliver(None, new_job, fn); return
        self.deliver(data, job, fn)
    def _anim_export(self, mode, redactions=None, activity=None, notify=None, dialog_cfg=None):
        dcfg = self.active_dialog_cfg() if dialog_cfg is None else dialog_cfg
        self.plugin.export_anim_quote(
            self.msgs, self.chat, self.account, self.dialog_id, self.reply_to, mode,
            redactions=self.redactions.copy() if redactions is None else redactions,
            need_preload=not self.preloaded, activity=activity, notify=notify, dialog_cfg=dcfg,
        )
    def _pick_chat_anim(self, title, options, photo_mode):
        plugin = self.plugin; snap, msgs, chat, preloaded = self.redactions.copy(), self.msgs, self.chat, self.preloaded
        f_ms, f_map = self.frame_ms, self._effective_frame_map(); data, job = self.data, self.encode_job
        dcfg = self.active_dialog_cfg(); self.dismiss()
        def on_target(acc, did, rto, act):
            def chosen(mode):
                if mode == "photo":
                    self._deliver_frame_detached(
                        msgs, chat, snap, preloaded, f_ms, f_map, data, job,
                        lambda d: plugin.send_quote(d, acc, did, rto, photo_mode), dialog_cfg=dcfg)
                else: plugin.export_anim_quote(msgs, chat, acc, did, rto, mode, redactions=snap, need_preload=not preloaded, activity=act, dialog_cfg=dcfg)
            show_choice_dialog(act, None, title, options, chosen)
        plugin.pick_chat_target(on_target)
    def _run_anim_choice(self, title, options, on_photo, dismiss_on_photo=False, dismiss_modes=()):
        def chosen(mode):
            if mode == "pick_frame": return self.open_frame_picker()
            if mode == "photo":
                self.deliver_static(on_photo)
                if dismiss_on_photo: self.dismiss()
            elif mode in dismiss_modes: snap = self.redactions.copy(); self.dismiss(); self._anim_export(mode, redactions=snap)
            else: self._anim_export(mode, activity=self.activity, notify=self.notify)
        self.show_choice_dialog(title, options, chosen)
    def on_send_click(self, view):
        if not self.dialog_id: return self.on_chat_click(view)
        plugin = self.plugin
        if self.use_anim_export():
            options = (
                ("gif", "Отправить как GIF", ("msg_gif", "msg_photos")),
                ("video", "Отправить как видео", ("msg_video", "msg_screencast")),
                ("save_gif", "Сохранить как GIF", ("msg_download",)),
                ("save_video", "Сохранить как видео", ("msg_download",)),
                ("photo", "Отправить как фото", ("msg_photos",)),
                ("pick_frame", f"Выбрать кадр ({self._frame_badge_text()})...", ("msg_photos", "msg_contacts_time")),
            )
            return self._run_anim_choice(
                "Отправить или сохранить", options,
                lambda d: plugin.send_quote(d, self.account, self.dialog_id, self.reply_to, "photo"),
                dismiss_on_photo=True, dismiss_modes=("gif", "video"),
            )
        data, job = self.data, self.encode_job; self.dismiss()
        self.deliver(data, job, lambda d: plugin.send_quote(d, self.account, self.dialog_id, self.reply_to, "photo"))
    def on_chat_click(self, view):
        plugin = self.plugin
        if self.use_anim_export():
            btxt = self._frame_badge_text(); has_custom_f = (self.frame_ms > 0 or bool(self._effective_frame_map()))
            options = (
                ("gif", "Отправить как GIF", ("msg_gif", "msg_photos")),
                ("video", "Отправить как видео", ("msg_video", "msg_screencast")),
                ("photo", f"Отправить как фото ({btxt})" if has_custom_f else "Отправить как фото", ("msg_photos",)),
            )
            return self._pick_chat_anim("Отправить в чат", options, "photo")
        data, job = self.data, self.encode_job; self.dismiss(); self.deliver(data, job, lambda d: plugin.pick_chat(d))
    def on_file_click(self, view):
        plugin = self.plugin
        if not self.dialog_id:
            if self.use_anim_export():
                btxt = self._frame_badge_text(); has_custom_f = (self.frame_ms > 0 or bool(self._effective_frame_map()))
                options = (
                    ("file_video", "Видеофайлом (MP4)", ("msg_video", "msg_filehq")),
                    ("file_gif", "GIF-файлом (.gif)", ("msg_gif", "msg_filehq")),
                    ("photo", f"Картинкой ({btxt})" if has_custom_f else "Картинкой", ("msg_photos",)),
                )
                return self._pick_chat_anim("Отправить файлом", options, "file")
            data, job = self.data, self.encode_job; self.dismiss()
            return self.deliver(data, job, lambda d: plugin.pick_chat_target(
                lambda acc, did, rto, _act: plugin.send_quote(d, acc, did, rto, "file")))
        if self.use_anim_export():
            options = (
                ("file_video", "Видеофайлом (MP4)", ("msg_video", "msg_filehq")),
                ("file_gif", "GIF-файлом (.gif)", ("msg_gif", "msg_filehq")),
                ("photo", "Картинкой", ("msg_photos",)),
                ("pick_frame", f"Выбрать кадр ({self._frame_badge_text()})...", ("msg_photos", "msg_contacts_time")),
            )
            return self._run_anim_choice(
                "Отправить файлом", options,
                lambda d: plugin.send_quote(d, self.account, self.dialog_id, self.reply_to, "file"),
                dismiss_on_photo=True, dismiss_modes=("file_video", "file_gif"),
            )
        data, job = self.data, self.encode_job; self.dismiss()
        self.deliver(data, job, lambda d: plugin.send_quote(d, self.account, self.dialog_id, self.reply_to, "file"))
    def on_gallery_click(self, view):
        plugin = self.plugin
        if self.use_anim_export():
            options = (
                ("save_gif", "Сохранить как GIF", ("msg_gif", "msg_download")),
                ("save_video", "Сохранить как видео", ("msg_video", "msg_download")),
                ("photo", "Сохранить как фото", ("msg_photos",)),
                ("pick_frame", f"Выбрать кадр ({self._frame_badge_text()})...", ("msg_photos", "msg_contacts_time")),
            )
            return self._run_anim_choice("Сохранить в галерею", options, lambda d: plugin.save_image(d, self.activity, view, self.notify))
        self.deliver(self.data, self.encode_job, lambda d: plugin.save_image(d, self.activity, view, self.notify))
    def on_share_click(self, view):
        plugin = self.plugin
        if self.use_anim_export():
            options = (
                ("share_video", "Поделиться видео", ("msg_video", "msg_share")),
                ("share_gif", "Поделиться GIF", ("msg_gif", "msg_share")),
                ("photo", "Поделиться фото", ("msg_photos",)),
                ("pick_frame", f"Выбрать кадр ({self._frame_badge_text()})...", ("msg_photos", "msg_contacts_time")),
            )
            return self._run_anim_choice("Поделиться", options, lambda d: plugin.share_image(d, self.activity, view))
        self.deliver(self.data, self.encode_job, lambda d: plugin.share_image(d, self.activity, view))
    def _sync_custom_scroll_height(self):
        scroll = self.main_page
        if scroll is None or self.sheet is None: return
        lp = scroll.getLayoutParams()
        if lp is None: return
        if self.custom_builder is None:
            if lp.height != -2: lp.height = -2; scroll.setLayoutParams(lp)
            return
        _, usable_h, sheet_h = self._sheet_metrics()
        total_cap = sheet_h if self.custom_tab == 0 else max(sheet_h, int(usable_h * 0.74)); vis_rect = Rect()
        decor = safe(lambda: self.activity.getWindow().getDecorView())
        if decor is not None:
            safe(lambda: decor.getWindowVisibleDisplayFrame(vis_rect))
            if vis_rect.height() > 0:
                status_h = _to_int(safe(lambda: AndroidUtilities.statusBarHeight, 0), 0) or dp(28)
                free_h = max(dp(230), int(vis_rect.height()) - status_h - dp(16)); total_cap = min(total_cap, free_h)
        top_chrome = dp(17)
        if self.header_box is not None and self.header_box.getVisibility() == View.VISIBLE:
            top_chrome += (self.header_box.getHeight() or dp(38)) + dp(6)
        if self.tabs_box is not None and self.tabs_box.getVisibility() == View.VISIBLE:
            top_chrome += (self.tabs_box.getHeight() or dp(40)) + dp(8)
        cap_scroll_h = max(dp(170), total_cap - top_chrome); want_h = cap_scroll_h
        if self.content_box is not None:
            cur_h = self.content_box.getHeight()
            cw = scroll.getWidth() or (self.page_wrap.getWidth() if self.page_wrap is not None else 0) or (AndroidUtilities.displaySize.x - dp(24))
            if cur_h > 0 and scroll.getWidth() > 0 and abs(int(scroll.getWidth()) - int(self.content_box.getWidth())) < 4: nat_h = cur_h
            elif cw > 0:
                self.content_box.measure(View.MeasureSpec.makeMeasureSpec(cw, EXACTLY), View.MeasureSpec.makeMeasureSpec(0, UNSPECIFIED),)
                nat_h = self.content_box.getMeasuredHeight()
            else: nat_h = 0
            if nat_h > 0: want_h = min(nat_h, cap_scroll_h)
        if abs(int(lp.height) - int(want_h)) > 2: lp.height = int(want_h); scroll.setLayoutParams(lp)
    def _apply_page_scroll(self):
        scroll = self.main_page
        if scroll is None: return
        is_custom = self.custom_builder is not None; scroll.setVerticalScrollBarEnabled(bool(is_custom))
        if is_custom:
            scroll.setScrollBarStyle(View.SCROLLBARS_INSIDE_OVERLAY); scroll.setVerticalFadingEdgeEnabled(True)
            scroll.setFadingEdgeLength(dp(18)); scroll.setOverScrollMode(View.OVER_SCROLL_NEVER); scroll.setFillViewport(False)
            if self.page_hold is None: self.page_hold = Hold(scroll)
            scroll.setOnTouchListener(self.page_hold)
            if self.content_box is not None: self.content_box.setOnTouchListener(self.page_hold)
            if self._layout_cb is None and GlobalLayout is not None and self.page_wrap is not None:
                vto = safe(self.page_wrap.getViewTreeObserver)
                if vto is not None:
                    self._layout_cb = GlobalLayout(self._sync_custom_scroll_height)
                    safe(lambda: vto.addOnGlobalLayoutListener(self._layout_cb))
        else: scroll.setFillViewport(True)
        self._sync_custom_scroll_height(); run_on_ui_thread(self._sync_custom_scroll_height, 40)
    def build(self):
        ctx, plugin = self.activity, self.plugin; wrapper = linear(ctx, vertical=True, gravity=Gravity.CENTER_HORIZONTAL)
        handle = View(ctx); handle.setBackground(rounded(alpha(self.ink, 0.24), 2))
        wrapper.addView(handle, LayoutHelper.createLinear(38, 4, Gravity.CENTER_HORIZONTAL, 0, 9, 0, 4))
        page_wrap = linear(ctx, vertical=True, gravity=Gravity.TOP); self.page_wrap = page_wrap
        hdr = linear(ctx, gravity=Gravity.CENTER_VERTICAL); hdr.setPadding(dp(2), dp(2), dp(2), dp(2))
        h_title = label(ctx, self._sheet_title(), 16.5, self.ink, bold=True)
        self.header_title = h_title; hdr.addView(h_title, LinearLayout.LayoutParams(0, -2, 1.0))
        # Compact Quote <-> Dialog mode switcher
        msw = linear(ctx, gravity=Gravity.CENTER_VERTICAL); msw.setPadding(dp(2), dp(2), dp(2), dp(2))
        msw.setBackground(rounded(self.surface, 10))
        mq_b = label(ctx, "Цитата", 11.5, self.ink, bold=True); mq_b.setGravity(Gravity.CENTER); mq_b.setPadding(dp(8), dp(4), dp(8), dp(4))
        md_b = label(ctx, "Диалог", 11.5, self.ink, bold=True); md_b.setGravity(Gravity.CENTER); md_b.setPadding(dp(8), dp(4), dp(8), dp(4))
        self.clickable(mq_b, lambda v: self.toggle_dialog_mode(False, v))
        self.clickable(md_b, lambda v: self.toggle_dialog_mode(True, v))
        msw.addView(mq_b, LayoutHelper.createLinear(-2, -2)); msw.addView(md_b, LayoutHelper.createLinear(-2, -2))
        self.mode_switch_btns = (mq_b, md_b)
        hdr.addView(msw, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 6, 0, 8, 0))
        close_b = FrameLayout(ctx)
        close_b.setBackground(self.ripple(self.surface, 15)); close_tv = label(ctx, "✕", 13.5, alpha(self.ink, 0.72), bold=True)
        close_tv.setGravity(Gravity.CENTER); close_b.addView(close_tv, LayoutHelper.createFrame(-1, -1, Gravity.CENTER))
        self.clickable(close_b, lambda _v: (haptic(_v), self.dismiss()))
        hdr.addView(close_b, LayoutHelper.createLinear(30, 30, Gravity.CENTER_VERTICAL)); self.header_box = hdr
        page_wrap.addView(hdr, LayoutHelper.createLinear(-1, -2, 14, 2, 14, 6))
        tabs = linear(ctx, gravity=Gravity.CENTER_VERTICAL); tabs.setPadding(dp(4), dp(4), dp(4), dp(4))
        tabs.setBackground(rounded(self.surface, 13)); tab_defs = ((0, "✏️ Диалог"), (1, "📤 Экспорт и отправка")); tab_views = []
        for idx, title in tab_defs:
            tb = label(ctx, title, 13.5, self.ink, bold=True); tb.setGravity(Gravity.CENTER); tb.setPadding(dp(8), dp(7), dp(8), dp(7))
            self.clickable(tb, lambda v, ti=idx: self.switch_custom_tab(ti)); tabs.addView(tb, LinearLayout.LayoutParams(0, -2, 1.0))
            tab_views.append(tb)
        self.tab_buttons = tuple(tab_views); self.tabs_box = tabs
        tabs.setVisibility(View.VISIBLE if self.custom_builder is not None else View.GONE)
        page_wrap.addView(tabs, LayoutHelper.createLinear(-1, -2, 14, 0, 14, 8))
        content = linear(ctx, vertical=True, gravity=Gravity.TOP); content.setPadding(dp(14), dp(2), dp(14), dp(14))
        self.content_box = content
        content.addView(self.preview(), LayoutHelper.createLinear(-1, -2))
        self.meta = label(ctx, self.meta_text(), 12, alpha(self.ink, 0.55)); self.meta.setGravity(Gravity.CENTER)
        content.addView(self.meta, LayoutHelper.createLinear(-1, -2, 0, 6, 0, 6))
        export_box = linear(ctx, vertical=True, gravity=Gravity.CENTER_HORIZONTAL)
        # Dialog framing & quick settings strip (visible in Dialog mode)
        dbar = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        d_defs = (
            ("screen", "📱 Экран", lambda v: (not self.busy) and (haptic(v), setattr(self.dialog_cfg, "frame_mode", "screen"), self.custom_builder and self.custom_builder.refresh_chrome_card(), self.start_render())),
            ("full", "📜 Всё", lambda v: (not self.busy) and (haptic(v), setattr(self.dialog_cfg, "frame_mode", "full"), self.custom_builder and self.custom_builder.refresh_chrome_card(), self.start_render())),
            ("custom", "↕ Границы", lambda v: (not self.busy) and (haptic(v), self.open_dialog_crop())),
            ("cfg", "⚙️ Вид", lambda v: (not self.busy) and (haptic(v), self.open_dialog_chrome_quick_menu())),
        )
        db_views = []
        for idx_d, (dk, dlbl, dfn) in enumerate(d_defs):
            db = label(ctx, dlbl, 12, self.ink, bold=True); db.setGravity(Gravity.CENTER); db.setPadding(dp(6), dp(7), dp(6), dp(7))
            db.setBackground(self.ripple(self.surface, 11)); self.clickable(db, dfn)
            dlp = LinearLayout.LayoutParams(0, -2, 1.0)
            if idx_d: dlp.leftMargin = dp(6)
            dbar.addView(db, dlp); db_views.append((dk, db))
        self.dialog_bar = dbar; self.dialog_bar_btns = tuple(db_views)
        dbar.setVisibility(View.VISIBLE if (self.dialog_cfg is not None and self.dialog_cfg.enabled) else View.GONE)
        export_box.addView(dbar, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 8))
        export_box.addView(self.chips(), LayoutHelper.createLinear(-1, -2, 0, 4, 0, 0))
        send = ButtonWithCounterView(ctx, True, self.provider)
        send.setText("Отправить" if self.dialog_id else "Отправить в чат", False)
        self.clickable(send, self.guarded(lambda v: self.on_send_click(v), dismiss=False, need_data=False)); self.send = send
        export_box.addView(send, LayoutHelper.createLinear(-1, 48, 0, 12, 0, 0))
        export_box.addView(self.actions(), LayoutHelper.createLinear(-1, -2, 0, 10, 0, 0)); self.export_box = export_box
        builder_holder = FrameLayout(ctx); self.builder_holder = builder_holder; bh_lp = LayoutHelper.createLinear(-1, -2, 0, 2, 0, 0)
        content.addView(builder_holder, bh_lp)
        if self.custom_builder is not None:
            builder_box = self.custom_builder.build_panel(self); self.builder_box = builder_box
            builder_holder.addView(builder_box, LayoutHelper.createFrame(-1, -2))
            export_box.setVisibility(View.GONE if self.custom_tab == 0 else View.VISIBLE)
            builder_holder.setVisibility(View.VISIBLE if self.custom_tab == 0 else View.GONE)
            builder_box.setVisibility(View.VISIBLE if self.custom_tab == 0 else View.GONE)
        else: builder_holder.setVisibility(View.GONE)
        content.addView(export_box, LayoutHelper.createLinear(-1, -2))
        self.sync(); scroll = ScrollView(ctx); scroll.setFillViewport(self.custom_builder is None)
        scroll.setVerticalScrollBarEnabled(False); scroll.addView(content, LayoutHelper.createFrame(-1, -2)); self.main_page = scroll
        page_wrap.addView(scroll, LayoutHelper.createLinear(-1, -2))
        deck = FrameLayout(ctx); deck.addView(page_wrap, LayoutHelper.createFrame(-1, -2)); self.deck = deck
        wrapper.addView(deck, LayoutHelper.createLinear(-1, -2)); self._apply_page_scroll(); return wrapper
    def preview(self):
        ctx, prefs = self.activity, self.plugin.prefs; shell = FrameLayout(ctx); shell.setBackground(rounded(self.surface, 16))
        shell.setClipToOutline(True)
        image = ImageView(ctx); image.setAdjustViewBounds(True); image.setScaleType(ImageView.ScaleType.FIT_CENTER)
        image.setContentDescription("Открыть превью на весь экран")
        image.setOnClickListener(OnClickListener(lambda v: self.open_zoom())); self.image = image
        viewport = ScrollView(ctx); viewport.setVerticalScrollBarEnabled(True)
        viewport.setScrollBarStyle(View.SCROLLBARS_INSIDE_OVERLAY); viewport.setVerticalFadingEdgeEnabled(True)
        viewport.setFadingEdgeLength(dp(24)); viewport.setOverScrollMode(View.OVER_SCROLL_NEVER)
        if prefs.choice("bg_type") == 1 or (prefs.format().name != "JPEG" and prefs.num("corner_radius", 0, 0, 48) > 0):
            bg, tile = checker(ctx, self.ink); self.checker_bmp = tile; viewport.setBackground(bg)
        viewport.addView(image, LayoutHelper.createFrame(-1, -2)); self.viewport = viewport; self.hold = Hold(viewport)
        viewport.setOnTouchListener(self.hold); image.setOnTouchListener(self.hold)
        shell.addView(viewport, LayoutHelper.createFrame(-1, -2)); self.fit()
        anim_bar = linear(ctx, gravity=Gravity.CENTER_VERTICAL); m_pill = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        m_pill.setPadding(dp(9), 0, dp(10), 0)
        m_pill.setBackground(pressable(Color.argb(0x96, 0x00, 0x00, 0x00), 14, Color.argb(0xC0, 0x00, 0x00, 0x00)))
        m_ic = ImageView(ctx); m_ic.setScaleType(ImageView.ScaleType.CENTER_INSIDE)
        m_ic.setImageResource(icon_res("msg_gif", "msg_photos")); m_ic.setColorFilter(Color.WHITE)
        m_pill.addView(m_ic, LayoutHelper.createLinear(13, 13, Gravity.CENTER_VERTICAL, 0, 0, 5, 0))
        m_cap = label(ctx, "GIF/Видео", 11.5, Color.WHITE, bold=True)
        m_pill.addView(m_cap, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL))
        self.clickable(m_pill, lambda v: self.toggle_static_render(v)); self.mode_pill = (m_pill, m_ic, m_cap)
        anim_bar.addView(m_pill, LayoutHelper.createLinear(-2, 28, Gravity.CENTER_VERTICAL))
        f_pill = linear(ctx, gravity=Gravity.CENTER_VERTICAL); f_pill.setPadding(dp(9), 0, dp(10), 0)
        f_pill.setBackground(pressable(Color.argb(0x96, 0x00, 0x00, 0x00), 14, Color.argb(0xC0, 0x00, 0x00, 0x00)))
        f_ic = ImageView(ctx); f_ic.setScaleType(ImageView.ScaleType.CENTER_INSIDE)
        f_ic.setImageResource(icon_res("msg_contacts_time", "msg_photos")); f_ic.setColorFilter(Color.WHITE)
        f_pill.addView(f_ic, LayoutHelper.createLinear(13, 13, Gravity.CENTER_VERTICAL, 0, 0, 4, 0))
        f_cap = label(ctx, "Кадр: 0.0с", 11.5, Color.WHITE, bold=True)
        f_pill.addView(f_cap, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL))
        self.clickable(f_pill, lambda v: (not self.busy) and (haptic(v), self.open_frame_picker()))
        self.frame_pill = (f_pill, f_ic, f_cap)
        anim_bar.addView(f_pill, LayoutHelper.createLinear(-2, 28, Gravity.CENTER_VERTICAL, 6, 0, 0, 0))
        anim_bar.setVisibility(View.GONE); self.preview_anim_bar = anim_bar
        shell.addView(anim_bar, LayoutHelper.createFrame(-2, -2, Gravity.BOTTOM | Gravity.START, 8, 0, 8, 8))
        redact = linear(ctx, gravity=Gravity.CENTER_VERTICAL); redact.setPadding(dp(10), 0, dp(11), 0)
        redact.setBackground(pressable(Color.argb(0x8E, 0, 0, 0), 15, Color.argb(0xB0, 0, 0, 0)))
        redact.setContentDescription("Скрыть фрагмент"); r_icon = ImageView(ctx)
        r_icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE); r_icon.setImageResource(icon_res("msg_photo_blur", "msg_edit"))
        r_icon.setColorFilter(Color.WHITE)
        redact.addView(r_icon, LayoutHelper.createLinear(14, 14, Gravity.CENTER_VERTICAL, 0, 0, 5, 0))
        r_cap = label(ctx, "Скрыть", 12, Color.WHITE, bold=True)
        redact.addView(r_cap, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL))
        self.clickable(redact, self.guarded(lambda v: self.open_redact())); self.redact_btn = (redact, r_cap)
        shell.addView(redact, LayoutHelper.createFrame(-2, 30, Gravity.TOP | Gravity.START, 8, 8, 0, 0))
        zoom = FrameLayout(ctx); zoom.setBackground(pressable(Color.argb(0x8E, 0, 0, 0), 15, Color.argb(0xB0, 0, 0, 0)))
        zoom.setContentDescription("Открыть превью на весь экран"); zoom_icon = ImageView(ctx)
        zoom_icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE); zoom_icon.setImageResource(icon_res("msg_zoomin", "ic_ab_search"))
        zoom_icon.setColorFilter(Color.WHITE); zoom.addView(zoom_icon, LayoutHelper.createFrame(15, 15, Gravity.CENTER))
        self.clickable(zoom, self.guarded(lambda v: self.open_zoom())); self.zoom = zoom
        shell.addView(zoom, LayoutHelper.createFrame(30, 30, Gravity.TOP | Gravity.END, 0, 8, 8, 0))
        ink = self.color(Theme.key_featuredStickers_buttonText); retry = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        retry.setPadding(dp(12), 0, dp(13), 0); retry.setBackground(self.ripple(self.color(Theme.key_featuredStickers_addButton), 18))
        retry.setElevation(float(dp(4))); retry.setContentDescription("Повторить рендер"); icon = ImageView(ctx)
        icon.setImageResource(R.drawable.msg_retry); icon.setColorFilter(ink)
        retry.addView(icon, LayoutHelper.createLinear(16, 16, Gravity.CENTER_VERTICAL, 0, 0, 6, 0))
        retry.addView(label(ctx, "Повторить", 13, ink, bold=True), LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL))
        self.clickable(retry, lambda v: (not self.busy) and self.start_render()); retry.setVisibility(View.GONE); retry.setAlpha(0.0)
        retry.setScaleX(0.92); retry.setScaleY(0.92); retry.setTranslationY(float(dp(6))); self.retry = retry
        shell.addView(retry, LayoutHelper.createFrame(-2, 36, Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL, 0, 0, 0, 10))
        spinner = FrameLayout(ctx); spinner.setBackgroundColor(alpha(self.color(Theme.key_dialogBackground), 0.55))
        spinner.setClickable(True); spinner.setVisibility(View.GONE); progress = RadialProgressView(ctx, self.provider)
        progress.setSize(dp(28)); progress.setProgressColor(self.color(Theme.key_featuredStickers_addButton))
        spinner.addView(progress, LayoutHelper.createFrame(40, 40, Gravity.CENTER)); self.spinner = spinner
        shell.addView(spinner, LayoutHelper.createFrame(-1, -1, Gravity.CENTER))
        empty_hint = label(ctx, "Добавьте сообщение ниже — здесь сразу появится живое превью", 13, alpha(self.ink, 0.52))
        empty_hint.setSingleLine(False); empty_hint.setGravity(Gravity.CENTER); empty_hint.setPadding(dp(18), dp(12), dp(18), dp(12))
        empty_hint.setVisibility(View.VISIBLE if (self.custom_builder is not None and not self.msgs) else View.GONE)
        self.empty_hint = empty_hint; shell.addView(empty_hint, LayoutHelper.createFrame(-1, -2, Gravity.CENTER)); return shell
    def fit(self):
        viewport, bitmap = self.viewport, self.bitmap
        if viewport is None: return
        params = viewport.getLayoutParams()
        if bitmap is None: params.height = dp(100) if self.custom_builder is not None else dp(170)
        else:
            width = viewport.getWidth() or AndroidUtilities.displaySize.x - dp(28)
            natural = int(width * bitmap.getHeight() / max(1, bitmap.getWidth()))
            share = 0.22 if (self.custom_builder is not None and self.custom_tab == 0) else PREVIEW_SHARE
            min_h = dp(100) if self.custom_builder is not None else dp(72)
            params.height = max(min_h, min(natural, int(AndroidUtilities.displaySize.y * share)))
        viewport.setLayoutParams(params)
        if bitmap is not None and viewport.getWidth() == 0: run_on_ui_thread(self.fit, 60)
        if self.custom_builder is not None: self._sync_custom_scroll_height()
    def meta_text(self):
        if self.bitmap is None:
            if self.custom_builder is not None and not self.msgs: return "0 сообщений · добавьте реплику ниже"
            return "Рендеринг..."
        count = max(1, len(self.msgs) - len(self.redactions.excluded_msgs))
        w, h = self.dims if self.dims is not None else (self.bitmap.getWidth(), self.bitmap.getHeight())
        if self.anim_plan is not None and self.anim_plan.slots:
            if self.plugin.prefs.flag("static_render"):
                parts = [
                    f"{count} {plural(count, 'сообщение', 'сообщения', 'сообщений')}",
                    f"Картинка · {self._frame_badge_text()}",
                    self.plugin.prefs.format().name,
                    f"{w}×{h}",
                ]
                if self.data is not None: parts.append(size_text(len(self.data)))
                return " · ".join(parts)
            dur_ms, _ = _plan_duration_fps(self.anim_plan, self.plugin.load_mask_info, ANIM_MAX_MS, VIDEO_FPS)
            return f"{count} {plural(count, 'сообщение', 'сообщения', 'сообщений')} · GIF/Видео · {dur_ms / 1000.0:.1f}с · {w}×{h}"
        parts = [f"{count} {plural(count, 'сообщение', 'сообщения', 'сообщений')}", self.plugin.prefs.format().name, f"{w}×{h}"]
        if self.data is not None: parts.append(size_text(len(self.data)))
        return " · ".join(parts)
    def chips(self):
        ctx = self.activity; scroller = HorizontalScrollView(ctx); scroller.setHorizontalScrollBarEnabled(False)
        scroller.setHorizontalFadingEdgeEnabled(True); scroller.setFadingEdgeLength(dp(16))
        scroller.setOverScrollMode(View.OVER_SCROLL_NEVER); row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        r_chip = linear(ctx, gravity=Gravity.CENTER_VERTICAL); r_chip.setPadding(dp(12), dp(7), dp(13), dp(7))
        r_chip.setMinimumHeight(dp(36)); r_chip.setContentDescription("Скрыть фрагмент"); r_icon = ImageView(ctx)
        r_icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE); r_icon.setImageResource(icon_res("msg_photo_blur", "msg_edit"))
        r_chip.addView(r_icon, LayoutHelper.createLinear(16, 16, Gravity.CENTER_VERTICAL, 0, 0, 6, 0))
        r_cap = label(ctx, "Скрыть", 13, self.ink, bold=True)
        r_chip.addView(r_cap, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL))
        row.addView(r_chip, LinearLayout.LayoutParams(-2, -2)); self.redact_chip = (r_chip, r_icon, r_cap)
        self.clickable(r_chip, lambda v: (not self.busy) and (haptic(v), self.open_redact()))
        if self.custom_builder is None:
            c_chip = linear(ctx, gravity=Gravity.CENTER_VERTICAL); c_chip.setPadding(dp(12), dp(7), dp(13), dp(7))
            c_chip.setMinimumHeight(dp(36)); c_chip.setContentDescription("Перевести в кастом режим"); c_icon = ImageView(ctx)
            c_icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE); c_icon.setImageResource(icon_res("msg_edit", "msg_contacts_name"))
            c_chip.addView(c_icon, LayoutHelper.createLinear(16, 16, Gravity.CENTER_VERTICAL, 0, 0, 6, 0))
            c_cap = label(ctx, "Кастом", 13, self.ink, bold=True)
            c_chip.addView(c_cap, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL)); c_lp = LinearLayout.LayoutParams(-2, -2)
            c_lp.leftMargin = dp(6); row.addView(c_chip, c_lp); self.custom_chip = (c_chip, c_icon, c_cap)
            self.clickable(c_chip, lambda v: (not self.busy) and (haptic(v), self.enter_custom_mode()))
        a_chip = linear(ctx, gravity=Gravity.CENTER_VERTICAL); a_chip.setPadding(dp(12), dp(7), dp(13), dp(7))
        a_chip.setMinimumHeight(dp(36)); a_icon = ImageView(ctx); a_icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE)
        a_icon.setImageResource(icon_res("msg_photos", "msg_gif"))
        a_chip.addView(a_icon, LayoutHelper.createLinear(16, 16, Gravity.CENTER_VERTICAL, 0, 0, 6, 0))
        a_cap = label(ctx, "Картинкой", 13, self.ink, bold=True)
        a_chip.addView(a_cap, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL)); a_lp = LinearLayout.LayoutParams(-2, -2)
        a_lp.leftMargin = dp(6); row.addView(a_chip, a_lp); self.anim_chip = (a_chip, a_icon, a_cap)
        self.clickable(a_chip, lambda v: self.toggle_static_render(v))
        f_chip = linear(ctx, gravity=Gravity.CENTER_VERTICAL); f_chip.setPadding(dp(12), dp(7), dp(13), dp(7))
        f_chip.setMinimumHeight(dp(36)); f_icon = ImageView(ctx); f_icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE)
        f_icon.setImageResource(icon_res("msg_contacts_time", "msg_photos"))
        f_chip.addView(f_icon, LayoutHelper.createLinear(16, 16, Gravity.CENTER_VERTICAL, 0, 0, 6, 0))
        f_cap = label(ctx, "Кадр: 0.0с", 13, self.ink, bold=True)
        f_chip.addView(f_cap, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL)); f_lp = LinearLayout.LayoutParams(-2, -2)
        f_lp.leftMargin = dp(6); row.addView(f_chip, f_lp); self.frame_chip = (f_chip, f_icon, f_cap)
        self.clickable(f_chip, lambda v: (not self.busy) and (haptic(v), self.open_frame_picker()))
        in_pm = safe(self.chat.getCurrentChat) is None
        ordered_toggles = (
            [t for t in TOGGLES if t[0] == "show_pm_sender"] + [t for t in TOGGLES if t[0] != "show_pm_sender"]
            if in_pm else [t for t in TOGGLES if t[0] != "show_pm_sender"]
        )
        for key, name, title in ordered_toggles:
            chip = linear(ctx, gravity=Gravity.CENTER_VERTICAL); chip.setPadding(dp(12), dp(7), dp(13), dp(7))
            chip.setMinimumHeight(dp(36)); chip.setContentDescription(title); icon = ImageView(ctx)
            icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE); icon.setImageResource(getattr(R.drawable, name))
            chip.addView(icon, LayoutHelper.createLinear(16, 16, Gravity.CENTER_VERTICAL, 0, 0, 6, 0))
            caption = label(ctx, title, 13, self.ink, bold=True)
            chip.addView(caption, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL))
            params = LinearLayout.LayoutParams(-2, -2)
            if row.getChildCount(): params.leftMargin = dp(6)
            row.addView(chip, params); self.toggles[key] = (chip, icon, caption)
            self.clickable(chip, lambda v, key=key: self.toggle(key, v))
        scroller.addView(row, LayoutHelper.createFrame(-2, -2)); return scroller
    def actions(self):
        ctx, plugin = self.activity, self.plugin; grid = linear(ctx, vertical=True, gravity=Gravity.CENTER_HORIZONTAL)
        rows = (
            (
                ("Чат", ("msg_forward",), self.on_chat_click, False, False),
                ("Файл", ("msg_filehq_solar", "msg_filehq"), self.on_file_click, False, False),
                ("Стикер", ("msg_sticker_solar", "msg_sticker"), lambda v: (
                    plugin.make_sticker(
                        self.msgs, self.chat, self.reply_to, redactions=self.redactions,
                        need_preload=not self.preloaded, frame_ms=self.frame_ms,
                        frame_map=self._effective_frame_map(), dialog_cfg=self.active_dialog_cfg())
                    if self.dialog_id else plugin.pick_chat_target(
                        lambda acc, did, rto, _act, fmap=self._effective_frame_map(), dcfg=self.active_dialog_cfg(): plugin.make_sticker(
                            self.msgs, self.chat, rto, redactions=self.redactions, need_preload=not self.preloaded,
                            target_account=acc, target_dialog_id=did,
                            frame_ms=self.frame_ms, frame_map=fmap, dialog_cfg=dcfg))
                ), True, False),
            ),
            (
                ("Галерея", ("msg_download",), self.on_gallery_click, False, False),
                ("Копия", ("msg_copy_solar", "msg_copy"), lambda v: self.deliver_static(
                    lambda d: plugin.copy_image(d, v, self.notify)), False, False),
                ("Ещё", ("msg_share_solar", "msg_share"), self.on_share_click, False, False),
            ),
        )
        for row_idx, items in enumerate(rows):
            row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
            for idx, (title, icons, action, dismiss, need_data) in enumerate(items):
                tile = linear(ctx, vertical=True, gravity=Gravity.CENTER); tile.setBackground(self.ripple(self.surface, 14))
                tile.setPadding(dp(8), dp(12), dp(8), dp(12)); tile.setMinimumHeight(dp(68)); tile.setContentDescription(title)
                icon = ImageView(ctx); icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE); icon.setImageResource(icon_res(*icons))
                icon.setColorFilter(self.ink); tile.addView(icon, LayoutHelper.createLinear(22, 22, Gravity.CENTER_HORIZONTAL))
                caption = label(ctx, title, 12.5, alpha(self.ink, 0.85), bold=True); caption.setGravity(Gravity.CENTER)
                tile.addView(caption, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_HORIZONTAL, 0, 5, 0, 0))
                self.clickable(tile, self.guarded(action, dismiss=dismiss, need_data=need_data))
                params = LinearLayout.LayoutParams(0, -2, 1.0)
                if idx: params.leftMargin = dp(8)
                row.addView(tile, params)
            grid.addView(row, LayoutHelper.createLinear(-1, -2, 0, 8 if row_idx else 0, 0, 0))
        self.actions_box = grid; return grid
    def clickable(self, view, on_click):
        view.setClickable(True); view.setFocusable(True); view.setOnClickListener(OnClickListener(on_click))
        safe(lambda: ScaleStateListAnimator.apply(view, 0.05, 1.5))
    def deliver(self, data, job, fn):
        if data is not None: fn(data); return
        if job is None: return
        def wait():
            job.done.wait(15.0)
            if job.data: run_on_ui_thread(lambda: fn(job.data))
            else: run_on_ui_thread(lambda: BulletinHelper.show_error("Не удалось подготовить изображение"))
        threading.Thread(target=wait, daemon=True).start()
    def guarded(self, action, dismiss=False, need_data=False):
        def on_click(view):
            if self.busy or self.dirty or self.bitmap is None: return
            data, job = self.data, self.encode_job
            if dismiss: self.dismiss()
            if need_data: self.deliver(data, job, lambda d: action(view, d))
            else: action(view)
        return on_click
    def toggle_state(self):
        st = {key: self.plugin.prefs.flag(key) for key, _, _ in TOGGLES}
        st["__dialog__"] = self.dialog_cfg.signature() if self.dialog_cfg is not None else None
        return st
    def has_masks(self):
        prefs = self.plugin.prefs
        return (
            not self.redactions.empty()
            or prefs.flag("anonymize_nickname")
            or prefs.flag("anonymize_avatar")
            or prefs.flag("anonymize_usernames")
        )
    def toggle(self, key, view=None):
        if self.busy: return
        if view is not None: haptic(view)
        self.plugin.set_setting(key, not self.plugin.prefs.flag(key)); self.failed = False; self.gen += 1; token = self.gen
        self.sync()
        if self.dirty: run_on_ui_thread(lambda: self.debounced(token), 450)
    def debounced(self, token):
        if self.sheet is None or self.busy or token != self.gen or not self.dirty: return
        self.start_render()
    def sync(self):
        busy, states = self.busy, self.toggle_state(); self.dirty = states != self.applied
        ready = not busy and not self.dirty and self.bitmap is not None; red_count = self.redactions.count()
        has_masks = bool(self.redactions.spans or self.redactions.hidden_msgs or self.redactions.excluded_msgs)
        has_text = bool(self.redactions.text_edits or self.redactions.reply_edits); has_sender = bool(self.redactions.sender_edits)
        badge_txt = (f"Правки: {red_count}" if ((has_text or has_sender) and (has_masks or (has_text and has_sender)))
                     else (f"Текст: {red_count}" if self.redactions.text_edits
                           else (f"Ответ: {red_count}" if self.redactions.reply_edits
                                 else (f"Автор: {red_count}" if has_sender
                                       else (f"Скрыто: {red_count}" if red_count else "Скрыть")))))
        if self.redact_chip is not None:
            r_chip, r_icon, r_cap = self.redact_chip; on = red_count > 0
            fill = self.color(Theme.key_featuredStickers_addButton) if on else self.surface
            ink = self.color(Theme.key_featuredStickers_buttonText) if on else alpha(self.ink, 0.78)
            r_chip.setBackground(self.ripple(fill, 18)); r_icon.setColorFilter(ink); r_cap.setTextColor(ink); r_cap.setText(badge_txt)
            r_chip.setAlpha(0.5 if busy else 1.0); r_chip.setClickable(not busy)
        if self.custom_chip is not None:
            c_chip, c_icon, c_cap = self.custom_chip; accent = self.color(Theme.key_featuredStickers_addButton)
            c_chip.setBackground(self.ripple(alpha(accent, 0.14), 18)); c_icon.setColorFilter(accent); c_cap.setTextColor(accent)
            c_chip.setAlpha(0.5 if busy else 1.0); c_chip.setClickable(not busy)
            c_chip.setVisibility(View.GONE if self.custom_builder is not None else View.VISIBLE)
        for key, (chip, icon, caption) in self.toggles.items():
            on = states[key]; fill = self.color(Theme.key_featuredStickers_addButton) if on else self.surface
            ink = self.color(Theme.key_featuredStickers_buttonText) if on else alpha(self.ink, 0.78)
            chip.setBackground(self.ripple(fill, 18)); icon.setColorFilter(ink); caption.setTextColor(ink)
            chip.setAlpha(0.5 if busy else 1.0); chip.setClickable(not busy)
        has_anim = self.has_animated_masks(); is_static = self.plugin.prefs.flag("static_render")
        accent = self.color(Theme.key_featuredStickers_addButton); btn_ink = self.color(Theme.key_featuredStickers_buttonText)
        if self.anim_chip is not None:
            ac, ai, acap = self.anim_chip; ac.setVisibility(View.VISIBLE if has_anim else View.GONE)
            afill = accent if is_static else self.surface; aink = btn_ink if is_static else alpha(self.ink, 0.78)
            ac.setBackground(self.ripple(afill, 18)); ai.setColorFilter(aink); acap.setTextColor(aink)
            ac.setAlpha(0.5 if busy else 1.0); ac.setClickable(not busy)
        badge_f = f"Кадры: {self._frame_badge_text()}" if len(self._media_slots()) > 1 else f"Кадр: {self._frame_badge_text()}"
        if self.frame_chip is not None:
            fc, fi, fcap = self.frame_chip; fc.setVisibility(View.VISIBLE if (has_anim and self.anim_plan is not None) else View.GONE)
            fc.setBackground(self.ripple(alpha(accent, 0.14) if is_static else self.surface, 18))
            fink = accent if is_static else alpha(self.ink, 0.78); fi.setColorFilter(fink); fcap.setTextColor(fink)
            fcap.setText(badge_f); fc.setAlpha(0.5 if busy else 1.0); fc.setClickable(not busy)
        if self.preview_anim_bar is not None:
            show_ab = has_anim and self.bitmap is not None and not self.failed
            self.preview_anim_bar.setVisibility(View.VISIBLE if show_ab else View.GONE)
            if self.mode_pill is not None:
                mp, mi, mcap = self.mode_pill
                mp.setBackground(pressable(
                    alpha(accent, 0.90) if not is_static else Color.argb(0x96, 0x00, 0x00, 0x00),
                    14, Color.argb(0xC0, 0x00, 0x00, 0x00),
                ))
                mi.setImageResource(icon_res("msg_photos" if is_static else "msg_gif", "msg_photos"))
                mcap.setText("🖼 Картинка" if is_static else "🎞 GIF/Видео"); mp.setClickable(not busy)
            if self.frame_pill is not None:
                fp, _, fcap = self.frame_pill
                fp.setVisibility(View.VISIBLE if (show_ab and self.anim_plan is not None) else View.GONE); fcap.setText(badge_f)
                fp.setClickable(not busy)
        self.sync_retry()
        if self.spinner is not None: self.spinner.setVisibility(View.VISIBLE if busy else View.GONE)
        if self.image is not None:
            self.image.setClickable(ready)
            if self.bitmap is not None and not busy:
                target = 0.65 if self.dirty else 1.0; safe(lambda: self.image.animate().alpha(target).setDuration(140).start())
        if self.redact_btn is not None:
            r_btn, r_cap = self.redact_btn; r_btn.setVisibility(View.VISIBLE if self.bitmap is not None else View.GONE)
            r_btn.setAlpha(1.0 if ready else 0.4); r_btn.setClickable(ready); r_cap.setText(badge_txt)
        if self.zoom is not None:
            self.zoom.setVisibility(View.VISIBLE if self.bitmap is not None else View.GONE); self.zoom.setAlpha(1.0 if ready else 0.4)
            self.zoom.setClickable(ready)
        if self.send is not None:
            safe(lambda: self.send.setLoading(busy)); safe(lambda: self.send.setEnabled(ready)); self.send.setClickable(ready)
        if self.actions_box is not None: self.actions_box.setAlpha(1.0 if ready else 0.45)
        if self.meta is not None:
            if self.bitmap is None:
                if self.custom_builder is not None and not self.msgs: text = "0 сообщений · добавьте реплику ниже"
                elif self.failed and not busy:
                    text = (f"Ошибка рендера: {self.last_error[:45]}" if self.last_error else "Ошибка рендера · нажмите «Повторить»")
                else: text = "Рендеринг..."
            elif busy: text = "Обновление..."
            elif self.dirty and not self.failed: text = "Применение изменений..."
            else: text = self.meta_text()
            self.meta.setText(text)
        if self.empty_hint is not None:
            show_empty = (self.custom_builder is not None and not self.msgs and self.bitmap is None and not busy)
            self.empty_hint.setVisibility(View.VISIBLE if show_empty else View.GONE)
        if self.header_title is not None: self.header_title.setText(self._sheet_title())
        is_dlg = bool(self.dialog_cfg is not None and self.dialog_cfg.enabled)
        if self.mode_switch_btns:
            mq_b, md_b = self.mode_switch_btns
            mq_b.setBackground(rounded(0 if is_dlg else accent, 8))
            mq_b.setTextColor(alpha(self.ink, 0.72) if is_dlg else btn_ink)
            md_b.setBackground(rounded(accent if is_dlg else 0, 8))
            md_b.setTextColor(btn_ink if is_dlg else alpha(self.ink, 0.72))
            mq_b.setClickable(not busy); md_b.setClickable(not busy)
        if self.dialog_bar is not None:
            self.dialog_bar.setVisibility(View.VISIBLE if is_dlg else View.GONE)
            fmode = self.dialog_cfg.frame_mode if self.dialog_cfg is not None else "screen"
            for dk, db in self.dialog_bar_btns:
                on_d = (dk == fmode)
                db.setBackground(self.ripple(accent if on_d else self.surface, 11))
                db.setTextColor(btn_ink if on_d else alpha(self.ink, 0.82))
                db.setAlpha(0.5 if busy else 1.0); db.setClickable(not busy)
        if self.custom_builder is not None and self.custom_builder.redact_btn is not None:
            self.custom_builder.redact_btn.setText(f"Замазать ({red_count})" if red_count > 0 else "Замазать / ред.", False)
        if self.tab_buttons:
            accent = self.color(Theme.key_featuredStickers_addButton); btn_ink = self.color(Theme.key_featuredStickers_buttonText)
            for idx, tb in enumerate(self.tab_buttons):
                active = (idx == self.custom_tab); tb.setBackground(rounded(accent if active else 0, 10))
                tb.setTextColor(btn_ink if active else alpha(self.ink, 0.72))
                if idx == 1: can_exp = bool(self.msgs); tb.setAlpha(1.0 if can_exp else 0.45); tb.setClickable(can_exp)
    def switch_custom_tab(self, tab_idx):
        if self.custom_builder is None or tab_idx == self.custom_tab: return
        if tab_idx == 1 and not self.msgs: return show_sheet_error(self.sheet, self.provider, "Добавьте хотя бы одно сообщение")
        self.custom_tab = tab_idx
        if self.header_title is not None: self.header_title.setText(self._sheet_title())
        if self.content_box is not None: self.content_box.setMinimumHeight(0)
        if self.builder_holder is not None:
            bh_lp = LayoutHelper.createLinear(-1, -2, 0, 2, 0, 0); self.builder_holder.setLayoutParams(bh_lp)
            self.builder_holder.setVisibility(View.VISIBLE if tab_idx == 0 else View.GONE)
        if self.builder_box is not None: self.builder_box.setVisibility(View.VISIBLE if tab_idx == 0 else View.GONE)
        if self.export_box is not None: self.export_box.setVisibility(View.VISIBLE if tab_idx == 1 else View.GONE)
        if tab_idx == 1 and self.custom_builder.input_box is not None:
            safe(lambda: AndroidUtilities.hideKeyboard(self.custom_builder.input_box))
        if self.main_page is not None: safe(lambda: self.main_page.scrollTo(0, 0))
        if self.sheet is not None: safe(self.sheet.smoothContainerViewLayout)
        self.fit(); self.sync(); self._apply_page_scroll()
    def _clear_empty_preview(self):
        self.gen += 1; self.release_anim_plan(); self.bitmap = None; self.data = None
        self.dims = None; self.busy = False; self.failed = False
        if self.image is not None: safe(lambda: self.image.setImageBitmap(None))
        self.fit(); self.sync()
    def enter_custom_mode(self):
        if self.custom_builder is not None or self.sheet is None or self.busy: return
        try:
            builder = CustomDialogBuilder(
                self.plugin, self.chat,
                initial_msgs=list(self.orig_msgs or self.msgs or ()),
                redactions=self.redactions,
                dialog_mode=bool(self.dialog_cfg is not None and self.dialog_cfg.enabled),
            )
            if self.dialog_cfg is not None:
                builder.dialog_cfg = self.dialog_cfg
                builder.dialog_cfg.get_participants = lambda b=builder: b.participants
        except Exception as e:
            warn("enter custom mode seed", traceback.format_exc())
            return show_sheet_error(self.sheet, self.provider, f"Не удалось перейти в кастом: {str(e)[:60]}")
        self.custom_builder = builder; builder.attach_sheet(self); safe(lambda: self.sheet.setCanDismissWithSwipe(False))
        if self.header_title is not None: self.header_title.setText(self._sheet_title())
        if self.content_box is not None: self.content_box.setMinimumHeight(0)
        if self.builder_holder is not None:
            self.builder_holder.removeAllViews(); panel = builder.build_panel(self); self.builder_box = panel
            bh_lp = LayoutHelper.createLinear(-1, -2, 0, 2, 0, 0); self.builder_holder.setLayoutParams(bh_lp)
            self.builder_holder.addView(panel, LayoutHelper.createFrame(-1, -2)); self.builder_holder.setVisibility(View.VISIBLE)
            panel.setVisibility(View.VISIBLE)
        builder.refresh_all(); self.custom_tab = 0
        if self.tabs_box is not None: self.tabs_box.setVisibility(View.VISIBLE)
        if self.export_box is not None: self.export_box.setVisibility(View.GONE)
        if self.custom_chip is not None: self.custom_chip[0].setVisibility(View.GONE)
        safe(lambda: set_private_field(self.sheet, "focusable", True)); win = safe(self.sheet.getWindow)
        if win is not None:
            safe(lambda: win.clearFlags(WindowManager.LayoutParams.FLAG_ALT_FOCUSABLE_IM))
            safe(lambda: win.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE))
        safe(self.sheet.smoothContainerViewLayout); self.preloaded = False
        try: self.msgs = builder.build_messages()
        except Exception as e:
            warn("enter custom mode build", traceback.format_exc()); self.msgs = []
            show_sheet_error(self.sheet, self.provider, f"Ошибка цитаты: {str(e)[:60]}")
        self._apply_page_scroll()
        if not self.msgs: return self._clear_empty_preview()
        self.fit(); self.start_render()
    def on_custom_changed(self, scroll_end=False):
        if self.custom_builder is None or self.sheet is None: return
        self.custom_builder.refresh_all(scroll_end=scroll_end); self.preloaded = False; self._custom_render_gen += 1
        rtok = self._custom_render_gen
        try: self.msgs = self.custom_builder.build_messages()
        except Exception as e:
            warn("custom build messages", traceback.format_exc()); self.msgs = []; self.busy = False; self.failed = True
            self.fit(); self.sync(); show_sheet_error(self.sheet, self.provider, f"Ошибка цитаты: {str(e)[:60]}"); return
        if not self.msgs: return self._clear_empty_preview()
        self.busy = True; self.failed = False; self.sync(); run_on_ui_thread(lambda t=rtok: self._run_custom_render(t), 120)
    def _run_custom_render(self, rtok):
        if self.sheet is None or rtok != self._custom_render_gen or not self.msgs: return
        self.start_render()
    def open_redact(self, initial=False, defer_load=False):
        if self.sheet is None or self.deck is None or self.redact is not None: return False
        if self.custom_builder is not None and not self.msgs: BulletinHelper.show_error("Добавьте хотя бы одно сообщение"); return False
        if not initial and (self.busy or self.dirty):
            if self.custom_builder is not None: BulletinHelper.show_error("Подождите окончания обновления превью")
            return False
        if self.custom_builder is not None and self.custom_builder.input_box is not None:
            safe(lambda: AndroidUtilities.hideKeyboard(self.custom_builder.input_box))
        if UniversalView is None or UniversalViewDelegate is None:
            BulletinHelper.show_error("Редактор фрагментов недоступен в этой версии")
            if initial and not defer_load: self.start_render()
            return False
        self.stop_anim_preview(restore=True)
        try:
            page = self.page_wrap or self.main_page; prev_h = page.getHeight() if (not initial and page is not None) else 0
            start_h = max(dp(180), prev_h - dp(190)) if prev_h > 0 else 0
            pane = RedactPane(
                self.plugin, self.chat, self.msgs, self.redactions, self.sheet,
                self.close_redact, initial=initial, start_height=start_h,
                need_preload=not self.preloaded, on_preloaded=self.mark_preloaded,
            )
            view = pane.build(); self.redact = pane; safe(lambda: self.sheet.setCanDismissWithSwipe(False))
            if not initial: safe(self.sheet.smoothContainerViewLayout)
            if page is not None: safe(lambda: page.animate().cancel()); page.setVisibility(View.GONE)
            self.deck.addView(view, LayoutHelper.createFrame(-1, -2))
            if not initial:
                view.setAlpha(0.0); view.setTranslationX(float(dp(24)))
                view.animate().alpha(1.0).translationX(0.0).setDuration(220).setInterpolator(CubicBezierInterpolator.EASE_OUT_QUINT).start()
            if not defer_load: pane.load()
            return True
        except Exception as e:
            warn("redact pane", traceback.format_exc())
            if self.redact is not None: self.redact.destroy(); self.redact = None
            page = self.page_wrap or self.main_page
            if page is not None: page.setVisibility(View.VISIBLE)
            safe(lambda: self.sheet.setCanDismissWithSwipe(self.custom_builder is None))
            if self.custom_builder is not None: self._apply_page_scroll()
            BulletinHelper.show_error(f"Не удалось открыть редактор: {str(e)[:60]}")
            if initial and not defer_load: self.start_render()
            return False
    def close_redact(self, updated):
        pane = self.redact
        if pane is None: return
        self.redact = None; initial = pane.initial; view = pane.root; pane.destroy()
        if self.sheet is None or self.deck is None: return
        safe(self.sheet.smoothContainerViewLayout)
        if view is not None: safe(lambda: view.animate().cancel()); safe(lambda: self.deck.removeView(view))
        page = self.page_wrap or self.main_page
        if page is not None:
            safe(lambda: page.animate().cancel()); page.setVisibility(View.VISIBLE); page.setAlpha(0.0)
            page.setTranslationX(float(dp(-20)))
            page.animate().alpha(1.0).translationX(0.0).setDuration(220).setInterpolator(CubicBezierInterpolator.EASE_OUT_QUINT).start()
        safe(lambda: self.sheet.setCanDismissWithSwipe(self.custom_builder is None))
        if self.custom_builder is not None: self._apply_page_scroll()
        mask_changed = self.plugin.prefs.mask_state() != self.applied_mask
        if updated is not None:
            changed = not self.redactions.same(updated); self.redactions = updated; b_changed = False
            if self.custom_builder is not None:
                b_changed = self.custom_builder.sync_from_redactions(self.redactions, self.msgs)
                if b_changed:
                    changed = True; self.custom_builder.refresh_all(); self.preloaded = False
                    try: self.msgs = self.custom_builder.build_messages()
                    except Exception as e:
                        warn("custom sync after redact", traceback.format_exc()); self.msgs = []
                        show_sheet_error(self.sheet, self.provider, f"Ошибка цитаты: {str(e)[:60]}")
            if self.custom_builder is not None and not self.msgs: return self._clear_empty_preview()
            if changed or (mask_changed and self.has_masks()) or self.bitmap is None: self.start_render()
            elif b_changed: self.sync()
            else:
                if mask_changed: self.applied_mask = self.plugin.prefs.mask_state()
                self.sync()
        elif initial or self.bitmap is None or (mask_changed and self.has_masks()): self.start_render()
        else:
            if mask_changed: self.applied_mask = self.plugin.prefs.mask_state()
            self.sync()
    def sync_retry(self):
        view = self.retry
        if view is None: return
        show = self.failed and not self.busy and (self.dirty or self.bitmap is None); view.setClickable(show)
        if show == self.retry_shown: return
        self.retry_shown = show; animator = view.animate(); animator.cancel(); animator.withEndAction(None)
        if show: view.setVisibility(View.VISIBLE); animator.alpha(1.0).scaleX(1.0).scaleY(1.0).translationY(0.0).setDuration(200)
        else:
            animator.alpha(0.0).scaleX(0.92).scaleY(0.92).translationY(float(dp(6))).setDuration(150)
            animator.withEndAction(Runnable(lambda: self.hide_retry(view)))
        animator.setInterpolator(DecelerateInterpolator()).start()
    def hide_retry(self, view):
        if self.retry is view and not self.failed: view.setVisibility(View.GONE)
    def start_render(self):
        if self.sheet is None: return
        self.gen += 1; token = self.gen; self.busy = True; self.failed = False
        self.last_error = None; self.sync(); run_on_queue(lambda: self.render_task(token), PLUGINS_QUEUE)
    def render_task(self, token):
        if self.sheet is None or token != self.gen: return
        view_ref = full_ref = opt = dims = anim_plan = anim_ref = error = None
        try:
            need = not self.preloaded and not self.plugin.prefs.flag("hide_media"); is_st = self.plugin.prefs.flag("static_render")
            f_ms = self.frame_ms if is_st else 0; f_map = self._effective_frame_map() if is_st else None
            anim_plan, bmp, opt = self.plugin.render_preview_plan(
                self.msgs, self.chat, redactions=self.redactions, need_preload=need,
                frame_ms=f_ms, frame_map=f_map, dialog_cfg=self.active_dialog_cfg())
            if need: self.preloaded = True
            if bmp is None:
                error = "пустой результат рендера"
                if anim_plan is not None: recycle_anim_plan_overlays(anim_plan); safe(anim_plan.base_bmp.recycle); anim_plan = None
            elif self.sheet is None or token != self.gen:
                safe(bmp.recycle)
                if anim_plan is not None: recycle_anim_plan_overlays(anim_plan); safe(anim_plan.base_bmp.recycle)
                return
            else:
                if anim_plan is not None: anim_ref = BmpRef(anim_plan.base_bmp)
                dims = (bmp.getWidth(), bmp.getHeight()); full_ref = BmpRef(bmp); view_bmp = cap_preview(bmp)
                if view_bmp is bmp: full_ref.retain(); view_ref = full_ref
                else: view_ref = BmpRef(view_bmp)
        except Exception as e:
            if view_ref is not None: view_ref.release(); view_ref = None
            if full_ref is not None: full_ref.release(); full_ref = None
            if anim_ref is not None: anim_ref.release(); anim_ref = None
            elif anim_plan is not None: safe(anim_plan.base_bmp.recycle)
            if anim_plan is not None: recycle_anim_plan_overlays(anim_plan)
            anim_plan = None; warn("preview render", traceback.format_exc()); error = str(e)
        run_on_ui_thread(lambda: self.apply(view_ref, full_ref, opt, dims, error, token, anim_plan, anim_ref))
    def apply(self, view_ref, full_ref, opt, dims, error, token, anim_plan=None, anim_ref=None):
        if self.sheet is None or token != self.gen:
            if view_ref is not None: view_ref.release()
            if full_ref is not None: full_ref.release()
            if anim_plan is not None and anim_plan is not self.anim_plan: recycle_anim_plan_overlays(anim_plan)
            if anim_ref is not None: anim_ref.release()
            return
        initial = self.bitmap is None; adopted = False
        if error is None:
            try:
                self.replace(view_ref, full_ref, opt, dims, anim_plan=anim_plan, anim_ref=anim_ref); adopted = True
                self.applied = self.toggle_state()
                self.applied_mask = mask_key(opt.style, opt.mask) if opt is not None else self.plugin.prefs.mask_state()
            except Exception as e: error = str(e)
        if not adopted:
            if view_ref is not None and view_ref is not self.view_ref: view_ref.release()
            if full_ref is not None and full_ref is not self.full_ref: full_ref.release()
            if anim_plan is not None and anim_plan is not self.anim_plan: recycle_anim_plan_overlays(anim_plan)
            if anim_ref is not None: anim_ref.release()
        self.busy = False
        if error:
            self.last_error = str(error)
            if initial and self.custom_builder is None: self.dismiss(); BulletinHelper.show_error(error[:120]); return
            self.failed = True; self.dirty = True
            show_sheet_error(self.sheet, self.provider, f"Не удалось обновить превью: {error[:80]}")
        self.sync()
    def replace(self, view_ref, full_ref, opt, dims, anim_plan=None, anim_ref=None):
        same_plan = (anim_plan is not None and anim_plan is self.anim_plan)
        if same_plan:
            self.stop_anim_preview(restore=False)
            if anim_ref is not None and anim_ref is self.anim_ref: anim_ref.release()
        else:
            self.release_anim_plan()
            self.anim_plan, self.anim_ref = anim_plan, anim_ref
        job = SimpleNamespace(done=threading.Event(), data=None, error=None)
        old_view, old_full = self.view_ref, self.full_ref; self.view_ref, self.full_ref = view_ref, full_ref
        self.bitmap, self.dims, self.data, self.encode_job = view_ref.bmp, dims, None, job; self.preview_path = None
        self.image.setAlpha(0.0); self.image.setImageBitmap(view_ref.bmp)
        if old_view is not None: old_view.release()
        if old_full is not None: old_full.release()
        self.fit(); self.meta.setText(self.meta_text())
        if self.anim_plan is not None and self.anim_ref is not None and not self.plugin.prefs.flag("static_render"):
            self.start_anim_preview(self.anim_plan, self.anim_ref)
        enc_bmp = full_ref.retain()
        if enc_bmp is not None: threading.Thread(target=self.encode_task, args=(full_ref, enc_bmp, opt, job), daemon=True).start()
        else: job.done.set()
    def encode_task(self, full_ref, bmp, opt, job):
        try: job.data = encode_bitmap(bmp, opt)
        except Exception as e: warn("preview encode", traceback.format_exc()); job.error = str(e)
        finally: full_ref.release(); job.done.set()
        run_on_ui_thread(lambda: self.on_encoded(job))
    def on_encoded(self, job):
        if self.sheet is None or self.encode_job is not job: return
        if job.data is not None:
            self.data = job.data
            if self.meta is not None and not self.busy and not self.dirty: self.meta.setText(self.meta_text())
    def open_zoom(self):
        if self.busy or self.dirty or self.opening or self.bitmap is None: return
        if self.preview_path and os.path.exists(self.preview_path): return self.show_viewer(self.preview_path)
        data, job, ext = self.data, self.encode_job, self.plugin.prefs.format().ext
        if data is None and job is None: return
        self.opening = True
        def prepare():
            path = None
            try:
                payload = data
                if payload is None and job is not None: job.done.wait(15.0); payload = job.data
                if payload: path = self.plugin.write_tmp(f"p_{int(time.time() * 1000)}.{ext}", payload)
            except Exception as e: warn("zoom", e)
            run_on_ui_thread(lambda: self.finish_zoom(path, job))
        threading.Thread(target=prepare, daemon=True).start()
    def finish_zoom(self, path, job):
        self.opening = False
        if path is None or self.sheet is None or self.encode_job is not job: return
        self.preview_path = path; self.show_viewer(path)
    def show_viewer(self, path):
        try:
            viewer = PhotoViewer.getInstance()
            if viewer.isVisible(): return
            entries = ArrayList(); entries.add(MediaController.PhotoEntry(0, 0, 0, path, 0, False, 0, 0, 0))
            viewer.setParentActivity(self.activity, self.provider)
            viewer.openPhotoForSelect(entries, 0, -1, False, PhotoViewer.EmptyPhotoViewerProvider(), None)
        except Exception as e: warn("zoom", e)

