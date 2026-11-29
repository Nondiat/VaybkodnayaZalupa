from src.env import (ArrayList, MessageObject, TLRPC, difflib, is_action, jint, math, safe, suppress, warn)
from src.redactions import (from_utf16, msg_key, utf16)

def group_of(msg): return safe(lambda: int(msg.getGroupId()) if msg.hasValidGroupId() else 0, 0)

def make_album(run):
    try:
        group = MessageObject.GroupedMessages(); group.groupId = run[0][0].getGroupId()
        for msg, _, _ in run: group.messages.add(msg)
        group.calculate()
        if group.posArray.size() != len(run) or any(group.getPosition(msg) is None for msg, _, _ in run): return None
        return group
    except Exception as e: warn("album group", e); return None

def album_geometry(group, width):
    result, span, row = [], 0, 0
    for index in range(group.posArray.size()):
        size = group.posArray.get(index).spanSize
        if size <= 0: size = 1000
        if span > 0 and span + size > 1000: row += 1; span = 0
        left = math.ceil(span * width / 1000.0); right = math.ceil(min(1000, span + size) * width / 1000.0)
        result.append((row, left, max(1, right - left))); span += size
    return result
COPY_FIELDS = (
    "id", "from_id", "peer_id", "saved_peer_id", "dialog_id", "date", "out", "unread",
    "mentioned", "silent", "post", "from_scheduled", "edit_date", "edit_hide", "pinned",
    "fwd_from", "via_bot_id", "via_business_bot_id", "reply_to", "post_author",
    "views", "forwards", "replies", "reactions", "effect", "from_rank", "from_boosts_applied",
    "send_state",
)

def plain_message(msg, account, donor=None, fallback=False):
    if is_action(msg): return msg
    owner = msg.messageOwner; media = safe(lambda: MessageObject.getMedia(owner))
    has_media = (msg.type not in (MessageObject.TYPE_TEXT, MessageObject.TYPE_EMOJIS)
                 or (media is not None and not isinstance(media, TLRPC.TL_messageMediaEmpty)))
    if not has_media: return msg
    raw = str(getattr(owner, "message", None) or "")
    if raw.strip(): text, use_entities = raw, True
    elif fallback: tag = str(getattr(msg, "messageText", None) or "").strip() or "Медиа"; text, use_entities = f"[{tag}]", False
    else: return None
    clone = TLRPC.TL_message()
    for name in COPY_FIELDS:
        if hasattr(owner, name) and hasattr(clone, name):
            with suppress(Exception): setattr(clone, name, getattr(owner, name))
    if donor is not None and donor is not msg:
        d_owner = donor.messageOwner
        for name in ("reactions", "replies", "views", "forwards"):
            if not getattr(clone, name, None) and getattr(d_owner, name, None):
                with suppress(Exception): setattr(clone, name, getattr(d_owner, name))
    clone.media = TLRPC.TL_messageMediaEmpty(); clone.message = text; flags = int(owner.flags) & ~TLRPC.MESSAGE_FLAG_HAS_MEDIA
    if donor is not None and donor is not msg and (int(donor.messageOwner.flags) & TLRPC.MESSAGE_FLAG_HAS_VIEWS):
        flags |= TLRPC.MESSAGE_FLAG_HAS_VIEWS
    entities = getattr(owner, "entities", None)
    if use_entities and entities is not None and entities.size() > 0:
        clone.entities = ArrayList(entities); flags |= TLRPC.MESSAGE_FLAG_HAS_ENTITIES
    else: clone.entities = ArrayList(); flags &= ~TLRPC.MESSAGE_FLAG_HAS_ENTITIES
    clone.flags = jint(flags); reply = getattr(msg, "replyMessageObject", None)
    if reply is not None: return MessageObject(account, clone, reply, True, False)
    return MessageObject(account, clone, True, False)
TEXT_COPY_FIELDS = COPY_FIELDS + (
    "media", "flags", "flags2", "grouped_id", "invert_media", "via_bot_name", "reply_markup",
    "attachPath", "params", "local_id", "realId", "random_id", "factcheck", "noforwards", "action",
    "expire_date", "ttl_period", "quick_reply_shortcut_id", "paid_message_stars", "suggested_post",
    "summary_from_language", "restriction_reason", "pollMediaAttachPaths", "replyMessage",
)

def _entity_name(ent): return str(safe(lambda: ent.getClass().getSimpleName(), "") or type(ent).__name__)

