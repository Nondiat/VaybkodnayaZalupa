from src.env import (ArrayList, ChatObject, ConnectionsManager, FileLoader, ImageLocation, Long, MessageObject, MessagesController, MessagesStorage, PLUGINS_QUEUE, RequestDelegate, TLRPC, UserConfig, UserObject, contextmanager, dynamic_proxy, is_action, jint, re, run_on_queue, run_on_ui_thread, safe, suppress)
from src.redactions import (msg_key, utf16)
from src.entities import (COPY_FIELDS, apply_text_edits, build_quote_reply_index, clone_message_reply, find_reply_target_key, map_quote_edit, msg_source_text_u)

_REQ_REFS = set()
SENDER_COPY_FIELDS = COPY_FIELDS + (
    "grouped_id", "media", "message", "entities", "flags",
    "reply_markup", "via_bot_name", "invert_media", "attachPath",
)
FWD_COPY_FIELDS = (
    "flags", "from_id", "from_name", "date", "channel_post", "post_author",
    "saved_from_peer", "saved_from_msg_id", "saved_from_id", "saved_from_name",
    "saved_date", "saved_out", "psa_type", "imported",
)

class ReqCB(dynamic_proxy(RequestDelegate)):
    def __init__(self, fn): super().__init__(); self.fn = fn
    def run(self, response, error): safe(lambda: self.fn(response, error))

def parse_peer_query(raw):
    s = str(raw or "").strip()
    if not s: return None
    tg_user = re.match(r"^tg://user\?.*?id=(-?\d+)", s, re.I)
    if tg_user: uid = int(tg_user.group(1)); return ("id", abs(uid), "user" if uid > 0 else "chat")
    tg_res = re.match(r"^tg://resolve\?.*?domain=([A-Za-z0-9_]{3,64})", s, re.I)
    if tg_res: return ("username", tg_res.group(1), None)
    s = re.sub(r"^https?://", "", s, flags=re.I)
    link_c = re.match(r"^(?:t\.me|telegram\.me|telegram\.dog)/c/(\d+)(?:/\d+)?(?:[?#].*)?$", s, re.I)
    if link_c: return ("id", int(link_c.group(1)), "channel")
    link_u = re.match(r"^(?:t\.me|telegram\.me|telegram\.dog)/([A-Za-z0-9_]{3,64})(?:/.*|[?#].*)?$", s, re.I)
    if link_u: return ("username", link_u.group(1), None)
    if s.startswith("@"): s = s[1:].strip()
    if re.match(r"^-100\d+$", s): return ("id", int(s[4:]), "channel")
    if re.match(r"^-\d+$", s): return ("id", abs(int(s)), "chat")
    if re.match(r"^\d+$", s): val = int(s); return ("id", val, None) if val > 0 else None
    if re.match(r"^[A-Za-z0-9_]{3,64}$", s): return ("username", s, None)
    return None

def peer_kind_and_id(obj):
    if obj is None: return None
    pid = int(safe(lambda: obj.id, 0) or 0)
    if pid <= 0: return None
    if isinstance(obj, TLRPC.User): return "user", pid
    is_chan = safe(lambda: bool(ChatObject.isChannel(obj)), False) or isinstance(obj, (TLRPC.TL_channel, TLRPC.TL_channelForbidden))
    return ("channel" if is_chan else "chat"), pid

def peer_title(obj):
    if obj is None: return ""
    if isinstance(obj, TLRPC.User):
        return (str(safe(lambda: UserObject.getUserName(obj), "") or "").strip()
                or f"{getattr(obj, 'first_name', '') or ''} {getattr(obj, 'last_name', '') or ''}".strip()
                or f"User {obj.id}")
    return str(getattr(obj, "title", None) or "").strip() or f"Chat {obj.id}"

def peer_subtext(kind, peer_id, name="", obj=None):
    title = name or (peer_title(obj) if obj is not None else "")
    prefix = {"channel": "Канал", "chat": "Группа"}.get(kind, "Пользователь")
    uname = str(getattr(obj, "username", None) or "").strip() if obj is not None else ""
    if kind == "channel": shown_id = f"-100{peer_id}"
    elif kind == "chat": shown_id = f"-{peer_id}"
    else: shown_id = str(peer_id)
    parts = [prefix]
    if title: parts.append(title)
    if uname: parts.append(f"@{uname}")
    parts.append(shown_id); return " · ".join(parts)

