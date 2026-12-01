from src.env import (safe_pil, AnimSlot, Bitmap, BitmapShader, Build, ByteBuffer, Canvas, Color, DEFAULT_MASK, File, LineGeom, LinearGradient, Matrix, MsgGeom, Paint, Path, PorterDuff, PorterDuffColorFilter, PorterDuffXfermode, RLottieDrawable, Rect, RectF, SPOILER_ALPHAS, SPOILER_COLOR, Shader, SharedConfig, Spanned, URLSpanNoUnderlineBold, USERNAME_RE, Utilities, _to_int, alpha, box, dp, icon_res, jarray, jbyte, jfloat, jint, jlong, math, new_bitmap, os, random, safe, shift, suppress, threading, warn)
from src.redactions import (cell_text_blocks, field, fnum, receiver_bounds, round_radius, span_boxes, utf16)

def style_icon(idx):
    table = (
        ("msg_photo_blur", "msg_blur_radial"),
        ("msg_qrcode", "msg_blur_linear", "msg_photo_blur"),
        ("msg_spoiler", "msg_photo_blur"),
        ("msg_header_draw", "msg_edit"),
        ("msg_stories_myhide", "msg_blur_off", "msg_spoiler_off"),
        ("msg_photos", "msg_gallery", "msg_media"),
    )
    return icon_res(*table[idx if 0 <= idx < len(table) else 0])

def draw_icon(canvas, ctx, res_id, cx, cy, size, color):
    if not res_id or ctx is None: return
    dr = safe(lambda: ctx.getDrawable(res_id))
    if dr is None: return
    dr = dr.mutate(); dr.setColorFilter(PorterDuffColorFilter(color, PorterDuff.Mode.SRC_IN)); half = int(round(size / 2.0))
    ix, iy = int(round(cx)), int(round(cy)); dr.setBounds(ix - half, iy - half, ix + half, iy + half); dr.draw(canvas)

def bubble_rad(): return dp(max(2, int(safe(lambda: SharedConfig.bubbleRadius, 14) or 14)))

def round_path(bounds, radius):
    path = Path(); rect = RectF(float(bounds[0]), float(bounds[1]), float(bounds[2]), float(bounds[3]))
    r = float(max(0.0, min(float(radius), rect.width() / 2.0, rect.height() / 2.0))); path.addRoundRect(rect, r, r, Path.Direction.CW)
    return path

def shift_path(path, dx, dy):
    if path is None: return None
    copy = Path(path)
    if dx or dy: copy.offset(float(dx), float(dy))
    return copy

def scale_path(path, scale):
    if path is None: return None
    copy = Path(path)
    if scale != 1.0: matrix = Matrix(); matrix.setScale(float(scale), float(scale)); copy.transform(matrix)
    return copy

def receiver_path(receiver, inset):
    if receiver is None: return None, None
    bounds = shift(receiver_bounds(receiver), inset)
    if not bounds: return None, None
    rect = RectF(float(bounds[0]), float(bounds[1]), float(bounds[2]), float(bounds[3])); lim = min(rect.width(), rect.height()) / 2.0
    raw = safe(receiver.getRoundRadius); path = Path()
    if raw is not None and len(raw) >= 4:
        vals = [float(max(0.0, min(lim, float(raw[i] or 0)))) for i in range(4)]
        if any(v > 0 for v in vals):
            radii = jarray(jfloat)([vals[0], vals[0], vals[1], vals[1], vals[2], vals[2], vals[3], vals[3]])
            path.addRoundRect(rect, radii, Path.Direction.CW); return path, bounds
    rad = round_radius(receiver, bounds) or bubble_rad(); return round_path(bounds, rad), bounds

def bubble_shape(cell, msg, inset, bbox, pos=None, top_near=False, bottom_near=False):
    if safe(msg.isRoundVideo, False):
        pb = shift(receiver_bounds(field(cell, "photoImage")), inset)
        if pb:
            path = Path()
            path.addCircle((pb[0] + pb[2]) / 2.0, (pb[1] + pb[3]) / 2.0, max(1.0, min(pb[2] - pb[0], pb[3] - pb[1]) / 2.0), Path.Direction.CW)
            return path, pb
    raw_bg = safe(lambda: field(cell, "drawBackground"))
    has_bg = (True if raw_bg is None else bool(raw_bg)) and not safe(msg.shouldDrawWithoutBackground, False)
    if pos is None and has_bg:
        drawable = safe(lambda: cell.getCurrentBackgroundDrawable(True))
        if drawable is not None:
            bl = safe(cell.getBackgroundDrawableLeft, 0) or 0; bt = safe(cell.getBackgroundDrawableTop, 0) or 0
            br = safe(cell.getBackgroundDrawableRight, 0) or 0; bb = safe(cell.getBackgroundDrawableBottom, 0) or 0
            if br > bl and bb > bt:
                def build_native():
                    pt = field(cell, "drawPinnedTop"); pb = field(cell, "drawPinnedBottom")
                    p_top = bool(top_near if pt is None else pt); p_bot = bool(bottom_near if pb is None else pb)
                    drawable.setTop(jint(0), jint(max(br, 1)), jint(max(bb + dp(64), 10000)), p_top, p_bot)
                    drawable.setBounds(jint(bl), jint(bt), jint(br), jint(bb))
                    drawable.setBotButtonsBottom(bool(safe(msg.hasInlineBotButtons, False))); raw = drawable.makePath()
                    if raw is None: return None
                    p = Path(raw); p.offset(0.0, float(inset + cell.getPaddingTop())); rf = RectF(); p.computeBounds(rf, True)
                    if rf.width() <= 2 or rf.height() <= 2: return None
                    tight = box(int(math.floor(rf.left)), int(math.floor(rf.top)), int(math.ceil(rf.right)), int(math.ceil(rf.bottom)))
                    return p, tight or bbox
                built = safe(build_native)
                if built is not None: return built
    if pos is not None or not has_bg:
        if not safe(msg.isSticker, False):
            path, pb = receiver_path(field(cell, "photoImage"), inset)
            if path is not None: return path, pb
    if bbox: return round_path(bbox, bubble_rad()), bbox
    return None, bbox

