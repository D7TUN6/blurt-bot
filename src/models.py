from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ChatSettings:
    chat_id: int = 0
    lang: str = "ru"
    welcome_enabled: bool = True
    welcome_text: Optional[str] = None
    farewell_enabled: bool = False
    farewell_text: Optional[str] = None
    rp_enabled: bool = False
    antiraid_enabled: bool = False
    antiraid_limit: int = 5
    antiraid_window: int = 60
    min_reg_days: int = 0
    warn_limit: int = 3
    warn_period_days: int = 30
    warn_action: str = "ban"
    filters_links: bool = False
    filters_invites: bool = False
    filters_bots: bool = False
    autokick_days: int = 0
    rules: Optional[str] = None

    @classmethod
    def from_row(cls, row) -> "ChatSettings":
        return cls(
            chat_id=row[0],
            lang=row[1],
            welcome_enabled=bool(row[2]),
            welcome_text=row[3],
            farewell_enabled=bool(row[4]),
            farewell_text=row[5],
            rp_enabled=bool(row[6]),
            antiraid_enabled=bool(row[7]),
            antiraid_limit=row[8],
            antiraid_window=row[9],
            min_reg_days=row[10],
            warn_limit=row[11],
            warn_period_days=row[12],
            warn_action=row[13],
            filters_links=bool(row[14]),
            filters_invites=bool(row[15]),
            filters_bots=bool(row[16]),
            autokick_days=row[17],
            rules=row[18] if len(row) > 18 else None,
        )


@dataclass
class ModLogEntry:
    id: int = 0
    chat_id: int = 0
    action: str = ""
    target_id: int = 0
    target_name: str = ""
    admin_id: int = 0
    admin_name: str = ""
    reason: Optional[str] = None
    duration: Optional[int] = None
    created_at: str = ""

    @classmethod
    def from_row(cls, row) -> "ModLogEntry":
        return cls(
            id=row[0],
            chat_id=row[1],
            action=row[2],
            target_id=row[3],
            target_name=row[4],
            admin_id=row[5],
            admin_name=row[6],
            reason=row[7],
            duration=row[8],
            created_at=row[9],
        )


@dataclass
class WarnEntry:
    id: int = 0
    chat_id: int = 0
    user_id: int = 0
    admin_id: int = 0
    reason: Optional[str] = None
    active: bool = True
    created_at: str = ""
    expires_at: Optional[str] = None

    @classmethod
    def from_row(cls, row) -> "WarnEntry":
        return cls(
            id=row[0],
            chat_id=row[1],
            user_id=row[2],
            admin_id=row[3],
            reason=row[4],
            active=bool(row[5]),
            created_at=row[6],
            expires_at=row[7],
        )


@dataclass
class Clan:
    id: int = 0
    chat_id: int = 0
    name: str = ""
    owner_id: int = 0
    balance: int = 0
    level: int = 1
    created_at: str = ""

    @classmethod
    def from_row(cls, row) -> "Clan":
        return cls(
            id=row[0],
            chat_id=row[1],
            name=row[2],
            owner_id=row[3],
            balance=row[4],
            level=row[5],
            created_at=row[6],
        )


@dataclass
class ClanMember:
    clan_id: int = 0
    user_id: int = 0
    role: str = "member"
    joined_at: str = ""

    @classmethod
    def from_row(cls, row) -> "ClanMember":
        return cls(
            clan_id=row[0],
            user_id=row[1],
            role=row[2],
            joined_at=row[3],
        )


@dataclass
class AccessCheck:
    allowed: bool = False
    reason: Optional[str] = None
