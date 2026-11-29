from src.env import (AUDIO_EXTS, ApplicationLoader, ArrayList, Bitmap, BitmapDrawable, BitmapFactory, ChatMessageCell, FileLoader, ImageLoader, LaunchActivity, MAX_CUSTOM_MEDIA, MediaMetadataRetriever, MessageObject, MessagesController, STICKER_EXTS, SendMessagesHelper, TLRPC, VIDEO_EXTS, _to_int, find_class, get_private_field, image_size, jarray, jbyte, jint, jlong, math, os, random, round_bitmap, safe, suppress, time)
from src.redactions import (utf16)
from src.anim import (AnimCursor, _mmr_frame_at, detect_media_kind)
from src.entities import (clone_message_reply, clone_reply_header, normalize_entities)
from src.peers import (ensure_peer_in_controller, make_peer)

class CustomChatProxy:
    """Lightweight ChatActivity stand-in when Custom Quote is launched outside a chat (e.g. from Settings)."""
    is_custom_chat = True
    def __init__(self, activity, provider, account, cur_user=None):
        self._activity = activity; self._provider = provider; self._account = _to_int(account, 0); self._cur_user = cur_user
        self.sharedResources = None; chat = TLRPC.TL_chat(); chat.id = 0; chat.title = "Кастом цитата"
        self._chat = chat
    def ensure_shared_resources(self):
        if self.sharedResources is not None: return self.sharedResources
        act = self._activity or LaunchActivity.instance or ApplicationLoader.applicationContext
        if act is None: return None
        cls = getattr(ChatMessageCell, "SharedResources", None) or safe(
            lambda: find_class("org.telegram.ui.Cells.ChatMessageCell$SharedResources"))
        if cls is not None:
            for args in ((act, self._provider), (act, None), (act,)):
                sr = safe(lambda a=args: cls(*a))
                if sr is not None: self.sharedResources = sr; return sr
            for ctor in safe(cls.getDeclaredConstructors, ()) or ():
                with suppress(Exception):
                    ctor.setAccessible(True); ptypes = list(ctor.getParameterTypes())
                    if len(ptypes) == 2: self.sharedResources = ctor.newInstance(act, self._provider); return self.sharedResources
                    if len(ptypes) == 1: self.sharedResources = ctor.newInstance(act); return self.sharedResources
        def _from_stack():
            lay = LaunchActivity.instance.getActionBarLayout() if LaunchActivity.instance is not None else None
            stack = lay.getFragmentStack() if lay is not None else None
            if stack is None: return None
            for i in range(stack.size() - 1, -1, -1):
                sr = safe(lambda idx=i: get_private_field(stack.get(idx), "sharedResources"))
                if sr is not None: return sr
            return None
        sr = safe(_from_stack)
        if sr is not None: self.sharedResources = sr
        return self.sharedResources
    def getActionBar(self): return None
    def getParentActivity(self): return self._activity
    def getResourceProvider(self): return self._provider
    def getCurrentAccount(self): return self._account
    def getDialogId(self): return 0
    def getCurrentChat(self): return self._chat
    def getCurrentUser(self): return self._cur_user
    def getMessagesController(self): return safe(lambda: MessagesController.getInstance(jint(self._account)))
    def getContentView(self): return None
    def getChatListView(self): return None
    def getThreadMessage(self): return None
    def getTopicId(self): return 0

class CustomParticipant:
    def __init__(self, uid, kind, peer_id, name, out=False, peer_obj=None, avatar_path=None, profile_id=None):
        self.uid = _to_int(uid, 0); self.kind = kind; self.peer_id = _to_int(peer_id, 0); self.name = str(name or "Участник")
        self.out = bool(out); self.peer_obj = peer_obj; self.avatar_path = avatar_path; self.profile_id = profile_id

class CustomMediaItem:
    def __init__(self, path="", kind="photo", w=0, h=0, duration=0, raw_media=None, attach_path="",
                 file_name="", mime_type="", waveform=None, emoji="", file_size=0):
        self.path = str(path or ""); self.kind = kind; self.w = _to_int(w, 0); self.h = _to_int(h, 0)
        self.duration = _to_int(duration, 0); self.raw_media = raw_media; self.attach_path = str(attach_path or "")
        self.file_name = str(file_name or ""); self.mime_type = str(mime_type or "")
        self.waveform = waveform; self.emoji = str(emoji or ""); self.file_size = _to_int(file_size, 0)

