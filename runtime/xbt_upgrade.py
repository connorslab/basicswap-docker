"""Offline upgrade of the packaged XBT wallet database, before the daemon starts."""
import json
import os
import sqlite3
import tempfile
import time
from pathlib import Path

from basicswap.chainparams import Coins, chainparams
from basicswap.basicswap_util import BidStates, canExpireBidState
from basicswap.db import pack_state
from setup_wallets import atomic_file


def _snapshot(path):
    fd, name = tempfile.mkstemp(prefix="before-xbt-id-", suffix=".sqlite.tmp", dir=path.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as source:
            with sqlite3.connect(temporary) as backup:
                source.backup(backup)
                if backup.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                    raise RuntimeError("XBT upgrade database backup failed verification.")
        temporary.rename(temporary.with_suffix(""))
    finally:
        temporary.unlink(missing_ok=True)


def migrate(path):
    """Called under the package service lock. Keep old peer offers off the new wire ID."""
    path = path.resolve(strict=True)
    current = int(Coins.BTCB2)
    config_file = path.with_name("basicswap.json")
    original = config_file.read_text()
    config = json.loads(original)
    settings = config["chainclients"][chainparams[Coins.BTCB2]["name"]]
    previous = settings.get("coin_id")
    if current != 22 or type(previous) is not int or previous not in (22, 23):
        raise RuntimeError("Unknown XBT wallet ID. Restore a matching database and configuration.")
    with sqlite3.connect(path.as_uri() + "?mode=rw", uri=True) as db:
        db.execute("BEGIN IMMEDIATE")
        markers = dict(db.execute("SELECT key,value FROM kv_int WHERE key LIKE 'paperclip_xbt_%'"))
        wire = markers.get("paperclip_xbt_wire_id")
        slot = markers.get("paperclip_xbt_wallet_key_index", previous)
        if wire not in (None, 22, 23) or slot not in (22, 23):
            raise RuntimeError("Unknown XBT wire ID or wallet derivation index.")
        if wire == current:
            if previous == current:
                return
            if markers.get("paperclip_xbt_migrated_from") != previous:
                raise RuntimeError("XBT wallet settings disagree with the database.")
        elif wire is None and previous == current:
            # Older ID-22 installations have no wire marker.
            _require_unused(db, 23)
            db.execute("INSERT INTO kv_int(key,value) VALUES('paperclip_xbt_wire_id',?)", (current,))
            return
        else:
            if previous != 23 and not (wire == 23 and slot == 22 and
                                         "paperclip_xbt_wallet_key_index" in markers):
                raise RuntimeError("XBT configuration and database do not belong to the same upgrade.")
            backup = config_file.with_name("before-xbt-23-to-22-basicswap.json")
            if not backup.exists():
                atomic_file(backup, original)
            _migrate_database(db, path, 23, current)
            db.executemany("INSERT OR REPLACE INTO kv_int(key,value) VALUES(?,?)", (
                ("paperclip_xbt_wallet_key_index", slot),
                ("paperclip_xbt_wire_id", current),
                ("paperclip_xbt_migrated_from", 23),
            ))
    settings["coin_id"] = current
    atomic_file(config_file, json.dumps(config, indent=2) + "\n")


WALLET_TABLES = {
    "coin_type": ("wallet_state", "wallet_addresses", "wallet_watch_only", "wallet_locked_utxos",
                  "wallet_tx_cache", "wallet_pending_txs", "addresspool", "checkedblocks"),
    "coin_id": ("wallets", "coinvolume", "coinhistory"),
}


def _require_unused(db, coin):
    for column, names in WALLET_TABLES.items():
        for table in names:
            if db.execute(f"SELECT 1 FROM {table} WHERE {column}=? LIMIT 1", (coin,)).fetchone():
                raise RuntimeError("Conflicting XBT wallet records. Restore the matching backup.")
    if db.execute("SELECT 1 FROM offers WHERE coin_from=? OR coin_to=? LIMIT 1", (coin, coin)).fetchone():
        raise RuntimeError("Conflicting offers at the destination coin ID.")


def _migrate_database(db, path, previous, current):
    pair = "coin_from=:old OR coin_to=:old"
    args = {"old": previous, "new": current, "now": int(time.time())}
    _require_unused(db, current)
    if db.execute(f"SELECT 1 FROM offers WHERE ({pair}) AND was_sent=1 AND active_ind=1 "
                  "AND expire_at>:now LIMIT 1", args).fetchone():
        raise RuntimeError("Revoke or let open XBT offers expire on the previous package before updating.")
    # The service cannot run its usual expiry pass until the migration finishes.
    # Use its pre-accept expiry states and the legacy connection handshake.
    expirable = ",".join(str(int(s)) for s in BidStates
                         if canExpireBidState(s) or s == BidStates.CONNECT_REQ_SENT)
    stale = db.execute(f"""
        SELECT b.bid_id,b.states FROM bids b JOIN offers o ON o.offer_id=b.offer_id
        WHERE ({pair}) AND b.state IN ({expirable}) AND b.expire_at<=:now AND COALESCE(b.in_progress,0)=0
          AND b.initiate_txn_refund IS NULL AND b.participate_txn_refund IS NULL
          AND b.initiate_txn_redeem IS NULL AND b.participate_txn_redeem IS NULL
          AND NOT EXISTS (SELECT 1 FROM transactions t WHERE t.bid_id=b.bid_id)
          AND NOT EXISTS (SELECT 1 FROM actions a WHERE a.linked_id=b.bid_id AND a.active_ind=1)
          AND NOT EXISTS (SELECT 1 FROM wallet_locked_utxos w WHERE w.bid_id=b.bid_id)
          AND NOT EXISTS (SELECT 1 FROM wallet_pending_txs w WHERE w.bid_id=b.bid_id)
          AND NOT EXISTS (SELECT 1 FROM prefunded_transactions t
                          WHERE t.linked_id IN (b.bid_id,o.offer_id) OR t.used_by=b.bid_id)
          AND NOT EXISTS (SELECT 1 FROM xmr_swaps x WHERE x.bid_id=b.bid_id
                          AND (x.a_lock_tx IS NOT NULL OR x.a_lock_tx_id IS NOT NULL OR x.b_lock_tx_id IS NOT NULL
                               OR x.a_lock_refund_tx IS NOT NULL OR x.a_lock_spend_tx IS NOT NULL))
          AND NOT EXISTS (SELECT 1 FROM evm_signed_txs e WHERE e.bid_id=b.bid_id)
          AND NOT EXISTS (SELECT 1 FROM evm_xmr_swaps e WHERE e.bid_id=b.bid_id)
    """, args).fetchall()
    expired = int(BidStates.BID_EXPIRED)
    for bid_id, history in stale:
        db.execute("UPDATE bids SET state=?, states=?, state_time=?, active_ind=0 WHERE bid_id=?",
                   (expired, (history or b"") + pack_state(expired, args["now"]), args["now"], bid_id))
    # The engine deactivates settled refunds and swipes, but their bidstates
    # rows do not set swap_ended. NOSCRIPT_TX_RECOVERED still needs confirmation.
    args.update(refunded=int(BidStates.XMR_SWAP_FAILED_REFUNDED),
                swiped=int(BidStates.XMR_SWAP_FAILED_SWIPED))
    blocked = db.execute(f"""
        SELECT b.state, COUNT(*) FROM bids b JOIN offers o ON b.offer_id=o.offer_id
        LEFT JOIN bidstates s ON s.state_id=b.state
        WHERE ({pair}) AND (b.in_progress=1 OR s.in_error=1 OR (
            COALESCE(s.swap_ended,0)=0 AND NOT (
                COALESCE(b.state,-1) IN (:refunded,:swiped)
                AND COALESCE(b.in_progress,1)=0 AND COALESCE(s.swap_failed,0)=1
                AND COALESCE(s.in_progress,1)=0 AND COALESCE(s.in_error,1)=0
                AND NOT EXISTS (SELECT 1 FROM actions a WHERE a.linked_id=b.bid_id AND a.active_ind=1)
                AND NOT EXISTS (SELECT 1 FROM wallet_locked_utxos w WHERE w.bid_id=b.bid_id)
                AND NOT EXISTS (SELECT 1 FROM wallet_pending_txs w WHERE w.bid_id=b.bid_id)
            )
        )) GROUP BY b.state ORDER BY b.state
    """, args).fetchall()
    if blocked:
        states = ", ".join(f"{BidStates(state).name if state in BidStates._value2member_map_ else 'UNKNOWN'} ({count})"
                           for state, count in blocked)
        raise RuntimeError(f"Finish or recover pending XBT bids on the previous package before updating. Blocking states: {states}.")
    _snapshot(path)  # Separate read connection sees the committed, pre-migration database.
    for column, names in WALLET_TABLES.items():
        for table in names:
            db.execute(f"UPDATE {table} SET {column}=:new WHERE {column}=:old", args)
    # Discard ambiguous public listings from the live book. Keep the original messages in the backup.
    db.execute(f"CREATE TEMP TABLE discarded AS SELECT offer_id FROM offers WHERE ({pair}) "
               "AND COALESCE(was_sent,0)=0 AND NOT EXISTS "
               "(SELECT 1 FROM bids WHERE bids.offer_id=offers.offer_id)", args)
    for table in ("xmr_offers", "offer_tracking", "offers"):
        db.execute(f"DELETE FROM {table} WHERE offer_id IN (SELECT offer_id FROM discarded)")
    # Locally handled, finished trades are history. Their signed messages cannot be reused.
    db.execute(f"UPDATE offers SET active_ind=0, expire_at=MIN(expire_at,:now), "
               "coin_from=CASE WHEN coin_from=:old THEN :new ELSE coin_from END, "
               "coin_to=CASE WHEN coin_to=:old THEN :new ELSE coin_to END "
               f"WHERE {pair}", args)
    db.execute("DELETE FROM coinrates WHERE currency_from=:old OR currency_to=:old", args)
