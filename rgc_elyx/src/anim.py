from src.env import (safe_pil, ANIM_MAX_MS, AnimPlan, AnimatedFileNative, Bitmap, BitmapFactory, ByteBuffer, ByteOrder, Canvas, Color, DEFAULT_MASK, GIF_FILE_FPS, GIF_FILE_MAX_MS, GIF_FILE_MAX_SIDE, GLES20, GLUtils, InputSurface, MASK_IMAGE_LIMIT, Matrix, MediaCodec, MediaCodecInfo, MediaCodecList, MediaExtractor, MediaFormat, MediaInfo, MediaMetadataRetriever, MediaMuxer, Paint, Path, PorterDuff, PorterDuffXfermode, RLottieDrawable, Rect, RectF, VIDEO_EXTS, VIDEO_FPS, VIDEO_MAX_SIDE, _to_int, bisect, dp, flatten, get_private_field, gzip, jarray, jfloat, jint, jlong, new_bitmap, os, rescale, round_bitmap, safe, suppress, swap, time, warn)
from src.masks import (_bmp_has_pixels, _open_rlottie_drawable, _rlottie_methods, _tgs_create_ptr, _tgs_invoke_frame, bitmap_to_pil, draw_mask, pil_to_bitmap, rotate_bitmap, scale_anim_slots)

def detect_media_kind(path, mime_hint=""):
    mime = str(mime_hint or "").lower(); ext = os.path.splitext(path)[1].lower().lstrip("."); head = b""
    with suppress(OSError):
        with open(path, "rb") as f: head = f.read(16)
    if head[:2] == b"\x1F\x8B" or ext == "tgs": return "tgs", "tgs"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        pil = safe_pil()
        if pil is not None:
            try:
                with pil.open(path) as im: return ("gif", "gif") if int(getattr(im, "n_frames", 1) or 1) > 1 else ("image", "gif")
            except Exception: pass
        return ("gif", "gif") if ext == "gif" or mime == "image/gif" else ("image", "png")
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        pil = safe_pil()
        if pil is not None:
            try:
                with pil.open(path) as im: return ("gif", "webp") if int(getattr(im, "n_frames", 1) or 1) > 1 else ("image", "webp")
            except Exception: pass
        return "image", "webp"
    if head[4:8] == b"ftyp": return "video", (ext if ext in VIDEO_EXTS else "mp4")
    if head[:4] == b"\x1A\x45\xDF\xA3": return "video", (ext if ext in ("webm", "mkv") else "webm")
    if mime.startswith("video/") or ext in VIDEO_EXTS: return "video", (ext or "mp4")
    return "image", (ext or "png")

def probe_media(path, mime_hint=""):
    if not path or not os.path.exists(path): return None
    kind, _ = detect_media_kind(path, mime_hint)
    if kind == "tgs":
        cur = AnimCursor(path, max_side=MASK_IMAGE_LIMIT)
        try:
            bmp = cur.frame_at(0)
            if bmp is not None and not bmp.isRecycled():
                copy_bmp = bmp.copy(Bitmap.Config.ARGB_8888, False); dur = max(300, int(cur.total_ms or 3000))
                fps = max(10, min(60, int(round(max(1, cur.lottie_frames) * 1000.0 / dur))))
                return MediaInfo(path, "tgs", copy_bmp.getWidth(), copy_bmp.getHeight(), 0, dur, fps, copy_bmp)
        except Exception as e: warn("tgs probe", e)
        finally: cur.close()
        return None
    if kind == "gif":
        pil = safe_pil()
        if pil is not None:
            try:
                with pil.open(path) as im:
                    n = int(getattr(im, "n_frames", 1) or 1)
                    if n > 1:
                        total = 0
                        for idx in range(n): im.seek(idx); d = int(im.info.get("duration", 100) or 100); total += 100 if d < 20 else d
                        im.seek(0); bmp = pil_to_bitmap(im, max_side=MASK_IMAGE_LIMIT)
                        fps = max(5, min(30, int(round(n * 1000.0 / max(1, total)))))
                        return MediaInfo(path, "gif", bmp.getWidth(), bmp.getHeight(), 0, max(100, total), fps, bmp)
            except Exception as e: warn("gif probe pil", e)
        kind = "video"
    if kind == "video":
        if AnimatedFileNative is not None:
            meta = jarray(jint)([0] * 8); dec = safe(lambda: AnimatedFileNative.createDecoderFrom(path, meta, 0, 0, None, False))
            if dec is not None:
                try:
                    rw, rh, rot = int(meta[0]), int(meta[1]), int(meta[2]) % 360; dur = max(0, int(meta[4]))
                    fps = int(meta[5]) if 1 <= int(meta[5]) <= 60 else VIDEO_FPS
                    if rw > 0 and rh > 0:
                        raw = new_bitmap(rw, rh); rc = safe(lambda: dec.getVideoFrame(raw, False, 0.0, 0.0, True), 0)
                        if rc:
                            bmp = rotate_bitmap(raw, rot)
                            if max(bmp.getWidth(), bmp.getHeight()) > MASK_IMAGE_LIMIT:
                                s = MASK_IMAGE_LIMIT / float(max(bmp.getWidth(), bmp.getHeight())); bmp = swap(bmp, rescale(bmp, s))
                            return MediaInfo(path, "video", bmp.getWidth(), bmp.getHeight(), rot, dur or 3000, fps, bmp)
                        safe(raw.recycle)
                except Exception as e: warn("video probe native", e)
                finally: safe(dec.recycle)
        mmr = MediaMetadataRetriever()
        try:
            mmr.setDataSource(path)
            dur = safe(lambda: int(float(mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION) or 0)), 0) or 3000
            bmp = mmr.getFrameAtTime(0, MediaMetadataRetriever.OPTION_CLOSEST_SYNC) or mmr.getFrameAtTime(-1)
            if bmp is not None:
                if max(bmp.getWidth(), bmp.getHeight()) > MASK_IMAGE_LIMIT:
                    s = MASK_IMAGE_LIMIT / float(max(bmp.getWidth(), bmp.getHeight())); bmp = swap(bmp, rescale(bmp, s))
                return MediaInfo(path, "video", bmp.getWidth(), bmp.getHeight(), 0, dur, VIDEO_FPS, bmp)
        except Exception as e: warn("video probe mmr", e)
        finally: safe(mmr.release)
        return None
    bmp = safe(lambda: BitmapFactory.decodeFile(path))
    if bmp is None: return None
    return MediaInfo(path, "image", bmp.getWidth(), bmp.getHeight(), 0, 0, 0, bmp)

