import json
import os
import time
import logging
from datetime import datetime
from telegram import (
    Update, ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardButton, InlineKeyboardMarkup,
)
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters,
)

logging.basicConfig(level=logging.INFO)

TOKEN = "9260746964:AAGktkUne8Sk9whVnDQLr_dujhXx_PEM0_0"
ADMIN_ID = 1927837495

DATA_FILE = "zones.json"
USERS_FILE = "users.json"
REVIEWS_FILE = "reviews.json"   # YANGI

# ---- Tarif sozlamalari ----
FREE_ZONES = 3
PRICE_VIEW = 10000      # so'm/oy (zonalarni cheksiz ko'rish)
PRICE_ADD = 30000       # so'm/oy (zona qo'shish)
SUB_DAYS = 30
LIFETIME = 4102444800   # YANGI: 2100-yil, "umrbod" degani
CARD_TEXT = "💳 Karta raqami: 5614 6821 1599 3604\nEgasi: Akmalov Behruz"   # o'zingiznikini yozing

# ---- Tugma nomlari ----
BTN_ZONES = "🎣 Ovlash zonalari"
BTN_ADD = "➕ Zona qo'shish"
BTN_ACCOUNT = "💳 Obuna va hisobim"
BTN_ADMIN = "👤 Admin bilan bog'lanish"
BTN_BUG = "🐞 Bag haqida xabar berish"
BTN_PANEL = "🛠 Admin panel"
BTN_ADD_REGION = "🏞 Viloyat qo'shish"
BTN_ADD_ZONE_ADM = "📍 Viloyatga zona qo'shish"
BTN_DELETE = "🗑 O'chirish"   # YANGI
BTN_BACK = "⬅️ Asosiy menyu"

CONTACT_TEXT = """🎣 Assalomu alaykum!

👨‍💼 Administrator bilan bog‘lanish uchun quyidagi havola ustiga bosing:
👉 @Last_Predator

🕒  Ish vaqti:
📅 Har kuni: 13:30 dan 22:00 gacha.

📩 Murojaatlaringizni kutib qolamiz!

🎣 Fishing Zones UZ"""


DEFAULT_DATA = {
    "Toshkent Shahari": {},
    "Andijon viloyati": {},
    "Buxoro viloyati": {},
    "Fargʻona viloyati ": {},
    "Jizzax viloyati": {},
    "Namangan viloyati": {},
    "Navoiy viloyati": {},
    "Qashqadaryo viloyati": {},
    "Samarqand viloyati": {},
    "Sirdaryo viloyati": {},
    "Surxondaryo viloyati": {},
    "Toshkent viloyati": {},
    "Xorazm viloyati": {},

}


# ---------- Saqlash ----------
def save_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    save_json(path, default)
    return json.loads(json.dumps(default))


DATA = load_json(DATA_FILE, DEFAULT_DATA)
USERS = load_json(USERS_FILE, {})
REVIEWS = load_json(REVIEWS_FILE, {})   # YANGI: {"viloyat|zona": [{"uid","name","text","ts"}]}


def get_user(uid: int):
    u = USERS.setdefault(str(uid), {})
    u.setdefault("viewed", [])
    u.setdefault("refs", 0)
    u.setdefault("ref_by", None)
    u.setdefault("view_until", 0)
    u.setdefault("add_until", 0)
    return u


# YANGI: username'ni eslab qolish (/unlimited @username uchun)
def remember(user):
    u = get_user(user.id)
    uname = (user.username or "").lower()
    if u.get("username") != uname:
        u["username"] = uname
        save_json(USERS_FILE, USERS)
    return u


# YANGI: ID yoki @username bo'yicha foydalanuvchini topish
def find_user(arg: str):
    arg = arg.strip()
    if arg.isdigit():
        return int(arg) if arg in USERS else None
    name = arg.lstrip("@").lower()
    for uid, u in USERS.items():
        if name and u.get("username") == name:
            return int(uid)
    return None


def active(ts) -> bool:
    return ts > time.time()


