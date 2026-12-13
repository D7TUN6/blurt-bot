from datetime import datetime, timedelta
from typing import Optional

import aiosqlite

from .models import ChatSettings, ModLogEntry, WarnEntry, Clan, ClanMember


async def init_schema(db: aiosqlite.Connection):
    await db.executescript("""
        CREATE TABLE IF NOT EXISTS chat_settings (
            chat_id INTEGER PRIMARY KEY,
            lang TEXT NOT NULL DEFAULT 'ru',
            welcome_enabled INTEGER NOT NULL DEFAULT 1,
            welcome_text TEXT,
            farewell_enabled INTEGER NOT NULL DEFAULT 0,
            farewell_text TEXT,
            rp_enabled INTEGER NOT NULL DEFAULT 0,
            antiraid_enabled INTEGER NOT NULL DEFAULT 0,
            antiraid_limit INTEGER NOT NULL DEFAULT 5,
            antiraid_window INTEGER NOT NULL DEFAULT 60,
            min_reg_days INTEGER NOT NULL DEFAULT 0,
            warn_limit INTEGER NOT NULL DEFAULT 3,
            warn_period_days INTEGER NOT NULL DEFAULT 30,
            warn_action TEXT NOT NULL DEFAULT 'ban',
            filters_links INTEGER NOT NULL DEFAULT 0,
            filters_invites INTEGER NOT NULL DEFAULT 0,
            filters_bots INTEGER NOT NULL DEFAULT 0,
            autokick_days INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS user_ranks (
            chat_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            rank INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (chat_id, user_id)
        );
        CREATE TABLE IF NOT EXISTS command_access (
            chat_id INTEGER NOT NULL,
            command TEXT NOT NULL,
            min_rank INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (chat_id, command)
        );
        CREATE TABLE IF NOT EXISTS personal_access (
            chat_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            command TEXT NOT NULL,
            allowed INTEGER NOT NULL DEFAULT 1,
            PRIMARY KEY (chat_id, user_id, command)
        );
        CREATE TABLE IF NOT EXISTS mod_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            target_id INTEGER NOT NULL,
            target_name TEXT NOT NULL,
            admin_id INTEGER NOT NULL,
            admin_name TEXT NOT NULL,
            reason TEXT,
            duration INTEGER,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS warns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            admin_id INTEGER NOT NULL,
            reason TEXT,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            expires_at TEXT
        );
        CREATE TABLE IF NOT EXISTS mutes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            admin_id INTEGER NOT NULL,
            reason TEXT,
            expires_at TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS user_profiles (
            user_id INTEGER PRIMARY KEY,
            karma INTEGER NOT NULL DEFAULT 0,
            marriages_used INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS karma_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            from_id INTEGER NOT NULL,
            to_id INTEGER NOT NULL,
            delta INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS rp_actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            enabled INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS relationships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            user1_id INTEGER NOT NULL,
            user2_id INTEGER NOT NULL,
            rel_type TEXT NOT NULL,
            level INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            UNIQUE(chat_id, user1_id, user2_id)
        );
        CREATE TABLE IF NOT EXISTS marriages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            user1_id INTEGER NOT NULL,
            user2_id INTEGER NOT NULL,
            married_at TEXT NOT NULL,
            divorced INTEGER NOT NULL DEFAULT 0,
            UNIQUE(chat_id, user1_id, user2_id)
        );
        CREATE TABLE IF NOT EXISTS clans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            owner_id INTEGER NOT NULL,
            balance INTEGER NOT NULL DEFAULT 0,
            level INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            UNIQUE(chat_id, name)
        );
        CREATE TABLE IF NOT EXISTS clan_members (
            clan_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            role TEXT NOT NULL DEFAULT 'member',
            joined_at TEXT NOT NULL,
            PRIMARY KEY (clan_id, user_id)
        );
        CREATE TABLE IF NOT EXISTS chat_network (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            network_name TEXT NOT NULL,
            chat_id INTEGER NOT NULL UNIQUE,
            linked_by INTEGER,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS antiraid_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            joined_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS user_coins (
            user_id INTEGER PRIMARY KEY,
            balance INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS chat_bind (
            chat_id INTEGER PRIMARY KEY,
            bound_to TEXT,
            bind_token TEXT
        );
    """)

    has_rules = await db.execute_fetchall(
        "SELECT COUNT(*) FROM pragma_table_info('chat_settings') WHERE name = 'rules'"
    )
    if has_rules and has_rules[0][0] == 0:
        await db.execute("ALTER TABLE chat_settings ADD COLUMN rules TEXT")
        await db.commit()

    actions = [
        "обнять", "поцеловать", "ударить", "погладить", "ущипнуть",
        "похвалить", "обидеть", "покормить", "поцеловать_в_щёку", "схватить_за_руку",
        "убить", "трахнуть", "изнасиловать", "выебать", "подрочить", "отсосать",
    ]
    for action in actions:
        await db.execute(
            "INSERT OR IGNORE INTO rp_actions (name, enabled) VALUES (?, 1)", (action,)
        )
    await db.commit()


