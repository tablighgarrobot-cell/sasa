import os, asyncio, sqlite3, json, logging, re
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
TOKEN=os.getenv('BOT_TOKEN',''); OWNER=int(os.getenv('OWNER_ID','0')); CHANNEL=os.getenv('CHANNEL_ID',''); DB=os.getenv('DB_PATH','market.db')

if not TOKEN or not OWNER: raise RuntimeError('BOT_TOKEN و OWNER_ID را تنظیم کنید')

# --- Premium Emojis Loader ---
CUSTOM_EMOJIS = {}
TEAM_LOGOS = {}
try:
    with open('premium_emojis.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
        TEAM_LOGOS = data.pop('team_logos', {})
        CUSTOM_EMOJIS = data
except Exception as e:
    logging.warning(f"Could not load premium_emojis.json: {e}")

def pe(text):
    """Replaces standard emojis with premium ones using tg-emoji tags."""
    if not text or not CUSTOM_EMOJIS: return text
    if '<tg-emoji' in text: return text
    for emoji, emoji_id in CUSTOM_EMOJIS.items():
        tag = f'<tg-emoji emoji-id="{emoji_id}">{emoji}</tg-emoji>'
        text = text.replace(emoji + '\ufe0f', tag)
        text = text.replace(emoji, tag)
    return text

def team_display(name):
    """
    Replaces country flags with team-specific premium logos.
    Prioritizes exact team name matches (e.g., Marseille gets Marseille logo, not PSG).
    """
    # Loop through all saved team logos to find the correct one
    for team_key, emoji_id in TEAM_LOGOS.items():
        if team_key in name:
            # Clean the name by removing the country flag
            clean_name = name
            for flag in ('🇬🇧 ', '🇪🇸 ', '🇮🇹 ', '🇩🇪 ', '🇫🇷 '):
                clean_name = clean_name.replace(flag, '')
            # Return the team's specific logo
            return f'<tg-emoji emoji-id="{emoji_id}">🏟</tg-emoji> {clean_name}'
    
    # If no specific logo was found, fallback to the default premium emojis (e.g., country flag)
    return pe(name)

def clean_input(text):
    """Strips tg-emoji tags and standard emojis to match database names accurately."""
    text = re.sub(r'<tg-emoji[^>]*>.*?</tg-emoji>', '', text)
    for flag in ('🏟', '🇬🇧', '🇪🇸', '🇮🇹', '🇩🇪', '🇫🇷'):
        text = text.replace(flag, '')
    return text.strip()
# -----------------------------

d=sqlite3.connect(DB,check_same_thread=False); d.row_factory=sqlite3.Row
d.execute('PRAGMA busy_timeout=5000')
d.execute('PRAGMA journal_mode=WAL')
d.executescript('''CREATE TABLE IF NOT EXISTS owners(tg INTEGER PRIMARY KEY); CREATE TABLE IF NOT EXISTS teams(id INTEGER PRIMARY KEY, tg INTEGER UNIQUE, name TEXT UNIQUE, active INTEGER DEFAULT 1); CREATE TABLE IF NOT EXISTS team_managers(team_id INTEGER NOT NULL, tg INTEGER NOT NULL UNIQUE, PRIMARY KEY(team_id,tg), FOREIGN KEY(team_id) REFERENCES teams(id)); CREATE TABLE IF NOT EXISTS pending_teams(name TEXT PRIMARY KEY, username TEXT UNIQUE); CREATE TABLE IF NOT EXISTS deals(id INTEGER PRIMARY KEY, player TEXT, pos TEXT, old INTEGER, new INTEGER, amount INTEGER, duration TEXT, status TEXT, turn INTEGER, proposer INTEGER);'''); 

for _column, _definition in (("swap_player", "TEXT"), ("swap_cash", "INTEGER DEFAULT 0"), ("turn_team", "INTEGER")):
 try: d.execute(f'ALTER TABLE deals ADD COLUMN {_column} {_definition}')
 except sqlite3.OperationalError as _e:
  if 'duplicate column name' not in str(_e).lower(): raise
d.execute('INSERT OR IGNORE INTO owners(tg) VALUES(?)',(OWNER,))

SEED_TEAMS = [
('🇬🇧 منچسترسیتی','PvLoc'),('🇬🇧 لیورپول','SHSPBH_10'),('🇬🇧 آرسنال','HP_AMYT'),('🇬🇧 چلسی','mahanam47'),('🇬🇧 منچستریونایتد','DarkLineDX'),('🇬🇧 تاتنهام','KaDurant'),('🇬🇧 استون ویلا','Liv_41148'),('🇬🇧 نیوکاسل','Arman_arm17'),('🇬🇧 برایتون','mohamadovg'),('🇬🇧 ناتینگهام فارست','SaM5uz'),('🇬🇧 وستهم','AntonyR14'),('🇬🇧 بورنموث','Gojo_7777'),('🇬🇧 برنتفورد','Alone55776'),('🇬🇧 کریستال پالاس','ABTINI654'),('🇬🇧 فولام','armanam17'),('🇬🇧 ولورهمپتون','sadra_citi'),('🇬🇧 اورتون','6886134800'),('🇬🇧 لسترسیتی','Cero_Miedo12'),('🇬🇧 ساوتهمپتون','AmirHossein_Zanjaniii'),('🇬🇧 ایپسویچ تاون','a_Manchester_fan'),
('🇪🇸 رئال مادرید','HA76500o'),('🇪🇸 بارسلونا','parsa_pzz'),('🇪🇸 اتلتیکو مادرید','Sohiisa10'),('🇪🇸 اتلتیک بیلبائو','MehradX7'),('🇪🇸 رئال سوسیداد','Amir_1819A_L'),('🇪🇸 رئال بتیس','Pandagh45'),('🇪🇸 ویارئال','Lathbruki'),('🇪🇸 والنسیا','Mandelorian_09'),('🇪🇸 خیرونا','Mountain_Guardian26'),('🇪🇸 سویا','dirty_justice'),('🇪🇸 سلتاویگو','AMIR_HH_91'),('🇪🇸 اوساسونا','nobody_12455'),('🇪🇸 آلاوس','Naweed84'),('🇪🇸 ختافه','At113k'),('🇪🇸 مایورکا','xTaNoL'),('🇪🇸 رایو وایکانو','Amir_Sh1390'),('🇪🇸 لگانس','Devil_02008'),('🇪🇸 اسپانیول','Amjvc'),('🇪🇸 وایادولید','Callme_sepi'),('🇪🇸 لاس پالماس','SoHeiL_BaRcA'),
('🇮🇹 اینتر','AMIRPIK34'),('🇮🇹 میلان','AMIRKBIRR'),('🇮🇹 یوونتوس','IT1black'),('🇮🇹 ناپولی','KIANHOSINY17'),('🇮🇹 رم','BloodyWarForReVenge'),('🇮🇹 لاتزیو','Gr7mjo'),('🇮🇹 آتالانتا','Ygbm1123'),('🇮🇹 بولونیا','Amirhoseein427'),('🇮🇹 فیورنتینا','SEGMABOY8'),('🇮🇹 تورینو','Mehrad_HZ'),('🇮🇹 جنوا','Z_Wander'),('🇮🇹 مونزا','Amirsam12342678'),('🇮🇹 لچه','AMIRYAMAL100000'),('🇮🇹 اودینزه','KNmadrid'),('🇮🇹 کالیاری','Zel_al_sultaneh_87'),('🇮🇹 پارما','Pofiozhastam'),('🇮🇹 کومو','Pouyan27t'),('🇮🇹 ورونا','POUYA_TUG'),('🇮🇹 پیزا','AMIR_AZ_09'),('🇮🇹 ساسولو','PvHaZhiR'),
('🇩🇪 بایرن مونیخ','Mahdiyarw_rznw3'),('🇩🇪 دورتموند','MR_YELLOW1144'),('🇩🇪 بایرلورکوزن','NAVID_HB021'),('🇩🇪 لایپزیگ','Amir_Yeager1248'),('🇩🇪 اشتوتگارت','aalirez102'),('🇩🇪 مونشن‌گلادباخ','MeAcrisius'),('🇩🇪 وولفسبورگ','Amirrezaforoutan00'),('🇩🇪 فرایبورگ','dash_MeHrSaM'),('🇩🇪 ماینتس','RED_DE7IL'),('🇩🇪 وردربرمن','ARMINO18'),('🇩🇪 یونیون برلین','Ho3einkhorshidvand'),('🇩🇪 هوفنهایم','Gholammasnoei'),('🇩🇪 آگسبورگ','Sami12359'),('🇩🇪 کلن','ABASLOTF27'),('🇩🇪 سنت پائولی','Majid_X10'),
('🇫🇷 پاری‌سن‌ژرمن','Farzam_HD'),('🇫🇷 مارسی','MATIN9023N'),('🇫🇷 موناکو','FC_catalan_arvin'),('🇫🇷 لیون','RADIN_WWA'),('🇫🇷 لیل','Shayan9sh'),('🇫🇷 نیس','Im_100RAM'),('🇫🇷 رن','Rr_Ee_Zz'),('🇫🇷 استراسبورگ','Pouya_PSNK'),('🇫🇷 تولوز','RF11_YL19'),('🇫🇷 نانت','Amirrsam77777777'),('🇫🇷 برست','amir_tooni'),('🇫🇷 اوسر','AE_ibo'),
]
for _team_name, _manager in SEED_TEAMS:
    if _manager.isdigit():
        try: d.execute('INSERT OR IGNORE INTO teams(tg,name) VALUES(?,?)',(int(_manager),_team_name))
        except sqlite3.IntegrityError: pass
    else:
        d.execute('INSERT OR IGNORE INTO pending_teams(name,username) VALUES(?,?)',(_team_name,_manager.lower()))
d.execute('INSERT OR IGNORE INTO pending_teams(name,username) VALUES(?,NULL)',('🇩🇪 فرانکفورت',))

# مدیران تیم‌ها؛ هر باشگاه می‌تواند بیش از یک مدیر داشته باشد.
TEAM_MANAGER_SEEDS = [
('🇬🇧 منچسترسیتی',7409831923),('🇬🇧 لیورپول',2068420901),('🇬🇧 آرسنال',6251326915),('🇬🇧 چلسی',7905071517),('🇬🇧 منچستریونایتد',1234914290),('🇬🇧 تاتنهام',6458760178),('🇬🇧 نیوکاسل',5654331892),('🇬🇧 برایتون',6047620181),('🇬🇧 ناتینگهام فارست',8532666659),('🇬🇧 وستهم',1822948754),('🇬🇧 بورنموث',8947905353),('🇬🇧 برنتفورد',8993460367),('🇬🇧 کریستال پالاس',5933112899),('🇬🇧 ولورهمپتون',6593277488),('🇬🇧 لسترسیتی',8917115471),('🇬🇧 ایپسویچ تاون',8820295275),
('🇪🇸 رئال مادرید',7012790967),('🇪🇸 بارسلونا',8456938029),('🇪🇸 اتلتیکو مادرید',6356234225),('🇪🇸 اتلتیک بیلبائو',6239684139),('🇪🇸 رئال سوسیداد',8490279211),('🇪🇸 خیرونا',6417753400),('🇪🇸 سویا',8286727336),('🇪🇸 اوساسونا',7679432229),('🇪🇸 آلاوس',7681655893),('🇪🇸 ختافه',1945354665),('🇪🇸 مایورکا',6984675838),('🇪🇸 رایو وایکانو',7658275487),('🇪🇸 لگانس',6826004248),('🇪🇸 اسپانیول',6013907117),('🇪🇸 وایادولید',5464604844),('🇪🇸 لاس پالماس',8913526186),
('🇮🇹 اینتر',8402726593),('🇮🇹 میلان',6438740759),('🇮🇹 یوونتوس',7871961856),('🇮🇹 ناپولی',8641678396),('🇮🇹 رم',7973967188),('🇮🇹 لاتزیو',8863136909),('🇮🇹 آتالانتا',8828832257),('🇮🇹 بولونیا',7758940956),('🇮🇹 فیورنتینا',607498837),('🇮🇹 تورینو',6691583472),('🇮🇹 جنوا',6158589205),('🇮🇹 لچه',8862999773),('🇮🇹 اودینزه',6455252698),('🇮🇹 کالیاری',1244473240),('🇮🇹 پارما',1023296673),('🇮🇹 کومو',8886537420),('🇮🇹 پیزا',8188745731),('🇮🇹 ساسولو',8996284376),
('🇩🇪 بایرن مونیخ',7393468629),('🇩🇪 دورتموند',7379316377),('🇩🇪 بایرلورکوزن',82955270),('🇩🇪 لایپزیگ',7747654074),('🇩🇪 فرانکفورت',7231713859),('🇩🇪 اشتوتگارت',7743082044),('🇩🇪 مونشن‌گلادباخ',8835209821),('🇩🇪 مونشن‌گلادباخ',8486855343),('🇩🇪 وولفسبورگ',2026335122),('🇩🇪 فرایبورگ',9015552527),('🇩🇪 ماینتس',6332459703),('🇩🇪 وردربرمن',1784657034),('🇩🇪 یونیون برلین',7082046077),('🇩🇪 کلن',7473576698),('🇩🇪 سنت پائولی',7952627806),
('🇫🇷 پاری‌سن‌ژرمن',537354223),('🇫🇷 مارسی',5751367884),('🇫🇷 موناکو',8161471711),('🇫🇷 لیون',6808610790),('🇫🇷 لیل',6534679385),('🇫🇷 رن',1963020570),('🇫🇷 استراسبورگ',8831957232),('🇫🇷 تولوز',7373833440),('🇫🇷 نانت',5922511929),('🇫🇷 برست',7437077774),('🇫🇷 اوسر',7081068770),
]
for _name, _tg in TEAM_MANAGER_SEEDS:
    _row = d.execute('SELECT id,tg FROM teams WHERE name=?', (_name,)).fetchone()
    if _row is None:
        try:
            cur = d.execute('INSERT INTO teams(tg,name) VALUES(?,?)', (_tg,_name))
            _team_id = cur.lastrowid
        except sqlite3.IntegrityError:
            _row = d.execute('SELECT id,tg FROM teams WHERE tg=?', (_tg,)).fetchone()
            if _row is None: continue
            _team_id = _row['id']
    else:
        _team_id = _row['id']
    try: d.execute('INSERT OR IGNORE INTO team_managers(team_id,tg) VALUES(?,?)', (_team_id,_tg))
    except sqlite3.IntegrityError: pass
# مدیر اصلی قدیمی نیز در جدول مدیران ثبت شود.
d.execute('INSERT OR IGNORE INTO team_managers(team_id,tg) SELECT id,tg FROM teams WHERE active=1')
# مقداردهی turn_team برای قراردادهای قدیمی
try:
    d.execute('UPDATE deals SET turn_team=(SELECT id FROM teams WHERE tg=deals.turn LIMIT 1) WHERE turn_team IS NULL')
except sqlite3.OperationalError: pass
d.commit()

def q(s,a=(),one=False):
 c=d.execute(s,a)
 if c.description is None:
  d.commit()
  return c.rowcount
 r=c.fetchall()
 return (r[0] if r else None) if one else r

def norm_username(value):
 value=(value or '').strip()
 for prefix in ('https://t.me/','http://t.me/','t.me/'):
  if value.lower().startswith(prefix):
   value=value[len(prefix):]
   break
 value=value.split('?',1)[0].strip().strip('/')
 if value.startswith('@'):
  value=value[1:]
 return value.lower()

def valid_username(value):
 return 5 <= len(value) <= 32 and value.replace('_','').isalnum() and value.isascii()

def team(uid): return q('SELECT t.* FROM teams t JOIN team_managers tm ON tm.team_id=t.id WHERE tm.tg=? AND t.active=1',(uid,),True)
def manager_ids(team_id): return [r['tg'] for r in q('SELECT tg FROM team_managers WHERE team_id=?',(team_id,))]
def is_turn(uid, x): return bool(x and (x['turn']==uid or (x['turn_team'] is not None and q('SELECT 1 FROM team_managers WHERE team_id=? AND tg=?',(x['turn_team'],uid),True))))
def owner(uid): return bool(q('SELECT 1 FROM owners WHERE tg=?',(uid,),True))
def allowed(uid): return owner(uid) or bool(team(uid))
def kb(rows): return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=pe(a),callback_data=b) for a,b in row] for row in rows])

