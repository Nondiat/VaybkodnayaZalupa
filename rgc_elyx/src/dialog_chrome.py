from src.env import (
    ActionBar, AlertDialogBuilder, AndroidUtilities, ApplicationLoader, BackDrawable, Bitmap,
    BitmapFactory, Canvas, Color, ColorUtils, CUSTOM_PARTICIPANT_PALETTE, ExteraConfig,
    FileLoader, FrameLayout, Gravity, ImageLoader, Layout, LayoutHelper, LinearLayout,
    LinearGradient, MotionEvent, OnClickListener, Paint, Path, PorterDuff, PorterDuffColorFilter,
    Rect, RectF, Shader, SharedConfig, StaticLayout, TextPaint, TextUtils, Theme, Typeface,
    UniversalView, UniversalViewDelegate, Utilities, View, _avatar_widget_classes, _to_int,
    alpha, dp, get_private_field, haptic, icon_res, jint, label, linear, new_bitmap, os, plural,
    pressable, rounded, safe, tcolor, warn,
)
from src.proxies import (Dismiss, Drawer)
from src.masks import (shift_anim_slots)
from src.peers import (peer_title)
from src.custom_media import (_custom_avatar_drawable, extract_custom_media_thumb)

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
        self.pin_thumb_path = ""
        self.pin_count = 1
        self.pin_index = 1
        self.panel_style = "classic"  # "classic" | "floating"
        self.blur_mode = "auto"  # "auto" | "on" | "off"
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

    def panel_label(self):
        return "Плавающая" if self.panel_style == "floating" else "Классика"

    def blur_label(self):
        return {"auto": "Авто", "on": "Вкл", "off": "Выкл"}.get(self.blur_mode, "Авто")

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
            str(self.pin_thumb_path),
            int(self.pin_count),
            int(self.pin_index),
            str(self.panel_style),
            str(self.blur_mode),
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


def compute_aspect_fit_bounds(cx, cy, max_size, intrinsic_w, intrinsic_h):
    """Compute centered (left, top, right, bottom) fitting intrinsic_w x intrinsic_h inside max_size without distortion."""
    sz = max(2.0, float(max_size))
    iw = float(intrinsic_w or 0)
    ih = float(intrinsic_h or 0)
    if iw > 0.0 and ih > 0.0:
        scale = min(sz / iw, sz / ih)
        w = max(2.0, iw * scale)
        h = max(2.0, ih * scale)
    else:
        w = h = sz
    l = int(round(float(cx) - w * 0.5))
    t = int(round(float(cy) - h * 0.5))
    return l, t, l + max(2, int(round(w))), t + max(2, int(round(h)))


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


def _bold_typeface():
    tf = safe(lambda: AndroidUtilities.bold())
    if tf is not None:
        return tf
    tf = safe(lambda: AndroidUtilities.getTypeface("fonts/rmedium.ttf"))
    return tf if tf is not None else Typeface.DEFAULT_BOLD


def _regular_typeface():
    tf = safe(lambda: AndroidUtilities.getTypeface(""))
    return tf if tf is not None else Typeface.DEFAULT


def _clone_drawable(dr):
    if dr is None:
        return None
    cs = safe(dr.getConstantState)
    if cs is None:
        return None
    cloned = safe(lambda: cs.newDrawable())
    if cloned is None:
        return None
    return safe(cloned.mutate) or cloned


def _extract_view_drawable(view):
    if view is None:
        return None
    dr = safe(view.getDrawable) if hasattr(view, "getDrawable") else None
    if dr is None and hasattr(view, "getIconView"):
        iv = safe(view.getIconView)
        if iv is not None:
            dr = safe(iv.getDrawable)
    if dr is None:
        iv = safe(lambda: get_private_field(view, "iconView"))
        if iv is not None:
            dr = safe(iv.getDrawable)
    return _clone_drawable(dr)


def probe_client_chrome(chat, provider=None):
    """Safely inspect live Telegram/exteraGram chrome metrics, ExteraConfig styling, and cloned native icon drawables."""
    header_h = _to_int(safe(lambda: ActionBar.getCurrentActionBarHeight(), 0), 0)
    if header_h < dp(44) or header_h > dp(80):
        header_h = dp(56)
    blur_enabled = bool(safe(lambda: SharedConfig.chatBlurEnabled(), True))
    disable_dividers = False
    avatar_radius_dp = None
    if ExteraConfig is not None:
        disable_dividers = bool(safe(lambda: getattr(ExteraConfig, "disableDividers", False), False))
        raw_corners = safe(lambda: ExteraConfig.getAvatarCorners(42.0), None)
        if raw_corners is not None:
            try:
                avatar_radius_dp = max(0.0, min(21.0, float(raw_corners)))
            except Exception:
                avatar_radius_dp = None
        else:
            ac = safe(lambda: getattr(ExteraConfig, "avatarCorners", None), None)
            if ac is not None:
                try:
                    # ExteraConfig.avatarCorners is 0..28 where 28 is full circle
                    frac = max(0.0, min(1.0, float(ac) / 28.0))
                    avatar_radius_dp = 21.0 * frac
                except Exception:
                    avatar_radius_dp = None
        ex_blur = safe(lambda: getattr(ExteraConfig, "blurActionBar", None), None)
        if ex_blur is not None:
            blur_enabled = blur_enabled or bool(ex_blur)

    icons = {}
    if chat is not None and not getattr(chat, "is_custom_chat", False):
        ab = safe(chat.getActionBar)
        if ab is not None:
            back_btn = safe(lambda: get_private_field(ab, "backButtonImageView"))
            back_dr = _extract_view_drawable(back_btn)
            if back_dr is not None:
                icons["back"] = back_dr
        enter = safe(chat.getChatActivityEnterView) or safe(lambda: get_private_field(chat, "chatActivityEnterView"))
        if enter is not None:
            for key, field_names in (
                ("emoji", ("emojiButton",)),
                ("attach", ("attachButton",)),
                ("send", ("sendButton",)),
                ("mic", ("audioVideoButtonContainer", "recordCircle")),
            ):
                for fname in field_names:
                    v = safe(lambda fn=fname: get_private_field(enter, fn))
                    dr = _extract_view_drawable(v)
                    if dr is not None:
                        icons[key] = dr
                        break

    return {
        "header_h": header_h,
        "blur": blur_enabled,
        "disable_dividers": disable_dividers,
        "avatar_radius_dp": avatar_radius_dp,
        "icons": icons,
    }


