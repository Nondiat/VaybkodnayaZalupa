from src.env import (call_private, safe_pil, BitmapFactory, Build, ChatActionCell, ChatMessageCell, LOGO_LIMIT, Layout, LineGeom, MISSING, Manifest, MessageObject, PackageManager, ScreenCaptureCallback, Theme, View, box, dp, get_private_field, hashlib, json, os, random, re, safe, ssl, urllib)


def draw_shifted(canvas, dy, fn):
    canvas.save()
    try: canvas.translate(0.0, float(dy)); fn()
    finally: canvas.restore()

def field(cell, name): value = getattr(cell, name, MISSING); return get_private_field(cell, name) if value is MISSING else value

def fnum(cell, name): return float(field(cell, name) or 0)

def drawable_bounds(drawable, pad=0):
    if drawable is None: return None
    rect = drawable.getBounds(); return box(rect.left - pad, rect.top - pad, rect.right + pad, rect.bottom + pad)

def receiver_bounds(receiver):
    try:
        left, top = int(receiver.getImageX()), int(receiver.getImageY())
        right, bottom = int(receiver.getImageX2()), int(receiver.getImageY2())
        if right <= left: right = int(left + receiver.getImageWidth())
        if bottom <= top: bottom = int(top + receiver.getImageHeight())
        return box(left, top, right, bottom)
    except Exception: return None