def _mmr_frame_at(mmr, local_ms):
    """Fetch video frame at local_ms (ms) with reliable fallback chain across Android codecs."""
    us = max(0, int(local_ms)) * 1000
    opts = []
    for attr in ("OPTION_CLOSEST", "OPTION_CLOSEST_SYNC", "OPTION_PREVIOUS_SYNC"):
        v = getattr(MediaMetadataRetriever, attr, None)
        if v is not None: opts.append(v)
    for opt in opts:
        bmp = safe(lambda o=opt: mmr.getFrameAtTime(us, o))
        if bmp is not None and not safe(bmp.isRecycled, False):
            return bmp
    bmp = safe(lambda: mmr.getFrameAtTime(us))
    if bmp is not None and not safe(bmp.isRecycled, False):
        return bmp
    return safe(lambda: mmr.getFrameAtTime(-1))

def _scale_down_bitmap(bmp, max_side):
    if bmp is None or max_side <= 0: return bmp
    bw, bh = bmp.getWidth(), bmp.getHeight()
    if max(bw, bh) > max_side:
        sc = max_side / float(max(1, bw, bh))
        return swap(bmp, rescale(bmp, sc))
    return bmp

def _probe_mmr_duration_ms(path):
    mmr = MediaMetadataRetriever()
    try:
        mmr.setDataSource(path)
        return safe(lambda: int(float(mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION) or 0)), 0) or 0
    except Exception:
        return 0
    finally:
        safe(mmr.release)

