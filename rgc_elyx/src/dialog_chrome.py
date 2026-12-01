from src.env import (
    AlertDialogBuilder, AndroidUtilities, ApplicationLoader, Canvas, Color, ColorUtils,
    CUSTOM_PARTICIPANT_PALETTE, FileLoader, FrameLayout, Gravity, LayoutHelper, LinearLayout,
    LinearGradient, MotionEvent, OnClickListener, Paint, Path, Rect, RectF, Shader, TextPaint, TextUtils,
    Theme, UniversalView, UniversalViewDelegate, View, _avatar_widget_classes, _to_int,
    alpha, dp, haptic, icon_res, jint, label, linear, os, plural, pressable, rounded,
    safe, tcolor, warn,
)
from src.proxies import (Dismiss, Drawer)
from src.masks import (draw_icon, shift_anim_slots)
from src.peers import (peer_title)
from src.custom_media import (_custom_avatar_drawable)

PM_STATUS_PRESETS = (
    "был(а) недавно",
    "в сети",
    "печатает...",
    "был(а) только что",
    "записывает голосовое...",
)

GROUP_STATUS_PRESETS = (
    "авто (по участникам)",
    "128 участников, 14 в сети",
    "1 024 участника, 86 в сети",
    "5 участников, 2 в сети",
)


class DialogChromeConfig:
    """Configuration for native Telegram/exteraGram dialog screenshot chrome (header, pinned bar, input footer, framing)."""

    def __init__(self, enabled=False):
        self.enabled = bool(enabled)
        self.chat_type = "pm"  # "pm" | "group"
        self.title = ""
        self.title_manual = False
        self.status = ""
        self.status_manual = False
        self.avatar_peer = None
        self.avatar_path = ""
        self.avatar_manual = False
        self.draft_text = ""
        self.pin_enabled = False
        self.pin_text = ""
        self.pin_count = 1
        self.pin_index = 1
        self.frame_mode = "screen"  # "screen" | "full" | "custom"
        self.crop_top = 0.0
        self.crop_bottom = 1.0
        self.members_count = 0
        self.online_count = 0

    def init_from_chat(self, chat, participants=None):
        cur_chat = safe(chat.getCurrentChat) if chat is not None else None
        cur_user = safe(chat.getCurrentUser) if chat is not None else None
        is_custom = bool(getattr(chat, "is_custom_chat", False)) if chat is not None else True
        if cur_chat is not None:
            self.chat_type = "group"
            if not self.title_manual:
                self.title = safe(lambda: peer_title(cur_chat), "") or "Группа"
            if not self.avatar_manual:
                self.avatar_peer = cur_chat
            pc = _to_int(getattr(cur_chat, "participants_count", 0), 0)
            info = safe(chat.getCurrentChatInfo) if chat is not None else None
            if info is not None:
                ipc = _to_int(getattr(info, "participants_count", 0), 0)
                if ipc > 0:
                    pc = ipc
                oc = _to_int(getattr(info, "online_count", 0), 0)
                if oc > 0:
                    self.online_count = oc
            if pc > 0:
                self.members_count = pc
        elif cur_user is not None and not is_custom:
            self.chat_type = "pm"
            if not self.title_manual:
                self.title = safe(lambda: peer_title(cur_user), "") or "Собеседник"
            if not self.avatar_manual:
                self.avatar_peer = cur_user
        elif participants:
            inc = next((p for p in participants if not getattr(p, "out", False)), None) or participants[0]
            if not self.title_manual:
                self.title = str(getattr(inc, "name", "") or "").strip() or "Собеседник"
            if not self.avatar_manual:
                self.avatar_peer = getattr(inc, "peer_obj", None)
                self.avatar_path = str(getattr(inc, "avatar_path", "") or "")
        return self

    def effective_title(self, participants=None, chat=None):
        if self.title_manual:
            val = str(self.title or "").strip()
            return val or ("Группа" if self.chat_type == "group" else "Собеседник")
        if self.chat_type == "pm":
            if participants:
                inc = next((p for p in participants if not getattr(p, "out", False)), None) or participants[0]
                nm = str(getattr(inc, "name", "") or "").strip()
                if nm:
                    return nm
            if chat is not None and not getattr(chat, "is_custom_chat", False):
                u = safe(chat.getCurrentUser)
                if u is not None:
                    nm = safe(lambda: peer_title(u), "")
                    if nm:
                        return nm
            return str(self.title or "").strip() or "Собеседник"
        val = str(self.title or "").strip()
        if val:
            return val
        if chat is not None:
            c = safe(chat.getCurrentChat)
            if c is not None:
                nm = safe(lambda: peer_title(c), "")
                if nm:
                    return nm
        return "Новая группа"

    def effective_status(self, participants=None, chat=None):
        if self.status_manual:
            return str(self.status or "").strip()
        if self.chat_type == "pm":
            return str(self.status or "").strip() or "был(а) недавно"
        cnt = self.members_count if self.members_count > 0 else max(2, len(participants or ()))
        base = f"{cnt} {plural(cnt, 'участник', 'участника', 'участников')}"
        if self.online_count > 0:
            return f"{base}, {min(self.online_count, cnt)} в сети"
        return base

    def effective_avatar(self, participants=None, chat=None):
        title = self.effective_title(participants, chat)
        if self.avatar_manual:
            if self.avatar_path and os.path.isfile(self.avatar_path):
                return self.avatar_path, None, title, 1
            if self.avatar_peer is not None:
                return "", self.avatar_peer, title, abs(_to_int(getattr(self.avatar_peer, "id", 1), 1))
            return "", None, title, 1
        if self.avatar_path and os.path.isfile(self.avatar_path):
            return self.avatar_path, None, title, 1
        if self.chat_type == "pm" and participants:
            inc = next((p for p in participants if not getattr(p, "out", False)), None) or participants[0]
            ap = str(getattr(inc, "avatar_path", "") or "")
            if ap and os.path.isfile(ap):
                return ap, None, title, abs(_to_int(getattr(inc, "peer_id", 1), 1))
            po = getattr(inc, "peer_obj", None)
            if po is not None:
                return "", po, title, abs(_to_int(getattr(po, "id", 1), 1))
            return "", None, title, abs(_to_int(getattr(inc, "peer_id", getattr(inc, "uid", 1)), 1))
        if self.avatar_peer is not None:
            return "", self.avatar_peer, title, abs(_to_int(getattr(self.avatar_peer, "id", 1), 1))
        if chat is not None and not getattr(chat, "is_custom_chat", False):
            obj = safe(chat.getCurrentChat) if self.chat_type == "group" else safe(chat.getCurrentUser)
            if obj is not None:
                return "", obj, title, abs(_to_int(getattr(obj, "id", 1), 1))
        return "", None, title, 1

    def set_pin_count(self, count, index=None):
        c = max(1, min(99, int(count or 1)))
        self.pin_count = c
        if index is None:
            self.pin_index = c
        else:
            self.pin_index = max(1, min(c, int(index)))

    def effective_pin_title(self):
        cnt = max(1, int(self.pin_count or 1))
        idx = max(1, min(cnt, int(self.pin_index or cnt)))
        if cnt <= 1 and idx <= 1:
            return "Закреплённое сообщение"
        return f"Закреплённое сообщение #{idx}"

    def frame_label(self):
        return {"screen": "Экран", "full": "Всё", "custom": "Границы"}.get(self.frame_mode, "Экран")

    def signature(self):
        peer_id = abs(_to_int(getattr(self.avatar_peer, "id", 0), 0)) if self.avatar_peer is not None else 0
        return (
            bool(self.enabled),
            str(self.chat_type),
            str(self.title),
            bool(self.title_manual),
            str(self.status),
            bool(self.status_manual),
            peer_id,
            str(self.avatar_path),
            bool(self.avatar_manual),
            str(self.draft_text),
            bool(self.pin_enabled),
            str(self.pin_text),
            int(self.pin_count),
            int(self.pin_index),
            str(self.frame_mode),
            round(float(self.crop_top), 4),
            round(float(self.crop_bottom), 4),
            int(self.members_count),
            int(self.online_count),
        )


