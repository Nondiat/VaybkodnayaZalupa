"""
@i9_12900kf & @y9hack337 - оригинальная идея и реализация начального интерфейса. @Nondiat - Спиздил плагин котовского и форкнул на ебанутые рофлы вайбкодом, сжигайте на костре его
"""
import bisect
import difflib
import gzip
import hashlib
import json
import math
import os
import random
import re
import ssl
import threading
import time
import traceback
import urllib.parse
import urllib.request
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from types import SimpleNamespace
from android import Manifest
from android.app import Activity
from android.content import ClipData, Context, DialogInterface, Intent
from android.content.pm import PackageManager
from android.graphics import (Bitmap, BitmapFactory, BitmapShader, Canvas, Color, CornerPathEffect, DashPathEffect,
                              LinearGradient, Matrix, Paint, Path, PorterDuff, PorterDuffColorFilter, PorterDuffXfermode,
                              Rect, RectF, Shader, Typeface)
from android.graphics.drawable import BitmapDrawable, GradientDrawable
from android.media import (MediaCodec, MediaCodecInfo, MediaCodecList, MediaExtractor, MediaFormat, MediaMetadataRetriever, MediaMuxer)
from android.net import Uri
from android.opengl import GLES20, GLUtils
from android.os import Build, Bundle, Looper, SystemClock
from android.provider import MediaStore
from android.text import InputType, Layout, Spanned, StaticLayout, TextPaint, TextUtils
from android.text.style import BackgroundColorSpan, ForegroundColorSpan, StrikethroughSpan, StyleSpan, TypefaceSpan, UnderlineSpan
from android.util import TypedValue
from android.view import Gravity, HapticFeedbackConstants, MotionEvent, View, ViewGroup, WindowManager
from android.view.animation import DecelerateInterpolator
from android.widget import FrameLayout, HorizontalScrollView, ImageView, LinearLayout, ScrollView, TextView
from androidx.core.content import FileProvider
from androidx.core.graphics import ColorUtils
from androidx.core.util import Consumer
from java import dynamic_proxy, jarray, jbyte, jfloat, jint, jlong
from java.io import ByteArrayOutputStream, File, FileOutputStream
from java.lang import Boolean, Class as JClass, Float, Integer, Long, System
from java.nio import ByteBuffer, ByteOrder
from java.util import ArrayList, HashMap
from org.telegram.messenger import (AndroidUtilities, ApplicationLoader, ChatObject, FileLoader, ImageLoader,
                                    ImageLocation, ImageReceiver, LocaleController, MediaController, MessageObject,
                                    MessagesController, MessagesStorage, R, SendMessagesHelper, SharedConfig, UserConfig,
                                    UserObject, Utilities)
from org.telegram.tgnet import ConnectionsManager, RequestDelegate, TLRPC
from org.telegram.ui import ChatActivity, DialogsActivity, LaunchActivity, PhotoViewer
from org.telegram.ui.ActionBar import ActionBar, ActionBarPopupWindow, BackDrawable, BottomSheet, Theme
from org.telegram.ui.Cells import ChatActionCell, ChatMessageCell
from org.telegram.ui.Components import (Bulletin, BulletinFactory, CheckBoxBase, CubicBezierInterpolator, EditTextBoldCursor,
                                        LayoutHelper, MessageBackgroundDrawable, RadialProgressView,
                                        ScaleStateListAnimator, SeekBarView, URLSpanNoUnderlineBold)
from org.telegram.ui.Components.Paint import ColorPickerBottomSheet
from org.telegram.ui.Stories.recorder import ButtonWithCounterView
from android_utils import OnClickListener, R as Runnable, log, run_on_ui_thread
from base_plugin import BasePlugin, MenuItemData, MenuItemType, MethodHook
from client_utils import PLUGINS_QUEUE, get_last_fragment, run_on_queue
from hook_utils import find_class, get_private_field, set_private_field
from ui.alert import AlertDialogBuilder
from ui.bulletin import BulletinHelper
from ui.settings import Custom, Divider, Header, Input, Selector, SimpleSettingFactory, Switch, Text
__id__ = "ROFLquotecreate"
__name__ = "ROFL giga quote"
__description__ = "цитаты из сообщений с нативным рендером и рофлами (форк на фулл вайбкоде)"
__author__ = "@itskotovski & @JasonVurhyz & @Nondiat & 4 Neon & 4 hydrogen"
__version__ = "4.0"
__min_version__ = "12.2.10"
__icon__ = "kskfhhe_by_fStikBot/25"
STICKER_SIDE = 512
STICKER_LIMIT = 512 * 1024
PREVIEW_LIMIT = 90 * 1024 * 1024
WEBP_STEPS = (100, 92, 84, 74, 64, 54)
PREVIEW_SHARE = 0.42
TMP_AGE = 24 * 60 * 60
LOGO_REQUEST = 52741
GALLERY_REQUEST = 52742
SHOT_REQUEST = 52743
MASK_IMAGE_REQUEST = 52744
CUSTOM_MEDIA_REQUEST = 52745
CUSTOM_AVATAR_REQUEST = 52746
CUSTOM_STICKER_REQUEST = 52747
CUSTOM_FILE_REQUEST = 52748
CUSTOM_ROUND_REQUEST = 52750
CUSTOM_DIALOG_AVATAR_REQUEST = 52751
MAX_CUSTOM_MEDIA = 10
LOGO_LIMIT = 8 * 1024 * 1024
VIDEO_LIMIT = 64 * 1024 * 1024
MASK_IMAGE_LIMIT = 1024
ANIM_MAX_MS = 15000
GIF_FILE_MAX_MS = 8000
VIDEO_FPS = 24
GIF_FILE_FPS = 12
VIDEO_MAX_SIDE = 1280
GIF_FILE_MAX_SIDE = 640
VIDEO_EXTS = ("mp4", "mov", "m4v", "webm", "mkv", "avi", "3gp")
AUDIO_EXTS = ("ogg", "oga", "opus", "mp3", "m4a", "wav", "aac", "flac")
STICKER_EXTS = ("webp", "tgs", "webm", "png")
BUTTON_TAG = "quote_btn"
ACTION_QUOTE_ID = 52749
USERNAME_RE = re.compile(r"@[A-Za-z0-9_]{3,}")
SHOT_KEYS = ("screenshot", "screen_shot", "screen shot", "скриншот", "снимки экрана", "снимок экрана",
             "captura", "bildschirmfoto", "schermafbeelding", "zrzut")