class AnimCursor:
    def __init__(self, path, max_side=960):
        self.path = path; self.max_side = max_side; self.mode = None; self.im = None
        self.timeline = []; self.total_ms = 0; self.cur_idx = -1; self.dec = None
        self.meta = None; self.raw_bmp = None; self.out_bmp = None; self.rot = 0
        self.last_ms = -1; self.mmr = None; self.seek_mmr = None; self.seek_mmr_bad = False
        self.lottie = None; self.lottie_ptr = 0; self.lottie_get_m = None; self.lottie_destroy_m = None
        self.lottie_frames = 0; self.lottie_side = min(512, max_side)
        self._gif_canvas = None; self._gif_idx = -1
        self._init()
    def _init(self):
        kind, _ = detect_media_kind(self.path)
        if kind == "tgs":
            side = self.lottie_side; create_m, get_m, destroy_m = _rlottie_methods()
            if create_m is not None and get_m is not None:
                meta_arr = jarray(jint)([0, 0, 0]); ptr = _tgs_create_ptr(create_m, self.path, None, side, meta_arr)
                if not ptr or int(meta_arr[0]) <= 0:
                    if ptr and destroy_m is not None: safe(lambda p=ptr: destroy_m.invoke(None, jlong(p)))
                    json_str = None
                    with suppress(Exception):
                        with open(self.path, "rb") as f_tgs: raw_b = f_tgs.read()
                        json_str = gzip.decompress(raw_b).decode("utf-8")
                    if json_str: meta_arr = jarray(jint)([0, 0, 0]); ptr = _tgs_create_ptr(create_m, self.path, json_str, side, meta_arr)
                if ptr and int(meta_arr[0]) > 0:
                    test_bmp = new_bitmap(side, side); rc = _tgs_invoke_frame(get_m, ptr, 0, test_bmp, side)
                    if rc >= 0 and _bmp_has_pixels(test_bmp):
                        frames_n = max(1, int(meta_arr[0])); fps = int(meta_arr[1]) if 1 <= int(meta_arr[1]) <= 120 else 60
                        self.mode = "tgs"; self.lottie_ptr = ptr; self.lottie_get_m = get_m; self.lottie_destroy_m = destroy_m
                        self.lottie_frames = frames_n; self.total_ms = max(300, int(round(frames_n * 1000.0 / fps)))
                        self.out_bmp = test_bmp; self.cur_idx = 0; return
                    safe(test_bmp.recycle)
                    if destroy_m is not None: safe(lambda p=ptr: destroy_m.invoke(None, jlong(p)))
            dr = _open_rlottie_drawable(self.path, side=side)
            if dr is not None:
                ptr = _to_int(safe(lambda: get_private_field(dr, "nativePtr"), 0), 0); test_bmp = new_bitmap(side, side); ok = False
                if ptr and get_m is not None:
                    rc = _tgs_invoke_frame(get_m, ptr, 0, test_bmp, side); ok = rc >= 0 and _bmp_has_pixels(test_bmp)
                if not ok:
                    test_bmp.eraseColor(jint(0)); safe(lambda: dr.setCurrentFrame(jint(0), False)); c = Canvas(test_bmp)
                    safe(lambda: dr.setBounds(jint(0), jint(0), jint(side), jint(side))); safe(lambda: dr.draw(c))
                    ok = _bmp_has_pixels(test_bmp)
                if ok:
                    self.mode = "tgs"; self.lottie = dr; self.lottie_ptr = ptr; self.lottie_get_m = get_m
                    self.lottie_destroy_m = destroy_m; self.lottie_frames = max(1, _to_int(safe(dr.getFramesCount, 0), 0))
                    self.total_ms = max(300, _to_int(safe(dr.getDuration, 0), 0) or int(self.lottie_frames * 1000 / 60))
                    self.out_bmp = test_bmp; self.cur_idx = 0; return
                safe(test_bmp.recycle); safe(dr.recycle)
        if kind == "gif":
            pil = safe_pil()
            if pil is not None:
                try:
                    im = pil.open(self.path); n = int(getattr(im, "n_frames", 1) or 1)
                    if n > 1:
                        acc = 0; tl = []
                        for idx in range(n):
                            im.seek(idx); d = int(im.info.get("duration", 100) or 100)
                            if d < 20: d = 100
                            acc += d; tl.append(acc)
                        im.seek(0); self.mode = "pil"; self.im = im; self.timeline = tl
                        self.total_ms = max(1, acc); return
                    im.close()
                except Exception as e: warn("anim cursor pil", e)
        if AnimatedFileNative is not None:
            meta = jarray(jint)([0] * 8); dec = safe(lambda: AnimatedFileNative.createDecoderFrom(self.path, meta, 0, 0, None, False))
            if dec is not None and int(meta[0]) > 0 and int(meta[1]) > 0:
                rw, rh = int(meta[0]), int(meta[1]); raw_test = new_bitmap(rw, rh)
                rc0 = safe(lambda: dec.getVideoFrame(raw_test, False, 0.0, 0.0, True), 0)
                if rc0 and _bmp_has_pixels(raw_test):
                    self.mode = "native"; self.meta = meta; self.dec = dec; self.rot = int(meta[2]) % 360
                    dur = int(meta[4])
                    if dur <= 0: dur = _probe_mmr_duration_ms(self.path)
                    self.total_ms = max(100, dur or 3000); self.raw_bmp = raw_test; self.last_ms = 0; return
                safe(raw_test.recycle)
            if dec is not None: safe(dec.recycle)
        mmr = MediaMetadataRetriever()
        try:
            mmr.setDataSource(self.path)
            dur = safe(lambda: int(float(mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION) or 0)), 0)
            self.mode = "mmr"; self.mmr = mmr; self.total_ms = max(100, dur or 3000); return
        except Exception: safe(mmr.release)
        bmp = safe(lambda: BitmapFactory.decodeFile(self.path)); self.mode = "static"; self.out_bmp = bmp; self.total_ms = 1000
    def _compose_gif_frame(self, target_idx):
        """Composite animated GIF/WebP frames sequentially in RGBA so delta/disposal frames never corrupt on seek."""
        pil = safe_pil()
        if pil is None or self.im is None: return None
        if self._gif_canvas is None or target_idx < self._gif_idx:
            self._gif_canvas = pil.new("RGBA", self.im.size, (0, 0, 0, 0))
            self._gif_idx = -1
        for step in range(self._gif_idx + 1, target_idx + 1):
            self.im.seek(step)
            frame_rgba = self.im.convert("RGBA")
            disposal = int(getattr(self.im, "disposal_method", 0) or self.im.info.get("disposal", 0) or 0)
            if step == 0 or disposal == 2:
                self._gif_canvas = frame_rgba.copy()
            else:
                self._gif_canvas = pil.alpha_composite(self._gif_canvas, frame_rgba)
            self._gif_idx = step
        return self._gif_canvas
    def frame_at(self, t_ms, clamp=False):
        if self.mode == "static": return self.out_bmp
        tot = max(1, self.total_ms); local_ms = max(0, min(tot - 1, int(t_ms))) if clamp else (int(t_ms) % tot)
        if self.mode == "tgs" and (self.lottie_ptr or self.lottie is not None):
            idx = min(self.lottie_frames - 1, max(0, int(local_ms * self.lottie_frames / max(1, self.total_ms))))
            side = self.lottie_side
            if idx != self.cur_idx or self.out_bmp is None or self.out_bmp.isRecycled():
                if self.out_bmp is None or self.out_bmp.isRecycled(): self.out_bmp = new_bitmap(side, side)
                rendered = False
                if self.lottie_ptr and self.lottie_get_m is not None:
                    rc = _tgs_invoke_frame(self.lottie_get_m, self.lottie_ptr, idx, self.out_bmp, side); rendered = (rc >= 0)
                elif self.lottie_ptr and hasattr(RLottieDrawable, "getFrame"):
                    rc = safe(lambda: RLottieDrawable.getFrame(
                        jlong(self.lottie_ptr), jint(idx), self.out_bmp, jint(side), jint(side), jint(side * 4), True
                    ), -1)
                    rendered = (rc is not None and rc >= 0)
                if not rendered and self.lottie is not None:
                    self.out_bmp.eraseColor(jint(0)); safe(lambda: self.lottie.setCurrentFrame(jint(idx), False))
                    c = Canvas(self.out_bmp); safe(lambda: self.lottie.setBounds(jint(0), jint(0), jint(side), jint(side)))
                    safe(lambda: self.lottie.draw(c))
                self.cur_idx = idx
            return self.out_bmp
        if self.mode == "pil":
            idx = bisect.bisect_right(self.timeline, local_ms); idx = min(len(self.timeline) - 1, max(0, idx))
            if idx != self.cur_idx or self.out_bmp is None or safe(self.out_bmp.isRecycled, True):
                comp = safe(lambda: self._compose_gif_frame(idx))
                if comp is None:
                    self.im.seek(idx); comp = self.im
                self.out_bmp = pil_to_bitmap(comp, self.out_bmp, max_side=self.max_side); self.cur_idx = idx
            return self.out_bmp
        if self.mode == "native":
            low_path = str(self.path or "").lower()
            mmr_friendly = not low_path.endswith((".webm", ".gif"))
            want_mmr = (not self.seek_mmr_bad and mmr_friendly
                        and (clamp or local_ms >= 2500 or (self.last_ms >= 0 and local_ms < self.last_ms)))
            if want_mmr:
                if self.seek_mmr is None:
                    r = MediaMetadataRetriever()
                    if safe(lambda: (r.setDataSource(self.path), True), False): self.seek_mmr = r
                    else: safe(r.release); self.seek_mmr_bad = True
                if self.seek_mmr is not None:
                    mbmp = _mmr_frame_at(self.seek_mmr, local_ms)
                    if mbmp is not None:
                        mbmp = _scale_down_bitmap(mbmp, self.max_side)
                        if self.out_bmp is not None and self.out_bmp is not mbmp: safe(self.out_bmp.recycle)
                        self.out_bmp = mbmp; self.last_ms = local_ms; return self.out_bmp
            need_backward = (self.last_ms >= 0 and local_ms < self.last_ms)
            big_forward = (self.last_ms >= 0 and local_ms - self.last_ms > 1500)
            if need_backward or big_forward:
                did_seek = False
                if self.dec is not None and hasattr(self.dec, "seekTo"):
                    did_seek = bool(safe(lambda: (self.dec.seekTo(jlong(local_ms), False), True), False))
                    if did_seek: self.last_ms = -1
                if not did_seek and need_backward:
                    old = self.dec
                    self.dec = safe(lambda: AnimatedFileNative.createDecoderFrom(self.path, self.meta, 0, 0, None, False))
                    if old is not None: safe(old.recycle)
                    self.last_ms = -1
            if self.dec is None: return self.out_bmp
            rw, rh = int(self.meta[0]), int(self.meta[1])
            if self.raw_bmp is None or self.raw_bmp.isRecycled(): self.raw_bmp = new_bitmap(rw, rh)
            steps = 0; deadline = time.monotonic() + 1.5
            got = (self.last_ms == 0 and local_ms == 0 and self.raw_bmp is not None and not self.raw_bmp.isRecycled())
            while not got and steps < 2400 and time.monotonic() < deadline:
                rc = safe(lambda: self.dec.getVideoFrame(self.raw_bmp, False, 0.0, 0.0, True), 0)
                if not rc: break
                got = True; ts = int(self.meta[3]); steps += 1
                if ts >= local_ms or (self.last_ms >= 0 and ts < self.last_ms and steps > 1): self.last_ms = ts; break
                self.last_ms = ts
            if got:
                if self.rot == 0 and max(rw, rh) <= self.max_side: return self.raw_bmp
                vw, vh = (rh, rw) if self.rot in (90, 270) else (rw, rh); scale = min(1.0, self.max_side / float(max(1, vw, vh)))
                dw, dh = max(1, int(round(vw * scale))), max(1, int(round(vh * scale)))
                if self.out_bmp is None or self.out_bmp.isRecycled() or self.out_bmp.getWidth() != dw or self.out_bmp.getHeight() != dh:
                    if self.out_bmp is not None: safe(self.out_bmp.recycle)
                    self.out_bmp = new_bitmap(dw, dh)
                self.out_bmp.eraseColor(jint(0)); c = Canvas(self.out_bmp); m = Matrix(); m.postTranslate(-rw / 2.0, -rh / 2.0)
                if self.rot: m.postRotate(float(self.rot))
                m.postScale(dw / float(vw), dh / float(vh)); m.postTranslate(dw / 2.0, dh / 2.0); p = Paint(Paint.ANTI_ALIAS_FLAG)
                p.setFilterBitmap(True); c.drawBitmap(self.raw_bmp, m, p)
            return self.out_bmp or self.raw_bmp
        if self.mode == "mmr" and self.mmr is not None:
            bmp = _mmr_frame_at(self.mmr, local_ms)
            if bmp is not None:
                bmp = _scale_down_bitmap(bmp, self.max_side)
                if self.out_bmp is not None and self.out_bmp is not bmp: safe(self.out_bmp.recycle)
                self.out_bmp = bmp; self.last_ms = local_ms
            return self.out_bmp
        return self.out_bmp
    def close(self):
        if self.im is not None: safe(self.im.close); self.im = None
        self._gif_canvas = None; self._gif_idx = -1
        if self.dec is not None: safe(self.dec.recycle); self.dec = None
        if self.mmr is not None: safe(self.mmr.release); self.mmr = None
        if self.seek_mmr is not None: safe(self.seek_mmr.release); self.seek_mmr = None
        if self.lottie is not None: safe(self.lottie.recycle); self.lottie = None
        elif self.lottie_ptr and self.lottie_destroy_m is not None:
            ptr_val, dm = self.lottie_ptr, self.lottie_destroy_m; safe(lambda: dm.invoke(None, jlong(ptr_val)))
        self.lottie_ptr = 0; self.lottie_get_m = None; self.lottie_destroy_m = None
        for attr in ("raw_bmp", "out_bmp"):
            b = getattr(self, attr)
            if b is not None: safe(b.recycle); setattr(self, attr, None)

