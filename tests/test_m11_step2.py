import asyncio

from app.agent.controller import LangChainController


async def main() -> None:
    ctrl = LangChainController()
    sender = "m11_step2_test"
    ctrl.conv_store.clear(sender)

    quoted = (
        "*MobilelinkDB* (dbo.mtdpdr) - 1 row(s) (1812ms)\n"
        "• Product Name: Customer Assistance Fee | Product SKU: CAFEE | TotalQuantity: 33,749.00"
    )
    res = await ctrl.run(
        sender_id=sender,
        user_text="In dollar amount ?",
        quoted_text=quoted,
    )
    print(f"[{res.mode.upper()}] Q: In dollar amount ? (quoting CAFEE)")
    print(res.text)

    low = res.text.lower()
    for bad in ("too vague", "incomplete", "without specifying", "lacks context"):
        assert bad not in low, f"FAIL: quoted context ignored ({bad!r})"

    assert "restricted data" not in low, "FAIL: misleading 'restricted data' footer!"

    if res.mode not in ("inline", "evidence"):
        assert any(
            k in low for k in ("mtdpdr", "pdr", "cafee", "cost", "revenue", "sales")
        ), "FAIL: abstained without referencing the quoted table/product/metric!"

    print("\n[PASS] Quoted-reply context resolved cleanly (no vague/incomplete false pass)")


if __name__ == "__main__":
    asyncio.run(main())