async def ensure_chat(db: aiosqlite.Connection, chat_id: int):
    await db.execute(
        "INSERT OR IGNORE INTO chat_settings (chat_id) VALUES (?)", (chat_id,)
    )
    await db.commit()


async def get_settings(db: aiosqlite.Connection, chat_id: int) -> ChatSettings:
    await ensure_chat(db, chat_id)
    cursor = await db.execute(
        "SELECT * FROM chat_settings WHERE chat_id = ?", (chat_id,)
    )
    row = await cursor.fetchone()
    return ChatSettings.from_row(row) if row else ChatSettings(chat_id=chat_id)


async def update_setting(db: aiosqlite.Connection, chat_id: int, key: str, value: str):
    q = f"UPDATE chat_settings SET {key} = ? WHERE chat_id = ?"
    await db.execute(q, (value, chat_id))
    await db.commit()


async def update_setting_int(db: aiosqlite.Connection, chat_id: int, key: str, value: int):
    q = f"UPDATE chat_settings SET {key} = ? WHERE chat_id = ?"
    await db.execute(q, (value, chat_id))
    await db.commit()


async def get_lang(db: aiosqlite.Connection, chat_id: int) -> str:
    cursor = await db.execute(
        "SELECT lang FROM chat_settings WHERE chat_id = ?", (chat_id,)
    )
    row = await cursor.fetchone()
    return row[0] if row else "ru"


async def set_lang(db: aiosqlite.Connection, chat_id: int, lang: str):
    await db.execute(
        "INSERT OR REPLACE INTO chat_settings (chat_id, lang) VALUES (?, ?)",
        (chat_id, lang),
    )
    await db.commit()


async def get_rules(db: aiosqlite.Connection, chat_id: int) -> Optional[str]:
    cursor = await db.execute(
        "SELECT rules FROM chat_settings WHERE chat_id = ?", (chat_id,)
    )
    row = await cursor.fetchone()
    return row[0] if row else None


async def set_rules(db: aiosqlite.Connection, chat_id: int, rules: str):
    await update_setting(db, chat_id, "rules", rules)


async def delete_rules(db: aiosqlite.Connection, chat_id: int):
    await db.execute(
        "UPDATE chat_settings SET rules = NULL WHERE chat_id = ?", (chat_id,)
    )
    await db.commit()


async def get_rank(db: aiosqlite.Connection, chat_id: int, user_id: int) -> int:
    cursor = await db.execute(
        "SELECT rank FROM user_ranks WHERE chat_id = ? AND user_id = ?",
        (chat_id, user_id),
    )
    row = await cursor.fetchone()
    return row[0] if row else 0


async def set_rank(db: aiosqlite.Connection, chat_id: int, user_id: int, rank: int):
    await db.execute(
        "INSERT OR REPLACE INTO user_ranks (chat_id, user_id, rank) VALUES (?, ?, ?)",
        (chat_id, user_id, rank),
    )
    await db.commit()


async def get_min_rank_for_command(db: aiosqlite.Connection, chat_id: int, command: str) -> int:
    cursor = await db.execute(
        "SELECT min_rank FROM command_access WHERE chat_id = ? AND command = ?",
        (chat_id, command),
    )
    row = await cursor.fetchone()
    return row[0] if row else 0


async def set_command_access(db: aiosqlite.Connection, chat_id: int, command: str, min_rank: int):
    await db.execute(
        "INSERT OR REPLACE INTO command_access (chat_id, command, min_rank) VALUES (?, ?, ?)",
        (chat_id, command, min_rank),
    )
    await db.commit()