def draw_anim_slots(canvas, bmp, slots, cursors, t_ms, opt, frame_map=None, clamp=False):
    ov_paint = None
    for slot in slots:
        slot_t = t_ms
        if frame_map:
            sk = getattr(slot, "slot_key", None)
            if sk is not None and sk in frame_map: slot_t = frame_map[sk]
        cur = cursors.get(slot.media_path); img = cur.frame_at(slot_t, clamp=clamp) if cur is not None else None
        mask_cfg = DEFAULT_MASK if getattr(slot, "is_media", False) else opt.mask
        fit_mode = getattr(slot, "fit_mode", "fill")
        clip_rect = getattr(slot, "clip_rect", None)
        draw_mask(canvas, bmp, slot.bounds, 5, None, circle=slot.circle, radius=slot.radius,
                  bg=slot.bg, shape=slot.shape, cfg=mask_cfg, img=img, src_rect=slot.src_rect,
                  erase_bounds=False, draw_image=True, fit_mode=fit_mode, clip_rect=clip_rect)
        ov = getattr(slot, "overlay_bmp", None)
        if ov is not None:
            ox, oy, ow, oh, obmp = ov
            if obmp is not None and not safe(obmp.isRecycled, True) and ow > 0 and oh > 0:
                if ov_paint is None:
                    ov_paint = Paint(Paint.ANTI_ALIAS_FLAG); ov_paint.setFilterBitmap(True)
                if clip_rect is not None:
                    canvas.save()
                    canvas.clipRect(float(clip_rect[0]), float(clip_rect[1]), float(clip_rect[2]), float(clip_rect[3]))
                    canvas.drawBitmap(obmp, None, RectF(float(ox), float(oy), float(ox + ow), float(oy + oh)), ov_paint)
                    canvas.restore()
                else:
                    canvas.drawBitmap(obmp, None, RectF(float(ox), float(oy), float(ox + ow), float(oy + oh)), ov_paint)

