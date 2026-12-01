from src.env import (AndroidUtilities, AnimPlan, AnimSlot, Canvas, ChatActionCell, ChatMessageCell, ChatObject, Color, EXACTLY, Entry, Float, ImageLoader, Integer, MessageObject, MsgGeom, Piece, RECEIVERS, Shot, Theme, UNSPECIFIED, View, blank, box, dp, encode_bitmap, flatten, get_private_field, is_action, jint, make_warmer, math, missing_receiver, msg_anim_media_path, new_bitmap, os, rescale, round_bitmap, run_on_ui_thread, safe, set_private_field, shift, swap, tcolor, threading, tile_wallpaper, time, traceback, warn)
from src.proxies import (Delegate, attempt)
from src.redactions import (admin_bounds, cell_text_blocks, draw_shifted, extract_lines, field, fnum, forum_avatar_bounds, forward_avatar_bounds, forward_bounds, msg_key, name_avatar_bounds, name_bounds, receiver_bounds, reply_fwd_bounds, reply_image_bounds, reply_name_bounds, round_radius, span_boxes, status_bounds, utf16, via_bounds)
from src.masks import (_bmp_has_pixels, action_name_bounds, bubble_box, bubble_rad, bubble_shape, draw_mask, erase_mask_area, expand_bubble_for_boxes, merge_span_boxes, pad_box, round_path, scale_anim_slots, shift_anim_slots, shift_geoms, shift_path, split_mask_rects, tight_image_box, username_bounds)
from src.anim import (detect_media_kind, probe_media, recycle_anim_plan_overlays, render_plan_bitmap_at)
from src.entities import (album_geometry, build_quote_reply_index, find_reply_target_key, group_of, make_album, msg_source_text_u, propagated_reply_masks, strip_media)
from src.peers import (patched, prepare_messages)
from src.custom_media import (extract_custom_media_thumb)
from src.dialog_chrome import (capture_live_footer, capture_live_header, clip_and_shift_anim_slots, compute_dialog_viewport, draw_captured_chrome_bar, draw_dialog_footer, draw_dialog_header, draw_pinned_bar, draw_top_chrome_shadow, measure_dialog_footer_height, probe_client_chrome)

def compute_sticker_time_layout(p_l, p_t, p_r, p_b, time_x, time_w, outgoing, cell_w, cell_h, dp_fn, photo_bottom=None, time_h=None):
    """Keep sticker timestamp pill inside the sticker when it fits, and always expand crop bounds so it never clips.
    Matches Telegram 13.2.2 ChatMessageCell.drawTime geometry (rect around timeX..timeX+timeWidth+status).
    Returns (new_time_x, pill_left, pill_right, pill_bottom)."""
    pad_l = int(dp_fn(6))
    pad_r = int(dp_fn(10)) + (int(dp_fn(24)) if outgoing else 0)
    tw = max(0, int(time_w))
    pill_w = tw + pad_l + pad_r
    st_w = max(0, int(p_r) - int(p_l))
    margin = int(dp_fn(4))
    if st_w >= pill_w + margin:
        new_tx = int(p_r) - margin - tw - pad_r
        min_tx = int(p_l) + pad_l + int(dp_fn(2))
        if new_tx < min_tx: new_tx = min_tx
    else:
        new_tx = max(margin + pad_l, int(p_r) - tw - pad_r)
    max_tx = max(margin + pad_l, int(cell_w) - tw - pad_r - int(dp_fn(2)))
    if new_tx > max_tx: new_tx = max_tx
    pill_l = max(0, new_tx - pad_l)
    pill_r = min(int(cell_w), new_tx + tw + pad_r)
    pb = int(photo_bottom) if photo_bottom is not None else int(p_b)
    th = int(time_h) if time_h is not None else int(dp_fn(20))
    y1 = pb - int(dp_fn(23))
    pill_b = max(int(cell_h), y1 + th + int(dp_fn(2)))
    return int(new_tx), int(pill_l), int(pill_r), int(pill_b)

