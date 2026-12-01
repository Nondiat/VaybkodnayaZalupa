from src.env import (AndroidUtilities, Color, ColorUtils, FORMATS, MASK_IMAGE_MODES, MASK_SPAN_MODES, MaskCfg, Matrix, MotionEvent, Paint, Path, RENDER_SCALES, Rect, RectF, SENDER_SCOPES, SimpleNamespace, Theme, UserObject, _draw_preview_avatar, _draw_preview_bubble, _draw_preview_shell, alpha, blur_region, dp, haptic, jint, mask_key, math, safe, tcolor, time, warn)
from src.proxies import (attempt)

def handle_point(aabb, width, height):
    pad = float(dp(4)); hx = aabb.right + pad if aabb.right + dp(16) <= width else aabb.left - pad
    hy = aabb.bottom + pad if aabb.bottom + dp(16) <= height else aabb.top - pad
    return max(float(dp(10)), min(float(width - dp(10)), hx)), max(float(dp(10)), min(float(height - dp(10)), hy))

def rotated_aabb(rect, angle):
    aabb = RectF(rect)
    if angle: matrix = Matrix(); matrix.setRotate(float(angle), rect.centerX(), rect.centerY()); matrix.mapRect(aabb)
    return aabb

class Watermark:
    def __init__(self, prefs, logo=None):
        self.enabled = prefs.flag("watermark_enabled"); raw = prefs.plugin.get_setting("watermark_text", "@username")
        self.template = "" if raw is None else str(raw).strip(); self.position = prefs.num("watermark_position", 0, 0, 5)
        self.fx = prefs.ratio("watermark_x"); self.fy = prefs.ratio("watermark_y"); self.size = prefs.num("watermark_size", 13, 8, 48)
        self.opacity = prefs.num("watermark_opacity", 72, 5, 100); self.padding = prefs.num("watermark_padding", 12, 0, 64)
        self.angle = prefs.num("watermark_angle", 0, -45, 45)
        self.color = Theme.multAlpha(prefs.color("watermark_color", "#FFFFFFFF"), self.opacity / 100.0)
        self.blur = prefs.flag("watermark_blur_bg", True); self.plate = prefs.num("watermark_bg_opacity", 36, 0, 100)
        self.radius = prefs.num("watermark_bg_radius", 12, 0, 32); self.tile = prefs.flag("watermark_tile"); self.logo = logo
        self.logo_pos = prefs.num("watermark_logo_position", 3, 0, 5); self.logo_fx = prefs.ratio("watermark_logo_x")
        self.logo_fy = prefs.ratio("watermark_logo_y"); self.logo_size = prefs.num("watermark_logo_size", 28, 12, 96)
        self.logo_opacity = prefs.num("watermark_logo_opacity", 80, 5, 100)
    def caption(self, chat=None, count=None):
        text = self.template
        if not text or "{" not in text: return text
        title = ""
        if chat is not None:
            current, user = chat.getCurrentChat(), chat.getCurrentUser()
            if current is not None: title = str(current.title or "")
            elif user is not None: title = str(UserObject.getUserName(user) or "")
        return (text.replace("{date}", time.strftime("%d.%m.%Y"))
                .replace("{chat}", title)
                .replace("{count}", "" if count is None else str(count)))
    def anchor_pos(self, pos, width, height, box_w, box_h, pad):
        right, bottom = width - pad - box_w, height - pad - box_h
        left, top = {
            1: (pad, bottom),
            2: (right, pad),
            3: (pad, pad),
            4: ((width - box_w) // 2, (height - box_h) // 2),
        }.get(pos, (right, bottom))
        return max(0, min(max(0, width - box_w), left)), max(0, min(max(0, height - box_h), top))
    def place(self, width, height, box_w, box_h, pad, pos, fx=None, fy=None, angle=0):
        if angle:
            rad = math.radians(angle); cos_a, sin_a = abs(math.cos(rad)), abs(math.sin(rad)); span_w = box_w * cos_a + box_h * sin_a
            span_h = box_w * sin_a + box_h * cos_a
        else: span_w, span_h = float(box_w), float(box_h)
        if pos == 5:
            nx = 0.5 if fx is None else max(0.0, min(1.0, fx)); ny = 0.5 if fy is None else max(0.0, min(1.0, fy))
            ax = pad + nx * max(0.0, width - pad * 2 - span_w); ay = pad + ny * max(0.0, height - pad * 2 - span_h)
        else: ax, ay = self.anchor_pos(pos, width, height, int(math.ceil(span_w)), int(math.ceil(span_h)), pad)
        left = (width - box_w) // 2 if span_w > width else int(round(ax + (span_w - box_w) / 2.0))
        top = (height - box_h) // 2 if span_h > height else int(round(ay + (span_h - box_h) / 2.0)); return left, top
    def text_paint(self): paint = Paint(Paint.ANTI_ALIAS_FLAG); paint.setDither(True); paint.setFakeBoldText(True); return paint
    def logo_box(self, scale=1.0):
        logo = self.logo
        if logo is None: return 0, 0
        logo_w, logo_h = max(1, logo.getWidth()), max(1, logo.getHeight()); size = max(1, int(round(dp(self.logo_size) * scale)))
        return size, max(1, int(round(size * logo_h / logo_w)))
    def logo_rect(self, width, height, scale=1.0):
        if self.logo is None: return None
        size, dst_h = self.logo_box(scale); pad = int(round(dp(self.padding) * scale))
        left, top = self.place(width, height, size, dst_h, pad, self.logo_pos, self.logo_fx, self.logo_fy)
        return Rect(left, top, left + size, top + dst_h)
    def layout(self, paint, text, width, height, scale=1.0):
        size = max(1, int(round(self.size * scale))); pad = int(round(dp(self.padding) * scale)); paint.setTextSize(float(dp(size)))
        paint.setColor(jint(self.color))
        def measure(value): return int(paint.measureText(value) + 0.999)
        inner_x, inner_y = int(dp(8) * scale), int(dp(5) * scale); limit = max(1, width - pad * 2 - inner_x * 2)
        while size > 8 and measure(text) > limit: size -= 1; paint.setTextSize(float(dp(size)))
        if measure(text) > limit:
            while text and measure(text.rstrip() + "...") > limit: text = text[:-1]
            text = text.rstrip() + "..." if text else "..."
        metrics = paint.getFontMetrics(); text_w = measure(text); text_h = max(1, int(metrics.descent - metrics.ascent + 0.999))
        mid_offset = float((metrics.ascent + metrics.descent) / 2.0); box_w = max(1, text_w + inner_x * 2)
        box_h = max(1, text_h + inner_y * 2)
        left, top = self.place(width, height, box_w, box_h, pad, self.position, self.fx, self.fy, 0 if self.tile else self.angle)
        cy = top + box_h / 2.0; radius = float(min(int(round(dp(self.radius) * scale)), min(box_w, box_h) // 2))
        return SimpleNamespace(
            text=text, left=left, top=top, box_w=box_w, box_h=box_h,
            text_x=float(left + inner_x), text_y=float(cy - mid_offset), radius=radius,
            rect=RectF(float(left), float(top), float(left + box_w), float(top + box_h)))
    def plate_color(self):
        base = Color.WHITE if AndroidUtilities.isDarkColor(self.color) else Color.BLACK
        return Theme.multAlpha(base, self.plate / 100.0)
    def paint_badge(self, canvas, paint, lay):
        canvas.save()
        if self.angle: canvas.rotate(float(self.angle), lay.rect.centerX(), lay.rect.centerY())
        if self.plate > 0:
            plate = Paint(Paint.ANTI_ALIAS_FLAG); plate.setColor(jint(self.plate_color()))
            canvas.drawRoundRect(lay.rect, lay.radius, lay.radius, plate)
        if lay.text: canvas.drawText(lay.text, lay.text_x, lay.text_y, paint)
        canvas.restore()
    def tiles(self, canvas, paint, lay, width, height):
        step_x = max(int(lay.box_w * 1.6), dp(60)); step_y = max(int(lay.box_h * 3.0), dp(52)); span = int((width + height) * 0.75)
        canvas.save(); canvas.rotate(float(self.angle or -30), width / 2.0, height / 2.0)
        for row, y in enumerate(range(-span, height + span, step_y)):
            for x in range(-span + (step_x // 2 if row % 2 else 0), width + span, step_x):
                canvas.drawText(lay.text, float(x), float(y), paint)
        canvas.restore()
    def draw_logo(self, canvas, width, height, scale=1.0):
        rect = self.logo_rect(width, height, scale)
        if rect is None: return None
        logo = self.logo; paint = Paint(Paint.ANTI_ALIAS_FLAG); paint.setFilterBitmap(True)
        paint.setAlpha(int(255 * self.logo_opacity / 100))
        canvas.drawBitmap(logo, Rect(0, 0, logo.getWidth(), logo.getHeight()), rect, paint); return rect
    def stamp(self, canvas, bitmap, text, scale=1.0, boxes=None):
        width, height = bitmap.getWidth(), bitmap.getHeight()
        if text:
            paint = self.text_paint(); shadow = max(32, min(145, int(self.opacity * 1.35)))
            shadow_base = Color.WHITE if AndroidUtilities.isDarkColor(self.color) else Color.BLACK
            paint.setShadowLayer(float(dp(1)), 0.0, float(dp(1)), jint(ColorUtils.setAlphaComponent(shadow_base, shadow)))
            lay = self.layout(paint, text, width, height, scale)
            if self.tile: self.tiles(canvas, paint, lay, width, height)
            else:
                if self.blur: attempt("watermark blur", lambda: blur_region(canvas, bitmap, lay.rect, lay.radius, self.angle))
                self.paint_badge(canvas, paint, lay)
                if boxes is not None:
                    aabb = rotated_aabb(lay.rect, self.angle)
                    boxes["text"] = {"aabb": aabb, "handle": handle_point(aabb, width, height)}
        logo_rect = self.draw_logo(canvas, width, height, scale)
        if logo_rect is not None and boxes is not None:
            aabb = RectF(float(logo_rect.left), float(logo_rect.top), float(logo_rect.right), float(logo_rect.bottom))
            boxes["logo"] = {"aabb": aabb, "handle": handle_point(aabb, width, height)}
    def draw(self, canvas, bitmap, chat=None, count=None, scale=1.0):
        if not self.enabled: return
        try: self.stamp(canvas, bitmap, self.caption(chat, count), scale)
        except Exception as e: warn("watermark", e)
    def preview(self, canvas, provider, boxes=None):
        def body(bc, buf, width, height, color):
            medium = AndroidUtilities.getTypeface("fonts/rmedium.ttf"); paint = Paint(Paint.ANTI_ALIAS_FLAG)
            date_paint = Paint(Paint.ANTI_ALIAS_FLAG); date_paint.setTextSize(float(dp(11))); date_paint.setTypeface(medium)
            date_paint.setColor(color(Theme.key_chat_serviceText)); date_text = "Сегодня"
            date_w = int(date_paint.measureText(date_text) + 0.999) + dp(18)
            date_left, date_top, date_h = (width - date_w) // 2, dp(10), dp(20)
            paint.setColor(color(Theme.key_chat_serviceBackground))
            bc.drawRoundRect(RectF(float(date_left), float(date_top), float(date_left + date_w), float(date_top + date_h)),
                             float(dp(10)), float(dp(10)), paint)
            dm = date_paint.getFontMetrics()
            bc.drawText(date_text, float(date_left + dp(9)), float(date_top + date_h / 2.0 - (dm.ascent + dm.descent) / 2.0), date_paint)
            ink = Paint(Paint.ANTI_ALIAS_FLAG); ink.setTextSize(float(dp(13.5))); name_paint = Paint(Paint.ANTI_ALIAS_FLAG)
            name_paint.setTextSize(float(dp(12))); name_paint.setTypeface(medium)
            accent_text = tcolor(Theme.key_windowBackgroundWhiteBlueText, provider); name_paint.setColor(jint(accent_text))
            time_paint = Paint(Paint.ANTI_ALIAS_FLAG); time_paint.setTextSize(float(dp(10)))
            in_text = "Смотри, как выглядит"; in_left, in_top, in_h = dp(50), dp(38), dp(50)
            in_w = min(width - dp(66), max(dp(174), int(ink.measureText(in_text) + dp(56)))); av_size = dp(32)
            _draw_preview_avatar(bc, dp(10), in_top + in_h - av_size, av_size, accent_text, medium, 14)
            paint.setColor(color(Theme.key_chat_inBubble)); in_bottom = in_top + in_h
            _draw_preview_bubble(bc, in_left, in_top, in_left + in_w, in_bottom, paint, outgoing=False)
            bc.drawText("Алексей", float(in_left + dp(12)), float(in_top + dp(17)), name_paint)
            ink.setColor(color(Theme.key_chat_messageTextIn))
            bc.drawText(in_text, float(in_left + dp(12)), float(in_top + dp(37)), ink)
            time_paint.setColor(jint(alpha(tcolor(Theme.key_chat_inTimeText, provider), 0.85)))
            bc.drawText("12:34", float(in_left + in_w - dp(34)), float(in_bottom - dp(7)), time_paint)
            out_text = "Выглядит отлично!"; out_top, out_h = in_bottom + dp(8), dp(40)
            out_w = min(width - dp(52), max(dp(166), int(ink.measureText(out_text) + dp(66))))
            out_left, out_bottom = width - dp(14) - out_w, out_top + out_h; out_right = out_left + out_w
            paint.setColor(color(Theme.key_chat_outBubble))
            _draw_preview_bubble(bc, out_left, out_top, out_right, out_bottom, paint, outgoing=True)
            ink.setColor(color(Theme.key_chat_messageTextOut))
            bc.drawText(out_text, float(out_left + dp(12)), float(out_top + dp(25)), ink)
            time_paint.setColor(jint(alpha(tcolor(Theme.key_chat_outTimeText, provider), 0.85)))
            bc.drawText("12:35", float(out_right - dp(48)), float(out_bottom - dp(7)), time_paint)
            check = Paint(Paint.ANTI_ALIAS_FLAG); check.setStyle(Paint.Style.STROKE); check.setStrokeWidth(float(max(1, dp(1.3))))
            check.setStrokeCap(Paint.Cap.ROUND); check.setStrokeJoin(Paint.Join.ROUND)
            check.setColor(color(Theme.key_chat_outSentCheckRead)); cx, cy = float(out_right - dp(19)), float(out_bottom - dp(9))
            ticks = Path()
            for ox in (0.0, 3.5):
                ticks.moveTo(cx + dp(ox), cy - dp(2)); ticks.lineTo(cx + dp(ox + 2.5), cy + dp(0.5))
                ticks.lineTo(cx + dp(ox + 7.0), cy - dp(4.5))
            bc.drawPath(ticks, check); self.stamp(bc, buf, self.caption(count=3), boxes=boxes)
        _draw_preview_shell(canvas, provider, body)

class Stage:
    def __init__(self, plugin):
        self.plugin = plugin; self.selected = None; self.mode = None; self.boxes = {}
        self.size = (0, 0); self.start = None; self.snap_x = self.snap_y = False; self.badge = ""
    def keys(self, kind):
        if kind == "logo":
            return ("watermark_logo_position", "watermark_logo_x", "watermark_logo_y", "watermark_logo_size", 3, 28, 12, 96, "Логотип")
        return ("watermark_position", "watermark_x", "watermark_y", "watermark_size", 0, 13, 8, 48, "Текст")
    def hit_handle(self, x, y):
        if self.selected not in self.boxes: return False
        hx, hy = self.boxes[self.selected]["handle"]; return math.hypot(x - hx, y - hy) <= dp(22)
    def hit_item(self, x, y):
        pad = dp(12)
        for kind in ("logo", "text"):
            info = self.boxes.get(kind)
            if info is None: continue
            rect = info["aabb"]
            if rect.left - pad <= x <= rect.right + pad and rect.top - pad <= y <= rect.bottom + pad: return kind
        return None
    def disallow(self, view, flag):
        parent = safe(view.getParent)
        if parent is not None: safe(lambda: parent.requestDisallowInterceptTouchEvent(flag))
    def draw(self, canvas, provider):
        w, h = canvas.getWidth(), canvas.getHeight(); self.size = (w, h); self.boxes = {}
        Watermark(self.plugin.prefs, self.plugin.logo_image()).preview(canvas, provider, boxes=self.boxes)
        if self.selected not in self.boxes: self.selected = None
        accent = tcolor(Theme.key_featuredStickers_addButton, provider)
        if self.mode == "drag" and (self.snap_x or self.snap_y):
            guide = Paint(Paint.ANTI_ALIAS_FLAG); guide.setColor(jint(alpha(accent, 0.75))); guide.setStrokeWidth(float(max(1, dp(1))))
            if self.snap_x: canvas.drawLine(w / 2.0, 0.0, w / 2.0, float(h), guide)
            if self.snap_y: canvas.drawLine(0.0, h / 2.0, float(w), h / 2.0, guide)
        if self.selected in self.boxes:
            info = self.boxes[self.selected]; rect = RectF(info["aabb"]); pad = float(dp(4)); rect.inset(-pad, -pad)
            frame = Paint(Paint.ANTI_ALIAS_FLAG); frame.setStyle(Paint.Style.STROKE); frame.setStrokeWidth(float(max(1, dp(1.5))))
            frame.setColor(jint(accent)); canvas.drawRoundRect(rect, float(dp(8)), float(dp(8)), frame); hx, hy = info["handle"]
            hr = float(dp(8)); dot_bg = Paint(Paint.ANTI_ALIAS_FLAG); dot_bg.setColor(jint(Color.WHITE))
            canvas.drawCircle(hx, hy, hr, dot_bg); dot_ring = Paint(Paint.ANTI_ALIAS_FLAG); dot_ring.setStyle(Paint.Style.STROKE)
            dot_ring.setStrokeWidth(float(dp(2))); dot_ring.setColor(jint(accent)); canvas.drawCircle(hx, hy, hr, dot_ring)
            dot_in = Paint(Paint.ANTI_ALIAS_FLAG); dot_in.setColor(jint(accent)); canvas.drawCircle(hx, hy, float(dp(2.5)), dot_in)
        if self.mode in ("resize", "pinch") and self.badge:
            pill = Paint(Paint.ANTI_ALIAS_FLAG); pill.setColor(jint(Color.argb(0xC0, 0, 0, 0))); txt = Paint(Paint.ANTI_ALIAS_FLAG)
            txt.setTextSize(float(dp(11))); txt.setTypeface(AndroidUtilities.getTypeface("fonts/rmedium.ttf"))
            txt.setColor(jint(Color.WHITE)); tw = int(txt.measureText(self.badge) + 0.999); pw, ph = tw + dp(18), dp(22)
            pl, pt = (w - pw) // 2, dp(8)
            canvas.drawRoundRect(RectF(float(pl), float(pt), float(pl + pw), float(pt + ph)), float(dp(11)), float(dp(11)), pill)
            fm = txt.getFontMetrics()
            canvas.drawText(self.badge, float(pl + dp(9)), float(pt + ph / 2.0 - (fm.ascent + fm.descent) / 2.0), txt)
    def touch(self, view, event):
        action = event.getActionMasked(); x, y = float(event.getX()), float(event.getY())
        if action == MotionEvent.ACTION_DOWN:
            self.snap_x = self.snap_y = False; self.badge = ""
            if self.hit_handle(x, y):
                info = self.boxes[self.selected]; cx, cy = info["aabb"].centerX(), info["aabb"].centerY()
                _, _, _, size_k, _, def_s, low, high, name = self.keys(self.selected)
                start_size = self.plugin.prefs.num(size_k, def_s, low, high); start_d = max(float(dp(12)), math.hypot(x - cx, y - cy))
                self.mode = "resize"; self.start = (cx, cy, start_d, start_size); self.badge = f"{name}: {start_size} dp"
                self.disallow(view, True); haptic(view); view.invalidate(); return True
            hit = self.hit_item(x, y)
            if hit is not None:
                self.selected = hit; info = self.boxes[hit]; self.mode = "drag"
                self.start = (x - info["aabb"].centerX(), y - info["aabb"].centerY()); self.disallow(view, True); haptic(view)
                view.invalidate(); return True
            if self.selected is not None: self.selected = None; view.invalidate()
            self.mode = None; return False
        if action == MotionEvent.ACTION_POINTER_DOWN and event.getPointerCount() >= 2:
            target = self.selected if self.selected in self.boxes else (
                "text" if "text" in self.boxes else ("logo" if "logo" in self.boxes else None))
            if target is not None:
                self.selected = target; _, _, _, size_k, _, def_s, low, high, name = self.keys(target)
                start_size = self.plugin.prefs.num(size_k, def_s, low, high)
                dist = max(float(dp(16)), math.hypot(event.getX(1) - event.getX(0), event.getY(1) - event.getY(0)))
                self.mode = "pinch"; self.start = (dist, start_size); self.badge = f"{name}: {start_size} dp"
                self.disallow(view, True); view.invalidate(); return True
        if action == MotionEvent.ACTION_MOVE and self.mode is not None and self.selected in self.boxes:
            if self.mode == "pinch" and event.getPointerCount() >= 2:
                dist = max(float(dp(8)), math.hypot(event.getX(1) - event.getX(0), event.getY(1) - event.getY(0)))
                start_d, start_size = self.start; _, _, _, size_k, _, _, low, high, name = self.keys(self.selected)
                val = max(low, min(high, int(round(start_size * (dist / start_d))))); self.plugin.prefs.live[size_k] = val
                self.badge = f"{name}: {val} dp"; self.plugin.sync_slider(size_k, val); view.invalidate(); return True
            if self.mode == "resize":
                cx, cy, start_d, start_size = self.start; cur_d = max(float(dp(6)), math.hypot(x - cx, y - cy))
                _, _, _, size_k, _, _, low, high, name = self.keys(self.selected)
                val = max(low, min(high, int(round(start_size * (cur_d / start_d))))); self.plugin.prefs.live[size_k] = val
                self.badge = f"{name}: {val} dp"; self.plugin.sync_slider(size_k, val); view.invalidate(); return True
            if self.mode == "drag":
                ox, oy = self.start; cx, cy = x - ox, y - oy; w, h = self.size; info = self.boxes[self.selected]
                span_w, span_h = info["aabb"].width(), info["aabb"].height()
                pad = float(dp(self.plugin.prefs.num("watermark_padding", 12, 0, 64)))
                avail_w, avail_h = max(1.0, w - pad * 2 - span_w), max(1.0, h - pad * 2 - span_h)
                nx = max(0.0, min(1.0, (cx - span_w / 2.0 - pad) / avail_w))
                ny = max(0.0, min(1.0, (cy - span_h / 2.0 - pad) / avail_h)); sx = abs(nx - 0.5) * avail_w < dp(6)
                sy = abs(ny - 0.5) * avail_h < dp(6)
                if (sx and not self.snap_x) or (sy and not self.snap_y): haptic(view)
                self.snap_x, self.snap_y = sx, sy
                if sx: nx = 0.5
                if sy: ny = 0.5
                pos_k, x_k, y_k, _, _, _, _, _, _ = self.keys(self.selected); self.plugin.prefs.live[pos_k] = 5
                self.plugin.prefs.live[x_k] = nx; self.plugin.prefs.live[y_k] = ny; view.invalidate(); return True
        if action == MotionEvent.ACTION_POINTER_UP and self.mode == "pinch" and event.getPointerCount() <= 2: self.finish(view); return True
        if action in (MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL) and self.mode is not None: self.finish(view); return True
        return False
    def finish(self, view):
        mode, kind = self.mode, self.selected; self.mode = None; self.snap_x = self.snap_y = False; self.badge = ""
        self.disallow(view, False)
        if kind is not None:
            pos_k, x_k, y_k, size_k, def_p, _, _, _, _ = self.keys(kind); prefs = self.plugin.prefs
            if mode == "drag":
                nx = prefs.live.pop(x_k, None); ny = prefs.live.pop(y_k, None); prefs.live.pop(pos_k, None)
                if nx is not None and ny is not None:
                    self.plugin.set_setting(x_k, f"{nx:.4f}"); self.plugin.set_setting(y_k, f"{ny:.4f}")
                    prev = safe(lambda: int(self.plugin.get_setting(pos_k, def_p)), def_p)
                    self.plugin.set_setting(pos_k, 5, reload_settings=(prev != 5))
            elif mode in ("resize", "pinch"):
                val = prefs.live.pop(size_k, None)
                if val is not None: self.plugin.set_setting(size_k, str(val))
        view.invalidate()

class Prefs:
    def __init__(self, plugin): self.plugin = plugin; self.live = {}
    def flag(self, key, default=False): return bool(self.plugin.get_setting(key, default))
    def choice(self, key):
        value = self.live.get(key)
        if value is None: value = safe(lambda: int(self.plugin.get_setting(key, 0)), 0)
        return value
    def ratio(self, key):
        value = self.live.get(key)
        if value is None:
            raw = str(self.plugin.get_setting(key, "") or "").strip()
            if not raw: return None
            value = safe(lambda: float(raw))
        return None if value is None else max(0.0, min(1.0, float(value)))
    def num(self, key, default, low, high):
        value = self.live.get(key)
        if value is None: value = safe(lambda: int(float(str(self.plugin.get_setting(key, str(default))).strip())), default)
        return max(low, min(high, value))
    def text(self, key, default): return str(self.plugin.get_setting(key, default) or "").strip() or default
    def hex(self, key, default):
        value = self.text(key, default)
        if not value.startswith("#"):
            value = "#" + value
        if len(value) == 7:
            value = "#FF" + value[1:]
        return value.upper() if safe(lambda: Color.parseColor(value) is not None, False) else default
    def color(self, key, default): return Color.parseColor(self.hex(key, default))
    def format(self): return FORMATS[1] if self.choice("output_format") == 1 else FORMATS[0]
    def mask_cfg(self):
        path = self.plugin.mask_image_path()
        return MaskCfg(
            self.num("anon_blur_radius", 50, 10, 100),
            self.num("anon_blur_dim", 0, 0, 80),
            self.num("anon_pixel_size", 6, 2, 24),
            self.num("anon_spoiler_density", 100, 20, 200),
            self.num("anon_spoiler_size", 100, 50, 250),
            self.num("mask_image_mode", 0, 0, len(MASK_IMAGE_MODES) - 1),
            path,
            self.plugin.mask_image_stamp(path),
            self.num("anon_image_thickness", 70, 25, 140),
            self.num("anon_image_width", 0, -4, 16),
            self.num("mask_image_span", 0, 0, len(MASK_SPAN_MODES) - 1),
        )
    def mask_state(self): return mask_key(self.choice("anonymize_style"), self.mask_cfg())
    def options(self, logo, sticker=False, dialog_cfg=None):
        flag = self.flag; nick = flag("anonymize_nickname")
        return SimpleNamespace(
            sticker=sticker,
            transparent=sticker and flag("transparent_sticker", True),
            anon_nick=nick,
            anon_avatar=flag("anonymize_avatar"),
            anon_usernames=flag("anonymize_usernames"),
            show_pm_sender=flag("show_pm_sender"),
            fake_sender=self.plugin.global_sender(),
            fake_sender_scope=self.num("fake_sender_scope", 0, 0, len(SENDER_SCOPES) - 1),
            style=self.choice("anonymize_style"),
            mask=self.mask_cfg(),
            fake_name=self.text("anonymize_fake_text", "Аноним") if nick and flag("anonymize_fake_name") else "",
            hide_time=flag("hide_time"),
            hide_status=flag("hide_status"),
            hide_reactions=flag("hide_reactions"),
            hide_media=flag("hide_media"),
            bg_type=self.choice("bg_type"),
            bg_color=self.color("bg_color", "#FF000000"),
            padding=self.num("image_padding", 16, 0, 48),
            scale=RENDER_SCALES[self.num("render_scale", 0, 0, len(RENDER_SCALES) - 1)],
            fmt=self.format(),
            quality=self.num("jpeg_quality", 92, 40, 100),
            corner=self.num("corner_radius", 0, 0, 48),
            watermark=Watermark(self, logo),
            dialog_cfg=dialog_cfg,
        )