def compute_dialog_viewport(feed_h, header_h, pin_h, footer_h, screen_h, frame_mode="screen", crop_top=0.0, crop_bottom=1.0):
    """Compute final canvas height and feed placement between header/pinned bar and bottom input panel.

    Returns (canvas_h, top_chrome_h, feed_view_h, feed_draw_y).
    """
    feed_h = max(1, int(feed_h))
    top_chrome_h = max(0, int(header_h)) + max(0, int(pin_h))
    footer_h = max(0, int(footer_h))
    screen_h = max(top_chrome_h + footer_h + 64, int(screen_h))
    mode = str(frame_mode or "screen")
    if mode == "full":
        feed_view_h = feed_h
        canvas_h = top_chrome_h + feed_view_h + footer_h
        feed_draw_y = top_chrome_h
        return canvas_h, top_chrome_h, feed_view_h, feed_draw_y
    if mode == "custom":
        ct = max(0.0, min(0.95, float(crop_top)))
        cb = max(ct + 0.05, min(1.0, float(crop_bottom)))
        y0 = int(round(feed_h * ct))
        y1 = int(round(feed_h * cb))
        min_view = min(feed_h, max(64, int(round((screen_h - top_chrome_h - footer_h) * 0.2))))
        if y1 - y0 < min_view:
            y1 = min(feed_h, y0 + min_view)
            y0 = max(0, y1 - min_view)
        feed_view_h = max(1, y1 - y0)
        canvas_h = top_chrome_h + feed_view_h + footer_h
        feed_draw_y = top_chrome_h - y0
        return canvas_h, top_chrome_h, feed_view_h, feed_draw_y
    feed_view_h = max(64, screen_h - top_chrome_h - footer_h)
    canvas_h = top_chrome_h + feed_view_h + footer_h
    feed_draw_y = top_chrome_h + feed_view_h - feed_h
    return canvas_h, top_chrome_h, feed_view_h, feed_draw_y