def make_peer(kind, peer_id):
    if kind == "channel": peer = TLRPC.TL_peerChannel(); peer.channel_id = int(peer_id); return peer
    if kind == "chat": peer = TLRPC.TL_peerChat(); peer.chat_id = int(peer_id); return peer
    peer = TLRPC.TL_peerUser(); peer.user_id = int(peer_id); return peer

def cached_peer(account, kind, peer_id):
    pid = int(peer_id or 0)
    if pid <= 0: return None
    ctrl = safe(lambda: MessagesController.getInstance(jint(account)))
    storage = safe(lambda: MessagesStorage.getInstance(jint(account)))
    if kind == "user":
        obj = safe(lambda: ctrl.getUser(Long(pid))) if ctrl is not None else None
        if obj is None and pid == int(safe(lambda: UserConfig.getInstance(jint(account)).getClientUserId(), 0) or 0):
            obj = safe(lambda: UserConfig.getInstance(jint(account)).getCurrentUser())
        if obj is None and storage is not None:
            obj = safe(lambda: storage.getUserSync(pid))
            if obj is not None and ctrl is not None: safe(lambda: ctrl.putUser(obj, True))
        return obj
    obj = safe(lambda: ctrl.getChat(Long(pid))) if ctrl is not None else None
    if obj is None and storage is not None:
        obj = safe(lambda: storage.getChatSync(pid))
        if obj is not None and ctrl is not None: safe(lambda: ctrl.putChat(obj, True))
    return obj

def store_peer(account, obj, from_cache=False):
    if obj is None: return
    ctrl = safe(lambda: MessagesController.getInstance(jint(account)))
    if ctrl is not None:
        if isinstance(obj, TLRPC.User): safe(lambda: ctrl.putUser(obj, bool(from_cache)))
        else: safe(lambda: ctrl.putChat(obj, bool(from_cache)))
    if getattr(obj, "photo", None) is not None:
        loc = safe(lambda: ImageLocation.getForUserOrChat(jint(account), obj, ImageLocation.TYPE_SMALL))
        if loc is None: loc = safe(lambda: ImageLocation.getForUserOrChat(obj, ImageLocation.TYPE_SMALL))
        if loc is not None:
            loader = safe(lambda: FileLoader.getInstance(jint(account)))
            if loader is not None: safe(lambda: loader.loadFile(loc, obj, None, FileLoader.PRIORITY_HIGH, 1))

def ensure_peer_in_controller(account, kind, peer_id, display_name="", peer_obj=None):
    pid = int(peer_id or 0)
    if pid <= 0: return None
    ctrl = safe(lambda: MessagesController.getInstance(jint(account)))
    if peer_obj is not None: store_peer(account, peer_obj, from_cache=False); return peer_obj
    obj = cached_peer(account, kind, pid)
    if obj is not None:
        if display_name and kind == "user" and pid >= 900000000:
            with suppress(Exception): obj.first_name = display_name; obj.last_name = ""
        store_peer(account, obj, from_cache=True); return obj
    if kind == "user": stub = TLRPC.TL_user(); stub.id = pid; stub.first_name = display_name or f"User {pid}"
    elif kind == "channel": stub = TLRPC.TL_channel(); stub.id = pid; stub.title = display_name or f"Channel {pid}"; stub.broadcast = True
    else: stub = TLRPC.TL_chat(); stub.id = pid; stub.title = display_name or f"Chat {pid}"
    if ctrl is not None:
        if isinstance(stub, TLRPC.User): safe(lambda: ctrl.putUser(stub, True))
        else: safe(lambda: ctrl.putChat(stub, True))
    return stub