def _iter_entities(entities):
    if entities is None: return []
    return [entities.get(i) for i in range(entities.size())] if hasattr(entities, "size") else list(entities)

def clone_entity(ent, offset, length):
    if hasattr(ent, "getClass"):
        cls = ent.getClass(); copy = cls.newInstance()
        for f in cls.getFields():
            with suppress(Exception): f.set(copy, f.get(ent))
    else:
        copy = type(ent)()
        for k, v in getattr(ent, "__dict__", {}).items():
            with suppress(Exception): setattr(copy, k, v)
    copy.offset = jint(offset); copy.length = jint(length); return copy
TL_ENTITY_CLASS = {
    "bold": "TL_messageEntityBold",
    "italic": "TL_messageEntityItalic",
    "underline": "TL_messageEntityUnderline",
    "strike": "TL_messageEntityStrike",
    "code": "TL_messageEntityCode",
    "pre": "TL_messageEntityPre",
    "spoiler": "TL_messageEntitySpoiler",
    "quote": "TL_messageEntityBlockquote",
    "quote_collapsed": "TL_messageEntityBlockquote",
    "text_url": "TL_messageEntityTextUrl",
}
TL_NAME_TO_KIND = {
    "TL_messageEntityBold": "bold",
    "TL_messageEntityItalic": "italic",
    "TL_messageEntityUnderline": "underline",
    "TL_messageEntityStrike": "strike",
    "TL_messageEntityCode": "code",
    "TL_messageEntityPre": "pre",
    "TL_messageEntitySpoiler": "spoiler",
    "TL_messageEntityTextUrl": "text_url",
}

def make_tl_entity(kind, extra, offset, length):
    cls_name = TL_ENTITY_CLASS.get(kind); cls = getattr(TLRPC, cls_name, None) if cls_name else None
    if cls is None: return None
    ent = cls(); ent.offset = jint(offset); ent.length = jint(length)
    if kind == "quote": ent.flags = jint(0); ent.collapsed = False
    elif kind == "quote_collapsed": ent.flags = jint(1); ent.collapsed = True
    elif kind == "pre": ent.language = str(extra or "")
    elif kind == "text_url": ent.url = str(extra or "")
    return ent

def entity_kind_and_extra(ent):
    cname = _entity_name(ent)
    if cname == "TL_messageEntityBlockquote": return ("quote_collapsed" if bool(getattr(ent, "collapsed", False)) else "quote"), None
    kind = TL_NAME_TO_KIND.get(cname)
    if kind == "pre": return kind, str(getattr(ent, "language", "") or "")
    if kind == "text_url": return kind, str(getattr(ent, "url", "") or "")
    return kind, (None if kind else ent)

def entity_signature(entities):
    items = _iter_entities(entities)
    if not items: return ()
    return tuple(
        (
            _entity_name(ent),
            int(getattr(ent, "offset", 0) or 0),
            int(getattr(ent, "length", 0) or 0),
            bool(getattr(ent, "collapsed", False)),
            str(getattr(ent, "url", "") or ""),
            str(getattr(ent, "language", "") or ""),
        )
        for ent in items
    )

def normalize_entities(entities, text_u_len):
    limit = max(0, int(text_u_len)); out = []
    for ent in _iter_entities(entities):
        es = max(0, int(getattr(ent, "offset", 0) or 0)); el = int(getattr(ent, "length", 0) or 0); ee = min(limit, es + el)
        if ee > es: out.append(clone_entity(ent, es, ee - es))
    return out

def inner_entities(entities, start, end):
    s, e = int(start), int(end); out = []
    for ent in _iter_entities(entities):
        es = int(getattr(ent, "offset", 0) or 0); el = int(getattr(ent, "length", 0) or 0)
        if el > 0 and es >= s and (es + el) <= e: out.append(clone_entity(ent, es - s, el))
    return out

def extract_entities_from_spans(span_records, text_u_len):
    limit = max(0, int(text_u_len)); out = []
    for kind, extra, s, e in span_records:
        cs, ce = max(0, int(s)), min(limit, int(e))
        if ce <= cs: continue
        if kind is None:
            if extra is not None: out.append(clone_entity(extra, cs, ce - cs))
        else:
            ent = make_tl_entity(kind, extra, cs, ce - cs)
            if ent is not None: out.append(ent)
    return out, entity_signature(out)