def make_scaled_anim_plan(plan, max_side=720):
    """Create a lightweight pre-scaled copy of an AnimPlan for smooth interactive frame scrubbing."""
    src = plan.base_bmp
    if src is None or safe(src.isRecycled, True): return plan, False
    w, h = src.getWidth(), src.getHeight()
    longest = max(w, h)
    if longest <= max_side or max_side <= 0:
        return plan, False
    sc = max_side / float(longest)
    scaled_bmp = rescale(src, sc)
    sx = scaled_bmp.getWidth() / float(max(1, w))
    sy = scaled_bmp.getHeight() / float(max(1, h))
    scaled_slots = scale_anim_slots(plan.slots, sx, sy)
    base_eff = getattr(plan, "eff_scale", None)
    if base_eff is None: base_eff = 1.0 if plan.opt.sticker else plan.opt.scale
    return AnimPlan(scaled_bmp, scaled_slots, plan.count, plan.opt, plan.bg_fallback, base_eff * min(sx, sy)), True

def recycle_anim_plan_overlays(plan):
    if plan is None: return
    for s in getattr(plan, "slots", None) or ():
        ov = getattr(s, "overlay_bmp", None)
        if ov is not None and len(ov) >= 5 and ov[4] is not None:
            if not safe(ov[4].isRecycled, False): safe(ov[4].recycle)

def render_plan_bitmap_at(plan, chat, t_ms=0, cursors=None, frame_map=None, max_cursor_side=MASK_IMAGE_LIMIT, skip_post=False):
    opt = plan.opt; src = plan.base_bmp; w, h = src.getWidth(), src.getHeight(); out = new_bitmap(w, h)
    own_cursors = cursors is None; cmap = {} if own_cursors else cursors
    try:
        c = Canvas(out); cp = Paint(); cp.setXfermode(PorterDuffXfermode(PorterDuff.Mode.SRC)); c.drawBitmap(src, 0.0, 0.0, cp)
        for s in plan.slots:
            if s.media_path not in cmap: cmap[s.media_path] = AnimCursor(s.media_path, max_side=max_cursor_side)
        draw_anim_slots(c, out, plan.slots, cmap, int(t_ms), opt, frame_map=frame_map, clamp=True)
        if not skip_post:
            factor = getattr(plan, "eff_scale", None)
            if factor is None: factor = 1.0 if opt.sticker else opt.scale
            opt.watermark.draw(c, out, chat, plan.count, factor)
            jpeg = not opt.sticker and opt.fmt.name == "JPEG"
            if not jpeg and not opt.sticker and opt.corner > 0: out = swap(out, round_bitmap(out, int(dp(opt.corner) * factor)))
            if jpeg: out = swap(out, flatten(out))
        return out
    except Exception: safe(out.recycle); raise
    finally:
        if own_cursors:
            for cur in cmap.values(): safe(cur.close)