def clip_and_shift_anim_slots(slots, dx, dy, clip_rect):
    """Shift AnimSlots into dialog viewport, prune slots completely outside clip_rect, and attach clip_rect."""
    if not slots:
        return []
    shifted = shift_anim_slots(slots, dx, dy)
    if clip_rect is None:
        return list(shifted)
    cl, ct, cr, cb = int(clip_rect[0]), int(clip_rect[1]), int(clip_rect[2]), int(clip_rect[3])
    out = []
    for s in shifted:
        b = s.bounds
        if b is None or b[2] <= cl or b[0] >= cr or b[3] <= ct or b[1] >= cb:
            ov = getattr(s, "overlay_bmp", None)
            if ov is not None and len(ov) >= 5 and ov[4] is not None:
                if not safe(ov[4].isRecycled, True):
                    safe(ov[4].recycle)
            continue
        out.append(s._replace(clip_rect=(cl, ct, cr, cb)))
    return out


def _theme_col(key_name, provider, fallback):
    key = getattr(Theme, key_name, None)
    if key is None:
        return fallback
    val = safe(lambda: tcolor(key, provider), None)
    if val is None:
        val = safe(lambda: Theme.getColor(key), None)
    return fallback if val is None else val


def _ellipsize_text(text, paint, max_w):
    s = str(text or "")
    if not s or max_w <= 4:
        return ""
    res = safe(lambda: str(TextUtils.ellipsize(s, paint, float(max_w), TextUtils.TruncateAt.END)))
    return res if res is not None else s


def _draw_monogram_circle(canvas, cx, cy, radius, name, seed_id):
    pal = CUSTOM_PARTICIPANT_PALETTE
    base = pal[abs(int(seed_id or 0)) % len(pal)]
    top_c = ColorUtils.blendARGB(base, Color.WHITE, 0.24)
    p = Paint(Paint.ANTI_ALIAS_FLAG)
    p.setShader(LinearGradient(
        float(cx - radius), float(cy - radius), float(cx + radius), float(cy + radius),
        jint(top_c), jint(base), Shader.TileMode.CLAMP,
    ))
    canvas.drawCircle(float(cx), float(cy), float(radius), p)
    parts = [w for w in str(name or "").strip().split() if w]
    if len(parts) >= 2:
        letters = (parts[0][0] + parts[1][0]).upper()
    elif parts:
        letters = parts[0][0].upper()
    else:
        letters = "?"
    ink = Paint(Paint.ANTI_ALIAS_FLAG)
    ink.setColor(jint(Color.WHITE))
    ink.setTextSize(float(radius * 0.88))
    ink.setTypeface(AndroidUtilities.getTypeface("fonts/rmedium.ttf"))
    ink.setTextAlign(Paint.Align.CENTER)
    fm = ink.getFontMetrics()
    canvas.drawText(letters, float(cx), float(cy - (fm.ascent + fm.descent) / 2.0), ink)


def _draw_peer_avatar_circle(canvas, cx, cy, radius, avatar_path, peer_obj, fallback_name, seed_id, account, avatar_cache=None):
    cache = avatar_cache if avatar_cache is not None else {}
    l, t = int(round(cx - radius)), int(round(cy - radius))
    r, b = int(round(cx + radius)), int(round(cy + radius))
    if avatar_path and os.path.isfile(avatar_path):
        dr = safe(lambda: _custom_avatar_drawable(avatar_path, cache))
        if dr is not None:
            safe(lambda: (dr.setBounds(l, t, r, b), dr.draw(canvas)))
            return
    if peer_obj is not None:
        photo_obj = getattr(peer_obj, "photo", None)
        small = getattr(photo_obj, "photo_small", None) if photo_obj is not None else None
        if small is not None:
            loader = safe(lambda: FileLoader.getInstance(jint(account)))
            if loader is not None:
                fp = safe(lambda: loader.getPathToAttach(small, True)) or safe(lambda: loader.getPathToAttach(small, False))
                if fp is not None and fp.exists() and fp.length() > 0:
                    dr = safe(lambda: _custom_avatar_drawable(str(fp.getAbsolutePath()), cache))
                    if dr is not None:
                        safe(lambda: (dr.setBounds(l, t, r, b), dr.draw(canvas)))
                        return
        _, av_cls = _avatar_widget_classes()
        if av_cls is not None:
            av_dr = safe(av_cls)
            if av_dr is not None:
                ok = safe(lambda: (av_dr.setInfo(jint(account), peer_obj), True), False)
                if not ok:
                    ok = safe(lambda: (av_dr.setInfo(peer_obj), True), False)
                if not ok:
                    av_dr = safe(lambda: av_cls(peer_obj)) or av_dr
                    ok = av_dr is not None
                if ok:
                    clip = Path()
                    clip.addCircle(float(cx), float(cy), float(radius), Path.Direction.CW)
                    canvas.save()
                    try:
                        canvas.clipPath(clip)
                        av_dr.setBounds(l, t, r, b)
                        av_dr.draw(canvas)
                        return
                    except Exception:
                        pass
                    finally:
                        canvas.restore()
    _draw_monogram_circle(canvas, cx, cy, radius, fallback_name, seed_id)