def shift_entities(entities, start, end, repl_len):
    if entities is None: return None, None
    items = [entities.get(i) for i in range(entities.size())] if hasattr(entities, "size") else list(entities)
    if not items: return [], ()
    start, end, repl_len = int(start), int(end), int(repl_len); delta = repl_len - (end - start); out, sig = [], []
    for ent in items:
        es = int(ent.offset); el = int(ent.length); ee = es + el
        if el <= 0: continue
        if ee <= start: ns, nl = es, el
        elif es >= end: ns, nl = es + delta, el
        elif es < start and ee > end: ns, nl = es, el + delta
        elif es < start: ns, nl = es, start - es
        elif ee > end: ns, nl = start + repl_len, ee - end
        else: continue
        if nl > 0 and ns >= 0:
            out.append(clone_entity(ent, ns, nl)); sig.append((str(safe(lambda: ent.getClass().getSimpleName(), "")), ns, nl))
    return out, tuple(sig)

def clone_message_text(msg, account, source, new_text, entities=None):
    owner = getattr(msg, "messageOwner", None)
    if owner is None: return msg
    try:
        if is_action(msg):
            clone = safe(lambda: owner.getClass().newInstance()) or TLRPC.TL_message()
            for name in TEXT_COPY_FIELDS:
                if hasattr(owner, name) and hasattr(clone, name):
                    with suppress(Exception): setattr(clone, name, getattr(owner, name))
            cloned = MessageObject(account, clone, False, False); cloned.contentType = jint(int(msg.contentType))
            cloned.isDateObject = bool(msg.isDateObject); cloned.messageText = str(new_text); return cloned
        clone = TLRPC.TL_message(); reply = getattr(msg, "replyMessageObject", None)
        for name in TEXT_COPY_FIELDS:
            if name == "replyMessage" and reply is not None: continue
            if hasattr(owner, name) and hasattr(clone, name):
                with suppress(Exception): setattr(clone, name, getattr(owner, name))
        clone.message = str(new_text); ent_list = ArrayList()
        if entities:
            for ent in entities: ent_list.add(ent)
        clone.entities = ent_list; flags = int(getattr(owner, "flags", 0) or 0)
        if ent_list.size() > 0: flags |= TLRPC.MESSAGE_FLAG_HAS_ENTITIES
        else: flags &= ~TLRPC.MESSAGE_FLAG_HAS_ENTITIES
        clone.flags = jint(flags)
        cloned = MessageObject(account, clone, reply, True, False) if reply is not None else MessageObject(account, clone, True, False)
        for attr in ("customName", "customReplyName", "customAvatarDrawable"):
            val = getattr(msg, attr, None)
            if val is not None:
                with suppress(Exception): setattr(cloned, attr, val)
        for flag_name in ("forceAvatar", "isSaved", "attachPathExists", "mediaExists"):
            if getattr(msg, flag_name, False):
                with suppress(Exception): setattr(cloned, flag_name, True)
        safe(lambda: cloned.checkMediaExistance(False)); return cloned
    except Exception as e: warn("text edit clone", e); return msg

def msg_source_text_u(msg):
    if msg is None: return "text", "", None
    if is_action(msg): return "action", utf16(getattr(msg, "messageText", None) or ""), None
    owner = getattr(msg, "messageOwner", None); cap = getattr(msg, "caption", None)
    if cap: src = "caption"; disp_u = utf16(cap)
    else: src = "text"; disp_u = utf16(getattr(msg, "messageText", None) or "")
    owner_u = utf16(getattr(owner, "message", None) or "")
    if owner_u == disp_u or not disp_u: return src, owner_u, getattr(owner, "entities", None)
    return src, disp_u, None

def msg_reply_text_state(msg):
    if msg is None or is_action(msg): return "", None, False, False
    owner = getattr(msg, "messageOwner", None); rt = getattr(owner, "reply_to", None) if owner is not None else None
    if rt is not None and (int(getattr(rt, "flags", 0) or 0) & 64) and getattr(rt, "quote_text", None) is not None:
        return utf16(getattr(rt, "quote_text", "") or ""), getattr(rt, "quote_entities", None), True, False
    reply_obj = getattr(msg, "replyMessageObject", None)
    if reply_obj is None: return "", None, False, False
    r_owner = getattr(reply_obj, "messageOwner", None); cap = getattr(reply_obj, "caption", None)
    disp_u = utf16(cap) if cap else utf16(getattr(reply_obj, "messageText", None) or getattr(reply_obj, "messageTextForReply", None) or "")
    owner_u = utf16(getattr(r_owner, "message", None) or "")
    if owner_u and (owner_u == disp_u or not disp_u): return owner_u, getattr(r_owner, "entities", None), False, False
    return disp_u, None, False, False