def _create_avc_encoder():
    with suppress(Exception): return MediaCodec.createEncoderByType("video/avc")
    infos = MediaCodecList(MediaCodecList.REGULAR_CODECS).getCodecInfos()
    for info in infos:
        if info.isEncoder() and "video/avc" in list(info.getSupportedTypes()): return MediaCodec.createByCodecName(info.getName())
    raise Exception("H.264 кодировщик недоступен")

class _GlQuad:
    VERT = (
        "attribute vec2 aPos;\n"
        "attribute vec2 aTex;\n"
        "varying vec2 vTex;\n"
        "void main() {\n"
        "  gl_Position = vec4(aPos, 0.0, 1.0);\n"
        "  vTex = aTex;\n"
        "}\n"
    )
    FRAG = (
        "precision mediump float;\n"
        "varying vec2 vTex;\n"
        "uniform sampler2D uTex;\n"
        "void main() {\n"
        "  gl_FragColor = texture2D(uTex, vTex);\n"
        "}\n"
    )
    def __init__(self):
        vs = self._shader(GLES20.GL_VERTEX_SHADER, self.VERT); fs = self._shader(GLES20.GL_FRAGMENT_SHADER, self.FRAG)
        prog = GLES20.glCreateProgram(); GLES20.glAttachShader(prog, vs); GLES20.glAttachShader(prog, fs); GLES20.glLinkProgram(prog)
        GLES20.glDeleteShader(vs); GLES20.glDeleteShader(fs); self.prog = prog; self.a_pos = GLES20.glGetAttribLocation(prog, "aPos")
        self.a_tex = GLES20.glGetAttribLocation(prog, "aTex"); self.u_tex = GLES20.glGetUniformLocation(prog, "uTex")
        tex = jarray(jint)([0]); GLES20.glGenTextures(1, tex, 0); self.tex = int(tex[0])
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, self.tex)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_LINEAR)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_LINEAR)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE)
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE)
        self.vbuf = self._fbuf((-1.0, 1.0, 1.0, 1.0, -1.0, -1.0, 1.0, -1.0))
        self.tbuf = self._fbuf((0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 1.0))
    @staticmethod
    def _shader(kind, src): sh = GLES20.glCreateShader(kind); GLES20.glShaderSource(sh, src); GLES20.glCompileShader(sh); return sh
    @staticmethod
    def _fbuf(vals):
        bb = ByteBuffer.allocateDirect(len(vals) * 4).order(ByteOrder.nativeOrder()).asFloatBuffer()
        bb.put(jarray(jfloat)(vals)).position(0); return bb
    def draw(self, bmp, w, h):
        GLES20.glViewport(0, 0, w, h); GLES20.glUseProgram(self.prog); GLES20.glActiveTexture(GLES20.GL_TEXTURE0)
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, self.tex); GLUtils.texImage2D(GLES20.GL_TEXTURE_2D, 0, bmp, 0)
        GLES20.glUniform1i(self.u_tex, 0); self.vbuf.position(0); self.tbuf.position(0); GLES20.glEnableVertexAttribArray(self.a_pos)
        GLES20.glVertexAttribPointer(self.a_pos, 2, GLES20.GL_FLOAT, False, 8, self.vbuf); GLES20.glEnableVertexAttribArray(self.a_tex)
        GLES20.glVertexAttribPointer(self.a_tex, 2, GLES20.GL_FLOAT, False, 8, self.tbuf)
        GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4)
    def release(self): GLES20.glDeleteTextures(1, jarray(jint)([self.tex]), 0); GLES20.glDeleteProgram(self.prog)

def _probe_aac_audio(paths, dur_us):
    for p in paths:
        ext = MediaExtractor()
        try:
            ext.setDataSource(p)
            for idx in range(ext.getTrackCount()):
                fmt = ext.getTrackFormat(idx); mime = str(safe(lambda: fmt.getString(MediaFormat.KEY_MIME), "") or "").lower()
                if mime in ("audio/mp4a-latm", "audio/aac"):
                    ext.selectTrack(idx); ts = ext.getSampleTime()
                    if 0 <= ts <= dur_us: return p, idx, fmt
        except Exception: pass
        finally: safe(ext.release)
    return None

def _plan_duration_fps(plan, media_info_fn, max_ms, default_fps):
    dur = 0; fps = 0; seen = set()
    for slot in plan.slots:
        if slot.media_path in seen: continue
        seen.add(slot.media_path); info = media_info_fn(slot.media_path)
        if info is not None: dur = max(dur, int(info.duration_ms or 0)); fps = max(fps, int(info.fps or 0))
    dur = max(600, min(max_ms, dur or 3000)); fps = max(10, min(30, fps or default_fps)); return dur, fps

def encode_mp4_plan(plan, out_path, media_info_fn, chat=None, include_audio=False, on_progress=None, cancel_flag=None):
    if InputSurface is None: raise Exception("InputSurface недоступен")
    dur_ms, fps = _plan_duration_fps(plan, media_info_fn, ANIM_MAX_MS, VIDEO_FPS); dur_us = dur_ms * 1000
    total_frames = max(2, int(round(dur_ms * fps / 1000.0))); bw, bh = plan.base_bmp.getWidth(), plan.base_bmp.getHeight()
    last_err = None
    for max_side in (VIDEO_MAX_SIDE, 720):
        try:
            return _encode_mp4_pass(
                plan, out_path, bw, bh, max_side, fps, total_frames, dur_us,
                chat=chat, include_audio=include_audio, on_progress=on_progress, cancel_flag=cancel_flag,
            )
        except Exception as e:
            last_err = e
            if cancel_flag and cancel_flag[0]: raise
            with suppress(OSError):
                if os.path.exists(out_path): os.remove(out_path)
    raise last_err