def main_kb(is_owner=False):
 rows=[[KeyboardButton(text=pe('📊 آمار'))], [KeyboardButton(text=pe('📝 قرارداد جدید'))]]
 return ReplyKeyboardMarkup(keyboard=rows,resize_keyboard=True, input_field_placeholder='از منوی ربات استفاده کنید…')

def admin_kb():
 return ReplyKeyboardMarkup(keyboard=[
  [KeyboardButton(text=pe('➕ افزودن تیم')), KeyboardButton(text=pe('👑 افزودن مالک'))],
  [KeyboardButton(text=pe('🗑️ حذف تیم')), KeyboardButton(text=pe('➖ حذف مالک'))],
  [KeyboardButton(text=pe('📋 تیم‌ها')), KeyboardButton(text=pe('📑 قراردادها'))],
  [KeyboardButton(text=pe('🔙 منوی اصلی'))],
 ], resize_keyboard=True, input_field_placeholder='عملیات مدیریت را انتخاب کنید…')

def form(x, is_channel=False):
    amount_text = f"{pe('💵')} مبلغ: {x['amount']} کا"
    if x['swap_player']:
        if x['swap_cash'] and int(x['swap_cash']) > 0:
            amount_text += f" (طاق با {x['swap_player']} + {x['swap_cash']} کا)"
        else:
            amount_text += f" (طاق با {x['swap_player']})"

    text=f"⚽ <b>جزئیات قرارداد</b>\n\n🗣️ بازیکن اصلی: {x['player']}\n{pe('🤝')} پست بازیکن: {x['pos']}\n✍️ تیم قبلی: {team_display(x['oldname'])}\n{pe('🤝')} تیم جدید: {team_display(x['newname'])}\n{amount_text}\n{pe('🗓')} مدت قرارداد: {x['duration']}"
    
    if not is_channel and x['swap_player']:
        text += f"\n\n🔄 <b>پیشنهاد بازیکن طاق</b>\n⚽️ بازیکن پیشنهادی: {x['swap_player']}\n💰 مبلغ اضافه همراه طاق: {x['swap_cash'] or 0} کا"
    return pe(text)