def resolve_peer_async(account, query, force_chat=False, on_done=None):
    parsed = parse_peer_query(query)
    if parsed is None:
        if on_done is not None: run_on_ui_thread(lambda: on_done(None, "Введите @username, ссылку t.me/... или Telegram ID"))
        return
    mode, val, hint = parsed; done = [False]
    def deliver(obj, err=None):
        if done[0]: return
        done[0] = True
        if obj is not None:
            store_peer(account, obj, from_cache=False)
            if on_done is not None: run_on_ui_thread(lambda o=obj: on_done(o, None))
        elif on_done is not None: msg_err = err or "Не удалось найти"; run_on_ui_thread(lambda e=msg_err: on_done(None, e))
    def send_tl(req, handler):
        ref = [None]
        def on_reply(res, err): _REQ_REFS.discard(ref[0]); handler(res, err)
        cb = ReqCB(on_reply); ref[0] = cb; _REQ_REFS.add(cb)
        try: ConnectionsManager.getInstance(jint(account)).sendRequest(req, cb)
        except Exception as e: _REQ_REFS.discard(cb); deliver(None, f"Ошибка запроса: {str(e)[:60]}")
    def work():
        ctrl = safe(lambda: MessagesController.getInstance(jint(account)))
        if mode == "username":
            if val.lower() in ("me", "self"):
                me = safe(lambda: UserConfig.getInstance(jint(account)).getCurrentUser())
                if me is not None: return deliver(me)
            req = TLRPC.TL_contacts_resolveUsername(); req.username = val
            def on_user_res(res, _err):
                if res is not None:
                    users = safe(lambda: res.users); chats = safe(lambda: res.chats)
                    if ctrl is not None:
                        if users is not None and users.size() > 0: safe(lambda: ctrl.putUsers(users, False))
                        if chats is not None and chats.size() > 0: safe(lambda: ctrl.putChats(chats, False))
                    peer = getattr(res, "peer", None); picked = None
                    if peer is not None:
                        if getattr(peer, "user_id", 0) and users is not None:
                            for i in range(users.size()):
                                if users.get(i).id == peer.user_id: picked = users.get(i); break
                        elif getattr(peer, "channel_id", 0) and chats is not None:
                            for i in range(chats.size()):
                                if chats.get(i).id == peer.channel_id: picked = chats.get(i); break
                        elif getattr(peer, "chat_id", 0) and chats is not None:
                            for i in range(chats.size()):
                                if chats.get(i).id == peer.chat_id: picked = chats.get(i); break
                    if picked is None and users is not None and users.size() > 0: picked = users.get(0)
                    if picked is None and chats is not None and chats.size() > 0: picked = chats.get(0)
                    if picked is not None: return deliver(picked)
                cached = safe(lambda: ctrl.getUserOrChat(val)) if ctrl is not None else None
                if cached is not None: return deliver(cached)
                deliver(None, f"Не найден @{val}")
            send_tl(req, on_user_res); return
        effective_hint = ("chat_any" if (force_chat and hint is None) else hint)
        def try_chat(allow_channel=False):
            local_c = cached_peer(account, "chat", val); req = TLRPC.TL_messages_getChats(); req.id.add(Long(int(val)))
            def on_chat_res(res, _err):
                chats = safe(lambda: res.chats) if res is not None else None
                if chats is not None and chats.size() > 0: return deliver(chats.get(0))
                if local_c is not None: return deliver(local_c)
                if allow_channel: try_channel(allow_chat=False)
                else: deliver(None, "Группа/канал с таким ID не найдены")
            send_tl(req, on_chat_res)
        def try_channel(allow_chat=True):
            local_ch = cached_peer(account, "channel", val); req = TLRPC.TL_channels_getChannels(); inp = TLRPC.TL_inputChannel()
            inp.channel_id = int(val); inp.access_hash = int(getattr(local_ch, "access_hash", 0) or 0) if local_ch is not None else 0
            req.id.add(inp)
            def on_chan_res(res, _err):
                chats = safe(lambda: res.chats) if res is not None else None
                if chats is not None and chats.size() > 0: return deliver(chats.get(0))
                if local_ch is not None: return deliver(local_ch)
                if allow_chat: try_chat(allow_channel=False)
                else: deliver(None, "Канал/группа с таким ID не найдены")
            send_tl(req, on_chan_res)
        if effective_hint == "channel": try_channel(allow_chat=False); return
        if effective_hint == "chat_any": try_channel(allow_chat=True); return
        if effective_hint == "chat": try_chat(allow_channel=True); return
        local_u = cached_peer(account, "user", val)
        if local_u is not None and getattr(local_u, "photo", None) is not None and getattr(local_u, "access_hash", 0):
            return deliver(local_u)
        req = TLRPC.TL_users_getUsers(); inp = TLRPC.TL_inputUser(); inp.user_id = int(val)
        inp.access_hash = int(getattr(local_u, "access_hash", 0) or 0) if local_u is not None else 0; req.id.add(inp)
        def on_u_res(res, _err):
            objs = safe(lambda: res.objects) if res is not None else None
            if objs is not None and objs.size() > 0:
                u = objs.get(0)
                if isinstance(u, TLRPC.User) and not getattr(u, "deleted", False) and (
                        getattr(u, "first_name", None) or getattr(u, "last_name", None) or getattr(u, "username", None)): return deliver(u)
            if local_u is not None: return deliver(local_u)
            if effective_hint is None: try_channel(allow_chat=True)
            else: deliver(None, "Пользователь с таким ID не найден")
        send_tl(req, on_u_res)
    run_on_queue(work, PLUGINS_QUEUE)