SPOILER_COLOR = Color.argb(0x52, 255, 255, 255)
SPOILER_ALPHAS = (0.3, 0.6, 1.0)
SWATCHES = tuple(Color.parseColor(c) for c in ("#FFFFFFFF", "#FF000000", "#FF3390EC", "#FF31B545", "#FFFFC107", "#FFE53935"))
BG_SWATCHES = tuple(Color.parseColor(c) for c in ("#FF000000", "#FF17212B", "#FF1F2C34", "#FFFFFFFF", "#FFE8EEF5", "#FF2B5278"))
POSITIONS = ("Низ справа", "Низ слева", "Верх справа", "Верх слева", "Центр", "Своя")
ANON_STYLES = ("Размытие", "Пиксели", "Спойлер", "Замазка", "Скрыть", "Картинка")
MASK_IMAGE_MODES = ("Дефолт", "Каждая по разному")
MASK_SPAN_MODES = ("По строкам", "Одним блоком")
AUTO_MASK_MODES = ("С логикой", "Фулл хаос")
AUTO_MASK_SOURCES = ("Свои коллекции", "Рандом с сайтов")
AUTO_MASK_WEB_MODES = ("По категориям", "Полный хаос")
AUTO_MASK_WEB_MEDIA = ("Всё подряд", "Только фото", "Только GIF")
AUTO_WEB_PRESETS = (
    ("shitpost, cursed, hmmm", "Щитпост + Cursed + Hmmm"),
    ("blursed, whenthe, reaction", "Blursed + Реакции + GIF"),
    ("коты, лягушки, собаки", "Животные (коты, лягушки, собаки)"),
    ("аниме, neko", "Аниме"),
)
RENDER_SCALES = (1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0)
RENDER_SCALE_LABELS = [f"{s:g}x" for s in RENDER_SCALES]
SENDER_SCOPES = ("Все сообщения", "Только чужие", "Только свои")
EFFECT_PARAMS = {
    0: (
        ("anon_blur_radius", "Сила размытия", 50, 10, 100, "%"),
        ("anon_blur_dim", "Затемнение", 0, 0, 80, "%"),
    ),
    1: (
        ("anon_pixel_size", "Размер пикселей", 6, 2, 24, "dp"),
    ),
    2: (
        ("anon_spoiler_density", "Плотность", 100, 20, 200, "%"),
        ("anon_spoiler_size", "Размер частиц", 100, 50, 250, "%"),
    ),
    5: (
        ("anon_image_thickness", "Толщина полосы", 70, 25, 140, "%"),
        ("anon_image_width", "Ширина полосы", 0, -4, 16, "dp"),
    ),
}
TOGGLES = (
    ("anonymize_nickname", "msg_contacts_name", "Скрыть имя"),
    ("anonymize_avatar", "msg_openprofile", "Скрыть аватар"),
    ("show_pm_sender", "msg_contacts_name", "Ник и ава"),
    ("hide_media", "menu_photo_off_24", "Без медиа"),
    ("hide_reactions", "msg_reactions", "Без реакций"),
    ("hide_time", "msg_contacts_time", "Без времени"),
    ("hide_status", "msg_markread", "Без галочек"),
)
RECEIVERS = ("avatarImage", "photoImage", "blurredPhotoImage", "replyImageReceiver", "locationImageReceiver")
ZERO = {"boolean": False, "int": 0, "long": 0, "short": 0, "byte": 0, "float": 0.0, "double": 0.0}
MISSING = object()
EXACTLY = View.MeasureSpec.EXACTLY
AT_MOST = View.MeasureSpec.AT_MOST
UNSPECIFIED = View.MeasureSpec.UNSPECIFIED
LayoutListener = find_class("android.view.ViewTreeObserver$OnGlobalLayoutListener")
UniversalView = find_class("com.exteragram.messenger.plugins.ui.components.templates.UniversalView")
UniversalViewDelegate = find_class("com.exteragram.messenger.plugins.ui.components.templates.UniversalView$UniversalViewDelegate")
ExteraConfig = find_class("com.exteragram.messenger.ExteraConfig")
BlurredRoundButton = find_class("org.telegram.ui.Components.chat.buttons.ChatActivityBlurredRoundButton")
ScreenCaptureCallback = find_class("android.app.Activity$ScreenCaptureCallback")
GalleryObserverExternal = find_class("org.telegram.messenger.MediaController$GalleryObserverExternal")
GalleryObserverInternal = find_class("org.telegram.messenger.MediaController$GalleryObserverInternal")
AnimatedFileDrawable = find_class("org.telegram.ui.Components.AnimatedFileDrawable")
AnimatedFileNative = find_class("org.telegram.ui.Components.AnimatedFileNative")
RLottieDrawable = find_class("org.telegram.ui.Components.RLottieDrawable")
InputSurface = find_class("org.telegram.messenger.video.InputSurface")
MediaDataController = find_class("org.telegram.messenger.MediaDataController")
TextWatcher = find_class("android.text.TextWatcher")

def warn(what, error=""): log(f"[Quote] {what}: {error}" if error else f"[Quote] {what}")

def safe(fn, default=None):
    try: return fn()
    except Exception: return default

def _resolve_java_pair(pkg, name, *nested):
    cls = find_class(f"{pkg}.{name}")
    if cls is None: cls = safe(lambda: getattr(__import__(pkg, fromlist=[name]), name))
    out = [cls]
    for sub in nested:
        d = find_class(f"{pkg}.{sub}")
        if d is None:
            parent, _, attr = sub.partition("$")
            if parent == name and cls is not None: d = getattr(cls, attr, None)
            elif attr: d = safe(lambda p=parent, a=attr: getattr(getattr(__import__(pkg, fromlist=[p]), p), a))
        out.append(d)
    return tuple(out)
