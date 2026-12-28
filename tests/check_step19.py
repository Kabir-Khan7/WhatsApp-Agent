import asyncio
from app.core.pipeline import QueryPipeline
from app.db.session import init_db


async def main() -> None:
    await init_db()
    pipe = QueryPipeline()
    gid = "120363324864601726@g.us"
    sid = "183975377158373@lid"

    # 1. Missing param -> numbered options
    r1 = await pipe.process(message_id="s19_1", group_id=gid, sender_id=sid, raw_text="sales report", clean_text="sales report")
    print("--- 1. CLARIFY ---", r1.mode)
    print(r1.text)

    # 2. Reply "3" ("This week") -> 14 rows -> CSV evidence!
    r2 = await pipe.process(message_id="s19_2", group_id=gid, sender_id=sid, raw_text="3", clean_text="3")
    print("\n--- 2. EVIDENCE ---", r2.mode, r2.filename, bool(r2.csv_base64))
    print(r2.text)

    # 3. Unknown query -> human escalation
    r3 = await pipe.process(message_id="s19_3", group_id=gid, sender_id=sid, raw_text="reset my wifi", clean_text="reset my wifi")
    print("\n--- 3. ESCALATE ---", r3.mode)
    print(r3.text)


if __name__ == "__main__":
    asyncio.run(main())