def peer_username(obj):
    if obj is None: return ""
    u = str(getattr(obj, "username", None) or "").strip()
    if u: return u
    ulist = getattr(obj, "usernames", None)
    if ulist is not None:
        sz = int(safe(ulist.size, 0) or 0)
        for i in range(sz):
            item = safe(lambda idx=i: ulist.get(idx))
            if item is not None and getattr(item, "active", True):
                val = str(getattr(item, "username", None) or "").strip()
                if val: return val
    return ""

def classify_peer_input(raw):
    """Classify user input into ('empty', '', None), ('id', int_id, hint), or ('username', clean_query, None)."""
    s = str(raw or "").strip()
    if not s or s == "@": return ("empty", "", None)
    tg_user = re.match(r"^tg://user\?.*?id=(-?\d+)", s, re.I)
    if tg_user:
        uid = int(tg_user.group(1))
        return ("id", abs(uid), "user" if uid > 0 else "chat") if uid != 0 else ("empty", "", None)
    tg_res = re.match(r"^tg://resolve\?.*?domain=([A-Za-z0-9_]{1,64})", s, re.I)
    if tg_res: return ("username", tg_res.group(1), None)
    s_no_proto = re.sub(r"^https?://", "", s, flags=re.I)
    link_c = re.match(r"^(?:t\.me|telegram\.me|telegram\.dog)/c/(\d+)(?:/\d+)?(?:[?#].*)?$", s_no_proto, re.I)
    if link_c:
        cid = int(link_c.group(1))
        return ("id", cid, "channel") if cid > 0 else ("empty", "", None)
    link_u = re.match(r"^(?:t\.me|telegram\.me|telegram\.dog)/([A-Za-z0-9_]{1,64})(?:/.*|[?#].*)?$", s_no_proto, re.I)
    if link_u: return ("username", link_u.group(1), None)
    if re.match(r"^-100\d+$", s):
        val = int(s[4:])
        return ("id", val, "channel") if val > 0 else ("empty", "", None)
    if re.match(r"^-\d+$", s):
        val = abs(int(s))
        return ("id", val, "chat") if val > 0 else ("empty", "", None)
    if re.match(r"^\d+$", s):
        val = int(s)
        return ("id", val, None) if val > 0 else ("empty", "", None)
    clean = s[1:].strip() if s.startswith("@") else s
    if not clean: return ("empty", "", None)
    return ("username", clean, None)

def score_peer_match(obj, query, from_server=False):
    """Score a User/Chat object against a username/name query (higher = closer match)."""
    q = str(query or "").strip().lstrip("@").lower()
    if not q or obj is None: return 0
    if getattr(obj, "deleted", False): return 0
    uname = peer_username(obj).lower()
    unames = [uname] if uname else []
    ulist = getattr(obj, "usernames", None)
    if ulist is not None:
        sz = int(safe(ulist.size, 0) or 0)
        for i in range(sz):
            item = safe(lambda idx=i: ulist.get(idx))
            if item is not None and getattr(item, "active", True):
                v = str(getattr(item, "username", None) or "").strip().lower()
                if v and v not in unames: unames.append(v)
    best = 0
    for u in unames:
        if u == q: best = max(best, 1000)
        elif u.startswith(q): best = max(best, 800 - min(200, len(u) - len(q)))
        else:
            pos = u.find(q)
            if pos >= 0: best = max(best, 600 - min(150, pos * 10 + (len(u) - len(q))))
    title = peer_title(obj).lower()
    if title:
        if title == q: best = max(best, 450)
        elif title.startswith(q): best = max(best, 400)
        elif any(w.startswith(q) for w in title.split()): best = max(best, 260)
        elif q in title: best = max(best, 160)
    if best == 0 and from_server: best = 50
    if best > 0 and isinstance(obj, TLRPC.User): best += 40
    return best

