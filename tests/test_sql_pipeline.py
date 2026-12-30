import asyncio

from app.sql.agent_tool import GuardedSqlPipeline

TESTS = [
    ("Active stores count by region", "viewer"),
    ("Top 5 regions by number of active stores", "viewer"),
    ("Total rebate sum in MTDVRR", "viewer"),
    ("Show total commission payouts", "viewer"),  # Should NOT touch lead-only tables
]


async def main() -> None:
    pipeline = GuardedSqlPipeline(max_rows=200, max_retries=1)
    for question, role in TESTS:
        out = await pipeline.ask(question, user_role=role)
        tag = "PASS" if out.ok else "SAFE_FAIL"
        print(f"\n[{tag}] role={role} | retries={out.retries_used} | {out.elapsed_ms}ms | Q: {question}")
        print(f"  SQL   : {out.sql}")
        print(f"  TABLES: {out.tables_used}")
        if out.ok:
            print(f"  ROWS({out.row_count}): {out.rows[:3]}")
        else:
            print(f"  ERROR : {out.error}")


if __name__ == "__main__":
    asyncio.run(main())