def find_quote_start_u(text_u, quote_u, quote_off=-1):
    if not text_u or not quote_u: return -1
    if quote_off is None or int(quote_off) < 0: return text_u.find(quote_u)
    qoff = int(quote_off)
    if qoff + len(quote_u) <= len(text_u) and text_u.startswith(quote_u, qoff): return qoff
    nxt = text_u.find(quote_u, qoff); prv = text_u.rfind(quote_u, 0, min(len(text_u), qoff + len(quote_u)))
    if nxt < 0: return prv
    if prv < 0: return nxt
    return nxt if (nxt - qoff) < (qoff - prv) else prv

def map_quote_edit(orig_target_u, new_target_u, orig_quote_u, q_off=-1):
    if not new_target_u: return ""
    norm_orig = (orig_target_u or "").replace("\n", " "); norm_new = new_target_u.replace("\n", " ")
    norm_quote = (orig_quote_u or "").replace("\n", " ")
    if not norm_orig or not norm_quote: return from_utf16(new_target_u)
    qs = find_quote_start_u(norm_orig, norm_quote, q_off)
    if qs < 0: return from_utf16(new_target_u)
    qe = qs + len(norm_quote); sm = difflib.SequenceMatcher(None, norm_orig, norm_new, autojunk=False); ns, ne = None, None
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if i2 <= qs and i1 < qs: continue
        if i1 >= qe and i2 > qe: break
        lo = j1 if i1 >= qs else (j1 + min(j2 - j1, qs - i1) if tag == "equal" else j1)
        hi = j2 if i2 <= qe else (j1 + min(j2 - j1, qe - i1) if tag == "equal" else j2)
        if ns is None: ns = lo
        ne = hi
    if ns is None or ne is None or ne <= ns: ns = min(len(norm_new), qs); ne = min(len(norm_new), max(ns + 1, ns + len(norm_quote)))
    out = from_utf16(norm_new[ns:ne]).strip(); return out or from_utf16(new_target_u)

def reply_peer_dialog_id(peer):
    if peer is None: return 0
    cid = getattr(peer, "channel_id", 0) or 0
    if cid: return -int(cid)
    gid = getattr(peer, "chat_id", 0) or 0
    if gid: return -int(gid)
    uid = getattr(peer, "user_id", 0) or 0
    if uid: return int(uid)
    return 0

def build_quote_reply_index(msgs):
    by_key = {}; by_did_id = {}; by_id = {}
    for m in msgs:
        mk = msg_key(m); by_key[mk] = m; mid = int(safe(m.getId, 0) or 0)
        if mid > 0: did = int(safe(m.getDialogId, 0) or 0); by_did_id[(did, mid)] = mk; by_id.setdefault(mid, mk)
    return by_key, by_did_id, by_id

def find_reply_target_key(msg, quote_index):
    if msg is None or quote_index is None or is_action(msg): return None
    by_key, by_did_id, by_id = quote_index; owner = getattr(msg, "messageOwner", None)
    rt = getattr(owner, "reply_to", None) if owner is not None else None
    r_peer = getattr(rt, "reply_to_peer_id", None) if rt is not None else None; r_did = reply_peer_dialog_id(r_peer)
    m_did = int(safe(msg.getDialogId, 0) or 0); reply_obj = getattr(msg, "replyMessageObject", None)
    if reply_obj is not None:
        rk = msg_key(reply_obj); target = by_key.get(rk)
        if target is not None:
            t_did = int(safe(target.getDialogId, 0) or 0)
            if r_did == 0 or t_did == 0 or t_did == r_did: return rk
    rid = int(getattr(rt, "reply_to_msg_id", 0) or 0) if rt is not None else 0
    if rid > 0:
        expect_did = r_did or m_did
        if expect_did:
            mk = by_did_id.get((expect_did, rid))
            if mk is not None: return mk
        if r_did == 0: return by_id.get(rid)
    return None