def _should_blur(cfg, chrome):
    mode = getattr(cfg, "blur_mode", "auto")
    if mode == "on":
        return True
    if mode == "off":
        return False
    return bool(chrome.get("blur", True)) if chrome else True


def _draw_frosted_backdrop(canvas, backdrop_bmp, l, t, r, b, tint_col, blur_on=True, clip_path=None, tint_alpha=None):
    """Draw authentic Telegram frosted glass blur over backdrop_bmp + theme tint, or crisp opaque fill when blur is off."""
    w = max(0, int(r) - int(l))
    h = max(0, int(b) - int(t))
    if w <= 0 or h <= 0:
        return
    is_dark_bg = bool(safe(lambda: AndroidUtilities.isDarkColor(tint_col), True))
    if tint_alpha is None:
        tint_alpha = 0.84 if is_dark_bg else 0.87
    can_blur = (
        blur_on
        and backdrop_bmp is not None
        and not safe(backdrop_bmp.isRecycled, True)
        and backdrop_bmp.getWidth() > 2
        and backdrop_bmp.getHeight() > 2
    )
    canvas.save()
    try:
        if clip_path is not None:
            canvas.clipPath(clip_path)
        else:
            canvas.clipRect(float(l), float(t), float(r), float(b))
        if can_blur:
            bw, bh = backdrop_bmp.getWidth(), backdrop_bmp.getHeight()
            sl = max(0, min(bw - 1, int(l)))
            st = max(0, min(bh - 1, int(t)))
            sr = max(sl + 1, min(bw, int(r)))
            sb = max(st + 1, min(bh, int(b)))
            sw = max(4, min(sr - sl, int(round((sr - sl) / 6.0))))
            sh = max(4, min(sb - st, int(round((sb - st) / 6.0))))
            small = safe(lambda: new_bitmap(sw, sh))
            if small is not None:
                try:
                    bp = Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG)
                    Canvas(small).drawBitmap(backdrop_bmp, Rect(sl, st, sr, sb), Rect(0, 0, sw, sh), bp)
                    safe(lambda: Utilities.stackBlurBitmap(small, jint(11)))
                    canvas.drawBitmap(small, Rect(0, 0, sw, sh), Rect(int(l), int(t), int(r), int(b)), bp)
                finally:
                    safe(small.recycle)
            overlay = Paint(Paint.ANTI_ALIAS_FLAG)
            overlay.setColor(jint(alpha(tint_col, tint_alpha)))
            canvas.drawRect(float(l), float(t), float(r), float(b), overlay)
        else:
            fill = Paint(Paint.ANTI_ALIAS_FLAG)
            fill.setColor(jint(tint_col))
            canvas.drawRect(float(l), float(t), float(r), float(b), fill)
    finally:
        canvas.restore()


def _draw_crisp_icon(canvas, ctx, res_id, cx, cy, max_size, color, live_drawable=None):
    """Draw native Android drawable preserving intrinsic aspect ratio (no squashing) with optional live-cloned icon."""
    dr = _clone_drawable(live_drawable) if live_drawable is not None else None
    if dr is None and res_id and ctx is not None:
        raw = safe(lambda: ctx.getDrawable(res_id))
        if raw is not None:
            dr = safe(raw.mutate) or raw
    if dr is None:
        return False
    iw = safe(dr.getIntrinsicWidth, 0) or 0
    ih = safe(dr.getIntrinsicHeight, 0) or 0
    bl, bt, br, bb = compute_aspect_fit_bounds(cx, cy, max_size, iw, ih)
    safe(lambda: dr.setColorFilter(PorterDuffColorFilter(jint(color), PorterDuff.Mode.SRC_IN)))
    safe(lambda: (dr.setBounds(jint(bl), jint(bt), jint(br), jint(bb)), dr.draw(canvas)))
    return True


def _draw_back_arrow(canvas, ctx, cx, cy, size, color, live_drawable=None):
    if live_drawable is not None:
        if _draw_crisp_icon(canvas, ctx, 0, cx, cy, size, color, live_drawable=live_drawable):
            return
    if BackDrawable is not None:
        bd = safe(lambda: BackDrawable(False))
        if bd is not None:
            ok = safe(lambda: (
                bd.setColor(jint(color)),
                bd.setRotation(0.0, False),
                bd.setBounds(
                    jint(int(round(cx - size * 0.5))),
                    jint(int(round(cy - size * 0.5))),
                    jint(int(round(cx + size * 0.5))),
                    jint(int(round(cy + size * 0.5))),
                ),
                bd.draw(canvas),
                True,
            ), False)
            if ok:
                return
    if _draw_crisp_icon(canvas, ctx, icon_res("ic_ab_back", "msg_arrow_back"), cx, cy, size, color):
        return
    # Pure crisp vector fallback
    p = Paint(Paint.ANTI_ALIAS_FLAG)
    p.setColor(jint(color))
    p.setStyle(Paint.Style.STROKE)
    p.setStrokeWidth(float(dp(2.0)))
    p.setStrokeCap(Paint.Cap.ROUND)
    p.setStrokeJoin(Paint.Join.ROUND)
    r = float(size) * 0.34
    canvas.drawLine(float(cx + r), float(cy), float(cx - r), float(cy), p)
    canvas.drawLine(float(cx - r * 0.1), float(cy - r * 0.85), float(cx - r), float(cy), p)
    canvas.drawLine(float(cx - r * 0.1), float(cy + r * 0.85), float(cx - r), float(cy), p)


