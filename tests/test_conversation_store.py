import tempfile
import time
from pathlib import Path

from app.db.conversation_store import ConversationStore


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "test_conv.db"
        store = ConversationStore(db_path=db, ttl_seconds=1)
        store.add_turn("u1", "user", "Active stores by region")
        store.add_turn("u1", "assistant", "South Central: 73, Mid-Atlantic: 41")
        turns = store.get_recent("u1")
        assert len(turns) == 2, f"Expected 2 turns, got {len(turns)}"
        print(f"[PASS] Read recent turns | count={len(turns)}")
        print(store.format_context("u1"))

        time.sleep(1.2)
        expired = store.get_recent("u1")
        assert len(expired) == 0, f"Expected 0 expired turns, got {len(expired)}"
        print("[PASS] TTL expiry pruned stale turns")

        # Persistence across new instance
        store2 = ConversationStore(db_path=db, ttl_seconds=60)
        store2.add_turn("u2", "user", "Total rebate in MTDVRR")
        store3 = ConversationStore(db_path=db, ttl_seconds=60)
        persisted = store3.get_recent("u2")
        assert len(persisted) == 1
        print("[PASS] Persists across restarts")


if __name__ == "__main__":
    main()