def fmt_date(ts) -> str:
    if ts >= LIFETIME:   # YANGI
        return "umrbod"
    return datetime.fromtimestamp(ts).strftime("%d.%m.%Y")


def is_admin(uid: int) -> bool:
    return uid == ADMIN_ID


def view_limit(u) -> int:
    return FREE_ZONES + u["refs"]


# ---------- Menyular ----------
def main_menu(uid: int):
    rows = [
        [KeyboardButton(BTN_ZONES)],
        [KeyboardButton(BTN_ADD)],
        [KeyboardButton(BTN_ACCOUNT)],
        [KeyboardButton(BTN_ADMIN)],
        [KeyboardButton(BTN_BUG)],
    ]
    if is_admin(uid):
        rows.append([KeyboardButton(BTN_PANEL)])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


def admin_menu():
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton(BTN_ADD_REGION)],
            [KeyboardButton(BTN_ADD_ZONE_ADM)],
            [KeyboardButton(BTN_DELETE)],   # YANGI
            [KeyboardButton(BTN_BACK)],
        ],
        resize_keyboard=True,
    )


def regions_markup(prefix="reg"):
    rows = [[InlineKeyboardButton(n, callback_data=f"{prefix}:{i}")] for i, n in enumerate(DATA)]
    return InlineKeyboardMarkup(rows)


def zones_markup(reg_index: int):
    region = list(DATA)[reg_index]
    rows = [[InlineKeyboardButton(z, callback_data=f"zone:{reg_index}:{j}")]
            for j, z in enumerate(DATA[region])]
    rows.append([InlineKeyboardButton("⬅️ Viloyatlarga qaytish", callback_data="back")])
    return InlineKeyboardMarkup(rows)


def plans_markup():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"💳 Ko'rish obunasi — {PRICE_VIEW:,} so'm/oy".replace(",", " "), callback_data="plan:view")],
        [InlineKeyboardButton(f"💳 Zona qo'shish — {PRICE_ADD:,} so'm/oy".replace(",", " "), callback_data="plan:add")],
    ])


# ---------- /start (taklif havolasi bilan) ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    user = update.effective_user
    is_new = str(user.id) not in USERS
    u = remember(user)   # YANGI (avval: get_user(user.id))

    if is_new and context.args and context.args[0].startswith("ref_"):
        try:
            ref_id = int(context.args[0][4:])
        except ValueError:
            ref_id = None
        if ref_id and ref_id != user.id and str(ref_id) in USERS:
            u["ref_by"] = ref_id
            USERS[str(ref_id)]["refs"] += 1
            try:
                await context.bot.send_message(
                    ref_id, f"🎉 Do'stingiz botga qo'shildi! Sizga +1 zona ochildi."
                )
            except Exception:
                pass
    save_json(USERS_FILE, USERS)

    await update.message.reply_text(
        "Salom! Fishing Zones UZ botiga xush kelibsiz.\n"
        f"Dastlabki {FREE_ZONES} ta zona bepul. Kerakli bo'limni tanlang:",
        reply_markup=main_menu(user.id),
    )


