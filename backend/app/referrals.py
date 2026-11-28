from __future__ import annotations

import secrets
import sqlite3
import string
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request

from . import storage
from .auth_api import current_user, _csrf_check

router = APIRouter(prefix="/api/referrals", tags=["referrals"])
REWARD_DAYS = 2
MAX_CLAIM_DAYS = 30


def ensure_referral_code(db: sqlite3.Connection, user_id: str) -> str:
    row = db.execute("SELECT referral_code FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Account not found.")
    if row["referral_code"]:
        return str(row["referral_code"])
    for _ in range(10):
        code = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(8))
        try:
            db.execute("UPDATE users SET referral_code=? WHERE id=? AND referral_code IS NULL", (code, user_id))
            db.commit()
            return code
        except sqlite3.IntegrityError:
            continue
    raise HTTPException(503, "Could not create a referral code. Please retry.")


def attach_referral(db: sqlite3.Connection, referred_user_id: str, code: str | None) -> None:
    """Attach one referral at signup. Qualification waits for email verification."""
    if not code:
        return
    normalized = code.strip().upper()
    if len(normalized) != 8:
        return
    referrer = db.execute(
        "SELECT id,email_verified_at,is_active FROM users WHERE referral_code=?",
        (normalized,),
    ).fetchone()
    if not referrer or referrer["id"] == referred_user_id or not referrer["email_verified_at"] or not referrer["is_active"]:
        return
    db.execute(
        "INSERT OR IGNORE INTO referrals(id,referrer_id,referred_user_id,status) VALUES(?,?,?,'pending')",
        (str(uuid.uuid4()), referrer["id"], referred_user_id),
    )
    db.commit()


def qualify_referral(db: sqlite3.Connection, referred_user_id: str) -> None:
    """Award exactly once after the referred account verifies its email."""
    db.execute("BEGIN IMMEDIATE")
    referral = db.execute(
        "SELECT id,referrer_id FROM referrals WHERE referred_user_id=? AND status='pending'",
        (referred_user_id,),
    ).fetchone()
    if referral:
        now = int(time.time())
        db.execute(
            "UPDATE referrals SET status='qualified',qualified_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'",
            (referral["id"],),
        )
        inserted = db.execute(
            "INSERT OR IGNORE INTO referral_rewards(id,referral_id,referrer_id,days) VALUES(?,?,?,?)",
            (str(uuid.uuid4()), referral["id"], referral["referrer_id"], REWARD_DAYS),
        )
        if inserted.rowcount == 1:
            db.execute(
                "INSERT OR IGNORE INTO referral_wallets(user_id) VALUES(?)",
                (referral["referrer_id"],),
            )
            db.execute(
                "UPDATE referral_wallets SET available_days=available_days+? WHERE user_id=?",
                (REWARD_DAYS, referral["referrer_id"]),
            )
    db.commit()


@router.get("/me")
def referral_summary(user=Depends(current_user)):
    with storage.connect() as db:
        code = ensure_referral_code(db, user.id)
        db.execute("INSERT OR IGNORE INTO referral_wallets(user_id) VALUES(?)", (user.id,))
        wallet = db.execute(
            "SELECT available_days,claimed_days FROM referral_wallets WHERE user_id=?",
            (user.id,),
        ).fetchone()
        counts = db.execute(
            "SELECT COUNT(*) AS total, SUM(CASE WHEN status='qualified' THEN 1 ELSE 0 END) AS qualified "
            "FROM referrals WHERE referrer_id=?",
            (user.id,),
        ).fetchone()
        subscription = db.execute(
            "SELECT subscription_expires_at FROM users WHERE id=?",
            (user.id,),
        ).fetchone()
    return {
        "referral_code": code,
        "referral_link_path": "/?ref=" + code,
        "total_referrals": int(counts["total"] or 0),
        "qualified_referrals": int(counts["qualified"] or 0),
        "available_days": int(wallet["available_days"]),
        "claimed_days": int(wallet["claimed_days"]),
        "claim_limit_days": MAX_CLAIM_DAYS,
        "remaining_claim_days": max(0, MAX_CLAIM_DAYS - int(wallet["claimed_days"])),
        "subscription_expires_at": subscription["subscription_expires_at"],
    }


@router.post("/claim")
def claim_referral_days(request: Request, user=Depends(current_user)):
    _csrf_check(request)
    db = storage.connect()
    try:
        db.execute("BEGIN IMMEDIATE")
        wallet = db.execute(
            "SELECT available_days,claimed_days FROM referral_wallets WHERE user_id=?",
            (user.id,),
        ).fetchone()
        if not wallet:
            db.rollback()
            raise HTTPException(409, "No referral rewards are available to claim.")
        remaining = MAX_CLAIM_DAYS - int(wallet["claimed_days"])
        claim_days = min(int(wallet["available_days"]), remaining)
        if claim_days <= 0:
            db.rollback()
            raise HTTPException(409, "You have reached the 30-day referral claim limit or have no rewards available.")
        now = int(time.time())
        account = db.execute(
            "SELECT subscription_expires_at FROM users WHERE id=?",
            (user.id,),
        ).fetchone()
        current_expiry = int(account["subscription_expires_at"] or 0)
        new_expiry = max(now, current_expiry) + claim_days * 86400
        db.execute(
            "UPDATE users SET subscription_expires_at=? WHERE id=?",
            (new_expiry, user.id),
        )
        db.execute(
            "UPDATE referral_wallets SET available_days=available_days-?, claimed_days=claimed_days+? WHERE user_id=?",
            (claim_days, claim_days, user.id),
        )
        db.commit()
    finally:
        db.close()
    return {
        "claimed_days": claim_days,
        "subscription_expires_at": new_expiry,
        "message": f"{claim_days} referral subscription day(s) added.",
    }
