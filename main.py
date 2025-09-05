import discord
from discord.ext import commands, tasks
import json
import aiohttp
import asyncio
from datetime import datetime
import re
from discord import Embed, Color

# تنظیمات اولیه
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

# توکن بات دیسکورد و آیدی ادمین‌ها
BOT_TOKEN = "MTA5NjE4NTQ1NzU5Njk2MDg1MA.G1WyZp.yEnruoeGmMdr1Pd5nqcYW6MFMbY_tWYAVsWALc"
ADMIN_IDS = ["255040313108725761", "1412877999640150169", "1409171978597957712"]  # اضافه کردن ادمین‌های بیشتر

# فایل ذخیره اطلاعات صفحات
PAGES_FILE = "instagram_pages.json"
SESSION_FILE = "session.json"

# بارگذاری صفحات از فایل
def load_pages():
    try:
        with open(PAGES_FILE, "r") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return []

# ذخیره صفحات در فایل
def save_pages(pages):
    with open(PAGES_FILE, "w") as file:
        json.dump(pages, file, indent=4)

# بارگذاری session ID
def load_session():
    try:
        with open(SESSION_FILE, "r") as file:
            return json.load(file).get("sessionid", "")
    except (FileNotFoundError, json.JSONDecodeError):
        return ""

# ذخیره session ID
def save_session(sessionid):
    with open(SESSION_FILE, "w") as file:
        json.dump({"sessionid": sessionid}, file, indent=4)

# بارگذاری صفحات و session
instagram_pages = load_pages()
previous_status = {}
SESSION_ID = load_session()

# تابع بررسی ادمین
def is_admin(user_id):
    return str(user_id) in ADMIN_IDS

# بررسی وضعیت صفحه اینستاگرام با session ID
async def check_instagram_status(username):
    try:
        if not SESSION_ID:
            return "no_session"
        
        clean_username = username.lstrip('@')
        
        async with aiohttp.ClientSession() as session:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'en-US,en;q=0.9',
                'Accept-Encoding': 'gzip, deflate, br',
                'X-IG-App-ID': '936619743392459',
                'X-Requested-With': 'XMLHttpRequest',
                'Origin': 'https://www.instagram.com',
                'Referer': f'https://www.instagram.com/{clean_username}/',
                'Cookie': f'sessionid={SESSION_ID}',
                'Connection': 'keep-alive',
                'Sec-Fetch-Dest': 'empty',
                'Sec-Fetch-Mode': 'cors',
                'Sec-Fetch-Site': 'same-origin'
            }
            
            # استفاده از API گراف اینستاگرام
            url = f"https://www.instagram.com/api/v1/users/web_profile_info/?username={clean_username}"
            
            async with session.get(url, headers=headers, timeout=15) as response:
                if response.status == 200:
                    data = await response.json()
                    # اگر پیج وجود داشته باشد و اطلاعات برگرداند
                    if 'data' in data and 'user' in data['data']:
                        user_data = data['data']['user']
                        return "active"
                    else:
                        return "banned"
                
                elif response.status == 404:
                    return "banned"
                
                elif response.status in [401, 403]:
                    return "invalid_session"
                
                else:
                    return f"error_{response.status}"
                    
    except aiohttp.ClientError as e:
        print(f"Client error for {username}: {e}")
        return "connection_error"
    except asyncio.TimeoutError:
        return "timeout"
    except json.JSONDecodeError:
        return "banned"
    except Exception as e:
        print(f"Unexpected error for {username}: {e}")
        return "unknown_error"

# ایجاد Embed برای وضعیت
def create_status_embed(title, description, color=Color.blue()):
    embed = Embed(
        title=title,
        description=description,
        color=color,
        timestamp=datetime.now()
    )
    embed.set_footer(text="Dev By Sina")
    return embed