async def get_personal_access(db: aiosqlite.Connection, chat_id: int, user_id: int, command: str) -> Optional[bool]:
    cursor = await db.execute(
        "SELECT allowed FROM personal_access WHERE chat_id = ? AND user_id = ? AND command = ?",
        (chat_id, user_id, command),
    )
    row = await cursor.fetchone()
    return bool(row[0]) if row else None


async def set_personal_access(db: aiosqlite.Connection, chat_id: int, user_id: int, command: str, allowed: bool):
    await db.execute(
        "INSERT OR REPLACE INTO personal_access (chat_id, user_id, command, allowed) VALUES (?, ?, ?, ?)",
        (chat_id, user_id, command, int(allowed)),
    )
    await db.commit()


async def remove_personal_access(db: aiosqlite.Connection, chat_id: int, user_id: int, command: str):
    await db.execute(
        "DELETE FROM personal_access WHERE chat_id = ? AND user_id = ? AND command = ?",
        (chat_id, user_id, command),
    )
    await db.commit()


async def log_mod_action(
    db: aiosqlite.Connection, chat_id: int, action: str, target_id: int, target_name: str,
    admin_id: int, admin_name: str, reason: Optional[str] = None, duration: Optional[int] = None,
):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await db.execute(
        "INSERT INTO mod_log (chat_id, action, target_id, target_name, admin_id, admin_name, reason, duration, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (chat_id, action, target_id, target_name, admin_id, admin_name, reason, duration, now),
    )
    await db.commit()


async def get_mod_log(db: aiosqlite.Connection, chat_id: int, limit: int = 10):
    cursor = await db.execute(
        "SELECT * FROM mod_log WHERE chat_id = ? ORDER BY id DESC LIMIT ?",
        (chat_id, limit),
    )
    rows = await cursor.fetchall()
    return [ModLogEntry.from_row(r) for r in rows]


async def add_warn(db: aiosqlite.Connection, chat_id: int, user_id: int, admin_id: int,
                    reason: Optional[str] = None, period_days: int = 30) -> int:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    expires = None
    if period_days > 0:
        expires = (datetime.now() + timedelta(days=period_days)).strftime("%Y-%m-%d %H:%M:%S")
    cursor = await db.execute(
        "INSERT INTO warns (chat_id, user_id, admin_id, reason, active, created_at, expires_at) VALUES (?, ?, ?, ?, 1, ?, ?)",
        (chat_id, user_id, admin_id, reason, now, expires),
    )
    await db.commit()
    return cursor.lastrowid


async def get_active_warns(db: aiosqlite.Connection, chat_id: int, user_id: int):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor = await db.execute(
        "SELECT * FROM warns WHERE chat_id = ? AND user_id = ? AND active = 1 AND (expires_at IS NULL OR expires_at > ?)",
        (chat_id, user_id, now),
    )
    rows = await cursor.fetchall()
    return [WarnEntry.from_row(r) for r in rows]


async def count_active_warns(db: aiosqlite.Connection, chat_id: int, user_id: int) -> int:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor = await db.execute(
        "SELECT COUNT(*) FROM warns WHERE chat_id = ? AND user_id = ? AND active = 1 AND (expires_at IS NULL OR expires_at > ?)",
        (chat_id, user_id, now),
    )
    row = await cursor.fetchone()
    return row[0] if row else 0


async def remove_warn(db: aiosqlite.Connection, warn_id: int) -> bool:
    cursor = await db.execute(
        "UPDATE warns SET active = 0 WHERE id = ? AND active = 1", (warn_id,)
    )
    await db.commit()
    return cursor.rowcount > 0


async def remove_warns_for_user(db: aiosqlite.Connection, chat_id: int, user_id: int) -> int:
    cursor = await db.execute(
        "UPDATE warns SET active = 0 WHERE chat_id = ? AND user_id = ? AND active = 1",
        (chat_id, user_id),
    )
    await db.commit()
    return cursor.rowcount


async def add_mute(db: aiosqlite.Connection, chat_id: int, user_id: int, admin_id: int,
                   reason: Optional[str] = None, expires_at: Optional[str] = None):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await db.execute(
        "INSERT INTO mutes (chat_id, user_id, admin_id, reason, expires_at, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (chat_id, user_id, admin_id, reason, expires_at, now),
    )
    await db.commit()