class CustomMsgItem:
    def __init__(self, uid, participant_uid, out=False, text="", date=0, reply_to_uid=None, media=None,
                 entities=None, invert_media=False, ext_reply=None, reply_override=None):
        self.uid = _to_int(uid, 0); self.participant_uid = _to_int(participant_uid, 0); self.out = bool(out)
        self.text = str(text or ""); self.date = _to_int(date, 0) or int(time.time()); self.reply_to_uid = reply_to_uid
        self.media = list(media or [])[:MAX_CUSTOM_MEDIA]; self.entities = list(entities or []); self.invert_media = bool(invert_media)
        self.ext_reply = ext_reply; self.reply_override = reply_override

def generate_voice_waveform(duration_sec=5, seed=0, samples=100):
    """Generate an authentic Telegram 5-bit packed waveform byte array (63 bytes for 100 samples)."""
    rng = random.Random(int(seed) ^ (int(duration_sec) * 2654435761))
    vals = []
    for i in range(samples):
        t = i / float(max(1, samples - 1))
        env = math.sin(math.pi * t) ** 0.45
        wave = 0.5 + 0.5 * math.sin(t * 17.0 + (seed % 7)) * math.cos(t * 7.3)
        raw = int(round((0.18 + 0.82 * env * (0.45 * wave + 0.55 * rng.random())) * 31))
        vals.append(max(2, min(31, raw)))
    total_bits = samples * 5
    out = bytearray((total_bits + 7) // 8)
    for idx, v in enumerate(vals):
        bit_pos = idx * 5
        byte_idx = bit_pos // 8
        bit_off = bit_pos % 8
        out[byte_idx] |= (v << bit_off) & 0xFF
        if bit_off > 3 and byte_idx + 1 < len(out):
            out[byte_idx + 1] |= (v >> (8 - bit_off)) & 0xFF
    return bytes(out)

def make_tg_sticker_media_item(doc, account):
    """Wrap an existing Telegram TLRPC.Document sticker into a CustomMediaItem for native rendering."""
    media = TLRPC.TL_messageMediaDocument()
    media.document = doc
    media.flags = jint(1)
    fpath = ""
    loader = safe(lambda: FileLoader.getInstance(jint(account))) or safe(lambda: FileLoader.getInstance(account))
    if loader is not None:
        for flag in (True, False):
            f = safe(lambda fl=flag: loader.getPathToAttach(doc, fl))
            if f is not None and safe(f.exists, False) and safe(f.length, 0) > 0:
                fpath = str(safe(f.getAbsolutePath, "") or "")
                if fpath: break
    emoji = ""
    w = h = 512
    attrs = getattr(doc, "attributes", None)
    if attrs is not None:
        sz = _to_int(safe(attrs.size, 0), 0)
        for i in range(sz):
            a = safe(lambda idx=i: attrs.get(idx))
            if a is None: continue
            if getattr(a, "alt", None): emoji = str(a.alt)
            if getattr(a, "w", 0) and getattr(a, "h", 0):
                w = _to_int(a.w, 512); h = _to_int(a.h, 512)
    mime = str(getattr(doc, "mime_type", "image/webp") or "image/webp")
    return CustomMediaItem(
        path=fpath, kind="sticker", w=w, h=h, raw_media=media, attach_path=fpath,
        mime_type=mime, emoji=emoji, file_size=_to_int(getattr(doc, "size", 0), 0),
    )

def make_voice_media_item(duration_sec=5, seed=0, path="", file_name="voice.ogg"):
    """Create a CustomMediaItem representing a Telegram voice message for rendering."""
    dur = max(1, min(3600, _to_int(duration_sec, 5)))
    wf = generate_voice_waveform(dur, seed=seed or int(time.time()))
    return CustomMediaItem(
        path=str(path or ""), kind="voice", duration=dur,
        file_name=file_name, mime_type="audio/ogg", waveform=wf,
        file_size=max(4096, dur * 3200),
    )

def make_document_media_item(file_name="document.pdf", file_size=0, path="", mime_type="application/octet-stream"):
    """Create a CustomMediaItem representing a Telegram file/document bubble for rendering."""
    fname = str(file_name or (os.path.basename(path) if path else "document.bin")).strip() or "document.bin"
    fsize = _to_int(file_size, 0)
    if fsize <= 0 and path and os.path.isfile(path):
        fsize = safe(lambda: os.path.getsize(path), 0) or 0
    if fsize <= 0: fsize = 128 * 1024
    return CustomMediaItem(
        path=str(path or ""), kind="document", file_name=fname,
        mime_type=str(mime_type or "application/octet-stream"), file_size=fsize,
    )

def probe_custom_media(path, mime_hint="", force_kind=None):
    """Detect media kind ('photo', 'gif', 'video', 'sticker', 'voice', 'round', 'document') and metadata."""
    low = str(path or "").lower()
    ext = low.rsplit(".", 1)[-1] if "." in low else ""; mh = str(mime_hint or "").lower(); head = b""
    with suppress(Exception):
        with open(path, "rb") as f: head = f.read(16)
    fsize = safe(lambda: os.path.getsize(path), 0) or 0
    fname = os.path.basename(path) if path else ""
    if force_kind in ("sticker", "voice", "round", "document"):
        kind = force_kind
    else:
        is_tgs = head[:2] == b"\x1F\x8B" or ext == "tgs" or mh == "application/x-tgsticker"
        is_webp = (head[:4] == b"RIFF" and head[8:12] == b"WEBP") or ext == "webp" or mh == "image/webp"
        is_gif = head.startswith((b"GIF87a", b"GIF89a")) or ext == "gif" or mh == "image/gif"
        is_audio = mh.startswith("audio/") or ext in AUDIO_EXTS
        is_video = (not is_gif) and (
            mh.startswith("video/") or ext in VIDEO_EXTS
            or (len(head) >= 12 and head[4:8] == b"ftyp")
            or head.startswith(b"\x1a\x45\xdf\xa3")
        )
        if is_tgs or is_webp: kind = "sticker"
        elif is_gif: kind = "gif"
        elif is_audio: kind = "voice"
        elif is_video: kind = "video"
        else: kind = "photo"
    w = h = dur = 0
    if kind in ("video", "round") or (kind == "sticker" and (ext == "webm" or head.startswith(b"\x1a\x45\xdf\xa3"))):
        ret = MediaMetadataRetriever()
        try:
            ret.setDataSource(path)
            w = int(safe(lambda: int(ret.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH)), 0) or 0)
            h = int(safe(lambda: int(ret.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT)), 0) or 0)
            rot = int(safe(lambda: int(ret.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION)), 0) or 0)
            if rot in (90, 270): w, h = h, w
            ms = int(safe(lambda: int(ret.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)), 0) or 0)
            dur = max(1, int(round(ms / 1000.0))) if ms > 0 else 1
        except Exception: pass
        finally: safe(ret.release)
    elif kind == "voice":
        ret = MediaMetadataRetriever()
        try:
            ret.setDataSource(path)
            ms = int(safe(lambda: int(ret.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)), 0) or 0)
            dur = max(1, int(round(ms / 1000.0))) if ms > 0 else 5
        except Exception: dur = 5
        finally: safe(ret.release)
    elif kind != "document":
        w, h = safe(lambda: image_size(path), (0, 0)) or (0, 0)
    if kind == "round":
        w = h = 384; dur = max(1, dur or 5)
    elif w <= 0 or h <= 0:
        w, h = 512, 512
    wf = generate_voice_waveform(dur or 5, seed=fsize or int(time.time())) if kind == "voice" else None
    eff_mime = mh
    if not eff_mime:
        if kind == "sticker":
            mk = detect_media_kind(path, mh)[0]
            eff_mime = "application/x-tgsticker" if mk == "tgs" else ("video/webm" if mk == "video" else "image/webp")
        elif kind == "voice": eff_mime = "audio/ogg"
        elif kind == "gif": eff_mime = "image/gif"
        elif kind in ("video", "round"): eff_mime = "video/mp4"
        elif kind == "document": eff_mime = "application/octet-stream"
        else: eff_mime = "image/jpeg"
    return CustomMediaItem(
        path, kind, w, h, dur, file_name=fname, mime_type=eff_mime,
        waveform=wf, emoji=("😀" if kind == "sticker" else ""), file_size=fsize,
    )