def search_peers_local(account, query, limit=5):
    """Search locally cached Telegram users and dialogs immediately (0ms latency)."""
    q = str(query or "").strip().lstrip("@").lower()
    if not q: return []
    ctrl = safe(lambda: MessagesController.getInstance(jint(account)))
    if ctrl is None: return []
    candidates = {}
    def consider(obj):
        if obj is None: return
        info = peer_kind_and_id(obj)
        if info is None or info in candidates: return
        sc = score_peer_match(obj, q, from_server=False)
        if sc > 0: candidates[info] = (sc, obj)
    me = safe(lambda: UserConfig.getInstance(jint(account)).getCurrentUser())
    if me is not None: consider(me)
    users_map = safe(ctrl.getUsers)
    if users_map is not None:
        vals = safe(users_map.values)
        if vals is not None:
            it = safe(vals.iterator)
            cnt = 0
            while it is not None and cnt < 4000 and safe(it.hasNext, False):
                u = safe(it.next); cnt += 1
                if u is not None: consider(u)
    dialogs = safe(ctrl.getAllDialogs)
    if dialogs is not None:
        dsz = min(300, int(safe(dialogs.size, 0) or 0))
        for i in range(dsz):
            d = safe(lambda idx=i: dialogs.get(idx))
            did = int(getattr(d, "id", 0) or 0) if d is not None else 0
            if did == 0: continue
            if did > 0: consider(safe(lambda x=did: ctrl.getUser(Long(x))))
            else: consider(safe(lambda x=-did: ctrl.getChat(Long(x))))
    ranked = sorted(candidates.values(), key=lambda pair: (-pair[0], len(peer_username(pair[1]) or peer_title(pair[1]))))
    return [obj for _, obj in ranked[:max(1, int(limit))]]