ChatAttachAlertClass, ChatAttachAlertViewDelegate, ChatAttachAlertDocDelegate = _resolve_java_pair(
    "org.telegram.ui.Components", "ChatAttachAlert",
    "ChatAttachAlert$ChatAttachViewDelegate", "ChatAttachAlertDocumentLayout$DocumentSelectActivityDelegate",
)
PhotoAlbumPickerClass, PhotoAlbumPickerDelegate = _resolve_java_pair(
    "org.telegram.ui", "PhotoAlbumPickerActivity", "PhotoAlbumPickerActivity$PhotoAlbumPickerActivityDelegate",
)
LineGeom = namedtuple("LineGeom", "source start end top bottom xs text")
MsgGeom = namedtuple("MsgGeom", "key bubble shape outgoing action ink bg lines reply_img reply_meta", defaults=(None, None))
AnimSlot = namedtuple(
    "AnimSlot",
    "bounds erase_bounds media_path src_rect circle radius bg shape is_media slot_key fit_mode overlay_bmp clip_rect",
    defaults=(False, None, "fill", None, None),
)
AnimPlan = namedtuple("AnimPlan", "base_bmp slots count opt bg_fallback eff_scale", defaults=(None,))
MediaInfo = namedtuple("MediaInfo", "path kind width height rotation duration_ms fps preview_bmp")
Piece = namedtuple("Piece", "bmp left right height inset geoms anim_slots")
Shot = namedtuple("Shot", "bmp left right height inset x row decor bg masks geoms anim_slots")
Entry = namedtuple("Entry", "msg bottom_near top_near group pos row x width")
Format = namedtuple("Format", "name ext mime")
MaskCfg = namedtuple("MaskCfg", "blur_radius blur_dim pixel_size spoiler_density spoiler_size image_mode image_path image_stamp image_thickness image_width image_span_mode")
DEFAULT_MASK = MaskCfg(50, 0, 6, 100, 100, 0, "", 0, 70, 0, 0)
FORMATS = (Format("PNG", "png", "image/png"), Format("JPEG", "jpg", "image/jpeg"))

def _rm(path):
    if path:
        with suppress(OSError): os.remove(path)

def _copy_file(src, dst, limit=0):
    total = os.path.getsize(src)
    if limit:
        if total == 0: raise Exception("пустой файл")
        if total > limit: raise Exception("файл больше допустимого размера")
    with open(src, "rb") as fin, open(dst, "wb") as fout:
        while chunk := fin.read(65536): fout.write(chunk)
    return total

def _focus_edit_dialog(dlg, edit, keep_open=True):
    dlg.show()
    if keep_open:
        java_dlg = safe(dlg.get_dialog)
        if java_dlg is not None: safe(lambda: java_dlg.setDismissDialogByButtons(False))
    edit.requestFocus(); run_on_ui_thread(lambda: safe(lambda: AndroidUtilities.showKeyboard(edit)), 80)

def _draw_preview_shell(canvas, provider, draw_body):
    width, height = canvas.getWidth(), canvas.getHeight()
    if width <= 0 or height <= 0: return
    buf = new_bitmap(width, height)
    try:
        bc = Canvas(buf); color = lambda key: jint(tcolor(key, provider))
        drawable = (safe(provider.getWallpaperDrawable) if provider is not None else None) or Theme.getCachedWallpaper()
        if drawable is not None:
            if Theme.isPatternWallpaper(): bc.drawColor(color(Theme.key_chat_wallpaper))
            old_bounds = Rect(drawable.getBounds())
            try:
                iw, ih = drawable.getIntrinsicWidth(), drawable.getIntrinsicHeight()
                if iw > 0 and ih > 0:
                    scale = max(width / float(iw), height / float(ih)); dw, dh = int(round(iw * scale)), int(round(ih * scale))
                    dx, dy = (width - dw) // 2, (height - dh) // 2; drawable.setBounds(dx, dy, dx + dw, dy + dh)
                else: drawable.setBounds(0, 0, width, height)
                drawable.draw(bc)
            finally: drawable.setBounds(old_bounds)
        else:
            base = tcolor(Theme.key_chat_wallpaper, provider); accent = tcolor(Theme.key_featuredStickers_addButton, provider)
            bg_paint = Paint(Paint.ANTI_ALIAS_FLAG)
            bg_paint.setShader(LinearGradient(
                0.0, 0.0, float(width), float(height),
                jint(base), jint(ColorUtils.blendARGB(base, accent, 0.22)), Shader.TileMode.CLAMP))
            bc.drawRect(0.0, 0.0, float(width), float(height), bg_paint)
        draw_body(bc, buf, width, height, color)
        area, radius, clip = RectF(0.0, 0.0, float(width), float(height)), float(dp(14)), Path()
        clip.addRoundRect(area, radius, radius, Path.Direction.CW); canvas.save(); canvas.clipPath(clip)
        canvas.drawBitmap(buf, 0.0, 0.0, None); canvas.restore(); stroke = Paint(Paint.ANTI_ALIAS_FLAG)
        stroke.setStyle(Paint.Style.STROKE); stroke.setStrokeWidth(float(max(1, dp(1)))); stroke.setColor(color(Theme.key_divider))
        inset = stroke.getStrokeWidth() / 2.0
        canvas.drawRoundRect(RectF(inset, inset, float(width) - inset, float(height) - inset), radius, radius, stroke)
    finally: buf.recycle()

def _draw_preview_avatar(bc, left, top, size, accent_text, medium, text_dp=14):
    av_paint = Paint(Paint.ANTI_ALIAS_FLAG)
    av_paint.setShader(LinearGradient(
        float(left), float(top), float(left + size), float(top + size),
        jint(ColorUtils.blendARGB(accent_text, Color.WHITE, 0.25)), jint(accent_text), Shader.TileMode.CLAMP))
    cx, cy = left + size / 2.0, top + size / 2.0; bc.drawCircle(cx, cy, size / 2.0, av_paint); av_ink = Paint(Paint.ANTI_ALIAS_FLAG)
    av_ink.setTextSize(float(dp(text_dp))); av_ink.setTypeface(medium); av_ink.setColor(jint(Color.WHITE))
    av_ink.setTextAlign(Paint.Align.CENTER); am = av_ink.getFontMetrics()
    bc.drawText("А", cx, float(cy - (am.ascent + am.descent) / 2.0), av_ink)

def _draw_preview_bubble(bc, left, top, right, bottom, paint, outgoing=False):
    bc.drawRoundRect(RectF(float(left), float(top), float(right), float(bottom)), float(dp(15)), float(dp(15)), paint); tail = Path()
    edge = right if outgoing else left; sgn = -1 if outgoing else 1; tail.moveTo(float(edge + sgn * dp(6)), float(bottom))
    tail.lineTo(float(edge - sgn * dp(5)), float(bottom))
    tail.quadTo(float(edge), float(bottom - dp(2)), float(edge), float(bottom - dp(10)))
    tail.lineTo(float(edge + sgn * dp(8)), float(bottom - dp(8))); tail.close(); bc.drawPath(tail, paint)
dp = AndroidUtilities.dp