def _draw_pin_list_vector(canvas, cx, cy, color):
    """Crisp Telegram-style multi-pin list icon fallback."""
    p = Paint(Paint.ANTI_ALIAS_FLAG)
    p.setColor(jint(color))
    p.setStyle(Paint.Style.STROKE)
    p.setStrokeWidth(float(dp(1.7)))
    p.setStrokeCap(Paint.Cap.ROUND)
    lx0 = float(cx - dp(8))
    lx1 = float(cx + dp(2))
    canvas.drawLine(lx0, float(cy - dp(4.5)), lx1, float(cy - dp(4.5)), p)
    canvas.drawLine(lx0, float(cy), lx1, float(cy), p)
    canvas.drawLine(lx0, float(cy + dp(4.5)), float(cx - dp(1)), float(cy + dp(4.5)), p)
    # Mini pin silhouette on right
    fill = Paint(Paint.ANTI_ALIAS_FLAG)
    fill.setColor(jint(color))
    canvas.drawCircle(float(cx + dp(6.2)), float(cy - dp(2.0)), float(dp(2.3)), fill)
    canvas.drawLine(float(cx + dp(6.2)), float(cy + dp(0.2)), float(cx + dp(6.2)), float(cy + dp(5.5)), p)


def _draw_typing_dots(canvas, x_left, cy, color):
    """Draw Telegram's crisp 3-dot typing indicator before 'печатает...' / 'записывает...'."""
    p = Paint(Paint.ANTI_ALIAS_FLAG)
    r = float(dp(1.7))
    gap = float(dp(4.8))
    alphas = (0.95, 0.72, 0.48)
    for i, a in enumerate(alphas):
        p.setColor(jint(alpha(color, a)))
        canvas.drawCircle(float(x_left + r + i * gap), float(cy + dp(0.8)), r, p)
    return int(round(dp(17.5)))


def _draw_peer_badge(canvas, ctx, peer_obj, x_left, cy, title_col, accent_col):
    """Draw verified or premium badge right after the chat title if peer_obj has those flags."""
    if peer_obj is None:
        return 0
    if bool(getattr(peer_obj, "verified", False)):
        res = icon_res("profile_verified", "msg_verified")
        if res and _draw_crisp_icon(canvas, ctx, res, x_left + dp(8), cy + dp(0.5), dp(16), accent_col):
            return dp(18)
    if bool(getattr(peer_obj, "premium", False)):
        res = icon_res("msg_premium_liststar", "photo_star")
        if res and _draw_crisp_icon(canvas, ctx, res, x_left + dp(8), cy + dp(0.5), dp(15), accent_col):
            return dp(18)
    return 0


def _ellipsize_text(text, paint, max_w):
    s = str(text or "")
    if not s or max_w <= 4:
        return ""
    res = safe(lambda: str(TextUtils.ellipsize(s, paint, float(max_w), TextUtils.TruncateAt.END)))
    return res if res is not None else s


def _avatar_clip_path(cx, cy, radius, corner_radius_px=None):
    clip = Path()
    if corner_radius_px is not None and corner_radius_px < radius - 1.0:
        rect = RectF(float(cx - radius), float(cy - radius), float(cx + radius), float(cy + radius))
        cr = max(0.0, float(corner_radius_px))
        clip.addRoundRect(rect, cr, cr, Path.Direction.CW)
    else:
        clip.addCircle(float(cx), float(cy), float(radius), Path.Direction.CW)
    return clip


def _draw_monogram_avatar(canvas, cx, cy, radius, name, seed_id, corner_radius_px=None):
    pal = CUSTOM_PARTICIPANT_PALETTE
    base = pal[abs(int(seed_id or 0)) % len(pal)]
    top_c = ColorUtils.blendARGB(base, Color.WHITE, 0.24)
    p = Paint(Paint.ANTI_ALIAS_FLAG)
    p.setShader(LinearGradient(
        float(cx - radius), float(cy - radius), float(cx + radius), float(cy + radius),
        jint(top_c), jint(base), Shader.TileMode.CLAMP,
    ))
    clip = _avatar_clip_path(cx, cy, radius, corner_radius_px=corner_radius_px)
    canvas.save()
    try:
        canvas.clipPath(clip)
        canvas.drawRect(float(cx - radius), float(cy - radius), float(cx + radius), float(cy + radius), p)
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
        ink.setTypeface(_bold_typeface())
        ink.setTextAlign(Paint.Align.CENTER)
        fm = ink.getFontMetrics()
        canvas.drawText(letters, float(cx), float(cy - (fm.ascent + fm.descent) / 2.0), ink)
    finally:
        canvas.restore()


def _draw_bitmap_in_avatar_clip(canvas, bmp, cx, cy, radius, corner_radius_px=None):
    if bmp is None or safe(bmp.isRecycled, True):
        return False
    bw, bh = int(safe(bmp.getWidth, 0) or 0), int(safe(bmp.getHeight, 0) or 0)
    if bw <= 0 or bh <= 0:
        return False
    side = min(bw, bh)
    sx0 = (bw - side) // 2
    sy0 = (bh - side) // 2
    l, t = int(round(cx - radius)), int(round(cy - radius))
    r, b = int(round(cx + radius)), int(round(cy + radius))
    clip = _avatar_clip_path(cx, cy, radius, corner_radius_px=corner_radius_px)
    canvas.save()
    try:
        canvas.clipPath(clip)
        bp = Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG)
        canvas.drawBitmap(bmp, Rect(sx0, sy0, sx0 + side, sy0 + side), Rect(l, t, r, b), bp)
        return True
    finally:
        canvas.restore()