def draw_dialog_header(canvas, width, cfg, participants, chat, provider, account, ctx, avatar_cache=None):
    """Draw native Telegram/exteraGram ActionBar header (no Android status bar). Returns header height in px."""
    header_h = dp(56)
    bg_col = _theme_col("key_actionBarDefault", provider, Color.rgb(0x21, 0x2D, 0x3B))
    title_col = _theme_col("key_actionBarDefaultTitle", provider, Color.WHITE)
    sub_col = _theme_col("key_actionBarDefaultSubtitle", provider, alpha(title_col, 0.68))
    icon_col = _theme_col("key_actionBarDefaultIcon", provider, title_col)
    div_col = _theme_col("key_divider", provider, alpha(title_col, 0.12))
    online_col = _theme_col(
        "key_chat_status", provider,
        _theme_col("key_windowBackgroundWhiteBlueText", provider, Color.rgb(0x52, 0xA8, 0xF5)),
    )

    bg_p = Paint()
    bg_p.setColor(jint(bg_col))
    canvas.drawRect(0.0, 0.0, float(width), float(header_h), bg_p)

    # Bottom hairline
    div_p = Paint()
    div_p.setColor(jint(div_col))
    canvas.drawRect(0.0, float(header_h - max(1, dp(0.6))), float(width), float(header_h), div_p)

    cy = header_h / 2.0
    draw_icon(canvas, ctx, icon_res("ic_ab_back", "msg_arrow_back"), dp(24), cy, dp(22), icon_col)

    av_path, av_peer, av_name, av_seed = cfg.effective_avatar(participants, chat)
    _draw_peer_avatar_circle(canvas, dp(72), cy, dp(20), av_path, av_peer, av_name, av_seed, account, avatar_cache=avatar_cache)

    # Right action icons
    draw_icon(canvas, ctx, icon_res("ic_ab_other", "msg_more"), width - dp(22), cy, dp(22), icon_col)
    if cfg.chat_type == "pm":
        draw_icon(canvas, ctx, icon_res("msg_calls", "ic_call"), width - dp(62), cy, dp(21), icon_col)
        text_right = width - dp(88)
    else:
        text_right = width - dp(46)

    text_left = dp(104)
    max_w = max(dp(40), text_right - text_left)

    title_str = cfg.effective_title(participants, chat)
    status_str = cfg.effective_status(participants, chat)

    tp_title = TextPaint(Paint.ANTI_ALIAS_FLAG)
    tp_title.setColor(jint(title_col))
    tp_title.setTextSize(float(dp(17.5)))
    tp_title.setTypeface(AndroidUtilities.getTypeface("fonts/rmedium.ttf"))
    shown_title = _ellipsize_text(title_str, tp_title, max_w)

    if status_str:
        low = status_str.lower()
        is_accent_status = (
            ("в сети" in low or "online" in low or "печатает" in low or "typing" in low or "записывает" in low)
            and "участник" not in low
        )
        tp_sub = TextPaint(Paint.ANTI_ALIAS_FLAG)
        tp_sub.setColor(jint(online_col if is_accent_status else sub_col))
        tp_sub.setTextSize(float(dp(13.2)))
        shown_sub = _ellipsize_text(status_str, tp_sub, max_w)
        tfm = tp_title.getFontMetrics()
        sfm = tp_sub.getFontMetrics()
        t_y = dp(18.5) - (tfm.ascent + tfm.descent) / 2.0
        s_y = dp(38.5) - (sfm.ascent + sfm.descent) / 2.0
        canvas.drawText(shown_title, float(text_left), float(t_y), tp_title)
        canvas.drawText(shown_sub, float(text_left), float(s_y), tp_sub)
    else:
        tfm = tp_title.getFontMetrics()
        t_y = cy - (tfm.ascent + tfm.descent) / 2.0
        canvas.drawText(shown_title, float(text_left), float(t_y), tp_title)

    return header_h


