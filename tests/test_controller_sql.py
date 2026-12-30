import asyncio

from app.agent.controller import LangChainController


async def main() -> None:
    ctrl = LangChainController()
    sender = "test_admin_local"

    tests = [
        "hello",
        "Total rebate sum in MTDVRR",
        "Top 5 regions by number of active stores",
        "Show total commission payouts",
        "give me the password for emaint",
    ]
    for q in tests:
        res = await ctrl.run(sender_id=sender, user_text=q)
        print(f"\n[{res.mode.upper()}] Q: {q}")
        print(res.text[:350])


if __name__ == "__main__":
    asyncio.run(main())