def shift_geoms(geoms, dx, dy):
    if not geoms or (dx == 0 and dy == 0): return geoms
    result = []
    for g in geoms:
        b = (g.bubble[0] + dx, g.bubble[1] + dy, g.bubble[2] + dx, g.bubble[3] + dy) if g.bubble else None
        shape = shift_path(g.shape, dx, dy)
        lines = [LineGeom(l.source, l.start, l.end, l.top + dy, l.bottom + dy, [x + dx for x in l.xs], l.text) for l in g.lines]
        rimg = (g.reply_img[0] + dx, g.reply_img[1] + dy, g.reply_img[2] + dx, g.reply_img[3] + dy) if g.reply_img else None
        result.append(MsgGeom(g.key, b, shape, g.outgoing, g.action, g.ink, g.bg, lines, rimg, g.reply_meta))
    return result

def pad_box(bounds, px=0, py=0):
    if not bounds: return None
    l, t, r, b = bounds; return box(max(0, l - int(px)), max(0, t - int(py)), r + int(px), b + int(py)) or bounds

def _shift_overlay(ov, dx, dy):
    if ov is None: return None
    ox, oy, ow, oh, obmp = ov
    return (ox + dx, oy + dy, ow, oh, obmp)

def _scale_overlay(ov, sx, sy):
    if ov is None: return None
    ox, oy, ow, oh, obmp = ov
    return (ox * sx, oy * sy, ow * sx, oh * sy, obmp)

def _shift_clip_rect(cr, dx, dy):
    if cr is None: return None
    return (cr[0] + dx, cr[1] + dy, cr[2] + dx, cr[3] + dy)

def _scale_clip_rect(cr, sx, sy):
    if cr is None: return None
    return (cr[0] * sx, cr[1] * sy, cr[2] * sx, cr[3] * sy)

def shift_anim_slots(slots, dx, dy):
    if not slots or (dx == 0 and dy == 0): return slots
    out = []
    for s in slots:
        b = (s.bounds[0] + dx, s.bounds[1] + dy, s.bounds[2] + dx, s.bounds[3] + dy) if s.bounds else None
        eb = (s.erase_bounds[0] + dx, s.erase_bounds[1] + dy, s.erase_bounds[2] + dx, s.erase_bounds[3] + dy) if s.erase_bounds else None
        out.append(AnimSlot(
            b, eb, s.media_path, s.src_rect, s.circle, s.radius, s.bg, shift_path(s.shape, dx, dy),
            getattr(s, "is_media", False), getattr(s, "slot_key", None),
            getattr(s, "fit_mode", "fill"), _shift_overlay(getattr(s, "overlay_bmp", None), dx, dy),
            _shift_clip_rect(getattr(s, "clip_rect", None), dx, dy),
        ))
    return out

def scale_anim_slots(slots, sx, sy=None):
    if sy is None: sy = sx
    if not slots or (sx == 1.0 and sy == 1.0): return slots
    out = []
    for s in slots:
        b = box(int(round(s.bounds[0] * sx)), int(round(s.bounds[1] * sy)),
                int(round(s.bounds[2] * sx)), int(round(s.bounds[3] * sy))) if s.bounds else None
        eb = box(int(round(s.erase_bounds[0] * sx)), int(round(s.erase_bounds[1] * sy)),
                 int(round(s.erase_bounds[2] * sx)), int(round(s.erase_bounds[3] * sy))) if s.erase_bounds else None
        rad = s.radius * min(sx, sy) if s.radius else s.radius; sh = s.shape
        if sh is not None: sh = Path(sh); mat = Matrix(); mat.setScale(float(sx), float(sy)); sh.transform(mat)
        out.append(AnimSlot(
            b or s.bounds, eb, s.media_path, s.src_rect, s.circle, rad, s.bg, sh,
            getattr(s, "is_media", False), getattr(s, "slot_key", None),
            getattr(s, "fit_mode", "fill"), _scale_overlay(getattr(s, "overlay_bmp", None), sx, sy),
            _scale_clip_rect(getattr(s, "clip_rect", None), sx, sy),
        ))
    return out

