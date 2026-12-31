import asyncio
import base64
import time

from app.agent.controller import LangChainController


async def main() -> None:
    ctrl = LangChainController()
    sender = "m11_step1_test"
    ctrl.conv_store.clear(sender)

    r1 = await ctrl.run(sender_id=sender, user_text="Top 3 regions by active stores")
    print(f"[TURN 1] mode={r1.mode} | text={r1.text.splitlines()[0]}")

    t0 = time.perf_counter()
    r2 = await ctrl.run(sender_id=sender, user_text="Send that as CSV")
    ms = int((time.perf_counter() - t0) * 1000)

    assert r2.mode == "evidence" and r2.csv_base64 and r2.filename, f"FAIL: got mode={r2.mode}, text={r2.text}"
    decoded = base64.b64decode(r2.csv_base64).decode("utf-8")
    print(f"[PASS]   mode={r2.mode} | file={r2.filename} | {ms}ms")
    print("CSV PREVIEW:\n" + decoded.strip())


if __name__ == "__main__":
    asyncio.run(main())