def deal(i): return q('SELECT d.*,a.name oldname,a.tg oldtg,b.name newname,b.tg newtg FROM deals d JOIN teams a ON a.id=d.old JOIN teams b ON b.id=d.new WHERE d.id=?',(i,),True)

def get_active_deal(uid, valid_statuses):
    status_str = ",".join(f"'{s}'" for s in valid_statuses)
    return q(f'SELECT id FROM deals WHERE status IN ({status_str}) AND (turn=? OR turn_team IN (SELECT team_id FROM team_managers WHERE tg=?)) ORDER BY id DESC LIMIT 1', (uid,uid), True)

class S(StatesGroup): bulkteams=State(); uid=State(); name=State(); ownerid=State(); ownerremove=State(); remteamid=State(); source=State(); player=State(); pos=State(); dest=State(); amount=State(); duration=State(); edit=State(); swapname=State(); swapcash=State()

async def main():
 bot=Bot(TOKEN,default=DefaultBotProperties(parse_mode=ParseMode.HTML)); dp=Dispatcher()
 @dp.errors()
 async def on_error(event):
  logging.exception('Unhandled Telegram update error', exc_info=event.exception)
  return True
 async def send(uid,text,markup=None):
  try: await bot.send_message(uid,pe(text),reply_markup=markup)
  except Exception:
   logging.exception('Failed to send Telegram message to %s', uid)
 async def send_team(team_id,text,markup=None):
  for manager_id in manager_ids(team_id):
   await send(manager_id,text,markup)
 async def channel(text):
  if CHANNEL:
   try: await bot.send_message(CHANNEL,pe(text))
   except Exception:
    logging.exception('Failed to send channel announcement')
 async def toturn(i):
  x=deal(i)
  markup=ReplyKeyboardMarkup(keyboard=[
      [KeyboardButton(text=pe('✅ تأیید قرارداد')),KeyboardButton(text=pe('❌ لغو قرارداد'))],
      [KeyboardButton(text=pe('✏️ ویرایش مبلغ')),KeyboardButton(text=pe('🤝 طاق بازیکن'))]
  ],resize_keyboard=True,input_field_placeholder='یکی از گزینه‌ها را انتخاب کنید…')
  await send_team(x['turn_team'], '📩 پیشنهاد قرارداد برای بررسی شماست!\n\n'+form(x),markup) if x['turn_team'] else await send(x['turn'], '📩 پیشنهاد قرارداد برای بررسی شماست!\n\n'+form(x),markup)

 @dp.message(CommandStart())
 async def start(m: Message, state: FSMContext):
  s=state
  await s.clear()
  uid=m.from_user.id
  if not allowed(uid) and m.from_user.username:
   pending=q('SELECT name FROM pending_teams WHERE lower(username)=lower(?)',(m.from_user.username,),True)
   if pending:
    try:
     existing=q('SELECT id FROM teams WHERE name=? AND active=1',(pending['name'],),True)
     if existing:
      q('INSERT OR IGNORE INTO team_managers(team_id,tg) VALUES(?,?)',(existing['id'],uid))
     else:
      cur=d.execute('INSERT INTO teams(tg,name) VALUES(?,?)',(uid,pending['name']))
      q('INSERT OR IGNORE INTO team_managers(team_id,tg) VALUES(?,?)',(cur.lastrowid,uid))
     q('DELETE FROM pending_teams WHERE lower(username)=lower(?)',(m.from_user.username,))
     await m.answer(pe(f'✅ ثبت‌نام شما به‌عنوان مدیر تیم «{team_display(pending["name"])}» تکمیل شد.\n⚽ اکنون می‌توانید قراردادهای تیم خود را ثبت و پیگیری کنید.'),reply_markup=main_kb(False))
    except sqlite3.IntegrityError:
     await m.answer(pe('⚠️ ثبت خودکار انجام نشد؛ این شناسه قبلاً برای تیم دیگری ثبت شده است. لطفاً با مالک ربات تماس بگیرید.'),reply_markup=main_kb(False))
    return
  if not allowed(uid): return await m.answer(pe('⛔️ ⛔️ دسترسی شما در سامانه ثبت نشده است. لطفاً برای بررسی و دریافت دسترسی با مالک ربات تماس بگیرید.'),reply_markup=main_kb(False))
  await m.answer(pe('⚽ به بازار نقل‌وانتقالات خوش آمدید.\n⚽️ لطفاً یکی از گزینه‌های موجود در منوی ربات را انتخاب فرمایید.'),reply_markup=main_kb(owner(uid)))
 
 @dp.message(Command('admin'))
 async def admin_command(m: Message, state: FSMContext):
  s=state
  await s.clear()
  if not owner(m.from_user.id):
   return await m.answer(pe('⛔️ شما مجاز به دسترسی به پنل مدیریت نیستید. این بخش صرفاً برای مالکین ربات در دسترس است.'),reply_markup=main_kb(False))
  await m.answer(pe('👑 پنل مدیریت\n📌 لطفاً یکی از گزینه‌های صفحه‌کلید را انتخاب فرمایید.'),reply_markup=admin_kb())

 @dp.message(F.text==pe('🚀 شروع'))
 async def menu_start(m: Message):
  if not allowed(m.from_user.id): return await m.answer(pe('⛔️ دسترسی شما ثبت نشده است.'))
  await m.answer(pe('⚽ 📌 لطفاً عملیات موردنظر را از فهرست زیر انتخاب فرمایید.'),reply_markup=main_kb(owner(m.from_user.id)))

 @dp.message(F.text==pe('📊 آمار'))
 async def menu_stats(m: Message):
  if not allowed(m.from_user.id): return await m.answer(pe('⛔️ دسترسی شما ثبت نشده است.'))
  await m.answer(pe(f"📊 تیم‌ها: {q('SELECT COUNT(*) n FROM teams WHERE active=1',one=True)['n']}\n🤝 قراردادهای نهایی: {q('SELECT COUNT(*) n FROM deals WHERE status=\"completed\"',one=True)['n']}"))

 @dp.message(Command('id'))
 async def getid(m: Message):
  if owner(m.from_user.id): await m.answer(f'👑 آیدی عددی مالک: <code>{m.from_user.id}</code>')
  else: await m.answer(pe('این دستور مخصوص مالک ربات است.'))

 @dp.callback_query(F.data=='adm:addteam')
 async def adm_addteam(c: CallbackQuery, state: FSMContext):
  s=state
  if not owner(c.from_user.id): return await c.answer('⛔️ دسترسی به این بخش صرفاً برای مالکین ربات امکان‌پذیر است.',show_alert=True)
  await s.clear()
  await s.set_state(S.bulkteams)
  await c.message.answer(pe('🏟️ لطفاً هر تیم را در یک خط وارد کنید:\nنام تیم: آیدی عددی مدیر\nیا نام تیم: @username\n\nنمونه:\nرئال مادرید: 123456789\nبارسلونا: @ExampleUser\n\nاگر یوزرنیم وارد کنید، مدیر باید یک‌بار ربات را /start کند تا شناسه عددی او ثبت شود. آیدی عددی مستقیماً ثبت می‌شود.'))
  await c.answer()

 @dp.message(F.text==pe('📝 قرارداد جدید'))
 @dp.message(Command('newcontract'))
 async def new(m: Message, state: FSMContext):
  s=state
  await s.clear()
  t=team(m.from_user.id)
  if t:
   old_id=t['id']
  elif owner(m.from_user.id):
   teams=q('SELECT id,name FROM teams WHERE active=1 ORDER BY name')
   if not teams:
    return await m.answer(pe('⚠️ هنوز تیم فعالی ثبت نشده است. ابتدا از پنل مدیریت، تیم‌ها را ثبت کنید.'),reply_markup=admin_kb())
   await s.set_state(S.source)
   return await m.answer(pe('👑 برای ثبت قرارداد توسط مالک، ابتدا تیم مبدأ را انتخاب کنید:'),reply_markup=ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=team_display(x['name']))] for x in teams],resize_keyboard=True))
  else:
   return await m.answer(pe('⛔️ برای ثبت قرارداد، حساب شما باید به‌عنوان مدیر یک تیم فعال ثبت شده باشد.'))
  destinations=q('SELECT id FROM teams WHERE active=1 AND id<>?',(old_id,))
  if not destinations:return await m.answer(pe('⚠️ برای ثبت قرارداد، دست‌کم یک تیم مقصد فعال باید در سامانه وجود داشته باشد.'))
  await s.update_data(old=old_id); await s.set_state(S.player); await m.answer(pe('🗣️ لطفاً نام بازیکن موردنظر را وارد فرمایید:'))

 @dp.message(S.source)
 async def choose_source(m: Message, state: FSMContext):
  s=state
  name=clean_input(m.text or '')
  selected=q('SELECT id FROM teams WHERE name LIKE ? AND active=1',(f'%{name}%',),True)
  if not selected:
   return await m.answer(pe('⚠️ لطفاً تیم مبدأ را از فهرست نمایش‌داده‌شده انتخاب کنید.'))
  destinations=q('SELECT id FROM teams WHERE active=1 AND id<>?',(selected['id'],))
  if not destinations:
   await s.clear()
   return await m.answer(pe('⚠️ تیم مقصد فعالی وجود ندارد؛ ابتدا تیم دیگری ثبت کنید.'),reply_markup=admin_kb())
  await s.update_data(old=selected['id']); await s.set_state(S.player)
  await m.answer(pe('🗣️ لطفاً نام بازیکن موردنظر را وارد فرمایید:'),reply_markup=admin_kb())

 @dp.message(F.text==pe('➕ افزودن تیم'))
 @dp.message(Command('addteam'))
 async def admin_addteam_button(m: Message, state: FSMContext):
  s=state
  if not owner(m.from_user.id):
   return await m.answer(pe('⛔️ دسترسی به این عملیات صرفاً برای مالکین ربات امکان‌پذیر است.'))
  await s.clear()
  await s.set_state(S.bulkteams)
  await m.answer(pe('🏟️ لطفاً هر تیم را در یک خط وارد کنید:\nنام تیم: آیدی عددی مدیر\nیا نام تیم: @username\n\nنمونه:\nرئال مادرید: 123456789\nبارسلونا: @ExampleUser\n\nبرای ثبت با یوزرنیم، مدیر باید یک‌بار /start را بزند.'))

 @dp.message(F.text==pe('👑 افزودن مالک'))
 @dp.message(Command('addowner'))
 async def admin_addowner_button(m: Message, state: FSMContext):
  s=state
  if not owner(m.from_user.id):
   return await m.answer(pe('⛔️ دسترسی به این عملیات صرفاً برای مالکین ربات امکان‌پذیر است.'))
  await s.clear()
  await s.set_state(S.ownerid)
  await m.answer(pe('👑 لطفاً آیدی عددی مالک جدید را ارسال فرمایید:'))

 @dp.message(F.text==pe('🔙 منوی اصلی'))
 async def admin_back_button(m: Message, state: FSMContext):
  s=state
  await s.clear()
  if not allowed(m.from_user.id):
   return await m.answer(pe('⛔️ دسترسی شما ثبت نشده است.'))
  await m.answer(pe('⚽ به منوی اصلی بازگشتید.'), reply_markup=main_kb(owner(m.from_user.id)))

 @dp.message(F.text==pe('📋 تیم‌ها'))
 async def admin_teams_button(m: Message):
  if not owner(m.from_user.id):
   return await m.answer(pe('⛔️ دسترسی به این بخش صرفاً برای مالکین ربات امکان‌پذیر است.'))
  rows=q('SELECT * FROM teams WHERE active=1')
  await m.answer(pe('🏟️ تیم‌های ثبت‌شده\n'+('\n'.join(f"{team_display(x['name'])} — <code>{', '.join(map(str, manager_ids(x['id'])))}</code>" for x in rows) or '📋 هیچ تیم فعالی ثبت نشده است.')))

 @dp.message(F.text==pe('📑 قراردادها'))
 async def admin_deals_button(m: Message):
  if not owner(m.from_user.id):
   return await m.answer(pe('⛔️ دسترسی به این بخش صرفاً برای مالکین ربات امکان‌پذیر است.'))
  rows=q('SELECT * FROM deals ORDER BY id DESC LIMIT 20')
  await m.answer(pe('📑 قراردادهای اخیر\n'+('\n'.join(f"#{x['id']} {x['player']} — {x['status']}" for x in rows) or '📑 قراردادی ثبت نشده است.')))

 @dp.message(F.text==pe('🗑️ حذف تیم'))
 async def admin_remove_team_button(m: Message, state: FSMContext):
  s=state
  if not owner(m.from_user.id):
   return await m.answer(pe('⛔️ دسترسی به این بخش صرفاً برای مالکین ربات امکان‌پذیر است.'))
  rows=q('SELECT * FROM teams WHERE active=1')
  if not rows:
   return await m.answer(pe('📋 هیچ تیم فعالی برای حذف وجود ندارد.'))
  await s.clear()
  await s.set_state(S.remteamid)
  await m.answer(pe('🗑️ لطفاً آیدی عددی مدیر تیمی را که می‌خواهید غیرفعال شود ارسال کنید:'))

 @dp.message(F.text==pe('➖ حذف مالک'))
 async def admin_remove_owner_button(m: Message, state: FSMContext):
  s=state
  if not owner(m.from_user.id):
   return await m.answer(pe('⛔️ دسترسی به این بخش صرفاً برای مالکین ربات امکان‌پذیر است.'))
  rows=q('SELECT tg FROM owners WHERE tg<>?',(OWNER,))
  if not rows:
   return await m.answer(pe('📋 مالک دیگری برای حذف ثبت نشده است.'))
  await s.clear()
  await s.set_state(S.ownerremove)
  await m.answer(pe('👑 آیدی عددی مالک موردنظر برای حذف را ارسال کنید:\n'+'\n'.join(str(r['tg']) for r in rows)))

 @dp.message(S.bulkteams)
 async def bulkteams(m: Message, state: FSMContext):
  s=state
  if not owner(m.from_user.id):
   await s.clear()
   return await m.answer(pe('⛔️ دسترسی این عملیات فقط برای مالک ربات است.'))
  lines=(m.text or '').splitlines(); added=[]; pending=[]; rejected=[]; bad=[]
  for line in lines:
   line=line.strip()
   if not line: continue
   if ':' not in line:
    bad.append(line); continue
   name, external_id=line.split(':',1)
   name=name.strip(); external_id=external_id.strip()
   if not name or len(name)>80 or not external_id:
    bad.append(line); continue
   try:
    if external_id.isdigit() and int(external_id)>0:
     existing=q('SELECT id FROM teams WHERE name=? AND active=1',(name,),True)
     if existing:
      q('INSERT INTO team_managers(team_id,tg) VALUES(?,?)',(existing['id'],int(external_id)))
     else:
      cur=d.execute('INSERT INTO teams(tg,name) VALUES(?,?)',(int(external_id),name)); d.execute('INSERT OR IGNORE INTO team_managers(team_id,tg) VALUES(?,?)',(cur.lastrowid,int(external_id))); d.commit()
     added.append(f'{name} — آیدی {external_id}')
    else:
     username=norm_username(external_id)
     if not valid_username(username):
      bad.append(line); continue
     q('INSERT INTO pending_teams(name,username) VALUES(?,?)',(name,username))
     pending.append(f'{name} — @{username}')
   except sqlite3.IntegrityError:
    rejected.append(f'{name} — {external_id}')
  await s.clear()
  parts=[]
  if added: parts.append('✅ تیم‌های ثبت‌شده با آیدی عددی:\n'+'\n'.join(added))
  if pending: parts.append('⏳ تیم‌های در انتظار شروع مدیر:\n'+'\n'.join(pending)+'\nمدیر باید با همان حساب کاربری یک‌بار /start را بزند.')
  if rejected: parts.append('⚠️ موارد تکراری یا از قبل ثبت‌شده:\n'+'\n'.join(rejected))
  if bad: parts.append('❗ خطوط نامعتبر:\n'+'\n'.join(bad))
  if not parts: parts=['⚠️ هیچ تیمی ثبت نشد. قالب را به‌شکل «نام تیم: آیدی عددی یا @username» ارسال کنید.']
  await m.answer(pe('\n\n'.join(parts)))

 @dp.message(S.remteamid)
 async def remove_team_by_id(m: Message, state: FSMContext):
  s=state
  if not owner(m.from_user.id):
   await s.clear()
   return await m.answer(pe('⛔️ این عملیات فقط برای مالک ربات مجاز است.'))
  value=(m.text or '').strip()
  if not value.isdigit() or int(value)<=0:
   return await m.answer(pe('⚠️ لطفاً آیدی عددی معتبر ارسال کنید.'))
  linked=q('SELECT team_id FROM team_managers WHERE tg=?',(int(value),),True)
  if linked:
   q('DELETE FROM team_managers WHERE tg=?',(int(value),))
   remaining=q('SELECT COUNT(*) n FROM team_managers WHERE team_id=?',(linked['team_id'],),True)['n']
   if not remaining: q('UPDATE teams SET active=0 WHERE id=?',(linked['team_id'],))
  await s.clear()
  await m.answer(pe('✅ دسترسی مدیر از تیم با موفقیت حذف شد.' if linked else '⚠️ مدیری با این آیدی در تیم‌های فعال پیدا نشد.'),reply_markup=admin_kb())

 @dp.message(S.ownerremove)
 async def remove_owner_by_id(m: Message, state: FSMContext):
  s=state
  if not owner(m.from_user.id):
   await s.clear()
   return await m.answer(pe('⛔️ این عملیات فقط برای مالکین ربات مجاز است.'))
  value=(m.text or '').strip()
  if not value.isdigit() or int(value)<=0:
   return await m.answer(pe('⚠️ لطفاً آیدی عددی معتبر ارسال کنید.'))
  target=int(value)
  if target==OWNER:
   return await m.answer(pe('🔒 امکان حذف مالک اصلی ربات وجود ندارد.'))
  changed=q('DELETE FROM owners WHERE tg=?',(target,))
  await s.clear()
  await m.answer(pe('✅ دسترسی مالک با موفقیت لغو شد.' if changed else '⚠️ این آیدی در فهرست مالکان وجود ندارد.'),reply_markup=admin_kb())

 @dp.message(S.uid)
 async def uid(m: Message, state: FSMContext):
  s=state
  if not owner(m.from_user.id): return
  if not (m.text or '').isdigit() or int(m.text)<=0: return await m.answer(pe('⚠️ لطفاً یک شناسهٔ عددی معتبر و بزرگ‌تر از صفر ارسال فرمایید.'))
  await s.update_data(uid=int(m.text)); await s.set_state(S.name); await m.answer(pe('🏟️ 🏟️ لطفاً نام تیم را ارسال فرمایید:'))

 @dp.message(S.name)
 async def name(m: Message, state: FSMContext):
  s=state
  if not owner(m.from_user.id): return
  z=await s.get_data(); n=(m.text or '').strip()
  if not n or len(n)>80: return await m.answer(pe('⚠️ نام تیم معتبر نیست؛ لطفاً نامی با حداکثر ۸۰ نویسه وارد فرمایید.'))
  try:
   cur=d.execute('INSERT INTO teams(tg,name) VALUES(?,?)',(z['uid'],n)); d.execute('INSERT OR IGNORE INTO team_managers(team_id,tg) VALUES(?,?)',(cur.lastrowid,z['uid'])); d.commit(); await m.answer(pe('✅ ✅ تیم با موفقیت در سامانه ثبت شد.')); await send(z['uid'],pe(f'🎉 شما مدیر تیم «{team_display(n)}» شدید. بازار نقل‌وانتقالات منتظر شماست ⚽'))
  except: await m.answer(pe('⚠️ ⚠️ این شناسه یا نام تیم پیش‌تر در سامانه ثبت شده است.'))
  await s.clear()

 @dp.callback_query(F.data=='adm:addowner')
 async def adm_addowner(c: CallbackQuery, state: FSMContext):
  s=state
  if not owner(c.from_user.id): return await c.answer('⛔️ شما مجاز به استفاده از این بخش نیستید.',show_alert=True)
  await s.clear()
  await s.set_state(S.ownerid); await c.message.answer(pe('👑 آیدی عددی 👑 لطفاً شناسهٔ عددی مالک جدید را ارسال فرمایید:')); await c.answer()

 @dp.message(S.ownerid)
 async def ownerid(m: Message, state: FSMContext):
  s=state
  if not owner(m.from_user.id): return
  v=(m.text or '').strip()
  if not v.isdigit() or int(v)<=0:return await m.answer(pe('⚠️ شناسهٔ واردشده معتبر نیست؛ لطفاً یک عدد مثبت ارسال فرمایید.'))
  target=int(v)
  if owner(target):
   await s.clear()
   return await m.answer(pe('ℹ️ این حساب از قبل مالک ربات است.'))
  q('INSERT INTO owners(tg) VALUES(?)',(target,)); await s.clear(); await m.answer(pe('✅ مالک جدید با موفقیت ثبت شد.'))
  await send(target,pe('👑 دسترسی مالکیت ربات برای شما فعال شد.'))

 @dp.callback_query(F.data=='adm:removeowner')
 async def adm_removeowner(c: CallbackQuery):
  if not owner(c.from_user.id): return await c.answer('⛔️ دسترسی به این بخش صرفاً برای مالکین ربات امکان‌پذیر است.',show_alert=True)
  rows=q('SELECT tg FROM owners WHERE tg<>?',(OWNER,))
  if not rows: return await c.answer('📋 مالک دیگری برای حذف در سامانه ثبت نشده است.',show_alert=True)
  await c.message.answer(pe('👑 مالک موردنظر را برای حذف انتخاب فرمایید:'),reply_markup=kb([[(str(r['tg']),'adm:owner-del:'+str(r['tg']))] for r in rows]))
  await c.answer()

 @dp.callback_query(F.data.startswith('adm:owner-del:'))
 async def adm_owner_del(c: CallbackQuery):
  if not owner(c.from_user.id): return await c.answer('⛔️ دسترسی به این بخش صرفاً برای مالکین ربات امکان‌پذیر است.',show_alert=True)
  target=int(c.data.rsplit(':',1)[1])
  if target==OWNER: return await c.answer('🔒 امکان حذف مالک اصلی ربات وجود ندارد.',show_alert=True)
  q('DELETE FROM owners WHERE tg=?',(target,))
  await c.message.answer(pe('✅ ✅ دسترسی مالک انتخاب‌شده با موفقیت لغو شد.'))
  await c.answer()

 @dp.callback_query(F.data=='adm:teams')
 async def adm_teams(c: CallbackQuery):
  if not owner(c.from_user.id):return await c.answer('⛔️ شما مجاز به استفاده از این بخش نیستید.',show_alert=True)
  rows=q('SELECT * FROM teams WHERE active=1')
  await c.message.answer(pe('🏟️ تیم‌های ثبت‌شده\n'+('\n'.join(f"{team_display(x['name'])} — <code>{', '.join(map(str, manager_ids(x['id'])))}</code>" for x in rows) or '📋 در حال حاضر هیچ تیمی در سامانه ثبت نشده است.')))
  await c.answer()

 @dp.callback_query(F.data=='adm:remteam')
 async def adm_remteam(c: CallbackQuery):
  if not owner(c.from_user.id):return await c.answer('⛔️ شما مجاز به استفاده از این بخش نیستید.',show_alert=True)
  rows=q('SELECT * FROM teams WHERE active=1')
  if not rows:return await c.answer('📋 در حال حاضر هیچ تیمی در سامانه ثبت نشده است.',show_alert=True)
  await c.message.answer(pe('🗑️ 🗑️ لطفاً تیم موردنظر برای غیرفعال‌سازی را انتخاب فرمایید:'),reply_markup=kb([[(team_display(x['name']),'adm:del:'+str(x['tg']))] for x in rows])); await c.answer()

 @dp.callback_query(F.data.startswith('adm:del:'))
 async def adm_delteam(c: CallbackQuery):
  if not owner(c.from_user.id):return await c.answer('⛔️ شما مجاز به استفاده از این بخش نیستید.',show_alert=True)
  tid=int(c.data.rsplit(':',1)[1]); q('UPDATE teams SET active=0 WHERE id IN (SELECT team_id FROM team_managers WHERE tg=?)',(tid,)); q('DELETE FROM team_managers WHERE tg=?',(tid,)); await c.message.answer(pe('🗑️ ✅ وضعیت تیم با موفقیت به غیرفعال تغییر یافت.')); await c.answer()

 @dp.callback_query(F.data=='adm:deals')
 async def adm_deals(c: CallbackQuery):
  if not owner(c.from_user.id):return await c.answer('⛔️ شما مجاز به استفاده از این بخش نیستید.',show_alert=True)
  rows=q('SELECT * FROM deals ORDER BY id DESC LIMIT 20')
  await c.message.answer(pe('📑 قراردادهای اخیر\n'+('\n'.join(f"#{x['id']} {x['player']} — {x['status']}" for x in rows) or '📑 در حال حاضر قراردادی ثبت نشده است.'))); await c.answer()

 @dp.message(S.player)
 async def player(m: Message, state: FSMContext):
  s=state
  value=(m.text or '').strip()
  if not value or len(value)>100:return await m.answer(pe('⚠️ نام بازیکن باید بین ۱ تا ۱۰۰ نویسه باشد.'))
  await s.update_data(player=value); await s.set_state(S.pos)
  
  positions = ['گلر', 'دفاع راست', 'دفاع چپ', 'دفاع وسط', 'هافبک دفاعی', 'هافبک هجومی', 'هافبک راست', 'هافبک چپ', 'وینگر راست', 'وینگر چپ', 'مهاجم نوک', 'چندپسته']
  kb_rows = []
  for i in range(0, len(positions), 2):
      kb_rows.append([KeyboardButton(text=p) for p in positions[i:i+2]])
  markup = ReplyKeyboardMarkup(keyboard=kb_rows, resize_keyboard=True)
  await m.answer(pe('🤝 ⚽️ لطفاً پست تخصصی بازیکن را انتخاب فرمایید:'), reply_markup=markup)

 @dp.message(S.pos)
 async def pos(m: Message, state: FSMContext):
  s=state
  pos=(m.text or '').strip()
  valid_positions = ['گلر', 'دفاع راست', 'دفاع چپ', 'دفاع وسط', 'هافبک دفاعی', 'هافبک هجومی', 'هافبک راست', 'هافبک چپ', 'وینگر راست', 'وینگر چپ', 'مهاجم نوک', 'چندپسته']
  if pos not in valid_positions:
      return await m.answer(pe('⚠️ لطفاً یکی از پست‌های نمایش‌داده‌شده در کیبورد را انتخاب فرمایید.'))
  await s.update_data(pos=pos); z=await s.get_data(); ts=q('SELECT * FROM teams WHERE active=1 AND id<>?',(z['old'],))
  if not ts:
   await s.clear(); return await m.answer(pe('⚠️ تیم مقصد فعالی وجود ندارد؛ عملیات لغو شد.'),reply_markup=main_kb())
  await s.set_state(S.dest); await m.answer(pe('🏟️ لطفاً تیم مقصد را از کیبورد انتخاب فرمایید:'),reply_markup=ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=team_display(t['name']))] for t in ts],resize_keyboard=True))

 @dp.message(S.dest)
 async def dest(m: Message, state: FSMContext):
  s=state
  if not team(m.from_user.id):return await m.answer(pe('⛔️ دسترسی مجاز نیست.'))
  name=clean_input(m.text or ''); t=q('SELECT * FROM teams WHERE name LIKE ? AND active=1',(f'%{name}%',),True)
  if not t:return await m.answer(pe('⚠️ لطفاً یکی از تیم‌های نمایش‌داده‌شده در صفحه‌کلید را انتخاب فرمایید.'))
  await s.update_data(new=int(t['id'])); await s.set_state(S.amount); await m.answer(pe('💵 لطفاً مبلغ را به عدد وارد فرمایید (مثلاً 10000):'))

 @dp.message(S.amount)
 async def amount(m: Message, state: FSMContext):
  s=state
  v=(m.text or '').replace(',','').strip()
  if not v.isdigit():return await m.answer(pe('⚠️ لطفاً مبلغ قرارداد را فقط به‌صورت عدد وارد فرمایید؛ برای مثال: 10000'))
  await s.update_data(amount=int(v)); await s.set_state(S.duration); await m.answer(pe('🗓️ 🗓️ لطفاً مدت‌زمان قرارداد را وارد فرمایید:'))

 @dp.message(S.duration)
 async def duration(m: Message, state: FSMContext):
  s=state
  z=await s.get_data(); old=q('SELECT * FROM teams WHERE id=? AND active=1',(z.get('old'),),True); new=q('SELECT * FROM teams WHERE id=? AND active=1',(z.get('new'),),True)
  duration=(m.text or '').strip()
  if not old or not new or not duration or len(duration)>80:
   await s.clear(); return await m.answer(pe('⚠️ اطلاعات تیم یا مدت قرارداد معتبر نیست؛ لطفاً فرایند ثبت قرارداد را دوباره آغاز کنید.'),reply_markup=main_kb())
  if 'فصل' not in duration:
   duration += ' فصل'
  cur=d.execute('INSERT INTO deals(player,pos,old,new,amount,duration,status,turn,proposer,turn_team) VALUES(?,?,?,?,?,?,?,?,?,?)',(z['player'],z['pos'],z['old'],z['new'],z['amount'],duration,'pending',new['tg'],m.from_user.id,new['id'])); d.commit(); i=cur.lastrowid; await s.clear(); await m.answer(pe('✅ پیشنهاد قرارداد ثبت شد و برای تیم مقصد ارسال می‌شود.'),reply_markup=main_kb()); await toturn(i)

 @dp.message(F.text == pe('✅ تأیید قرارداد'))
 async def ok(m: Message):
  active = get_active_deal(m.from_user.id, ['pending', 'counter'])
  if not active:
      return await m.answer(pe('⛔️ قرارداد فعالی برای تأیید شما وجود ندارد.'))
  i = active['id']
  x = deal(i)
  if not x or not is_turn(m.from_user.id, x):return await m.answer(pe('⛔️ ⛔️ این قرارداد برای بررسی به حساب کاربری شما ارجاع نشده است.'))
  if x['status'] in ('pending','counter'):
   q('UPDATE deals SET status="confirming",turn=?,turn_team=? WHERE id=?',(x['proposer'],x['old'],i)); await send(x['proposer'],pe('🤝 طرف مقابل پیشنهاد را پذیرفت؛ لطفاً تأیید نهایی فرمایید:\n\n'+form(x)),ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=pe('✅ نهایی‌سازی قرارداد')),KeyboardButton(text=pe('❌ لغو قرارداد'))]],resize_keyboard=True))
  else: return await m.answer(pe('⚠️ وضعیت این قرارداد امکان تأیید ندارد.'))
  await m.answer(pe('✅ تأیید شما ثبت شد.'))

 @dp.message(F.text == pe('✅ نهایی‌سازی قرارداد'))
 async def final(m: Message):
  active = get_active_deal(m.from_user.id, ['confirming'])
  if not active:
      return await m.answer(pe('⛔️ ⚠️ این قرارداد در حال حاضر در انتظار تأیید نهایی شما قرار ندارد.'))
  i = active['id']
  x = deal(i)
  if not x or x['turn'] != m.from_user.id or x['status']!='confirming':return await m.answer(pe('⛔️ ⚠️ این قرارداد در حال حاضر در انتظار تأیید نهایی شما قرار ندارد.'))
  q('UPDATE deals SET status="completed" WHERE id=?',(i,)); await channel('🎉 <b>قرارداد نهایی شد!</b>\n\n'+form(x, is_channel=True)); await send_team(x['old'],pe('🎉 قرارداد نهایی شد!\n'+form(x))); await send_team(x['new'],pe('🎉 قرارداد نهایی شد!\n'+form(x)));  await m.answer(pe('✅ قرارداد نهایی شد.'))

 @dp.message(F.text == pe('❌ لغو قرارداد'))
 async def cancel(m: Message):
  active = get_active_deal(m.from_user.id, ['pending', 'counter', 'confirming'])
  if not active:
      return await m.answer(pe('⛔️ ⛔️ امکان لغو این قرارداد برای حساب کاربری شما وجود ندارد.'))
  i = active['id']
  x = deal(i)
  if not x or ((not q('SELECT 1 FROM team_managers WHERE tg=? AND team_id IN (?,?)',(m.from_user.id,x['old'],x['new']),True)) and not owner(m.from_user.id)) or x['status'] in ('completed','cancelled'):return await m.answer(pe('⛔️ ⛔️ امکان لغو این قرارداد برای حساب کاربری شما وجود ندارد.'))
  q('UPDATE deals SET status="cancelled" WHERE id=?',(i,)); await channel(pe(f'❌ قرارداد شماره {i} لغو شد.\n🗣️ بازیکن: {x["player"]}\n✍️ تیم قبلی: {team_display(x["oldname"])}\n🤝 تیم جدید: {team_display(x["newname"])}\n💵 مبلغ: {x["amount"]} کا')); await send_team(x['old'],pe(f'❌ قرارداد #{i} لغو شد')); await send_team(x['new'],pe(f'❌ قرارداد #{i} لغو شد'));  await m.answer(pe('✅ لغو قرارداد ثبت شد.'))

 @dp.message(F.text == pe('✏️ ویرایش مبلغ'))
 async def edit(m: Message, state: FSMContext):
  s=state
  active = get_active_deal(m.from_user.id, ['pending', 'counter'])
  if not active:
      return await m.answer(pe('⛔️ ⛔️ این پیشنهاد برای حساب کاربری شما ثبت نشده است.'))
  i = active['id']
  x = deal(i)
  if not x or not is_turn(m.from_user.id, x):return await m.answer(pe('⛔️ ⛔️ این پیشنهاد برای حساب کاربری شما ثبت نشده است.'))
  await s.update_data(i=i); await s.set_state(S.edit); await m.answer(pe('✏️ لطفاً مبلغ جدید را فقط به عدد وارد فرمایید:'))

 @dp.message(S.edit)
 async def editval(m: Message, state: FSMContext):
  s=state
  v=(m.text or '').replace(',','').strip(); z=await s.get_data(); x=deal(z['i'])
  if not v.isdigit() or not x or not is_turn(m.from_user.id, x):return await m.answer(pe('⚠️ مبلغ نامعتبر است یا دسترسی لازم را ندارید.'))
  other_team=x['old'] if x['turn_team']==x['new'] else x['new']; other=q('SELECT tg FROM teams WHERE id=?',(other_team,),True)['tg']; q('UPDATE deals SET amount=?,status="counter",turn=?,turn_team=? WHERE id=?',(int(v),other,other_team,z['i'])); await s.clear(); await m.answer(pe('✏️ مبلغ اصلاح شد و برای طرف مقابل ارسال گردید.')); await toturn(z['i'])

 @dp.message(F.text == pe('🤝 طاق بازیکن'))
 async def swap(m: Message, state: FSMContext):
  s=state
  active = get_active_deal(m.from_user.id, ['pending', 'counter'])
  if not active:
      return await m.answer(pe('⛔️ ⛔️ این پیشنهاد برای حساب کاربری شما ثبت نشده است.'))
  i = active['id']
  x = deal(i)
  if not x or not is_turn(m.from_user.id, x):return await m.answer(pe('⛔️ ⛔️ این پیشنهاد برای حساب کاربری شما ثبت نشده است.'))
  await s.update_data(i=i); await s.set_state(S.swapname); await m.answer(pe('🔄 لطفاً فقط نام بازیکنی را وارد کنید که به‌عنوان طاق پیشنهاد می‌دهید.'))

 @dp.message(S.swapname)
 async def swapname(m: Message, state: FSMContext):
  s=state; await s.update_data(swap=(m.text or '').strip()); await s.set_state(S.swapcash); await m.answer(pe('💵 مبلغ اضافه را به عدد وارد فرمایید؛ بدون مبلغ، عدد 0 را ارسال کنید:'))

 @dp.message(S.swapcash)
 async def swapcash(m: Message, state: FSMContext):
  s=state
  v=(m.text or '').replace(',','').strip(); z=await s.get_data(); x=deal(z['i'])
  if not v.isdigit() or not x or not is_turn(m.from_user.id, x):
   return await m.answer(pe('⚠️ لطفاً مبلغ اضافه را فقط به‌صورت عدد وارد فرمایید؛ برای مبلغ بدون پرداخت، عدد 0 را ارسال کنید.'))
  offered=(z.get('swap') or '').strip()
  if not offered or len(offered)>100:
   await s.clear()
   return await m.answer(pe('⚠️ نام بازیکن پیشنهادی معتبر نیست؛ لطفاً پیشنهاد طاق را دوباره ثبت کنید.'))
  other_team=x['old'] if x['turn_team']==x['new'] else x['new']; other=q('SELECT tg FROM teams WHERE id=?',(other_team,),True)['tg']
  q('UPDATE deals SET swap_player=?,swap_cash=?,status="counter",turn=?,turn_team=? WHERE id=?',(offered,int(v),other,other_team,z['i']))
  await s.clear()
  await m.answer(pe('🤝 پیشنهاد بازیکن طاق ثبت شد و برای طرف مقابل ارسال گردید.'))
  await toturn(z['i'])

 @dp.callback_query(F.data=='stats')
 async def stats(c: CallbackQuery):
  if not allowed(c.from_user.id):return await c.answer('⛔️ شما مجاز به استفاده از این بخش نیستید.',show_alert=True)
  await c.message.answer(pe(f"📊 تیم‌ها: {q('SELECT COUNT(*) n FROM teams WHERE active=1',one=True)['n']}\n🤝 قراردادهای نهایی: {q('SELECT COUNT(*) n FROM deals WHERE status=\"completed\"',one=True)['n']}")); await c.answer()

 @dp.message(Command('cancel'))
 async def cancel_flow(m: Message, state: FSMContext):
  s=state
  await s.clear()
  await m.answer(pe('✅ عملیات جاری لغو شد.'), reply_markup=main_kb())

 @dp.message()
 async def fallback(m: Message):
  if not allowed(m.from_user.id):return await m.answer(pe('⛔ دسترسی شما ثبت نشده است.'))
  await m.answer(pe('⚽️ لطفاً از منوی ربات استفاده فرمایید.'))

 app=web.Application(); app.router.add_get('/',lambda r:web.Response(text='OK')); app.router.add_get('/health',lambda r:web.Response(text='OK')); runner=web.AppRunner(app); await runner.setup(); await web.TCPSite(runner,'0.0.0.0',int(os.getenv('PORT','10000'))).start(); await bot.delete_webhook(drop_pending_updates=False)
 logging.info('Starting Telegram polling; registered update types: %s', dp.resolve_used_update_types())
 await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())

if __name__=='__main__': asyncio.run(main())