def _encode_mp4_pass(plan, out_path, bw, bh, max_side, fps, total_frames, dur_us,
                     chat=None, include_audio=False, on_progress=None, cancel_flag=None):
    scale = min(1.0, max_side / float(max(1, bw, bh))); enc_w = max(16, int(round((bw * scale) / 16.0)) * 16)
    enc_h = max(16, int(round((bh * scale) / 16.0)) * 16); sx, sy = enc_w / float(max(1, bw)), enc_h / float(max(1, bh))
    slots = scale_anim_slots(plan.slots, sx, sy); opt = plan.opt
    base_scaled = new_bitmap(enc_w, enc_h); frame_bmp = new_bitmap(enc_w, enc_h); cursors = {}
    encoder = surface = muxer = quad = audio_ext = None; muxer_started = False
    try:
        bc = Canvas(base_scaled)
        if opt.transparent or opt.bg_type == 1:
            bc.drawColor(jint(plan.bg_fallback if plan.bg_fallback is not None else Color.rgb(0x18, 0x22, 0x2D)))
        bp = Paint(Paint.ANTI_ALIAS_FLAG); bp.setFilterBitmap(True)
        bc.drawBitmap(plan.base_bmp, Rect(0, 0, bw, bh), Rect(0, 0, enc_w, enc_h), bp)
        for s in slots:
            if s.media_path not in cursors: cursors[s.media_path] = AnimCursor(s.media_path, max_side=max(320, min(960, max(enc_w, enc_h))))
        audio_spec = _probe_aac_audio(list(cursors.keys()), dur_us) if include_audio else None
        bitrate = max(800_000, min(5_000_000, int(enc_w * enc_h * fps * 0.14)))
        fmt = MediaFormat.createVideoFormat("video/avc", enc_w, enc_h)
        fmt.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface)
        fmt.setInteger(MediaFormat.KEY_BIT_RATE, bitrate); fmt.setInteger(MediaFormat.KEY_FRAME_RATE, fps)
        fmt.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 1)
        encoder = _create_avc_encoder(); encoder.configure(fmt, None, None, MediaCodec.CONFIGURE_FLAG_ENCODE)
        surface = InputSurface(encoder.createInputSurface()); surface.makeCurrent(); encoder.start(); quad = _GlQuad()
        muxer = MediaMuxer(out_path, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4)
        info = MediaCodec.BufferInfo(); video_track = -1; audio_track = -1; copy_paint = Paint()
        copy_paint.setXfermode(PorterDuffXfermode(PorterDuff.Mode.SRC)); fc = Canvas(frame_bmp)
        base_eff = getattr(plan, "eff_scale", None)
        wm_scale = sx * (base_eff if base_eff is not None else (1.0 if opt.sticker else opt.scale))
        corner_px = int(dp(opt.corner) * wm_scale) if (not opt.sticker and opt.corner > 0 and opt.fmt.name != "JPEG") else 0
        corner_path = None
        if corner_px > 0:
            corner_path = Path(); rad = float(max(0, min(corner_px, min(enc_w, enc_h) // 2)))
            corner_path.addRoundRect(RectF(0.0, 0.0, float(enc_w), float(enc_h)), rad, rad, Path.Direction.CW)
        def drain(timeout_us, eos=False):
            nonlocal video_track, audio_track, muxer_started
            while True:
                status = encoder.dequeueOutputBuffer(info, jlong(timeout_us))
                if status == MediaCodec.INFO_TRY_AGAIN_LATER:
                    if not eos: break
                    timeout_us = 10000
                elif status == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED:
                    new_fmt = encoder.getOutputFormat(); video_track = muxer.addTrack(new_fmt)
                    if audio_spec is not None:
                        try: audio_track = muxer.addTrack(audio_spec[2])
                        except Exception: audio_track = -1
                    muxer.start(); muxer_started = True
                elif status >= 0:
                    out_buf = encoder.getOutputBuffer(status)
                    if out_buf is not None and info.size > 0 and (info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) == 0 and muxer_started:
                        out_buf.position(info.offset); out_buf.limit(info.offset + info.size)
                        muxer.writeSampleData(jint(video_track), out_buf, info)
                    encoder.releaseOutputBuffer(status, False)
                    if info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM: break
        for idx in range(total_frames):
            if cancel_flag and cancel_flag[0]: raise Exception("Экспорт отменён")
            t_ms = int(round(idx * 1000.0 / fps)); fc.drawBitmap(base_scaled, 0.0, 0.0, copy_paint)
            draw_anim_slots(fc, frame_bmp, slots, cursors, t_ms, opt); opt.watermark.draw(fc, frame_bmp, chat, plan.count, wm_scale)
            if corner_path is not None:
                cp2 = Path(); cp2.setFillType(Path.FillType.INVERSE_WINDING); cp2.addPath(corner_path)
                clr = Paint(Paint.ANTI_ALIAS_FLAG)
                clr.setColor(jint(plan.bg_fallback if plan.bg_fallback is not None else Color.BLACK)); fc.drawPath(cp2, clr)
            quad.draw(frame_bmp, enc_w, enc_h); pts_ns = (idx * 1_000_000_000) // fps; surface.setPresentationTime(jlong(pts_ns))
            surface.swapBuffers(); drain(0, eos=False)
            if on_progress is not None: on_progress(int((idx + 1) * 90 / total_frames))
        encoder.signalEndOfInputStream(); drain(10000, eos=True)
        if audio_track >= 0 and audio_spec is not None and muxer_started:
            audio_ext = MediaExtractor(); audio_ext.setDataSource(audio_spec[0]); audio_ext.selectTrack(audio_spec[1])
            abuf = ByteBuffer.allocateDirect(256 * 1024); ainfo = MediaCodec.BufferInfo()
            while True:
                sz = audio_ext.readSampleData(abuf, 0)
                if sz < 0: break
                pts = audio_ext.getSampleTime()
                if pts > dur_us: break
                if pts >= 0:
                    ainfo.offset = 0; ainfo.size = sz; ainfo.presentationTimeUs = pts; ainfo.flags = audio_ext.getSampleFlags()
                    abuf.position(0); abuf.limit(sz); muxer.writeSampleData(jint(audio_track), abuf, ainfo)
                if not audio_ext.advance(): break
        if on_progress is not None: on_progress(100)
        return enc_w, enc_h, dur_us / 1_000_000.0
    finally:
        for cur in cursors.values(): safe(cur.close)
        safe(base_scaled.recycle); safe(frame_bmp.recycle)
        if audio_ext is not None: safe(audio_ext.release)
        if quad is not None: safe(quad.release)
        if encoder is not None: safe(encoder.stop); safe(encoder.release)
        if surface is not None: safe(surface.release)
        if muxer is not None:
            if muxer_started: safe(muxer.stop)
            safe(muxer.release)

def encode_gif_plan(plan, out_path, media_info_fn, chat=None, on_progress=None, cancel_flag=None):
    image_cls = safe_pil()
    if image_cls is None: raise Exception("Pillow недоступен для экспорта GIF")
    dur_ms, fps = _plan_duration_fps(plan, media_info_fn, GIF_FILE_MAX_MS, GIF_FILE_FPS); fps = min(fps, GIF_FILE_FPS)
    dt_ms = max(30, int(round(1000.0 / fps))); total_frames = max(2, int(round(dur_ms / float(dt_ms))))
    bw, bh = plan.base_bmp.getWidth(), plan.base_bmp.getHeight(); scale = min(1.0, GIF_FILE_MAX_SIDE / float(max(1, bw, bh)))
    gw = max(16, int(round(bw * scale))); gh = max(16, int(round(bh * scale))); sx, sy = gw / float(max(1, bw)), gh / float(max(1, bh))
    slots = scale_anim_slots(plan.slots, sx, sy); opt = plan.opt
    has_alpha = bool(opt.transparent or opt.bg_type == 1 or (not opt.sticker and opt.corner > 0 and opt.fmt.name != "JPEG"))
    base_scaled = new_bitmap(gw, gh); frame_bmp = new_bitmap(gw, gh); cursors = {}
    try:
        bp = Paint(Paint.ANTI_ALIAS_FLAG); bp.setFilterBitmap(True)
        Canvas(base_scaled).drawBitmap(plan.base_bmp, Rect(0, 0, bw, bh), Rect(0, 0, gw, gh), bp)
        for s in slots:
            if s.media_path not in cursors: cursors[s.media_path] = AnimCursor(s.media_path, max_side=max(240, min(640, max(gw, gh))))
        copy_paint = Paint(); copy_paint.setXfermode(PorterDuffXfermode(PorterDuff.Mode.SRC)); fc = Canvas(frame_bmp)
        base_eff = getattr(plan, "eff_scale", None)
        wm_scale = sx * (base_eff if base_eff is not None else (1.0 if opt.sticker else opt.scale))
        corner_px = int(dp(opt.corner) * wm_scale) if (not opt.sticker and opt.corner > 0 and opt.fmt.name != "JPEG") else 0
        frames = []
        for idx in range(total_frames):
            if cancel_flag and cancel_flag[0]: raise Exception("Экспорт отменён")
            t_ms = idx * dt_ms; fc.drawBitmap(base_scaled, 0.0, 0.0, copy_paint)
            draw_anim_slots(fc, frame_bmp, slots, cursors, t_ms, opt); opt.watermark.draw(fc, frame_bmp, chat, plan.count, wm_scale)
            if corner_px > 0:
                rounded_bmp = round_bitmap(frame_bmp, corner_px)
                try: im = bitmap_to_pil(rounded_bmp, image_cls)
                finally:
                    if rounded_bmp is not frame_bmp: safe(rounded_bmp.recycle)
            else: im = bitmap_to_pil(frame_bmp, image_cls)
            if not has_alpha: im = im.convert("RGB"); frames.append(im.quantize(colors=256, method=image_cls.Quantize.MEDIANCUT))
            else: frames.append(im.quantize(colors=256, method=image_cls.Quantize.FASTOCTREE))
            if on_progress is not None: on_progress(int((idx + 1) * 88 / total_frames))
        frames[0].save(
            out_path, format="GIF", save_all=True, append_images=frames[1:],
            duration=dt_ms, loop=0, optimize=True, disposal=2 if has_alpha else 1,
        )
        if on_progress is not None: on_progress(100)
        return gw, gh, dur_ms / 1000.0
    finally:
        for cur in cursors.values(): safe(cur.close)
        safe(base_scaled.recycle); safe(frame_bmp.recycle)