# YANGI: /unlimited ID yoki @username [kun | off]
async def unlimited(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    usage = (
        "Ishlatish:\n"
        "/unlimited ID yoki @username — umrbod\n"
        "/unlimited ID yoki @username 30 — 30 kun\n"
        "/unlimited ID yoki @username off — bekor qilish"
    )
    if not context.args:
        await update.message.reply_text(usage)
        return

    uid = find_user(context.args[0])
    if uid is None:
        await update.message.reply_text(
            "Foydalanuvchi topilmadi. U botga kamida bir marta /start bosgan bo'lishi kerak."
        )
        return

    opt = context.args[1].lower() if len(context.args) > 1 else None
    u = get_user(uid)

    if opt is None:
        u["view_until"] = LIFETIME
        msg = "🎁 Sizga umrbod cheksiz ko'rish ochildi!"
        reply = f"✅ {uid} ga umrbod cheksiz ko'rish berildi."
    elif opt in ("off", "0"):
        u["view_until"] = 0
        msg = None
        reply = f"✅ {uid} ning cheksiz ko'rishi bekor qilindi."
    elif opt.isdigit():
        u["view_until"] = time.time() + int(opt) * 86400
        msg = f"🎁 Sizga {fmt_date(u['view_until'])} gacha cheksiz ko'rish ochildi!"
        reply = f"✅ {uid} ga {opt} kunlik cheksiz ko'rish berildi."
    else:
        await update.message.reply_text(usage)
        return

    save_json(USERS_FILE, USERS)
    await update.message.reply_text(reply)
    if msg:
        try:
            await context.bot.send_message(uid, msg)
        except Exception:
            pass


# ---------- Hisob ----------
async def show_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    u = get_user(user.id)
    link = f"https://t.me/{context.bot.username}?start=ref_{user.id}"

    if active(u["view_until"]):
        # YANGI: umrbod bo'lsa alohida yozuv
        view_line = ("♾ Cheksiz ko'rish: umrbod" if u["view_until"] >= LIFETIME
                     else f"✅ Cheksiz ko'rish: {fmt_date(u['view_until'])} gacha")
    else:
        view_line = f"🆓 Ko'rilgan zonalar: {len(u['viewed'])} / {view_limit(u)}"
    add_line = (f"✅ Zona qo'shish: {fmt_date(u['add_until'])} gacha"
                if active(u["add_until"]) else "❌ Zona qo'shish obunasi yo'q")

    await update.message.reply_text(
        "📊 Hisobingiz\n\n"
        f"{view_line}\n{add_line}\n"
        f"👥 Taklif qilgan do'stlar: {u['refs']}\n\n"
        f"Har bir yangi do'st = +1 bepul zona.\nSizning havolangiz:\n{link}",
        reply_markup=plans_markup(),
    )


# ---------- Chek yuborish ----------
async def send_receipt(update, context, plan, photo_id=None, text=None):
    user = update.effective_user
    uname = f"@{user.username}" if user.username else "username yo'q"
    price = PRICE_VIEW if plan == "view" else PRICE_ADD
    plan_name = "Ko'rish" if plan == "view" else "Zona qo'shish"
    caption = (
        "💳 Yangi to'lov cheki\n\n"
        f"👤 {user.full_name}\n🔗 {uname}\n🆔 {user.id}\n"
        f"📦 Tarif: {plan_name} ({price} so'm)\n"
        + (f"\n💬 {text}" if text else "")
    )
    markup = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"pok:{user.id}:{plan}"),
        InlineKeyboardButton("❌ Rad etish", callback_data=f"pno:{user.id}"),
    ]])
    if photo_id:
        await context.bot.send_photo(ADMIN_ID, photo_id, caption=caption, reply_markup=markup)
    else:
        await context.bot.send_message(ADMIN_ID, caption, reply_markup=markup)
    context.user_data.clear()
    await update.message.reply_text(
        "Chekingiz adminga yuborildi. Tasdiqlangach xabar olasiz ✅",
        reply_markup=main_menu(user.id),
    )


async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("state") == "receipt":
        await send_receipt(update, context, context.user_data["plan"],
                           photo_id=update.message.photo[-1].file_id,
                           text=update.message.caption)