def _draw_peer_avatar_circle(canvas, cx, cy, radius, avatar_path, peer_obj, fallback_name, seed_id, account, avatar_cache=None, corner_radius_px=None):
    cache = avatar_cache if avatar_cache is not None else {}
    l, t = int(round(cx - radius)), int(round(cy - radius))
    r, b = int(round(cx + radius)), int(round(cy + radius))
    clip = _avatar_clip_path(cx, cy, radius, corner_radius_px=corner_radius_px)

    def _draw_path_file(path_str):
        bmp = safe(lambda: BitmapFactory.decodeFile(path_str))
        if bmp is not None:
            try:
                if _draw_bitmap_in_avatar_clip(canvas, bmp, cx, cy, radius, corner_radius_px=corner_radius_px):
                    return True
            finally:
                safe(bmp.recycle)
        dr = safe(lambda: _custom_avatar_drawable(path_str, cache))
        if dr is not None:
            canvas.save()
            try:
                canvas.clipPath(clip)
                safe(lambda: (dr.setBounds(l, t, r, b), dr.draw(canvas)))
                return True
            finally:
                canvas.restore()
        return False

    if avatar_path and os.path.isfile(avatar_path):
        if _draw_path_file(avatar_path):
            return
    if peer_obj is not None:
        photo_obj = getattr(peer_obj, "photo", None)
        if photo_obj is not None:
            loader = safe(lambda: FileLoader.getInstance(jint(account)))
            for loc_attr in ("photo_small", "photo_big"):
                loc = getattr(photo_obj, loc_attr, None)
                if loc is None:
                    continue
                if loader is not None:
                    fp = safe(lambda lc=loc: loader.getPathToAttach(lc, True)) or safe(lambda lc=loc: loader.getPathToAttach(lc, False))
                    if fp is not None and fp.exists() and fp.length() > 0:
                        if _draw_path_file(str(fp.getAbsolutePath())):
                            return
                # Check ImageLoader RAM cache before falling back to AvatarDrawable
                vol_id = getattr(loc, "volume_id", 0)
                loc_id = getattr(loc, "local_id", 0)
                if vol_id or loc_id:
                    key = f"{vol_id}_{loc_id}"
                    mem_dr = safe(lambda k=key: ImageLoader.getInstance().getImageFromMemory(k))
                    mem_bmp = safe(mem_dr.getBitmap) if mem_dr is not None and hasattr(mem_dr, "getBitmap") else None
                    if mem_bmp is not None and _draw_bitmap_in_avatar_clip(canvas, mem_bmp, cx, cy, radius, corner_radius_px=corner_radius_px):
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
    _draw_monogram_avatar(canvas, cx, cy, radius, fallback_name, seed_id, corner_radius_px=corner_radius_px)


def draw_top_chrome_shadow(canvas, width, y_top, provider, chrome=None):
    """Draw Telegram's subtle elevation shadow + hairline directly below header (or pinned bar)."""
    disable_div = bool(chrome.get("disable_dividers", False)) if chrome else False
    if not disable_div:
        div_col = _theme_col("key_divider", provider, Color.argb(0x1E, 0, 0, 0))
        div_p = Paint()
        div_p.setColor(jint(alpha(div_col, 0.72)))
        canvas.drawRect(0.0, float(y_top - max(1, dp(0.5))), float(width), float(y_top), div_p)
    sh_dr = safe(lambda: getattr(Theme, "headerShadowDrawable", None))
    sh_h = dp(3)
    if sh_dr is not None:
        cloned = _clone_drawable(sh_dr) or sh_dr
        ok = safe(lambda: (cloned.setBounds(jint(0), jint(y_top), jint(width), jint(y_top + sh_h)), cloned.draw(canvas), True), False)
        if ok:
            return
    sp = Paint()
    sp.setShader(LinearGradient(
        0.0, float(y_top), 0.0, float(y_top + sh_h),
        jint(Color.argb(0x20, 0, 0, 0)), jint(0), Shader.TileMode.CLAMP,
    ))
    canvas.drawRect(0.0, float(y_top), float(width), float(y_top + sh_h), sp)