class Renderer:
    def __init__(self, msgs, chat, opt, redactions=None, collect=False, img_loader=None, media_loader=None):
        self.msgs, self.chat, self.opt = msgs, chat, opt; self.redactions = redactions; self.collect = collect
        self.img_loader = img_loader; self.media_loader = media_loader; self.defer_anim = False; self.overridden = set()
        self.quote_index = None; self.ctx = chat.getParentActivity(); self.provider = self.res = self.delegate = None
        self.cell = self.action = None; self.receivers = (); self._attach_bmps = {}; self.draw_errors = []
    def _active_dialog_cfg(self):
        cfg = getattr(self.opt, "dialog_cfg", None)
        return cfg if (cfg is not None and getattr(cfg, "enabled", False)) else None
    def mask_media(self, custom_path=None):
        if self.opt.style != 5: return None, None
        target = custom_path if (self.opt.mask.image_mode == 1 and custom_path) else self.opt.mask.image_path
        if not target: return None, None
        if self.media_loader is not None:
            info = self.media_loader(target)
            if info is None: return None, None
            anim_path = info.path if info.kind in ("gif", "video") else None; return info.preview_bmp, anim_path
        if self.img_loader is not None: return self.img_loader(target), None
        return None, None
    def mask_img(self, custom_path=None): return self.mask_media(custom_path)[0]
    def run_draw(self):
        pieces = []; warmers = []; limit = 6.0 + 0.7 * len(self.msgs)
        def pass_ui(missing):
            done = threading.Event(); err_box = [None]
            def draw():
                try:
                    self.draw_all(pieces, missing)
                    if missing:
                        for piece in pieces: safe(piece.bmp.recycle)
                        pieces.clear()
                        for spec in missing.values():
                            item = safe(lambda s=spec: make_warmer(s))
                            if item is not None: warmers.append(item)
                except Exception as e: err_box[0] = e; warn("UI render", traceback.format_exc())
                finally: done.set()
            run_on_ui_thread(draw)
            if not done.wait(limit): raise Exception(f"рендер не завершился за {limit:.1f}с")
            if err_box[0] is not None: raise err_box[0]
        missing = {}
        try:
            pass_ui(missing)
            if warmers:
                loader = ImageLoader.getInstance(); pending = list(warmers); deadline = time.monotonic() + 1.8
                while pending and time.monotonic() < deadline:
                    pending = [
                        (rec, key) for rec, key in pending
                        if not (safe(rec.hasImageLoaded, False)
                                or safe(lambda k=key: loader.isInMemCache(k, False), False)
                                or safe(lambda k=key: loader.isInMemCache(k, True), False))
                    ]
                    if pending: time.sleep(0.025)
                pass_ui(None)
        finally:
            if warmers:
                batch = list(warmers); warmers.clear(); run_on_ui_thread(lambda: [safe(rec.onDetachedFromWindow) for rec, _ in batch])
            if self._attach_bmps:
                leftovers = list(self._attach_bmps.values()); self._attach_bmps.clear()
                run_on_ui_thread(lambda bs=leftovers: [safe(b.recycle) for b in bs])
        return pieces
    def render_plan(self, wallpaper_bmp):
        if not self.msgs: return None, None
        self.defer_anim = True
        try: pieces = self.run_draw()
        finally: self.defer_anim = False
        if not pieces: return None, None
        count = len(pieces); final, _, slots = self.compose(pieces, wallpaper_bmp, collect_anim=True)
        if not slots: return None, self.finalize(final, count)
        opt = self.opt; factor = 1.0 if opt.sticker else opt.scale; eff_scale = 1.0
        if factor != 1.0:
            old_w, old_h = max(1, final.getWidth()), max(1, final.getHeight())
            final = swap(final, rescale(final, factor))
            sx = final.getWidth() / float(old_w); sy = final.getHeight() / float(old_h)
            eff_scale = min(sx, sy)
            if sx != 1.0 or sy != 1.0: slots = scale_anim_slots(slots, sx, sy)
        bg_fallback = safe(lambda: tcolor(Theme.key_chat_wallpaper, self.provider))
        if bg_fallback is None: bg_fallback = Color.rgb(0x18, 0x22, 0x2D)
        return AnimPlan(final, tuple(slots), count, opt, bg_fallback, eff_scale), None
    def render_bitmap_from_plan(self, plan, t_ms=0, frame_map=None):
        return render_plan_bitmap_at(plan, self.chat, t_ms=t_ms, frame_map=frame_map)
    def render_bitmap(self, wallpaper_bmp):
        plan, static_bmp = self.render_plan(wallpaper_bmp)
        if static_bmp is not None: return static_bmp
        if plan is None: return None
        try: return self.render_bitmap_from_plan(plan)
        finally: recycle_anim_plan_overlays(plan); safe(plan.base_bmp.recycle)
    def render(self, wallpaper_bmp):
        final = self.render_bitmap(wallpaper_bmp)
        if final is None: return None
        try: return encode_bitmap(final, self.opt)
        finally: safe(final.recycle)
    def render_editor(self, wallpaper_bmp):
        if not self.msgs: return None, []
        self.collect = True; pieces = self.run_draw()
        if not pieces: return None, []
        final, geoms, _ = self.compose(pieces, wallpaper_bmp); return final, geoms
    def render_dialog_feed(self, wallpaper_bmp):
        if not self.msgs: return None
        pieces = self.run_draw()
        if not pieces: return None
        try:
            width, _ = self.surface()
            placed, y, min_y, max_y = [], 0, 0, 0
            for index, piece in enumerate(pieces):
                top = y - piece.inset; min_y, max_y = min(min_y, top), max(max_y, top + piece.bmp.getHeight())
                placed.append((piece, top)); y += piece.height + (dp(2) if index < len(pieces) - 1 else 0)
            feed_pad = dp(10); feed_h = max(1, max_y - min_y) + feed_pad * 2
            feed = new_bitmap(width, feed_h); canvas = Canvas(feed)
            if self.opt.bg_type == 2 and self.opt.bg_color & 0xFF000000: canvas.drawColor(jint(self.opt.bg_color))
            elif wallpaper_bmp is not None: tile_wallpaper(canvas, wallpaper_bmp, width, feed_h, 0)
            else: canvas.drawColor(jint(tcolor(Theme.key_chat_wallpaper, self.provider)))
            for piece, top in placed:
                canvas.drawBitmap(piece.bmp, 0.0, float(feed_pad + top - min_y), None)
            return feed
        finally:
            for piece in pieces: safe(piece.bmp.recycle)
    def neighbours(self, msgs):
        last = len(msgs) - 1
        def same(a, b):
            return (not is_action(a) and not is_action(b) and a.getSenderId() == b.getSenderId()
                    and bool(safe(a.isOutOwner, False)) == bool(safe(b.isOutOwner, False))
                    and abs(a.messageOwner.date - b.messageOwner.date) < 300)
        rows = []
        for index, msg in enumerate(msgs):
            try: rows.append((msg, index < last and same(msgs[index + 1], msg), index > 0 and same(msg, msgs[index - 1])))
            except Exception as e: warn("neighbours", e)
        return rows
    def surface(self):
        list_view = safe(self.chat.getChatListView)
        list_width = (list_view.getMeasuredWidth() or list_view.getWidth()) if list_view is not None else 0
        return max(1, list_width, AndroidUtilities.displaySize.x), max(1, AndroidUtilities.displaySize.y)
    def show_out_sender(self, msg):
        if not safe(msg.isOutOwner, False): return False
        if self._active_dialog_cfg() is not None: return False
        if self.opt.show_pm_sender and self.chat.getCurrentChat() is None: return True
        return msg_key(msg) in self.overridden
    def force_avatar_keys(self, entries):
        if self._active_dialog_cfg() is not None: return set()
        chat_obj = self.chat.getCurrentChat(); in_pm = chat_obj is None
        pm_chat = (chat_obj is not None) or bool(self.opt.show_pm_sender); keys = set()
        for entry in entries:
            msg = entry.msg
            if is_action(msg) or entry.top_near: continue
            mkey = msg_key(msg); out_owner = bool(safe(msg.isOutOwner, False))
            if out_owner:
                if (self.opt.show_pm_sender and in_pm) or (mkey in self.overridden): keys.add(mkey)
            elif (in_pm and self.opt.show_pm_sender) or ((mkey in self.overridden) and not pm_chat): keys.add(mkey)
        return keys
    def plan(self, rows, width):
        hide_av = self.opt.anon_avatar and self.opt.style == 4; units, index = [], 0
        while index < len(rows):
            gid = 0 if self.opt.hide_media else group_of(rows[index][0]); end = index + 1
            while gid and end < len(rows) and group_of(rows[end][0]) == gid: end += 1
            run = rows[index:end]; group = make_album(run) if gid and len(run) > 1 else None
            need_out_col = (not hide_av) and any(self.show_out_sender(m) for m, _, _ in run)
            avail_w = max(dp(120), width - (dp(48) if need_out_col else 0))
            album_width = max(1, min(avail_w, AndroidUtilities.displaySize.x or avail_w))
            geometry = safe(lambda: album_geometry(group, album_width)) if group is not None else None
            if not geometry or len(geometry) != len(run):
                units.extend([Entry(msg, bottom, top, None, None, None, 0, width)] for msg, bottom, top in run)
            else:
                unit = []
                for position, (msg, _, _) in enumerate(run):
                    pos = group.posArray.get(position); row, x, cell_width = geometry[position]
                    if group.isDocuments: bottom, top = run[-1][1], run[0][2]
                    else:
                        bottom = run[-1][1] if pos.flags & MessageObject.POSITION_FLAG_BOTTOM else True
                        top = run[0][2] if pos.flags & MessageObject.POSITION_FLAG_TOP else True
                    unit.append(Entry(msg, bottom, top, group, pos, row, x, cell_width))
                units.append(unit)
            index = end
        return units
    def draw_all(self, pieces, missing=None):
        chat = self.chat; self.draw_errors = []; self.provider = chat.getResourceProvider()
        self.res = (chat.ensure_shared_resources()
                    if hasattr(chat, "ensure_shared_resources")
                    else safe(lambda: get_private_field(chat, "sharedResources")))
        if self.res is None: raise Exception("Не инициализированы ресурсы ChatMessageCell")
        if self.provider is None and not getattr(chat, "is_custom_chat", False): return
        src = self.msgs
        if self.redactions is not None and not self.collect and self.redactions.excluded_msgs:
            kept = [m for m in src if msg_key(m) not in self.redactions.excluded_msgs]
            if kept: src = kept
        src, self.overridden = prepare_messages(
            src, self.opt, self.redactions, chat.getCurrentAccount(),
            chat_obj=chat.getCurrentChat(), cur_user=safe(chat.getCurrentUser))
        msgs = strip_media(src, chat.getCurrentAccount()) if self.opt.hide_media else src
        self.quote_index = build_quote_reply_index(msgs); rows = self.neighbours(msgs)
        if not rows: return
        self.delegate = Delegate(chat, anon_nick=self.opt.anon_nick); width, screen_h = self.surface()
        try:
            for unit in self.plan(rows, width):
                with patched(
                    [entry.msg for entry in unit],
                    self.opt,
                    self.force_avatar_keys(unit),
                    {msg_key(entry.msg) for entry in unit if entry.top_near},
                ):
                    shots = [shot for shot in (self.draw_entry(entry, width, screen_h, missing) for entry in unit) if shot]
                    if missing:
                        for shot in shots: safe(shot.bmp.recycle)
                        continue
                    if unit[0].group is None:
                        pieces.extend(Piece(shot.bmp, shot.left, shot.right, shot.height, shot.inset, shot.geoms, shot.anim_slots) for shot in shots)
                    elif shots: self.compose_album(shots, unit, width, pieces)
            if not pieces and not missing and self.draw_errors: raise Exception(self.draw_errors[0])
        finally:
            for cell in (self.cell, self.action):
                if cell is not None: safe(cell.onDetachedFromWindow)
            self.cell = self.action = None; self.receivers = ()
            if not missing:
                for abmp in self._attach_bmps.values(): safe(abmp.recycle)
                self._attach_bmps.clear()
    def draw_entry(self, entry, width, screen_h, missing=None):
        msg = entry.msg
        try:
            if is_action(msg): return self.draw_action(msg, width, screen_h, missing)
            return self.draw_message(entry, width, screen_h, missing)
        except Exception as e: self.draw_errors.append(str(e)[:80]); warn(f"message {safe(msg.getId, '?')} skipped", e); return None
    def message_cell(self):
        if self.cell is None:
            chat, user = self.chat.getCurrentChat(), self.chat.getCurrentUser()
            cell = ChatMessageCell(self.ctx, self.chat.getCurrentAccount(), True, self.res, self.provider); cell.onAttachedToWindow()
            dcfg = self._active_dialog_cfg()
            cell.setDelegate(self.delegate)
            if dcfg is not None:
                cell.isChat = (dcfg.chat_type == "group")
                cell.isBot = False
                cell.isMegagroup = (dcfg.chat_type == "group")
            else:
                cell.isChat = (chat is not None) or bool(self.opt.show_pm_sender)
                cell.isBot = user is not None and bool(user.bot)
                cell.isMegagroup = chat is not None and ChatObject.isChannel(chat) and bool(chat.megagroup)
            cell.drawingToBitmap = True
            cell.setFullyDraw(True)
            self.receivers = tuple(r for r in (get_private_field(cell, name) for name in RECEIVERS) if r is not None)
            for receiver in self.receivers: receiver.setAllowLoadingOnAttachedOnly(False)
            self.cell = cell
        return self.cell
    def _apply_masks(self, canvas, bmp, items):
        slots = []; erases = []; draws = []
        for item in items:
            bounds, erase_b, m_ink, circle, radius, fill_bg, shape, img_path, src_rect, allow_sample = item
            if self.opt.style == 5:
                if erase_b: erases.append((erase_b, m_ink, circle, radius, fill_bg, shape, allow_sample))
                if bounds:
                    img, anim_path = self.mask_media(img_path)
                    if self.defer_anim and anim_path:
                        slots.append(AnimSlot(bounds, erase_b, anim_path, src_rect, circle, radius, fill_bg, shape))
                    else: draws.append((bounds, m_ink, circle, radius, fill_bg, shape, img, src_rect, allow_sample))
            elif bounds: draws.append((bounds, m_ink, circle, radius, fill_bg, shape, None, src_rect, allow_sample))
        for eb, m_ink, circle, radius, fill_bg, shape, allow_sample in erases:
            erase_mask_area(canvas, bmp, eb, ink=m_ink, bg=fill_bg, shape=shape, radius=radius, circle=circle, allow_sample=allow_sample)
        for bounds, m_ink, circle, radius, fill_bg, shape, img, src_rect, allow_sample in draws:
            draw_mask(canvas, bmp, bounds, self.opt.style, m_ink, circle=circle, radius=radius,
                      bg=fill_bg, shape=shape, cfg=self.opt.mask, img=img, src_rect=src_rect,
                      erase_bounds=False if self.opt.style == 5 else None,
                      draw_image=True, allow_sample=allow_sample)
        return tuple(slots)
    def draw_message(self, entry, width, screen_h, missing=None):
        msg, pos, opt = entry.msg, entry.pos, self.opt; cell = self.message_cell(); outgoing = bool(safe(msg.isOutOwner, False))
        dcfg = self._active_dialog_cfg(); mkey = msg_key(msg)
        in_pm = (dcfg.chat_type == "pm") if dcfg is not None else (self.chat.getCurrentChat() is None)
        hide_av = opt.anon_avatar and opt.style == 4
        out_col = outgoing and self.show_out_sender(msg) and not hide_av
        if dcfg is not None: need_sender_avatar = (not outgoing and dcfg.chat_type == "group")
        else: need_sender_avatar = out_col or (not outgoing and ((in_pm and opt.show_pm_sender) or (mkey in self.overridden)))
        w = int(entry.width) if entry.width else width; cell_w = max(dp(120), w - dp(48)) if (pos is None and out_col) else w
        cell.setParentViewSize(width, screen_h); cell.setMessageObject(msg, entry.group, entry.bottom_near, entry.top_near, False)
        if entry.top_near and entry.group is None and bool(field(cell, "drawNameLayout")):
            safe(lambda: set_private_field(cell, "drawNameLayout", False)); safe(lambda: set_private_field(cell, "nameLayout", None))
            safe(lambda: set_private_field(cell, "namesOffset", Integer(0)))
        if dcfg is not None and dcfg.chat_type == "pm" and bool(field(cell, "drawNameLayout")):
            safe(lambda: set_private_field(cell, "drawNameLayout", False)); safe(lambda: set_private_field(cell, "nameLayout", None))
            safe(lambda: set_private_field(cell, "namesOffset", Integer(0)))
        cell.measure(View.MeasureSpec.makeMeasureSpec(cell_w, EXACTLY), View.MeasureSpec.makeMeasureSpec(0, UNSPECIFIED))
        h = cell.getMeasuredHeight()
        if h <= 0: return None
        cell.layout(0, 0, cell_w, h)
        if dcfg is not None and dcfg.chat_type == "pm":
            cell.isAvatarVisible = False
        elif (need_sender_avatar or (not outgoing and getattr(msg, "customAvatarDrawable", None) is not None)) and not entry.bottom_near and not cell.isAvatarVisible:
            cell.isAvatarVisible = True; safe(lambda: cell.setAvatar(msg))
        decor = self.decor_bottom(cell, entry.group, pos) if pos is not None else 0
        on_media = bool(safe(cell.shouldDrawTimeOnMedia, False)); rx = getattr(cell, "reactionsLayoutInBubble", None)
        small_rx = not opt.hide_reactions and rx is not None and bool(getattr(rx, "isSmall", False)) and not bool(getattr(rx, "isEmpty", True))
        if opt.hide_status:
            set_private_field(cell, "animateFromStatusDrawableParams", Integer(0))
            set_private_field(cell, "animateToStatusDrawableParams", Integer(0))
            set_private_field(cell, "statusDrawableProgress", Float(1.0))
            set_private_field(cell, "statusDrawableAnimationInProgress", True); set_private_field(cell, "viewsLayout", None)
            set_private_field(cell, "repliesLayout", None)
            if outgoing and not opt.hide_time:
                if on_media:
                    if not field(cell, "isPinned") and cell.timeLayout is not None:
                        delta = min(dp(18), max(0, int(cell.timeWidth))); cell.timeX = jint(int(cell.timeX) + delta)
                        cell.timeWidth = jint(int(cell.timeWidth) - delta)
                else: cell.timeX = jint(int(cell.timeX) + dp(17))
        if opt.hide_time:
            has_views = not opt.hide_status and field(cell, "viewsLayout") is not None
            has_replies = not opt.hide_status and field(cell, "repliesLayout") is not None
            has_checks = outgoing and not opt.hide_status; has_pinned = bool(field(cell, "isPinned"))
            if not (small_rx or has_views or has_replies or has_checks or has_pinned): cell.timeLayout = None
            else:
                if on_media and has_checks and not (small_rx or has_views or has_replies or has_pinned):
                    tw = max(0, int(field(cell, "timeTextWidth") or 0)); delta = min(tw, max(0, int(cell.timeWidth)))
                    cell.timeX = jint(int(cell.timeX) + delta); cell.timeWidth = jint(int(cell.timeWidth) - delta)
                cell.timeLayout = blank(cell.timeLayout)
        hidden_name = opt.anon_nick and not opt.fake_name and opt.style == 4 and bool(field(cell, "drawNameLayout"))
        if hidden_name: set_private_field(cell, "drawNameLayout", False)
        if rx is not None: rx.y = jint(0)
        safe(lambda: cell.setVisiblePart(0, h, screen_h, 0.0, 0.0, width, screen_h, 0, 0, 0)); loader = ImageLoader.getInstance()
        for receiver in self.receivers: safe(lambda: loader.loadImageForImageReceiver(receiver))
        populated_rec = None; attach = getattr(getattr(msg, "messageOwner", None), "attachPath", None)
        if attach and os.path.isfile(str(attach)):
            photo_rec = safe(cell.getPhotoImage)
            if photo_rec is not None and safe(photo_rec.hasImageSet, False) and not safe(photo_rec.hasImageLoaded, False):
                akind = ("sticker" if safe(msg.isSticker, False)
                         else ("round" if safe(msg.isRoundVideo, False)
                               else ("gif" if safe(msg.isGif, False)
                                     else ("video" if safe(msg.isVideo, False) else "photo"))))
                ckey = (str(attach), akind); local_bmp = self._attach_bmps.get(ckey)
                if local_bmp is None or safe(local_bmp.isRecycled, True):
                    local_bmp = safe(lambda a=ckey[0], k=akind: extract_custom_media_thumb(a, k))
                    if local_bmp is not None: self._attach_bmps[ckey] = local_bmp
                if local_bmp is not None and safe(lambda b=local_bmp: (photo_rec.setImageBitmap(b), True), False): populated_rec = photo_rec
        if missing is not None:
            for receiver in self.receivers:
                if receiver is populated_rec: continue
                spec = missing_receiver(receiver)
                if spec is not None: missing[spec[2]] = spec
            if missing: return None
        if msg.type == MessageObject.TYPE_POLL:
            buttons = safe(cell.getPollButtons)
            if buttons is not None and buttons.size() > 0: cell.firstVisiblePollButton = 0; cell.lastVisiblePollButton = buttons.size() - 1
        left, right = 0, (w if pos is None else max(1, width - int(entry.x)))
        bounds_left, bounds_right = cell.getBoundsLeft(), cell.getBoundsRight()
        if (hide_av and not outgoing and cell.isAvatarVisible) or (out_col and cell.isAvatarVisible and not safe(msg.hasInlineBotButtons, False)):
            bg_left = safe(cell.getBackgroundDrawableLeft, 0) or 0
            if bg_left > bounds_left: bounds_left = max(0, bg_left - (0 if out_col else dp(6)))
        if bounds_right > bounds_left: left = max(0, bounds_left); right = min(w, max(left + 1, bounds_right))
        extra = dp(64) + (dp(170) if msg.messageOwner.reply_to is not None else 0) if outgoing else 0; left = max(0, left - dp(14))
        right = min(w, max(left + 1, right + extra))
        is_sticker_msg = bool(safe(msg.isAnyKindOfSticker, False) or safe(msg.isSticker, False))
        if is_sticker_msg and not opt.hide_time and getattr(cell, "timeLayout", None) is not None:
            st_photo = safe(cell.getPhotoImage)
            st_bounds = receiver_bounds(st_photo) if st_photo is not None else None
            if st_bounds is not None:
                cur_tx = int(safe(lambda: int(cell.timeX), 0) or 0)
                cur_tw = int(safe(lambda: int(cell.timeWidth), 0) or 0)
                if cur_tw > 0:
                    ph_bot = safe(cell.getPhotoBottom, None)
                    new_tx, pill_l, pill_r, pill_b = compute_sticker_time_layout(
                        st_bounds[0], st_bounds[1], st_bounds[2], st_bounds[3],
                        cur_tx, cur_tw, outgoing, cell_w, h, dp, photo_bottom=ph_bot,
                    )
                    safe(lambda: setattr(cell, "timeX", jint(new_tx)))
                    left = min(left, max(0, pill_l - dp(4)))
                    right = min(w, max(right, pill_r + dp(4)))
                    if pill_b > h: h = pill_b
        pinned_bottom = bool(safe(cell.drawPinnedBottom, entry.bottom_near))
        force_avatar = (
            False if (dcfg is not None and dcfg.chat_type == "pm")
            else (bool(getattr(msg, "forceAvatar", False)) or getattr(msg, "customAvatarDrawable", None) is not None)
        )
        if out_col:
            if pos is not None:
                corner_ok = bool(pos.flags & MessageObject.POSITION_FLAG_BOTTOM) and (
                    bool(pos.flags & MessageObject.POSITION_FLAG_RIGHT) or entry.group.isDocuments)
                avatar_slot = corner_ok and not entry.bottom_near
            else: avatar_slot = not entry.bottom_near
        else:
            avatar_slot = not outgoing and not entry.bottom_near and (not pinned_bottom or force_avatar)
            if pos is not None and (not cell.isAvatarVisible or not (pos.flags & MessageObject.POSITION_FLAG_BOTTOM)): avatar_slot = False
        draw_avatar = cell.isAvatarVisible and avatar_slot; avatar_size = dp(42); avatar_y = h - avatar_size - dp(4)
        inset = -avatar_y if draw_avatar and not hide_av and avatar_y < 0 else 0
        red = self.redactions if not self.collect else None; defer_anim_media = None; defer_is_sticker = False
        hide_photo_rec = None; hide_photo_alpha = 1.0
        if self.defer_anim and not opt.hide_media and (red is None or mkey not in red.hidden_msgs):
            m_path = msg_anim_media_path(msg, self.chat.getCurrentAccount())
            if m_path:
                mkind = detect_media_kind(m_path)[0]
                if mkind in ("gif", "video", "tgs"):
                    is_st = (mkind == "tgs" or is_sticker_msg); can_defer = True
                    if is_st:
                        minfo = self.media_loader(m_path) if self.media_loader is not None else probe_media(m_path)
                        can_defer = bool(minfo is not None and _bmp_has_pixels(getattr(minfo, "preview_bmp", None)))
                    if can_defer:
                        defer_anim_media = m_path; defer_is_sticker = is_st
                        ph_rec = safe(cell.getPhotoImage)
                        if ph_rec is not None and safe(ph_rec.hasImageSet, False):
                            hide_photo_rec = ph_rec
                            hide_photo_alpha = float(safe(ph_rec.getAlpha, 1.0) or 1.0)
                            safe(lambda: ph_rec.setVisible(False, False))
                            safe(lambda: ph_rec.setAlpha(0.0))
        bmp_w = max(1, width - int(entry.x)) if pos is not None else w; bmp = new_bitmap(bmp_w, h + inset); canvas = Canvas(bmp)
        try:
            if pos is None and safe(cell.drawBackgroundInParent, False):
                attempt("background", lambda: draw_shifted(
                    canvas, inset + cell.getPaddingTop(), lambda: cell.drawBackgroundInternal(canvas, True)))
            draw_shifted(canvas, inset, lambda: cell.draw(canvas))
            if pos is not None: draw_shifted(canvas, inset + cell.getPaddingTop(), lambda: self.group_extras(canvas, cell, pos))
        finally:
            if hide_photo_rec is not None:
                safe(lambda: hide_photo_rec.setAlpha(float(hide_photo_alpha)))
                safe(lambda: hide_photo_rec.setVisible(True, False))
        bg = None
        if pos is not None:
            pad_top = cell.getPaddingTop()
            bg = safe(lambda: box(cell.getBackgroundDrawableLeft(), pad_top + cell.getBackgroundDrawableTop(),
                                  cell.getBackgroundDrawableRight(), pad_top + cell.getBackgroundDrawableBottom()))
        receiver = cell_avatar = manual_avatar = None
        if draw_avatar and not hide_av:
            receiver = cell.getAvatarImage()
            if out_col:
                av_x = max(0, bmp_w - dp(6) - avatar_size)
                if receiver is not None:
                    def paint_out_avatar():
                        receiver.setImageCoords(av_x, avatar_y, avatar_size, avatar_size); receiver.setVisible(True, False)
                        receiver.draw(canvas)
                    draw_shifted(canvas, inset, paint_out_avatar)
                manual_avatar = (av_x, avatar_y + inset, av_x + avatar_size, avatar_y + avatar_size + inset)
                right = min(bmp_w, max(right, manual_avatar[2] + dp(6)))
            else:
                cell_avatar = shift(receiver_bounds(receiver), inset)
                if (not pinned_bottom or force_avatar) and receiver is not None:
                    if not opt.anon_avatar or opt.style in (0, 1):
                        def paint_avatar():
                            receiver.setImageCoords(dp(6), avatar_y, avatar_size, avatar_size); receiver.setVisible(True, False)
                            receiver.draw(canvas)
                        draw_shifted(canvas, inset, paint_avatar)
                    manual_avatar = (dp(6), avatar_y + inset, dp(6) + avatar_size, avatar_y + avatar_size + inset)
        avatar_bounds = manual_avatar or cell_avatar
        if not out_col:
            for bounds in (cell_avatar, manual_avatar):
                if bounds: left = max(0, min(left, bounds[0] - dp(6)))
        masks = []
        ink = safe(lambda: tcolor(Theme.key_chat_messageTextOut if outgoing else Theme.key_chat_messageTextIn, self.provider))
        raw_bg = safe(lambda: field(cell, "drawBackground"))
        has_bubble = ((True if raw_bg is None else bool(raw_bg))
                      and not safe(msg.shouldDrawWithoutBackground, False)
                      and not safe(msg.isRoundVideo, False)
                      and not safe(msg.isSticker, False))
        msg_bg = safe(lambda: tcolor(Theme.key_chat_outBubble if outgoing else Theme.key_chat_inBubble, self.provider)) if has_bubble else None
        has_prop = False
        if not self.collect and red is not None and self.quote_index is not None and mkey not in red.hidden_msgs:
            tkey_probe = find_reply_target_key(msg, self.quote_index)
            has_prop = (tkey_probe is not None and tkey_probe != mkey and tkey_probe not in red.excluded_msgs
                        and (tkey_probe in red.hidden_msgs or (mkey not in red.reply_edits and bool(red.spans.get(tkey_probe)))))
        has_red = red is not None and (mkey in red.hidden_msgs or bool(red.spans.get(mkey)) or has_prop)
        text_blocks = cell_text_blocks(cell, msg, inset) if (self.collect or has_red) else ()
        reply_img_box = shift(reply_image_bounds(cell), inset) if (self.collect or has_prop) else None
        need_box = self.collect or (red is not None and mkey in red.hidden_msgs) or (
            opt.style == 5 and (opt.anon_nick or opt.anon_usernames or has_red))
        bbox = bubble_box(cell, inset, left, right, h) if need_box else None
        bshape, bbox = bubble_shape(cell, msg, inset, bbox, pos, entry.top_near, entry.bottom_near) if need_box else (None, None)
        span_clip = bshape if (opt.style == 5 and has_bubble and pos is None) else None
        anim_slots = ()
        if opt.anon_nick or opt.anon_avatar or opt.anon_usernames or has_red:
            av_bg = safe(lambda: tcolor(
                Theme.key_chat_outBubble if outgoing else Theme.key_chat_inBubble, self.provider)) if opt.style in (2, 3, 5) else None
            pending = []
            def mask(bounds, circle=False, radius=None, fill_bg=None, shape=None, img_path=None, src_rect=None,
                     erase_bounds=None, allow_sample=True):
                if not bounds and not erase_bounds: return
                pending.append((bounds, erase_bounds, ink, circle, radius, fill_bg, shape, img_path, src_rect, allow_sample))
            def mask_boxes(boxes, img_path=None):
                nonlocal bbox, bshape, span_clip, left, right
                if not boxes: return
                if opt.style == 5:
                    for eb in boxes: mask(None, fill_bg=msg_bg, shape=span_clip, erase_bounds=pad_box(eb, 1, dp(1)), allow_sample=True)
                    if opt.mask.image_span_mode == 1:
                        merged = merge_span_boxes(boxes, opt.mask.image_thickness, opt.mask.image_width)
                        img_boxes = [merged] if merged else []
                        if has_bubble and bbox is not None and img_boxes and pos is None:
                            bbox, bshape = expand_bubble_for_boxes(canvas, bbox, bshape, img_boxes, msg_bg); span_clip = bshape
                            left = min(left, bbox[0] - dp(4)); right = max(right, bbox[2] + dp(4))
                            for idx_p, item_p in enumerate(pending):
                                if item_p[6] is not None: pending[idx_p] = item_p[:6] + (span_clip,) + item_p[7:]
                    else: img_boxes = [tight_image_box(b, opt.mask.image_thickness, opt.mask.image_width) or b for b in boxes]
                    preview_bmp, _ = self.mask_media(img_path)
                    for bounds, src_rect in split_mask_rects(img_boxes, preview_bmp):
                        mask(bounds, fill_bg=msg_bg, shape=span_clip, img_path=img_path, src_rect=src_rect,
                             erase_bounds=False, allow_sample=True)
                else:
                    for bounds in boxes: mask(bounds, img_path=img_path)
            if opt.anon_usernames:
                u_pad = 0 if opt.style == 5 else None
                for bounds in safe(lambda: username_bounds(cell, msg, pad=u_pad), []):
                    b = shift(bounds, inset)
                    if opt.style == 5:
                        mask(tight_image_box(b, opt.mask.image_thickness, opt.mask.image_width) or b,
                             fill_bg=msg_bg, shape=span_clip, erase_bounds=pad_box(b, 1, dp(1)), allow_sample=True)
                    else: mask(b)
            if opt.anon_nick:
                names = [safe(lambda: reply_fwd_bounds(cell))]
                if not hidden_name: names.append(safe(lambda: via_bounds(cell)))
                if opt.fake_name:
                    r_layout = field(cell, "replyNameLayout")
                    if r_layout is not None and str(r_layout.getText()).strip() != opt.fake_name:
                        names.append(safe(lambda: reply_name_bounds(cell)))
                    if msg.type == MessageObject.TYPE_STORY: names.append(safe(lambda: forward_bounds(cell)))
                else:
                    names.extend(safe(lambda: getter(cell)) for getter in (reply_name_bounds, forward_bounds))
                    if not hidden_name: names.extend(safe(lambda: getter(cell)) for getter in (name_bounds, status_bounds, admin_bounds))
                for bounds in names:
                    b = shift(bounds, inset)
                    if opt.style == 5 and b:
                        mask(tight_image_box(b, opt.mask.image_thickness, opt.mask.image_width) or b,
                             fill_bg=msg_bg, shape=span_clip, erase_bounds=pad_box(b, 1, dp(1)), allow_sample=True)
                    else: mask(b)
            if opt.anon_avatar:
                if avatar_bounds and not hide_av:
                    mask(avatar_bounds, circle=True, radius=round_radius(receiver, avatar_bounds), fill_bg=av_bg, allow_sample=(av_bg is None))
                for getter in (name_avatar_bounds, lambda c: forum_avatar_bounds(c, msg)):
                    mask(shift(safe(lambda: getter(cell)), inset), circle=True)
                if not opt.anon_nick: mask(shift(safe(lambda: forward_avatar_bounds(cell)), inset), circle=True)
            if has_red:
                if mkey in red.hidden_msgs:
                    mask(bbox, radius=bubble_rad(), fill_bg=msg_bg, shape=bshape, img_path=red.msg_image(mkey), allow_sample=(msg_bg is None))
                else:
                    span_pad = 0 if opt.style == 5 else dp(2)
                    for src, s, e in red.spans.get(mkey, ()):
                        boxes = []
                        for source, layout, char_off, ox, oy in text_blocks:
                            if source == src: boxes.extend(span_boxes(layout, [(s - char_off, e - char_off)], ox, oy, pad=span_pad))
                        mask_boxes(boxes, img_path=red.span_image(mkey, src, s, e))
                    if has_prop:
                        reply_u = "".join(utf16(l.getText()) for s_n, l, _, _, _ in text_blocks if s_n == "reply")
                        hide_all, proj_spans = propagated_reply_masks(mkey, msg, reply_u, red, self.quote_index, opt.mask.image_mode)
                        if hide_all is not None:
                            _, r_img_path = hide_all; all_r_boxes = []
                            for s_n, l, _, ox, oy in text_blocks:
                                if s_n == "reply":
                                    rl = len(utf16(l.getText()))
                                    if rl > 0: all_r_boxes.extend(span_boxes(l, [(0, rl)], ox, oy, pad=span_pad))
                            mask_boxes(all_r_boxes, img_path=r_img_path)
                            if reply_img_box:
                                mask(reply_img_box, radius=dp(6), fill_bg=msg_bg, shape=span_clip, img_path=r_img_path, allow_sample=True)
                        for rs, re_, p_img in proj_spans:
                            boxes = []
                            for s_n, l, _, ox, oy in text_blocks:
                                if s_n == "reply": boxes.extend(span_boxes(l, [(rs, re_)], ox, oy, pad=span_pad))
                            mask_boxes(boxes, img_path=p_img)
            if pos is not None: masks = pending
            elif pending: anim_slots = self._apply_masks(canvas, bmp, pending)
        if defer_anim_media:
            photo = safe(cell.getPhotoImage)
            p_bounds = shift(receiver_bounds(photo), inset) if (photo is not None and safe(photo.hasImageSet, False)) else None
            if p_bounds:
                is_round = bool(safe(msg.isRoundVideo, False)); p_rad = None if is_round else round_radius(photo, p_bounds)
                fit_mode = "contain" if defer_is_sticker else "cover"
                ov_entry = None
                if (on_media or defer_is_sticker) and (not opt.hide_time or small_rx):
                    pw, ph_h = p_bounds[2] - p_bounds[0], p_bounds[3] - p_bounds[1]
                    if pw > 0 and ph_h > 0:
                        ov_bmp = new_bitmap(pw, ph_h)
                        try:
                            ov_c = Canvas(ov_bmp)
                            ov_c.save()
                            ov_c.translate(float(-p_bounds[0]), float(inset - p_bounds[1]))
                            if not opt.hide_time:
                                safe(lambda: cell.drawTime(ov_c, 1.0, True))
                            if small_rx:
                                safe(lambda: cell.drawReactionsLayout(ov_c, 1.0, None))
                            ov_c.restore()
                            if _bmp_has_pixels(ov_bmp):
                                ov_entry = (p_bounds[0], p_bounds[1], pw, ph_h, ov_bmp)
                            else:
                                safe(ov_bmp.recycle)
                        except Exception:
                            safe(ov_bmp.recycle)
                m_slot = AnimSlot(
                    p_bounds, None, defer_anim_media, None, is_round, p_rad, None, None,
                    is_media=True, slot_key=mkey, fit_mode=fit_mode, overlay_bmp=ov_entry,
                )
                anim_slots = (m_slot,) + tuple(anim_slots)
        geoms = ()
        if self.collect:
            lines = []
            for source, layout, char_off, ox, oy in text_blocks:
                lines.extend(safe(lambda: extract_lines(source, layout, char_off, ox, oy), []))
            _, body_u, _ = msg_source_text_u(msg)
            reply_u = "".join(utf16(l.getText()) for s_n, l, _, _, _ in text_blocks if s_n == "reply")
            tkey = find_reply_target_key(msg, self.quote_index) if self.quote_index is not None else None
            rt = getattr(getattr(msg, "messageOwner", None), "reply_to", None)
            is_q = bool(rt is not None and (int(getattr(rt, "flags", 0) or 0) & 64) and getattr(rt, "quote_text", None) is not None)
            q_u = utf16(getattr(rt, "quote_text", None) or "") if is_q else ""
            raw_off = getattr(rt, "quote_offset", None) if rt is not None else None
            q_off = int(raw_off) if raw_off is not None else -1; reply_meta = (body_u, tkey, reply_u, is_q, q_u, q_off)
            geoms = (MsgGeom(mkey, bbox, bshape, outgoing, False, ink, msg_bg, lines, reply_img_box, reply_meta),)
        return Shot(bmp, left, right, h, inset, entry.x, entry.row, decor, bg, masks, geoms, anim_slots)
    def group_extras(self, canvas, cell, pos):
        flags = pos.flags; left_column = flags & MessageObject.POSITION_FLAG_LEFT
        if pos.last: attempt("album time", lambda: cell.drawTime(canvas, 1.0, True))
        if pos.minX == 0 and pos.minY == 0: attempt("album name", lambda: cell.hasNameLayout() and cell.drawNamesLayout(canvas, 1.0))
        attempt("album caption", lambda: flags & cell.captionFlag() and cell.drawCaptionLayout(canvas, not left_column, 1.0))
        if flags & MessageObject.POSITION_FLAG_BOTTOM and left_column:
            if self.opt.hide_reactions: attempt("album comments", lambda: cell.drawCommentLayout(canvas, 1.0))
            else: attempt("album reactions", lambda: (cell.drawCommentLayout(canvas, 1.0), cell.drawReactionsLayout(canvas, 1.0, None)))
    def decor_bottom(self, cell, group, pos):
        try:
            siblings = getattr(pos, "siblingHeights", None)
            if siblings is None or len(siblings) == 0: return 0
            max_height = max(AndroidUtilities.displaySize.x, AndroidUtilities.displaySize.y) * 0.5
            extra = cell.getExtraInsetHeight() + sum(math.ceil(max_height * float(h)) for h in siblings)
            extra += (pos.maxY - pos.minY) * int(round(7 * AndroidUtilities.density))
            for index in range(group.posArray.size()):
                other = group.posArray.get(index)
                if other.minY != pos.minY or (other.minX == pos.minX and other.maxX == pos.maxX and other.maxY == pos.maxY): continue
                extra -= math.ceil(max_height * other.ph) - dp(4); break
            return -extra
        except Exception as e: warn("album inset", e); return 0
    def action_cell(self):
        if self.action is None:
            chat = self.chat.getCurrentChat(); cell = ChatActionCell(self.ctx, False, self.provider); cell.onAttachedToWindow()
            safe(lambda: setattr(cell, "isForum", chat is not None and ChatObject.isForum(chat)))
            safe(lambda: setattr(cell, "isMonoForum", chat is not None and ChatObject.isMonoForum(chat)))
            safe(lambda: cell.setShowTopic(True)); self.action = cell
        return self.action
    def draw_action(self, msg, width, screen_h, missing=None):
        cell = self.action_cell(); cell.setMessageObject(msg, True); photo = cell.getPhotoImage()
        if photo is not None:
            photo.setAllowLoadingOnAttachedOnly(False); ImageLoader.getInstance().loadImageForImageReceiver(photo)
            if missing is not None:
                spec = missing_receiver(photo)
                if spec is not None: missing[spec[2]] = spec
        if missing: return None
        cell.measure(View.MeasureSpec.makeMeasureSpec(width, EXACTLY), View.MeasureSpec.makeMeasureSpec(0, UNSPECIFIED))
        h = cell.getMeasuredHeight()
        if h <= 0: return None
        cell.layout(0, 0, width, h); safe(lambda: cell.setVisiblePart(0.0, screen_h))
        hide_photo = self.opt.anon_avatar and self.opt.style == 4 and not msg.isDateObject and photo is not None
        if hide_photo: photo.setVisible(False, False)
        bmp = new_bitmap(width, h); canvas = Canvas(bmp); cell.draw(canvas)
        if hide_photo: photo.setVisible(True, False)
        left, right = 0, width
        bg_left, bg_right = get_private_field(cell, "backgroundLeft"), get_private_field(cell, "backgroundRight")
        if bg_left is not None and bg_right is not None and bg_right > bg_left:
            left = max(0, bg_left - dp(8)); right = min(width, max(left + 1, bg_right + dp(8)))
        service_ink = safe(lambda: tcolor(Theme.key_chat_serviceText, self.provider))
        service_bg = safe(lambda: tcolor(Theme.key_chat_serviceBackground, self.provider)); mkey = msg_key(msg)
        act_box = (box(bg_left, dp(2), bg_right, max(dp(4), h - dp(2)))
                   if bg_left is not None and bg_right is not None and bg_right > bg_left else box(left, 0, right, h))
        act_shape = round_path(act_box, min(dp(16), (act_box[3] - act_box[1]) // 2)) if act_box else None
        layout = field(cell, "textLayout"); ax, ay = fnum(cell, "textXLeft"), fnum(cell, "textY"); pending = []
        if not msg.isDateObject:
            if self.opt.anon_nick:
                a_pad = 0 if self.opt.style == 5 else None
                for bounds in safe(lambda: action_name_bounds(cell, pad=a_pad), []):
                    if self.opt.style == 5:
                        b = tight_image_box(bounds, self.opt.mask.image_thickness, self.opt.mask.image_width) or bounds
                        pending.append((b, pad_box(bounds, 1, dp(1)), service_ink, False, None, service_bg, act_shape, None, None, True))
                    else: pending.append((bounds, None, service_ink, False, None, None, None, None, None, True))
            if self.opt.anon_avatar and not hide_photo and photo is not None:
                bounds = receiver_bounds(photo)
                if bounds:
                    av_bg = service_bg if self.opt.style in (2, 3, 5) else None
                    pending.append((bounds, bounds, service_ink, True, round_radius(photo, bounds), av_bg, None, None, None, av_bg is None))
        red = self.redactions if not self.collect else None
        if red is not None:
            if mkey in red.hidden_msgs and act_box:
                pending.append((act_box, act_box, service_ink, False, None, service_bg, act_shape,
                                red.msg_image(mkey), None, service_bg is None))
            elif layout is not None and red.spans.get(mkey):
                span_pad = 0 if self.opt.style == 5 else dp(2)
                for src, s, e in red.spans.get(mkey, ()):
                    if src == "action":
                        boxes = span_boxes(layout, [(s, e)], ax, ay, pad=span_pad); img_path = red.span_image(mkey, src, s, e)
                        if self.opt.style == 5:
                            for eb in boxes:
                                pending.append((None, pad_box(eb, 1, dp(1)), service_ink, False, None, service_bg, act_shape, None, None, True))
                            img_boxes = [tight_image_box(b, self.opt.mask.image_thickness, self.opt.mask.image_width) or b for b in boxes]
                            preview_bmp, _ = self.mask_media(img_path)
                            for bounds, src_rect in split_mask_rects(img_boxes, preview_bmp):
                                pending.append((bounds, False, service_ink, False, None, service_bg, act_shape, img_path, src_rect, True))
                        else:
                            for bounds in boxes: pending.append((bounds, None, service_ink, False, None, None, None, img_path, None, True))
        anim_slots = self._apply_masks(canvas, bmp, pending) if pending else (); geoms = ()
        if self.collect:
            lines = safe(lambda: extract_lines("action", layout, 0, ax, ay), []) if layout is not None else []
            geoms = (MsgGeom(mkey, act_box, act_shape, False, True, service_ink, service_bg, lines),)
        return Shot(bmp, left, right, h, 0, 0, None, 0, None, (), geoms, anim_slots)
    def compose_album(self, shots, unit, width, pieces):
        try:
            heights = {}
            for shot in shots: row = shot.row or 0; heights[row] = max(heights.get(row, 0), shot.height + shot.decor)
            row_tops, total = {}, 0
            for row in sorted(heights): row_tops[row] = total; total += max(0, heights[row])
            logical_h = max(1, total); tops = [row_tops[shot.row or 0] - shot.inset for shot in shots]
            rects = [(shot.x + shot.bg[0], row_tops[shot.row or 0] + shot.bg[1],
                      shot.x + shot.bg[2], row_tops[shot.row or 0] + shot.bg[3])
                     for shot in shots if shot.bg]
            bg = box(min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects)) if rects else None
            inset = max([0] + [-top for top in tops] + ([-bg[1]] if bg else []))
            height = max([inset + logical_h]
                         + [inset + top + shot.bmp.getHeight() for top, shot in zip(tops, shots)]
                         + ([inset + bg[3]] if bg else []))
            album = new_bitmap(width, height); canvas = Canvas(album)
            if bg and self.cell is not None:
                attempt("album background", lambda: self.cell.drawBackground(
                    canvas, jint(bg[0]), jint(inset + bg[1]), jint(bg[2]), jint(inset + bg[3]),
                    bool(unit[0].top_near), bool(unit[-1].bottom_near), False, jint(0)))
            left, right = width, 0
            if bg: left = min(left, max(0, min(width, bg[0]))); right = max(right, max(0, min(width, bg[2])))
            album_geoms = []; album_slots = []
            for top, shot in zip(tops, shots):
                canvas.drawBitmap(shot.bmp, float(shot.x), float(inset + top), None)
                left = min(left, max(0, min(width, shot.left + shot.x))); right = max(right, max(0, min(width, shot.right + shot.x)))
                if shot.geoms: album_geoms.extend(shift_geoms(shot.geoms, shot.x, inset + top))
                if shot.anim_slots: album_slots.extend(shift_anim_slots(shot.anim_slots, shot.x, inset + top))
            shifted_masks = []
            for top, shot in zip(tops, shots):
                dy = inset + top
                for bounds, erase_b, m_ink, circle, radius, fill_bg, shape, img_path, src_rect, allow_sample in shot.masks:
                    sb = (bounds[0] + shot.x, bounds[1] + dy, bounds[2] + shot.x, bounds[3] + dy) if bounds else None
                    seb = (erase_b[0] + shot.x, erase_b[1] + dy, erase_b[2] + shot.x, erase_b[3] + dy) if isinstance(erase_b, tuple) else erase_b
                    shifted_masks.append((sb, seb, m_ink, circle, radius, fill_bg,
                                          shift_path(shape, shot.x, dy), img_path, src_rect, allow_sample))
            if shifted_masks: album_slots.extend(self._apply_masks(canvas, album, shifted_masks))
            if right <= left: left, right = 0, width
            pieces.append(Piece(album, left, right, logical_h, inset, tuple(album_geoms), tuple(album_slots)))
        except Exception as e: warn("album compose", e)
        finally:
            for shot in shots: safe(shot.bmp.recycle)
    def compose_dialog(self, pieces, wallpaper_bmp, collect_anim=False):
        cfg = self._active_dialog_cfg()
        live_hdr = live_ftr = None
        try:
            width, disp_h = self.surface()
            placed, y, min_y, max_y = [], 0, 0, 0
            for index, piece in enumerate(pieces):
                top = y - piece.inset; min_y, max_y = min(min_y, top), max(max_y, top + piece.bmp.getHeight())
                placed.append((piece, top)); y += piece.height + (dp(2) if index < len(pieces) - 1 else 0)
            chrome = probe_client_chrome(self.chat, self.provider)
            parts = safe(cfg.get_participants) if callable(getattr(cfg, "get_participants", None)) else None
            av_cache = {}
            live_hdr = capture_live_header(
                self.chat, cfg, parts, self.provider, self.chat.getCurrentAccount(),
                chrome=chrome, avatar_cache=av_cache,
            )
            live_ftr = capture_live_footer(self.chat, cfg, self.provider, chrome=chrome)
            feed_pad = dp(10); feed_h = max(1, max_y - min_y) + feed_pad * 2
            header_h = int(live_hdr[0].getHeight()) if live_hdr is not None else int(chrome.get("header_h", dp(56)))
            pin_h = dp(48) if cfg.pin_enabled else 0
            footer_h = int(live_ftr[0].getHeight()) if live_ftr is not None else measure_dialog_footer_height(width, cfg)
            screen_h = max(dp(480), disp_h - dp(32))
            canvas_h, top_chrome_h, feed_view_h, feed_draw_y = compute_dialog_viewport(
                feed_h, header_h, pin_h, footer_h, screen_h,
                frame_mode=cfg.frame_mode, crop_top=cfg.crop_top, crop_bottom=cfg.crop_bottom,
            )
            final = new_bitmap(width, canvas_h); canvas = Canvas(final)
            if self.opt.bg_type == 2 and self.opt.bg_color & 0xFF000000: canvas.drawColor(jint(self.opt.bg_color))
            elif wallpaper_bmp is not None: tile_wallpaper(canvas, wallpaper_bmp, width, canvas_h, 0)
            else: canvas.drawColor(jint(tcolor(Theme.key_chat_wallpaper, self.provider)))
            clip_rect = (0, top_chrome_h, width, top_chrome_h + feed_view_h)
            geoms = []; anim_slots = []
            # Draw full feed unclipped so messages bleeding behind frosted glass header/pin/footer blur naturally
            for piece, top in placed:
                dy = feed_draw_y + feed_pad + top - min_y
                if dy + piece.bmp.getHeight() <= 0 or dy >= canvas_h:
                    if collect_anim and piece.anim_slots:
                        clip_and_shift_anim_slots(piece.anim_slots, 0, dy, clip_rect)
                    continue
                canvas.drawBitmap(piece.bmp, 0.0, float(dy), None)
                if piece.geoms: geoms.extend(shift_geoms(piece.geoms, 0, dy))
                if collect_anim and piece.anim_slots:
                    anim_slots.extend(clip_and_shift_anim_slots(piece.anim_slots, 0, dy, clip_rect))
            if live_hdr is not None:
                draw_captured_chrome_bar(
                    canvas, width, 0, live_hdr, tcolor(Theme.key_actionBarDefault, self.provider),
                    cfg, backdrop_bmp=final, chrome=chrome,
                )
            else:
                draw_dialog_header(
                    canvas, width, cfg, parts, self.chat, self.provider,
                    self.chat.getCurrentAccount(), self.ctx, avatar_cache=av_cache,
                    backdrop_bmp=final, chrome=chrome,
                )
            if cfg.pin_enabled:
                draw_pinned_bar(
                    canvas, width, header_h, cfg, self.provider, self.ctx,
                    backdrop_bmp=final, chrome=chrome,
                )
            draw_top_chrome_shadow(canvas, width, top_chrome_h, self.provider, chrome=chrome)
            if live_ftr is not None:
                draw_captured_chrome_bar(
                    canvas, width, top_chrome_h + feed_view_h, live_ftr,
                    tcolor(Theme.key_chat_messagePanelBackground, self.provider),
                    cfg, backdrop_bmp=final, chrome=chrome,
                )
            else:
                draw_dialog_footer(
                    canvas, width, top_chrome_h + feed_view_h, cfg, self.provider, self.ctx,
                    backdrop_bmp=final, chrome=chrome,
                )
            return final, geoms, anim_slots
        finally:
            if live_hdr is not None and live_hdr[0] is not None: safe(live_hdr[0].recycle)
            if live_ftr is not None and live_ftr[0] is not None: safe(live_ftr[0].recycle)
            for piece in pieces: safe(piece.bmp.recycle)
    def compose(self, pieces, wallpaper_bmp, collect_anim=False):
        if self._active_dialog_cfg() is not None and not self.collect:
            return self.compose_dialog(pieces, wallpaper_bmp, collect_anim=collect_anim)
        try:
            left = min(piece.left for piece in pieces); right = max(piece.right for piece in pieces)
            if right <= left: left, right = 0, max(piece.bmp.getWidth() for piece in pieces)
            placed, y, min_y, max_y = [], 0, 0, 0
            for index, piece in enumerate(pieces):
                top = y - piece.inset; min_y, max_y = min(min_y, top), max(max_y, top + piece.bmp.getHeight())
                placed.append((piece, top)); y += piece.height + (dp(2) if index < len(pieces) - 1 else 0)
            pad = dp(8) if self.opt.transparent else dp(self.opt.padding)
            final = new_bitmap(max(1, right - left) + pad * 2, max(1, max_y - min_y) + pad * 2); canvas = Canvas(final)
            if not self.opt.transparent: self.paint_background(canvas, final, wallpaper_bmp, left - pad)
            geoms = []; anim_slots = []
            for piece, top in placed:
                dx, dy = pad - left, pad + top - min_y; canvas.drawBitmap(piece.bmp, float(dx), float(dy), None)
                if piece.geoms: geoms.extend(shift_geoms(piece.geoms, dx, dy))
                if collect_anim and piece.anim_slots: anim_slots.extend(shift_anim_slots(piece.anim_slots, dx, dy))
            return final, geoms, anim_slots
        finally:
            for piece in pieces: safe(piece.bmp.recycle)
    def paint_background(self, canvas, final, wallpaper_bmp, offset_x):
        bg_type, width, height = self.opt.bg_type, final.getWidth(), final.getHeight()
        if bg_type == 0 and wallpaper_bmp is not None: tile_wallpaper(canvas, wallpaper_bmp, width, height, offset_x)
        elif bg_type == 0: canvas.drawColor(jint(tcolor(Theme.key_chat_wallpaper, self.provider)))
        elif bg_type == 2 and self.opt.bg_color & 0xFF000000: canvas.drawColor(jint(self.opt.bg_color))
    def finalize(self, final, count):
        opt = self.opt
        try:
            factor = 1.0 if opt.sticker else opt.scale; eff = 1.0
            if factor != 1.0:
                old_w, old_h = max(1, final.getWidth()), max(1, final.getHeight())
                final = swap(final, rescale(final, factor))
                eff = min(final.getWidth() / float(old_w), final.getHeight() / float(old_h))
            opt.watermark.draw(Canvas(final), final, self.chat, count, eff); jpeg = not opt.sticker and opt.fmt.name == "JPEG"
            if not jpeg and not opt.sticker and opt.corner > 0: final = swap(final, round_bitmap(final, int(dp(opt.corner) * eff)))
            if jpeg: final = swap(final, flatten(final))
            return final
        except Exception: safe(final.recycle); raise

