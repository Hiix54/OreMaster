import os
import sqlite3
import discord
from discord import app_commands, ui
from discord.ext import commands
from dotenv import load_dotenv

# --- LOAD ENVIRONMENT VARIABLES ---
load_dotenv()
BOT_TOKEN = os.getenv("DISCORD_TOKEN")

# SQLite Database Path (defaults to local file, configurable for Railway Volume like /data/commodities.db)
DB_PATH = os.getenv("DB_PATH", "commodities.db")

def get_db_connection():
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    return sqlite3.connect(DB_PATH)

# Set to None for global multi-server deployment, or set your Guild ID for instant local testing
raw_guild = os.getenv("GUILD_ID")
GUILD_ID = int(raw_guild) if raw_guild and raw_guild.isdigit() else 805516002032353280 

# --- COMMODITIES A – L (24 ITEMS) ---
COMMODITIES_A_L = [
    ("📦 Agricium", "Agricium"),
    ("📦 Aluminium", "Aluminium"),
    ("💎 Aphorite", "Aphorite"),
    ("📦 Aslarite", "Aslarite"),
    ("📦 Beradom", "Beradom"),
    ("📦 Beryl", "Beryl"),
    ("📦 Bexalite", "Bexalite"),
    ("📦 Borase", "Borase"),
    ("📦 Carinite", "Carinite"),
    ("📦 Carinite Pure", "Carinite Pure"),
    ("📦 Copper", "Copper"),
    ("📦 Corundum", "Corundum"),
    ("💎 Dolivine", "Dolivine"),
    ("📦 Feynmaline", "Feynmaline"),
    ("📦 Glacosite", "Glacosite"),
    ("📦 Gold", "Gold"),
    ("💎 Hadanite", "Hadanite"),
    ("📦 Hephaestanite", "Hephaestanite"),
    ("🧊 Ice", "Ice"),
    ("📦 Iron", "Iron"),
    ("💎 Jaclium", "Jaclium"),
    ("💎 Janalite", "Janalite"),
    ("📦 Laranite", "Laranite"),
    ("📦 Lindinium", "Lindinium"),
]

# --- COMMODITIES M – Z (14 ITEMS) ---
COMMODITIES_M_Z = [
    ("📦 Ouratite", "Ouratite"),
    ("⚡ Quantainium", "Quantainium"),
    ("💎 Quartz", "Quartz"),
    ("📦 Riccite", "Riccite"),
    ("💎 Sadaryx", "Sadaryx"),
    ("💎 Saldynium", "Saldynium"),
    ("📦 Savrilium", "Savrilium"),
    ("📦 Silicon", "Silicon"),
    ("📦 Stileron", "Stileron"),
    ("📦 Taranite", "Taranite"),
    ("📦 Tin", "Tin"),
    ("📦 Titanium", "Titanium"),
    ("📦 Torite", "Torite"),
    ("📦 Tungsten", "Tungsten"),
]

ALL_COMMODITIES = COMMODITIES_A_L + COMMODITIES_M_Z

