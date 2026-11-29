from src.env import (AndroidUtilities, BottomSheet, BulletinHelper, ChatAttachAlertDocDelegate, ChatAttachAlertViewDelegate, ChatMessageCell, ChatObject, ColorPickerBottomSheet, Consumer, DialogInterface, DialogsActivity, Integer, LayoutListener, LocaleController, MethodHook, MotionEvent, PhotoAlbumPickerDelegate, R, ScreenCaptureCallback, SeekBarView, TextWatcher, UniversalViewDelegate, UserObject, Utilities, View, ZERO, dynamic_proxy, get_private_field, safe, warn)

class Hook(MethodHook):
    def __init__(self, before=None, after=None): super().__init__(); self.on_before, self.on_after = before, after
    def before_hooked_method(self, param):
        try:
            if self.on_before is not None: self.on_before(param)
        finally:
            del param
    def after_hooked_method(self, param):
        try:
            if self.on_after is not None: self.on_after(param)
        finally:
            del param

class Dismiss(dynamic_proxy(DialogInterface.OnDismissListener)):
    def __init__(self, fn): super().__init__(); self.fn = fn
    def onDismiss(self, dialog): self.fn()

class LongClick(dynamic_proxy(View.OnLongClickListener)):
    def __init__(self, fn): super().__init__(); self.fn = fn
    def onLongClick(self, view): return bool(safe(lambda: self.fn(view), False))

class SheetDelegate(dynamic_proxy(BottomSheet.BottomSheetDelegateInterface)):
    def __init__(self, can_dismiss): super().__init__(); self.fn = can_dismiss
    def onOpenAnimationStart(self): pass
    def onOpenAnimationEnd(self): pass
    def canDismiss(self): return bool(safe(self.fn, True))

class ScrollSync(dynamic_proxy(View.OnScrollChangeListener)):
    def __init__(self, fn): super().__init__(); self.fn = fn
    def onScrollChange(self, view, x, y, old_x, old_y): safe(self.fn)

class Saved(dynamic_proxy(Utilities.Callback)):
    def __init__(self, fn): super().__init__(); self.fn = fn
    def run(self, uri):
        try: self.fn(uri)
        except Exception as e: warn("gallery callback", e)

class Hold(dynamic_proxy(View.OnTouchListener)):
    def __init__(self, scroller): super().__init__(); self.scroller = scroller
    def onTouch(self, view, event):
        scroller = self.scroller; action = event.getActionMasked()
        if action == MotionEvent.ACTION_DOWN and (scroller.canScrollVertically(1) or scroller.canScrollVertically(-1)):
            parent = safe(scroller.getParent)
            while parent is not None: safe(lambda p=parent: p.requestDisallowInterceptTouchEvent(True)); parent = safe(parent.getParent)
        elif action == MotionEvent.ACTION_UP or (action == MotionEvent.ACTION_CANCEL and view is scroller):
            parent = safe(scroller.getParent)
            while parent is not None: safe(lambda p=parent: p.requestDisallowInterceptTouchEvent(False)); parent = safe(parent.getParent)
        return False

class HoldSeek(dynamic_proxy(View.OnTouchListener)):
    def onTouch(self, view, event):
        action = event.getActionMasked()
        if action in (MotionEvent.ACTION_DOWN, MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL):
            disallow = action == MotionEvent.ACTION_DOWN; parent = safe(view.getParent)
            while parent is not None:
                safe(lambda p=parent, d=disallow: p.requestDisallowInterceptTouchEvent(d)); parent = safe(parent.getParent)
        return False
GlobalLayout = None
if LayoutListener is not None:
    class GlobalLayout(dynamic_proxy(LayoutListener)):
        def __init__(self, fn): super().__init__(); self.fn = fn
        def onGlobalLayout(self): safe(self.fn)
else: GlobalLayout = None

class ColorSink(dynamic_proxy(Consumer)):
    def __init__(self, fn): super().__init__(); self.fn = fn
    def accept(self, color):
        try: self.fn(int(color))
        except Exception as e: warn("color apply", e)

class NoPipette(dynamic_proxy(ColorPickerBottomSheet.PipetteDelegate)):
    def onStartColorPipette(self): pass
    def onStopColorPipette(self): pass
    def getContainerView(self): return None
    def getSnapshotDrawingView(self): return None
    def onDrawImageOverCanvas(self, bitmap, canvas): pass
    def isPipetteVisible(self): return False
    def isPipetteAvailable(self): return False
    def onColorSelected(self, color): pass

class Picked(dynamic_proxy(DialogsActivity.DialogsActivityDelegate)):
    def __init__(self, fn): super().__init__(); self.fn = fn
    def didSelectDialogs(self, fragment, dids, *args):
        try: self.fn(fragment, dids)
        except Exception as e: warn("chat pick", e); BulletinHelper.show_error("Не удалось отправить цитату")
        return True
    def canSelectStories(self): return False
    def didSelectStories(self, fragment): return False

def make_attach_delegate(on_done):
    vdel = ChatAttachAlertViewDelegate
    if vdel is None: return None
    class _AttachDelegate(dynamic_proxy(vdel)):
        def selectItemOnClicking(self): return True
        def didPressedButton(self, button, *args): safe(lambda: on_done(int(button)))
        def onCameraOpened(self): pass
        def getRevealView(self): return None
        def didSelectBot(self, *args): pass
        def needEnterComment(self): return False
        def doOnIdle(self, runnable):
            if runnable is not None: safe(runnable.run)
        def openAvatarsSearch(self): pass
        def onWallpaperSelected(self, *args): pass
        def sendAudio(self, *args): pass
    return _AttachDelegate()

