from src.env import (AT_MOST, AlertDialogBuilder, AndroidUtilities, ApplicationLoader, BulletinHelper, ButtonWithCounterView, CUSTOM_AVATAR_REQUEST, CUSTOM_DIALOG_AVATAR_REQUEST, CUSTOM_FILE_REQUEST, CUSTOM_MEDIA_REQUEST, CUSTOM_ROUND_REQUEST, CUSTOM_STICKER_REQUEST, Color, EditTextBoldCursor, FileLoader, FrameLayout, Gravity, HorizontalScrollView, ImageLocation, ImageView, InputType, LaunchActivity, LayoutHelper, LinearLayout, MAX_CUSTOM_MEDIA, MediaDataController, MessageObject, MessagesController, OnClickListener, Runnable, ScaleStateListAnimator, ScrollView, TLRPC, TextUtils, Theme, TypedValue, UNSPECIFIED, UserConfig, UserObject, VIDEO_LIMIT, View, ViewGroup, _avatar_widget_classes, _custom_p_color, _focus_edit_dialog, _to_int, alpha, avatar_badge, background, dp, icon_res, is_action, jint, jlong, label, linear, os, plural, pressable, rounded, rounded_radii, run_on_ui_thread, safe, size_text, suppress, tcolor, threading, time, traceback, warn)
from src.proxies import (Dismiss, Hold, LongClick, SimpleTextWatcher)
from src.redactions import (msg_key, utf16)
from src.anim import (detect_media_kind)
from src.entities import (build_quote_reply_index, clone_reply_header, find_reply_target_key, normalize_entities)
from src.peers import (cached_peer, peer_kind_and_id, peer_title, store_peer)
from src.custom_media import (CustomMediaItem, CustomMsgItem, CustomParticipant, _custom_avatar_drawable, build_custom_messages, extract_custom_media_thumb, make_document_media_item, make_tg_sticker_media_item, make_voice_media_item, probe_custom_media)
from src.dialog_chrome import (DialogChromeConfig, GROUP_STATUS_PRESETS, PM_STATUS_PRESETS)
from src.redact_pane import (create_formatted_editor, show_choice_dialog, show_sheet_error, show_sheet_info)