def search_peers_by_username_async(account, query, limit=5, on_partial=None, on_done=None):
    """Search Telegram usernames like native @mention autocomplete, returning top `limit` closest matches."""
    q = str(query or "").strip().lstrip("@")
    lim = max(1, int(limit or 5))
    if not q:
        if on_done is not None: run_on_ui_thread(lambda: on_done([], None))
        return
    done = [False]
    def finish(items, err=None):
        if done[0]: return
        done[0] = True
        for o in items: store_peer(account, o, from_cache=False)
        if on_done is not None: run_on_ui_thread(lambda res=list(items), e=err: on_done(res, e))
    def work():
        local_hits = search_peers_local(account, q, limit=lim)
        if local_hits and on_partial is not None:
            run_on_ui_thread(lambda res=list(local_hits): on_partial(res))
        if len(q) < 2:
            finish(local_hits, None); return
        ctrl = safe(lambda: MessagesController.getInstance(jint(account)))
        req = TLRPC.TL_contacts_search(); req.q = q; req.limit = jint(max(10, lim * 3))
        ref = [None]
        def on_reply(res, err):
            _REQ_REFS.discard(ref[0])
            merged = {}
            def add_obj(obj, srv=False):
                if obj is None or getattr(obj, "deleted", False): return
                info = peer_kind_and_id(obj)
                if info is None: return
                sc = score_peer_match(obj, q, from_server=srv)
                if sc <= 0: return
                prev = merged.get(info)
                if prev is None or sc > prev[0]: merged[info] = (sc, obj)
            for o in local_hits: add_obj(o, srv=False)
            if res is not None:
                users = safe(lambda: res.users); chats = safe(lambda: res.chats)
                if ctrl is not None:
                    if users is not None and users.size() > 0: safe(lambda: ctrl.putUsers(users, False))
                    if chats is not None and chats.size() > 0: safe(lambda: ctrl.putChats(chats, False))
                u_by_id = {}; c_by_id = {}
                if users is not None:
                    for i in range(users.size()):
                        u = safe(lambda idx=i: users.get(idx))
                        if u is not None: u_by_id[int(getattr(u, "id", 0) or 0)] = u
                if chats is not None:
                    for i in range(chats.size()):
                        c = safe(lambda idx=i: chats.get(idx))
                        if c is not None: c_by_id[int(getattr(c, "id", 0) or 0)] = c
                def add_peer_list(plist):
                    if plist is None: return
                    for i in range(int(safe(plist.size, 0) or 0)):
                        pr = safe(lambda idx=i: plist.get(idx))
                        if pr is None: continue
                        uid = int(getattr(pr, "user_id", 0) or 0)
                        cid = int(getattr(pr, "channel_id", 0) or 0) or int(getattr(pr, "chat_id", 0) or 0)
                        if uid and uid in u_by_id: add_obj(u_by_id[uid], srv=True)
                        elif cid and cid in c_by_id: add_obj(c_by_id[cid], srv=True)
                add_peer_list(getattr(res, "my_results", None))
                add_peer_list(getattr(res, "results", None))
                for u in u_by_id.values(): add_obj(u, srv=True)
                for c in c_by_id.values(): add_obj(c, srv=True)
            def rank_top():
                ranked = sorted(merged.values(), key=lambda pair: (-pair[0], len(peer_username(pair[1]) or peer_title(pair[1]))))
                return [obj for _, obj in ranked[:lim]]
            top = rank_top()
            has_exact = any(peer_username(o).lower() == q.lower() for o in top)
            if not has_exact and re.match(r"^[A-Za-z0-9_]{4,64}$", q):
                rreq = TLRPC.TL_contacts_resolveUsername(); rreq.username = q
                rref = [None]
                def on_exact(eres, _eerr):
                    _REQ_REFS.discard(rref[0])
                    if eres is not None:
                        eu = safe(lambda: eres.users); ec = safe(lambda: eres.chats)
                        if ctrl is not None:
                            if eu is not None and eu.size() > 0: safe(lambda: ctrl.putUsers(eu, False))
                            if ec is not None and ec.size() > 0: safe(lambda: ctrl.putChats(ec, False))
                        if eu is not None and eu.size() > 0: add_obj(eu.get(0), srv=True)
                        elif ec is not None and ec.size() > 0: add_obj(ec.get(0), srv=True)
                    finish(rank_top(), None)
                rcb = ReqCB(on_exact); rref[0] = rcb; _REQ_REFS.add(rcb)
                try: ConnectionsManager.getInstance(jint(account)).sendRequest(rreq, rcb); return
                except Exception: _REQ_REFS.discard(rcb)
            finish(top, None)
        cb = ReqCB(on_reply); ref[0] = cb; _REQ_REFS.add(cb)
        try: ConnectionsManager.getInstance(jint(account)).sendRequest(req, cb)
        except Exception as e: _REQ_REFS.discard(cb); finish(local_hits, str(e)[:60])
    run_on_queue(work, PLUGINS_QUEUE)

def clone_with_sender(msg, account, peer, clear_saved=False):
    owner = msg.messageOwner; clone = TLRPC.TL_message()
    for name in SENDER_COPY_FIELDS:
        if hasattr(owner, name) and hasattr(clone, name):
            with suppress(Exception): setattr(clone, name, getattr(owner, name))
    clone.from_id = peer; clone.flags = jint(int(owner.flags) | TLRPC.MESSAGE_FLAG_HAS_FROM_ID)
    if clear_saved:
        clone.post = False; clone.post_author = None; clone.from_rank = None; fwd = getattr(owner, "fwd_from", None)
        if fwd is not None and (getattr(fwd, "saved_from_peer", None) is not None or int(safe(msg.getDialogId, 0) or 0) == int(
                safe(lambda: UserConfig.getInstance(jint(account)).getClientUserId(), 0) or 0)):
            fc = TLRPC.TL_messageFwdHeader()
            for fname in FWD_COPY_FIELDS:
                if hasattr(fwd, fname) and hasattr(fc, fname):
                    with suppress(Exception): setattr(fc, fname, getattr(fwd, fname))
            fc.from_id = peer; fc.saved_from_peer = peer; fc.from_name = None; fc.saved_from_name = None
            self_id = int(safe(lambda: UserConfig.getInstance(jint(account)).getClientUserId(), 0) or 0)
            fc.saved_out = bool(isinstance(peer, TLRPC.TL_peerUser) and int(peer.user_id) == self_id); clone.fwd_from = fc
    wrapped = MessageObject(jint(account), clone, getattr(msg, "replyMessageObject", None), True, False)
    for flag_name in ("attachPathExists", "mediaExists", "isSaved"):
        if getattr(msg, flag_name, False):
            with suppress(Exception): setattr(wrapped, flag_name, True)
    return wrapped