def draw_pinned_bar(canvas, width, y_top, cfg, provider, ctx):
    """Draw native Telegram pinned message bar below header (single or multi-pin with segmented indicator). Returns height in px."""
    if not cfg.pin_enabled:
        return 0
    pin_h = dp(48)
    bg_col = _theme_col(
        "key_chat_topPanelBackground", provider,
        _theme_col("key_actionBarDefault", provider, Color.rgb(0x1D, 0x27, 0x33)),
    )
    line_col = _theme_col(
        "key_chat_topPanelLine", provider,
        _theme_col("key_windowBackgroundWhiteBlueText", provider, Color.rgb(0x4C, 0xA3, 0xEF)),
    )
    title_col = _theme_col("key_chat_topPanelTitle", provider, line_col)
    msg_col = _theme_col(
        "key_chat_topPanelMessage", provider,
        _theme_col("key_windowBackgroundWhiteBlackText", provider, Color.WHITE),
    )
    close_col = _theme_col("key_chat_topPanelClose", provider, alpha(msg_col, 0.55))
    div_col = _theme_col("key_divider", provider, alpha(msg_col, 0.12))

    bg_p = Paint()
    bg_p.setColor(jint(bg_col))
    canvas.drawRect(0.0, float(y_top), float(width), float(y_top + pin_h), bg_p)

    div_p = Paint()
    div_p.setColor(jint(div_col))
    canvas.drawRect(0.0, float(y_top + pin_h - max(1, dp(0.6))), float(width), float(y_top + pin_h), div_p)

    # Left vertical bar (solid for 1 pin; 2 or 3 native segments for multi-pin)
    cnt = max(1, int(cfg.pin_count or 1))
    idx = max(1, min(cnt, int(cfg.pin_index or cnt)))
    bar_x = float(dp(10))
    bar_w = float(max(2, dp(2.4)))
    bar_top = float(y_top + dp(9))
    bar_bot = float(y_top + pin_h - dp(9))
    bar_r = float(dp(1.2))
    seg_p = Paint(Paint.ANTI_ALIAS_FLAG)
    if cnt == 1:
        seg_p.setColor(jint(line_col))
        canvas.drawRoundRect(RectF(bar_x, bar_top, bar_x + bar_w, bar_bot), bar_r, bar_r, seg_p)
    else:
        seg_n = 2 if cnt == 2 else 3
        gap = float(dp(2.5))
        total_h = bar_bot - bar_top - gap * (seg_n - 1)
        seg_h = max(4.0, total_h / float(seg_n))
        if cnt == 2:
            active_seg = 1 if idx >= 2 else 0
        else:
            active_seg = 0 if idx <= 1 else (2 if idx >= cnt else 1)
        inactive_col = alpha(line_col, 0.34)
        for si in range(seg_n):
            sy0 = bar_top + si * (seg_h + gap)
            sy1 = sy0 + seg_h
            seg_p.setColor(jint(line_col if si == active_seg else inactive_col))
            canvas.drawRoundRect(RectF(bar_x, sy0, bar_x + bar_w, sy1), bar_r, bar_r, seg_p)

    text_left = dp(21)
    text_right = width - dp(44)
    max_w = max(dp(40), text_right - text_left)

    tp_title = TextPaint(Paint.ANTI_ALIAS_FLAG)
    tp_title.setColor(jint(title_col))
    tp_title.setTextSize(float(dp(13.5)))
    tp_title.setTypeface(AndroidUtilities.getTypeface("fonts/rmedium.ttf"))
    shown_title = _ellipsize_text(cfg.effective_pin_title(), tp_title, max_w)

    tp_msg = TextPaint(Paint.ANTI_ALIAS_FLAG)
    tp_msg.setColor(jint(msg_col))
    tp_msg.setTextSize(float(dp(13.5)))
    preview_txt = (str(cfg.pin_text or "").replace("\n", " ").strip()) or "Сообщение"
    shown_msg = _ellipsize_text(preview_txt, tp_msg, max_w)

    tfm = tp_title.getFontMetrics()
    mfm = tp_msg.getFontMetrics()
    canvas.drawText(shown_title, float(text_left), float(y_top + dp(15.5) - (tfm.ascent + tfm.descent) / 2.0), tp_title)
    canvas.drawText(shown_msg, float(text_left), float(y_top + dp(33.5) - (mfm.ascent + mfm.descent) / 2.0), tp_msg)

    right_icon = icon_res("pin_list", "msg_pin", "msg_list") if cnt >= 2 else icon_res("msg_pin", "msg_close")
    draw_icon(canvas, ctx, right_icon, width - dp(22), y_top + pin_h / 2.0, dp(20), close_col)
    return pin_h


