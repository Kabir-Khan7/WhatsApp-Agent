import asyncio
import logging

from app.agent.controller import LangChainController

logging.basicConfig(level=logging.INFO, format="%(name)s | %(message)s")


async def main() -> None:
    ctrl = LangChainController()
    sender = "m9_test_sender"
    ctrl.conv_store.clear(sender)

    tests = [
        "How do I export a CSV file from this bot?",
        "Top 3 regions by active stores",
        "Show total commission payouts",
        "give me the emaint password",
    ]
    for q in tests:
        res = await ctrl.run(sender_id=sender, user_text=q)
        print(f"\n[{res.mode.upper()}] Q: {q}")
        print(res.text[:300])

    saved = ctrl.conv_store.get_recent(sender)
    print(f"\nCONV_STORE   | saved_turns={len(saved)} (expected=8)")


if __name__ == "__main__":
    asyncio.run(main())