def make_attach_doc_delegate(on_files, on_photos, on_external):
    ddel = ChatAttachAlertDocDelegate
    if ddel is None: return None
    class _DocDelegate(dynamic_proxy(ddel)):
        def didSelectFiles(self, files, *args): safe(lambda: on_files(files))
        def didSelectPhotos(self, photos, *args): safe(lambda: on_photos(photos))
        def startDocumentSelectActivity(self): safe(on_external)
        def startMusicSelectActivity(self): pass
    return _DocDelegate()

def make_album_picker_delegate(on_photos, on_external):
    pdel = PhotoAlbumPickerDelegate
    if pdel is None: return None
    class _AlbumDelegate(dynamic_proxy(pdel)):
        def didSelectPhotos(self, photos, *args): safe(lambda: on_photos(photos))
        def startPhotoSelectActivity(self): safe(on_external)
    return _AlbumDelegate()

class Slider(dynamic_proxy(SeekBarView.SeekBarViewDelegate)):
    def __init__(self, on_drag, on_release, describe, steps):
        super().__init__(); self.on_drag, self.on_release, self.describe, self.steps = on_drag, on_release, describe, steps
    def onSeekBarDrag(self, stop, progress):
        try: self.on_drag(bool(stop), float(progress))
        except Exception as e: warn("slider", e)
    def onSeekBarPressed(self, pressed):
        if not pressed: safe(self.on_release)
    def getContentDescription(self): return self.describe()
    def getStepsCount(self): return self.steps
    def needVisuallyDivideSteps(self): return False
Drawer = None
if UniversalViewDelegate is not None:
    class Drawer(dynamic_proxy(UniversalViewDelegate)):
        def __init__(self, on_draw, on_touch): super().__init__(); self.on_draw = on_draw; self.on_touch = on_touch
        def onDraw(self, canvas, original): safe(lambda: original.run(canvas)); self.on_draw(canvas)
        def onMeasure(self, width_spec, height_spec, original): safe(lambda: original.run(Integer(width_spec), Integer(height_spec)))
        def onAttachedToWindow(self): pass
        def onDetachedFromWindow(self): pass
        def onTouchEvent(self, event, original):
            if safe(lambda: self.on_touch(event), False): return True
            return bool(safe(lambda: original.run(event), False))
        def onInitializeAccessibilityNodeInfo(self, info, original): safe(lambda: original.run(info))
ScreenCallback = None
if ScreenCaptureCallback is not None:
    class ScreenCallback(dynamic_proxy(ScreenCaptureCallback)):
        def __init__(self, fn): super().__init__(); self.fn = fn
        def onScreenCaptured(self): safe(self.fn)

def delegate_defaults():
    methods = ChatMessageCell.ChatMessageCellDelegate.getClass().getMethods()
    return {method.getName(): ZERO.get(method.getReturnType().getName()) for method in methods}

def constant(value): return lambda self, *args: value

class Delegate(dynamic_proxy(ChatMessageCell.ChatMessageCellDelegate)):
    locals().update({name: constant(value) for name, value in safe(delegate_defaults, {}).items()})
    def __init__(self, chat, anon_nick=False):
        super().__init__(); self.controller = chat.getMessagesController(); self.chat = chat.getCurrentChat()
        self.user = chat.getCurrentUser()
        self.topic = None if getattr(chat, "is_custom_chat", False) else safe(lambda: get_private_field(chat, "forumTopic"))
        self.anon_nick = anon_nick
    def group(self): chat = self.chat; return chat.id if chat is not None and not ChatObject.isChannelAndNotMegaGroup(chat) else None
    def isAdmin(self, uid):
        group = self.group(); return group is not None and bool(safe(lambda: self.controller.isAdmin(group, uid), False))
    def isOwner(self, uid):
        group = self.group(); return group is not None and bool(safe(lambda: self.controller.isOwner(group, uid), False))
    def getAdminRank(self, uid):
        if self.anon_nick or safe(lambda: UserObject.isBotForum(self.user), False): return None
        group = self.group(); rank = safe(lambda: self.controller.getAdminRank(group, uid)) if group is not None else None
        author = getattr(self.topic, "from_id", None)
        if rank is None and author is not None and uid in (author.user_id, author.channel_id, author.chat_id):
            rank = safe(lambda: LocaleController.getString(R.string.TopicCreator))
        return rank
    def isLandscape(self): return AndroidUtilities.displaySize.x > AndroidUtilities.displaySize.y
    def canDrawOutboundsContent(self): return True
    def shouldRepeatSticker(self, msg): return True
    def doNotShowLoadingReply(self, msg): return msg is not None and msg.getDialogId() == UserObject.REPLY_BOT

SimpleTextWatcher = None
if TextWatcher is not None:
    class SimpleTextWatcher(dynamic_proxy(TextWatcher)):
        def __init__(self, on_change): super().__init__(); self.on_change = on_change
        def beforeTextChanged(self, s, start, count, after): pass
        def onTextChanged(self, s, start, before, count): pass
        def afterTextChanged(self, s): safe(lambda: self.on_change(str(s or "")))

def attempt(what, fn):
    try: fn()
    except Exception as e: warn(what, e)