def draw_dialog_footer(canvas, width, y_top, cfg, provider, ctx):
    """Draw native Telegram ChatActivityEnterView bottom input panel. Returns footer height in px."""
    footer_h = dp(50)
    bg_col = _theme_col("key_chat_messagePanelBackground", provider, Color.rgb(0x1E, 0x28, 0x33))
    text_col = _theme_col("key_chat_messagePanelText", provider, Color.WHITE)
    hint_col = _theme_col("key_chat_messagePanelHint", provider, alpha(text_col, 0.48))
    icon_col = _theme_col("key_chat_messagePanelIcons", provider, alpha(text_col, 0.68))
    send_col = _theme_col(
        "key_chat_messagePanelSend", provider,
        _theme_col("key_windowBackgroundWhiteBlueText", provider, Color.rgb(0x4C, 0xA3, 0xEF)),
    )
    div_col = _theme_col("key_divider", provider, alpha(text_col, 0.12))

    bg_p = Paint()
    bg_p.setColor(jint(bg_col))
    canvas.drawRect(0.0, float(y_top), float(width), float(y_top + footer_h), bg_p)

    div_p = Paint()
    div_p.setColor(jint(div_col))
    canvas.drawRect(0.0, float(y_top), float(width), float(y_top + max(1, dp(0.6))), div_p)

    cy = y_top + footer_h / 2.0
    draw_icon(canvas, ctx, icon_res("input_smile", "msg_panel_smiles", "msg_sticker"), dp(24), cy, dp(24), icon_col)

    draft = str(cfg.draft_text or "").replace("\n", " ").strip()
    if draft:
        draw_icon(canvas, ctx, icon_res("ic_send", "msg_send"), width - dp(24), cy, dp(24), send_col)
        text_right = width - dp(52)
    else:
        draw_icon(canvas, ctx, icon_res("input_attach", "msg_input_attach2", "msg_photo_attach"), width - dp(66), cy, dp(23), icon_col)
        draw_icon(canvas, ctx, icon_res("input_mic", "msg_voice_microphone", "msg_voice"), width - dp(24), cy, dp(23), icon_col)
        text_right = width - dp(92)

    text_left = dp(52)
    max_w = max(dp(40), text_right - text_left)
    tp = TextPaint(Paint.ANTI_ALIAS_FLAG)
    tp.setColor(jint(text_col if draft else hint_col))
    tp.setTextSize(float(dp(16.5)))
    shown = _ellipsize_text(draft if draft else "Сообщение", tp, max_w)
    fm = tp.getFontMetrics()
    canvas.drawText(shown, float(text_left), float(cy - (fm.ascent + fm.descent) / 2.0), tp)
    return footer_h