# --- DATABASE SETUP ---
def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS inventory_v3 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER,
            user_id INTEGER,
            item_name TEXT,
            quality INTEGER,
            quantity REAL,
            UNIQUE(guild_id, user_id, item_name, quality)
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS active_ledgers (
            channel_id INTEGER PRIMARY KEY,
            guild_id INTEGER,
            message_id INTEGER
        )
    """)
    
    conn.commit()
    conn.close()

init_db()

# --- HELPER FUNCTIONS ---
def get_quality_symbol(quality: int) -> str:
    if quality >= 901: return "✨"
    elif quality >= 801: return "⭐"
    elif quality >= 701: return "🔷"
    elif quality >= 501: return "🟢"
    elif quality == 500: return "⚖️"
    elif quality >= 300: return "⚠️"
    else: return "🚨"

def get_quality_tag(quality: int) -> str:
    return f"`Q{quality}`"

def build_server_ledger_embed(guild: discord.Guild) -> discord.Embed:
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Query individual holdings per user to attribute names
    cursor.execute("""
        SELECT item_name, quality, user_id, quantity 
        FROM inventory_v3 
        WHERE guild_id = ? AND quantity > 0
        ORDER BY quality DESC, item_name ASC
    """, (guild.id,))
    rows = cursor.fetchall()
    conn.close()

    total_scu = sum(row[3] for row in rows) if rows else 0.0

    embed = discord.Embed(
        title=f"🏛️ Live Org Crafting Ledger — {guild.name}",
        description=f"📊 **Total Org Volume:** `{total_scu:.3f} SCU`\n───────────────",
        color=discord.Color.gold()
    )

    if not rows:
        embed.add_field(
            name="__📦 Ledger Empty__",
            value="No commodities currently logged. Select an item below to manage cargo!",
            inline=False
        )
    else:
        # Group entries by (item_name, quality)
        grouped = {}
        for item, qual, uid, qty in rows:
            key = (item, qual)
            if key not in grouped:
                grouped[key] = []
            grouped[key].append((uid, qty))

        masterwork_grade, superior_grade, refined_grade, good_grade, base_grade, subpar_grade, critical_grade = [], [], [], [], [], [], []

        for (item, qual), holdings in grouped.items():
            symbol = get_quality_symbol(qual)
            tag = get_quality_tag(qual)
            group_total_scu = sum(h[1] for h in holdings)

            # Attribution layout
            if len(holdings) == 1:
                uid, qty = holdings[0]
                member = guild.get_member(uid)
                user_str = f"**{member.display_name}**" if member else f"<@{uid}>"
                line = f"{symbol} **{item}** ({tag}) — `{qty:.3f} SCU` — [{user_str}]"
            else:
                user_parts = []
                for uid, qty in holdings:
                    member = guild.get_member(uid)
                    uname = member.display_name if member else f"ID:{uid}"
                    user_parts.append(f"{uname}: `{qty:.3f}`")
                holders_str = " | ".join(user_parts)
                line = f"{symbol} **{item}** ({tag}) — `{group_total_scu:.3f} SCU` — [{holders_str}]"

            if qual >= 901: masterwork_grade.append(line)
            elif qual >= 801: superior_grade.append(line)
            elif qual >= 701: refined_grade.append(line)
            elif qual >= 501: good_grade.append(line)
            elif qual == 500: base_grade.append(line)
            elif qual >= 300: subpar_grade.append(line)
            else: critical_grade.append(line)

        if masterwork_grade: embed.add_field(name="__✨ Flawless Quality (901–1000) — [Max Buffs]__", value="\n".join(masterwork_grade), inline=False)
        if superior_grade: embed.add_field(name="__⭐ Superior Quality (801–900) — [High Buffs]__", value="\n".join(superior_grade), inline=False)
        if refined_grade: embed.add_field(name="__🔷 Refined Quality (701–800) — [Solid Buffs]__", value="\n".join(refined_grade), inline=False)
        if good_grade: embed.add_field(name="__🟢 Good Quality (501–700) — [Minor Buffs]__", value="\n".join(good_grade), inline=False)
        if base_grade: embed.add_field(name="__⚖️ Base Quality (500) — [Standard Craft]__", value="\n".join(base_grade), inline=False)
        if subpar_grade: embed.add_field(name="__⚠️ Subpar Quality (300–499) — [Mild Penalties]__", value="\n".join(subpar_grade), inline=False)
        if critical_grade: embed.add_field(name="__🚨 Defective Quality (0–299) — [Heavy Penalties]__", value="\n".join(critical_grade), inline=False)

    embed.set_footer(text="Updates Live • OreMaster Commodity Tracker")
    return embed

async def update_all_dashboards(bot_instance: commands.Bot):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT channel_id, message_id FROM active_ledgers")
    dashboards = cursor.fetchall()
    conn.close()

    for channel_id, message_id in dashboards:
        try:
            channel = bot_instance.get_channel(channel_id) or await bot_instance.fetch_channel(channel_id)
            message = await channel.fetch_message(message_id)
            embed = build_server_ledger_embed(channel.guild)
            await message.edit(embed=embed, view=LedgerDashboardView())
        except Exception as e:
            print(f"Could not update dashboard in channel {channel_id}: {e}")

# --- POP-UP MODALS ---

# 1. ADD MODAL
class LogSelectedCommodityModal(ui.Modal):
    def __init__(self, commodity_name: str):
        super().__init__(title=f"➕ Add {commodity_name}")
        self.commodity_name = commodity_name

        self.quality = ui.TextInput(label="Quality Rating (0 to 1000)", placeholder="500 = Base Stats | 501-1000 = Buffs", min_length=1, max_length=4)
        self.scu = ui.TextInput(label="Quantity in SCU to Add", placeholder="e.g., 0.125, 1.5, 10", min_length=1, max_length=10)

        self.add_item(self.quality)
        self.add_item(self.scu)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            qual_val = int(self.quality.value.strip())
            if not (0 <= qual_val <= 1000): raise ValueError()
        except ValueError:
            await interaction.response.send_message("❌ Quality must be an integer between 0 and 1000.", ephemeral=True)
            return

        try:
            scu_val = float(self.scu.value.strip())
            if scu_val <= 0: raise ValueError()
        except ValueError:
            await interaction.response.send_message("❌ SCU quantity must be a positive number.", ephemeral=True)
            return

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO inventory_v3 (guild_id, user_id, item_name, quality, quantity)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id, item_name, quality) 
            DO UPDATE SET quantity = quantity + excluded.quantity
        """, (interaction.guild_id, interaction.user.id, self.commodity_name, qual_val, scu_val))
        conn.commit()
        conn.close()

        symbol = get_quality_symbol(qual_val)
        tag = get_quality_tag(qual_val)
        await interaction.response.send_message(
            f"✅ Logged **+{scu_val:.3f} SCU** of **{self.commodity_name}** ({symbol} {tag}) for **{interaction.user.display_name}**",
            ephemeral=True
        )
        await update_all_dashboards(interaction.client)