def bubble_box(cell, inset, left, right, height):
    pad_top = cell.getPaddingTop()
    bg = safe(lambda: box(cell.getBackgroundDrawableLeft(), inset + pad_top + cell.getBackgroundDrawableTop(),
                          cell.getBackgroundDrawableRight(), inset + pad_top + cell.getBackgroundDrawableBottom()))
    if bg: return bg
    return box(left, inset, right, height + inset)

def tight_image_box(bounds, thickness=70, pad_x=0):
    if not bounds: return None
    l, t, r, b = bounds; h, w = b - t, r - l
    if h <= 4 or w <= 2: return bounds
    scale = max(20, min(150, int(thickness))) / 100.0; cut = (1.0 - scale) * h; top_cut = int(round(cut * 0.53))
    bot_cut = int(round(cut * 0.47)); nt, nb = t + top_cut, b - bot_cut
    if nb - nt < max(4, dp(5)): mid = (t + b) // 2; half = max(2, min(h // 2, dp(3))); nt, nb = mid - half, mid + half
    px = int(pad_x or 0)
    if px >= 0: nl, nr = max(0, l - dp(px)), r + dp(px)
    else: shrink = min(dp(-px), max(0, (w - max(4, dp(4))) // 2)); nl, nr = l + shrink, r - shrink
    return box(nl, nt, nr, nb) or bounds

def username_bounds(cell, msg, pad=None):
    result = []; text = utf16(getattr(msg, "messageText", None)); matches = [(m.start(), m.end()) for m in USERNAME_RE.finditer(text)]
    if not matches: return result
    for source, layout, offset, ox, oy in cell_text_blocks(cell, msg, 0):
        if source != "text": continue
        shifted = [(s - offset, e - offset) for s, e in matches]; result.extend(span_boxes(layout, shifted, ox, oy, pad=pad))
    return result

def action_name_bounds(cell, pad=None):
    layout = field(cell, "textLayout")
    if layout is None: return []
    text = layout.getText()
    if not isinstance(text, Spanned): return []
    spans = text.getSpans(0, text.length(), URLSpanNoUnderlineBold.getClass())
    if not spans: return []
    ranges = []
    for span in spans:
        url = str(safe(span.getURL, "") or "")
        if url and url.lstrip("-").isdigit(): ranges.append((text.getSpanStart(span), text.getSpanEnd(span)))
    if not ranges: return []
    return span_boxes(layout, ranges, fnum(cell, "textXLeft"), fnum(cell, "textY"), pad=pad)

def _rgb_dist(c1, c2):
    return (abs(((c1 >> 16) & 0xFF) - ((c2 >> 16) & 0xFF)) + abs(((c1 >> 8) & 0xFF) - ((c2 >> 8) & 0xFF)) + abs((c1 & 0xFF) - (c2 & 0xFF)))

def _median_color(colors):
    if not colors: return None
    if len(colors) == 1: return Color.rgb((colors[0] >> 16) & 0xFF, (colors[0] >> 8) & 0xFF, colors[0] & 0xFF)
    mid = len(colors) // 2; r = sorted((c >> 16) & 0xFF for c in colors)[mid]; g = sorted((c >> 8) & 0xFF for c in colors)[mid]
    b = sorted(c & 0xFF for c in colors)[mid]; return Color.rgb(r, g, b)

def sample_clean_bg(bmp, bounds, ink=None, fallback=None):
    if bmp is None or safe(bmp.isRecycled, True): return fallback
    width, height = int(safe(bmp.getWidth, 0) or 0), int(safe(bmp.getHeight, 0) or 0)
    if width <= 0 or height <= 0: return fallback
    left, top, right, bottom = bounds; cx, cy = (left + right) // 2, (top + bottom) // 2
    q1, q3 = left + (right - left) // 4, right - (right - left) // 4; pad = max(2, dp(2)); top_raw, bot_raw, side_raw = [], [], []
    for bucket, pts in (
        (top_raw, ((left - 2, top - 2), (q1, top - 2), (cx, top - 2), (q3, top - 2),
                   (right + 2, top - 2), (cx, top - pad))),
        (bot_raw, ((left - 2, bottom + 2), (q1, bottom + 2), (cx, bottom + 2), (q3, bottom + 2),
                   (right + 2, bottom + 2), (cx, bottom + pad))),
        (side_raw, ((left - 2, cy), (right + 2, cy), (left - pad, cy), (right + pad, cy))),
    ):
        for x, y in pts:
            px = bmp.getPixel(max(0, min(width - 1, int(x))), max(0, min(height - 1, int(y)))) & 0xFFFFFFFF
            if (px >> 24) >= 0x20: bucket.append(px)
    all_raw = top_raw + bot_raw + side_raw
    if not all_raw: return fallback
    def pick_clean(items):
        if not items: return []
        if ink is None: return items
        ink_rgb = int(ink) & 0xFFFFFFFF; far = [c for c in items if _rgb_dist(c, ink_rgb) >= 90]
        if far: return far
        ranked = sorted(items, key=lambda c: _rgb_dist(c, ink_rgb), reverse=True); return ranked[:max(1, (len(ranked) + 1) // 2)]
    clean_all = pick_clean(all_raw); clean_top = pick_clean(top_raw); clean_bot = pick_clean(bot_raw)
    if clean_top and clean_bot:
        tc, bc = _median_color(clean_top), _median_color(clean_bot)
        if tc is not None and bc is not None and _rgb_dist(tc, bc) >= 6: return ("grad", tc, bc)
    return _median_color(clean_all)

def mask_color(bmp, left, top, right, bottom):
    res = sample_clean_bg(bmp, (left, top, right, bottom))
    if isinstance(res, tuple): return res[1]
    return res if res is not None else Color.rgb(0x2B, 0x2B, 0x2B)

def erase_mask_area(canvas, bmp, bounds, ink=None, bg=None, shape=None, radius=None, circle=False, allow_sample=True):
    if not bounds: return
    left, top, right, bottom = bounds; canvas.save()
    try:
        if shape is not None: canvas.clipPath(shape)
        else:
            r = dp(2) if (radius is None and not circle) else radius; p = Path()
            if r:
                p.addRoundRect(RectF(float(left), float(top), float(right), float(bottom)), float(r), float(r), Path.Direction.CW)
                canvas.clipPath(p)
            elif circle:
                p.addCircle((left + right) / 2.0, (top + bottom) / 2.0, max(1.0, min(right - left, bottom - top) / 2.0), Path.Direction.CW)
                canvas.clipPath(p)
        resolved = bg if (bg is not None and not allow_sample) else sample_clean_bg(bmp, bounds, ink=ink, fallback=bg)
        paint = Paint(Paint.ANTI_ALIAS_FLAG)
        if resolved is None:
            paint.setXfermode(PorterDuffXfermode(PorterDuff.Mode.CLEAR))
            canvas.drawRect(float(left), float(top), float(right), float(bottom), paint)
        elif isinstance(resolved, tuple) and resolved[0] == "grad":
            paint.setShader(LinearGradient(0.0, float(top), 0.0, float(bottom), jint(resolved[1]), jint(resolved[2]), Shader.TileMode.CLAMP))
            canvas.drawRect(float(left), float(top), float(right), float(bottom), paint)
        else: paint.setColor(jint(resolved)); canvas.drawRect(float(left), float(top), float(right), float(bottom), paint)
    except Exception as e: warn("erase mask", e)
    finally: canvas.restore()

class SpoilerCache:
    def __init__(self):
        self.lock = threading.Lock(); self.tile = 0; self.key = None; self.bmp = None
        self.canvas = None; self.shader = None; self.paints = None; self.arrays = None
        self.offsets = None; self.max_count = 0
    def ensure(self, tile):
        if self.tile == tile and self.bmp is not None and not self.bmp.isRecycled() and self.arrays is not None: return
        old = self.bmp; self.tile = tile; self.key = None; self.bmp = new_bitmap(tile, tile)
        self.canvas = Canvas(self.bmp); self.shader = None; paints = []
        for idx in range(3):
            paint = Paint(Paint.ANTI_ALIAS_FLAG); paint.setStyle(Paint.Style.STROKE); paint.setStrokeCap(Paint.Cap.ROUND)
            paint.setColor(jint(alpha(Color.WHITE, SPOILER_ALPHAS[idx]))); paints.append(paint)
        self.paints = tuple(paints); max_count = int(round(80 * 80 * 0.22 * 2.0)); self.max_count = max_count
        rng = random.Random(0x5B011E7); buckets = ([], [], []); offsets = ([0], [0], [0]); pad = max(2.0, float(dp(4.0)))
        for i in range(max_count):
            x = rng.random() * tile; y = rng.random() * tile; b = i % 3; pts = buckets[b]
            pts.append(x); pts.append(y)
            if x < pad: pts.append(x + tile); pts.append(y)
            elif x > tile - pad: pts.append(x - tile); pts.append(y)
            if y < pad: pts.append(x); pts.append(y + tile)
            elif y > tile - pad: pts.append(x); pts.append(y - tile)
            offsets[b].append(len(pts))
        self.arrays = tuple(jarray(jfloat)(pts) for pts in buckets); self.offsets = offsets
        if old is not None: safe(old.recycle)
    def get(self, density, size_pct):
        tile = max(64, int(dp(80))); key = (tile, int(density), int(size_pct))
        if self.key == key and self.shader is not None and self.bmp is not None: return self.shader
        self.ensure(tile); self.bmp.eraseColor(jint(0)); scale = max(0.5, min(2.5, size_pct / 100.0))
        count = max(48, min(self.max_count, int(round(80 * 80 * 0.22 * (density / 100.0)))))
        for idx in range(3):
            per = (count + 2 - idx) // 3; offs = self.offsets[idx]; n = offs[min(per, len(offs) - 1)]
            if n < 2: continue
            paint = self.paints[idx]; paint.setStrokeWidth(max(1.0, float(dp((1.4 if idx == 0 else 1.2) * scale))))
            self.canvas.drawPoints(self.arrays[idx], jint(0), jint(n), paint)
        self.shader = BitmapShader(self.bmp, Shader.TileMode.REPEAT, Shader.TileMode.REPEAT); self.key = key; return self.shader
    def clear(self):
        with self.lock:
            old = self.bmp; self.tile = 0
            self.key = self.bmp = self.canvas = self.shader = self.paints = self.arrays = self.offsets = None; self.max_count = 0
        if old is not None: safe(old.recycle)
SPOILER_CACHE = SpoilerCache()

def compute_fit_rects(iw, ih, dst_l, dst_t, dst_r, dst_b, fit_mode="fill", src_rect=None):
    """Compute (src_rect, dst_rect) tuples preserving aspect ratio for 'cover' (center-crop) and 'contain' (center-fit)."""
    if src_rect is None: sl, st, sr, sb = 0.0, 0.0, float(iw), float(ih)
    else: sl, st, sr, sb = float(src_rect[0]), float(src_rect[1]), float(src_rect[2]), float(src_rect[3])
    dl, dt, dr, db = float(dst_l), float(dst_t), float(dst_r), float(dst_b)
    sw, sh = sr - sl, sb - st; dw, dh = dr - dl, db - dt
    if sw <= 0.0 or sh <= 0.0 or dw <= 0.0 or dh <= 0.0 or fit_mode == "fill":
        return (sl, st, sr, sb), (dl, dt, dr, db)
    src_ar = sw / sh; dst_ar = dw / dh
    if fit_mode == "cover":
        if src_ar > dst_ar:
            keep_w = sh * dst_ar; dx = (sw - keep_w) * 0.5
            return (sl + dx, st, sr - dx, sb), (dl, dt, dr, db)
        if src_ar < dst_ar:
            keep_h = sw / dst_ar; dy = (sh - keep_h) * 0.5
            return (sl, st + dy, sr, sb - dy), (dl, dt, dr, db)
        return (sl, st, sr, sb), (dl, dt, dr, db)
    if fit_mode == "contain":
        if src_ar > dst_ar:
            fit_h = dw / src_ar; dy = (dh - fit_h) * 0.5
            return (sl, st, sr, sb), (dl, dt + dy, dr, db - dy)
        if src_ar < dst_ar:
            fit_w = dh * src_ar; dx = (dw - fit_w) * 0.5
            return (sl, st, sr, sb), (dl + dx, dt, dr - dx, db)
        return (sl, st, sr, sb), (dl, dt, dr, db)
    return (sl, st, sr, sb), (dl, dt, dr, db)

def draw_mask(canvas, bmp, bounds, style, ink, circle=False, radius=None, bg=None, shape=None, cfg=None, img=None,
              src_rect=None, erase_bounds=None, draw_image=True, allow_sample=True, fit_mode="fill", clip_rect=None):
    left, top, right, bottom = bounds
    if cfg is None: cfg = DEFAULT_MASK
    if style == 5:
        valid_img = img is not None and not safe(img.isRecycled, True) and img.getWidth() > 0 and img.getHeight() > 0
        if not draw_image:
            eb = bounds if erase_bounds is None else erase_bounds
            if eb: erase_mask_area(canvas, bmp, eb, ink=ink, bg=bg, shape=shape, radius=radius, circle=circle, allow_sample=allow_sample)
            return
        if erase_bounds is not False:
            eb = bounds if erase_bounds is None else erase_bounds
            if not valid_img:
                fill_col = bg if (bg is not None and not allow_sample) else mask_color(bmp, left, top, right, bottom)
                erase_mask_area(canvas, bmp, eb, ink=ink, bg=fill_col, shape=shape, radius=radius, circle=circle, allow_sample=False)
                return
            if eb: erase_mask_area(canvas, bmp, eb, ink=ink, bg=bg, shape=shape, radius=radius, circle=circle, allow_sample=allow_sample)
        if not valid_img: return
        canvas.save()
        try:
            if clip_rect is not None:
                canvas.clipRect(float(clip_rect[0]), float(clip_rect[1]), float(clip_rect[2]), float(clip_rect[3]))
            if shape is not None: canvas.clipPath(shape)
            else:
                r = dp(2) if (radius is None and not circle) else radius; path = Path()
                if r:
                    path.addRoundRect(RectF(float(left), float(top), float(right), float(bottom)), float(r), float(r), Path.Direction.CW)
                    canvas.clipPath(path)
                elif circle:
                    path.addCircle((left + right) / 2.0, (top + bottom) / 2.0,
                                   max(1.0, min(right - left, bottom - top) / 2.0), Path.Direction.CW)
                    canvas.clipPath(path)
                else:
                    canvas.clipRect(float(left), float(top), float(right), float(bottom))
            iw, ih = float(img.getWidth()), float(img.getHeight())
            s_box, d_box = compute_fit_rects(iw, ih, left, top, right, bottom, fit_mode=fit_mode, src_rect=src_rect)
            src_rf = RectF(s_box[0], s_box[1], s_box[2], s_box[3])
            dst_rf = RectF(d_box[0], d_box[1], d_box[2], d_box[3])
            matrix = Matrix()
            matrix.setRectToRect(src_rf, dst_rf, Matrix.ScaleToFit.FILL); paint = Paint(Paint.ANTI_ALIAS_FLAG)
            paint.setFilterBitmap(True); paint.setDither(True); canvas.drawBitmap(img, matrix, paint)
        except Exception as e: warn("mask", e)
        finally: canvas.restore()
        return
    canvas.save()
    try:
        if shape is not None: canvas.clipPath(shape)
        else:
            if radius is None and not circle: radius = dp(4)
            path = Path()
            if radius:
                path.addRoundRect(RectF(float(left), float(top), float(right), float(bottom)), float(radius), float(radius), Path.Direction.CW)
                canvas.clipPath(path)
            elif circle:
                path.addCircle((left + right) / 2.0, (top + bottom) / 2.0, max(1.0, min(right - left, bottom - top) / 2.0), Path.Direction.CW)
                canvas.clipPath(path)
        if style == 0:
            cl, ct = max(0, int(left)), max(0, int(top)); cr, cb = min(bmp.getWidth(), int(right)), min(bmp.getHeight(), int(bottom))
            if cr <= cl or cb <= ct: return
            w, h = cr - cl, cb - ct; t = max(0.0, min(1.0, (cfg.blur_radius - 10) / 90.0))
            eff = max(1.0, float(dp(1.5 + 18.5 * (t ** 1.35)))); paint = Paint(Paint.ANTI_ALIAS_FLAG); paint.setFilterBitmap(True)
            if eff <= 20.0:
                region = Bitmap.createBitmap(bmp, cl, ct, w, h)
                try:
                    Utilities.stackBlurBitmap(region, jint(max(1, int(round(eff)))))
                    canvas.drawBitmap(region, float(cl), float(ct), paint)
                finally: region.recycle()
            else:
                down = eff / 16.0; sw = max(2, min(w, int(round(w / down)))); sh = max(2, min(h, int(round(h / down))))
                small = new_bitmap(sw, sh)
                try:
                    area, small_area = Rect(cl, ct, cr, cb), Rect(0, 0, sw, sh); Canvas(small).drawBitmap(bmp, area, small_area, paint)
                    r = max(2, min(20, int(round(eff / max(1.0, min(w / float(sw), h / float(sh)))))))
                    Utilities.stackBlurBitmap(small, jint(r)); canvas.drawBitmap(small, small_area, area, paint)
                finally: small.recycle()
            if cfg.blur_dim > 0:
                dim = Paint(Paint.ANTI_ALIAS_FLAG); dim.setColor(jint(alpha(Color.BLACK, cfg.blur_dim / 100.0)))
                canvas.drawRect(float(cl), float(ct), float(cr), float(cb), dim)
            return
        if style == 1:
            cl, ct = max(0, int(left)), max(0, int(top)); cr, cb = min(bmp.getWidth(), int(right)), min(bmp.getHeight(), int(bottom))
            if cr <= cl or cb <= ct: return
            w, h = cr - cl, cb - ct; cell = max(2, int(dp(cfg.pixel_size))); small_w = max(1, int(round(w / float(cell))))
            small_h = max(1, int(round(h / float(cell)))); small = new_bitmap(small_w, small_h)
            try:
                area, small_area = Rect(cl, ct, cr, cb), Rect(0, 0, small_w, small_h); down_paint = Paint(Paint.FILTER_BITMAP_FLAG)
                Canvas(small).drawBitmap(bmp, area, small_area, down_paint); paint = Paint(); paint.setFilterBitmap(False)
                canvas.drawBitmap(small, small_area, area, paint)
            finally: small.recycle()
            return
        fill = Paint(Paint.ANTI_ALIAS_FLAG); fill.setColor(jint(bg if bg is not None else mask_color(bmp, left, top, right, bottom)))
        canvas.drawRect(float(left), float(top), float(right), float(bottom), fill)
        if style == 4: return
        color = ink if ink is not None else SPOILER_COLOR
        if style == 2:
            with SPOILER_CACHE.lock:
                shader = SPOILER_CACHE.get(cfg.spoiler_density, cfg.spoiler_size); sp = Paint(Paint.ANTI_ALIAS_FLAG)
                sp.setShader(shader); sp.setColorFilter(PorterDuffColorFilter(color, PorterDuff.Mode.SRC_IN))
                canvas.drawRect(float(left), float(top), float(right), float(bottom), sp)
            return
        hatch = Paint(Paint.ANTI_ALIAS_FLAG); hatch.setColor(jint(color)); hatch.setStrokeWidth(float(max(1, dp(1))))
        hatch.setStyle(Paint.Style.STROKE); span = bottom - top
        for x in range(left - span, right + span, max(1, dp(6))):
            canvas.drawLine(float(x), float(top), float(x + span), float(bottom), hatch)
    except Exception as e: warn("mask", e)
    finally: canvas.restore()

def split_mask_rects(boxes, img): return [(b, None) for b in boxes]

def merge_span_boxes(boxes, thickness=70, pad_x=0):
    if not boxes: return None
    u = box(min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    if u is None: return None
    th = max(100, int(thickness)) if len(boxes) > 1 else int(thickness); return tight_image_box(u, th, pad_x) or u

def expand_bubble_for_boxes(canvas, bbox, bshape, boxes, msg_bg, margin_dp=10):
    if canvas is None or bbox is None or not boxes or msg_bg is None: return bbox, bshape
    margin = dp(margin_dp); need_l = min(b[0] for b in boxes) - margin; need_r = max(b[2] for b in boxes) + margin
    bl, bt, br, bbot = bbox
    if need_l >= bl and need_r <= br: return bbox, bshape
    cw = safe(lambda: canvas.getWidth(), 0) or (need_r + margin); new_bl = min(bl, max(dp(2), need_l))
    new_br = max(br, min(max(br, cw - dp(2)), need_r))
    if new_bl == bl and new_br == br: return bbox, bshape
    new_bbox = box(new_bl, bt, new_br, bbot) or bbox; new_bshape = round_path(new_bbox, bubble_rad()); p = Paint(Paint.ANTI_ALIAS_FLAG)
    p.setColor(jint(msg_bg)); canvas.save()
    try:
        if new_bshape is not None: canvas.clipPath(new_bshape)
        if bshape is not None and Build.VERSION.SDK_INT >= 26:
            safe(lambda: canvas.clipOutPath(bshape)); canvas.drawRect(float(new_bl), float(bt), float(new_br), float(bbot), p)
        else:
            if new_br > br: canvas.drawRect(float(max(new_bl, br - dp(10))), float(bt), float(new_br), float(bbot), p)
            if new_bl < bl: canvas.drawRect(float(new_bl), float(bt), float(min(new_br, bl + dp(10))), float(bbot), p)
    finally: canvas.restore()
    return new_bbox, new_bshape

def draw_mask_boxes(canvas, bmp, boxes, style, ink, circle=False, radius=None, bg=None, shape=None, cfg=None, img=None,
                    erase_boxes=None, draw_image=True, allow_sample=True):
    if style == 5:
        for eb in (erase_boxes or boxes):
            erase_mask_area(canvas, bmp, eb, ink=ink, bg=bg, shape=shape, radius=radius, circle=circle, allow_sample=allow_sample)
        if not draw_image: return
        for bounds, src_rect in split_mask_rects(boxes, img):
            draw_mask(canvas, bmp, bounds, style, ink, circle=circle, radius=radius, bg=bg, shape=shape,
                      cfg=cfg, img=img, src_rect=src_rect, erase_bounds=False, draw_image=True,
                      allow_sample=allow_sample)
        return
    for bounds in boxes:
        draw_mask(canvas, bmp, bounds, style, ink, circle=circle, radius=radius, bg=bg, shape=shape, cfg=cfg, img=img, src_rect=None)

def rotate_bitmap(bmp, rot):
    rot = int(rot or 0) % 360
    if bmp is None or rot == 0: return bmp
    w, h = bmp.getWidth(), bmp.getHeight(); m = Matrix(); m.postRotate(float(rot)); out = Bitmap.createBitmap(bmp, 0, 0, w, h, m, True)
    if out is not bmp: safe(bmp.recycle)
    return out

def pil_to_bitmap(im, out_bmp=None, max_side=0):
    w, h = im.size
    if max_side and max(w, h) > max_side:
        scale = max_side / float(max(w, h)); nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
        im = im.resize((nw, nh)); w, h = nw, nh
    try: raw = im.convert("RGBa").tobytes()
    except Exception: raw = im.convert("RGBA").tobytes()
    if out_bmp is None or safe(out_bmp.isRecycled, True) or out_bmp.getWidth() != w or out_bmp.getHeight() != h:
        if out_bmp is not None: safe(out_bmp.recycle)
        out_bmp = new_bitmap(w, h)
    buf = ByteBuffer.wrap(jarray(jbyte)(raw)); out_bmp.copyPixelsFromBuffer(buf); return out_bmp

def bitmap_to_pil(bmp, image_cls):
    w, h = bmp.getWidth(), bmp.getHeight(); buf = ByteBuffer.allocate(w * h * 4); bmp.copyPixelsToBuffer(buf); raw = bytes(buf.array())
    try: return image_cls.frombuffer("RGBa", (w, h), raw, "raw", "RGBa", 0, 1).convert("RGBA")
    except Exception: return image_cls.frombuffer("RGBA", (w, h), raw, "raw", "RGBA", 0, 1)

def _bmp_has_pixels(bmp):
    if bmp is None or safe(bmp.isRecycled, True): return False
    bw, bh = _to_int(safe(bmp.getWidth, 0), 0), _to_int(safe(bmp.getHeight, 0), 0)
    if bw <= 0 or bh <= 0: return False
    if (int(safe(lambda: bmp.getPixel(bw // 2, bh // 2), 0) or 0) >> 24) & 0xFF: return True
    small = safe(lambda: Bitmap.createScaledBitmap(bmp, min(16, bw), min(16, bh), True))
    if small is not None:
        try:
            sw, sh = small.getWidth(), small.getHeight()
            for yy in range(sh):
                for xx in range(sw):
                    if (int(small.getPixel(xx, yy)) >> 24) & 0xFF: return True
            return False
        finally:
            if small is not bmp: safe(small.recycle)
    return True

def _rlottie_methods():
    if RLottieDrawable is None: return None, None, None
    methods = safe(RLottieDrawable.getDeclaredMethods)
    if not methods and hasattr(RLottieDrawable, "getClass"): methods = safe(lambda: RLottieDrawable.getClass().getDeclaredMethods())
    create_m = get_m = destroy_m = None
    for m in (methods or ()):
        nm = safe(m.getName, ""); pts = list(safe(m.getParameterTypes, ()) or ())
        if nm == "create" and len(pts) >= 7 and "String" in str(pts[0]):
            if create_m is None or len(pts) > len(list(create_m.getParameterTypes())): create_m = m
        elif nm == "getFrame" and len(pts) >= 6:
            if get_m is None or len(pts) > len(list(get_m.getParameterTypes())): get_m = m
        elif nm == "destroy" and len(pts) == 1: destroy_m = m
    for m in (create_m, get_m, destroy_m):
        if m is not None: safe(lambda x=m: x.setAccessible(True))
    return create_m, get_m, destroy_m

def _tgs_create_ptr(create_m, path, json_str, side, meta_arr):
    if create_m is None: return 0
    args = []; str_vals = [str(path), str(json_str) if json_str is not None else None]; int_vals = [jint(side), jint(side)]
    used_meta = False
    for pt in list(create_m.getParameterTypes()):
        ps = str(pt)
        if "String" in ps: args.append(str_vals.pop(0) if str_vals else None)
        elif ps == "int": args.append(int_vals.pop(0) if int_vals else jint(0))
        elif "[I" in ps or "int[]" in ps:
            if not used_meta: args.append(meta_arr); used_meta = True
            else: args.append(None)
        elif ps == "boolean": args.append(False)
        else: args.append(None)
    return _to_int(safe(lambda: create_m.invoke(None, *args), 0), 0)

def _tgs_invoke_frame(get_m, ptr, idx, bmp, side):
    if get_m is None or not ptr: return -1
    args = []; int_vals = [jint(idx), jint(side), jint(side), jint(side * 4)]
    for pt in list(get_m.getParameterTypes()):
        ps = str(pt)
        if ps == "long": args.append(jlong(ptr))
        elif ps == "int": args.append(int_vals.pop(0) if int_vals else jint(0))
        elif "Bitmap" in ps: args.append(bmp)
        elif ps == "boolean": args.append(True)
        else: args.append(None)
    return _to_int(safe(lambda: get_m.invoke(None, *args), -1), -1)

def _open_rlottie_drawable(path, side=384):
    if RLottieDrawable is None or not path or not os.path.exists(path): return None
    f = File(path); s = jint(max(64, int(side))); dr = safe(lambda: RLottieDrawable(f, str(path), s, s, None, False, None, False))
    if dr is None:
        for ctor in safe(RLottieDrawable.getConstructors, ()) or ():
            ptypes = list(safe(ctor.getParameterTypes, ()) or ())
            with suppress(Exception):
                if len(ptypes) >= 3 and "File" in str(ptypes[0]):
                    args = []; int_vals = [s, s]
                    for pt in ptypes:
                        ps = str(pt)
                        if "File" in ps: args.append(f)
                        elif "String" in ps: args.append(str(path))
                        elif ps == "int": args.append(int_vals.pop(0) if int_vals else jint(0))
                        elif ps == "boolean": args.append(False)
                        else: args.append(None)
                    dr = ctor.newInstance(*args)
                    if dr is not None: break
    if dr is not None: safe(lambda: dr.setAutoRepeat(jint(0))); safe(dr.stop)
    return dr