def round_radius(receiver, bounds=None):
    radius = safe(lambda: max(int(value or 0) for value in receiver.getRoundRadius()), 0) or 0
    if bounds: limit = max(1, min(bounds[2] - bounds[0], bounds[3] - bounds[1]) // 2); radius = limit if radius <= 0 else min(radius, limit)
    return radius if radius > 0 else None

def line_width(layout): return int(max(1, layout.getLineWidth(0))) if layout.getLineCount() > 0 else 0

def name_bounds(cell):
    layout = field(cell, "nameLayout")
    if not field(cell, "drawNameLayout") or not layout: return None
    bounds = drawable_bounds(field(cell, "nameLayoutSelector"), dp(1))
    if bounds: return bounds
    has_av = bool(field(cell, "drawNameAvatar")); x = fnum(cell, "nameX") + (dp(32.33) if has_av else 0) + fnum(cell, "nameOffsetX")
    y = fnum(cell, "nameY") + ((dp(-2.33) if field(cell, "adminLayout") is not None else dp(5)) if has_av else 0)
    width = line_width(layout) or int(field(cell, "nameLayoutWidth") or 0)
    if width <= 0: return None
    left, top = int(x - dp(2)), int(y - dp(1)); return box(left, top, left + width + dp(4), top + max(1, layout.getHeight()) + dp(2))

def status_bounds(cell):
    if field(cell, "currentNameStatus") is None: return None
    return drawable_bounds(field(cell, "nameStatusSelector"), dp(1))

def admin_bounds(cell):
    if field(cell, "adminLayout") is None: return None
    rect = field(cell, "adminLayoutRect")
    if rect is None: return None
    return box(rect.left, rect.top, rect.right, rect.bottom)

def name_avatar_bounds(cell):
    if not field(cell, "drawNameAvatar"): return None
    x, y = fnum(cell, "nameX"), fnum(cell, "nameY")
    if field(cell, "currentNameBotVerificationId"): x -= dp(20)
    return box(x, y, x + dp(26), y + dp(26))

def forum_avatar_bounds(cell, msg):
    if msg is None or msg.isOutOwner() or not field(cell, "isSideMenuEnabled"): return None
    if not (field(cell, "isForum") or field(cell, "isMonoForum")): return None
    if msg.type not in (MessageObject.TYPE_ROUND_VIDEO, MessageObject.TYPE_STICKER, MessageObject.TYPE_ANIMATED_STICKER): return None
    photo = field(cell, "photoImage")
    if photo is None: return None
    x, y = photo.getImageX() + dp(7), photo.getImageY() + dp(7); return box(x, y, x + dp(26), y + dp(26))

def reply_name_bounds(cell):
    layout = field(cell, "replyNameLayout")
    if not layout: return None
    msg = field(cell, "currentMessageObject"); bare = msg is not None and bool(safe(msg.shouldDrawWithoutBackground, False))
    x = fnum(cell, "replyStartX") + (-dp(6) if bare else -dp(1)) - fnum(cell, "replyNameOffset") + dp(10)
    y = fnum(cell, "replyStartY") + (dp(1) if bare else dp(3))
    if getattr(cell, "needReplyImage", False):
        image = getattr(cell, "replyImageReceiver", None); x += float(image.getImageWidth()) + dp(3) if image is not None else dp(28)
    width = safe(lambda: line_width(layout), 0) or safe(lambda: int(max(1, layout.getWidth())), 0)
    if width <= 0: return None
    left, top = int(x - dp(2)), int(y - dp(1)); return box(left, top, int(x + width + dp(4)), top + max(1, layout.getHeight()) + dp(1))

def reply_fwd_bounds(cell):
    if not field(cell, "replyPanelIsForward"): return None
    layout = field(cell, "replyTextLayout")
    if not layout: return None
    msg = field(cell, "currentMessageObject"); bare = msg is not None and bool(safe(msg.shouldDrawWithoutBackground, False))
    x = fnum(cell, "replyStartX") + (-dp(6) if bare else -dp(1)) + dp(10)
    y = fnum(cell, "replyStartY") + (dp(1) if bare else dp(3)) - dp(1) + Theme.chat_replyNamePaint.getTextSize() + dp(5)
    width = safe(lambda: line_width(layout), 0) or safe(lambda: int(max(1, layout.getWidth())), 0)
    if width <= 0: return None
    return box(x - dp(2), y - dp(1), x + width + dp(4), y + max(1, layout.getHeight()) + dp(1))

def reply_image_bounds(cell):
    if not field(cell, "needReplyImage"): return None
    return receiver_bounds(field(cell, "replyImageReceiver"))

def reply_text_origin(cell, msg, inset):
    pad_top = safe(cell.getPaddingTop, 0) or 0; bare = msg is not None and bool(safe(msg.shouldDrawWithoutBackground, False))
    ox_base = -dp(6) if bare else -dp(1); oy_base = dp(1) if bare else dp(3); left = fnum(cell, "replyStartX") + dp(10) + ox_base
    top = (fnum(cell, "replyStartY") + oy_base - dp(1) + float(Theme.chat_replyNamePaint.getTextSize()) + dp(5) + inset + pad_top)
    is_quote = bool(field(cell, "isReplyQuote")); need_img = bool(field(cell, "needReplyImage"))
    if is_quote and need_img: left -= dp(2)
    if need_img and (not is_quote or bool(field(cell, "replyTextRTL"))):
        img_rec = field(cell, "replyImageReceiver"); img_w = float(safe(img_rec.getImageWidth, 0) or 0) if img_rec is not None else 0.0
        if img_w <= 0:
            img_w = float(dp(3 if is_quote else 7) + Theme.chat_replyNamePaint.getTextSize() + Theme.chat_replyTextPaint.getTextSize())
        left += img_w + dp(3)
    if bool(field(cell, "isReplyTaskOrPollOption")): left += dp(16)
    layout = field(cell, "replyTextLayout"); rtl_off = int(field(cell, "replyTextOffset") or 0)
    if bool(field(cell, "replyTextRTL")) and rtl_off > 0 and layout is not None:
        sel = field(cell, "replySelectorRect")
        if sel is not None and float(getattr(sel, "right", 0) or 0) > 0: left = float(sel.right) - dp(8) - float(layout.getWidth())
    return float(left), float(top)

def forward_origin(cell):
    msg = field(cell, "currentMessageObject")
    if not field(cell, "drawForwardedName") and not (msg is not None and msg.type == MessageObject.TYPE_STORY): return None
    layouts = field(cell, "forwardedNameLayout")
    if not layouts or layouts[0] is None or len(layouts) < 2 or layouts[1] is None: return None
    if field(cell, "replyNameLayout") is None:
        x = fnum(cell, "forwardNameX") - (dp(7) if msg is not None and msg.type == MessageObject.TYPE_EMOJIS else 0)
    else:
        bg_left = float(cell.getBackgroundDrawableLeft()); extra = safe(lambda: float(call_private(cell, "getExtraTextX")), 0.0) or 0.0
        outgoing = msg is not None and bool(msg.isOutOwner())
        media_or_pinned = bool(field(cell, "mediaBackground")) or bool(field(cell, "drawPinnedBottom"))
        if not field(cell, "isSideMenued") and msg is not None and (msg.type == MessageObject.TYPE_ROUND_VIDEO or msg.isAnyKindOfSticker()):
            if msg.type == MessageObject.TYPE_EMOJIS: x = bg_left + dp(11 if outgoing or media_or_pinned else 17) + extra - dp(7)
            else: x = float(dp(23)) if outgoing else float(bg_left + cell.getBackgroundDrawableRight() + dp(17))
        else: x = bg_left + dp(10 if outgoing or media_or_pinned else 16) + extra
    return x, fnum(cell, "forwardNameY"), fnum(cell, "forwardHeight"), layouts

def forward_bounds(cell):
    origin = forward_origin(cell)
    if origin is None: return None
    fx, fy, fh, layouts = origin; offsets = field(cell, "forwardNameOffsetX")
    ox = float(offsets[1]) if offsets is not None and len(offsets) > 1 else 0.0; x1, y1 = fx - ox, fy + fh / 2.0 + dp(1.33)
    width = safe(lambda: line_width(layouts[1]), 0) or int(fnum(cell, "forwardedNameWidth")); height = max(1, layouts[1].getHeight())
    if width <= 0: return None
    return box(x1 - dp(2), y1 - dp(1), x1 + width + dp(4), y1 + height + dp(1))

def forward_avatar_bounds(cell):
    origin = forward_origin(cell)
    if origin is None: return None
    if field(cell, "currentForwardUser") is None and field(cell, "currentForwardChannel") is None: return None
    fx, fy, fh, layouts = origin; offsets = field(cell, "forwardNameOffsetX")
    ox = float(offsets[1]) if offsets is not None and len(offsets) > 1 else 0.0; x1, y1 = fx - ox, fy + fh / 2.0 + dp(1.33)
    size = max(dp(12), int(round(1.23 * layouts[1].getPaint().getTextSize())))
    return box(x1 - dp(1), y1 - dp(1), x1 + size + dp(1), y1 + size + dp(1))

def via_bounds(cell):
    width = fnum(cell, "viaWidth")
    if width <= 0 or field(cell, "drawForwardedName"): return None
    has_av = bool(field(cell, "drawNameAvatar")); x = fnum(cell, "nameX") + (dp(32.33) if has_av else 0) + fnum(cell, "viaNameWidth")
    y = fnum(cell, "nameY") + ((dp(-2.33) if field(cell, "adminLayout") is not None else dp(5)) if has_av else 0)
    return box(x - dp(2), y - dp(2), x + width + dp(2), y + dp(20))

def block_offset(block, blocks, cell):
    for getter in (lambda: block.textYOffset(blocks, cell.transitionParams), lambda: block.textYOffset(blocks), lambda: block.textYOffset):
        value = safe(lambda: float(getter()))
        if value is not None: return value
    return 0.0

def msg_key(msg):
    owner = getattr(msg, "messageOwner", None)
    return (int(safe(msg.getId, 0) or 0), bool(getattr(msg, "isDateObject", False)),
            int(getattr(owner, "date", 0) or 0) if owner is not None else 0)

def merge_ranges(ranges):
    ordered = sorted((int(s), int(e)) for s, e in ranges if e > s)
    if not ordered: return []
    merged = [ordered[0]]
    for start, end in ordered[1:]:
        prev_s, prev_e = merged[-1]
        if start <= prev_e: merged[-1] = (prev_s, max(prev_e, end))
        else: merged.append((start, end))
    return merged

def word_bounds(text, idx):
    length = len(text)
    if length <= 0: return 0, 0
    idx = max(0, min(length - 1, idx))
    if text[idx].isspace():
        start = idx
        while start < length and text[start].isspace(): start += 1
        if start < length: idx = start
        else:
            while idx > 0 and text[idx].isspace(): idx -= 1
    if text[idx].isspace(): return idx, min(length, idx + 1)
    start = end = idx
    while start > 0 and not text[start - 1].isspace(): start -= 1
    while end < length and not text[end].isspace(): end += 1
    return start, max(start + 1, end)

def has_capture_permission(context):
    if Build.VERSION.SDK_INT < 34 or ScreenCaptureCallback is None: return False
    return safe(lambda: context.checkSelfPermission("android.permission.DETECT_SCREEN_CAPTURE") == PackageManager.PERMISSION_GRANTED, False)

def has_media_permission(context):
    if Build.VERSION.SDK_INT < 23: return True
    if Build.VERSION.SDK_INT >= 33:
        return (safe(lambda: context.checkSelfPermission(Manifest.permission.READ_MEDIA_IMAGES) == PackageManager.PERMISSION_GRANTED, False)
                or safe(lambda: context.checkSelfPermission(Manifest.permission.READ_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED, False))
    return safe(lambda: context.checkSelfPermission(Manifest.permission.READ_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED, False)

def visible_messages(chat):
    list_view = safe(chat.getChatListView)
    if list_view is None: return []
    vis_top = float(getattr(chat, "chatListViewPaddingTop", 0) or list_view.getPaddingTop())
    vis_bottom = float(list_view.getHeight() - list_view.getPaddingBottom())
    if vis_bottom <= vis_top: vis_top, vis_bottom = 0.0, float(max(1, list_view.getHeight()))
    rows = []
    for index in range(list_view.getChildCount()):
        child = list_view.getChildAt(index)
        if not isinstance(child, (ChatMessageCell, ChatActionCell)): continue
        top = float(child.getTop()) + float(child.getTranslationY())
        bottom = float(child.getBottom()) + float(child.getTranslationY()); height = max(1.0, bottom - top)
        overlap = min(bottom, vis_bottom) - max(top, vis_top)
        if overlap < min(float(dp(12)), height * 0.2): continue
        msg = safe(child.getMessageObject)
        if msg is None: continue
        group = safe(child.getCurrentMessagesGroup) if isinstance(child, ChatMessageCell) else None
        items = getattr(group, "messages", None) if group is not None else None
        if items is not None and items.size() > 1:
            g_msgs = [items.get(i) for i in range(items.size())]; g_msgs.sort(key=lambda m: safe(m.getId, 0) or 0)
            for offset, g_msg in enumerate(g_msgs): rows.append((top, offset, g_msg))
        else: rows.append((top, 0, msg))
    rows.sort(key=lambda item: (item[0], item[1])); seen, result = set(), []
    for _, _, msg in rows:
        key = msg_key(msg)
        if key not in seen: seen.add(key); result.append(msg)
    floating = get_private_field(chat, "floatingDateView")
    if floating is not None and safe(floating.getVisibility, View.GONE) == View.VISIBLE and float(safe(floating.getAlpha, 0.0) or 0.0) > 0.5:
        f_msg = safe(floating.getMessageObject)
        if f_msg is not None:
            f_key = msg_key(f_msg)
            if f_key not in seen and not (result and getattr(result[0], "isDateObject", False)): result.insert(0, f_msg)
    return result

class Redactions:
    def __init__(self, spans=None, hidden_msgs=None, excluded_msgs=None, span_images=None, msg_images=None,
                 text_edits=None, sender_edits=None, reply_edits=None):
        self.spans = {k: list(v) for k, v in (spans or {}).items()}; self.hidden_msgs = set(hidden_msgs or ())
        self.excluded_msgs = set(excluded_msgs or ()); self.span_images = dict(span_images or {})
        self.msg_images = dict(msg_images or {}); self.text_edits = dict(text_edits or {})
        self.sender_edits = dict(sender_edits or {}); self.reply_edits = dict(reply_edits or {})
    def copy(self):
        return Redactions(self.spans, self.hidden_msgs, self.excluded_msgs,
                          self.span_images, self.msg_images, self.text_edits, self.sender_edits, self.reply_edits)
    def same(self, other):
        if other is None: return False
        if self.hidden_msgs != other.hidden_msgs or self.excluded_msgs != other.excluded_msgs: return False
        if self.span_images != other.span_images or self.msg_images != other.msg_images: return False
        edits_a = {k: (v[0], v[1], v[3]) for k, v in self.text_edits.items()}
        edits_b = {k: (v[0], v[1], v[3]) for k, v in other.text_edits.items()}
        if edits_a != edits_b: return False
        rep_a = {k: (v[0], v[2]) for k, v in self.reply_edits.items()}; rep_b = {k: (v[0], v[2]) for k, v in other.reply_edits.items()}
        if rep_a != rep_b: return False
        s_a = {k: (v[0], v[1]) for k, v in self.sender_edits.items()}; s_b = {k: (v[0], v[1]) for k, v in other.sender_edits.items()}
        if s_a != s_b: return False
        keys = {k for k, v in self.spans.items() if v}; other_keys = {k for k, v in other.spans.items() if v}
        if keys != other_keys: return False
        return all(sorted(self.spans[k]) == sorted(other.spans[k]) for k in keys)
    def count(self):
        return (sum(len(v) for v in self.spans.values()) + len(self.hidden_msgs)
                + len(self.excluded_msgs) + len(self.text_edits) + len(self.sender_edits) + len(self.reply_edits))
    def empty(self): return self.count() == 0
    def clear(self):
        self.spans.clear(); self.hidden_msgs.clear(); self.excluded_msgs.clear(); self.span_images.clear()
        self.msg_images.clear(); self.text_edits.clear(); self.sender_edits.clear(); self.reply_edits.clear()
    def drop_key(self, key):
        self.spans.pop(key, None); self.hidden_msgs.discard(key); self.excluded_msgs.discard(key); self.msg_images.pop(key, None)
        self.text_edits.pop(key, None); self.sender_edits.pop(key, None); self.reply_edits.pop(key, None)
        for sk in [k for k in self.span_images if k[0] == key]: self.span_images.pop(sk, None)
    def remap_key(self, old_key, new_key):
        if old_key == new_key: return
        if old_key in self.spans: self.spans[new_key] = self.spans.pop(old_key)
        if old_key in self.hidden_msgs: self.hidden_msgs.discard(old_key); self.hidden_msgs.add(new_key)
        if old_key in self.excluded_msgs: self.excluded_msgs.discard(old_key); self.excluded_msgs.add(new_key)
        if old_key in self.msg_images: self.msg_images[new_key] = self.msg_images.pop(old_key)
        for sk in [k for k in self.span_images if k[0] == old_key]:
            img = self.span_images.pop(sk); self.span_images[(new_key, sk[1], sk[2], sk[3])] = img
        for store in (self.text_edits, self.sender_edits, self.reply_edits):
            if old_key in store: store[new_key] = store.pop(old_key)
    def text_edit(self, key): return self.text_edits.get(key)
    def reply_edit(self, key): return self.reply_edits.get(key)
    def sender_edit(self, key): return self.sender_edits.get(key)
    def set_sender(self, key, kind, peer_id, name="", obj=None): self.sender_edits[key] = (str(kind), int(peer_id), str(name or ""), obj)
    def drop_sender(self, key): return self.sender_edits.pop(key, None) is not None
    def clear_source_spans(self, key, source=None):
        cur = self.spans.get(key)
        if not cur: return
        kept = []
        for src, s, e in cur:
            if source is None or src == source: self.span_images.pop((key, src, s, e), None)
            else: kept.append((src, s, e))
        if kept: self.spans[key] = kept
        else: self.spans.pop(key, None)
    def set_text_edit(self, key, source, text, entities=None, sig=None):
        self.clear_source_spans(key, source); self.text_edits[key] = (source, text, entities, sig)
    def set_reply_edit(self, key, text, entities=None, sig=None):
        self.clear_source_spans(key, "reply"); self.reply_edits[key] = (text, entities, sig)
    def edit_span(self, key, source, start, end, new_fragment, full_text, entities=None, sig=None):
        start, end = int(start), int(end); delta = len(utf16(new_fragment)) - (end - start); cur = self.spans.get(key)
        if cur:
            kept = []
            for src, s, e in cur:
                if src != source: kept.append((src, s, e)); continue
                old_img = self.span_images.pop((key, src, s, e), None)
                if e <= start:
                    kept.append((src, s, e))
                    if old_img: self.span_images[(key, src, s, e)] = old_img
                elif s >= end:
                    ns, ne = s + delta, e + delta
                    if ne > ns:
                        kept.append((src, ns, ne))
                        if old_img: self.span_images[(key, src, ns, ne)] = old_img
                else:
                    if s < start:
                        kept.append((src, s, start))
                        if old_img: self.span_images[(key, src, s, start)] = old_img
                    if e > end:
                        ns, ne = end + delta, e + delta
                        if ne > ns:
                            kept.append((src, ns, ne))
                            if old_img: self.span_images[(key, src, ns, ne)] = old_img
            if kept: self.spans[key] = kept
            else: self.spans.pop(key, None)
        if source == "reply": self.reply_edits[key] = (full_text, entities, sig)
        else: self.text_edits[key] = (source, full_text, entities, sig)
    def drop_text_edit(self, key):
        existed = self.text_edits.pop(key, None) is not None
        if existed:
            for s in ("text", "caption", "action"): self.clear_source_spans(key, s)
        return existed
    def drop_reply_edit(self, key):
        existed = self.reply_edits.pop(key, None) is not None
        if existed: self.clear_source_spans(key, "reply")
        return existed
    def span_image(self, key, source, start, end): return self.span_images.get((key, source, int(start), int(end)))
    def msg_image(self, key): return self.msg_images.get(key)
    def set_msg_image(self, key, img_path):
        self.hidden_msgs.add(key)
        if img_path: self.msg_images[key] = img_path
        else: self.msg_images.pop(key, None)
    def add_span(self, key, source, start, end, img_path=None):
        start, end = int(start), int(end)
        if end <= start: return
        cur = self.spans.get(key, []); other = [(src, s, e) for src, s, e in cur if src != source]; same_img = [(start, end)]
        diff_img = []
        for src, s, e in cur:
            if src != source: continue
            old_img = self.span_images.pop((key, source, s, e), None)
            if old_img == img_path: same_img.append((s, e))
            elif e <= start or s >= end: diff_img.append((s, e, old_img))
            else:
                if s < start: diff_img.append((s, start, old_img))
                if e > end: diff_img.append((end, e, old_img))
        merged_same = [(s, e, img_path) for s, e in merge_ranges(same_img)]
        combined = sorted(diff_img + merged_same, key=lambda item: (item[0], item[1]))
        self.spans[key] = other + [(source, s, e) for s, e, _ in combined]
        for s, e, p in combined:
            if p: self.span_images[(key, source, s, e)] = p
    def drop_span(self, key, source, start, end):
        cur = self.spans.get(key)
        if not cur: return
        kept = []
        for src, s, e in cur:
            if src != source or e <= start or s >= end: kept.append((src, s, e))
            else:
                old_img = self.span_images.pop((key, src, s, e), None)
                if s < start:
                    kept.append((src, s, start))
                    if old_img: self.span_images[(key, src, s, start)] = old_img
                if e > end:
                    kept.append((src, end, e))
                    if old_img: self.span_images[(key, src, end, e)] = old_img
        if kept: self.spans[key] = kept
        else: self.spans.pop(key, None)
    def find_span(self, key, source, pos):
        for src, s, e in self.spans.get(key, ()):
            if src == source and s <= pos < e: return s, e
        return None
    def toggle_hidden(self, key):
        if key in self.hidden_msgs: self.hidden_msgs.discard(key); self.msg_images.pop(key, None); return False
        self.hidden_msgs.add(key); return True
    def toggle_excluded(self, key, total):
        if key in self.excluded_msgs: self.excluded_msgs.discard(key); return False
        if len(self.excluded_msgs) + 1 >= total: return None
        self.excluded_msgs.add(key); return True

def utf16(text):
    if text is None: return ""
    data = str(text).encode("utf-16-le", "surrogatepass")
    return "".join(chr(data[i] | (data[i + 1] << 8)) for i in range(0, len(data), 2))

def from_utf16(text):
    if not text: return ""
    raw = bytearray()
    for ch in text: code = ord(ch); raw.append(code & 0xFF); raw.append((code >> 8) & 0xFF)
    return bytes(raw).decode("utf-16-le", "surrogatepass")

def span_boxes(layout, ranges, ox, oy, pad=None):
    result = []
    if pad is None: pad = dp(1)
    raw = utf16(layout.getText()); length = len(raw)
    if length <= 0: return result
    for start, end in ranges:
        local_start, local_end = max(0, int(start)), min(length, int(end))
        if local_end <= local_start: continue
        for line in range(layout.getLineForOffset(local_start), layout.getLineForOffset(local_end - 1) + 1):
            ls, le = max(0, layout.getLineStart(line)), min(length, layout.getLineEnd(line))
            te = le - 1 if le > ls and raw[le - 1] == "\n" else le; seg_s, seg_e = max(local_start, ls), min(local_end, te)
            if seg_e <= seg_s: continue
            rtl = layout.getParagraphDirection(line) == Layout.DIR_RIGHT_TO_LEFT; x1 = float(layout.getPrimaryHorizontal(seg_s))
            if seg_e >= te: x2 = float(layout.getLineLeft(line) if rtl else layout.getLineRight(line))
            else: x2 = float(layout.getPrimaryHorizontal(seg_e))
            left, right = sorted((x1, x2))
            bounds = box(int(ox + left) - pad, int(oy + layout.getLineTop(line)) - pad,
                         int(ox + right) + pad, int(oy + layout.getLineBottom(line)) + pad)
            if bounds: result.append(bounds)
    return result

def cell_text_blocks(cell, msg, inset):
    result = []; pad_top = cell.getPaddingTop(); reply_layout = field(cell, "replyTextLayout")
    if reply_layout is not None and not bool(field(cell, "replyPanelIsForward")):
        rx, ry = reply_text_origin(cell, msg, inset); result.append(("reply", reply_layout, 0, rx, ry))
    if safe(cell.hasCaptionLayout, False):
        cl = safe(cell.getCaptionLayout); blocks = getattr(cl, "textLayoutBlocks", None) if cl is not None else None
        source = "caption"; bx = fnum(cell, "captionX"); by = fnum(cell, "captionY") + inset + pad_top
        rtl_shift = float(getattr(cl, "textXOffset", 0.0) or 0.0) if cl is not None else 0.0
    else:
        blocks = getattr(msg, "textLayoutBlocks", None); source = "text"; bx = float(getattr(cell, "textX", 0) or 0)
        by = float(getattr(cell, "textY", 0) or 0) + inset + pad_top; rtl_shift = float(getattr(msg, "textXOffset", 0.0) or 0.0)
    if blocks is None: return result
    for index in range(blocks.size()):
        block = blocks.get(index); layout = getattr(block, "textLayout", None)
        if layout is None: continue
        char_off = int(getattr(block, "charactersOffset", 0) or 0); is_quote = bool(getattr(block, "quote", False))
        is_code = bool(getattr(block, "code", False))
        block_rtl = (rtl_shift - (dp(10) if is_quote else 0)) if safe(block.isRtl, False) else 0.0
        code_x = dp(10) if is_code and not is_quote else 0.0; ox = bx - block_rtl + code_x
        oy = by + block_offset(block, blocks, cell) + float(getattr(block, "padTop", 0) or 0)
        result.append((source, layout, char_off, ox, oy))
    return result

def extract_lines(source, layout, char_off, ox, oy):
    lines = []; raw = utf16(layout.getText()); length = len(raw)
    for line in range(layout.getLineCount()):
        ls, le = max(0, layout.getLineStart(line)), min(length, layout.getLineEnd(line))
        te = le - 1 if le > ls and raw[le - 1] == "\n" else le
        if te <= ls: continue
        rtl = layout.getParagraphDirection(line) == Layout.DIR_RIGHT_TO_LEFT
        end_x = float(layout.getLineLeft(line) if rtl else layout.getLineRight(line))
        xs = [ox + float(layout.getPrimaryHorizontal(i)) for i in range(ls, te)]; xs.append(ox + end_x)
        lines.append(LineGeom(source, char_off + ls, char_off + te,
                              oy + float(layout.getLineTop(line)), oy + float(layout.getLineBottom(line)),
                              xs, raw[ls:te]))
    return lines

def geom_span_boxes(lines, source, start, end, pad=None):
    if pad is None: pad = dp(2)
    result = []
    for line in lines:
        if line.source != source: continue
        s, e = max(start, line.start), min(end, line.end)
        if e <= s: continue
        x1, x2 = line.xs[s - line.start], line.xs[e - line.start]; left, right = sorted((x1, x2))
        bounds = box(int(left) - pad, int(line.top) - pad, int(right) + pad, int(line.bottom) + pad)
        if bounds: result.append(bounds)
    return result
_AUTO_WORD_RE = re.compile(r"[0-9A-Za-zА-Яа-яЁё@#_]+(?:['’\-][0-9A-Za-zА-Яа-яЁё]+)*")
_AUTO_STOP_WORDS = frozenset({
    "и", "а", "но", "да", "или", "либо", "что", "чтобы", "чтоб", "как", "когда", "если", "то", "так",
    "же", "ведь", "вот", "ну", "ой", "эй", "ага", "угу", "не", "ни", "бы", "б", "ли", "ль", "ж",
    "в", "во", "на", "с", "со", "к", "ко", "по", "о", "об", "обо", "у", "из", "изо", "от", "ото",
    "за", "до", "при", "про", "без", "безо", "для", "под", "подо", "над", "перед", "через", "между",
    "среди", "около", "вокруг", "после", "я", "ты", "он", "она", "оно", "мы", "вы", "они", "меня",
    "мне", "мной", "тебя", "тебе", "тобой", "его", "её", "ее", "их", "нас", "нам", "вас", "вам",
    "себя", "себе", "свой", "мой", "твой", "наш", "ваш", "этот", "эта", "это", "эти", "тот", "та",
    "те", "весь", "вся", "всё", "все", "сам", "сама", "сами", "кто", "кого", "кому", "кем", "чем",
    "чём", "где", "куда", "откуда", "зачем", "почему", "тут", "там", "здесь", "сейчас", "уже", "еще",
    "ещё", "очень", "просто", "только", "лишь", "даже", "тоже", "также", "можно", "нужно", "надо",
    "есть", "быть", "был", "была", "было", "были", "будет", "будут", "нет",
    "a", "an", "the", "and", "or", "but", "if", "so", "yet", "for", "nor", "in", "on", "at", "to",
    "of", "by", "from", "with", "as", "into", "like", "about", "over", "after", "is", "am", "are",
    "was", "were", "be", "been", "being", "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "can", "may", "might", "i", "me", "my", "you", "your", "he", "him", "his",
    "she", "her", "it", "its", "we", "us", "our", "they", "them", "their", "this", "that", "these",
    "those", "what", "which", "who", "whom", "where", "when", "why", "how", "not", "no", "yes",
    "just", "very", "too", "also",
})
_AUTO_CONTENT_SUFFIXES = (
    "ость", "ение", "ание", "ться", "ется", "ются", "ать", "ять", "ить", "ого", "его",
    "ому", "ему", "ыми", "ими", "ами", "ями", "ная", "ный", "ное", "ные", "ой", "ый",
    "ий", "ая", "яя", "ое", "ее", "ые", "ие",
)

def extract_geom_word_tokens(geoms, red=None):
    tokens = []; sent_id = 0
    for g in geoms:
        if getattr(g, "action", False): continue
        if red is not None and (g.key in red.hidden_msgs or g.key in red.excluded_msgs): continue
        for src in ("text", "caption"):
            s_lines = [l for l in g.lines if l.source == src and l.text]
            if not s_lines: continue
            prev_end = None
            for line in s_lines:
                if prev_end is not None and line.start > prev_end: sent_id += 1
                prev_end = line.end; pos = 0; raw = line.text
                for m in _AUTO_WORD_RE.finditer(raw):
                    gap = raw[pos:m.start()]
                    if any(ch in gap for ch in ".!?…"): sent_id += 1
                    pos = m.end(); word = from_utf16(m.group(0))
                    if not word or not any(ch.isalnum() for ch in word): continue
                    tokens.append((g.key, src, line.start + m.start(), line.start + m.end(), word, sent_id))
                if any(ch in raw[pos:] for ch in ".!?…"): sent_id += 1
            sent_id += 1
    return tokens

def pick_auto_mask_targets(geoms, red=None, mode=0, chaos_step=3, seed=None):
    tokens = extract_geom_word_tokens(geoms, red)
    if not tokens: return []
    rng = random.Random(seed)
    if int(mode or 0) == 1:
        step = max(1, min(20, int(chaos_step or 3))); offset = 0 if (step == 1 or len(tokens) < step) else rng.randrange(step)
        return [(k, src, s, e) for idx, (k, src, s, e, _, _) in enumerate(tokens) if idx % step == offset]
    groups = {}; order = []
    for tok in tokens:
        gkey = (tok[0], tok[1], tok[5])
        if gkey not in groups: groups[gkey] = []; order.append(gkey)
        groups[gkey].append(tok)
    chosen = []
    for gkey in order:
        stoks = groups[gkey]; scored = []
        for idx, tok in enumerate(stoks):
            w = tok[4]
            low = w.lower().strip("#@_")
            if low in _AUTO_STOP_WORDS and len(stoks) > 1: continue
            sc = min(8.0, float(len(low)))
            if idx > 0 and w[:1].isupper(): sc += 3.0
            if w.startswith(("@", "#")) or any(ch.isdigit() for ch in w):
                sc += 2.5
            if any(low.endswith(sfx) for sfx in _AUTO_CONTENT_SUFFIXES): sc += 2.0
            if len(low) <= 2 and not any(ch.isdigit() for ch in w): sc -= 2.5
            sc += rng.random() * 1.2; scored.append((sc, idx, tok))
        if not scored: best_idx = max(range(len(stoks)), key=lambda i: len(stoks[i][4])); chosen.append(stoks[best_idx][:4]); continue
        quota = max(1, min(max(1, len(stoks) // 2), int(round(len(stoks) * 0.36))))
        scored.sort(key=lambda item: item[0], reverse=True); picked_idx = []
        for _, idx, tok in scored:
            if all(abs(idx - pi) > 1 for pi in picked_idx):
                picked_idx.append(idx)
                if len(picked_idx) >= quota: break
        if not picked_idx: picked_idx.append(scored[0][1])
        picked_idx.sort()
        for idx in picked_idx: chosen.append(stoks[idx][:4])
    return chosen
_CATEGORY_TAGS = {
    "мемы": ("shitposting", "hmmm", "blursedimages", "memes"),
    "мем": ("shitposting", "hmmm", "blursedimages", "memes"),
    "прикол": ("shitposting", "hmmm", "blursedimages"),
    "приколы": ("shitposting", "hmmm", "blursedimages"),
    "щитпост": ("shitposting", "whenthe", "okbuddyretard"),
    "shitpost": ("shitposting", "whenthe", "okbuddyretard"),
    "cursed": ("cursedimages", "blursedimages"),
    "blursed": ("blursedimages", "hmmm"),
    "hmmm": ("hmmm", "blursedimages"),
    "реакции": ("reactionpics", "hmmm"),
    "reaction": ("reactionpics", "hmmm"),
    "коты": ("cats", "cat", "kitten"),
    "кот": ("cats", "cat", "kitten"),
    "кошки": ("cats", "cat"),
    "собаки": ("dogs", "dog", "puppy"),
    "собака": ("dogs", "dog"),
    "пёс": ("dogs", "dog"),
    "аниме": ("anime", "neko", "waifu"),
    "машины": ("cars", "car", "auto"),
    "авто": ("cars", "car"),
    "еда": ("food", "pizza", "burger"),
    "игры": ("gaming", "games"),
    "природа": ("nature", "forest", "landscape"),
    "череп": ("skull", "skeleton"),
    "лягушки": ("frog", "frogs"),
}

def _http_get_bytes(url, timeout=6.0):
    req = urllib.request.Request(url, headers={"User-Agent": "ExteraQuotePlugin/2.5 (+https://github.com/exteraSquad)"})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp: return resp.read(8 * 1024 * 1024 + 1)

def _http_get_json(url, timeout=6.0): raw = _http_get_bytes(url, timeout=timeout); return json.loads(raw.decode("utf-8", errors="ignore"))

def _is_direct_image_url(url): u = str(url or "").lower().split("?", 1)[0]; return u.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))
_BAD_POST_WORDS = (
    "tweet", "twitter", "screenshot", "discord", "chat", "text", "comic",
    "wall of text", "caption", "template", "greentext", "4chan", "tumblr",
)

def _clean_post_title(title): low = str(title or "").lower(); return not low or not any(w in low for w in _BAD_POST_WORDS)

def _collect_single_category_urls(q, rng):
    low = q.lower(); mapped = _CATEGORY_TAGS.get(low)
    tags = mapped or tuple(t for t in re.split(r"[\s,]+", low) if t and all(ord(c) < 128 for c in t)); enc = urllib.parse.quote(q)
    providers = []
    if any(k in low for k in ("кот", "кошк", "cat", "kitty")):
        providers.append(lambda: [f"https://cataas.com/cat?t={rng.randint(1, 999999)}" for _ in range(4)])
    if any(k in low for k in ("собак", "пёс", "пес", "dog")):
        providers.append(lambda: list(_http_get_json("https://dog.ceo/api/breeds/image/random/6").get("message") or []))
    if any(k in low for k in ("аниме", "anime", "neko", "тян")):
        providers.append(lambda: [r.get("url") for r in (_http_get_json("https://nekos.best/api/v2/neko?amount=6").get("results") or [])])
    if mapped and any(k in low for k in ("щитпост", "shitpost", "cursed", "blursed", "hmmm", "реакц", "reaction", "мем", "meme", "прикол")):
        for sub in rng.sample(mapped, min(len(mapped), 2)):
            sort_path = rng.choice(("hot.json?limit=25", "top.json?t=week&limit=25", "top.json?t=month&limit=25"))
            providers.append(lambda s=sub: [
                m.get("url") for m in (_http_get_json(f"https://meme-api.com/gimme/{s}/12").get("memes") or [])
                if not m.get("nsfw") and _clean_post_title(m.get("title"))
            ])
            providers.append(lambda s=sub, sp=sort_path: [
                d.get("url_overridden_by_dest") or d.get("url")
                for c in (_http_get_json(f"https://www.reddit.com/r/{s}/{sp}&raw_json=1").get("data", {}).get("children") or [])
                for d in (c.get("data") or {},)
                if not d.get("over_18") and _clean_post_title(d.get("title")) and _is_direct_image_url(d.get("url_overridden_by_dest") or d.get("url"))
            ])
    def _wiki():
        api = ("https://commons.wikimedia.org/w/api.php?action=query&generator=search"
               f"&gsrnamespace=6&gsrsearch={enc}&gsrlimit=15&prop=imageinfo&iiprop=url|mime&iiurlwidth=512&format=json")
        pages = (_http_get_json(api).get("query") or {}).get("pages") or {}; out = []
        for page in pages.values():
            for ii in (page.get("imageinfo") or ()):
                mime = str(ii.get("mime") or "").lower(); u = ii.get("thumburl") or ii.get("url")
                if u and (mime.startswith("image/") or _is_direct_image_url(u)) and "svg" not in mime: out.append(u)
        return out
    def _reddit():
        api = f"https://www.reddit.com/search.json?q={enc}&limit=25&type=link&raw_json=1"
        children = _http_get_json(api).get("data", {}).get("children") or []
        return [
            d.get("url_overridden_by_dest") or d.get("url")
            for c in children for d in (c.get("data") or {},)
            if not d.get("over_18") and _is_direct_image_url(d.get("url_overridden_by_dest") or d.get("url"))
        ]
    providers.extend((_reddit, _wiki))
    if tags:
        t_str = urllib.parse.quote(",".join(tags[:3]))
        providers.append(lambda ts=t_str: [f"https://loremflickr.com/480/360/{ts}?lock={rng.randint(1, 99999)}" for _ in range(5)])
    out = []; seen = set()
    for fn in providers:
        got = safe(fn, ())
        for u in (got or ()):
            if u and u not in seen: seen.add(u); out.append(u)
        if len(out) >= 24: break
    rng.shuffle(out); return out

def _collect_web_image_urls(category="", rng=None):
    rng = rng or random.Random(); raw_q = str(category or "").strip(); urls = []; seen = set()
    if not raw_q:
        subs = rng.sample(("shitposting", "hmmm", "blursedimages", "cursedimages", "AnimalsBeingDerps", "cats", "reactionpics"), 3)
        endpoints = []
        for sub in subs:
            sort_path = rng.choice(("hot.json?limit=25", "top.json?t=week&limit=25"))
            endpoints.append(lambda s=sub: [m.get("url") for m in (_http_get_json(f"https://meme-api.com/gimme/{s}/10").get("memes") or [])
                                            if not m.get("nsfw") and m.get("url")])
            endpoints.append(lambda s=sub, sp=sort_path: [
                c.get("data", {}).get("url_overridden_by_dest") or c.get("data", {}).get("url")
                for c in (_http_get_json(f"https://www.reddit.com/r/{s}/{sp}&raw_json=1").get("data", {}).get("children") or [])
                if not c.get("data", {}).get("over_18")
            ])
        endpoints.extend((
            lambda: [r.get("url") for r in (_http_get_json("https://nekos.best/api/v2/neko?amount=8").get("results") or [])],
            lambda: list(_http_get_json("https://dog.ceo/api/breeds/image/random/8").get("message") or []),
            lambda: [f"https://picsum.photos/seed/{rng.randint(1, 999999)}/480/360" for _ in range(6)],
        ))
        rng.shuffle(endpoints)
        for fn in endpoints:
            got = safe(fn, ())
            for u in (got or ()):
                if u and u not in seen and (_is_direct_image_url(u) or "picsum.photos" in u): seen.add(u); urls.append(u)
            if len(urls) >= 36: break
        return urls
    cats = [c.strip() for c in re.split(r"[,;|]+", raw_q) if c.strip()]; rng.shuffle(cats)
    buckets = [_collect_single_category_urls(c, rng) for c in cats[:6]]; max_len = max((len(b) for b in buckets), default=0)
    for i in range(max_len):
        for b in buckets:
            if i < len(b) and b[i] not in seen: seen.add(b[i]); urls.append(b[i])
        if len(urls) >= 36: break
    return urls

def _is_light_visual_image(raw, ext, filter_text=True, media_filter=0):
    mf = int(media_filter or 0)
    if mf == 1 and ext == "gif": return False
    if mf == 2 and ext != "gif": return False
    if not filter_text: return True
    pil = safe_pil()
    if pil is not None:
        try:
            import io as _io
            with pil.open(_io.BytesIO(raw)) as im:
                w, h = im.size
                if w <= 0 or h <= 0 or min(w, h) < 120 or h > w * (1.45 if ext == "gif" else 1.35): return False
                if ext == "gif": return True
                sm = im.convert("RGB").resize((48, 48), pil.Resampling.NEAREST); px = list(sm.getdata()); n = float(max(1, len(px)))
                white = sum(1 for r, g, b in px if r > 228 and g > 228 and b > 228) / n
                dark = sum(1 for r, g, b in px if r < 120 and g < 120 and b < 120) / n
                near_black = sum(1 for r, g, b in px if r < 32 and g < 32 and b < 32) / n
                bright = sum(1 for r, g, b in px if r > 200 and g > 200 and b > 200) / n
                if (white > 0.62 and dark > 0.025) or (near_black > 0.65 and bright > 0.025): return False
                return True
        except Exception: pass
    opts = safe(lambda: BitmapFactory.Options())
    if opts is not None and safe(lambda: BitmapFactory.decodeByteArray) is not None:
        try:
            opts.inJustDecodeBounds = True; BitmapFactory.decodeByteArray(raw, 0, len(raw), opts)
            w, h = int(opts.outWidth), int(opts.outHeight)
            if w > 0 and h > 0 and (min(w, h) < 120 or h > w * (1.45 if ext == "gif" else 1.35)): return False
            if ext != "gif" and w > 0 and h > 0:
                d_opts = BitmapFactory.Options(); d_opts.inSampleSize = max(1, max(w, h) // 48)
                bmp = BitmapFactory.decodeByteArray(raw, 0, len(raw), d_opts)
                if bmp is not None:
                    try:
                        bw, bh = bmp.getWidth(), bmp.getHeight(); step_x, step_y = max(1, bw // 16), max(1, bh // 16)
                        total = white = dark = near_black = bright = 0
                        for yy in range(0, bh, step_y):
                            for xx in range(0, bw, step_x):
                                col = bmp.getPixel(xx, yy); r, g, b = (col >> 16) & 0xFF, (col >> 8) & 0xFF, col & 0xFF; total += 1
                                if r > 228 and g > 228 and b > 228: white += 1
                                elif r < 120 and g < 120 and b < 120: dark += 1
                                if r < 32 and g < 32 and b < 32: near_black += 1
                                elif r > 200 and g > 200 and b > 200: bright += 1
                        if total and ((white / total) > 0.62 and (dark / total) > 0.025
                                      or (near_black / total) > 0.65 and (bright / total) > 0.025): return False
                    finally: safe(bmp.recycle)
        except Exception: pass
    return True

def _download_valid_web_image(url, cache_dir, filter_text=True, media_filter=0):
    raw = safe(lambda: _http_get_bytes(url, timeout=6.0))
    if not raw or len(raw) < 128 or len(raw) > LOGO_LIMIT: return None
    head = raw[:16]
    if head.lstrip()[:1] in (b"<", b"{"): return None
    ext = None
    if head[:8] == b"\x89PNG\r\n\x1a\n": ext = "png"
    elif head[:3] == b"\xff\xd8\xff": ext = "jpg"
    elif head[:6] in (b"GIF87a", b"GIF89a"): ext = "gif"
    elif head[:4] == b"RIFF" and head[8:12] == b"WEBP": ext = "webp"
    if ext is None or not _is_light_visual_image(raw, ext, filter_text=filter_text, media_filter=media_filter): return None
    os.makedirs(cache_dir, exist_ok=True); digest = hashlib.sha1(raw[:4096]).hexdigest()[:16]
    out_path = os.path.join(cache_dir, f"web_{digest}.{ext}")
    if not os.path.exists(out_path):
        with open(out_path, "wb") as f: f.write(raw)
    return out_path