# 2. DEDUCT ALL MODAL
class DeductAllCommodityModal(ui.Modal):
    def __init__(self, commodity_name: str):
        super().__init__(title=f"🗑️ Clear/Deduct {commodity_name}")
        self.commodity_name = commodity_name

        self.quality = ui.TextInput(label="Quality Rating to Remove (0 to 1000)", placeholder="Target quality rating to completely wipe out", min_length=1, max_length=4)

        self.add_item(self.quality)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            qual_val = int(self.quality.value.strip())
            if not (0 <= qual_val <= 1000): raise ValueError()
        except ValueError:
            await interaction.response.send_message("❌ Quality must be an integer between 0 and 1000.", ephemeral=True)
            return

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            DELETE FROM inventory_v3 
            WHERE guild_id = ? AND user_id = ? AND item_name = ? AND quality = ?
        """, (interaction.guild_id, interaction.user.id, self.commodity_name, qual_val))
        
        rows_deleted = cursor.rowcount
        conn.commit()
        conn.close()

        symbol = get_quality_symbol(qual_val)
        tag = get_quality_tag(qual_val)

        if rows_deleted > 0:
            await interaction.response.send_message(
                f"🗑️ Cleared all **{self.commodity_name}** ({symbol} {tag}) stock from **{interaction.user.display_name}**'s inventory!",
                ephemeral=True
            )
            await update_all_dashboards(interaction.client)
        else:
            await interaction.response.send_message(
                f"⚠️ No matching **{self.commodity_name}** ({symbol} {tag}) record found in your personal stock.",
                ephemeral=True
            )

# 3. ADJUST MODAL
class AdjustCommodityModal(ui.Modal):
    def __init__(self, commodity_name: str):
        super().__init__(title=f"⚙️ Adjust {commodity_name} Stock")
        self.commodity_name = commodity_name

        self.quality = ui.TextInput(label="Quality Rating (0 to 1000)", placeholder="Target quality rating", min_length=1, max_length=4)
        self.new_scu = ui.TextInput(label="Exact New Remaining SCU", placeholder="e.g., 0.300 (Set to 0 to remove)", min_length=1, max_length=10)

        self.add_item(self.quality)
        self.add_item(self.new_scu)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            qual_val = int(self.quality.value.strip())
            if not (0 <= qual_val <= 1000): raise ValueError()
        except ValueError:
            await interaction.response.send_message("❌ Quality must be an integer between 0 and 1000.", ephemeral=True)
            return

        try:
            scu_val = float(self.new_scu.value.strip())
            if scu_val < 0: raise ValueError()
        except ValueError:
            await interaction.response.send_message("❌ SCU quantity must be 0 or a positive number.", ephemeral=True)
            return

        conn = get_db_connection()
        cursor = conn.cursor()

        if scu_val == 0:
            cursor.execute("""
                DELETE FROM inventory_v3 
                WHERE guild_id = ? AND user_id = ? AND item_name = ? AND quality = ?
            """, (interaction.guild_id, interaction.user.id, self.commodity_name, qual_val))
        else:
            cursor.execute("""
                INSERT INTO inventory_v3 (guild_id, user_id, item_name, quality, quantity)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(guild_id, user_id, item_name, quality) 
                DO UPDATE SET quantity = excluded.quantity
            """, (interaction.guild_id, interaction.user.id, self.commodity_name, qual_val, scu_val))

        conn.commit()
        conn.close()

        symbol = get_quality_symbol(qual_val)
        tag = get_quality_tag(qual_val)
        await interaction.response.send_message(
            f"⚙️ Updated **{interaction.user.display_name}**'s **{self.commodity_name}** ({symbol} {tag}) stock to exactly **`{scu_val:.3f} SCU`**!",
            ephemeral=True
        )
        await update_all_dashboards(interaction.client)

# --- DROPDOWN SELECT COMPONENTS ---
class GenericCommoditySelect(ui.Select):
    def __init__(self, placeholder: str, choices: list, custom_id: str):
        options = [discord.SelectOption(label=label, value=value) for label, value in choices]
        super().__init__(placeholder=placeholder, min_values=1, max_values=1, options=options, custom_id=custom_id)

    async def callback(self, interaction: discord.Interaction):
        self.view.selected_item = self.values[0]
        await interaction.response.send_message(
            f"Selected **{self.values[0]}**. Choose an action button below (**Add**, **Deduct**, or **Adjust**).",
            ephemeral=True
        )

# --- DASHBOARD VIEW ---
class LedgerDashboardView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.selected_item = None
        
        # Row 0 & 1: Dropdown Menus
        self.add_item(GenericCommoditySelect("⛏️ Commodities (A – L)...", COMMODITIES_A_L, "select_comm_al"))
        self.add_item(GenericCommoditySelect("⛏️ Commodities (M – Z)...", COMMODITIES_M_Z, "select_comm_mz"))

    @ui.button(label="Add Selected Item", style=discord.ButtonStyle.success, emoji="➕", custom_id="persistent_add_selected_btn", row=2)
    async def add_selected_button(self, interaction: discord.Interaction, button: ui.Button):
        if not self.selected_item:
            await interaction.response.send_message("⚠️ Please select an item from one of the dropdown menus first!", ephemeral=True)
            return
        await interaction.response.send_modal(LogSelectedCommodityModal(self.selected_item))

    @ui.button(label="Deduct All Cargo", style=discord.ButtonStyle.danger, emoji="🗑️", custom_id="persistent_deduct_all_btn", row=2)
    async def deduct_all_button(self, interaction: discord.Interaction, button: ui.Button):
        if not self.selected_item:
            await interaction.response.send_message("⚠️ Please select an item from one of the dropdown menus first!", ephemeral=True)
            return
        await interaction.response.send_modal(DeductAllCommodityModal(self.selected_item))

    @ui.button(label="Adjust Stock", style=discord.ButtonStyle.primary, emoji="⚙️", custom_id="persistent_adjust_btn", row=2)
    async def adjust_button(self, interaction: discord.Interaction, button: ui.Button):
        if not self.selected_item:
            await interaction.response.send_message("⚠️ Please select an item from one of the dropdown menus first!", ephemeral=True)
            return
        await interaction.response.send_modal(AdjustCommodityModal(self.selected_item))

    @ui.button(label="My Personal Inventory", style=discord.ButtonStyle.secondary, emoji="📋", custom_id="persistent_view_self_btn", row=3)
    async def view_self_button(self, interaction: discord.Interaction, button: ui.Button):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT item_name, quality, quantity 
            FROM inventory_v3 
            WHERE guild_id = ? AND user_id = ? AND quantity > 0
            ORDER BY quality DESC, item_name ASC
        """, (interaction.guild_id, interaction.user.id))
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            await interaction.response.send_message("📦 You currently have no logged commodities in this server.", ephemeral=True)
            return

        total_scu = sum(row[2] for row in rows)
        embed = discord.Embed(
            title=f"🛠️ Personal Crafting Inventory — {interaction.user.display_name}",
            description=f"📊 **Personal Volume:** `{total_scu:.3f} SCU`\n───────────────",
            color=discord.Color.blue()
        )

        lines = [f"{get_quality_symbol(qual)} **{item}** ({get_quality_tag(qual)}) — `{qty:.3f} SCU`" for item, qual, qty in rows]
        embed.add_field(name="__Logged Holdings__", value="\n".join(lines), inline=False)
        embed.set_footer(text="Visible only to you")

        await interaction.response.send_message(embed=embed, ephemeral=True)