async def remove_mute(db: aiosqlite.Connection, chat_id: int, user_id: int) -> bool:
    cursor = await db.execute(
        "DELETE FROM mutes WHERE chat_id = ? AND user_id = ?", (chat_id, user_id)
    )
    await db.commit()
    return cursor.rowcount > 0


async def get_karma(db: aiosqlite.Connection, user_id: int) -> int:
    cursor = await db.execute(
        "SELECT karma FROM user_profiles WHERE user_id = ?", (user_id,)
    )
    row = await cursor.fetchone()
    return row[0] if row else 0


async def change_karma(db: aiosqlite.Connection, chat_id: int, from_id: int, to_id: int, delta: int) -> int:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await db.execute(
        "INSERT INTO karma_log (chat_id, from_id, to_id, delta, created_at) VALUES (?, ?, ?, ?, ?)",
        (chat_id, from_id, to_id, delta, now),
    )
    await db.execute(
        "INSERT INTO user_profiles (user_id, karma) VALUES (?, ?) ON CONFLICT(user_id) DO UPDATE SET karma = karma + ?",
        (to_id, delta, delta),
    )
    await db.commit()
    return await get_karma(db, to_id)


async def get_coins(db: aiosqlite.Connection, user_id: int) -> int:
    cursor = await db.execute(
        "SELECT balance FROM user_coins WHERE user_id = ?", (user_id,)
    )
    row = await cursor.fetchone()
    return row[0] if row else 0


async def change_coins(db: aiosqlite.Connection, user_id: int, delta: int) -> int:
    await db.execute(
        "INSERT INTO user_coins (user_id, balance) VALUES (?, ?) ON CONFLICT(user_id) DO UPDATE SET balance = balance + ?",
        (user_id, delta, delta),
    )
    await db.commit()
    return await get_coins(db, user_id)


async def get_clan_by_owner(db: aiosqlite.Connection, chat_id: int, owner_id: int):
    cursor = await db.execute(
        "SELECT * FROM clans WHERE chat_id = ? AND owner_id = ?", (chat_id, owner_id)
    )
    row = await cursor.fetchone()
    return Clan.from_row(row) if row else None


async def get_clan_by_member(db: aiosqlite.Connection, chat_id: int, user_id: int):
    cursor = await db.execute(
        "SELECT cm.clan_id FROM clan_members cm JOIN clans c ON c.id = cm.clan_id WHERE c.chat_id = ? AND cm.user_id = ?",
        (chat_id, user_id),
    )
    row = await cursor.fetchone()
    if not row:
        return None
    clan_id = row[0]
    cursor2 = await db.execute("SELECT * FROM clans WHERE id = ?", (clan_id,))
    clan_row = await cursor2.fetchone()
    cursor3 = await db.execute(
        "SELECT * FROM clan_members WHERE clan_id = ? AND user_id = ?", (clan_id, user_id)
    )
    member_row = await cursor3.fetchone()
    if clan_row and member_row:
        return (Clan.from_row(clan_row), ClanMember.from_row(member_row))
    return None


async def create_clan(db: aiosqlite.Connection, chat_id: int, name: str, owner_id: int) -> int:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor = await db.execute(
        "INSERT INTO clans (chat_id, name, owner_id, balance, level, created_at) VALUES (?, ?, ?, 0, 1, ?)",
        (chat_id, name, owner_id, now),
    )
    clan_id = cursor.lastrowid
    await db.execute(
        "INSERT INTO clan_members (clan_id, user_id, role, joined_at) VALUES (?, ?, 'owner', ?)",
        (clan_id, owner_id, now),
    )
    await db.commit()
    return clan_id


async def join_clan(db: aiosqlite.Connection, clan_id: int, user_id: int):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await db.execute(
        "INSERT OR REPLACE INTO clan_members (clan_id, user_id, role, joined_at) VALUES (?, ?, 'member', ?)",
        (clan_id, user_id, now),
    )
    await db.commit()


async def leave_clan(db: aiosqlite.Connection, user_id: int) -> bool:
    cursor = await db.execute(
        "DELETE FROM clan_members WHERE user_id = ?", (user_id,)
    )
    await db.commit()
    return cursor.rowcount > 0