# ---------- Inline tugmalar ----------
async def callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    user = update.effective_user
    remember(user)   # YANGI

    if data == "back":
        await q.edit_message_text("Viloyatni tanlang:", reply_markup=regions_markup())

    elif data.startswith("reg:"):
        i = int(data.split(":")[1])
        region = list(DATA)[i]
        text = f"📍 {region}\nZonani tanlang:" if DATA[region] else f"📍 {region}\nBu viloyatda hozircha zona yo'q."
        await q.edit_message_text(text, reply_markup=zones_markup(i))

    elif data.startswith("zone:"):
        _, i, j = data.split(":")
        i, j = int(i), int(j)
        region = list(DATA)[i]
        zone = list(DATA[region])[j]
        key = f"{region}|{zone}"
        u = get_user(user.id)
        # YANGI: sharh tugmalari qo'shildi
        back = InlineKeyboardMarkup([
            [InlineKeyboardButton(f"💬 Sharhlar ({len(REVIEWS.get(key, []))})", callback_data=f"rv:{i}:{j}"),
             InlineKeyboardButton("✍️ Sharh yozish", callback_data=f"rw:{i}:{j}")],
            [InlineKeyboardButton("⬅️ Orqaga", callback_data=f"reg:{i}")],
        ])

        allowed = is_admin(user.id) or active(u["view_until"]) or key in u["viewed"]
        footer = ""
        if not allowed and len(u["viewed"]) < view_limit(u):
            u["viewed"].append(key)
            save_json(USERS_FILE, USERS)
            allowed = True
            footer = f"\n\n🆓 Bepul zonalar: {len(u['viewed'])} / {view_limit(u)}"

        if allowed:
            info = DATA[region][zone] or "Bu zona haqida ma'lumot hali qo'shilmagan."
            await q.edit_message_text(f"🎣 {zone}\n📍 {region}\n\n{info}{footer}", reply_markup=back)
        else:
            link = f"https://t.me/{context.bot.username}?start=ref_{user.id}"
            await q.edit_message_text(
                f"🔒 Bepul limit tugadi ({view_limit(u)} ta zona).\n\n"
                f"• Obuna oling: {PRICE_VIEW} so'm/oy, zonalar cheksiz.\n"
                f"• Yoki do'st taklif qiling (har biri +1 zona):\n{link}",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton(f"💳 Obuna — {PRICE_VIEW} so'm/oy", callback_data="plan:view")],
                    [InlineKeyboardButton("⬅️ Orqaga", callback_data=f"reg:{i}")],
                ]),
            )

    # ---- To'lov tarifi tanlandi ----
    elif data.startswith("plan:"):
        plan = data.split(":")[1]
        price = PRICE_VIEW if plan == "view" else PRICE_ADD
        context.user_data["state"] = "receipt"
        context.user_data["plan"] = plan
        await q.message.reply_text(
            f"To'lov summasi: {price} so'm ({SUB_DAYS} kun)\n\n{CARD_TEXT}\n\n"
            "To'lovdan keyin chek (skrinshot)ni shu yerga yuboring 📎"
        )

    # ---- Admin: to'lovni tasdiqlash / rad etish ----
    elif data.startswith("pok:") and is_admin(user.id):
        _, uid, plan = data.split(":")
        u = get_user(int(uid))
        field = "view_until" if plan == "view" else "add_until"
        u[field] = max(time.time(), u[field]) + SUB_DAYS * 86400
        save_json(USERS_FILE, USERS)
        await q.edit_message_reply_markup(None)
        await q.message.reply_text(f"✅ Tasdiqlandi: {uid} → {fmt_date(u[field])} gacha")
        try:
            await context.bot.send_message(int(uid), f"✅ To'lov tasdiqlandi! Obuna {fmt_date(u[field])} gacha faol.")
        except Exception:
            pass

    elif data.startswith("pno:") and is_admin(user.id):
        uid = int(data.split(":")[1])
        await q.edit_message_reply_markup(None)
        await q.message.reply_text(f"❌ Rad etildi: {uid}")
        try:
            await context.bot.send_message(uid, "❌ To'lovingiz tasdiqlanmadi. Admin bilan bog'laning.")
        except Exception:
            pass

    # ---- Obunali foydalanuvchi: zona qo'shish uchun viloyat tanlash ----
    elif data.startswith("ureg:"):
        u = get_user(user.id)
        if not active(u["add_until"]):
            return
        region = list(DATA)[int(data.split(":")[1])]
        context.user_data["state"] = "uz_name"
        context.user_data["region"] = region
        await q.edit_message_text(f"📍 {region}\n\nZona nomini yozing:")

    # ---- Admin: foydalanuvchi qo'shgan zonani tasdiqlash ----
    elif data.startswith("zok:") and is_admin(user.id):
        pid = data.split(":")[1]
        p = context.bot_data.get("pending", {}).pop(pid, None)
        await q.edit_message_reply_markup(None)
        if not p:
            await q.message.reply_text("Bu so'rov topilmadi (bot qayta ishga tushgan bo'lishi mumkin).")
            return
        DATA.setdefault(p["region"], {})[p["name"]] = p["info"]
        save_json(DATA_FILE, DATA)
        await q.message.reply_text(f"✅ \"{p['name']}\" zonasi qo'shildi.")
        try:
            await context.bot.send_message(p["user"], f"✅ \"{p['name']}\" zonangiz tasdiqlandi va botga qo'shildi!")
        except Exception:
            pass

    elif data.startswith("zno:") and is_admin(user.id):
        pid = data.split(":")[1]
        p = context.bot_data.get("pending", {}).pop(pid, None)
        await q.edit_message_reply_markup(None)
        await q.message.reply_text("❌ Zona rad etildi.")
        if p:
            try:
                await context.bot.send_message(p["user"], f"❌ \"{p['name']}\" zonangiz tasdiqlanmadi.")
            except Exception:
                pass

    # ---- Admin: zona qo'shish uchun viloyat ----
    elif data.startswith("areg:") and is_admin(user.id):
        region = list(DATA)[int(data.split(":")[1])]
        context.user_data["state"] = "add_zone_name"
        context.user_data["region"] = region
        await q.edit_message_text(f"📍 {region}\n\nYangi zona nomini yozing:")

    # ================= YANGI: sharhlar =================
    elif data.startswith("rv:"):
        _, i, j = data.split(":")
        region = list(DATA)[int(i)]
        zone = list(DATA[region])[int(j)]
        items = REVIEWS.get(f"{region}|{zone}", [])[-6:]
        if items:
            body = "\n\n".join(
                f"👤 {r['name']} ({fmt_date(r['ts'])})\n{r['text']}" for r in reversed(items)
            )
        else:
            body = "Hozircha sharh yo'q. Birinchi bo'ling! ✍️"
        await q.edit_message_text(
            f"💬 {zone} — sharhlar\n\n{body}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✍️ Sharh yozish", callback_data=f"rw:{i}:{j}")],
                [InlineKeyboardButton("⬅️ Zonaga qaytish", callback_data=f"zone:{i}:{j}")],
            ]),
        )

    elif data.startswith("rw:"):
        _, i, j = data.split(":")
        region = list(DATA)[int(i)]
        zone = list(DATA[region])[int(j)]
        key = f"{region}|{zone}"
        u = get_user(user.id)
        if not (is_admin(user.id) or active(u["view_until"]) or key in u["viewed"]):
            await q.message.reply_text("Sharh yozish uchun avval zonani oching.")
            return
        context.user_data["state"] = "review"
        context.user_data["rv_key"] = key
        await q.message.reply_text(f"✍️ \"{zone}\" haqida sharhingizni yozing (400 belgigacha):")

    # ================= YANGI: admin o'chirish =================
    elif data.startswith("dreg:") and is_admin(user.id):
        i = int(data.split(":")[1])
        region = list(DATA)[i]
        rows = [[InlineKeyboardButton(f"🗑 {z}", callback_data=f"dz:{i}:{j}")]
                for j, z in enumerate(DATA[region])]
        rows.append([InlineKeyboardButton("🗑 Butun viloyatni o'chirish", callback_data=f"dr:{i}")])
        await q.edit_message_text(f"📍 {region}\nNimani o'chiramiz?", reply_markup=InlineKeyboardMarkup(rows))

    elif data.startswith("dz:") and is_admin(user.id):
        _, i, j = data.split(":")
        region = list(DATA)[int(i)]
        zone = list(DATA[region])[int(j)]
        await q.edit_message_text(
            f"Rostdan \"{zone}\" ({region}) zonasini o'chiraysizmi?",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Ha", callback_data=f"dzy:{i}:{j}"),
                InlineKeyboardButton("❌ Yo'q", callback_data=f"dreg:{i}"),
            ]]),
        )

    elif data.startswith("dzy:") and is_admin(user.id):
        _, i, j = data.split(":")
        region = list(DATA)[int(i)]
        zone = list(DATA[region])[int(j)]
        del DATA[region][zone]
        REVIEWS.pop(f"{region}|{zone}", None)
        save_json(DATA_FILE, DATA)
        save_json(REVIEWS_FILE, REVIEWS)
        await q.edit_message_text(f"✅ \"{zone}\" zonasi o'chirildi.")

    elif data.startswith("dr:") and is_admin(user.id):
        i = int(data.split(":")[1])
        region = list(DATA)[i]
        await q.edit_message_text(
            f"Rostdan \"{region}\" viloyatini barcha zonalari bilan o'chiraysizmi?",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Ha", callback_data=f"dry:{i}"),
                InlineKeyboardButton("❌ Yo'q", callback_data=f"dreg:{i}"),
            ]]),
        )

    elif data.startswith("dry:") and is_admin(user.id):
        region = list(DATA)[int(data.split(":")[1])]
        del DATA[region]
        for k in [k for k in REVIEWS if k.startswith(f"{region}|")]:
            del REVIEWS[k]
        save_json(DATA_FILE, DATA)
        save_json(REVIEWS_FILE, REVIEWS)
        await q.edit_message_text(f"✅ \"{region}\" viloyati o'chirildi.")