def project_spans_to_reply(target_u, target_spans, reply_u, is_quote=False, quote_u="", quote_off=-1):
    norm_target = (target_u or "").replace("\n", " ")
    if not norm_target or not target_spans or not reply_u: return ()
    norm_quote = (quote_u or "").replace("\n", " ") if is_quote else ""
    q_start = find_quote_start_u(norm_target, norm_quote, quote_off) if (is_quote and norm_quote) else (0 if not is_quote else -1)
    if q_start >= 0 and not is_quote:
        probe_len = min(len(reply_u), len(norm_target), 12)
        if probe_len > 0 and reply_u[:probe_len].rstrip("\u2026") != norm_target[:probe_len].rstrip("\u2026"): q_start = -1
    proj = []; rlen = len(reply_u)
    for src, s, e, p_img in target_spans:
        if q_start >= 0:
            rs = max(0, s - q_start); re_ = min(rlen, e - q_start)
            if re_ > rs: proj.append((rs, re_, p_img))
        else:
            frag = norm_target[max(0, s):max(0, e)].strip()
            if len(frag) >= 2:
                idx = reply_u.find(frag)
                if idx >= 0: proj.append((idx, min(rlen, idx + len(frag)), p_img))
    return tuple(proj)

def propagated_reply_masks(mkey, msg, reply_u, redactions, quote_index, img_mode):
    if redactions is None or quote_index is None: return None, ()
    by_key = quote_index[0]; tkey = find_reply_target_key(msg, quote_index)
    if tkey is None or tkey == mkey or tkey in redactions.excluded_msgs: return None, ()
    if tkey in redactions.hidden_msgs: img = redactions.msg_image(tkey) if img_mode == 1 else None; return (True, img), ()
    if mkey in redactions.reply_edits: return None, ()
    target_spans = [
        (src, s, e, redactions.span_image(tkey, src, s, e) if img_mode == 1 else None)
        for src, s, e in redactions.spans.get(tkey, ()) if src in ("text", "caption")
    ]
    if not target_spans or not reply_u: return None, ()
    target_msg = by_key.get(tkey); _, target_u, _ = msg_source_text_u(target_msg)
    rt = getattr(getattr(msg, "messageOwner", None), "reply_to", None)
    is_quote = bool(rt is not None and (int(getattr(rt, "flags", 0) or 0) & 64) and getattr(rt, "quote_text", None) is not None)
    quote_u = utf16(getattr(rt, "quote_text", None) or "") if is_quote else ""
    raw_off = getattr(rt, "quote_offset", None) if rt is not None else None; quote_off = int(raw_off) if raw_off is not None else -1
    return None, project_spans_to_reply(target_u, target_spans, reply_u, is_quote=is_quote, quote_u=quote_u, quote_off=quote_off)
REPLY_HEADER_FIELDS = (
    "flags", "flags2", "reply_to_msg_id", "reply_to_peer_id", "reply_to_top_id",
    "reply_to_scheduled", "forum_topic", "quote", "reply_from", "reply_media",
    "reply_to_random_id", "quote_text", "quote_entities", "quote_offset",
    "todo_item_id", "poll_option", "story_id", "peer", "hide_attribute",
)

def clone_reply_header(rt):
    if rt is None: return None
    cls = safe(rt.getClass); res = safe(lambda: cls.newInstance()) if cls is not None else None
    if res is None: return rt
    for name in REPLY_HEADER_FIELDS:
        if hasattr(rt, name) and hasattr(res, name):
            with suppress(Exception): setattr(res, name, getattr(rt, name))
    return res