def alpha(color, fraction): return ColorUtils.setAlphaComponent(color, max(0, min(255, round(fraction * 255))))

def to_hex(color):
    return f"#{int(color) & 0xFFFFFFFF:08X}"

def tcolor(key, provider=None): return Theme.getColor(key) if provider is None else Theme.getColor(key, provider)

def icon_res(*names): return next((res for res in (getattr(R.drawable, name, 0) for name in names) if res), 0)

def plural(count, one, few, many):
    count = abs(int(count))
    if count % 100 in (11, 12, 13, 14): return many
    return {1: one, 2: few, 3: few, 4: few}.get(count % 10, many)

def size_text(size):
    if size < 1024: return f"{size} Б"
    if size < 1024 * 1024: return f"{size / 1024:.0f} КБ"
    return f"{size / (1024 * 1024):.1f} МБ"

def param_text(value, suffix): return f"{value}{suffix}" if suffix in ("%", "°") else f"{value} {suffix}"

def mask_key(style, cfg):
    if style == 0: return style, cfg.blur_radius, cfg.blur_dim
    if style == 1: return style, cfg.pixel_size
    if style == 2: return style, cfg.spoiler_density, cfg.spoiler_size
    if style == 5: return style, cfg.image_mode, cfg.image_path, cfg.image_stamp, cfg.image_thickness, cfg.image_width, cfg.image_span_mode
    return (style,)

def toast(text, icon):
    res = getattr(R.raw, icon, 0)
    if res: BulletinHelper.show_simple(text, res)
    else: BulletinHelper.show_success(text)

def background(fn, title):
    def task():
        try: fn()
        except Exception as e:
            warn(title, traceback.format_exc()); error = str(e)[:80]
            run_on_ui_thread(lambda: BulletinHelper.show_error(f"{title}: {error}"))
    run_on_queue(task, PLUGINS_QUEUE)

def haptic(view): run_on_ui_thread(lambda: safe(lambda: view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)))

def box(left, top, right, bottom):
    left, top, right, bottom = int(left), int(top), int(right), int(bottom)
    return (left, top, right, bottom) if right > left and bottom > top else None

def shift(bounds, dy): return (bounds[0], bounds[1] + dy, bounds[2], bounds[3] + dy) if bounds else None

def blank(layout):
    if layout is None: return None
    paint = TextPaint(layout.getPaint()); paint.setColor(jint(0))
    return StaticLayout(layout.getText(), paint, layout.getWidth(), Layout.Alignment.ALIGN_NORMAL, 1.0, 0.0, False)

def rounded(color, radius, stroke_color=None):
    drawable = GradientDrawable(); drawable.setCornerRadius(float(dp(radius))); drawable.setColor(color)
    if stroke_color is not None: drawable.setStroke(max(1, dp(1)), stroke_color)
    return drawable

def rounded_radii(color, radii_dp):
    drawable = GradientDrawable(); r = [float(dp(x)) for x in radii_dp]
    drawable.setCornerRadii(jarray(jfloat)([r[0], r[0], r[1], r[1], r[2], r[2], r[3], r[3]])); drawable.setColor(int(color))
    return drawable
CUSTOM_PARTICIPANT_PALETTE = (
    Color.rgb(0x4C, 0x9E, 0xEA),
    Color.rgb(0xE0, 0x6B, 0x8A),
    Color.rgb(0x5B, 0xC2, 0x7E),
    Color.rgb(0xF0, 0x9D, 0x43),
    Color.rgb(0x9C, 0x72, 0xE8),
)

def _custom_p_color(p):
    idx = abs(int(getattr(p, "peer_id", 0) or getattr(p, "uid", 0) or 0))
    return CUSTOM_PARTICIPANT_PALETTE[idx % len(CUSTOM_PARTICIPANT_PALETTE)]

def avatar_badge(context, name, bg_color, size_dp=22, font_dp=10.5):
    bx = FrameLayout(context); bx.setBackground(rounded(bg_color, size_dp)); ch = (str(name or "?").strip()[:1] or "?").upper()
    tv = label(context, ch, font_dp, Color.WHITE, bold=True); tv.setGravity(Gravity.CENTER)
    bx.addView(tv, LayoutHelper.createFrame(-1, -1, Gravity.CENTER)); return bx
_AVATAR_WIDGET_CLS = None

def _avatar_widget_classes():
    global _AVATAR_WIDGET_CLS
    if _AVATAR_WIDGET_CLS is None:
        _AVATAR_WIDGET_CLS = (
            safe(lambda: find_class("org.telegram.ui.Components.BackupImageView")),
            safe(lambda: find_class("org.telegram.ui.Components.AvatarDrawable")),
        )
    return _AVATAR_WIDGET_CLS

def checker(context, ink):
    cell = max(4, dp(8)); tile = new_bitmap(cell * 2, cell * 2); canvas = Canvas(tile); light = Paint()
    light.setColor(jint(alpha(ink, 0.03))); dark = Paint(); dark.setColor(jint(alpha(ink, 0.10)))
    canvas.drawRect(0.0, 0.0, float(cell * 2), float(cell * 2), light); canvas.drawRect(0.0, 0.0, float(cell), float(cell), dark)
    canvas.drawRect(float(cell), float(cell), float(cell * 2), float(cell * 2), dark)
    drawable = BitmapDrawable(context.getResources(), tile); drawable.setTileModeXY(Shader.TileMode.REPEAT, Shader.TileMode.REPEAT)
    return drawable, tile

def pressable(fill, radius, pressed): return Theme.createSimpleSelectorRoundRectDrawable(dp(radius), fill, pressed)

def label(context, text, size, color, bold=False):
    view = TextView(context); view.setText(text); view.setTextSize(TypedValue.COMPLEX_UNIT_DIP, float(size)); view.setTextColor(color)
    view.setSingleLine(True); view.setEllipsize(TextUtils.TruncateAt.END)
    if bold: view.setTypeface(AndroidUtilities.getTypeface("fonts/rmedium.ttf"))
    return view

def linear(context, vertical=False, gravity=Gravity.CENTER_VERTICAL):
    layout = LinearLayout(context); layout.setOrientation(LinearLayout.VERTICAL if vertical else LinearLayout.HORIZONTAL)
    layout.setGravity(gravity); return layout