def extract_custom_media_thumb(path, kind):
    if not path or not os.path.isfile(path): return None
    mk = detect_media_kind(path)[0]
    if mk == "tgs" or (kind == "sticker" and mk in ("tgs", "video")):
        cur = safe(lambda: AnimCursor(path, max_side=512))
        if cur is not None:
            try:
                bmp = cur.frame_at(0, clamp=True)
                if bmp is not None and not safe(bmp.isRecycled, True):
                    return bmp.copy(Bitmap.Config.ARGB_8888, False)
            except Exception: pass
            finally: safe(cur.close)
    if kind in ("video", "round") or mk == "video":
        ret = MediaMetadataRetriever()
        try:
            ret.setDataSource(path)
            bmp = _mmr_frame_at(ret, 0)
            if bmp is not None: return bmp
        except Exception: pass
        finally: safe(ret.release)
    bmp = safe(lambda: ImageLoader.loadBitmap(path, None, 1280, 1280, True))
    if bmp is not None: return bmp
    return safe(lambda: BitmapFactory.decodeFile(path))

def build_custom_media_obj(item, account):
    if getattr(item, "raw_media", None) is not None:
        return item.raw_media
    if item.kind == "photo":
        photo = safe(lambda: SendMessagesHelper.getInstance(jint(account)).generatePhotoSizes(item.path, None))
        if photo is not None and (isinstance(photo, TLRPC.TL_messageMediaPhoto) or hasattr(photo, "photo")): return photo
        if photo is None:
            photo = TLRPC.TL_photo(); photo.id = 0; photo.date = int(time.time())
            bmp = safe(lambda: ImageLoader.loadBitmap(item.path, None, 1280, 1280, True))
            if bmp is not None:
                try:
                    sz = ImageLoader.scaleAndSaveImage(bmp, 1280.0, 1280.0, 87, False)
                    if sz is not None:
                        if not getattr(sz, "w", 0): sz.w = jint(max(1, item.w))
                        if not getattr(sz, "h", 0): sz.h = jint(max(1, item.h))
                        photo.sizes.add(sz)
                finally: safe(bmp.recycle)
        if hasattr(photo, "sizes") and safe(lambda: photo.sizes.size(), 0) == 0:
            sz_cls = getattr(TLRPC, "TL_photoSize", None)
            if sz_cls is not None:
                sz = sz_cls(); sz.type = "y"; sz.w = jint(max(1, item.w)); sz.h = jint(max(1, item.h))
                with suppress(Exception): photo.sizes.add(sz)
        media = TLRPC.TL_messageMediaPhoto(); media.photo = photo; media.flags |= 1; return media
    media = TLRPC.TL_messageMediaDocument(); doc = TLRPC.TL_document(); doc.id = 0; doc.access_hash = 0
    doc.file_reference = jarray(jbyte)(b""); doc.date = int(time.time()); doc.dc_id = 0
    fsize = item.file_size or (safe(lambda: os.path.getsize(item.path), 0) if item.path else 0) or 0
    doc.size = jlong(fsize) if hasattr(TLRPC, "TL_document") else fsize
    if item.kind == "sticker":
        mk = detect_media_kind(item.path, item.mime_type)[0] if (item.path and os.path.isfile(item.path)) else "image"
        is_tgs = (mk == "tgs" or item.mime_type == "application/x-tgsticker")
        is_webm = (mk == "video" or item.mime_type == "video/webm")
        doc.mime_type = "application/x-tgsticker" if is_tgs else ("video/webm" if is_webm else "image/webp")
        fname = TLRPC.TL_documentAttributeFilename()
        fname.file_name = item.file_name or ("sticker.tgs" if is_tgs else ("sticker.webm" if is_webm else "sticker.webp"))
        doc.attributes.add(fname)
        st_attr_cls = getattr(TLRPC, "TL_documentAttributeSticker", None)
        if st_attr_cls is not None:
            st_attr = st_attr_cls(); st_attr.alt = item.emoji or "😀"
            empty_set_cls = getattr(TLRPC, "TL_inputStickerSetEmpty", None)
            if empty_set_cls is not None: st_attr.stickerset = empty_set_cls()
            doc.attributes.add(st_attr)
        if is_webm:
            vattr = TLRPC.TL_documentAttributeVideo(); vattr.w = jint(max(1, item.w or 512))
            vattr.h = jint(max(1, item.h or 512)); vattr.duration = float(max(1, item.duration or 3))
            doc.attributes.add(vattr)
        else:
            sz_attr_cls = getattr(TLRPC, "TL_documentAttributeImageSize", None)
            if sz_attr_cls is not None:
                sz_attr = sz_attr_cls(); sz_attr.w = jint(max(1, item.w or 512)); sz_attr.h = jint(max(1, item.h or 512))
                doc.attributes.add(sz_attr)
        thumb_bmp = extract_custom_media_thumb(item.path, "sticker") if item.path else None
        if thumb_bmp is not None:
            try:
                thumb = ImageLoader.scaleAndSaveImage(thumb_bmp, 512.0, 512.0, 87, False)
                if thumb is not None: doc.thumbs.add(thumb); doc.flags |= 1
            finally: safe(thumb_bmp.recycle)
        media.document = doc; media.flags |= 1; return media
    if item.kind == "voice":
        doc.mime_type = item.mime_type or "audio/ogg"
        if not fsize: doc.size = jlong(max(4096, max(1, item.duration) * 3200))
        a_cls = getattr(TLRPC, "TL_documentAttributeAudio", None)
        if a_cls is not None:
            aattr = a_cls(); aattr.voice = True; aattr.duration = float(max(1, item.duration or 5))
            wf = item.waveform or generate_voice_waveform(max(1, item.duration or 5))
            aattr.waveform = jarray(jbyte)(wf)
            aattr.flags = jint(int(getattr(aattr, "flags", 0) or 0) | 1024 | 4)
            doc.attributes.add(aattr)
        media.document = doc; media.flags |= 1; return media
    if item.kind == "round":
        doc.mime_type = "video/mp4"
        fname = TLRPC.TL_documentAttributeFilename(); fname.file_name = item.file_name or "round.mp4"
        doc.attributes.add(fname)
        vattr = TLRPC.TL_documentAttributeVideo(); vattr.round_message = True
        vattr.w = jint(max(240, item.w or 384)); vattr.h = jint(max(240, item.h or 384))
        vattr.duration = float(max(1, item.duration or 5)); vattr.supports_streaming = True
        vattr.flags = jint(int(getattr(vattr, "flags", 0) or 0) | 1)
        doc.attributes.add(vattr)
        thumb_bmp = extract_custom_media_thumb(item.path, "round") if item.path else None
        if thumb_bmp is not None:
            try:
                thumb = ImageLoader.scaleAndSaveImage(thumb_bmp, 384.0, 384.0, 87, False)
                if thumb is not None: doc.thumbs.add(thumb); doc.flags |= 1
            finally: safe(thumb_bmp.recycle)
        media.document = doc; media.flags |= 1; return media
    if item.kind == "document":
        doc.mime_type = item.mime_type or "application/octet-stream"
        if not fsize: doc.size = jlong(128 * 1024)
        fname = TLRPC.TL_documentAttributeFilename()
        fname.file_name = item.file_name or (os.path.basename(item.path) if item.path else "file.bin")
        doc.attributes.add(fname)
        media.document = doc; media.flags |= 1; return media
    doc.mime_type = "image/gif" if item.kind == "gif" else "video/mp4"
    fname = TLRPC.TL_documentAttributeFilename(); fname.file_name = item.file_name or os.path.basename(item.path)
    doc.attributes.add(fname); vattr = TLRPC.TL_documentAttributeVideo(); vattr.w = jint(max(1, item.w))
    vattr.h = jint(max(1, item.h)); vattr.duration = float(max(1, item.duration)) if item.kind == "video" else 1.0
    vattr.supports_streaming = True; doc.attributes.add(vattr)
    if item.kind == "gif": doc.attributes.add(TLRPC.TL_documentAttributeAnimated())
    thumb_bmp = extract_custom_media_thumb(item.path, item.kind)
    if thumb_bmp is not None:
        try:
            thumb = ImageLoader.scaleAndSaveImage(thumb_bmp, 1280.0, 1280.0, 87, False)
            if thumb is not None: doc.thumbs.add(thumb); doc.flags |= 1
        finally: safe(thumb_bmp.recycle)
    media.document = doc; media.flags |= 1; return media