def clone_message_reply(msg, account, new_text=None, entities=None, new_reply_obj=None, quote_text_override=None, quote_entities_override=None):
    owner = getattr(msg, "messageOwner", None)
    if owner is None or is_action(msg): return msg
    try:
        clone = TLRPC.TL_message(); orig_reply = getattr(msg, "replyMessageObject", None)
        for name in TEXT_COPY_FIELDS:
            if name == "replyMessage" and orig_reply is not None: continue
            if hasattr(owner, name) and hasattr(clone, name):
                with suppress(Exception): setattr(clone, name, getattr(owner, name))
        if hasattr(owner, "message"): clone.message = owner.message
        rt = clone_reply_header(getattr(owner, "reply_to", None))
        has_quote = rt is not None and (int(getattr(rt, "flags", 0) or 0) & 64) and getattr(rt, "quote_text", None) is not None
        final_reply = new_reply_obj if new_reply_obj is not None else orig_reply
        if quote_text_override is not None and rt is not None:
            rt.quote_text = str(quote_text_override); q_list = ArrayList()
            if quote_entities_override:
                for ent in quote_entities_override: q_list.add(ent)
            rt.quote_entities = q_list; clone.reply_to = rt
        if new_text is not None:
            ent_list = ArrayList()
            if entities:
                for ent in entities: ent_list.add(ent)
            if has_quote and rt is not None: rt.quote_text = str(new_text); rt.quote_entities = ent_list; clone.reply_to = rt
            elif orig_reply is not None and getattr(orig_reply, "messageOwner", None) is not None:
                ro = orig_reply.messageOwner; ro_clone = TLRPC.TL_message()
                for name in TEXT_COPY_FIELDS:
                    if hasattr(ro, name) and hasattr(ro_clone, name):
                        with suppress(Exception): setattr(ro_clone, name, getattr(ro, name))
                ro_clone.message = str(new_text); ro_clone.entities = ent_list; rflags = int(getattr(ro, "flags", 0) or 0)
                if ent_list.size() > 0: rflags |= TLRPC.MESSAGE_FLAG_HAS_ENTITIES
                else: rflags &= ~TLRPC.MESSAGE_FLAG_HAS_ENTITIES
                keep_photo = bool(getattr(orig_reply, "caption", None)) and isinstance(
                    safe(lambda: MessageObject.getMedia(ro)), TLRPC.TL_messageMediaPhoto)
                if not keep_photo: ro_clone.media = TLRPC.TL_messageMediaEmpty(); rflags &= ~TLRPC.MESSAGE_FLAG_HAS_MEDIA
                ro_clone.flags = jint(rflags); wrapped_ro = MessageObject(jint(account), ro_clone, False, False)
                wrapped_ro.messageText = str(new_text)
                wrapped_ro.caption = str(new_text) if keep_photo or getattr(orig_reply, "caption", None) else None
                wrapped_ro.messageTextForReply = None
                for attr in ("customName", "customAvatarDrawable", "forceAvatar", "isSaved"):
                    val = getattr(orig_reply, attr, None)
                    if val is not None:
                        with suppress(Exception): setattr(wrapped_ro, attr, val)
                final_reply = wrapped_ro
                if rt is not None:
                    rt.flags = jint(int(getattr(rt, "flags", 0) or 0) & ~2048)
                    for rname, rval in (("todo_item_id", 0), ("poll_option", None), ("story_id", 0), ("reply_media", None)):
                        if hasattr(rt, rname):
                            with suppress(Exception): setattr(rt, rname, rval)
                    clone.reply_to = rt
        if final_reply is not None and getattr(final_reply, "messageOwner", None) is not None and hasattr(clone, "replyMessage"):
            clone.replyMessage = final_reply.messageOwner
        cloned = MessageObject(jint(account), clone, final_reply, True, False) if final_reply is not None else MessageObject(jint(account), clone, True, False)
        cloned.messageText = getattr(msg, "messageText", None); cloned.caption = getattr(msg, "caption", None)
        for attr in ("customName", "customReplyName", "customAvatarDrawable", "forceAvatar", "isSaved", "attachPathExists", "mediaExists"):
            val = getattr(msg, attr, None)
            if val:
                with suppress(Exception): setattr(cloned, attr, val)
        return cloned
    except Exception as e: warn("reply clone", e); return msg

def apply_text_edits(msgs, redactions, account):
    if redactions is None or not redactions.text_edits: return msgs
    result = []
    for msg in msgs:
        edit = redactions.text_edit(msg_key(msg))
        if edit is not None:
            source, new_text, entities, _ = edit; result.append(clone_message_text(msg, account, source, new_text, entities))
        else: result.append(msg)
    return result

def strip_media(msgs, account):
    kept, fallback_src, index = [], [], 0
    while index < len(msgs):
        gid = group_of(msgs[index]); end = index + 1
        while gid and end < len(msgs) and group_of(msgs[end]) == gid: end += 1
        run = msgs[index:end]; donor = run[0] if gid and len(run) > 1 else None; fallback_src.append((run[0], donor))
        for msg in run:
            converted = safe(lambda: plain_message(msg, account, donor=donor, fallback=False))
            if converted is not None: kept.append(converted)
        index = end
    if kept: return kept
    result = []
    for msg, donor in fallback_src:
        converted = safe(lambda: plain_message(msg, account, donor=donor, fallback=True))
        if converted is not None: result.append(converted)
    return result