def setting_row(context, provider=None, pad_v=(10, 12), pad_h=21):
    root = linear(context, vertical=True, gravity=Gravity.NO_GRAVITY); root.setLayoutParams(ViewGroup.LayoutParams(-1, -2))
    body = linear(context, vertical=True, gravity=Gravity.NO_GRAVITY)
    body.setPadding(dp(pad_h), dp(pad_v[0]), dp(pad_h), dp(pad_v[1])); root.addView(body, LayoutHelper.createLinear(-1, -2))
    line = View(context); line.setBackgroundColor(tcolor(Theme.key_divider, provider)); line.setVisibility(View.GONE)
    params = LinearLayout.LayoutParams(-1, 1); params.leftMargin = dp(pad_h); root.addView(line, params); return root, body, line

def is_service(msg):
    owner = getattr(msg, "messageOwner", None) if msg is not None else None
    return owner is not None and getattr(owner, "action", None) is not None

def is_action(msg): return msg is not None and (bool(msg.isDateObject) or msg.contentType == 1)

def _java_class(name):
    jc = safe(lambda: JClass.forName(name))
    if jc is not None: return jc
    cls = safe(lambda: find_class(name))
    if cls is not None and hasattr(cls, "getClass"): return safe(cls.getClass) or cls
    return cls

def _sel_msg_key(msg): mid = _to_int(safe(msg.getId, 0), 0); return (mid, id(msg) if mid == 0 else 0)

def _extract_msgs_from_holder(holder, out, seen_msgs, depth=0):
    if holder is None or depth > 3: return
    if safe(lambda: isinstance(holder, MessageObject), False):
        k = _sel_msg_key(holder)
        if k not in seen_msgs: seen_msgs.add(k); out.append(holder)
        return
    if hasattr(holder, "size") and hasattr(holder, "valueAt"):
        sz = _to_int(safe(holder.size, -1), -1)
        if sz >= 0:
            found_any = False
            for i in range(sz):
                val = safe(lambda idx=i: holder.valueAt(idx))
                if val is not None: found_any = True; _extract_msgs_from_holder(val, out, seen_msgs, depth + 1)
            if sz == 0 or found_any: return
    if isinstance(holder, (list, tuple, set)) or safe(lambda: holder.getClass().isArray(), False):
        iterated = False
        try:
            for item in holder: _extract_msgs_from_holder(item, out, seen_msgs, depth + 1)
            iterated = True
        except Exception: iterated = False
        if iterated: return
    jarr = find_class("java.lang.reflect.Array")
    if jarr is not None and safe(lambda: holder.getClass().isArray(), False):
        n = _to_int(safe(lambda: jarr.getLength(holder), 0), 0)
        for i in range(max(0, n)): _extract_msgs_from_holder(safe(lambda idx=i: jarr.get(holder, jint(idx))), out, seen_msgs, depth + 1)
        return
    sa_cls = _java_class("android.util.SparseArray")
    if sa_cls is not None and safe(lambda: sa_cls.isInstance(holder), False):
        sz_m = safe(lambda: sa_cls.getMethod("size")); val_m = safe(lambda: sa_cls.getMethod("valueAt", Integer.TYPE))
        if sz_m is not None and val_m is not None:
            safe(lambda: sz_m.setAccessible(True)); safe(lambda: val_m.setAccessible(True))
            sz = _to_int(safe(lambda: sz_m.invoke(holder), -1), -1)
            if sz >= 0:
                found_any = False
                for i in range(sz):
                    val = safe(lambda idx=i: val_m.invoke(holder, Integer(idx)))
                    if val is not None: found_any = True; _extract_msgs_from_holder(val, out, seen_msgs, depth + 1)
                if sz == 0 or found_any: return
    col_cls = _java_class("java.util.Collection")
    if col_cls is not None and safe(lambda: col_cls.isInstance(holder), False):
        arr = safe(lambda: col_cls.getMethod("toArray").invoke(holder))
        if arr is not None: _extract_msgs_from_holder(arr, out, seen_msgs, depth + 1); return
    map_cls = _java_class("java.util.Map")
    if map_cls is not None and safe(lambda: map_cls.isInstance(holder), False):
        vals = safe(lambda: map_cls.getMethod("values").invoke(holder))
        if vals is not None: _extract_msgs_from_holder(vals, out, seen_msgs, depth + 1); return
    hcls = safe(holder.getClass)
    for m_name in ("toArray", "values", "getSelectedMessages", "getMessages"):
        if hcls is None: break
        m = safe(lambda nm=m_name: hcls.getMethod(nm))
        if m is not None:
            safe(lambda mm=m: mm.setAccessible(True)); res = safe(lambda mm=m: mm.invoke(holder))
            if res is not None and res is not holder:
                _extract_msgs_from_holder(res, out, seen_msgs, depth + 1)
                if out: return
    if hcls is not None and depth < 2:
        cur_c = hcls
        for _ in range(2):
            if cur_c is None: break
            fields = safe(cur_c.getDeclaredFields) or ()
            for fld in fields:
                safe(lambda f=fld: f.setAccessible(True)); val = safe(lambda f=fld: f.get(holder))
                if val is not None and val is not holder: _extract_msgs_from_holder(val, out, seen_msgs, depth + 1)
            cur_c = safe(cur_c.getSuperclass)

def selected_messages(chat, selected=None):
    out = []
    if selected is not None: _extract_msgs_from_holder(selected, out, set(), 0); return out
    seen = set()
    for fname in ("selectedMessagesIds", "selectedMessagesCanCopyIds"):
        holder = safe(lambda n=fname: get_private_field(chat, n))
        if holder is not None:
            _extract_msgs_from_holder(holder, out, seen, 0)
            if out: return out
    return out

def topic_of(account, msg, dialog_id):
    try:
        if dialog_id > 0: return 0
        chat = MessagesController.getInstance(account).getChat(-dialog_id)
        if chat is None or not ChatObject.isForum(chat): return 0
        reply_to = msg.messageOwner.reply_to
        if reply_to is not None:
            topic = getattr(reply_to, "reply_to_top_id", 0) or getattr(reply_to, "reply_to_msg_id", 0)
            if topic: return topic
        return MessageObject.getTopicId(account, msg.messageOwner, True)
    except Exception as e: warn("topic id", e); return 0

def top_reply(account, topic, dialog_id):
    if not topic or topic <= 0: return None
    try:
        message = TLRPC.TL_message(); message.message = ""; message.id = topic
        message.peer_id = MessagesController.getInstance(account).getPeer(dialog_id)
        return MessageObject(account, message, False, False)
    except Exception as e: warn("top reply", e); return None