def draw_dialog_header(canvas, width, cfg, participants, chat, provider, account, ctx, avatar_cache=None, backdrop_bmp=None, chrome=None):
    """Draw authentic Telegram/exteraGram ActionBar header (no Android status bar). Returns header height in px."""
    header_h = int(chrome.get("header_h", dp(56))) if chrome else dp(56)
    bg_col = _theme_col("key_actionBarDefault", provider, Color.rgb(0x21, 0x2D, 0x3B))
    title_col = _theme_col("key_actionBarDefaultTitle", provider, Color.WHITE)
    sub_col = _theme_col("key_actionBarDefaultSubtitle", provider, alpha(title_col, 0.68))
    icon_col = _theme_col("key_actionBarDefaultIcon", provider, title_col)
    raw_online_col = _theme_col(
        "key_chat_status", provider,
        _theme_col("key_windowBackgroundWhiteBlueText", provider, Color.rgb(0x52, 0xA8, 0xF5)),
    )
    # Contrast guard for Classic Blue ActionBar theme where blue-on-blue online status would be illegible
    contrast = safe(lambda: float(ColorUtils.calculateContrast(jint(raw_online_col | 0xFF000000), jint(bg_col | 0xFF000000))), 3.5)
    online_col = raw_online_col if contrast >= 2.2 else title_col
    badge_col = _theme_col("key_chats_verifiedBackground", provider, online_col)
    if safe(lambda: float(ColorUtils.calculateContrast(jint(badge_col | 0xFF000000), jint(bg_col | 0xFF000000))), 3.5) < 2.0:
        badge_col = title_col

    blur_on = _should_blur(cfg, chrome)
    _draw_frosted_backdrop(canvas, backdrop_bmp, 0, 0, width, header_h, bg_col, blur_on=blur_on)

    cy = header_h / 2.0
    icons = chrome.get("icons", {}) if chrome else {}
    _draw_back_arrow(canvas, ctx, dp(28), cy, dp(24), icon_col, live_drawable=icons.get("back"))

    av_path, av_peer, av_name, av_seed = cfg.effective_avatar(participants, chat)
    av_rad_px = dp(21)  # 42dp exact ChatAvatarContainer size
    ex_rad_dp = chrome.get("avatar_radius_dp", None) if chrome else None
    corner_px = dp(ex_rad_dp) if ex_rad_dp is not None else None
    _draw_peer_avatar_circle(
        canvas, dp(77), cy, av_rad_px, av_path, av_peer, av_name, av_seed, account,
        avatar_cache=avatar_cache, corner_radius_px=corner_px,
    )

    # Right ActionBarMenuItem 48dp slots
    _draw_crisp_icon(canvas, ctx, icon_res("ic_ab_other", "msg_more"), width - dp(24), cy, dp(24), icon_col)
    if cfg.chat_type == "pm":
        _draw_crisp_icon(canvas, ctx, icon_res("ic_call", "msg_calls"), width - dp(72), cy, dp(23), icon_col)
        text_right = width - dp(98)
    else:
        text_right = width - dp(50)

    text_left = dp(110)
    max_w = max(dp(40), text_right - text_left)

    title_str = cfg.effective_title(participants, chat)
    status_str = cfg.effective_status(participants, chat)
    has_badge = bool(av_peer is not None and (getattr(av_peer, "verified", False) or getattr(av_peer, "premium", False)))
    title_max_w = max(dp(30), max_w - (dp(20) if has_badge else 0))

    tp_title = TextPaint(Paint.ANTI_ALIAS_FLAG)
    tp_title.setColor(jint(title_col))
    tp_title.setTextSize(float(dp(18.0)))
    tp_title.setTypeface(_bold_typeface())
    shown_title = _ellipsize_text(title_str, tp_title, title_max_w)
    title_w = float(safe(lambda: tp_title.measureText(shown_title), 0.0) or 0.0)

    if status_str:
        low = status_str.lower()
        is_typing = any(k in low for k in ("печатает", "typing", "записывает", "recording", "выбирает"))
        is_accent_status = (
            (is_typing or "в сети" in low or "online" in low)
            and "участник" not in low
        )
        stat_col = online_col if is_accent_status else sub_col
        tp_sub = TextPaint(Paint.ANTI_ALIAS_FLAG)
        tp_sub.setColor(jint(stat_col))
        tp_sub.setTextSize(float(dp(14.0)))
        tp_sub.setTypeface(_regular_typeface())

        tfm = tp_title.getFontMetrics()
        sfm = tp_sub.getFontMetrics()
        t_cy = header_h * 0.345
        s_cy = header_h * 0.715
        t_y = t_cy - (tfm.ascent + tfm.descent) / 2.0
        s_y = s_cy - (sfm.ascent + sfm.descent) / 2.0
        canvas.drawText(shown_title, float(text_left), float(t_y), tp_title)
        if has_badge:
            _draw_peer_badge(canvas, ctx, av_peer, int(round(text_left + title_w + dp(4))), t_cy, title_col, badge_col)

        sub_x = text_left
        sub_max_w = max_w
        if is_typing:
            dots_w = _draw_typing_dots(canvas, sub_x, s_cy, stat_col)
            sub_x += dots_w
            sub_max_w = max(dp(30), max_w - dots_w)
        shown_sub = _ellipsize_text(status_str, tp_sub, sub_max_w)
        canvas.drawText(shown_sub, float(sub_x), float(s_y), tp_sub)
    else:
        tfm = tp_title.getFontMetrics()
        t_y = cy - (tfm.ascent + tfm.descent) / 2.0
        canvas.drawText(shown_title, float(text_left), float(t_y), tp_title)
        if has_badge:
            _draw_peer_badge(canvas, ctx, av_peer, int(round(text_left + title_w + dp(4))), cy, title_col, badge_col)

    return header_h