# ---------- Matnli xabarlar ----------
async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user = update.effective_user
    admin = is_admin(user.id)
    remember(user)   # YANGI (avval: get_user(user.id))

    # ----- Menyu tugmalari -----
    if text == BTN_ZONES:
        context.user_data.clear()
        if not DATA:
            await update.message.reply_text("Hozircha viloyatlar yo'q.")
            return
        await update.message.reply_text("Viloyatni tanlang:", reply_markup=regions_markup())
        return

    if text == BTN_ADD:
        context.user_data.clear()
        u = get_user(user.id)
        if admin:
            await update.message.reply_text("Siz adminsiz: 🛠 Admin panel orqali zona qo'shing.")
        elif active(u["add_until"]):
            if not DATA:
                await update.message.reply_text("Hozircha viloyatlar yo'q.")
                return
            await update.message.reply_text(
                "Zonangiz qaysi viloyatda?", reply_markup=regions_markup("ureg")
            )
        else:
            await update.message.reply_text(
                f"Zona qo'shish pullik: {PRICE_ADD} so'm/oy.\n"
                "Zona qo'shish uchun matn shu yerga yoziladi.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(
                    f"💳 Obuna — {PRICE_ADD} so'm/oy", callback_data="plan:add")]]),
            )
        return

    if text == BTN_ACCOUNT:
        context.user_data.clear()
        await show_account(update, context)
        return

    if text == BTN_ADMIN:
        context.user_data.clear()
        await update.message.reply_text(CONTACT_TEXT)
        return

    if text == BTN_BUG:
        context.user_data.clear()
        context.user_data["state"] = "bug"
        await update.message.reply_text("Bag haqida batafsil yozing. Xabaringiz adminga yuboriladi:")
        return

    # ----- Admin tugmalari -----
    if admin:
        if text == BTN_PANEL:
            context.user_data.clear()
            await update.message.reply_text("🛠 Admin panel:", reply_markup=admin_menu())
            return
        if text == BTN_BACK:
            context.user_data.clear()
            await update.message.reply_text("Asosiy menyu:", reply_markup=main_menu(user.id))
            return
        if text == BTN_ADD_REGION:
            context.user_data.clear()
            context.user_data["state"] = "add_region"
            await update.message.reply_text("Yangi viloyat nomini yozing:")
            return
        if text == BTN_ADD_ZONE_ADM:
            context.user_data.clear()
            if not DATA:
                await update.message.reply_text("Avval viloyat qo'shing.")
                return
            await update.message.reply_text("Qaysi viloyatga zona qo'shamiz?", reply_markup=regions_markup("areg"))
            return
        # YANGI: o'chirish
        if text == BTN_DELETE:
            context.user_data.clear()
            if not DATA:
                await update.message.reply_text("O'chirish uchun hech narsa yo'q.")
                return
            await update.message.reply_text("Qaysi viloyatdan o'chiramiz?", reply_markup=regions_markup("dreg"))
            return

    # ----- Holatlar -----
    state = context.user_data.get("state")

    # YANGI: sharh yozish
    if state == "review":
        key = context.user_data["rv_key"]
        lst = [r for r in REVIEWS.get(key, []) if r["uid"] != user.id]
        lst.append({"uid": user.id, "name": user.first_name, "text": text.strip()[:400], "ts": time.time()})
        REVIEWS[key] = lst
        save_json(REVIEWS_FILE, REVIEWS)
        context.user_data.clear()
        await update.message.reply_text("✅ Sharhingiz qo'shildi!", reply_markup=main_menu(user.id))
        return

    if state == "bug":
        context.user_data.clear()
        uname = f"@{user.username}" if user.username else "username yo'q"
        await context.bot.send_message(
            ADMIN_ID,
            "🐞 Yangi bag xabari\n\n"
            f"👤 Kimdan: {user.full_name}\n🔗 Username: {uname}\n🆔 ID: {user.id}\n\n💬 Xabar:\n{text}",
        )
        await update.message.reply_text("Rahmat! Xabaringiz adminga yuborildi ✅", reply_markup=main_menu(user.id))
        return

    if state == "receipt":
        await send_receipt(update, context, context.user_data["plan"], text=text)
        return

    # Obunali foydalanuvchi zona yuboryapti
    if state == "uz_name":
        context.user_data["zone_name"] = text.strip()
        context.user_data["state"] = "uz_info"
        await update.message.reply_text("Zona haqida ma'lumot yozing (manzil, baliq turlari, narx...):")
        return

    if state == "uz_info":
        pend = context.bot_data.setdefault("pending", {})
        pid = str(int(time.time() * 1000))
        pend[pid] = {
            "region": context.user_data["region"],
            "name": context.user_data["zone_name"],
            "info": text.strip(),
            "user": user.id,
        }
        uname = f"@{user.username}" if user.username else "username yo'q"
        await context.bot.send_message(
            ADMIN_ID,
            "📍 Yangi zona so'rovi\n\n"
            f"👤 {user.full_name} ({uname}, {user.id})\n"
            f"Viloyat: {pend[pid]['region']}\nZona: {pend[pid]['name']}\n\n{pend[pid]['info']}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Qo'shish", callback_data=f"zok:{pid}"),
                InlineKeyboardButton("❌ Rad etish", callback_data=f"zno:{pid}"),
            ]]),
        )
        context.user_data.clear()
        await update.message.reply_text("Zonangiz adminga yuborildi. Tasdiqlangach xabar olasiz ✅",
                                        reply_markup=main_menu(user.id))
        return

    # Admin holatlari
    if admin and state == "add_region":
        name = text.strip()
        if name in DATA:
            await update.message.reply_text("Bu viloyat allaqachon bor. Boshqa nom yozing:")
            return
        DATA[name] = {}
        save_json(DATA_FILE, DATA)
        context.user_data.clear()
        await update.message.reply_text(f"✅ \"{name}\" viloyati qo'shildi.", reply_markup=admin_menu())
        return

    if admin and state == "add_zone_name":
        name = text.strip()
        if name in DATA[context.user_data["region"]]:
            await update.message.reply_text("Bu zona allaqachon bor. Boshqa nom yozing:")
            return
        context.user_data["zone_name"] = name
        context.user_data["state"] = "add_zone_info"
        await update.message.reply_text("Zona haqida ma'lumot yozing (kerak bo'lmasa \"-\" yuboring):")
        return

    if admin and state == "add_zone_info":
        region = context.user_data["region"]
        name = context.user_data["zone_name"]
        DATA[region][name] = "" if text.strip() == "-" else text.strip()
        save_json(DATA_FILE, DATA)
        context.user_data.clear()
        await update.message.reply_text(f"✅ \"{name}\" zonasi \"{region}\" ga qo'shildi.", reply_markup=admin_menu())
        return

    await update.message.reply_text("Iltimos, quyidagi tugmalardan birini tanlang:", reply_markup=main_menu(user.id))


def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("unlimited", unlimited))   # YANGI
    app.add_handler(CallbackQueryHandler(callbacks))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    app.run_polling()


if __name__ == "__main__":
    main()