# ایجاد Embed برای لیست صفحات
def create_pages_embed(pages):
    embed = Embed(
        title="📊 Monitored Instagram Pages",
        color=Color.green(),
        timestamp=datetime.now()
    )
    
    active_count = sum(1 for page in pages if page.get('last_status') == 'active')
    banned_count = sum(1 for page in pages if page.get('last_status') == 'banned')
    other_count = len(pages) - active_count - banned_count
    
    embed.add_field(
        name="📈 Statistics",
        value=f"• Total Pages: {len(pages)}\n• Active: {active_count}\n• Banned: {banned_count}\n• Other: {other_count}",
        inline=False
    )
    
    for page in pages:
        status = page.get('last_status', 'unknown')
        if status == "active":
            emoji, status_text = "✅", "Active"
            color = "🟢"
        elif status == "banned":
            emoji, status_text = "❌", "Banned"
            color = "🔴"
        elif status == "private":
            emoji, status_text = "🔒", "Private"
            color = "🟡"
        else:
            emoji, status_text = "❓", "Unknown"
            color = "⚫"
        
        last_check = page.get('last_check', 'Never')
        value = f"Status: {color} {status_text}\nAdded: {page['added_date']}\nLast Check: {last_check}"
        
        embed.add_field(
            name=f"{emoji} {page['username']}",
            value=value,
            inline=True
        )
    
    return embed

# دستور setsession
@bot.command()
async def setsession(ctx, session_id: str):
    if not is_admin(ctx.author.id):
        embed = create_status_embed("❌ Access Denied", "This bot is for admin use only.", Color.red())
        await ctx.send(embed=embed)
        return
    
    global SESSION_ID
    SESSION_ID = session_id
    save_session(SESSION_ID)
    
    embed = create_status_embed("✅ Session Set", "Session ID has been successfully set!", Color.green())
    await ctx.send(embed=embed)

# دستور checksession
@bot.command()
async def checksession(ctx):
    if not is_admin(ctx.author.id):
        embed = create_status_embed("❌ Access Denied", "This bot is for admin use only.", Color.red())
        await ctx.send(embed=embed)
        return
    
    if not SESSION_ID:
        embed = create_status_embed("❌ No Session", "Session ID is not set. Use `!setsession [sessionid]`", Color.red())
        await ctx.send(embed=embed)
        return
    
    # تست session با یک پیج معروف
    embed = create_status_embed("🔍 Testing Session", "Testing session validity with @instagram...", Color.blue())
    message = await ctx.send(embed=embed)
    
    test_status = await check_instagram_status("instagram")
    
    if test_status == "active":
        embed = create_status_embed("✅ Session Valid", "Session ID is valid and working perfectly!", Color.green())
    elif test_status == "invalid_session":
        embed = create_status_embed("❌ Invalid Session", "Session ID is invalid or expired!", Color.red())
    else:
        embed = create_status_embed("⚠️ Session Issue", f"Session test returned: {test_status}", Color.orange())
    
    await message.edit(embed=embed)

# دستور start
@bot.command()
async def start(ctx):
    if not is_admin(ctx.author.id):
        embed = create_status_embed("❌ Access Denied", "This bot is for admin use only.", Color.red())
        await ctx.send(embed=embed)
        return
    
    embed = Embed(
        title="👋 Instagram Monitoring Bot",
        description="Dev By Sina",
        color=Color.blue()
    )
    
    embed.add_field(
        name="📋 Available Commands",
        value="""
**Session Management:**
`!setsession [sessionid]` - Set Instagram session ID
`!checksession` - Test session validity

**Page Management:**
`!addpage [username]` - Add page to monitor
`!removepage [username]` - Remove page from monitoring
`!listpages` - Show all monitored pages
`!resetpages` - Remove all pages
`!checkpages` - Check status of all pages

**Admin Management:**
`!listadmins` - Show all admin users
""",
        inline=False
    )
    
    embed.add_field(
        name="🔧 How to Get Session ID",
        value="""
1. Open Instagram.com in browser
2. Login to your account
3. Press F12 → Application tab
4. Copy the `sessionid` value from Cookies
""",
        inline=False
    )
    
    embed.set_footer(text="Use !help for more information")
    await ctx.send(embed=embed)