def prepare_messages(msgs, opt, redactions, account, chat_obj=None, cur_user=None):
    orig_by_key = {msg_key(m): m for m in msgs}; quote_idx = build_quote_reply_index(msgs)
    reply_targets = {msg_key(m): find_reply_target_key(m, quote_idx) for m in msgs}
    if redactions is not None and redactions.text_edits: msgs = apply_text_edits(msgs, redactions, account)
    in_pm = chat_obj is None; need_pm_fill = bool(opt.show_pm_sender and in_pm); g_sender = getattr(opt, "fake_sender", None)
    g_scope = int(getattr(opt, "fake_sender_scope", 0) or 0); has_per = bool(redactions is not None and redactions.sender_edits)
    has_reply_edits = bool(redactions is not None and redactions.reply_edits); overridden = set()
    if need_pm_fill or g_sender is not None or has_per:
        self_user = safe(lambda: UserConfig.getInstance(jint(account)).getCurrentUser())
        self_uid = int(safe(lambda: UserConfig.getInstance(jint(account)).getClientUserId(), 0) or 0)
        if need_pm_fill:
            if self_uid > 0 and self_user is not None: ensure_peer_in_controller(account, "user", self_uid, peer_obj=self_user)
            cur_uid = int(safe(lambda: cur_user.id, 0) or 0) if cur_user is not None else 0
            if cur_uid > 0: ensure_peer_in_controller(account, "user", cur_uid, peer_obj=cur_user)
        out_list = []
        for msg in msgs:
            if is_action(msg) or getattr(msg, "messageOwner", None) is None: out_list.append(msg); continue
            mkey = msg_key(msg); owner = msg.messageOwner; r_edit = redactions.sender_edit(mkey) if redactions is not None else None
            out_owner = bool(safe(msg.isOutOwner, False)); s_edit = r_edit
            if s_edit is None and g_sender is not None:
                if g_scope == 0 or (g_scope == 1 and not out_owner) or (g_scope == 2 and out_owner): s_edit = g_sender
            if s_edit is not None:
                kind, peer_id, s_name, peer_obj = s_edit; ensure_peer_in_controller(account, kind, peer_id, s_name, peer_obj)
                peer = make_peer(kind, peer_id)
                wrapped = safe(lambda m=msg, p=peer: clone_with_sender(m, account, p, clear_saved=True), msg); out_list.append(wrapped)
                overridden.add(mkey); continue
            if need_pm_fill and (owner.from_id is None or int(safe(msg.getFromChatId, 0) or 0) == 0):
                fwd = getattr(owner, "fwd_from", None)
                if fwd is None or getattr(fwd, "saved_from_peer", None) is None:
                    uid = self_uid if out_owner else (int(safe(lambda: cur_user.id, 0) or 0) or int(safe(msg.getDialogId, 0) or 0))
                    if uid > 0:
                        wrapped = safe(lambda m=msg, u=uid: clone_with_sender(m, account, make_peer("user", u), clear_saved=False), msg)
                        out_list.append(wrapped); continue
            out_list.append(msg)
        msgs = out_list
    changed_targets = set(redactions.text_edits.keys()) if (redactions is not None and redactions.text_edits) else set()
    final_by_key = {msg_key(m): m for m in msgs}
    for mk, m in final_by_key.items():
        if m is not orig_by_key.get(mk): changed_targets.add(mk)
    if has_reply_edits or changed_targets:
        updated = []
        for msg in msgs:
            if is_action(msg) or getattr(msg, "messageOwner", None) is None: updated.append(msg); continue
            mk = msg_key(msg); r_edit = redactions.reply_edit(mk) if redactions is not None else None
            if r_edit is not None:
                r_text, r_ents, _ = r_edit; updated.append(clone_message_reply(msg, account, new_text=r_text, entities=r_ents))
                continue
            tkey = reply_targets.get(mk)
            if tkey is not None and tkey != mk and tkey in changed_targets and tkey in final_by_key:
                new_t = final_by_key[tkey]; q_override = None; q_ents = None
                if redactions is not None and tkey in redactions.text_edits:
                    rt = getattr(msg.messageOwner, "reply_to", None)
                    if rt is not None and (int(getattr(rt, "flags", 0) or 0) & 64) and getattr(rt, "quote_text", None) is not None:
                        _, orig_tu, _ = msg_source_text_u(orig_by_key.get(tkey)); new_tu = utf16(redactions.text_edits[tkey][1])
                        orig_qu = utf16(getattr(rt, "quote_text", "") or ""); raw_off = getattr(rt, "quote_offset", None)
                        q_override = map_quote_edit(orig_tu, new_tu, orig_qu, int(raw_off) if raw_off is not None else -1); q_ents = ()
                updated.append(clone_message_reply(
                    msg, account, new_reply_obj=new_t,
                    quote_text_override=q_override, quote_entities_override=q_ents))
                continue
            updated.append(msg)
        msgs = updated
    return msgs, overridden