def _custom_avatar_drawable(path, cache):
    if not path or not os.path.isfile(path): return None
    if path in cache: return cache[path]
    bmp = safe(lambda: ImageLoader.loadBitmap(path, None, 160, 160, True))
    if bmp is None: return None
    try:
        side = min(bmp.getWidth(), bmp.getHeight())
        if side <= 0: return None
        cropped = Bitmap.createBitmap(bmp, (bmp.getWidth() - side) // 2, (bmp.getHeight() - side) // 2, side, side)
        rounded_bmp = round_bitmap(cropped, side // 2)
        if cropped is not bmp: safe(cropped.recycle)
        ctx = ApplicationLoader.applicationContext
        dr = BitmapDrawable(ctx.getResources(), rounded_bmp) if ctx is not None else BitmapDrawable(rounded_bmp); cache[path] = dr
        return dr
    finally: safe(bmp.recycle)

def build_custom_messages(items, participants, account, dialog_id=0, avatar_cache=None):
    """Convert CustomMsgItem list into Telegram MessageObject list compatible with Renderer, RedactPane & Sheet."""
    by_uid = {p.uid: p for p in participants}
    for p in participants: ensure_peer_in_controller(account, p.kind, p.peer_id, p.name, p.peer_obj)
    cache = avatar_cache if avatar_cache is not None else {}; result = []; uid_to_mo = {}; d_id = _to_int(dialog_id, 0)
    if d_id:
        d_peer = safe(lambda: MessagesController.getInstance(jint(account)).getPeer(d_id)) or (
            make_peer("chat", abs(d_id)) if d_id < 0 else make_peer("user", d_id)
        )
        eff_did = d_id
    else: d_peer = make_peer("chat", 999999); eff_did = -999999
    def _same_custom(a_it, b_it):
        a_p = by_uid.get(a_it.participant_uid) or (participants[0] if participants else None)
        b_p = by_uid.get(b_it.participant_uid) or (participants[0] if participants else None)
        return (
            a_p is not None and b_p is not None
            and a_p.peer_id == b_p.peer_id
            and bool(a_it.out) == bool(b_it.out)
            and abs(int(a_it.date) - int(b_it.date)) < 300
        )
    items_by_uid = {it.uid: it for it in items}
    def _build_single_mo(item, idx, m_item, gid, is_top_near, allow_reply=True):
        p = by_uid.get(item.participant_uid)
        if p is None and participants: p = participants[0]
        if p is None: return None
        from_peer = make_peer(p.kind, p.peer_id); av_dr = _custom_avatar_drawable(p.avatar_path, cache) if p.avatar_path else None
        is_captionless = (m_item is not None and m_item.kind in ("sticker", "round"))
        eff_text = "" if is_captionless else (item.text if idx == 0 else "")
        tl = TLRPC.TL_message(); tl.id = jint(100000 + int(item.uid) * 20 + idx); tl.date = jint(item.date); tl.out = bool(item.out)
        tl.from_id = from_peer; tl.peer_id = d_peer; tl.dialog_id = jlong(eff_did); tl.message = eff_text
        tl.entities = ArrayList(); flags = int(getattr(TLRPC, "MESSAGE_FLAG_HAS_FROM_ID", 256))
        ents = normalize_entities(item.entities, len(utf16(eff_text))) if (idx == 0 and eff_text and item.entities) else []
        for ent in ents: tl.entities.add(ent)
        if ents: flags |= int(getattr(TLRPC, "MESSAGE_FLAG_HAS_ENTITIES", 128))
        if gid: tl.grouped_id = jlong(gid); flags |= int(getattr(TLRPC, "MESSAGE_FLAG_HAS_GROUPED_ID", 131072))
        if m_item is not None:
            if getattr(m_item, "raw_media", None) is not None:
                tl.media = m_item.raw_media; eff_ap = m_item.attach_path or m_item.path
                if eff_ap: tl.attachPath = eff_ap
            else:
                tl.media = build_custom_media_obj(m_item, account)
                if m_item.path: tl.attachPath = m_item.path
            flags |= int(getattr(TLRPC, "MESSAGE_FLAG_HAS_MEDIA", 512))
            if item.invert_media and eff_text.strip() and m_item.kind in ("photo", "video", "gif"):
                tl.invert_media = True
                if hasattr(TLRPC, "MESSAGE_FLAG_INVERT_MEDIA"): flags |= int(getattr(TLRPC, "MESSAGE_FLAG_INVERT_MEDIA"))
        else: tl.media = TLRPC.TL_messageMediaEmpty()
        reply_mo = None
        if allow_reply and idx == 0:
            if item.reply_to_uid is not None:
                reply_mo = uid_to_mo.get(item.reply_to_uid)
                if reply_mo is None:
                    t_it = items_by_uid.get(item.reply_to_uid)
                    if t_it is not None:
                        t_m = t_it.media[0] if t_it.media else None
                        reply_mo = _build_single_mo(t_it, 0, t_m, 0, False, allow_reply=False)
                if reply_mo is not None:
                    ext_rt = item.ext_reply[0] if (item.ext_reply and item.ext_reply[0] is not None) else None
                    is_q = bool(ext_rt is not None and (int(getattr(ext_rt, "flags", 0) or 0) & 64)
                                and getattr(ext_rt, "quote_text", None) is not None)
                    rt = clone_reply_header(ext_rt) if is_q else TLRPC.TL_messageReplyHeader()
                    rt.reply_to_msg_id = jint(reply_mo.getId())
                    rt.flags = jint((int(getattr(rt, "flags", 0) or 0) | 16) if is_q else 16); tl.reply_to = rt
                    if hasattr(tl, "replyMessage"): tl.replyMessage = reply_mo.messageOwner
                    flags |= int(getattr(TLRPC, "MESSAGE_FLAG_REPLY", 8))
            elif item.ext_reply is not None:
                ext_rt, ext_rmo = item.ext_reply
                if ext_rt is not None: tl.reply_to = clone_reply_header(ext_rt); flags |= int(getattr(TLRPC, "MESSAGE_FLAG_REPLY", 8))
                if ext_rmo is not None:
                    if tl.reply_to is None:
                        rt = TLRPC.TL_messageReplyHeader(); rt.reply_to_msg_id = jint(ext_rmo.getId()); rt.flags = jint(16)
                        tl.reply_to = rt; flags |= int(getattr(TLRPC, "MESSAGE_FLAG_REPLY", 8))
                    if getattr(ext_rmo, "messageOwner", None) is not None and hasattr(tl, "replyMessage"):
                        tl.replyMessage = ext_rmo.messageOwner
                reply_mo = ext_rmo
        tl.flags = jint(flags)
        if reply_mo is not None and idx == 0: mo = MessageObject(jint(account), tl, reply_mo, True, False)
        else: mo = MessageObject(jint(account), tl, True, False)
        if p.peer_obj is None and p.name and p.name.strip() and not is_top_near and idx == 0:
            with suppress(Exception): mo.customName = p.name
        else:
            with suppress(Exception): mo.customName = None
        if av_dr is not None:
            with suppress(Exception): mo.customAvatarDrawable = av_dr
        if m_item is not None:
            if getattr(m_item, "raw_media", None) is None:
                with suppress(Exception): mo.attachPathExists = True; mo.mediaExists = True
            elif m_item.path and os.path.isfile(m_item.path):
                with suppress(Exception): mo.attachPathExists = True; mo.mediaExists = True
            safe(lambda m=mo: m.generateThumbs(False)); safe(lambda m=mo: m.checkMediaExistance(False))
        if allow_reply and idx == 0 and item.reply_override is not None and (reply_mo is not None or tl.reply_to is not None):
            r_txt, r_ents, _ = item.reply_override; mo = clone_message_reply(mo, account, new_text=r_txt, entities=r_ents)
        return mo
    for k_idx, item in enumerate(items):
        is_top_near = (k_idx > 0 and _same_custom(items[k_idx - 1], item)); media_list = list(item.media[:MAX_CUSTOM_MEDIA])
        can_group = len(media_list) > 1 and all(m.kind in ("photo", "video", "gif") for m in media_list)
        gid = (9000000 + int(item.uid)) if can_group else 0
        slots = media_list if media_list else [None]; first_mo = None
        for idx, m_item in enumerate(slots):
            mo = _build_single_mo(item, idx, m_item, gid, is_top_near, allow_reply=True)
            if mo is None: continue
            result.append(mo)
            if first_mo is None: first_mo = mo
        if first_mo is not None: uid_to_mo[item.uid] = first_mo
    return result

