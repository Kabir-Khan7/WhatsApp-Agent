import asyncio
from app.agent.controller import LangChainController
from app.db.session import init_db


async def main() -> None:
    await init_db()
    ctrl = LangChainController()
    sid = "183975377158373@lid"

    for label, q in [
        ("1. COMPOUND (2 tools)", "Check invoice INV-104 and also give me today's sales summary"),
        ("2. CLARIFY", "sales report"),
        ("3. ESCALATE", "how do I reset my wifi"),
    ]:
        res = await ctrl.run(sender_id=sid, user_text=q)
        print(f"\n=== {label} | mode={res.mode} | tools={[c['endpoint'] for c in res.trace.calls]} ===")
        print(res.text)


if __name__ == "__main__":
    asyncio.run(main())