def draw_pinned_bar(canvas, width, y_top, cfg, provider, ctx, backdrop_bmp=None, chrome=None):
    """Draw authentic Telegram pinned message bar below header (single or multi-pin with segmented indicator). Returns height in px."""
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
    close_col = _theme_col("key_chat_topPanelClose", provider, alpha(msg_col, 0.56))
    div_col = _theme_col("key_divider", provider, alpha(msg_col, 0.12))

    blur_on = _should_blur(cfg, chrome)
    _draw_frosted_backdrop(canvas, backdrop_bmp, 0, y_top, width, y_top + pin_h, bg_col, blur_on=blur_on)

    # Hairline separating ActionBar and PinnedBar
    if not (chrome and chrome.get("disable_dividers", False)):
        div_p = Paint()
        div_p.setColor(jint(alpha(div_col, 0.72)))
        canvas.drawRect(0.0, float(y_top), float(width), float(y_top + max(1, dp(0.5))), div_p)

    # Left vertical bar (solid for 1 pin; 2 or 3 native segments for multi-pin)
    cnt = max(1, int(cfg.pin_count or 1))
    idx = max(1, min(cnt, int(cfg.pin_index or cnt)))
    bar_x = float(dp(10))
    bar_w = float(max(2, dp(2.3)))
    bar_top = float(y_top + dp(8))
    bar_bot = float(y_top + pin_h - dp(8))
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
        inactive_col = alpha(line_col, 0.30)
        for si in range(seg_n):
            sy0 = bar_top + si * (seg_h + gap)
            sy1 = sy0 + seg_h
            seg_p.setColor(jint(line_col if si == active_seg else inactive_col))
            canvas.drawRoundRect(RectF(bar_x, sy0, bar_x + bar_w, sy1), bar_r, bar_r, seg_p)

    text_left = dp(20)
    # Optional 32x32 rounded thumbnail if pinned message has media
    thumb_path = str(getattr(cfg, "pin_thumb_path", "") or "")
    if thumb_path and os.path.isfile(thumb_path):
        tbmp = safe(lambda: BitmapFactory.decodeFile(thumb_path)) or safe(lambda: extract_custom_media_thumb(thumb_path, "video"))
        if tbmp is not None:
            try:
                th_sz = dp(32)
                tl = dp(20)
                tt = y_top + (pin_h - th_sz) // 2
                clip = Path()
                clip.addRoundRect(RectF(float(tl), float(tt), float(tl + th_sz), float(tt + th_sz)), float(dp(3)), float(dp(3)), Path.Direction.CW)
                canvas.save()
                try:
                    canvas.clipPath(clip)
                    bw, bh = max(1, tbmp.getWidth()), max(1, tbmp.getHeight())
                    side = min(bw, bh)
                    sx0, sy0 = (bw - side) // 2, (bh - side) // 2
                    bp = Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG)
                    canvas.drawBitmap(tbmp, Rect(sx0, sy0, sx0 + side, sy0 + side), Rect(tl, tt, tl + th_sz, tt + th_sz), bp)
                finally:
                    canvas.restore()
                text_left = dp(60)
            finally:
                safe(tbmp.recycle)

    text_right = width - dp(48)
    max_w = max(dp(40), text_right - text_left)

    tp_title = TextPaint(Paint.ANTI_ALIAS_FLAG)
    tp_title.setColor(jint(title_col))
    tp_title.setTextSize(float(dp(14.0)))
    tp_title.setTypeface(_bold_typeface())
    shown_title = _ellipsize_text(cfg.effective_pin_title(), tp_title, max_w)

    tp_msg = TextPaint(Paint.ANTI_ALIAS_FLAG)
    tp_msg.setColor(jint(msg_col))
    tp_msg.setTextSize(float(dp(14.0)))
    tp_msg.setTypeface(_regular_typeface())
    preview_txt = (str(cfg.pin_text or "").replace("\n", " ").strip()) or "Сообщение"
    shown_msg = _ellipsize_text(preview_txt, tp_msg, max_w)

    tfm = tp_title.getFontMetrics()
    mfm = tp_msg.getFontMetrics()
    canvas.drawText(shown_title, float(text_left), float(y_top + dp(15.5) - (tfm.ascent + tfm.descent) / 2.0), tp_title)
    canvas.drawText(shown_msg, float(text_left), float(y_top + dp(34.0) - (mfm.ascent + mfm.descent) / 2.0), tp_msg)

    rcx = width - dp(24)
    rcy = y_top + pin_h / 2.0
    if cnt >= 2:
        plist_res = icon_res("pin_list", "msg_pin_list")
        if not (plist_res and _draw_crisp_icon(canvas, ctx, plist_res, rcx, rcy, dp(22), close_col)):
            _draw_pin_list_vector(canvas, rcx, rcy, close_col)
    else:
        _draw_crisp_icon(canvas, ctx, icon_res("msg_close", "ic_close_white", "msg_pin"), rcx, rcy, dp(20), close_col)
    return pin_h


def _build_draft_layout(draft, text_size_px, max_w, color, max_lines=3):
    tp = TextPaint(Paint.ANTI_ALIAS_FLAG)
    tp.setColor(jint(color))
    tp.setTextSize(float(text_size_px))
    tp.setTypeface(_regular_typeface())
    w = max(dp(40), int(max_w))
    sl = safe(lambda: StaticLayout.Builder.obtain(draft, 0, len(draft), tp, jint(w))
              .setAlignment(Layout.Alignment.ALIGN_NORMAL)
              .setLineSpacing(0.0, 1.0)
              .setIncludePad(False)
              .setMaxLines(jint(max_lines))
              .setEllipsize(TextUtils.TruncateAt.END)
              .build())
    if sl is None:
        sl = safe(lambda: StaticLayout(draft, tp, jint(w), Layout.Alignment.ALIGN_NORMAL, 1.0, 0.0, False))
    return tp, sl


def measure_dialog_footer_height(width, cfg):
    """Measure dynamic height of the native bottom input panel (expands smoothly up to 3 lines for long drafts)."""
    is_float = getattr(cfg, "panel_style", "classic") == "floating"
    base_h = dp(60) if is_float else dp(51)
    draft = str(getattr(cfg, "draft_text", "") or "").strip()
    if not draft:
        return base_h
    if is_float:
        max_w = max(dp(60), int(width) - dp(8 + 62 + 46 + 16))
        _, sl = _build_draft_layout(draft, dp(17.0), max_w, Color.WHITE, max_lines=3)
        if sl is None:
            return base_h
        lines = min(3, max(1, int(safe(sl.getLineCount, 1) or 1)))
        lh = int(safe(sl.getHeight, dp(22)) or dp(22))
        if lines <= 1:
            return base_h
        return max(base_h, dp(14) + dp(20) + lh)
    max_w = max(dp(60), int(width) - dp(52 + 54))
    _, sl = _build_draft_layout(draft, dp(18.0), max_w, Color.WHITE, max_lines=3)
    if sl is None:
        return base_h
    lines = min(3, max(1, int(safe(sl.getLineCount, 1) or 1)))
    lh = int(safe(sl.getHeight, dp(23)) or dp(23))
    if lines <= 1:
        return base_h
    return max(base_h, dp(24) + lh)