async def get_clan_members(db: aiosqlite.Connection, clan_id: int):
    cursor = await db.execute(
        "SELECT * FROM clan_members WHERE clan_id = ?", (clan_id,)
    )
    rows = await cursor.fetchall()
    return [ClanMember.from_row(r) for r in rows]


async def check_antiraid(db: aiosqlite.Connection, chat_id: int, user_id: int, limit: int, window_secs: int) -> bool:
    window_start = (datetime.now() - timedelta(seconds=window_secs)).strftime("%Y-%m-%d %H:%M:%S")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await db.execute(
        "INSERT INTO antiraid_log (chat_id, user_id, joined_at) VALUES (?, ?, ?)",
        (chat_id, user_id, now),
    )
    await db.commit()
    cursor = await db.execute(
        "SELECT COUNT(DISTINCT user_id) FROM antiraid_log WHERE chat_id = ? AND joined_at > ?",
        (chat_id, window_start),
    )
    row = await cursor.fetchone()
    return (row[0] if row else 0) > limit


async def get_rp_actions(db: aiosqlite.Connection):
    cursor = await db.execute(
        "SELECT name, enabled FROM rp_actions WHERE enabled = 1"
    )
    return await cursor.fetchall()


async def get_relationship(db: aiosqlite.Connection, chat_id: int, user1: int, user2: int):
    cursor = await db.execute(
        "SELECT rel_type, level FROM relationships WHERE chat_id = ? AND ((user1_id = ? AND user2_id = ?) OR (user1_id = ? AND user2_id = ?))",
        (chat_id, user1, user2, user2, user1),
    )
    return await cursor.fetchone()


async def set_relationship(db: aiosqlite.Connection, chat_id: int, user1: int, user2: int, rel_type: str):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await db.execute(
        "INSERT OR REPLACE INTO relationships (chat_id, user1_id, user2_id, rel_type, level, created_at) VALUES (?, ?, ?, ?, 1, ?)",
        (chat_id, user1, user2, rel_type, now),
    )
    await db.commit()


async def get_marriage(db: aiosqlite.Connection, chat_id: int, user_id: int):
    cursor = await db.execute(
        "SELECT user1_id, user2_id FROM marriages WHERE chat_id = ? AND (user1_id = ? OR user2_id = ?) AND divorced = 0",
        (chat_id, user_id, user_id),
    )
    return await cursor.fetchone()


async def marry(db: aiosqlite.Connection, chat_id: int, user1: int, user2: int):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await db.execute(
        "INSERT INTO marriages (chat_id, user1_id, user2_id, married_at, divorced) VALUES (?, ?, ?, ?, 0)",
        (chat_id, user1, user2, now),
    )
    await set_relationship(db, chat_id, user1, user2, "супруги")
    await set_relationship(db, chat_id, user2, user1, "супруги")
    await db.commit()


async def divorce(db: aiosqlite.Connection, chat_id: int, user_id: int) -> bool:
    marriage = await get_marriage(db, chat_id, user_id)
    if marriage:
        u1, u2 = marriage
        await db.execute(
            "UPDATE marriages SET divorced = 1 WHERE chat_id = ? AND user1_id = ? AND user2_id = ? AND divorced = 0",
            (chat_id, u1, u2),
        )
        await db.execute(
            "DELETE FROM relationships WHERE chat_id = ? AND rel_type = 'супруги' AND ((user1_id = ? AND user2_id = ?) OR (user1_id = ? AND user2_id = ?))",
            (chat_id, u1, u2, u2, u1),
        )
        await db.commit()
        return True
    return False


async def get_top_karma(db: aiosqlite.Connection, limit: int = 10):
    cursor = await db.execute(
        "SELECT user_id, karma FROM user_profiles ORDER BY karma DESC LIMIT ?",
        (limit,),
    )
    return await cursor.fetchall()


async def get_top_coins(db: aiosqlite.Connection, limit: int = 10):
    cursor = await db.execute(
        "SELECT user_id, balance FROM user_coins ORDER BY balance DESC LIMIT ?",
        (limit,),
    )
    return await cursor.fetchall()


async def get_clan_name(db: aiosqlite.Connection, clan_id: int) -> str:
    cursor = await db.execute(
        "SELECT name FROM clans WHERE id = ?", (clan_id,)
    )
    row = await cursor.fetchone()
    return row[0] if row else ""