def new_bitmap(width, height): return Bitmap.createBitmap(max(1, int(width)), max(1, int(height)), Bitmap.Config.ARGB_8888)

def swap(old, new):
    if new is not old: old.recycle()
    return new

class BmpRef:
    def __init__(self, bmp): self.bmp = bmp; self.refs = 1; self.lock = threading.Lock()
    def retain(self):
        with self.lock:
            if self.refs <= 0 or self.bmp is None: return None
            self.refs += 1; return self.bmp
    def release(self):
        bmp = None
        with self.lock:
            self.refs -= 1
            if self.refs <= 0: bmp, self.bmp = self.bmp, None
        if bmp is not None: safe(bmp.recycle)

def cap_preview(bitmap, limit=None):
    width, height = bitmap.getWidth(), bitmap.getHeight(); scale = 1.0
    if limit is not None and max(width, height) > limit: scale = min(scale, limit / float(max(1, width, height)))
    sw, sh = max(1, int(round(width * scale))), max(1, int(round(height * scale)))
    if sw * sh * 4 > PREVIEW_LIMIT: scale = min(scale, math.sqrt(PREVIEW_LIMIT / float(max(1, width * height * 4))))
    if scale >= 1.0: return bitmap
    return rescale(bitmap, scale)

def encode_bitmap(bitmap, opt):
    out = ByteArrayOutputStream(); jpeg = not opt.sticker and opt.fmt.name == "JPEG"
    if jpeg: bitmap.compress(Bitmap.CompressFormat.JPEG, opt.quality, out)
    else: bitmap.compress(Bitmap.CompressFormat.PNG, 100, out)
    return out.toByteArray()

def rescale(bitmap, factor):
    bw, bh = max(1, bitmap.getWidth()), max(1, bitmap.getHeight()); max_dim = 8192.0; max_bytes = 200 * 1024 * 1024.0
    lim_dim = min(max_dim / bw, max_dim / bh); lim_mem = math.sqrt(max_bytes / float(bw * bh * 4))
    eff = min(float(factor), lim_dim, lim_mem)
    if eff <= 0: eff = 1.0
    width = max(1, int(round(bw * eff))); height = max(1, int(round(bh * eff)))
    if width == bw and height == bh: return bitmap
    return Bitmap.createScaledBitmap(bitmap, width, height, True)