def draw_dialog_footer(canvas, width, y_top, cfg, provider, ctx, backdrop_bmp=None, chrome=None):
    """Draw authentic Telegram ChatActivityEnterView bottom input panel (classic frosted bar or modern floating glass pill)."""
    footer_h = measure_dialog_footer_height(width, cfg)
    bg_col = _theme_col("key_chat_messagePanelBackground", provider, Color.rgb(0x1E, 0x28, 0x33))
    text_col = _theme_col("key_chat_messagePanelText", provider, Color.WHITE)
    hint_col = _theme_col("key_chat_messagePanelHint", provider, alpha(text_col, 0.48))
    icon_col = _theme_col("key_chat_messagePanelIcons", provider, alpha(text_col, 0.68))
    send_col = _theme_col(
        "key_chat_messagePanelSend", provider,
        _theme_col("key_windowBackgroundWhiteBlueText", provider, Color.rgb(0x4C, 0xA3, 0xEF)),
    )
    div_col = _theme_col("key_divider", provider, alpha(text_col, 0.12))
    blur_on = _should_blur(cfg, chrome)
    icons = chrome.get("icons", {}) if chrome else {}
    draft = str(getattr(cfg, "draft_text", "") or "").strip()

    if getattr(cfg, "panel_style", "classic") == "floating":
        margin = dp(8)
        btn_d = dp(46)
        pill_l = float(margin)
        pill_r = float(width - margin - btn_d - dp(6))
        pill_b = float(y_top + footer_h - margin)
        pill_h = max(float(btn_d), float(footer_h - margin - dp(6)))
        pill_t = pill_b - pill_h
        rad = float(dp(23))
        is_dark_panel = bool(safe(lambda: AndroidUtilities.isDarkColor(bg_col), True))

        # Subtle elevation halo behind pill & circle
        sh_p = Paint(Paint.ANTI_ALIAS_FLAG)
        sh_p.setColor(jint(Color.argb(0x18 if is_dark_panel else 0x12, 0, 0, 0)))
        canvas.drawRoundRect(RectF(pill_l, pill_t + dp(1.5), pill_r, pill_b + dp(1.5)), rad, rad, sh_p)

        pill_path = Path()
        pill_path.addRoundRect(RectF(pill_l, pill_t, pill_r, pill_b), rad, rad, Path.Direction.CW)
        _draw_frosted_backdrop(
            canvas, backdrop_bmp, int(pill_l), int(pill_t), int(pill_r), int(pill_b),
            bg_col, blur_on=blur_on, clip_path=pill_path, tint_alpha=(0.86 if is_dark_panel else 0.90),
        )
        stroke_p = Paint(Paint.ANTI_ALIAS_FLAG)
        stroke_p.setStyle(Paint.Style.STROKE)
        stroke_p.setStrokeWidth(float(max(1, dp(0.75))))
        stroke_p.setColor(jint(Color.argb(0x22, 255, 255, 255) if is_dark_panel else Color.argb(0x16, 0, 0, 0)))
        canvas.drawPath(pill_path, stroke_p)

        cy_btn = pill_b - btn_d * 0.5
        _draw_crisp_icon(
            canvas, ctx, icon_res("input_smile", "msg_panel_smiles", "msg_sticker"),
            pill_l + dp(23), cy_btn, dp(23), icon_col, live_drawable=icons.get("emoji"),
        )
        if not draft:
            _draw_crisp_icon(
                canvas, ctx, icon_res("input_attach", "msg_input_attach2", "msg_photo_attach"),
                pill_r - dp(23), cy_btn, dp(23), icon_col, live_drawable=icons.get("attach"),
            )
            text_right = int(pill_r - dp(46))
        else:
            text_right = int(pill_r - dp(16))

        text_left = int(pill_l + dp(46))
        max_w = max(dp(40), text_right - text_left)
        if draft:
            _, sl = _build_draft_layout(draft, dp(17.0), max_w, text_col, max_lines=3)
            if sl is not None:
                th = float(safe(sl.getHeight, dp(22)) or dp(22))
                ty = pill_t + max(float(dp(8)), (pill_h - th) * 0.5)
                canvas.save()
                try:
                    canvas.translate(float(text_left), float(ty))
                    sl.draw(canvas)
                finally:
                    canvas.restore()
        else:
            tp = TextPaint(Paint.ANTI_ALIAS_FLAG)
            tp.setColor(jint(hint_col))
            tp.setTextSize(float(dp(17.0)))
            tp.setTypeface(_regular_typeface())
            shown = _ellipsize_text("Сообщение", tp, max_w)
            fm = tp.getFontMetrics()
            canvas.drawText(shown, float(text_left), float(cy_btn - (fm.ascent + fm.descent) * 0.5), tp)

        # Right 46dp circular Mic / Send button
        bcx = float(width - margin - btn_d * 0.5)
        bcy = float(cy_btn)
        brad = float(btn_d * 0.5)
        canvas.drawCircle(bcx, bcy + dp(1.5), brad, sh_p)
        if draft:
            fab_p = Paint(Paint.ANTI_ALIAS_FLAG)
            fab_p.setColor(jint(send_col))
            canvas.drawCircle(bcx, bcy, brad, fab_p)
            _draw_crisp_icon(
                canvas, ctx, icon_res("ic_send", "msg_send"),
                bcx + dp(1), bcy, dp(22), Color.WHITE, live_drawable=icons.get("send"),
            )
        else:
            cpath = Path()
            cpath.addCircle(bcx, bcy, brad, Path.Direction.CW)
            _draw_frosted_backdrop(
                canvas, backdrop_bmp, int(bcx - brad), int(bcy - brad), int(bcx + brad), int(bcy + brad),
                bg_col, blur_on=blur_on, clip_path=cpath, tint_alpha=(0.86 if is_dark_panel else 0.90),
            )
            canvas.drawPath(cpath, stroke_p)
            _draw_crisp_icon(
                canvas, ctx, icon_res("input_mic", "msg_voice_microphone", "msg_voice"),
                bcx, bcy, dp(23), icon_col, live_drawable=icons.get("mic"),
            )
        return footer_h

    # Classic Telegram/exteraGram edge-to-edge frosted ChatActivityEnterView
    _draw_frosted_backdrop(canvas, backdrop_bmp, 0, y_top, width, y_top + footer_h, bg_col, blur_on=blur_on)

    # Subtle upward shadow above panel + top hairline
    up_sh_h = dp(2.5)
    up_sh = Paint()
    up_sh.setShader(LinearGradient(
        0.0, float(y_top - up_sh_h), 0.0, float(y_top),
        jint(0), jint(Color.argb(0x16, 0, 0, 0)), Shader.TileMode.CLAMP,
    ))
    canvas.drawRect(0.0, float(y_top - up_sh_h), float(width), float(y_top), up_sh)
    if not (chrome and chrome.get("disable_dividers", False)):
        div_p = Paint()
        div_p.setColor(jint(alpha(div_col, 0.72)))
        canvas.drawRect(0.0, float(y_top), float(width), float(y_top + max(1, dp(0.5))), div_p)

    # Bottom-anchored icons (exact ChatActivityEnterView Gravity.BOTTOM alignment)
    cy = float(y_top + footer_h - dp(25.5))
    _draw_crisp_icon(
        canvas, ctx, icon_res("input_smile", "msg_panel_smiles", "msg_sticker"),
        dp(24), cy, dp(24), icon_col, live_drawable=icons.get("emoji"),
    )

    if draft:
        _draw_crisp_icon(
            canvas, ctx, icon_res("ic_send", "msg_send"),
            width - dp(24), cy, dp(24), send_col, live_drawable=icons.get("send"),
        )
        text_right = width - dp(54)
    else:
        _draw_crisp_icon(
            canvas, ctx, icon_res("input_attach", "msg_input_attach2", "msg_photo_attach"),
            width - dp(70), cy, dp(24), icon_col, live_drawable=icons.get("attach"),
        )
        _draw_crisp_icon(
            canvas, ctx, icon_res("input_mic", "msg_voice_microphone", "msg_voice"),
            width - dp(24), cy, dp(24), icon_col, live_drawable=icons.get("mic"),
        )
        text_right = width - dp(96)

    text_left = dp(52)
    max_w = max(dp(40), text_right - text_left)
    if draft:
        _, sl = _build_draft_layout(draft, dp(18.0), max_w, text_col, max_lines=3)
        if sl is not None:
            th = float(safe(sl.getHeight, dp(23)) or dp(23))
            ty = float(y_top) + max(float(dp(11)), (float(footer_h) - th) * 0.5)
            canvas.save()
            try:
                canvas.translate(float(text_left), float(ty))
                sl.draw(canvas)
            finally:
                canvas.restore()
    else:
        tp = TextPaint(Paint.ANTI_ALIAS_FLAG)
        tp.setColor(jint(hint_col))
        tp.setTextSize(float(dp(18.0)))
        tp.setTypeface(_regular_typeface())
        shown = _ellipsize_text("Сообщение", tp, max_w)
        fm = tp.getFontMetrics()
        canvas.drawText(shown, float(text_left), float(cy - (fm.ascent + fm.descent) * 0.5), tp)
    return footer_h