# --- BOT SETUP ---
class CommodityBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        self.add_view(LedgerDashboardView())

        if GUILD_ID:
            guild = discord.Object(id=GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            print(f"Commands synced instantly to test server ({GUILD_ID})!")
        else:
            await self.tree.sync()
            print("Commands synced globally for all servers!")

    async def on_ready(self):
        print(f"Logged in as {self.user} (ID: {self.user.id})")
        print("Bot is ready and online!")

bot = CommodityBot()

# --- AUTOCOMPLETE FUNCTION ---
async def commodity_autocomplete(interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
    choices = []
    for label, val in ALL_COMMODITIES:
        if current.lower() in val.lower() or current.lower() in label.lower():
            choices.append(app_commands.Choice(name=label, value=val))
            if len(choices) >= 25: break
    return choices

# --- SLASH COMMANDS ---

@bot.tree.command(name="setup-ledger", description="Post a live-updating persistent crafting ledger in this channel")
@app_commands.checks.has_permissions(manage_messages=True)
async def setup_ledger(interaction: discord.Interaction):
    embed = build_server_ledger_embed(interaction.guild)
    view = LedgerDashboardView()
    
    await interaction.response.send_message("Creating persistent ledger...", ephemeral=True)
    message = await interaction.channel.send(embed=embed, view=view)

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO active_ledgers (channel_id, guild_id, message_id)
        VALUES (?, ?, ?)
        ON CONFLICT(channel_id) DO UPDATE SET message_id = excluded.message_id
    """, (interaction.channel_id, interaction.guild_id, message.id))
    conn.commit()
    conn.close()

@bot.tree.command(name="clear-ledger", description="Wipe all logged commodities for this server (Admin only)")
@app_commands.checks.has_permissions(administrator=True)
async def clear_ledger(interaction: discord.Interaction):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM inventory_v3 WHERE guild_id = ?", (interaction.guild_id,))
    conn.commit()
    conn.close()

    await interaction.response.send_message("🧹 Server commodity ledger has been completely reset!", ephemeral=True)
    await update_all_dashboards(interaction.client)

@bot.tree.command(name="add", description="Log ores or gems into your crafting ledger")
@app_commands.autocomplete(item=commodity_autocomplete)
@app_commands.describe(item="Type or select the commodity", quality="Quality rating from 0 to 1000", scu="Quantity in SCU to add")
async def add_item(interaction: discord.Interaction, item: str, quality: app_commands.Range[int, 0, 1000], scu: float):
    if scu <= 0:
        await interaction.response.send_message("❌ SCU quantity must be greater than 0.", ephemeral=True)
        return

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO inventory_v3 (guild_id, user_id, item_name, quality, quantity)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(guild_id, user_id, item_name, quality) 
        DO UPDATE SET quantity = quantity + excluded.quantity
    """, (interaction.guild_id, interaction.user.id, item, quality, scu))
    conn.commit()
    conn.close()

    symbol = get_quality_symbol(quality)
    tag = get_quality_tag(quality)
    await interaction.response.send_message(f"✅ Logged **+{scu:.3f} SCU** of **{item}** ({symbol} {tag}) for **{interaction.user.display_name}**", ephemeral=True)
    await update_all_dashboards(interaction.client)

@bot.tree.command(name="adjust", description="Set exact remaining stock for a commodity")
@app_commands.autocomplete(item=commodity_autocomplete)
@app_commands.describe(item="Type or select the commodity", quality="Quality rating from 0 to 1000", new_scu="Exact remaining SCU stock")
async def adjust_item(interaction: discord.Interaction, item: str, quality: app_commands.Range[int, 0, 1000], new_scu: float):
    if new_scu < 0:
        await interaction.response.send_message("❌ SCU quantity must be 0 or greater.", ephemeral=True)
        return

    conn = get_db_connection()
    cursor = conn.cursor()

    if new_scu == 0:
        cursor.execute("""
            DELETE FROM inventory_v3 
            WHERE guild_id = ? AND user_id = ? AND item_name = ? AND quality = ?
        """, (interaction.guild_id, interaction.user.id, item, quality))
    else:
        cursor.execute("""
            INSERT INTO inventory_v3 (guild_id, user_id, item_name, quality, quantity)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id, item_name, quality) 
            DO UPDATE SET quantity = excluded.quantity
        """, (interaction.guild_id, interaction.user.id, item, quality, new_scu))

    conn.commit()
    conn.close()

    symbol = get_quality_symbol(quality)
    tag = get_quality_tag(quality)
    await interaction.response.send_message(f"⚙️ Adjusted **{interaction.user.display_name}**'s **{item}** ({symbol} {tag}) stock to **`{new_scu:.3f} SCU`**", ephemeral=True)
    await update_all_dashboards(interaction.client)

@bot.tree.command(name="inventory", description="Display full crafting inventory ledger")
async def view_inventory(interaction: discord.Interaction, member: discord.Member = None):
    target = member or interaction.user

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT item_name, quality, quantity 
        FROM inventory_v3 
        WHERE guild_id = ? AND user_id = ? AND quantity > 0
        ORDER BY quality DESC, item_name ASC
    """, (interaction.guild_id, target.id))
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        await interaction.response.send_message(f"📦 **{target.display_name}** has no logged commodities in this server.", ephemeral=True)
        return

    total_scu = sum(row[2] for row in rows)
    masterwork_grade, superior_grade, refined_grade, good_grade, base_grade, subpar_grade, critical_grade = [], [], [], [], [], [], []

    for item, qual, scu_qty in rows:
        symbol = get_quality_symbol(qual)
        tag = get_quality_tag(qual)
        line = f"{symbol} **{item}** ({tag}) — `{scu_qty:.3f} SCU`"
        
        if qual >= 901: masterwork_grade.append(line)
        elif qual >= 801: superior_grade.append(line)
        elif qual >= 701: refined_grade.append(line)
        elif qual >= 501: good_grade.append(line)
        elif qual == 500: base_grade.append(line)
        elif qual >= 300: subpar_grade.append(line)
        else: critical_grade.append(line)

    embed = discord.Embed(
        title=f"🛠️ Crafting Ledger — {target.display_name}",
        description=f"📊 **Total Volume:** `{total_scu:.3f} SCU`\n───────────────",
        color=discord.Color.gold()
    )

    if masterwork_grade: embed.add_field(name="__✨ Flawless Quality (901–1000) — [Max Buffs]__", value="\n".join(masterwork_grade), inline=False)
    if superior_grade: embed.add_field(name="__⭐ Superior Quality (801–900) — [High Buffs]__", value="\n".join(superior_grade), inline=False)
    if refined_grade: embed.add_field(name="__🔷 Refined Quality (701–800) — [Solid Buffs]__", value="\n".join(refined_grade), inline=False)
    if good_grade: embed.add_field(name="__🟢 Good Quality (501–700) — [Minor Buffs]__", value="\n".join(good_grade), inline=False)
    if base_grade: embed.add_field(name="__⚖️ Base Quality (500) — [Standard Craft]__", value="\n".join(base_grade), inline=False)
    if subpar_grade: embed.add_field(name="__⚠️ Subpar Quality (300–499) — [Mild Penalties]__", value="\n".join(subpar_grade), inline=False)
    if critical_grade: embed.add_field(name="__🚨 Defective Quality (0–299) — [Heavy Penalties]__", value="\n".join(critical_grade), inline=False)

    embed.set_footer(text="SC Commodity Tracker • OreMaster")
    await interaction.response.send_message(embed=embed)

# --- RUN BOT ---
if __name__ == "__main__":
    if not BOT_TOKEN:
        print("❌ ERROR: DISCORD_TOKEN not found in .env file!")
    else:
        bot.run(BOT_TOKEN)