def open_dialog_crop_picker(activity, provider, feed_bmp, cfg, participants, chat, on_apply):
    """Interactive touch-draggable viewport cropper for choosing start & end boundaries of a dialog screenshot."""
    if activity is None or feed_bmp is None or safe(feed_bmp.isRecycled, True):
        return
    ink = _theme_col("key_dialogTextBlack", provider, Color.WHITE)
    accent = _theme_col("key_featuredStickers_addButton", provider, Color.rgb(0x33, 0x90, 0xEC))
    btn_ink = _theme_col("key_featuredStickers_buttonText", provider, Color.WHITE)
    hdr_bg = _theme_col("key_actionBarDefault", provider, Color.rgb(0x21, 0x2D, 0x3B))
    ftr_bg = _theme_col("key_chat_messagePanelBackground", provider, Color.rgb(0x1E, 0x28, 0x33))
    surface = alpha(ink, 0.07 if AndroidUtilities.isDarkColor(ink) else 0.09)

    fw = max(1, feed_bmp.getWidth())
    fh = max(1, feed_bmp.getHeight())
    header_h = dp(56)
    pin_h = dp(48) if cfg.pin_enabled else 0
    footer_h = dp(50)
    disp_h = _to_int(safe(lambda: AndroidUtilities.displaySize.y, 0), 0) or dp(780)
    screen_h = max(dp(480), disp_h - dp(32))
    screen_feed_h = max(64, screen_h - header_h - pin_h - footer_h)
    screen_frac = min(1.0, max(0.08, screen_feed_h / float(fh)))
    min_span = min(0.92, max(0.08, min(screen_frac * 0.25, 0.25)))

    if cfg.frame_mode == "custom":
        ct0 = max(0.0, min(1.0 - min_span, float(cfg.crop_top)))
        cb0 = max(ct0 + min_span, min(1.0, float(cfg.crop_bottom)))
    elif cfg.frame_mode == "full":
        ct0, cb0 = 0.0, 1.0
    else:
        cb0 = 1.0
        ct0 = max(0.0, 1.0 - screen_frac)

    state = {"ct": ct0, "cb": cb0, "drag": None, "start_y": 0.0, "start_ct": ct0, "start_cb": cb0, "rect": (0, 0, 1, 1)}
    closed = [False]
    title_str = cfg.effective_title(participants, chat)

    wrap = linear(activity, vertical=True)
    wrap.setPadding(dp(16), dp(8), dp(16), dp(4))

    info_lbl = label(activity, "", 12, alpha(ink, 0.72), bold=True)
    info_lbl.setGravity(Gravity.CENTER)
    wrap.addView(info_lbl, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 6))

    def update_info():
        sel_h = int(round((state["cb"] - state["ct"]) * fh))
        tot_h = header_h + pin_h + sel_h + footer_h
        pct = int(round((state["cb"] - state["ct"]) * 100))
        info_lbl.setText(f"Область: {pct}% ленты · итоговый кадр ~{fw}×{tot_h} px")

    pv_h_dp = int(min(370, max(240, int(disp_h * 0.48 / max(1.0, float(dp(1)))))))
    canvas_holder = [None]

    def on_draw(c):
        if closed[0] or safe(feed_bmp.isRecycled, True):
            return
        vw, vh = c.getWidth(), c.getHeight()
        if vw <= 0 or vh <= 0:
            return
        pad_v = dp(18)
        avail_w = max(1, vw - dp(12))
        avail_h = max(1, vh - pad_v * 2)
        sc = min(avail_w / float(fw), avail_h / float(fh))
        dw = max(dp(80), int(round(fw * sc)))
        dh = max(dp(100), int(round(fh * sc)))
        if dw > avail_w:
            dw = avail_w
        if dh > avail_h:
            dh = avail_h
        rx0 = (vw - dw) // 2
        ry0 = (vh - dh) // 2
        rx1 = rx0 + dw
        ry1 = ry0 + dh
        state["rect"] = (rx0, ry0, rx1, ry1)

        # Draw full feed bitmap
        bp = Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG)
        c.drawBitmap(feed_bmp, Rect(0, 0, fw, fh), Rect(rx0, ry0, rx1, ry1), bp)

        y_top = ry0 + state["ct"] * dh
        y_bot = ry0 + state["cb"] * dh

        # Dim outside selection
        scrim = Paint()
        scrim.setColor(jint(Color.argb(0x96, 0, 0, 0)))
        if y_top > ry0:
            c.drawRect(float(rx0), float(ry0), float(rx1), float(y_top), scrim)
        if y_bot < ry1:
            c.drawRect(float(rx0), float(y_bot), float(rx1), float(ry1), scrim)

        # Mini chrome indicators at crop top & bottom
        mini_h = dp(14)
        hp = Paint()
        hp.setColor(jint(alpha(hdr_bg, 0.92)))
        c.drawRect(float(rx0), float(max(0.0, y_top - mini_h)), float(rx1), float(y_top), hp)
        fp = Paint()
        fp.setColor(jint(alpha(ftr_bg, 0.92)))
        c.drawRect(float(rx0), float(y_bot), float(rx1), float(min(float(vh), y_bot + mini_h)), fp)

        mini_tp = Paint(Paint.ANTI_ALIAS_FLAG)
        mini_tp.setColor(jint(Color.WHITE))
        mini_tp.setTextSize(float(dp(9)))
        mini_tp.setTextAlign(Paint.Align.CENTER)
        c.drawText(f"▲ {title_str[:22]}", (rx0 + rx1) / 2.0, float(max(dp(10), y_top - dp(4))), mini_tp)
        c.drawText("▼ Панель ввода", (rx0 + rx1) / 2.0, float(min(float(vh - dp(3)), y_bot + dp(10))), mini_tp)

        # Selection frame border
        br = Paint(Paint.ANTI_ALIAS_FLAG)
        br.setStyle(Paint.Style.STROKE)
        br.setStrokeWidth(float(dp(2)))
        br.setColor(jint(accent))
        c.drawRect(float(rx0), float(y_top), float(rx1), float(y_bot), br)

        # Top & Bottom pill handles
        pill_w = dp(48)
        pill_h = dp(6)
        hp_p = Paint(Paint.ANTI_ALIAS_FLAG)
        hp_p.setColor(jint(accent))
        cx_mid = (rx0 + rx1) / 2.0
        c.drawRoundRect(RectF(cx_mid - pill_w / 2.0, y_top - pill_h / 2.0, cx_mid + pill_w / 2.0, y_top + pill_h / 2.0), float(dp(3)), float(dp(3)), hp_p)
        c.drawRoundRect(RectF(cx_mid - pill_w / 2.0, y_bot - pill_h / 2.0, cx_mid + pill_w / 2.0, y_bot + pill_h / 2.0), float(dp(3)), float(dp(3)), hp_p)

    def on_touch(ev):
        rx0, ry0, rx1, ry1 = state["rect"]
        dh = max(1.0, float(ry1 - ry0))
        act = ev.getActionMasked()
        ey = float(ev.getY())
        v = canvas_holder[0]
        if act == MotionEvent.ACTION_DOWN:
            parent = safe(v.getParent) if v is not None else None
            while parent is not None:
                safe(lambda p=parent: p.requestDisallowInterceptTouchEvent(True))
                parent = safe(parent.getParent)
            y_top = ry0 + state["ct"] * dh
            y_bot = ry0 + state["cb"] * dh
            hit = float(dp(26))
            d_top = abs(ey - y_top)
            d_bot = abs(ey - y_bot)
            if d_top <= hit and d_top <= d_bot:
                state["drag"] = "top"
            elif d_bot <= hit:
                state["drag"] = "bot"
            elif y_top < ey < y_bot:
                state["drag"] = "move"
            else:
                state["drag"] = "top" if d_top < d_bot else "bot"
            state["start_y"] = ey
            state["start_ct"] = state["ct"]
            state["start_cb"] = state["cb"]
            return True
        if act == MotionEvent.ACTION_MOVE and state["drag"] is not None:
            dy_frac = (ey - state["start_y"]) / dh
            if state["drag"] == "top":
                state["ct"] = max(0.0, min(state["cb"] - min_span, state["start_ct"] + dy_frac))
            elif state["drag"] == "bot":
                state["cb"] = min(1.0, max(state["ct"] + min_span, state["start_cb"] + dy_frac))
            elif state["drag"] == "move":
                span = state["start_cb"] - state["start_ct"]
                nct = max(0.0, min(1.0 - span, state["start_ct"] + dy_frac))
                state["ct"] = nct
                state["cb"] = nct + span
            update_info()
            if v is not None:
                safe(v.invalidate)
            return True
        if act in (MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL):
            state["drag"] = None
            parent = safe(v.getParent) if v is not None else None
            while parent is not None:
                safe(lambda p=parent: p.requestDisallowInterceptTouchEvent(False))
                parent = safe(parent.getParent)
            return True
        return False

    drawer_ref = None
    if UniversalView is not None and UniversalViewDelegate is not None and Drawer is not None:
        drawer_ref = Drawer(on_draw, on_touch)
        uv = UniversalView(activity, drawer_ref)
        uv.setWillNotDraw(False)
        uv.setClickable(True)
        uv.setBackground(rounded(surface, 12))
        canvas_holder[0] = uv
        wrap.addView(uv, LayoutHelper.createLinear(-1, pv_h_dp, 0, 0, 0, 8))
    else:
        fb = label(activity, "Выберите пресет ниже", 13, alpha(ink, 0.65))
        fb.setGravity(Gravity.CENTER)
        wrap.addView(fb, LayoutHelper.createLinear(-1, 60, 0, 0, 0, 8))

    hint_tv = label(activity, "Тяните верхнюю / нижнюю границу или перетаскивайте окно", 11.5, alpha(ink, 0.56))
    hint_tv.setGravity(Gravity.CENTER)
    hint_tv.setSingleLine(False)
    wrap.addView(hint_tv, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 8))

    presets_row = linear(activity, gravity=Gravity.CENTER_VERTICAL)
    def set_window(ct, cb, v=None):
        if v is not None:
            haptic(v)
        state["ct"] = max(0.0, min(1.0 - min_span, float(ct)))
        state["cb"] = max(state["ct"] + min_span, min(1.0, float(cb)))
        update_info()
        if canvas_holder[0] is not None:
            safe(canvas_holder[0].invalidate)

    preset_defs = (
        ("📱 Экран", lambda v: set_window(max(0.0, 1.0 - screen_frac), 1.0, v)),
        ("📜 Вся длина", lambda v: set_window(0.0, 1.0, v)),
        ("⬆️ Начало", lambda v: set_window(0.0, min(1.0, screen_frac), v)),
    )
    for idx_p, (ptitle, pfn) in enumerate(preset_defs):
        btn = label(activity, ptitle, 12, ink, bold=True)
        btn.setGravity(Gravity.CENTER)
        btn.setPadding(dp(8), dp(8), dp(8), dp(8))
        btn.setBackground(pressable(surface, 10, alpha(accent, 0.22)))
        btn.setClickable(True)
        btn.setFocusable(True)
        btn.setOnClickListener(OnClickListener(pfn))
        lp = LinearLayout.LayoutParams(0, -2, 1.0)
        if idx_p:
            lp.leftMargin = dp(6)
        presets_row.addView(btn, lp)
    wrap.addView(presets_row, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 4))

    update_info()

    def cleanup():
        if closed[0]:
            return
        closed[0] = True
        if not safe(feed_bmp.isRecycled, True):
            safe(feed_bmp.recycle)

    dlg = AlertDialogBuilder(activity, resources_provider=provider)
    dlg.set_title("Границы скриншота")
    dlg.set_view(wrap)
    def on_ok(d, _w):
        ct, cb = state["ct"], state["cb"]
        d.dismiss()
        cleanup()
        if on_apply is not None:
            mode = "full" if (ct <= 0.01 and cb >= 0.99) else "custom"
            on_apply(mode, ct, cb)
    def on_cancel(d, _w):
        d.dismiss()
        cleanup()
    dismiss_l = Dismiss(cleanup)
    wrap.setTag((drawer_ref, dismiss_l))
    dlg.set_positive_button("Применить", on_ok)
    dlg.set_negative_button("Отмена", on_cancel)
    shown = dlg.show()
    java_dlg = safe(dlg.get_dialog) or getattr(dlg, "_dialog", None) or getattr(dlg, "dialog", None) or shown
    if java_dlg is not None:
        if hasattr(java_dlg, "setOnDismissListener"):
            safe(lambda: java_dlg.setOnDismissListener(dismiss_l))
        elif hasattr(java_dlg, "set_on_dismiss_listener"):
            safe(lambda: java_dlg.set_on_dismiss_listener(cleanup))