def open_dialog_crop_picker(activity, provider, feed_bmp, cfg, participants, chat, on_apply):
    """Interactive touch-draggable viewport cropper for choosing start & end boundaries of a dialog screenshot."""
    if activity is None or feed_bmp is None or safe(feed_bmp.isRecycled, True):
        return
    ink = _theme_col("key_dialogTextBlack", provider, Color.WHITE)
    accent = _theme_col("key_featuredStickers_addButton", provider, Color.rgb(0x33, 0x90, 0xEC))
    hdr_bg = _theme_col("key_actionBarDefault", provider, Color.rgb(0x21, 0x2D, 0x3B))
    ftr_bg = _theme_col("key_chat_messagePanelBackground", provider, Color.rgb(0x1E, 0x28, 0x33))
    surface = alpha(ink, 0.07 if AndroidUtilities.isDarkColor(ink) else 0.09)

    fw = max(1, feed_bmp.getWidth())
    fh = max(1, feed_bmp.getHeight())
    chrome = probe_client_chrome(chat, provider)
    header_h = int(chrome.get("header_h", dp(56)))
    pin_h = dp(48) if cfg.pin_enabled else 0
    footer_h = measure_dialog_footer_height(fw, cfg)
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

        bp = Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG)
        c.drawBitmap(feed_bmp, Rect(0, 0, fw, fh), Rect(rx0, ry0, rx1, ry1), bp)

        y_top = ry0 + state["ct"] * dh
        y_bot = ry0 + state["cb"] * dh

        scrim = Paint()
        scrim.setColor(jint(Color.argb(0x96, 0, 0, 0)))
        if y_top > ry0:
            c.drawRect(float(rx0), float(ry0), float(rx1), float(y_top), scrim)
        if y_bot < ry1:
            c.drawRect(float(rx0), float(y_bot), float(rx1), float(ry1), scrim)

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

        br = Paint(Paint.ANTI_ALIAS_FLAG)
        br.setStyle(Paint.Style.STROKE)
        br.setStrokeWidth(float(dp(2)))
        br.setColor(jint(accent))
        c.drawRect(float(rx0), float(y_top), float(rx1), float(y_bot), br)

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
