import asyncio
import time

from app.agent.supervisor_graph import MisSupervisorGraph


HELP_TEXT = """
Commands:
  /role viewer   -> test as unknown/viewer (fail-closed)
  /role admin    -> test as your admin ID (183975377158373@lid)
  /quote <msg>   -> attach a simulated WhatsApp quote to your next question
  /quote last    -> quote the bot's previous reply on your next question
  /clear         -> clear conversation memory for current test user
  /exit          -> quit
""".strip()


async def main() -> None:
    sup = MisSupervisorGraph()
    role_mode = "viewer"
    pending_quote = ""
    last_bot_reply = ""

    def active_sender() -> str:
        return "183975377158373@lid" if role_mode == "admin" else "local_cli_viewer@lid"

    print("=== MIS Support Agent — Local Interactive Tester ===")
    print(HELP_TEXT)
    print(f"\nActive role: {role_mode} ({active_sender()})\n")

    while True:
        try:
            raw = input(f"[{role_mode}] You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not raw:
            continue
        low = raw.lower()
        if low in ("/exit", "exit", "quit"):
            break
        if low == "/help":
            print(HELP_TEXT)
            continue
        if low == "/role viewer":
            role_mode = "viewer"
            print(f"Switched to viewer ({active_sender()})")
            continue
        if low == "/role admin":
            role_mode = "admin"
            print(f"Switched to admin ({active_sender()})")
            continue
        if low == "/clear":
            sup.conv_store.clear(active_sender())
            pending_quote = ""
            print("Conversation memory cleared.")
            continue
        if low.startswith("/quote "):
            arg = raw[7:].strip()
            if arg.lower() == "last":
                pending_quote = last_bot_reply
                print(f"Queued quote (last reply): {pending_quote[:80]}...")
            else:
                pending_quote = arg
                print(f"Queued quote: {pending_quote[:80]}...")
            continue

        t0 = time.perf_counter()
        res = await sup.run(
            sender_id=active_sender(),
            user_text=raw,
            quoted_text=pending_quote,
        )
        ms = int((time.perf_counter() - t0) * 1000)
        pending_quote = ""
        last_bot_reply = res.get("text", "")

        print(
            f"\n[worker={res.get('worker_name')} | role={res.get('user_role')} "
            f"| mode={res.get('mode')} | {ms}ms]"
        )
        print(last_bot_reply)
        print()


if __name__ == "__main__":
    asyncio.run(main())