@contextmanager
def patched(msgs, opt, force_keys=None, top_near_keys=None):
    saved = []
    def patch(target, name, value):
        try: saved.append((target, name, getattr(target, name))); setattr(target, name, value)
        except Exception: pass
    try:
        force_set = force_keys or (); top_set = top_near_keys or ()
        for msg in msgs:
            owner = getattr(msg, "messageOwner", None); mkey = msg_key(msg); is_cont = bool(top_set and mkey in top_set)
            if force_set and mkey in force_set: patch(msg, "forceAvatar", True)
            if is_cont:
                if getattr(msg, "customName", None) is not None: patch(msg, "customName", None)
                if getattr(msg, "forceAvatar", False): patch(msg, "forceAvatar", False)
            if opt.anon_nick:
                if opt.fake_name:
                    if not is_cont: patch(msg, "customName", opt.fake_name)
                    patch(msg, "customReplyName", opt.fake_name)
                    if owner is not None:
                        if getattr(owner, "post_author", None): patch(owner, "post_author", opt.fake_name)
                        fwd = getattr(owner, "fwd_from", None)
                        if fwd is not None:
                            patch(fwd, "from_id", None); patch(fwd, "from_name", opt.fake_name)
                            if getattr(fwd, "post_author", None): patch(fwd, "post_author", None)
                elif owner is not None and getattr(owner, "post_author", None): patch(owner, "post_author", None)
                if owner is not None and getattr(owner, "from_rank", None): patch(owner, "from_rank", None)
            if safe(lambda: msg.hasMediaSpoilers() and not msg.needDrawBluredPreview(), False):
                patch(msg, "isMediaSpoilersRevealed", True); patch(msg, "isMediaSpoilersRevealedInSharedMedia", True)
                patch(msg, "revealingMediaSpoilers", False)
            if owner is not None:
                reactions = getattr(owner, "reactions", None)
                if opt.hide_reactions and reactions is not None: patch(owner, "reactions", None)
                elif opt.anon_avatar and reactions is not None and getattr(reactions, "recent_reactions", None):
                    patch(reactions, "recent_reactions", ArrayList())
                replies = getattr(owner, "replies", None)
                if opt.hide_status:
                    if int(owner.flags) & TLRPC.MESSAGE_FLAG_HAS_VIEWS:
                        patch(owner, "flags", jint(int(owner.flags) & ~TLRPC.MESSAGE_FLAG_HAS_VIEWS))
                    if replies is not None and not getattr(replies, "comments", False) and getattr(replies, "replies", 0):
                        patch(replies, "replies", jint(0))
                if opt.anon_avatar and replies is not None and getattr(replies, "recent_repliers", None):
                    patch(replies, "recent_repliers", ArrayList())
            if opt.hide_time and (opt.hide_status or not msg.isOutOwner()): patch(msg, "notime", True)
        yield
    finally:
        for target, name, value in reversed(saved):
            with suppress(Exception): setattr(target, name, value)