def round_bitmap(bitmap, radius):
    width, height = bitmap.getWidth(), bitmap.getHeight(); radius = max(0, min(int(radius), min(width, height) // 2))
    if radius <= 0: return bitmap
    result = new_bitmap(width, height); canvas = Canvas(result); paint = Paint(Paint.ANTI_ALIAS_FLAG)
    paint.setColor(jint(Color.WHITE))
    canvas.drawRoundRect(RectF(0.0, 0.0, float(width), float(height)), float(radius), float(radius), paint)
    paint.setXfermode(PorterDuffXfermode(PorterDuff.Mode.SRC_IN)); canvas.drawBitmap(bitmap, 0.0, 0.0, paint); return result

def flatten(bitmap):
    if not bitmap.hasAlpha(): return bitmap
    result = new_bitmap(bitmap.getWidth(), bitmap.getHeight()); canvas = Canvas(result); canvas.drawColor(jint(Color.WHITE))
    canvas.drawBitmap(bitmap, 0.0, 0.0, None); return result

def opaque(bmp):
    width, height = bmp.getWidth(), bmp.getHeight()
    if width <= 0 or height <= 0 or not bmp.hasAlpha(): return None
    row, column = jarray(jint)(width), jarray(jint)(height)
    def row_hit(y): bmp.getPixels(row, 0, width, 0, y, width, 1); return any(pixel & 0xFF000000 for pixel in row[:])
    top = next((y for y in range(height) if row_hit(y)), None)
    if top is None: return None
    bottom = next(y for y in range(height - 1, top - 1, -1) if row_hit(y)) + 1; span = bottom - top
    def column_hit(x): bmp.getPixels(column, 0, 1, x, top, 1, span); return any(pixel & 0xFF000000 for pixel in column[:span])
    left = next(x for x in range(width) if column_hit(x)); right = next(x for x in range(width - 1, left - 1, -1) if column_hit(x)) + 1
    if (left, top, right, bottom) == (0, 0, width, height): return None
    return left, top, right, bottom

def fit_sticker(bmp):
    pad = 0; bounds = safe(lambda: opaque(bmp))
    if bounds: left, top, right, bottom = bounds; bmp = swap(bmp, Bitmap.createBitmap(bmp, left, top, right - left, bottom - top)); pad = 8
    width, height = bmp.getWidth(), bmp.getHeight(); scale = float(STICKER_SIDE - pad * 2) / max(width, height)
    new_w = max(1, min(STICKER_SIDE, int(round(width * scale)))); new_h = max(1, min(STICKER_SIDE, int(round(height * scale))))
    if new_w == width and new_h == height and pad == 0: return bmp
    result = new_bitmap(new_w + pad * 2, new_h + pad * 2); paint = Paint(Paint.ANTI_ALIAS_FLAG); paint.setFilterBitmap(True)
    paint.setDither(True); Canvas(result).drawBitmap(bmp, Rect(0, 0, width, height), Rect(pad, pad, pad + new_w, pad + new_h), paint)
    bmp.recycle(); return result

def write_webp(bmp, path):
    lossless = getattr(Bitmap.CompressFormat, "WEBP_LOSSLESS", None)
    lossy = getattr(Bitmap.CompressFormat, "WEBP_LOSSY", None) or Bitmap.CompressFormat.WEBP
    attempts = ([(lossless, 100)] if lossless is not None else []) + [(lossy, q) for q in WEBP_STEPS]; size = 0
    for fmt, quality in attempts:
        out = FileOutputStream(path)
        try: bmp.compress(fmt, quality, out)
        finally: out.close()
        size = os.path.getsize(path)
        if 0 < size <= STICKER_LIMIT: return
    raise Exception(f"стикер не влезает в 512 КБ ({size_text(size)})")

def image_size(path):
    options = BitmapFactory.Options(); options.inJustDecodeBounds = True; BitmapFactory.decodeFile(path, options)
    return options.outWidth, options.outHeight

def make_document(path, mime, sticker=False):
    file = File(path); document = TLRPC.TL_document(); document.id = 0; document.access_hash = 0
    document.file_reference = bytearray(); document.date = int(time.time()); document.mime_type = mime; document.size = file.length()
    document.dc_id = 0; name = TLRPC.TL_documentAttributeFilename(); name.file_name = file.getName(); document.attributes.add(name)
    if sticker:
        width, height = image_size(path)
        if width <= 0 or height <= 0 or width > STICKER_SIDE or height > STICKER_SIDE:
            raise Exception(f"неверный размер стикера: {width}×{height}")
        attr = TLRPC.TL_documentAttributeSticker(); attr.alt = ""; attr.stickerset = TLRPC.TL_inputStickerSetEmpty()
        size = TLRPC.TL_documentAttributeImageSize(); size.w, size.h = width, height; document.attributes.add(attr)
        document.attributes.add(size)
    source = ImageLoader.loadBitmap(path, None, 90, 90, True)
    if source is not None:
        thumb = ImageLoader.scaleAndSaveImage(source, 90.0, 90.0, 55, False)
        if thumb is not None: document.thumbs.add(thumb); document.flags |= 1
        source.recycle()
    return document

def media_local(loader, owner, attach=None, check_msg=True):
    getters = []
    if attach is not None:
        getters.append(lambda: loader.getPathToAttach(attach, False)); getters.append(lambda: loader.getPathToAttach(attach, True))
    if check_msg: getters.append(lambda: loader.getPathToMessage(owner))
    for get_path in getters:
        path = safe(get_path)
        if path is not None and path.exists() and path.length() > 0: return True
    return False

def media_waiter(loader, msg, owner, attach, name, check_msg=True):
    started = time.monotonic(); seen = [False]
    def check():
        if media_local(loader, owner, attach, check_msg=check_msg):
            if check_msg: safe(lambda: msg.checkMediaExistance(False))
            return not (name and safe(lambda: loader.isLoadingFile(name), False))
        loading = bool(name and safe(lambda: loader.isLoadingFile(name), False))
        if loading: seen[0] = True; return False
        return seen[0] or (time.monotonic() - started) > 0.35
    return check

def request_media(loader, msg):
    owner, priority = msg.messageOwner, FileLoader.PRIORITY_NORMAL_UP
    attach = getattr(owner, "attachPath", None) if owner is not None else None
    if attach and os.path.exists(str(attach)): return None
    document = safe(msg.getDocument)
    if document is not None:
        sticker = safe(lambda: MessageObject.isStickerDocument(document) or MessageObject.isAnimatedStickerDocument(document, True), False)
        if sticker:
            if media_local(loader, owner, document, check_msg=True): return None
            try:
                loader.loadFile(document, msg, priority, 1); name = safe(lambda: FileLoader.getAttachFileName(document))
                return media_waiter(loader, msg, owner, document, name, check_msg=True)
            except Exception as e: warn("sticker preload", e); return None
    thumbs = getattr(msg, "photoThumbs", None)
    if thumbs is None or thumbs.size() == 0: return None
    try:
        size = (safe(lambda: FileLoader.getClosestPhotoSizeWithSize(
            thumbs, AndroidUtilities.getPhotoSize(), False, None, True))
            or FileLoader.getClosestPhotoSizeWithSize(thumbs, AndroidUtilities.getPhotoSize()))
        if size is None or isinstance(size, (TLRPC.TL_photoStrippedSize, TLRPC.TL_photoPathSize, TLRPC.TL_photoCachedSize)): return None
        is_photo = document is None
        if media_local(loader, owner, size, check_msg=is_photo):
            if is_photo: safe(lambda: msg.checkMediaExistance(False))
            return None
        parent = getattr(msg, "photoThumbsObject", None)
        if parent is None:
            media = MessageObject.getMedia(owner)
            if media is not None: parent = getattr(media, "photo", None) or getattr(media, "document", None)
        location = ImageLocation.getForObject(size, parent) if parent is not None else None
        if location is None: return None
        name = safe(lambda: FileLoader.getAttachFileName(size))
        if not name: return None
        media_doc = document is not None and safe(
            lambda: MessageObject.isVideoDocument(document)
            or MessageObject.isGifDocument(document)
            or MessageObject.isRoundVideoDocument(document), False)
        if media_doc and int(getattr(document, "size", 0) or 0) <= 16 * 1024 * 1024:
            if not media_local(loader, owner, document, check_msg=True):
                try:
                    loader.loadFile(document, msg, priority, 0); d_name = safe(lambda: FileLoader.getAttachFileName(document))
                    if d_name: return media_waiter(loader, msg, owner, document, d_name, check_msg=True)
                except Exception as e: warn("media preload", e)
        cache_type = 0 if (is_photo or media_doc) else 1; loader.loadFile(location, msg, None, priority, cache_type)
        return media_waiter(loader, msg, owner, size, name, check_msg=is_photo)
    except Exception as e: warn("thumb preload", e); return None

def preload(msgs, account):
    loader = FileLoader.getInstance(account)
    checks = [check for check in (safe(lambda: request_media(loader, msg)) for msg in msgs) if check]
    if not checks: return
    deadline = time.monotonic() + 2.5
    while checks and time.monotonic() < deadline:
        checks = [check for check in checks if not safe(check, True)]
        if checks: time.sleep(0.04)

def msg_anim_media_path(msg, account):
    if msg is None: return None
    doc = safe(msg.getDocument)
    doc_mime = str(getattr(doc, "mime_type", "") or "").lower() if doc is not None else ""
    is_anim_doc = False
    if doc is not None:
        is_anim_doc = bool(safe(
            lambda: MessageObject.isVideoDocument(doc)
            or MessageObject.isGifDocument(doc)
            or MessageObject.isRoundVideoDocument(doc)
            or MessageObject.isAnimatedStickerDocument(doc, True)
            or (hasattr(MessageObject, "isVideoSticker") and MessageObject.isVideoSticker(doc))
            or (hasattr(MessageObject, "isVideoStickerDocument") and MessageObject.isVideoStickerDocument(doc)),
            False,
        ))
        if not is_anim_doc and doc_mime in ("video/webm", "video/mp4", "image/gif", "application/x-tgsticker"):
            is_anim_doc = True
    is_anim = bool(
        safe(msg.isGif, False)
        or safe(msg.isVideo, False)
        or safe(msg.isRoundVideo, False)
        or safe(msg.isAnimatedSticker, False)
        or safe(msg.isVideoSticker, False)
        or is_anim_doc
    )
    if not is_anim: return None
    owner = getattr(msg, "messageOwner", None)
    attach = getattr(owner, "attachPath", None) if owner is not None else None
    if attach and os.path.exists(str(attach)): return str(attach)
    loader = safe(lambda: FileLoader.getInstance(jint(account))) or safe(lambda: FileLoader.getInstance(account))
    if loader is None: return None
    for getter in (
        lambda: loader.getPathToMessage(owner) if owner is not None else None,
        lambda: loader.getPathToAttach(doc, True) if doc is not None else None,
        lambda: loader.getPathToAttach(doc, False) if doc is not None else None,
    ):
        f = safe(getter)
        if f is not None:
            p = safe(lambda f=f: str(f.getAbsolutePath()))
            if p and os.path.exists(p): return p
    return None

def missing_receiver(receiver):
    if receiver is None or not safe(receiver.hasImageSet, False): return None
    img_loc = safe(receiver.getImageLocation); img_key = safe(receiver.getImageKey)
    if img_loc is not None and img_key and not safe(receiver.hasNotThumb, False):
        return (img_loc, safe(receiver.getImageFilter), img_key,
                safe(receiver.getExt), safe(receiver.getParentObject),
                int(safe(receiver.getCacheType, 0) or 0),
                int(safe(receiver.getCurrentAccount, 0) or 0))
    thumb_loc = safe(receiver.getThumbLocation); thumb_key = safe(receiver.getThumbKey)
    if thumb_loc is not None and thumb_key and not safe(receiver.hasImageLoaded, False) and safe(receiver.getThumb) is None:
        return (thumb_loc, safe(receiver.getThumbFilter), thumb_key,
                safe(receiver.getExt), safe(receiver.getParentObject),
                int(safe(receiver.getCacheType, 0) or 0),
                int(safe(receiver.getCurrentAccount, 0) or 0))
    return None

def make_warmer(spec):
    loc, flt, key, ext, parent, cache_type, account = spec; rec = ImageReceiver(); rec.setCurrentAccount(jint(account))
    rec.setAllowLoadingOnAttachedOnly(False); rec.setAllowDecodeSingleFrame(True); rec.onAttachedToWindow()
    rec.setImage(loc, flt, None, ext, parent, jint(cache_type)); return rec, key

def snapshot(view):
    width, height = view.getWidth(), view.getHeight()
    if width <= 0 or height <= 0: return None
    bmp = new_bitmap(width, height); canvas = Canvas(bmp); drawn = threading.Event(); ok = [False]
    def draw():
        try: view.draw(canvas); ok[0] = True
        except Exception as e: warn("wallpaper snapshot", e)
        finally: drawn.set()
    run_on_ui_thread(draw)
    if not drawn.wait(2.0): return None
    if not ok[0]: bmp.recycle(); return None
    return bmp

def wallpaper(chat):
    content = safe(chat.getContentView); view = getattr(content, "backgroundView", None) if content is not None else None
    bmp = safe(lambda: snapshot(view)) if view is not None else None
    if bmp is not None: return bmp
    provider = chat.getResourceProvider()
    drawable = ((safe(content.getBackgroundImage) if content is not None else None)
                or (safe(provider.getWallpaperDrawable) if provider is not None else None)
                or Theme.getCachedWallpaper())
    if drawable is None: return None
    width, height = AndroidUtilities.displaySize.x, AndroidUtilities.displaySize.y; bmp = new_bitmap(width, height)
    canvas = Canvas(bmp)
    if Theme.isPatternWallpaper(): canvas.drawColor(jint(tcolor(Theme.key_chat_wallpaper, provider)))
    drawable.setBounds(0, 0, width, height); drawable.draw(canvas); return bmp

def tile_wallpaper(canvas, bmp, width, height, offset_x):
    bg_w, bg_h = bmp.getWidth(), bmp.getHeight(); scale = max(1.0, width / bg_w)
    tile_w, tile_h = max(1, int(round(bg_w * scale))), max(1, int(round(bg_h * scale)))
    x = -max(0, min(tile_w - width, int(offset_x))); top = 0 if height >= tile_h else (height - tile_h) // 2
    src, paint, flip = Rect(0, 0, bg_w, bg_h), Paint(Paint.FILTER_BITMAP_FLAG), False
    while top < height:
        canvas.save()
        if flip: canvas.scale(1.0, -1.0, 0.0, top + tile_h / 2.0)
        canvas.drawBitmap(bmp, src, Rect(x, top, x + tile_w, top + tile_h), paint); canvas.restore(); top += tile_h; flip = not flip

def blur_region(canvas, bitmap, rect, radius, angle=0):
    bounds = RectF(rect); matrix = None
    if angle: matrix = Matrix(); matrix.setRotate(float(angle), rect.centerX(), rect.centerY()); matrix.mapRect(bounds)
    left, top = max(0, int(bounds.left)), max(0, int(bounds.top)); right = min(bitmap.getWidth(), int(bounds.right + 0.999))
    bottom = min(bitmap.getHeight(), int(bounds.bottom + 0.999))
    if right <= left or bottom <= top: return
    width, height = right - left, bottom - top; region = Bitmap.createBitmap(bitmap, left, top, width, height)
    try:
        Utilities.stackBlurBitmap(region, max(6, min(18, int(max(width, height) / 18)))); path = Path()
        path.addRoundRect(rect, float(radius), float(radius), Path.Direction.CW)
        if matrix is not None: path.transform(matrix)
        paint = Paint(Paint.ANTI_ALIAS_FLAG); paint.setFilterBitmap(True); canvas.save(); canvas.clipPath(path)
        canvas.drawBitmap(region, float(left), float(top), paint); canvas.restore()
    finally: region.recycle()


def _to_int(val, default=0):
    if val is None: return default
    try: return int(val)
    except Exception: return default

def tmp_dir():
    context = ApplicationLoader.applicationContext; base = context.getExternalCacheDir() or context.getCacheDir()
    path = os.path.join(base.getAbsolutePath(), __id__); os.makedirs(path, exist_ok=True); return path

def file_uri(path):
    context = ApplicationLoader.applicationContext
    return FileProvider.getUriForFile(context, f"{context.getPackageName()}.provider", File(path))

def safe_pil():
    try:
        from PIL import Image
        return Image
    except Exception: return None

def deferred(fn):
    def hook(param): target = param.thisObject; run_on_ui_thread(lambda: fn(target))
    return hook

def call_private(obj, name, types=(), args=()):
    method = obj.getClass().getDeclaredMethod(name, *types); method.setAccessible(True); return method.invoke(obj, *args)

def action_mode(chat): bar = chat.getActionBar(); return bar is not None and bar.isActionModeShowed()