class CustomDialogBuilder:
    """Interactive builder for custom multi-person quote dialogs hosted directly inside Sheet for real-time rendering."""
    def __init__(self, plugin, chat, initial_msgs=None, redactions=None, dialog_mode=False):
        self.plugin = plugin; self.chat = chat
        self.activity = safe(chat.getParentActivity) or LaunchActivity.instance or ApplicationLoader.applicationContext
        if self.activity is None: raise Exception("Нет активного экрана")
        self.provider = safe(chat.getResourceProvider); self.account = _to_int(safe(chat.getCurrentAccount), 0)
        self.dialog_id = _to_int(safe(chat.getDialogId), 0); self.ink = self._color(Theme.key_dialogTextBlack, Color.WHITE)
        self.accent = self._color(Theme.key_featuredStickers_addButton, Color.rgb(0x33, 0x90, 0xEC))
        self.btn_ink = self._color(Theme.key_featuredStickers_buttonText, Color.WHITE)
        self.danger = self._color(Theme.key_text_RedRegular, Color.rgb(0xE5, 0x5B, 0x5B))
        self.surface = alpha(self.ink, 0.06 if AndroidUtilities.isDarkColor(self.ink) else 0.085)
        self.card_fill = alpha(self.ink, 0.04 if AndroidUtilities.isDarkColor(self.ink) else 0.065); self.host_sheet = None
        self.sheet = None; self.panel_root = None; self.participants_row = None; self.msg_scroll = None
        self.msg_list_box = None; self.reply_bar = None; self.reply_label = None; self.strip_bar = None
        self.strip_scroll = None; self.media_strip = None; self.invert_btn = None; self.fmt_btn = None
        self.side_pill = None; self.side_av_holder = None; self.side_btn = None; self.clear_btn = None
        self.attach_badge = None; self.input_box = None; self.redact_btn = None; self.create_btn = None
        self.action_btn = None; self.action_icon = None; self.sticker_btn = None; self._text_watcher = None
        self._action_long_cb = None; self.voice_mode = "voice"
        self.chrome_card = None; self.chrome_pm_btn = None; self.chrome_grp_btn = None
        self.chrome_hdr_av = None; self.chrome_hdr_title = None; self.chrome_hdr_sub = None
        self.chrome_pin_btn = None; self.chrome_draft_btn = None; self.chrome_frame_btn = None
        self.meta_lbl = None; self.avatar_cache = {}; self.thumb_cache = {}; self._avatar_wait_scheduled = set()
        self._next_p_uid = 900000001; self._next_m_uid = 1; self.participants = []; self.messages = []
        self.active_p_uid = None; self.draft_reply_uid = None; self.draft_media = []; self.draft_invert = False
        self.draft_entities = []; self._seed(initial_msgs, redactions=redactions)
        self.dialog_cfg = DialogChromeConfig(enabled=bool(dialog_mode))
        self.dialog_cfg.init_from_chat(chat, self.participants)
        self.dialog_cfg.get_participants = lambda: self.participants
    def _error(self, msg): show_sheet_error(self.sheet, self.provider, msg)
    def _info(self, msg): show_sheet_info(self.sheet, self.provider, msg)
    def _relayout(self):
        for v in (self.media_strip, self.strip_scroll, self.strip_bar, self.panel_root):
            if v is not None: safe(v.requestLayout)
        if self.host_sheet is not None and getattr(self.host_sheet, "main_page", None) is not None:
            safe(self.host_sheet.main_page.requestLayout)
        if self.sheet is not None: safe(lambda: self.sheet.getContainer().requestLayout()); safe(self.sheet.smoothContainerViewLayout)
    def _color(self, key, fallback):
        val = safe(lambda: tcolor(key, self.provider), None)
        if val is None: val = safe(lambda: Theme.getColor(key), None)
        return fallback if val is None else val
    def _clickable(self, view, on_click):
        view.setClickable(True); view.setFocusable(True); view.setOnClickListener(OnClickListener(on_click))
        safe(lambda: ScaleStateListAnimator.apply(view, 0.04, 1.4))
    def attach_sheet(self, host_sheet): self.host_sheet = host_sheet; self.sheet = host_sheet.sheet
    def cleanup(self):
        for bmp in self.thumb_cache.values(): safe(bmp.recycle)
        self.thumb_cache.clear(); self.avatar_cache.clear(); self._avatar_wait_scheduled.clear()
    def _make_drawable_iv(self, ctx, dr):
        iv = ImageView(ctx); iv.setScaleType(ImageView.ScaleType.FIT_CENTER); cs = safe(dr.getConstantState)
        copy_dr = safe(lambda: cs.newDrawable(ctx.getResources())) if cs is not None else None; iv.setImageDrawable(copy_dr or dr)
        iv.setClickable(False); iv.setFocusable(False); return iv
    def _schedule_avatar_poll(self, obj, small_loc):
        pid = abs(_to_int(getattr(obj, "id", 0), 0))
        if not pid or pid in self._avatar_wait_scheduled or small_loc is None: return
        self._avatar_wait_scheduled.add(pid); store_peer(self.account, obj, from_cache=False)
        def poll():
            loader = safe(lambda: FileLoader.getInstance(jint(self.account)))
            if loader is None: return
            for _ in range(15):
                if self.sheet is None or self.host_sheet is None: return
                f = safe(lambda: loader.getPathToAttach(small_loc, True)) or safe(lambda: loader.getPathToAttach(small_loc, False))
                if f is not None and f.exists() and f.length() > 0:
                    run_on_ui_thread(lambda: self.refresh_all() if self.sheet is not None else None); return
                time.sleep(0.2)
        threading.Thread(target=poll, daemon=True).start()
    def _participant_avatar_view(self, p, size_dp=22, font_dp=10.5):
        ctx = self.activity
        if p is None: return avatar_badge(ctx, "?", self.accent, size_dp, font_dp)
        if getattr(p, "avatar_path", None) and os.path.isfile(p.avatar_path):
            dr = _custom_avatar_drawable(p.avatar_path, self.avatar_cache)
            if dr is not None: return self._make_drawable_iv(ctx, dr)
        obj = getattr(p, "peer_obj", None)
        if obj is None and 0 < int(getattr(p, "peer_id", 0) or 0) < 900000000:
            obj = cached_peer(self.account, p.kind, p.peer_id)
            if obj is not None: p.peer_obj = obj
        if obj is not None:
            photo_obj = getattr(obj, "photo", None); small = getattr(photo_obj, "photo_small", None) if photo_obj is not None else None
            if small is not None:
                loader = safe(lambda: FileLoader.getInstance(jint(self.account)))
                if loader is not None:
                    fp = safe(lambda: loader.getPathToAttach(small, True)) or safe(lambda: loader.getPathToAttach(small, False))
                    if fp is not None and fp.exists() and fp.length() > 0:
                        dr = _custom_avatar_drawable(str(fp.getAbsolutePath()), self.avatar_cache)
                        if dr is not None: return self._make_drawable_iv(ctx, dr)
            biv_cls, av_cls = _avatar_widget_classes()
            if biv_cls is not None and av_cls is not None:
                biv = safe(lambda: biv_cls(ctx)); av_dr = safe(av_cls)
                if biv is not None and av_dr is not None:
                    rec = safe(biv.getImageReceiver)
                    if rec is not None: safe(lambda: rec.setCurrentAccount(jint(self.account)))
                    safe(lambda: biv.setRoundRadius(jint(max(1, dp(size_dp) // 2 + 1))))
                    ok_info = safe(lambda: (av_dr.setInfo(jint(self.account), obj), True), False)
                    if not ok_info: ok_info = safe(lambda: (av_dr.setInfo(obj), True), False)
                    if not ok_info: av_dr = safe(lambda: av_cls(obj)) or av_dr
                    if safe(lambda: (biv.setForUserOrChat(obj, av_dr), True), False):
                        biv.setClickable(False); biv.setFocusable(False)
                        if small is not None: self._schedule_avatar_poll(obj, small)
                        return biv
            if small is not None: self._schedule_avatar_poll(obj, small)
        return avatar_badge(ctx, p.name, _custom_p_color(p), size_dp, font_dp)
    def build_messages(self):
        if not self.messages: return []
        return build_custom_messages(self.messages, self.participants, self.account, dialog_id=self.dialog_id, avatar_cache=self.avatar_cache,)
    def notify_changed(self, scroll_end=False, rerender=True):
        if self.host_sheet is not None and rerender: self.host_sheet.on_custom_changed(scroll_end=scroll_end)
        else: self.refresh_all(scroll_end=scroll_end)
    def _item_key(self, item, slot_idx=0, date_override=None):
        return (100000 + int(item.uid) * 20 + int(slot_idx), False, int(item.date if date_override is None else date_override))
    def _item_anim_keys(self, item):
        keys = [self._item_key(item, si) for si in range(max(1, len(item.media)))]; hs = self.host_sheet
        if hs is not None and hs.anim_plan is not None:
            plan_keys = {getattr(s, "slot_key", None) for s in hs.anim_plan.slots if getattr(s, "is_media", False)}
            found = [k for k in keys if k in plan_keys]
            if found: return found
        anim_ks = []
        for si, mi in enumerate(item.media):
            p = getattr(mi, "attach_path", None) or getattr(mi, "path", None)
            is_a = mi.kind in ("video", "gif", "round") or (mi.kind == "sticker" and p and detect_media_kind(p)[0] in ("tgs", "video", "gif"))
            if is_a: anim_ks.append(self._item_key(item, si))
        return anim_ks
    def _drop_item_redactions(self, item):
        hs = self.host_sheet; red = hs.redactions if hs is not None else None; sf = hs.slot_frames if hs is not None else None
        for si in range(max(1, len(item.media))):
            k = self._item_key(item, si)
            if red is not None: red.drop_key(k)
            if sf is not None: sf.pop(k, None)
    def _remap_item_date_keys(self, item, old_date, new_date):
        hs = self.host_sheet; red = hs.redactions if hs is not None else None; sf = hs.slot_frames if hs is not None else None
        if old_date == new_date: return
        for si in range(max(1, len(item.media))):
            ok = self._item_key(item, si, old_date); nk = self._item_key(item, si, new_date)
            if red is not None: red.remap_key(ok, nk)
            if sf is not None and ok in sf: sf[nk] = sf.pop(ok)
    def _resolve_custom_sender(self, kind, pid, name, peer_obj, out=False):
        k = str(kind or "user"); ap = abs(_to_int(pid, 0)); nm = str(name or "").strip()
        if ap > 0:
            found = next((x for x in self.participants if x.kind == k and x.peer_id == ap and bool(x.out) == bool(out)), None,)
            if found is not None:
                if peer_obj is not None and found.peer_obj is None: found.peer_obj = peer_obj
                if nm: found.name = nm
                return found
        p = CustomParticipant(self._next_p_uid, k, ap or self._next_p_uid, nm or "Участник", out=bool(out), peer_obj=peer_obj)
        self._next_p_uid += 1; self.participants.append(p); return p
    def _resolve_peer_participant(self, sid, is_out, me_p, other_p):
        if sid == 0: return me_p if is_out else other_p
        pid = abs(sid); found = next((x for x in self.participants if x.peer_id == pid and bool(x.out) == bool(is_out)), None)
        if found is None: found = next((x for x in self.participants if x.peer_id == pid), None)
        if found is not None: return found
        kind = "user"; obj = None
        if sid > 0: obj = safe(lambda s=sid: MessagesController.getInstance(jint(self.account)).getUser(jlong(s)))
        else:
            obj = safe(lambda s=pid: MessagesController.getInstance(jint(self.account)).getChat(jlong(s)))
            if obj is not None: kind = (peer_kind_and_id(obj) or ("chat", pid))[0]
        name = (peer_title(obj) if obj is not None else "") or (me_p.name if is_out else other_p.name)
        p = CustomParticipant(self._next_p_uid, kind, pid, name, out=is_out, peer_obj=obj); self._next_p_uid += 1
        self.participants.append(p); return p
    def _extract_msg_media(self, rm):
        owner = getattr(rm, "messageOwner", None)
        if owner is None: return None
        raw_m = safe(lambda x=owner: MessageObject.getMedia(x)) or getattr(owner, "media", None)
        has_m = (
            (raw_m is not None and not isinstance(raw_m, TLRPC.TL_messageMediaEmpty))
            or (rm.type not in (MessageObject.TYPE_TEXT, MessageObject.TYPE_EMOJIS))
        )
        attach_p = str(getattr(owner, "attachPath", "") or ""); fpath = ""
        if attach_p and os.path.isfile(attach_p): fpath = attach_p
        else:
            loader = safe(lambda: FileLoader.getInstance(jint(self.account)))
            lp = safe(lambda x=owner: loader.getPathToMessage(x)) if loader is not None else None
            if (lp is None or not lp.exists() or lp.length() <= 0) and loader is not None and raw_m is not None:
                att = getattr(raw_m, "photo", None) or getattr(raw_m, "document", None)
                if att is not None:
                    lp = safe(lambda a=att: loader.getPathToAttach(a, True))
                    if lp is None or not lp.exists() or lp.length() <= 0: lp = safe(lambda a=att: loader.getPathToAttach(a, False))
            if lp is not None and lp.exists() and lp.length() > 0: fpath = str(lp.getAbsolutePath())
        if not has_m: return probe_custom_media(fpath) if fpath else None
        if raw_m is None: return probe_custom_media(fpath) if fpath else None
        if safe(rm.isGif, False): mkind = "gif"
        elif safe(rm.isRoundVideo, False): mkind = "round"
        elif safe(rm.isVideo, False): mkind = "video"
        elif safe(rm.isSticker, False): mkind = "sticker"
        elif safe(rm.isVoice, False) or safe(rm.isMusic, False): mkind = "voice"
        elif getattr(raw_m, "document", None) is not None and not safe(rm.isPhoto, False): mkind = "document"
        else: mkind = "photo"
        return CustomMediaItem(path=fpath, kind=mkind, raw_media=raw_m, attach_path=attach_p or fpath)
    def _seed(self, initial_msgs, redactions=None):
        cur_chat = safe(self.chat.getCurrentChat); cur_user = safe(self.chat.getCurrentUser)
        self_user = safe(lambda: UserConfig.getInstance(jint(self.account)).getCurrentUser())
        self_uid = _to_int(safe(lambda: UserConfig.getInstance(jint(self.account)).getClientUserId(), 0), 0)
        me_name = safe(lambda: UserObject.getUserName(self_user), "") or "Вы"
        me_p = CustomParticipant(self._next_p_uid, "user", self_uid or self._next_p_uid, me_name, out=True, peer_obj=self_user)
        self._next_p_uid += 1; self.participants.append(me_p)
        cur_uid = _to_int(getattr(cur_user, "id", 0), 0) if cur_user is not None else 0
        if cur_user is not None and cur_uid > 0 and cur_uid != self_uid:
            other_name = safe(lambda: peer_title(cur_user), "") or "Собеседник"
            other_p = CustomParticipant(self._next_p_uid, "user", cur_uid, other_name, out=False, peer_obj=cur_user)
        elif cur_chat is not None and _to_int(getattr(cur_chat, "id", 0), 0) > 0:
            ckind, cid = peer_kind_and_id(cur_chat); other_name = safe(lambda: peer_title(cur_chat), "") or "Чат"
            other_p = CustomParticipant(self._next_p_uid, ckind or "chat", cid, other_name, out=False, peer_obj=cur_chat)
        else: other_p = CustomParticipant(self._next_p_uid, "user", self._next_p_uid, "Собеседник", out=False)
        self._next_p_uid += 1; self.participants.append(other_p); self.active_p_uid = other_p.uid
        if not initial_msgs: return
        excl = redactions.excluded_msgs if redactions is not None else ()
        filtered = [m for m in initial_msgs if not (is_action(m) or getattr(m, "messageOwner", None) is None or (excl and msg_key(m) in excl))]
        if not filtered:
            if redactions is not None: redactions.excluded_msgs.clear()
            return
        qidx = build_quote_reply_index(filtered); by_key = qidx[0]; key_to_uid = {}; pending_replies = []
        idx = 0; n = len(filtered)
        while idx < n:
            m = filtered[idx]; gid = _to_int(safe(m.getGroupId, 0), 0); run = [m]; idx += 1
            while gid and idx < n and _to_int(safe(filtered[idx].getGroupId, 0), 0) == gid: run.append(filtered[idx]); idx += 1
            old_k0 = msg_key(m); is_out = bool(safe(m.isOutOwner, False))
            s_edit = redactions.sender_edit(old_k0) if redactions is not None else None
            if s_edit is not None:
                p = self._resolve_custom_sender(s_edit[0], s_edit[1], s_edit[2], s_edit[3], out=is_out)
                redactions.sender_edits.pop(old_k0, None)
            else: sid = _to_int(safe(m.getSenderId, 0), 0); p = self._resolve_peer_participant(sid, is_out, me_p, other_p)
            self.active_p_uid = p.uid
            txt = ""; txt_owner = run[0].messageOwner; media = []
            for rm in run[:MAX_CUSTOM_MEDIA]:
                raw = str(getattr(rm.messageOwner, "message", "") or "")
                if raw and not txt: txt = raw; txt_owner = rm.messageOwner
                cm = self._extract_msg_media(rm)
                if cm is not None: media.append(cm)
            t_edit_key = None; t_edit = None
            if redactions is not None:
                for rm in run[:MAX_CUSTOM_MEDIA]:
                    rk = msg_key(rm); te = redactions.text_edit(rk)
                    if te is not None: t_edit_key, t_edit = rk, te; break
            if t_edit is not None:
                txt = str(t_edit[1] or ""); ents = normalize_entities(t_edit[2], len(utf16(txt))) if (txt and t_edit[2]) else []
                redactions.text_edits.pop(t_edit_key, None)
            else: ents = normalize_entities(getattr(txt_owner, "entities", None), len(utf16(txt))) if txt else []
            r_edit = redactions.reply_edit(old_k0) if redactions is not None else None
            if r_edit is not None: redactions.reply_edits.pop(old_k0, None)
            inv = bool(getattr(txt_owner, "invert_media", False)) if (media and txt.strip()) else False
            item = CustomMsgItem(
                self._next_m_uid, p.uid, is_out, txt,
                _to_int(getattr(m.messageOwner, "date", 0), 0) or int(time.time()),
                media=media, entities=ents, invert_media=inv, reply_override=r_edit,
            )
            self._next_m_uid += 1; self.messages.append(item)
            for rm in run: key_to_uid[msg_key(rm)] = item.uid
            orig_rt = getattr(m.messageOwner, "reply_to", None); orig_rmo = getattr(m, "replyMessageObject", None)
            tkey = find_reply_target_key(m, qidx)
            if tkey is None and orig_rmo is not None:
                rmo_k = msg_key(orig_rmo)
                if rmo_k in by_key: tkey = rmo_k
            pending_replies.append((item, tkey, orig_rt, orig_rmo))
            if redactions is not None:
                for slot_idx, rm in enumerate(run[:MAX_CUSTOM_MEDIA]): redactions.remap_key(msg_key(rm), self._item_key(item, slot_idx))
                for extra_rm in run[MAX_CUSTOM_MEDIA:]: redactions.drop_key(msg_key(extra_rm))
        for item, tkey, orig_rt, orig_rmo in pending_replies:
            item.reply_to_uid = key_to_uid.get(tkey) if tkey is not None else None
            if item.reply_to_uid is not None:
                is_q = bool(orig_rt is not None and (int(getattr(orig_rt, "flags", 0) or 0) & 64)
                            and getattr(orig_rt, "quote_text", None) is not None)
                if is_q: item.ext_reply = (clone_reply_header(orig_rt), None)
            elif orig_rt is not None or orig_rmo is not None: item.ext_reply = (clone_reply_header(orig_rt), orig_rmo)
        if redactions is not None: redactions.excluded_msgs.clear()
    def sync_from_redactions(self, redactions, rendered_msgs):
        if redactions is None: return False
        by_uid = {it.uid: it for it in self.messages}; key_map = {}
        for m in (rendered_msgs or ()):
            mk = msg_key(m); mid, is_d, dt = mk
            if not is_d and mid >= 100000:
                uid = (mid - 100000) // 20; slot = (mid - 100000) % 20; it = by_uid.get(uid)
                if it is not None and 0 <= slot < 20 and dt == int(it.date): key_map[mk] = (it, slot)
        changed = False; text_changed_uids = set()
        for mk in list(redactions.text_edits):
            entry = key_map.get(mk)
            if entry is None: continue
            it, _ = entry; _, new_txt, ents, _ = redactions.text_edits.pop(mk); it.text = str(new_txt or "")
            it.entities = normalize_entities(ents, len(utf16(it.text))) if (it.text and ents) else []
            if not it.text.strip(): it.invert_media = False
            text_changed_uids.add(it.uid); changed = True
        if text_changed_uids:
            for other in self.messages:
                if other.reply_to_uid in text_changed_uids: other.reply_override = None
        for mk in list(redactions.sender_edits):
            entry = key_map.get(mk)
            if entry is None: continue
            it, _ = entry; kind, pid, sname, sobj = redactions.sender_edits.pop(mk)
            p = self._resolve_custom_sender(kind, pid, sname, sobj, out=it.out); it.participant_uid = p.uid; changed = True
        for mk in list(redactions.reply_edits):
            entry = key_map.get(mk)
            if entry is None: continue
            it, _ = entry; it.reply_override = redactions.reply_edits.pop(mk); changed = True
        excl_by_uid = {}
        for mk in list(redactions.excluded_msgs):
            entry = key_map.get(mk)
            if entry is None: continue
            it, slot = entry; excl_by_uid.setdefault(it.uid, set()).add(slot); redactions.excluded_msgs.discard(mk); changed = True
        if excl_by_uid:
            removed_uids = set(); kept_msgs = []
            for it in self.messages:
                ex_slots = excl_by_uid.get(it.uid)
                if not ex_slots: kept_msgs.append(it); continue
                n_slots = max(1, len(it.media))
                if len(ex_slots) >= n_slots or not it.media:
                    for si in range(n_slots): redactions.drop_key(self._item_key(it, si))
                    removed_uids.add(it.uid)
                    if self.draft_reply_uid == it.uid: self.draft_reply_uid = None
                else:
                    new_media = []; remap_pairs = []
                    for si, m_obj in enumerate(it.media):
                        old_k = self._item_key(it, si)
                        if si in ex_slots: redactions.drop_key(old_k)
                        else: new_si = len(new_media); new_media.append(m_obj); remap_pairs.append((old_k, self._item_key(it, new_si)))
                    for old_k, new_k in remap_pairs: redactions.remap_key(old_k, new_k)
                    it.media = new_media
                    if not it.media: it.invert_media = False
                    kept_msgs.append(it)
            self.messages = kept_msgs
            if removed_uids:
                for other in self.messages:
                    if other.reply_to_uid in removed_uids: other.reply_to_uid = None; other.reply_override = None
        return changed
    def _find_p(self, uid): return next((p for p in self.participants if p.uid == uid), None)
    def _find_m(self, uid): return next((m for m in self.messages if m.uid == uid), None)
    def _thumb_bmp(self, media_item):
        key = media_item.path
        if not key or not os.path.isfile(key): return None
        if key in self.thumb_cache: return self.thumb_cache[key]
        bmp = extract_custom_media_thumb(key, media_item.kind)
        if bmp is not None: self.thumb_cache[key] = bmp
        return bmp
    def build_panel(self, host_sheet):
        self.attach_sheet(host_sheet); ctx = self.activity; _, usable_h, _ = host_sheet._sheet_metrics()
        root = linear(ctx, vertical=True); self.panel_root = root
        top = linear(ctx, gravity=Gravity.CENTER_VERTICAL); self.meta_lbl = label(ctx, "", 12.5, alpha(self.ink, 0.68), bold=True)
        top.addView(self.meta_lbl, LinearLayout.LayoutParams(0, -2, 1.0))
        clear_btn = linear(ctx, gravity=Gravity.CENTER_VERTICAL); clear_btn.setPadding(dp(10), dp(5), dp(10), dp(5))
        c_icon = ImageView(ctx); c_icon.setImageResource(icon_res("msg_delete", "ic_ab_other"))
        clear_btn.addView(c_icon, LayoutHelper.createLinear(13, 13, Gravity.CENTER_VERTICAL, 0, 0, 4, 0))
        c_lbl = label(ctx, "Очистить", 12, self.danger, bold=True); clear_btn.addView(c_lbl, LayoutHelper.createLinear(-2, -2))
        self._clickable(clear_btn, lambda v: self.clear_messages()); self.clear_btn = (clear_btn, c_icon, c_lbl)
        top.addView(clear_btn, LayoutHelper.createLinear(-2, -2)); root.addView(top, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 7))
        # Custom Dialog Chrome card (visible in Dialog screenshot mode)
        ccard = linear(ctx, vertical=True); ccard.setPadding(dp(10), dp(8), dp(10), dp(8))
        ccard.setBackground(rounded(self.card_fill, 13))
        crow1 = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        seg = linear(ctx, gravity=Gravity.CENTER_VERTICAL); seg.setPadding(dp(2), dp(2), dp(2), dp(2))
        seg.setBackground(rounded(self.surface, 10))
        pm_b = label(ctx, "ЛС", 11.5, self.ink, bold=True); pm_b.setGravity(Gravity.CENTER); pm_b.setPadding(dp(9), dp(5), dp(9), dp(5))
        grp_b = label(ctx, "Группа", 11.5, self.ink, bold=True); grp_b.setGravity(Gravity.CENTER); grp_b.setPadding(dp(9), dp(5), dp(9), dp(5))
        self._clickable(pm_b, lambda v: self._set_chat_type("pm"))
        self._clickable(grp_b, lambda v: self._set_chat_type("group"))
        seg.addView(pm_b, LayoutHelper.createLinear(-2, -2)); seg.addView(grp_b, LayoutHelper.createLinear(-2, -2))
        self.chrome_pm_btn = pm_b; self.chrome_grp_btn = grp_b
        crow1.addView(seg, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 0, 0, 8, 0))
        hdr_btn = linear(ctx, gravity=Gravity.CENTER_VERTICAL); hdr_btn.setPadding(dp(8), dp(4), dp(8), dp(4))
        hdr_btn.setBackground(pressable(self.surface, 10, alpha(self.accent, 0.20)))
        hdr_av = FrameLayout(ctx); self.chrome_hdr_av = hdr_av
        hdr_btn.addView(hdr_av, LayoutHelper.createLinear(22, 22, Gravity.CENTER_VERTICAL, 0, 0, 7, 0))
        hdr_col = linear(ctx, vertical=True, gravity=Gravity.CENTER_VERTICAL)
        hdr_t = label(ctx, "", 12, self.ink, bold=True); hdr_s = label(ctx, "", 10.5, alpha(self.ink, 0.58))
        hdr_col.addView(hdr_t, LayoutHelper.createLinear(-1, -2)); hdr_col.addView(hdr_s, LayoutHelper.createLinear(-1, -2))
        self.chrome_hdr_title = hdr_t; self.chrome_hdr_sub = hdr_s
        hdr_btn.addView(hdr_col, LinearLayout.LayoutParams(0, -2, 1.0))
        hdr_ed = ImageView(ctx); hdr_ed.setImageResource(icon_res("msg_edit")); hdr_ed.setColorFilter(int(self.accent))
        hdr_btn.addView(hdr_ed, LayoutHelper.createLinear(13, 13, Gravity.CENTER_VERTICAL, 5, 0, 0, 0))
        self._clickable(hdr_btn, lambda v: self.open_header_editor())
        crow1.addView(hdr_btn, LinearLayout.LayoutParams(0, -2, 1.0))
        ccard.addView(crow1, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 6))
        crow2 = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        def _mk_chip(text, cb):
            ch = label(ctx, text, 11.5, self.ink, bold=True); ch.setGravity(Gravity.CENTER)
            ch.setPadding(dp(7), dp(6), dp(7), dp(6)); ch.setBackground(pressable(self.surface, 10, alpha(self.accent, 0.22)))
            self._clickable(ch, cb); return ch
        self.chrome_pin_btn = _mk_chip("📌 Закреп", lambda v: self.open_pin_editor())
        self.chrome_draft_btn = _mk_chip("✏️ Черновик", lambda v: self.open_draft_editor())
        self.chrome_frame_btn = _mk_chip("↕ Экран", lambda v: self.open_frame_menu())
        crow2.addView(self.chrome_pin_btn, LinearLayout.LayoutParams(0, -2, 1.0))
        lp_d = LinearLayout.LayoutParams(0, -2, 1.0); lp_d.leftMargin = dp(6)
        crow2.addView(self.chrome_draft_btn, lp_d)
        lp_f = LinearLayout.LayoutParams(0, -2, 1.0); lp_f.leftMargin = dp(6)
        crow2.addView(self.chrome_frame_btn, lp_f)
        ccard.addView(crow2, LayoutHelper.createLinear(-1, -2))
        ccard.setVisibility(View.VISIBLE if self.dialog_cfg.enabled else View.GONE)
        self.chrome_card = ccard
        root.addView(ccard, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 8))
        p_scroll = HorizontalScrollView(ctx); p_scroll.setHorizontalScrollBarEnabled(False)
        p_scroll.setOverScrollMode(View.OVER_SCROLL_NEVER); self.participants_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        p_scroll.addView(self.participants_row, LayoutHelper.createFrame(-2, -2))
        root.addView(p_scroll, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 8))
        msg_scroll = ScrollView(ctx); msg_scroll.setVerticalScrollBarEnabled(True)
        msg_scroll.setScrollBarStyle(View.SCROLLBARS_INSIDE_OVERLAY); msg_scroll.setVerticalFadingEdgeEnabled(True)
        msg_scroll.setFadingEdgeLength(dp(20)); msg_scroll.setOverScrollMode(View.OVER_SCROLL_NEVER)
        msg_scroll.setBackground(rounded(self.card_fill, 14)); self.msg_list_box = linear(ctx, vertical=True)
        self.msg_list_box.setPadding(dp(10), dp(9), dp(10), dp(9))
        msg_scroll.addView(self.msg_list_box, LayoutHelper.createFrame(-1, -2)); self.msg_scroll = msg_scroll
        self.msg_hold = Hold(msg_scroll); msg_scroll.setOnTouchListener(self.msg_hold)
        self.msg_list_box.setOnTouchListener(self.msg_hold); msg_scroll.setMinimumHeight(dp(56))
        root.addView(msg_scroll, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 8))
        self.reply_bar = linear(ctx, gravity=Gravity.CENTER_VERTICAL); self.reply_bar.setPadding(dp(11), dp(6), dp(8), dp(6))
        self.reply_bar.setBackground(rounded(alpha(self.accent, 0.14), 11)); self.reply_bar.setVisibility(View.GONE)
        self.reply_label = label(ctx, "", 12.5, self.ink); self.reply_label.setMaxLines(1)
        self.reply_label.setEllipsize(TextUtils.TruncateAt.END)
        self.reply_bar.addView(self.reply_label, LinearLayout.LayoutParams(0, -2, 1.0))
        r_cancel = label(ctx, "✕", 14, alpha(self.ink, 0.7), bold=True); r_cancel.setPadding(dp(10), dp(3), dp(6), dp(3))
        self._clickable(r_cancel, lambda v: self.set_reply(None)); self.reply_bar.addView(r_cancel, LayoutHelper.createLinear(-2, -2))
        root.addView(self.reply_bar, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 6))
        strip_bar = linear(ctx, vertical=False, gravity=Gravity.CENTER_VERTICAL); strip_bar.setVisibility(View.GONE)
        self.strip_bar = strip_bar
        strip_scroll = HorizontalScrollView(ctx); strip_scroll.setHorizontalScrollBarEnabled(False)
        strip_scroll.setOverScrollMode(View.OVER_SCROLL_NEVER); strip_scroll.setClipChildren(True); self.strip_scroll = strip_scroll
        self.media_strip = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        strip_scroll.addView(self.media_strip, LayoutHelper.createFrame(-2, 52, Gravity.CENTER_VERTICAL))
        strip_bar.addView(strip_scroll, LinearLayout.LayoutParams(0, dp(52), 1.0))
        self.invert_btn = label(ctx, "", 11.5, self.accent, bold=True); self.invert_btn.setSingleLine(False)
        self.invert_btn.setMaxLines(2); self.invert_btn.setGravity(Gravity.CENTER)
        self.invert_btn.setPadding(dp(10), dp(6), dp(10), dp(6))
        self.invert_btn.setBackground(pressable(alpha(self.accent, 0.16), 11, alpha(self.accent, 0.25)))
        self._clickable(self.invert_btn, lambda v: self.toggle_draft_invert())
        strip_bar.addView(self.invert_btn, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 8, 0, 0, 0))
        root.addView(strip_bar, LayoutHelper.createLinear(-1, 52, 0, 0, 0, 6))
        comp_head = linear(ctx, gravity=Gravity.CENTER_VERTICAL); side_pill = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        side_pill.setPadding(dp(8), dp(5), dp(10), dp(5)); side_av_holder = FrameLayout(ctx)
        side_pill.addView(side_av_holder, LayoutHelper.createLinear(16, 16, Gravity.CENTER_VERTICAL, 0, 0, 6, 0))
        self.side_av_holder = side_av_holder; self.side_btn = label(ctx, "", 12, self.accent, bold=True)
        side_pill.addView(self.side_btn, LayoutHelper.createLinear(-2, -2)); self.side_pill = side_pill
        self._clickable(side_pill, lambda v: self.toggle_active_side())
        comp_head.addView(side_pill, LayoutHelper.createLinear(-2, -2))
        spacer = View(ctx); comp_head.addView(spacer, LinearLayout.LayoutParams(0, 1, 1.0))
        self.fmt_btn = label(ctx, "Aa", 12, alpha(self.ink, 0.80), bold=True); self.fmt_btn.setPadding(dp(10), dp(5), dp(10), dp(5))
        self.fmt_btn.setBackground(pressable(self.surface, 10, alpha(self.ink, 0.14)))
        self._clickable(self.fmt_btn, lambda v: self.open_draft_format_editor())
        comp_head.addView(self.fmt_btn, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 0, 0, 6, 0))
        self.attach_badge = label(ctx, "", 12, alpha(self.ink, 0.72), bold=True)
        self.attach_badge.setPadding(dp(10), dp(5), dp(10), dp(5))
        self.attach_badge.setBackground(pressable(self.surface, 10, alpha(self.ink, 0.14)))
        self._clickable(self.attach_badge, lambda v: self.open_attach_menu())
        comp_head.addView(self.attach_badge, LayoutHelper.createLinear(-2, -2))
        root.addView(comp_head, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 6))
        # Telegram-style message bar: [ (Sticker)  Message...  (Paperclip) ]  [ Send / Mic / Round ]
        bar_row = linear(ctx, gravity=Gravity.BOTTOM)
        comp = linear(ctx, gravity=Gravity.CENTER_VERTICAL); comp.setPadding(dp(4), dp(3), dp(4), dp(3)); comp.setMinimumHeight(dp(46))
        comp.setBackground(rounded(self.surface, 23))
        sticker_btn = FrameLayout(ctx); sticker_btn.setBackground(pressable(0, 19, alpha(self.ink, 0.14)))
        sticker_btn.setContentDescription("Стикеры")
        s_icon = ImageView(ctx); s_icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE)
        s_icon.setImageResource(icon_res("msg_sticker_solar", "msg_sticker", "smiles_tab_stickers"))
        s_icon.setColorFilter(alpha(self.ink, 0.72))
        sticker_btn.addView(s_icon, LayoutHelper.createFrame(22, 22, Gravity.CENTER))
        self._clickable(sticker_btn, lambda v: self.open_sticker_picker())
        self.sticker_btn = sticker_btn
        comp.addView(sticker_btn, LayoutHelper.createLinear(38, 38, Gravity.CENTER_VERTICAL))
        inp = EditTextBoldCursor(ctx); inp.setTextColor(self.ink); inp.setHintColor(alpha(self.ink, 0.45))
        inp.setHintText("Сообщение..."); inp.setCursorColor(self.accent); inp.setCursorSize(dp(20)); inp.setCursorWidth(1.5)
        inp.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 15.5); inp.setBackgroundDrawable(None); inp.setPadding(dp(6), dp(7), dp(6), dp(7))
        inp.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES)
        inp.setMaxLines(5); inp.setFocusable(True); inp.setFocusableInTouchMode(True); self.input_box = inp
        if SimpleTextWatcher is not None:
            self._text_watcher = SimpleTextWatcher(lambda _t: self._sync_send_button())
            safe(lambda: inp.addTextChangedListener(self._text_watcher))
        comp.addView(inp, LinearLayout.LayoutParams(0, -2, 1.0))
        attach_btn = FrameLayout(ctx); attach_btn.setBackground(pressable(0, 19, alpha(self.ink, 0.14)))
        attach_btn.setContentDescription("Прикрепить вложение")
        a_icon = ImageView(ctx); a_icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE)
        a_icon.setImageResource(icon_res("msg_input_attach2", "msg_photo_attach", "msg_photos"))
        a_icon.setColorFilter(alpha(self.ink, 0.72))
        attach_btn.addView(a_icon, LayoutHelper.createFrame(21, 21, Gravity.CENTER))
        self._clickable(attach_btn, lambda v: self.open_attach_menu())
        comp.addView(attach_btn, LayoutHelper.createLinear(38, 38, Gravity.CENTER_VERTICAL))
        bar_row.addView(comp, LinearLayout.LayoutParams(0, -2, 1.0))
        action_btn = FrameLayout(ctx); action_btn.setDescendantFocusability(ViewGroup.FOCUS_BLOCK_DESCENDANTS)
        action_btn.setMinimumWidth(dp(44)); action_btn.setMinimumHeight(dp(44))
        action_btn.setBackground(pressable(self.accent, 22, alpha(self.btn_ink, 0.25)))
        action_icon = ImageView(ctx); action_icon.setScaleType(ImageView.ScaleType.CENTER_INSIDE)
        action_icon.setImageResource(icon_res("msg_send", "msg_add")); action_icon.setColorFilter(self.btn_ink)
        action_btn.addView(action_icon, LayoutHelper.createFrame(21, 21, Gravity.CENTER))
        self._clickable(action_btn, lambda v: self._on_primary_action())
        self._action_long_cb = LongClick(lambda _v: self._on_primary_long_press())
        safe(lambda: action_btn.setOnLongClickListener(self._action_long_cb))
        self.action_btn = action_btn; self.action_icon = action_icon
        bar_row.addView(action_btn, LayoutHelper.createLinear(44, 44, Gravity.BOTTOM, 6, 0, 0, 1))
        root.addView(bar_row, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 8))
        btn_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL); redact_btn = ButtonWithCounterView(ctx, False, self.provider)
        redact_btn.setText("Замазать / ред.", False); self._clickable(redact_btn, lambda v: host_sheet.open_redact())
        self.redact_btn = redact_btn; btn_row.addView(redact_btn, LinearLayout.LayoutParams(0, dp(44), 1.0))
        create_btn = ButtonWithCounterView(ctx, True, self.provider); create_btn.setText("Экспорт →", False)
        self._clickable(create_btn, lambda v: host_sheet.switch_custom_tab(1)); self.create_btn = create_btn
        p_lp = LinearLayout.LayoutParams(0, dp(44), 1.2); p_lp.leftMargin = dp(8); btn_row.addView(create_btn, p_lp)
        root.addView(btn_row, LayoutHelper.createLinear(-1, -2)); self._sync_send_button(); return root
    def _has_draft_payload(self):
        txt = str(self.input_box.getText() or "") if self.input_box is not None else ""
        return bool(txt.strip() or self.draft_media)
    def _sync_send_button(self):
        if self.action_btn is None or self.action_icon is None: return
        has_payload = self._has_draft_payload()
        if has_payload:
            self.action_btn.setBackground(pressable(self.accent, 22, alpha(self.btn_ink, 0.25)))
            self.action_icon.setImageResource(icon_res("msg_send", "msg_add"))
            self.action_icon.setColorFilter(self.btn_ink)
            self.action_btn.setContentDescription("Отправить сообщение")
        elif self.voice_mode == "round":
            self.action_btn.setBackground(pressable(alpha(self.accent, 0.16), 22, alpha(self.accent, 0.28)))
            self.action_icon.setImageResource(icon_res("msg_video", "msg_videocall", "msg_photos"))
            self.action_icon.setColorFilter(self.accent)
            self.action_btn.setContentDescription("Отправить кружок (долгое нажатие — голосовое)")
        else:
            self.action_btn.setBackground(pressable(alpha(self.accent, 0.16), 22, alpha(self.accent, 0.28)))
            self.action_icon.setImageResource(icon_res("msg_voice_microphone", "msg_voice", "input_mic"))
            self.action_icon.setColorFilter(self.accent)
            self.action_btn.setContentDescription("Отправить голосовое (долгое нажатие — кружок)")
    def _on_primary_action(self):
        if self._has_draft_payload(): self.commit_draft()
        elif self.voice_mode == "round": self.pick_round_video()
        else: self.prompt_voice_message()
    def _on_primary_long_press(self):
        if self._has_draft_payload(): return False
        self.voice_mode = "round" if self.voice_mode == "voice" else "voice"
        self._sync_send_button()
        self._info("Режим кружка 🎥" if self.voice_mode == "round" else "Режим голосового 🎤")
        return True
    def refresh_all(self, scroll_end=False):
        self.refresh_meta(); self.refresh_chrome_card(); self.refresh_participants(); self.refresh_composer_meta(); self.refresh_messages(scroll_end=scroll_end)
        self.refresh_media_strip(); self.refresh_reply_bar(); self._sync_send_button()
    def _set_chat_type(self, chat_type):
        if self.dialog_cfg.chat_type == chat_type: return
        self.dialog_cfg.chat_type = chat_type
        if not self.dialog_cfg.status_manual: self.dialog_cfg.status = ""
        self.notify_changed()
    def refresh_chrome_card(self):
        if self.chrome_card is None: return
        cfg = self.dialog_cfg
        self.chrome_card.setVisibility(View.VISIBLE if cfg.enabled else View.GONE)
        if not cfg.enabled: return
        is_grp = (cfg.chat_type == "group")
        if self.chrome_pm_btn is not None:
            self.chrome_pm_btn.setBackground(rounded(0 if is_grp else self.accent, 8))
            self.chrome_pm_btn.setTextColor(alpha(self.ink, 0.72) if is_grp else self.btn_ink)
        if self.chrome_grp_btn is not None:
            self.chrome_grp_btn.setBackground(rounded(self.accent if is_grp else 0, 8))
            self.chrome_grp_btn.setTextColor(self.btn_ink if is_grp else alpha(self.ink, 0.72))
        title_s = cfg.effective_title(self.participants, self.chat)
        sub_s = cfg.effective_status(self.participants, self.chat)
        if self.chrome_hdr_title is not None: self.chrome_hdr_title.setText(title_s)
        if self.chrome_hdr_sub is not None: self.chrome_hdr_sub.setText(sub_s or "Без статуса")
        if self.chrome_hdr_av is not None:
            self.chrome_hdr_av.removeAllViews()
            av_path, av_peer, av_name, av_seed = cfg.effective_avatar(self.participants, self.chat)
            fake_p = CustomParticipant(0, "chat" if is_grp else "user", av_seed, av_name, out=False, peer_obj=av_peer, avatar_path=av_path or None)
            self.chrome_hdr_av.addView(self._participant_avatar_view(fake_p, 22, 10), LayoutHelper.createFrame(-1, -1))
        if self.chrome_pin_btn is not None:
            if cfg.pin_enabled:
                ptxt = f"📌 Закреп #{cfg.pin_index}" if (cfg.pin_count > 1 or cfg.pin_index > 1) else "📌 Закреп"
                self.chrome_pin_btn.setText(ptxt)
                self.chrome_pin_btn.setBackground(pressable(alpha(self.accent, 0.22), 10, alpha(self.accent, 0.30)))
                self.chrome_pin_btn.setTextColor(self.accent)
            else:
                self.chrome_pin_btn.setText("📌 Закреп")
                self.chrome_pin_btn.setBackground(pressable(self.surface, 10, alpha(self.accent, 0.22)))
                self.chrome_pin_btn.setTextColor(self.ink)
        if self.chrome_draft_btn is not None:
            has_d = bool(str(cfg.draft_text or "").strip())
            self.chrome_draft_btn.setText("✏️ Ввод ✓" if has_d else "✏️ Черновик")
            self.chrome_draft_btn.setBackground(pressable(alpha(self.accent, 0.22) if has_d else self.surface, 10, alpha(self.accent, 0.30)))
            self.chrome_draft_btn.setTextColor(self.accent if has_d else self.ink)
        if self.chrome_frame_btn is not None:
            self.chrome_frame_btn.setText(f"↕ {cfg.frame_label()}")
            is_c = cfg.frame_mode != "screen"
            self.chrome_frame_btn.setBackground(pressable(alpha(self.accent, 0.20) if is_c else self.surface, 10, alpha(self.accent, 0.30)))
            self.chrome_frame_btn.setTextColor(self.accent if is_c else self.ink)
    def open_header_editor(self):
        cfg = self.dialog_cfg; is_grp = (cfg.chat_type == "group")
        cur_t = cfg.effective_title(self.participants, self.chat)
        cur_s = cfg.effective_status(self.participants, self.chat)
        options = [
            ("type", f"Тип: {'Группа → переключить на ЛС' if is_grp else 'ЛС → переключить на Группу'}", ("msg_groups" if is_grp else "msg_contacts_name",)),
            ("title", f"Название: {cur_t[:28]}", ("msg_edit",)),
            ("status", f"Статус: {(cur_s or 'скрыт')[:28]}", ("msg_contacts_time",)),
            ("avatar", "Аватар шапки", ("msg_photos",)),
        ]
        if is_grp:
            mc = cfg.members_count or max(2, len(self.participants))
            options.append(("members", f"Участники / онлайн ({mc} / {cfg.online_count})", ("msg_groups",)))
        def chosen(act):
            if act == "type":
                self._set_chat_type("pm" if is_grp else "group")
            elif act == "title":
                def on_t(val):
                    cfg.title = val.strip(); cfg.title_manual = bool(cfg.title); self.notify_changed()
                self._prompt_input("Название чата", cur_t, "Имя или название группы...", on_t, allow_empty=True)
            elif act == "status":
                self.open_status_editor()
            elif act == "avatar":
                self.open_header_avatar_menu()
            elif act == "members":
                cur_m = f"{cfg.members_count or max(2, len(self.participants))}" + (f", {cfg.online_count}" if cfg.online_count else "")
                def on_m(val):
                    parts = [x.strip() for x in str(val or "").replace("/", ",").split(",") if x.strip()]
                    if parts:
                        cfg.members_count = max(1, _to_int(parts[0], cfg.members_count or 2))
                        cfg.online_count = max(0, _to_int(parts[1], 0)) if len(parts) > 1 else 0
                        cfg.status_manual = False; self.notify_changed()
                self._prompt_input("Участники и онлайн", cur_m, "Напр.: 128, 14 (всего, в сети)", on_m)
        show_choice_dialog(self.activity, self.provider, "Шапка диалога", options, chosen)
    def open_status_editor(self):
        cfg = self.dialog_cfg
        presets = GROUP_STATUS_PRESETS if cfg.chat_type == "group" else PM_STATUS_PRESETS
        options = [(f"p:{i}", txt, ("msg_contacts_time",)) for i, txt in enumerate(presets)]
        options.append(("custom", "Ввести свой текст...", ("msg_edit",)))
        options.append(("hide", "Скрыть статус", ("msg_delete",)))
        def chosen(act):
            if act == "custom":
                def on_s(val):
                    cfg.status = val.strip(); cfg.status_manual = True; self.notify_changed()
                self._prompt_input("Статус в шапке", cfg.effective_status(self.participants, self.chat), "Любой статус...", on_s, allow_empty=True)
            elif act == "hide":
                cfg.status = ""; cfg.status_manual = True; self.notify_changed()
            elif act.startswith("p:"):
                idx = _to_int(act.split(":", 1)[1], 0)
                if cfg.chat_type == "group" and idx == 0:
                    cfg.status = ""; cfg.status_manual = False
                else:
                    cfg.status = presets[idx]; cfg.status_manual = True
                self.notify_changed()
        show_choice_dialog(self.activity, self.provider, "Статус в шапке", options, chosen)
    def open_header_avatar_menu(self):
        cfg = self.dialog_cfg
        options = [
            ("tg", "Выбрать профиль / чат Telegram", ("msg_contacts_name",)),
            ("part", "Взять у участника диалога", ("msg_groups", "msg_openprofile")),
            ("gallery", "Выбрать фото из галереи", ("msg_photos",)),
            ("auto", "Авто (как у чата / собеседника)", ("msg_reset", "msg_edit")),
            ("monogram", "Только буква (без фото)", ("msg_delete",)),
        ]
        def chosen(act):
            if act == "tg":
                def on_tg(obj, _q):
                    cfg.avatar_peer = obj; cfg.avatar_path = ""; cfg.avatar_manual = True
                    run_on_ui_thread(self.notify_changed)
                self.plugin.open_peer_picker(self.activity, self.provider, "Аватар шапки", self.account, sheet=self.sheet, on_picked=on_tg)
            elif act == "part":
                p_opts = [(str(p.uid), p.name, ("msg_contacts_name",)) for p in self.participants]
                def on_p(uid_s):
                    p = self._find_p(_to_int(uid_s, 0))
                    if p is not None:
                        cfg.avatar_path = str(getattr(p, "avatar_path", "") or "")
                        cfg.avatar_peer = getattr(p, "peer_obj", None)
                        cfg.avatar_manual = True; self.notify_changed()
                show_choice_dialog(self.activity, self.provider, "Аватар участника", p_opts, on_p)
            elif act == "gallery":
                def on_path(path):
                    cfg.avatar_path = path; cfg.avatar_peer = None; cfg.avatar_manual = True
                    self.avatar_cache.pop(path, None); run_on_ui_thread(self.notify_changed)
                self.plugin.refs["custom_dialog_avatar_cb"] = on_path
                self.plugin.open_image_picker(CUSTOM_DIALOG_AVATAR_REQUEST, allow_video=False)
            elif act == "auto":
                cfg.avatar_path = ""; cfg.avatar_peer = None; cfg.avatar_manual = False
                cfg.init_from_chat(self.chat, self.participants); self.notify_changed()
            elif act == "monogram":
                cfg.avatar_path = ""; cfg.avatar_peer = None; cfg.avatar_manual = True; self.notify_changed()
        show_choice_dialog(self.activity, self.provider, "Аватар шапки", options, chosen)
    def open_pin_editor(self):
        cfg = self.dialog_cfg
        prev_txt = (cfg.pin_text or "").replace("\n", " ").strip()
        options = [
            ("toggle", "Выключить закреплённое сообщение" if cfg.pin_enabled else "Включить закреплённое сообщение", ("msg_pin",)),
            ("pick_msg", "Выбрать сообщение из диалога", ("msg_discussion", "msg_reply")),
            ("text", f"Текст закрепа: {(prev_txt or 'не задан')[:26]}", ("msg_edit",)),
            ("count", f"Количество закрепов: {cfg.pin_count} (показывается #{cfg.pin_index})", ("msg_list", "msg_pin")),
        ]
        if cfg.pin_count >= 2:
            options.append(("index", f"Порядковый номер: #{cfg.pin_index} из {cfg.pin_count}", ("msg_contacts_time", "msg_pin")))
        def chosen(act):
            if act == "toggle":
                cfg.pin_enabled = not cfg.pin_enabled
                if cfg.pin_enabled and not cfg.pin_text and self.messages:
                    last_m = self.messages[-1]
                    cfg.pin_text = (last_m.text or "").strip() or ("Медиа" if last_m.media else "Сообщение")
                self.notify_changed()
            elif act == "pick_msg":
                if not self.messages: return self._error("Сначала добавьте хотя бы одно сообщение")
                m_opts = []
                for idx_m, m in enumerate(self.messages):
                    p = self._find_p(m.participant_uid); pn = p.name if p is not None else "Участник"
                    mt = (m.text or "").replace("\n", " ").strip() or ("📎 Медиа" if m.media else "Сообщение")
                    m_opts.append((str(idx_m), f"{pn}: {mt[:34]}", ("msg_pin",)))
                def on_m(idx_s):
                    im = _to_int(idx_s, -1)
                    if 0 <= im < len(self.messages):
                        m = self.messages[im]
                        cfg.pin_text = (m.text or "").replace("\n", " ").strip() or ("Медиа" if m.media else "Сообщение")
                        thumb = ""
                        if m.media:
                            first_m = next((x for x in m.media if getattr(x, "kind", "") in ("photo", "video", "gif", "sticker")), None)
                            if first_m is not None:
                                thumb = str(getattr(first_m, "path", "") or "")
                        cfg.pin_thumb_path = thumb
                        cfg.pin_enabled = True; self.notify_changed()
                show_choice_dialog(self.activity, self.provider, "Закрепить сообщение", m_opts, on_m)
            elif act == "text":
                def on_pt(val):
                    cfg.pin_text = val.strip(); cfg.pin_thumb_path = ""; cfg.pin_enabled = True; self.notify_changed()
                self._prompt_input("Текст закреплённого сообщения", cfg.pin_text, "Текст в плашке закрепа...", on_pt)
            elif act == "count":
                c_opts = [
                    ("1", "1 (одиночное закреплённое сообщение)", ("msg_pin",)),
                    ("2", "2 закреплённых (покажет #2)", ("msg_pin",)),
                    ("3", "3 закреплённых (покажет #3)", ("msg_pin",)),
                    ("5", "5 закреплённых (покажет #5)", ("msg_pin",)),
                    ("custom", "Указать своё количество (1–99)...", ("msg_edit",)),
                ]
                def on_c(v):
                    if v == "custom":
                        def on_num(raw):
                            n = _to_int(str(raw or "").strip(), 0)
                            if n < 1 or n > 99: return self._error("Укажите число от 1 до 99")
                            cfg.set_pin_count(n); cfg.pin_enabled = True; self.notify_changed()
                        self._prompt_input("Количество закреплённых", str(cfg.pin_count), "Число от 1 до 99...", on_num)
                    else:
                        cfg.set_pin_count(_to_int(v, 1)); cfg.pin_enabled = True; self.notify_changed()
                show_choice_dialog(self.activity, self.provider, "Сколько закреплено", c_opts, on_c)
            elif act == "index":
                def on_idx(raw):
                    n = _to_int(str(raw or "").strip(), 0)
                    if n < 1 or n > cfg.pin_count: return self._error(f"Укажите номер от 1 до {cfg.pin_count}")
                    cfg.pin_index = n; cfg.pin_enabled = True; self.notify_changed()
                self._prompt_input(f"Номер закреплённого (1–{cfg.pin_count})", str(cfg.pin_index), f"От 1 до {cfg.pin_count}...", on_idx)
        show_choice_dialog(self.activity, self.provider, "Закреплённое сообщение", options, chosen)
    def open_draft_editor(self):
        cfg = self.dialog_cfg
        draft_prev = (cfg.draft_text or "").replace("\n", " ").strip()
        options = (
            ("text", f"Текст черновика: {(draft_prev or 'пусто')[:24]}", ("msg_edit",)),
            ("panel", f"Стиль панели: {cfg.panel_label()} → {'Классика' if cfg.panel_style == 'floating' else 'Плавающая'}", ("msg_discussion", "msg_photos")),
            ("blur", f"Блюр шапки и панели: {cfg.blur_label()}", ("msg_photo_blur", "msg_edit")),
        )
        def chosen(act):
            if act == "text":
                def on_d(val):
                    cfg.draft_text = str(val or "").strip(); self.notify_changed()
                self._prompt_input("Черновик в нижней панели", cfg.draft_text, "Пусто = «Сообщение» + скрепка и микрофон", on_d, multiline=True, allow_empty=True)
            elif act == "panel":
                cfg.panel_style = "classic" if cfg.panel_style == "floating" else "floating"
                self.notify_changed()
            elif act == "blur":
                cycle = {"auto": "on", "on": "off", "off": "auto"}
                cfg.blur_mode = cycle.get(cfg.blur_mode, "auto")
                self.notify_changed()
        show_choice_dialog(self.activity, self.provider, "Нижняя панель и вид", options, chosen)
    def open_frame_menu(self):
        cfg = self.dialog_cfg
        options = [
            ("screen", "📱 Экран телефона" + (" ✓" if cfg.frame_mode == "screen" else ""), ("msg_screencast",)),
            ("full", "📜 Вся длина (все сообщения)" + (" ✓" if cfg.frame_mode == "full" else ""), ("msg_list", "msg_photos")),
            ("custom", "↕ Настроить границы вручную..." + (" ✓" if cfg.frame_mode == "custom" else ""), ("msg_photo_crop", "msg_edit")),
        ]
        def chosen(act):
            if act == "custom":
                if self.host_sheet is not None: self.host_sheet.open_dialog_crop()
            else:
                cfg.frame_mode = act; self.notify_changed()
        show_choice_dialog(self.activity, self.provider, "Длина скриншота", options, chosen)
    def refresh_meta(self):
        if self.meta_lbl is not None:
            pc = len(self.participants); mc = len(self.messages)
            self.meta_lbl.setText(
                f"{pc} {plural(pc, 'участник', 'участника', 'участников')} · "
                f"{mc} {plural(mc, 'сообщение', 'сообщения', 'сообщений')}"
            )
        has = bool(self.messages)
        if self.clear_btn is not None:
            c_btn, c_icon, c_lbl = self.clear_btn; c_bg = alpha(self.danger, 0.12) if has else self.surface
            c_fg = self.danger if has else alpha(self.ink, 0.45)
            c_btn.setBackground(pressable(c_bg, 11, alpha(self.danger, 0.22) if has else self.surface))
            c_icon.setColorFilter(int(c_fg)); c_lbl.setTextColor(int(c_fg)); c_btn.setClickable(has)
        for btn in (self.create_btn, self.redact_btn):
            if btn is not None: safe(lambda b=btn: b.setEnabled(has)); btn.setClickable(has); btn.setAlpha(1.0 if has else 0.45)
    def refresh_composer_meta(self):
        p = self._find_p(self.active_p_uid) or (self.participants[0] if self.participants else None)
        if p is not None:
            pcol = _custom_p_color(p)
            if self.side_pill is not None: self.side_pill.setBackground(pressable(alpha(pcol, 0.16), 14, alpha(pcol, 0.28)))
            if self.side_av_holder is not None:
                self.side_av_holder.removeAllViews()
                self.side_av_holder.addView(self._participant_avatar_view(p, 16, 9), LayoutHelper.createFrame(-1, -1))
            if self.side_btn is not None:
                side_txt = "→ Исх." if p.out else "← Вх."; self.side_btn.setText(f"{p.name} · {side_txt} ⇄")
                self.side_btn.setTextColor(int(pcol))
            if self.input_box is not None: safe(lambda: self.input_box.setHintText(f"Сообщение от {p.name}..."))
        if self.attach_badge is not None:
            self.attach_badge.setText(f"📎 {len(self.draft_media)}/{MAX_CUSTOM_MEDIA}" if self.draft_media else "📎 Влож.")
        if self.invert_btn is not None:
            can_inv = any(m.kind in ("photo", "video", "gif") for m in self.draft_media)
            self.invert_btn.setVisibility(View.VISIBLE if can_inv else View.GONE)
            self.invert_btn.setText("Текст\n↑ над" if self.draft_invert else "Текст\n↓ под")
            fill = alpha(self.accent, 0.24) if self.draft_invert else alpha(self.accent, 0.14)
            self.invert_btn.setBackground(pressable(fill, 11, alpha(self.accent, 0.25)))
        if self.fmt_btn is not None:
            fc = len(self.draft_entities); self.fmt_btn.setText(f"Aa · {fc}" if fc else "Aa")
            self.fmt_btn.setTextColor(self.accent if fc else alpha(self.ink, 0.80))
            self.fmt_btn.setBackground(pressable(alpha(self.accent, 0.16) if fc else self.surface, 10, alpha(self.accent, 0.25)))
        self._sync_send_button()
    def toggle_draft_invert(self): self.draft_invert = not self.draft_invert; self.refresh_composer_meta()
    def open_draft_format_editor(self):
        cur_txt = str(self.input_box.getText() or "") if self.input_box is not None else ""
        def on_done(val, ents, _sig):
            if self.input_box is not None: self.input_box.setText(val); safe(lambda: self.input_box.setSelection(self.input_box.length()))
            self.draft_entities = list(ents or []); self.refresh_composer_meta()
        self._prompt_input(
            "Форматирование текста", cur_txt, "Введите текст...", on_done,
            multiline=True, allow_empty=True, initial_entities=self.draft_entities, with_format=True,
        )
    def toggle_active_side(self):
        p = self._find_p(self.active_p_uid)
        if p is None: return
        p.out = not p.out; self.refresh_participants(); self.refresh_composer_meta()
    def refresh_participants(self):
        row = self.participants_row
        if row is None: return
        row.removeAllViews(); ctx = self.activity
        for p in self.participants:
            active = (p.uid == self.active_p_uid); pcol = _custom_p_color(p); chip = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
            chip.setPadding(dp(7), dp(6), dp(11), dp(6)); chip.setMinimumHeight(dp(36))
            fill = alpha(self.accent, 0.22) if active else self.surface; chip.setBackground(pressable(fill, 18, alpha(self.ink, 0.16)))
            av = self._participant_avatar_view(p, 22, 10.5)
            chip.addView(av, LayoutHelper.createLinear(22, 22, Gravity.CENTER_VERTICAL, 0, 0, 7, 0))
            arrow = "→" if p.out else "←"; lbl = label(ctx, f"{p.name} {arrow}", 13, self.accent if active else self.ink, bold=active)
            chip.addView(lbl, LayoutHelper.createLinear(-2, -2))
            if active:
                ed = ImageView(ctx); ed.setImageResource(icon_res("msg_edit")); ed.setColorFilter(int(self.accent))
                chip.addView(ed, LayoutHelper.createLinear(13, 13, Gravity.CENTER_VERTICAL, 5, 0, 0, 0))
            self._clickable(chip, lambda v, pu=p.uid: self.on_participant_tap(pu)); lp = LinearLayout.LayoutParams(-2, -2)
            lp.rightMargin = dp(7); row.addView(chip, lp)
        add_chip = linear(ctx, gravity=Gravity.CENTER_VERTICAL); add_chip.setPadding(dp(12), dp(6), dp(12), dp(6))
        add_chip.setMinimumHeight(dp(36)); add_chip.setBackground(pressable(alpha(self.accent, 0.12), 18, alpha(self.accent, 0.22)))
        add_chip.addView(label(ctx, "+ Участник", 13, self.accent, bold=True), LayoutHelper.createLinear(-2, -2))
        self._clickable(add_chip, lambda v: self.add_participant_menu()); row.addView(add_chip, LayoutHelper.createLinear(-2, -2))
    def _sync_msg_scroll_height(self):
        ms, box_v = self.msg_scroll, self.msg_list_box
        if ms is None or box_v is None: return
        lp = ms.getLayoutParams()
        if lp is None: return
        if not self.messages:
            if lp.height != -2: lp.height = -2; ms.setLayoutParams(lp)
            return
        if self.host_sheet is not None: _, usable_h, _ = self.host_sheet._sheet_metrics()
        else: disp_h = _to_int(safe(lambda: AndroidUtilities.displaySize.y, 0), 0) or dp(780); usable_h = max(dp(460), disp_h - dp(52))
        max_msg_h = max(dp(150), int(usable_h * 0.24))
        mw = ms.getWidth() or (self.panel_root.getWidth() if self.panel_root is not None else 0) or (AndroidUtilities.displaySize.x - dp(36))
        box_v.measure(View.MeasureSpec.makeMeasureSpec(max(1, int(mw)), AT_MOST), View.MeasureSpec.makeMeasureSpec(0, UNSPECIFIED))
        nat_h = box_v.getMeasuredHeight(); want_h = max_msg_h if nat_h > max_msg_h else -2
        if int(lp.height) != int(want_h): lp.height = int(want_h); ms.setLayoutParams(lp)
    def refresh_messages(self, scroll_end=False):
        box_v = self.msg_list_box
        if box_v is None: return
        box_v.removeAllViews(); ctx = self.activity
        if not self.messages:
            emp_box = linear(ctx, vertical=True, gravity=Gravity.CENTER); emp_box.setPadding(dp(12), dp(14), dp(12), dp(14))
            e_ic = ImageView(ctx); e_ic.setImageResource(icon_res("msg_edit")); e_ic.setColorFilter(int(alpha(self.ink, 0.35)))
            emp_box.addView(e_ic, LayoutHelper.createLinear(24, 24, Gravity.CENTER_HORIZONTAL, 0, 0, 0, 6))
            empty = label(ctx, "Список сообщений пуст\nВыберите участника сверху и напишите текст ниже", 12.5, alpha(self.ink, 0.56),)
            empty.setSingleLine(False); empty.setGravity(Gravity.CENTER); emp_box.addView(empty, LayoutHelper.createLinear(-1, -2))
            box_v.addView(emp_box, LayoutHelper.createLinear(-1, -2)); self._sync_msg_scroll_height()
            if self.host_sheet is not None: self.host_sheet._sync_custom_scroll_height()
            return
        prev_sender = None
        for idx, item in enumerate(self.messages):
            p = self._find_p(item.participant_uid); pname = p.name if p is not None else "Участник"
            pcol = _custom_p_color(p) if p is not None else self.accent; cur_sender = (item.participant_uid, bool(item.out))
            has_rep = (item.reply_to_uid is not None or item.ext_reply is not None or item.reply_override is not None)
            is_grouped = (prev_sender == cur_sender and not has_rep); prev_sender = cur_sender
            row_wrap = linear(ctx, vertical=False, gravity=Gravity.RIGHT if item.out else Gravity.LEFT)
            card = linear(ctx, vertical=True); card.setPadding(dp(11), dp(8), dp(11), dp(8))
            card_fill = alpha(self.accent, 0.19) if item.out else alpha(self.ink, 0.08)
            radii = (16, 16, 5, 16) if item.out else (16, 16, 16, 5); card.setBackground(rounded_radii(card_fill, radii))
            head = linear(ctx, gravity=Gravity.CENTER_VERTICAL); t_str = time.strftime("%H:%M", time.localtime(item.date))
            if not is_grouped:
                head.addView(self._participant_avatar_view(p, 17, 9), LayoutHelper.createLinear(17, 17, Gravity.CENTER_VERTICAL, 0, 0, 6, 0))
            head.addView(label(ctx, pname, 12.5, pcol, bold=True), LinearLayout.LayoutParams(0, -2, 1.0),)
            if item.media:
                inv_tag = " ↑" if (item.invert_media and item.text.strip()) else (" ↓" if item.text.strip() else "")
                mbadge = label(ctx, f"📎{len(item.media)}/{MAX_CUSTOM_MEDIA}{inv_tag} · ", 11.5, alpha(self.ink, 0.72), bold=True)
                head.addView(mbadge, LayoutHelper.createLinear(-2, -2)); hs = self.host_sheet
                if hs is not None and hs.slot_frames:
                    akeys = self._item_anim_keys(item); f_vals = [hs.slot_frames[k] for k in akeys if hs.slot_frames.get(k, 0) > 0]
                    if f_vals:
                        f_tag = f"⏱{f_vals[0] / 1000.0:.1f}с · " if len(f_vals) == 1 else f"⏱{len(f_vals)}к · "
                        head.addView(label(ctx, f_tag, 11.5, self.accent, bold=True), LayoutHelper.createLinear(-2, -2))
            if item.entities: head.addView(label(ctx, "Aa · ", 11.5, self.accent, bold=True), LayoutHelper.createLinear(-2, -2))
            head.addView(label(ctx, t_str, 11.5, alpha(self.ink, 0.54)), LayoutHelper.createLinear(-2, -2))
            card.addView(head, LayoutHelper.createLinear(-1, -2))
            rep_label = ""
            if item.reply_to_uid is not None:
                rm = self._find_m(item.reply_to_uid)
                if rm is not None:
                    rp = self._find_p(rm.participant_uid)
                    if item.reply_override is not None: rtxt = str(item.reply_override[0] or "")
                    elif item.ext_reply and item.ext_reply[0] is not None and (int(getattr(item.ext_reply[0], "flags", 0) or 0) & 64) and getattr(item.ext_reply[0], "quote_text", None) is not None:
                        rtxt = str(item.ext_reply[0].quote_text or "")
                    else: rtxt = rm.text or (f"[{len(rm.media)} медиа]" if rm.media else "Сообщение")
                    rep_label = f"{rp.name if rp else ''}: {rtxt.replace(chr(10), ' ')[:42]}"
            elif item.ext_reply is not None or item.reply_override is not None:
                ext_rt, ext_rmo = item.ext_reply if item.ext_reply is not None else (None, None)
                if item.reply_override is not None: rtxt = str(item.reply_override[0] or "")
                elif ext_rt is not None and (int(getattr(ext_rt, "flags", 0) or 0) & 64) and getattr(ext_rt, "quote_text", None) is not None:
                    rtxt = str(ext_rt.quote_text or "")
                elif ext_rmo is not None:
                    rtxt = str(getattr(ext_rmo, "caption", None) or getattr(ext_rmo, "messageText", None)
                               or getattr(getattr(ext_rmo, "messageOwner", None), "message", None) or "Сообщение")
                else: rtxt = "Сообщение"
                rname = safe(lambda: getattr(ext_rmo, "customReplyName", None) or getattr(ext_rmo, "customName", None), "") or "Ответ"
                rep_label = f"{rname}: {rtxt.replace(chr(10), ' ')[:42]}"
            if rep_label:
                r_wrap = linear(ctx, gravity=Gravity.CENTER_VERTICAL); r_wrap.setPadding(dp(7), dp(4), dp(7), dp(4))
                r_wrap.setBackground(rounded(alpha(self.accent, 0.13), 7)); bar = View(ctx); bar.setBackgroundColor(self.accent)
                r_wrap.addView(bar, LayoutHelper.createLinear(3, 14, Gravity.CENTER_VERTICAL, 0, 0, 6, 0))
                r_lbl = label(ctx, rep_label, 11.5, alpha(self.ink, 0.78)); r_lbl.setMaxLines(1)
                r_lbl.setEllipsize(TextUtils.TruncateAt.END); r_wrap.addView(r_lbl, LinearLayout.LayoutParams(0, -2, 1.0))
                card.addView(r_wrap, LayoutHelper.createLinear(-1, -2, 0, 4, 0, 0))
            if item.media:
                m_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
                for m_item in item.media[:4]:
                    thumb = ImageView(ctx); thumb.setScaleType(ImageView.ScaleType.CENTER_CROP)
                    thumb.setBackground(rounded(alpha(self.ink, 0.10), 7)); thumb.setClipToOutline(True); bmp = self._thumb_bmp(m_item)
                    if bmp is not None: thumb.setImageBitmap(bmp)
                    else:
                        ic = (("msg_sticker_solar", "msg_sticker", "msg_photos") if m_item.kind == "sticker" else
                              ("msg_voice_microphone", "msg_voice", "msg_photos") if m_item.kind == "voice" else
                              ("msg_video", "msg_photos") if m_item.kind == "round" else
                              ("msg_filehq_solar", "msg_filehq", "msg_photos") if m_item.kind == "document" else
                              ("msg_photos",))
                        thumb.setImageResource(icon_res(*ic)); thumb.setColorFilter(alpha(self.ink, 0.65))
                    m_row.addView(thumb, LayoutHelper.createLinear(34, 34, Gravity.CENTER_VERTICAL, 0, 0, 5, 0))
                if len(item.media) == 1 and item.media[0].kind in ("sticker", "voice", "round", "document"):
                    m0 = item.media[0]
                    if m0.kind == "sticker": mdesc = f"Стикер {m0.emoji}".strip()
                    elif m0.kind == "voice": mdesc = f"Голосовое · {m0.duration // 60}:{m0.duration % 60:02d}"
                    elif m0.kind == "round": mdesc = f"Кружок · {m0.duration // 60}:{m0.duration % 60:02d}"
                    else: mdesc = f"{m0.file_name or 'Файл'} · {size_text(m0.file_size)}"
                    dlbl = label(ctx, mdesc, 12.5, alpha(self.ink, 0.80), bold=True)
                    dlbl.setMaxLines(1); dlbl.setEllipsize(TextUtils.TruncateAt.END)
                    m_row.addView(dlbl, LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 3, 0, 0, 0))
                elif len(item.media) > 4:
                    m_row.addView(label(ctx, f"+{len(item.media) - 4}", 12, alpha(self.ink, 0.72), bold=True),
                                 LayoutHelper.createLinear(-2, -2, Gravity.CENTER_VERTICAL, 2, 0, 0, 0))
                card.addView(m_row, LayoutHelper.createLinear(-1, -2, 0, 5, 0, 0))
            if item.text.strip():
                blbl = label(ctx, item.text, 14, self.ink); blbl.setSingleLine(False); blbl.setMaxLines(4)
                blbl.setEllipsize(TextUtils.TruncateAt.END); card.addView(blbl, LayoutHelper.createLinear(-1, -2, 0, 4, 0, 0))
            self._clickable(card, lambda v, mu=item.uid: self.on_message_tap(mu))
            if getattr(self, "msg_hold", None) is not None: card.setOnTouchListener(self.msg_hold)
            c_lp = LinearLayout.LayoutParams(-1, -2)
            if item.out: c_lp.leftMargin = dp(36)
            else: c_lp.rightMargin = dp(36)
            row_wrap.addView(card, c_lp)
            w_lp = LinearLayout.LayoutParams(-1, -2)
            if idx: w_lp.topMargin = dp(4 if is_grouped else 8)
            box_v.addView(row_wrap, w_lp)
        self._sync_msg_scroll_height()
        if self.host_sheet is not None: self.host_sheet._sync_custom_scroll_height()
        if scroll_end and self.msg_scroll is not None:
            self.msg_scroll.post(Runnable(lambda: safe(lambda: self.msg_scroll.fullScroll(View.FOCUS_DOWN))))
    def refresh_media_strip(self):
        strip = self.media_strip
        if strip is None: return
        strip.removeAllViews(); self.refresh_composer_meta(); bar = self.strip_bar if self.strip_bar is not None else strip
        if not self.draft_media: bar.setVisibility(View.GONE); self._relayout(); return
        bar.setVisibility(View.VISIBLE); strip.setVisibility(View.VISIBLE); ctx = self.activity
        for idx, m in enumerate(self.draft_media):
            box_item = FrameLayout(ctx); box_item.setDescendantFocusability(ViewGroup.FOCUS_BLOCK_DESCENDANTS)
            box_item.setBackground(rounded(alpha(self.ink, 0.12), 9)); box_item.setClipToOutline(True); iv = ImageView(ctx)
            iv.setScaleType(ImageView.ScaleType.CENTER_CROP); bmp = self._thumb_bmp(m)
            if bmp is not None: iv.setImageBitmap(bmp)
            else:
                ic = (("msg_sticker_solar", "msg_sticker", "msg_photos") if m.kind == "sticker" else
                      ("msg_voice_microphone", "msg_voice", "msg_photos") if m.kind == "voice" else
                      ("msg_video", "msg_photos") if m.kind == "round" else
                      ("msg_filehq_solar", "msg_filehq", "msg_photos") if m.kind == "document" else ("msg_photos",))
                iv.setScaleType(ImageView.ScaleType.CENTER_INSIDE); iv.setImageResource(icon_res(*ic))
                iv.setColorFilter(alpha(self.ink, 0.72))
            box_item.addView(iv, LayoutHelper.createFrame(-1, -1))
            b_tag = {"gif": "GIF", "video": "VID", "sticker": "STK", "voice": f"{m.duration}с", "round": "КРГ", "document": "ФАЙЛ"}.get(m.kind)
            if b_tag:
                badge = label(ctx, b_tag, 8.5, Color.WHITE, bold=True)
                badge.setPadding(dp(4), dp(1), dp(4), dp(1)); badge.setBackground(rounded(Color.argb(0xA8, 0, 0, 0), 4))
                box_item.addView(badge, LayoutHelper.createFrame(-2, -2, Gravity.BOTTOM | Gravity.START, 3, 0, 0, 3))
            x_lbl = label(ctx, "✕", 10, Color.WHITE, bold=True); x_lbl.setGravity(Gravity.CENTER)
            x_lbl.setBackground(rounded(Color.argb(0xC0, 0, 0, 0), 9))
            box_item.addView(x_lbl, LayoutHelper.createFrame(18, 18, Gravity.TOP | Gravity.END, 0, 2, 2, 0))
            self._clickable(box_item, lambda v, i=idx: self.remove_draft_media(i)); lp = LinearLayout.LayoutParams(dp(48), dp(48))
            lp.rightMargin = dp(6); strip.addView(box_item, lp)
        self._relayout(); run_on_ui_thread(self._relayout, 60)
    def refresh_reply_bar(self):
        if self.reply_bar is None: return
        if self.draft_reply_uid is None: self.reply_bar.setVisibility(View.GONE); return
        rm = self._find_m(self.draft_reply_uid)
        if rm is None: self.draft_reply_uid = None; self.reply_bar.setVisibility(View.GONE); return
        rp = self._find_p(rm.participant_uid)
        preview = (rm.text or (f"{len(rm.media)} медиа" if rm.media else "Сообщение")).replace("\n", " ")[:48]
        self.reply_label.setText(f"Ответ на {rp.name if rp else ''}: {preview}"); self.reply_bar.setVisibility(View.VISIBLE)
    def set_reply(self, msg_uid): self.draft_reply_uid = msg_uid; self.refresh_reply_bar()
    def remove_draft_media(self, idx):
        if 0 <= idx < len(self.draft_media): self.draft_media.pop(idx); self.refresh_media_strip()
    def _send_instant_media(self, media_item, target_msg_uid=None, caption=""):
        if target_msg_uid is not None:
            m = self._find_m(target_msg_uid)
            if m is None: return
            if media_item.kind in ("sticker", "round"):
                m.media = [media_item]; m.text = ""; m.entities = []; m.invert_media = False
            else:
                m.media = (m.media + [media_item])[:MAX_CUSTOM_MEDIA]
            self.notify_changed()
            return
        p = self._find_p(self.active_p_uid) or (self.participants[0] if self.participants else None)
        if p is None: return
        last_date = self.messages[-1].date if self.messages else int(time.time())
        item = CustomMsgItem(
            self._next_m_uid, p.uid, p.out, "" if media_item.kind in ("sticker", "round") else str(caption or ""),
            last_date + 15, reply_to_uid=self.draft_reply_uid, media=[media_item],
        )
        self._next_m_uid += 1; self.messages.append(item)
        self.draft_reply_uid = None
        self.notify_changed(scroll_end=True)
    def open_attach_menu(self, target_msg_uid=None):
        options = (
            ("media", "Фото / Видео / GIF", ("msg_photos",)),
            ("sticker", "Стикер (из Telegram или файла)", ("msg_sticker_solar", "msg_sticker")),
            ("voice", "Голосовое сообщение", ("msg_voice_microphone", "msg_voice")),
            ("round", "Видеосообщение (кружок)", ("msg_video", "msg_videocall")),
            ("file", "Файл / Документ", ("msg_filehq_solar", "msg_filehq")),
        )
        def chosen(kind):
            if kind == "media": self.pick_draft_media(target_msg_uid=target_msg_uid)
            elif kind == "sticker": self.open_sticker_picker(target_msg_uid=target_msg_uid)
            elif kind == "voice": self.prompt_voice_message(target_msg_uid=target_msg_uid)
            elif kind == "round": self.pick_round_video(target_msg_uid=target_msg_uid)
            elif kind == "file": self.prompt_document_message(target_msg_uid=target_msg_uid)
        show_choice_dialog(self.activity, self.provider, "Прикрепить", options, chosen)
    def open_sticker_picker(self, target_msg_uid=None):
        """Telegram-style native sticker picker: Recent, Favorites, installed Telegram sticker sets + local file import."""
        ctx = self.activity; sets_list = []
        mdc = safe(lambda: MediaDataController.getInstance(jint(self.account))) if MediaDataController is not None else None
        if mdc is not None:
            safe(lambda: mdc.checkStickers(jint(0)))
            safe(lambda: mdc.loadRecents(jint(0), False, True, False))
            safe(lambda: mdc.loadRecents(jint(2), False, True, False))
            faves = safe(lambda: mdc.getRecentStickers(jint(2)))
            if faves is not None and safe(faves.size, 0) > 0:
                docs = [faves.get(i) for i in range(min(40, faves.size())) if faves.get(i) is not None]
                if docs: sets_list.append(("⭐ Избранные", docs, "fave"))
            recents = safe(lambda: mdc.getRecentStickers(jint(0)))
            if recents is not None and safe(recents.size, 0) > 0:
                docs = [recents.get(i) for i in range(min(40, recents.size())) if recents.get(i) is not None]
                if docs: sets_list.append(("🕘 Недавние", docs, "recent"))
            installed = safe(lambda: mdc.getStickerSets(jint(0)))
            if installed is not None and safe(installed.size, 0) > 0:
                for i in range(min(30, installed.size())):
                    ss = safe(lambda idx=i: installed.get(idx))
                    if ss is None: continue
                    s_docs = getattr(ss, "documents", None)
                    if s_docs is None or safe(s_docs.size, 0) <= 0: continue
                    st_info = getattr(ss, "set", None)
                    title = str(getattr(st_info, "title", None) or f"Пак #{i + 1}")
                    docs = [s_docs.get(j) for j in range(min(60, s_docs.size())) if s_docs.get(j) is not None]
                    if docs: sets_list.append((title, docs, ss))
        wrap = linear(ctx, vertical=True); wrap.setPadding(dp(14), dp(8), dp(14), dp(6))
        top_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
        file_btn = linear(ctx, gravity=Gravity.CENTER_VERTICAL); file_btn.setPadding(dp(11), dp(7), dp(12), dp(7))
        file_btn.setBackground(pressable(alpha(self.accent, 0.15), 14, alpha(self.accent, 0.28)))
        f_ic = ImageView(ctx); f_ic.setImageResource(icon_res("msg_photos", "msg_add")); f_ic.setColorFilter(self.accent)
        file_btn.addView(f_ic, LayoutHelper.createLinear(16, 16, Gravity.CENTER_VERTICAL, 0, 0, 6, 0))
        file_btn.addView(label(ctx, "Стикер из файла (.webp/.tgs/.webm/.png)", 12.5, self.accent, bold=True), LayoutHelper.createLinear(-2, -2))
        top_row.addView(file_btn, LinearLayout.LayoutParams(-1, -2))
        wrap.addView(top_row, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 8))
        dlg_ref = [None]
        def pick_local(_v=None):
            if dlg_ref[0] is not None: safe(dlg_ref[0].dismiss)
            self.pick_local_sticker(target_msg_uid=target_msg_uid)
        self._clickable(file_btn, pick_local)
        biv_cls, _ = _avatar_widget_classes()
        if not sets_list:
            emp = label(ctx, "Установленные стикерпаки Telegram ещё не загружены.\nНажмите кнопку выше, чтобы выбрать стикер из файлов.", 13, alpha(self.ink, 0.65))
            emp.setSingleLine(False); emp.setGravity(Gravity.CENTER); emp.setPadding(dp(12), dp(22), dp(12), dp(22))
            wrap.addView(emp, LayoutHelper.createLinear(-1, -2))
        else:
            tabs_scroll = HorizontalScrollView(ctx); tabs_scroll.setHorizontalScrollBarEnabled(False)
            tabs_scroll.setOverScrollMode(View.OVER_SCROLL_NEVER); tabs_row = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
            tab_views = []
            for ti, (st_title, st_docs, _) in enumerate(sets_list):
                short_t = (st_title[:16] + "…") if len(st_title) > 17 else st_title
                t_chip = label(ctx, short_t, 12, self.ink, bold=True)
                t_chip.setPadding(dp(11), dp(6), dp(11), dp(6))
                tlp = LinearLayout.LayoutParams(-2, -2)
                if ti: tlp.leftMargin = dp(6)
                tabs_row.addView(t_chip, tlp); tab_views.append(t_chip)
            tabs_scroll.addView(tabs_row, LayoutHelper.createFrame(-2, -2))
            wrap.addView(tabs_scroll, LayoutHelper.createLinear(-1, -2, 0, 0, 0, 8))
            grid_scroll = ScrollView(ctx); grid_scroll.setVerticalScrollBarEnabled(True)
            grid_scroll.setOverScrollMode(View.OVER_SCROLL_NEVER)
            grid_box = linear(ctx, vertical=True); grid_scroll.addView(grid_box, LayoutHelper.createFrame(-1, -2))
            grid_hold = Hold(grid_scroll); grid_scroll.setOnTouchListener(grid_hold)
            wrap.addView(grid_scroll, LayoutHelper.createLinear(-1, 290))
            def on_sticker_chosen(doc, parent_obj):
                if dlg_ref[0] is not None: safe(dlg_ref[0].dismiss)
                loader = safe(lambda: FileLoader.getInstance(jint(self.account)))
                if loader is not None:
                    safe(lambda: loader.loadFile(doc, parent_obj, jint(getattr(FileLoader, "PRIORITY_HIGH", 3)), jint(1)))
                st_item = make_tg_sticker_media_item(doc, self.account)
                self._send_instant_media(st_item, target_msg_uid=target_msg_uid)
            def render_pack(p_idx):
                for idx_t, tv in enumerate(tab_views):
                    on = (idx_t == p_idx)
                    tv.setBackground(pressable(self.accent if on else self.surface, 14, alpha(self.ink, 0.16)))
                    tv.setTextColor(self.btn_ink if on else alpha(self.ink, 0.80))
                grid_box.removeAllViews()
                _, docs, parent_obj = sets_list[p_idx]
                cols = 4
                for r0 in range(0, len(docs), cols):
                    row_v = linear(ctx, gravity=Gravity.CENTER_VERTICAL)
                    for c_i in range(cols):
                        idx_d = r0 + c_i
                        cell = FrameLayout(ctx); cell.setPadding(dp(4), dp(4), dp(4), dp(4))
                        clp = LinearLayout.LayoutParams(0, dp(72), 1.0)
                        if c_i: clp.leftMargin = dp(4)
                        if idx_d < len(docs):
                            doc = docs[idx_d]
                            cell.setBackground(pressable(alpha(self.ink, 0.05), 11, alpha(self.ink, 0.16)))
                            rendered_biv = False
                            if biv_cls is not None and ImageLocation is not None:
                                biv = safe(lambda: biv_cls(ctx))
                                if biv is not None:
                                    rec = safe(biv.getImageReceiver)
                                    if rec is not None: safe(lambda: rec.setCurrentAccount(jint(self.account)))
                                    safe(lambda: biv.setAspectFit(True))
                                    thumbs = getattr(doc, "thumbs", None)
                                    th_sz = safe(lambda: FileLoader.getClosestPhotoSizeWithSize(thumbs, jint(90))) if thumbs is not None else None
                                    doc_loc = safe(lambda d=doc: ImageLocation.getForDocument(d))
                                    th_loc = safe(lambda t=th_sz, d=doc: ImageLocation.getForDocument(t, d)) if th_sz is not None else None
                                    if th_loc is not None and doc_loc is not None:
                                        rendered_biv = bool(safe(lambda: (biv.setImage(doc_loc, "72_72", th_loc, "72_72", None, parent_obj), True), False))
                                    elif doc_loc is not None:
                                        rendered_biv = bool(safe(lambda: (biv.setImage(doc_loc, "72_72", None, parent_obj), True), False))
                                    if rendered_biv:
                                        biv.setClickable(False); biv.setFocusable(False)
                                        cell.addView(biv, LayoutHelper.createFrame(-1, -1, Gravity.CENTER))
                            if not rendered_biv:
                                alt = "🎭"
                                attrs = getattr(doc, "attributes", None)
                                if attrs is not None:
                                    for ai in range(_to_int(safe(attrs.size, 0), 0)):
                                        a = safe(lambda k=ai: attrs.get(k))
                                        if a is not None and getattr(a, "alt", None): alt = str(a.alt); break
                                el = label(ctx, alt, 26, self.ink); el.setGravity(Gravity.CENTER)
                                cell.addView(el, LayoutHelper.createFrame(-1, -1, Gravity.CENTER))
                            self._clickable(cell, lambda _v, d=doc, po=parent_obj: on_sticker_chosen(d, po))
                        row_v.addView(cell, clp)
                    rlp = LinearLayout.LayoutParams(-1, -2)
                    if r0: rlp.topMargin = dp(4)
                    grid_box.addView(row_v, rlp)
                safe(lambda: grid_scroll.scrollTo(0, 0))
            for ti, tv in enumerate(tab_views):
                self._clickable(tv, lambda _v, idx_t=ti: render_pack(idx_t))
            render_pack(0); wrap.setTag(grid_hold)
        dlg = AlertDialogBuilder(ctx, resources_provider=self.provider)
        dlg.set_title("Выбрать стикер"); dlg.set_view(wrap)
        dlg.set_negative_button("Закрыть", lambda d, _w: d.dismiss())
        dlg_ref[0] = dlg.show()
    def pick_local_sticker(self, target_msg_uid=None):
        def on_paths(paths):
            if not paths: return
            raw_dst = self.plugin.tmp_path(f"cstk_{int(time.time() * 1000)}")
            try:
                _, mh = self.plugin._stage_media_source(paths[0], raw_dst, VIDEO_LIMIT)
                item = probe_custom_media(raw_dst, mh, force_kind="sticker")
                mk = detect_media_kind(raw_dst, mh)[0]
                ext = ".tgs" if mk == "tgs" else (".webm" if mk == "video" else ".webp")
                final_dst = raw_dst + ext
                with suppress(OSError): os.replace(raw_dst, final_dst); item.path = final_dst
            except Exception as e:
                warn("custom sticker stage", e)
                run_on_ui_thread(lambda: self._error("Не удалось загрузить стикер")); return
            run_on_ui_thread(lambda: self._send_instant_media(item, target_msg_uid=target_msg_uid))
        self.plugin.open_custom_file_picker(
            CUSTOM_STICKER_REQUEST, mime_types=("image/*", "video/webm", "application/x-tgsticker", "application/gzip", "application/octet-stream"),
            on_picked=lambda paths: background(lambda: on_paths(paths), "Ошибка загрузки стикера"),
        )
    def prompt_voice_message(self, target_msg_uid=None):
        def on_dur(val):
            raw = str(val or "").strip()
            sec = 0
            try:
                if ":" in raw:
                    parts = raw.split(":")
                    sec = int(parts[0]) * 60 + int(parts[1])
                else:
                    sec = int(float(raw.replace(",", ".")))
            except Exception:
                return self._error("Укажите длительность, например 7 или 1:25")
            if sec < 1 or sec > 3600: return self._error("Длительность от 1 сек до 60 мин")
            v_item = make_voice_media_item(duration_sec=sec, seed=int(time.time() * 1000) & 0xFFFF)
            self._send_instant_media(v_item, target_msg_uid=target_msg_uid)
        self._prompt_input("Голосовое сообщение", "0:07", "Длительность (напр. 7 или 1:15)...", on_dur)
    def pick_round_video(self, target_msg_uid=None):
        def on_paths(paths):
            if not paths: return
            raw_dst = self.plugin.tmp_path(f"crnd_{int(time.time() * 1000)}")
            try:
                _, mh = self.plugin._stage_media_source(paths[0], raw_dst, VIDEO_LIMIT)
                item = probe_custom_media(raw_dst, mh, force_kind="round")
                final_dst = raw_dst + ".mp4"
                with suppress(OSError): os.replace(raw_dst, final_dst); item.path = final_dst
            except Exception as e:
                warn("custom round stage", e)
                run_on_ui_thread(lambda: self._error("Не удалось загрузить кружок")); return
            run_on_ui_thread(lambda: self._send_instant_media(item, target_msg_uid=target_msg_uid))
        self.plugin.open_image_picker(
            CUSTOM_ROUND_REQUEST, allow_video=True, max_select=1,
            on_multi_picked=lambda paths: background(lambda: on_paths(paths), "Ошибка загрузки кружка"),
        )
    def prompt_document_message(self, target_msg_uid=None):
        options = (
            ("custom_doc", "Указать имя файла вручную", ("msg_edit",)),
            ("pick_doc", "Выбрать файл с устройства", ("msg_filehq_solar", "msg_filehq")),
        )
        def chosen(mode):
            if mode == "custom_doc":
                def on_name(val):
                    fname = str(val or "").strip() or "document.pdf"
                    d_item = make_document_media_item(file_name=fname, file_size=248 * 1024)
                    if target_msg_uid is not None: self._send_instant_media(d_item, target_msg_uid=target_msg_uid)
                    else: self.draft_media = (self.draft_media + [d_item])[:MAX_CUSTOM_MEDIA]; self.refresh_media_strip()
                self._prompt_input("Файл / документ", "archive.zip", "Имя файла (напр. report.pdf)...", on_name)
            else:
                def on_paths(paths):
                    if not paths: return
                    raw_dst = self.plugin.tmp_path(f"cdoc_{int(time.time() * 1000)}")
                    try:
                        sz, mh = self.plugin._stage_media_source(paths[0], raw_dst, VIDEO_LIMIT)
                        src_name = os.path.basename(str(paths[0])) if isinstance(paths[0], str) and not str(paths[0]).startswith("content://") else "file.bin"
                        d_item = make_document_media_item(file_name=src_name, file_size=sz, path=raw_dst, mime_type=mh or "application/octet-stream")
                    except Exception as e:
                        warn("custom doc stage", e)
                        run_on_ui_thread(lambda: self._error("Не удалось загрузить файл")); return
                    def _apply():
                        if target_msg_uid is not None: self._send_instant_media(d_item, target_msg_uid=target_msg_uid)
                        else: self.draft_media = (self.draft_media + [d_item])[:MAX_CUSTOM_MEDIA]; self.refresh_media_strip()
                    run_on_ui_thread(_apply)
                self.plugin.open_custom_file_picker(
                    CUSTOM_FILE_REQUEST, mime_types=("*/*",),
                    on_picked=lambda paths: background(lambda: on_paths(paths), "Ошибка загрузки файла"),
                )
        show_choice_dialog(self.activity, self.provider, "Файл / Документ", options, chosen)
    def pick_draft_media(self, target_msg_uid=None):
        existing = self._find_m(target_msg_uid).media if target_msg_uid is not None else self.draft_media
        rem = MAX_CUSTOM_MEDIA - len(existing)
        if rem <= 0: return self._error(f"Максимум {MAX_CUSTOM_MEDIA} медиа в одном сообщении")
        def on_paths(paths):
            added = []
            for idx, src in enumerate(paths[:rem]):
                raw_dst = self.plugin.tmp_path(f"cm_{int(time.time() * 1000)}_{idx}")
                try:
                    _, mh = self.plugin._stage_media_source(src, raw_dst, VIDEO_LIMIT); item = probe_custom_media(raw_dst, mh)
                    ext = ".gif" if item.kind == "gif" else (".mp4" if item.kind == "video" else (".webp" if item.kind == "sticker" else ".jpg"))
                    final_dst = raw_dst + ext
                    with suppress(OSError): os.replace(raw_dst, final_dst); item.path = final_dst
                    added.append(item)
                except Exception as e: warn("custom media stage", e)
            if not added: run_on_ui_thread(lambda: self._error("Не удалось загрузить выбранные медиа")); return
            def apply_ui():
                if target_msg_uid is not None:
                    m = self._find_m(target_msg_uid)
                    if m is not None: m.media = (m.media + added)[:MAX_CUSTOM_MEDIA]; self.notify_changed()
                else: self.draft_media = (self.draft_media + added)[:MAX_CUSTOM_MEDIA]; self.refresh_media_strip()
            run_on_ui_thread(apply_ui)
        self.plugin.open_image_picker(
            CUSTOM_MEDIA_REQUEST, allow_video=True, max_select=rem,
            on_multi_picked=lambda paths: background(lambda: on_paths(paths), "Ошибка загрузки медиа"),
        )
    def commit_draft(self):
        try:
            raw = self.input_box.getText() if self.input_box is not None else ""; txt = str(raw or "")
            if not txt.strip() and not self.draft_media: return self._error("Введите текст или прикрепите медиа")
            p = self._find_p(self.active_p_uid) or (self.participants[0] if self.participants else None)
            if p is None: return
            media_copy = list(self.draft_media)
            ents_copy = normalize_entities(self.draft_entities, len(utf16(txt))) if (txt and self.draft_entities) else []
            invert_copy = bool(self.draft_invert and media_copy and txt.strip())
            last_date = self.messages[-1].date if self.messages else int(time.time())
            item = CustomMsgItem(
                self._next_m_uid, p.uid, p.out, txt,
                last_date + 15, reply_to_uid=self.draft_reply_uid, media=media_copy,
                entities=ents_copy, invert_media=invert_copy,
            )
            self._next_m_uid += 1; self.messages.append(item)
            if self.input_box is not None: self.input_box.setText("")
            self.draft_media = []; self.draft_reply_uid = None; self.draft_invert = False; self.draft_entities = []
            self.notify_changed(scroll_end=True)
        except Exception as e: warn("commit draft", traceback.format_exc()); self._error(f"Не удалось добавить: {str(e)[:60]}")
    def clear_messages(self):
        self.messages.clear(); self.draft_media.clear(); self.draft_reply_uid = None; self.draft_invert = False
        self.draft_entities = []
        if self.host_sheet is not None:
            if self.host_sheet.redactions is not None: self.host_sheet.redactions.clear()
            self.host_sheet.slot_frames.clear(); self.host_sheet.frame_ms = 0
        self.notify_changed()
    def _prompt_input(self, title, initial, hint, on_ok, multiline=False, allow_empty=False, initial_entities=None, with_format=False):
        ctx = self.activity
        lcols = (
            self._color(Theme.key_dialogInputField, alpha(self.ink, 0.3)),
            self._color(Theme.key_dialogInputFieldActivated, self.accent),
            self._color(Theme.key_text_RedRegular, Color.RED),
        )
        wrap, edit, get_value = create_formatted_editor(
            ctx, self.provider, initial, hint, self.ink, self.accent,
            initial_entities=initial_entities, multiline=multiline, allow_formatting=with_format,
            max_lines=8, on_error=self._error, line_colors=lcols,
        )
        wrap.setPadding(dp(20), dp(10), dp(20), dp(6)); edit.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 16.0)
        if multiline: safe(lambda: edit.setMinLines(2))
        if with_format:
            h = label(ctx, "Выделите текст или примените ко всему · есть сворачиваемая цитата", 11.5, alpha(self.ink, 0.55))
            h.setSingleLine(False); wrap.addView(h, LayoutHelper.createLinear(-1, -2, 0, 8, 0, 0))
        dlg = AlertDialogBuilder(ctx, resources_provider=self.provider); dlg.set_title(title); dlg.set_view(wrap)
        def on_save(_d, _w):
            val, ents, sig = get_value()
            if not allow_empty and not val.strip(): return self._error("Поле не может быть пустым")
            safe(lambda: AndroidUtilities.hideKeyboard(edit)); dlg.dismiss()
            if with_format: on_ok(val, ents, sig)
            else: on_ok(val)
        dlg.set_positive_button("Сохранить", on_save)
        dlg.set_negative_button("Отмена", lambda d, _w: (safe(lambda: AndroidUtilities.hideKeyboard(edit)), d.dismiss()))
        _focus_edit_dialog(dlg, edit)
    def on_participant_tap(self, p_uid):
        if self.active_p_uid != p_uid: self.active_p_uid = p_uid; self.refresh_participants(); self.refresh_composer_meta(); return
        p = self._find_p(p_uid)
        if p is None: return
        options = [
            ("rename", "Изменить имя", ("msg_edit",)),
            ("avatar", "Установить аватар", ("msg_photos",)),
            ("side", f"Сделать {'входящим ←' if p.out else 'исходящим →'}", ("msg_forward",)),
            ("peer", "Выбрать профиль Telegram", ("msg_contacts_name",)),
            ("save_db", "Обновить профиль в БД" if getattr(p, "profile_id", None) else "Сохранить профиль в БД",
             ("msg_pin", "msg_contacts_name")),
        ]
        if len(self.participants) > 1: options.append(("delete", "Удалить участника", ("msg_delete",)))
        def chosen(act):
            if act == "rename":
                def do_rename(val):
                    p.name = val.strip() or p.name
                    if p.peer_obj is not None: p.peer_obj = None; p.kind = "user"; p.peer_id = self._next_p_uid; self._next_p_uid += 1
                    self.notify_changed()
                self._prompt_input("Имя участника", p.name, "Имя...", do_rename)
            elif act == "avatar":
                self.plugin.refs["custom_avatar_cb"] = lambda path: (
                    setattr(p, "avatar_path", path), self.avatar_cache.pop(path, None), run_on_ui_thread(self.notify_changed))
                self.plugin.open_image_picker(CUSTOM_AVATAR_REQUEST, allow_video=False)
            elif act == "side":
                p.out = not p.out
                for m in self.messages:
                    if m.participant_uid == p.uid: m.out = p.out
                self.notify_changed()
            elif act == "peer":
                self.plugin.open_peer_picker(
                    self.activity, self.provider, "Участник из Telegram", self.account,
                    sheet=self.sheet, on_picked=lambda obj, _q: self._apply_peer(p, obj),
                )
            elif act == "save_db":
                rec = self.plugin.save_participant_profile(p, profile_id=getattr(p, "profile_id", None)); p.profile_id = rec["id"]
                if rec.get("avatar_path"): p.avatar_path = rec["avatar_path"]
                self._info(f"Профиль «{rec['name']}» сохранён")
            elif act == "delete":
                self.participants = [x for x in self.participants if x.uid != p.uid]
                if self.active_p_uid == p.uid and self.participants: self.active_p_uid = self.participants[0].uid
                self.notify_changed()
        show_choice_dialog(self.activity, self.provider, p.name, options, chosen)
    def _apply_peer(self, p, obj):
        kind, pid = peer_kind_and_id(obj)
        if not kind or not pid: return
        p.kind = kind; p.peer_id = pid; p.peer_obj = obj; p.name = peer_title(obj) or p.name
        p.avatar_path = None; run_on_ui_thread(self.notify_changed)
    def add_participant_menu(self):
        saved_cnt = len(self.plugin.get_saved_profiles())
        options = (
            ("db", f"Из сохранённых ({saved_cnt})", ("msg_openprofile", "msg_contacts_name")),
            ("custom", "Создать своего", ("msg_edit",)),
            ("tg", "Выбрать из Telegram", ("msg_contacts_name",)),
        )
        def chosen(mode):
            if mode == "db":
                self.plugin.open_saved_profiles_sheet(
                    self.activity, self.provider, self.account,
                    on_pick=self._add_saved_profile, sheet=self.sheet,
                )
            elif mode == "custom":
                self._prompt_input("Новый участник", "", "Имя участника...", lambda val: self._add_custom_participant(val),)
            else:
                self.plugin.open_peer_picker(
                    self.activity, self.provider, "Добавить участника", self.account,
                    sheet=self.sheet, on_picked=lambda obj, _q: self._add_tg_participant(obj),
                )
        show_choice_dialog(self.activity, self.provider, "Добавить участника", options, chosen)
    def _add_saved_profile(self, rec):
        if not rec: return
        existing = next((x for x in self.participants if getattr(x, "profile_id", None) == rec["id"]), None)
        av_path = rec.get("avatar_path") or None
        if av_path and not os.path.isfile(av_path): av_path = None
        tg_obj = cached_peer(self.account, rec["kind"], rec["peer_id"]) if (rec.get("is_tg") and rec.get("peer_id", 0) > 0) else None
        if existing is not None:
            existing.name = rec["name"]; existing.out = bool(rec["out"]); existing.avatar_path = av_path
            if tg_obj is not None: existing.peer_obj = tg_obj
            self.active_p_uid = existing.uid; self.notify_changed(); return
        pid = rec["peer_id"] if (rec.get("is_tg") and rec.get("peer_id", 0) > 0) else self._next_p_uid
        p = CustomParticipant(
            self._next_p_uid, rec["kind"], pid, rec["name"],
            out=bool(rec["out"]), peer_obj=tg_obj, avatar_path=av_path, profile_id=rec["id"],
        )
        self._next_p_uid += 1; self.participants.append(p); self.active_p_uid = p.uid; self.notify_changed(rerender=False)
    def _add_custom_participant(self, name):
        p = CustomParticipant(self._next_p_uid, "user", self._next_p_uid, name.strip() or "Участник", out=False); self._next_p_uid += 1
        self.participants.append(p); self.active_p_uid = p.uid; self.notify_changed(rerender=False)
    def _add_tg_participant(self, obj):
        kind, pid = peer_kind_and_id(obj)
        if not kind or not pid: return
        p = CustomParticipant(self._next_p_uid, kind, pid, peer_title(obj) or "Участник", out=False, peer_obj=obj)
        self._next_p_uid += 1; self.participants.append(p); self.active_p_uid = p.uid
        run_on_ui_thread(lambda: self.notify_changed(rerender=False))
    def _pick_sender_for_msg(self, m):
        options = [(str(p.uid), f"{'→' if p.out else '←'} {p.name}", ("msg_contacts_name",)) for p in self.participants]
        def chosen(uid_str):
            p = self._find_p(_to_int(uid_str, 0))
            if p is not None: m.participant_uid = p.uid; m.out = p.out; self.notify_changed()
        show_choice_dialog(self.activity, self.provider, "Отправитель сообщения", options, chosen)
    def _edit_time_dialog(self, m):
        cur_t = time.strftime("%H:%M", time.localtime(m.date))
        def apply_t(val):
            parts = val.strip().split(":")
            if len(parts) != 2: return BulletinHelper.show_error("Формат ЧЧ:ММ, например 14:30")
            try:
                hh, mm = int(parts[0]), int(parts[1])
                if not (0 <= hh <= 23 and 0 <= mm <= 59): raise ValueError()
                lt = time.localtime(m.date); old_date = m.date
                m.date = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, hh, mm, 0, lt.tm_wday, lt.tm_yday, lt.tm_isdst)))
                self._remap_item_date_keys(m, old_date, m.date); self.notify_changed()
            except Exception: self._error("Неверное время (ЧЧ:ММ)")
        self._prompt_input("Время сообщения", cur_t, "ЧЧ:ММ", apply_t)
    def on_message_tap(self, m_uid):
        idx = next((i for i, m in enumerate(self.messages) if m.uid == m_uid), -1)
        if idx < 0: return
        m = self.messages[idx]
        options = [
            ("edit", "Редактировать текст", ("msg_edit",)),
            ("media", f"Прикрепить / стикер ({len(m.media)}/{MAX_CUSTOM_MEDIA})", ("msg_input_attach2", "msg_photos")),
            ("reply", "Ответить на это сообщение", ("msg_reply",)),
            ("sender", "Сменить отправителя", ("msg_contacts_name",)),
            ("side", f"Сделать {'входящим ←' if m.out else 'исходящим →'}", ("msg_forward",)),
            ("time", "Изменить время", ("msg_contacts_time",)),
        ]
        if m.reply_to_uid is not None or m.ext_reply is not None or m.reply_override is not None:
            options.append(("clear_reply", "Убрать ответ", ("msg_delete",)))
        anim_keys = self._item_anim_keys(m)
        if m.media:
            if anim_keys and self.host_sheet is not None:
                sf = self.host_sheet.slot_frames; f_v = sf.get(anim_keys[0], self.host_sheet.frame_ms)
                f_lbl = f"Выбрать кадр ({f_v / 1000.0:.1f}с)..." if len(anim_keys) == 1 else f"Выбрать кадры ({len(anim_keys)} медиа)..."
                options.append(("pick_frame", f_lbl, ("msg_contacts_time", "msg_photos")))
            if any(x.kind in ("photo", "video", "gif") for x in m.media):
                options.append(("invert", "Текст сверху медиа ↑" if not m.invert_media else "Текст снизу медиа ↓",
                                ("msg_up" if not m.invert_media else "msg_down", "msg_edit")))
            options.append(("clear_media", "Удалить вложения", ("msg_delete",)))
        if idx > 0: options.append(("up", "Переместить вверх", ("msg_up", "ic_ab_other")))
        if idx < len(self.messages) - 1: options.append(("down", "Переместить вниз", ("msg_down", "ic_ab_other")))
        options.append(("delete", "Удалить сообщение", ("msg_delete",)))
        def chosen(act):
            red = self.host_sheet.redactions if self.host_sheet is not None else None
            if act == "edit":
                def apply_text(val, ents, _sig):
                    m.text = val; m.entities = list(ents or [])
                    if not val.strip(): m.invert_media = False
                    if red is not None:
                        k0 = self._item_key(m, 0); red.text_edits.pop(k0, None)
                        for src in ("text", "caption", "action"): red.clear_source_spans(k0, src)
                    for other in self.messages:
                        if other.reply_to_uid == m.uid: other.reply_override = None
                    self.notify_changed()
                self._prompt_input(
                    "Текст сообщения", m.text, "Текст...", apply_text,
                    multiline=True, allow_empty=bool(m.media),
                    initial_entities=m.entities, with_format=True,
                )
            elif act == "media": self.open_attach_menu(target_msg_uid=m.uid)
            elif act == "reply": self.set_reply(m.uid)
            elif act == "clear_reply":
                m.reply_to_uid = None; m.ext_reply = None; m.reply_override = None
                if red is not None: red.drop_reply_edit(self._item_key(m, 0))
                self.notify_changed()
            elif act == "sender": self._pick_sender_for_msg(m)
            elif act == "side": m.out = not m.out; self.notify_changed()
            elif act == "time": self._edit_time_dialog(m)
            elif act == "pick_frame":
                if self.host_sheet is not None: self.host_sheet.open_frame_picker(focus_key=(anim_keys[0] if anim_keys else None))
            elif act == "invert": m.invert_media = not m.invert_media; self.notify_changed()
            elif act == "clear_media":
                if red is not None:
                    red.clear_source_spans(self._item_key(m, 0), "caption")
                    for si in range(1, len(m.media)): red.drop_key(self._item_key(m, si))
                if self.host_sheet is not None:
                    for si in range(max(1, len(m.media))): self.host_sheet.slot_frames.pop(self._item_key(m, si), None)
                m.media.clear(); m.invert_media = False; self.notify_changed()
            elif act == "up" and idx > 0:
                self.messages[idx - 1], self.messages[idx] = self.messages[idx], self.messages[idx - 1]; self.notify_changed()
            elif act == "down" and idx < len(self.messages) - 1:
                self.messages[idx + 1], self.messages[idx] = self.messages[idx], self.messages[idx + 1]; self.notify_changed()
            elif act == "delete":
                self._drop_item_redactions(m); self.messages.pop(idx)
                for other in self.messages:
                    if other.reply_to_uid == m.uid: other.reply_to_uid = None; other.reply_override = None
                if self.draft_reply_uid == m.uid: self.draft_reply_uid = None
                self.notify_changed()
        show_choice_dialog(self.activity, self.provider, "Сообщение", options, chosen)