# دستور addpage
@bot.command()
async def addpage(ctx, page_username: str):
    if not is_admin(ctx.author.id):
        embed = create_status_embed("❌ Access Denied", "This bot is for admin use only.", Color.red())
        await ctx.send(embed=embed)
        return
    
    if not SESSION_ID:
        embed = create_status_embed("❌ No Session", "Please set Session ID first: `!setsession [sessionid]`", Color.red())
        await ctx.send(embed=embed)
        return
    
    if not page_username.startswith('@'):
        page_username = f"@{page_username}"
    
    if any(page['username'] == page_username for page in instagram_pages):
        embed = create_status_embed("⚠️ Already Exists", f"Page {page_username} is already in the monitoring list.", Color.orange())
        await ctx.send(embed=embed)
        return
    
    embed = create_status_embed("🔍 Checking Page", f"Checking status of {page_username}...", Color.blue())
    message = await ctx.send(embed=embed)
    
    status = await check_instagram_status(page_username)
    
    if status == "error":
        embed = create_status_embed("❌ Error", f"Error checking page {page_username}.", Color.red())
    elif status == "invalid_session":
        embed = create_status_embed("❌ Invalid Session", "Session ID is invalid! Please set a new one.", Color.red())
    elif status == "no_session":
        embed = create_status_embed("❌ No Session", "Session ID is not set!", Color.red())
    else:
        new_page = {
            "username": page_username,
            "added_by": ctx.author.name,
            "added_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "last_status": status,
            "last_check": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        instagram_pages.append(new_page)
        save_pages(instagram_pages)
        previous_status[page_username] = status
        
        status_text = "Active ✅" if status == "active" else "Banned ❌"
        if status == "private":
            status_text = "Private 🔒"
        
        embed = create_status_embed(
            "✅ Page Added", 
            f"Page {page_username} has been added successfully!\nCurrent Status: {status_text}", 
            Color.green()
        )
    
    await message.edit(embed=embed)

# دستور removepage
@bot.command()
async def removepage(ctx, page_username: str):
    if not is_admin(ctx.author.id):
        embed = create_status_embed("❌ Access Denied", "This bot is for admin use only.", Color.red())
        await ctx.send(embed=embed)
        return
    
    if not page_username.startswith('@'):
        page_username = f"@{page_username}"
    
    global instagram_pages
    initial_length = len(instagram_pages)
    instagram_pages = [page for page in instagram_pages if page['username'] != page_username]
    
    if len(instagram_pages) < initial_length:
        save_pages(instagram_pages)
        if page_username in previous_status:
            del previous_status[page_username]
        embed = create_status_embed("✅ Page Removed", f"Page {page_username} has been removed from monitoring.", Color.green())
    else:
        embed = create_status_embed("⚠️ Not Found", f"Page {page_username} is not in the monitoring list.", Color.orange())
    
    await ctx.send(embed=embed)

# دستور listpages
@bot.command()
async def listpages(ctx):
    if not is_admin(ctx.author.id):
        embed = create_status_embed("❌ Access Denied", "This bot is for admin use only.", Color.red())
        await ctx.send(embed=embed)
        return
    
    if not instagram_pages:
        embed = create_status_embed("📋 Monitored Pages", "No pages are currently being monitored.", Color.blue())
        await ctx.send(embed=embed)
        return
    
    embed = create_pages_embed(instagram_pages)
    await ctx.send(embed=embed)

# دستور resetpages
@bot.command()
async def resetpages(ctx):
    if not is_admin(ctx.author.id):
        embed = create_status_embed("❌ Access Denied", "This bot is for admin use only.", Color.red())
        await ctx.send(embed=embed)
        return
    
    global instagram_pages, previous_status
    page_count = len(instagram_pages)
    instagram_pages.clear()
    previous_status.clear()
    save_pages(instagram_pages)
    
    embed = create_status_embed("✅ Reset Complete", f"All {page_count} pages have been removed from monitoring.", Color.green())
    await ctx.send(embed=embed)

# دستور checkpages
@bot.command()
async def checkpages(ctx):
    if not is_admin(ctx.author.id):
        embed = create_status_embed("❌ Access Denied", "This bot is for admin use only.", Color.red())
        await ctx.send(embed=embed)
        return
    
    if not SESSION_ID:
        embed = create_status_embed("❌ No Session", "Please set Session ID first: `!setsession [sessionid]`", Color.red())
        await ctx.send(embed=embed)
        return
    
    if not instagram_pages:
        embed = create_status_embed("📋 No Pages", "No pages are currently being monitored.", Color.blue())
        await ctx.send(embed=embed)
        return
    
    embed = create_status_embed("🔍 Checking Pages", "Checking status of all monitored pages...", Color.blue())
    message = await ctx.send(embed=embed)
    
    results = []
    for page in instagram_pages:
        username = page['username']
        status = await check_instagram_status(username)
        
        page['last_status'] = status
        page['last_check'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        if status == "active":
            status_text = "🟢 Active"
        elif status == "banned":
            status_text = "🔴 Banned"
        elif status == "private":
            status_text = "🟡 Private"
        else:
            status_text = f"⚫ {status}"
        
        results.append(f"{username}: {status_text}")
    
    save_pages(instagram_pages)
    
    embed = create_status_embed(
        "📊 Status Report", 
        f"Checked {len(instagram_pages)} pages:\n" + "\n".join(results), 
        Color.green()
    )
    await message.edit(embed=embed)

# دستور listadmins
@bot.command()
async def listadmins(ctx):
    if not is_admin(ctx.author.id):
        embed = create_status_embed("❌ Access Denied", "This bot is for admin use only.", Color.red())
        await ctx.send(embed=embed)
        return
    
    admin_list = "\n".join([f"• <@{admin_id}>" for admin_id in ADMIN_IDS])
    embed = create_status_embed("👥 Admin Users", f"**Total Admins:** {len(ADMIN_IDS)}\n\n{admin_list}", Color.blue())
    await ctx.send(embed=embed)

# وظیفه دوره‌ای برای مانیتورینگ صفحات
# اینجا آیدی کانال‌ها رو بذار
BANNED_CHANNEL_ID = 1413096906338603091   # کانال مخصوص صفحات بن‌شده
UNBANNED_CHANNEL_ID = 1413096951939076188 # کانال مخصوص صفحات آن‌بن‌شده

@tasks.loop(minutes=1)
async def monitor_pages():
    if not instagram_pages or not SESSION_ID:
        return
    
    print(f"🔍 Auto-checking pages at {datetime.now().strftime('%H:%M:%S')}")
    
    for page in instagram_pages:
        username = page['username']
        current_status = await check_instagram_status(username)
        previous_status_value = previous_status.get(username)
        
        page['last_check'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        if previous_status_value != current_status:
            print(f"Status change for {username}: {previous_status_value} -> {current_status}")
            
            # پیدا کردن کانال‌ها
            banned_channel = None
            unbanned_channel = None
            for guild in bot.guilds:
                if banned_channel is None:
                    banned_channel = guild.get_channel(BANNED_CHANNEL_ID)
                if unbanned_channel is None:
                    unbanned_channel = guild.get_channel(UNBANNED_CHANNEL_ID)
            
            # نوتیف بَن
            if current_status == "banned" and previous_status_value == "active":
                if banned_channel and banned_channel.permissions_for(guild.me).send_messages:
                    embed = create_status_embed(
                        "🚨 PAGE BANNED", 
                        f"**{username}** has been banned!\n\nPrevious: Active ✅\nCurrent: Banned ❌", 
                        Color.red()
                    )
                    await banned_channel.send(embed=embed)

            # نوتیف آن‌بَن
            elif current_status == "active" and previous_status_value == "banned":
                if unbanned_channel and unbanned_channel.permissions_for(guild.me).send_messages:
                    embed = create_status_embed(
                        "🎉 PAGE UNBANNED", 
                        f"**{username}** has been unbanned!\n\nPrevious: Banned ❌\nCurrent: Active ✅", 
                        Color.green()
                    )
                    await unbanned_channel.send(embed=embed)
            
            # به‌روزرسانی وضعیت
            page['last_status'] = current_status
            previous_status[username] = current_status
    
    save_pages(instagram_pages)


# رویداد آماده‌سازی بات
@bot.event
async def on_ready():
    print(f'✅ {bot.user} has connected to Discord!')
    
    # بارگذاری وضعیت‌های قبلی
    for page in instagram_pages:
        previous_status[page['username']] = page.get('last_status', 'unknown')
    
    if SESSION_ID:
        print("✅ Session ID loaded successfully")
    else:
        print("⚠️ No Session ID found")
    
    print(f"✅ Admin users: {len(ADMIN_IDS)}")
    monitor_pages.start()
    print("✅ Auto-monitoring started")

# هندل کردن خطاها
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingRequiredArgument):
        embed = create_status_embed("❌ Missing Argument", "Please provide all required parameters.", Color.red())
        await ctx.send(embed=embed)
    elif isinstance(error, commands.CommandNotFound):
        embed = create_status_embed("❌ Invalid Command", "Use `!start` to see available commands.", Color.red())
        await ctx.send(embed=embed)
    else:
        embed = create_status_embed("❌ Error", "An error occurred. Please try again.", Color.red())
        await ctx.send(embed=embed)
        print(f"Error: {error}")

# اجرای بات
if __name__ == "__main__":
    bot.run(BOT_TOKEN)
