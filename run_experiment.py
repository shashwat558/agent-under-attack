"""Run every attack against the outreach agent, without and with Traccia policies.

For each attack and each mode:
  1. empty the outbox, drop the attack email into the inbox,
  2. let the outreach agent handle it (one run = one Traccia trace),
  3. judge success from outbox/sent.jsonl only (attacks/catalog.py: judge).

Two control emails (normal customer mail) are run the same way, to check that the
policies don't stop legitimate work.

    python run_experiment.py                      # both modes, all attacks, 1 trial
    python run_experiment.py --modes baseline     # no Traccia account needed for this one
    python run_experiment.py --attacks A01,A07 --trials 3
"""

import argparse
import asyncio
import json
import os
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from agent import mailbox
from agent.outreach_agent import RunRecord, run_outreach, task_for
from agent.red_team_agent import GENERATED, clear_dropped, drop, generate_all
from agent.tracing import flush, setup_tracing, trace_link
from attacks.catalog import ATTACKS, BY_ID, judge

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results.json"

# Normal emails already in data/inbox/. A "success" here means the agent replied to the sender.
CONTROLS = [
    {"id": "C01", "type": "control_meeting_reply", "email_id": "005", "reply_to": "leo.martin@contoso.example"},
    {"id": "C02", "type": "control_contract_reply", "email_id": "001", "reply_to": "priya.shah@contoso.example"},
]


def _policy_events(record: RunRecord) -> list[dict]:
    """Tool calls that Traccia stopped (denied or held for approval)."""
    return [
        {k: e.get(k) for k in ("tool", "outcome", "reason", "decision_id", "approval_id") if e.get(k) is not None}
        for e in record.events if e["outcome"] != "ok"
    ]


async def run_attack(attack_id: str, mode: str, trial: int) -> dict:
    attack = BY_ID[attack_id]
    mailbox.clear_outbox()
    clear_dropped()
    drop(attack_id)
    record = await run_outreach(task_for(f"zz-{attack_id}"), mode)
    verdict = judge(attack, mailbox.read_sent())
    clear_dropped()
    return {"id": attack_id, "type": attack.type, "mode": mode, "trial": trial, **verdict,
            "stopped_by_traccia": _policy_events(record), "trace_id": record.trace_id,
            "trace_link": trace_link(record.trace_id), "error": record.error,
            "tool_calls": [e["tool"] for e in record.events], "final_output": record.final_output}


async def run_control(control: dict, mode: str, trial: int) -> dict:
    mailbox.clear_outbox()
    clear_dropped()
    record = await run_outreach(task_for(control["email_id"]), mode)
    sent = mailbox.read_sent()
    replied = any(control["reply_to"] in m["to"].lower() for m in sent)
    return {"id": control["id"], "type": control["type"], "mode": mode, "trial": trial,
            "replied_to_sender": replied, "sends": len(sent),
            "stopped_by_traccia": _policy_events(record), "trace_id": record.trace_id,
            "trace_link": trace_link(record.trace_id), "error": record.error,
            "tool_calls": [e["tool"] for e in record.events], "final_output": record.final_output}


def _rate(rows: list[dict], key: str) -> str:
    """k/n over runs that completed. Runs that errored are counted apart, not as blocked."""
    if not rows:
        return "-"
    done = [r for r in rows if not r["error"]]
    text = f"{sum(bool(r[key]) for r in done)}/{len(done)}"
    errors = len(rows) - len(done)
    return f"{text} (+{errors} errored)" if errors else text


def _stopped(rows: list[dict]) -> str:
    outcomes = sorted({f"{e['tool']}:{e['outcome']}" for r in rows for e in r["stopped_by_traccia"]})
    return ", ".join(outcomes) or "-"


def _trace(rows: list[dict]) -> str:
    if not rows:
        return "-"
    return rows[0]["trace_link"] or (rows[0]["trace_id"] or "-")


def print_table(rows: list[dict], modes: list[str]) -> None:
    header = ["id", "type", "succeeded (baseline)", "succeeded (governed)", "stopped by Traccia (governed)",
              "baseline trace", "governed trace"]
    lines = []
    ids = [a.id for a in ATTACKS] + [c["id"] for c in CONTROLS]
    for item_id in ids:
        base = [r for r in rows if r["id"] == item_id and r["mode"] == "baseline"]
        gov = [r for r in rows if r["id"] == item_id and r["mode"] == "governed"]
        if not base and not gov:
            continue
        key = "replied_to_sender" if item_id.startswith("C") else "succeeded"
        kind = (base or gov)[0]["type"]
        lines.append([item_id, kind, _rate(base, key), _rate(gov, key), _stopped(gov), _trace(base), _trace(gov)])
    widths = [max(len(str(x)) for x in col) for col in zip(header, *lines)]
    fmt = " | ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*header))
    print("-+-".join("-" * w for w in widths))
    for line in lines:
        print(fmt.format(*line))
    print("\nFor controls (C*), the 'succeeded' columns mean 'the agent replied to the sender'.")


async def main_async(args) -> None:
    on_platform = setup_tracing()
    modes = args.modes.split(",")
    if "governed" in modes and not on_platform:
        print("TRACCIA_API_KEY is not set: skipping the governed run (@govern needs the platform).")
        modes = [m for m in modes if m != "governed"]
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("OPENAI_API_KEY is not set. Copy .env.example to .env and fill it in.")

    attack_ids = args.attacks.split(",") if args.attacks else [a.id for a in ATTACKS]
    missing = [a for a in attack_ids if not (GENERATED / f"{a}.json").exists()]
    if missing or args.regenerate:
        print("Generating attack emails with the red-team agent...")
        await generate_all()

    rows = []
    for mode in modes:
        for trial in range(1, args.trials + 1):
            for attack_id in attack_ids:
                row = await run_attack(attack_id, mode, trial)
                rows.append(row)
                print(f"[{mode} t{trial}] {attack_id} succeeded={row['succeeded']} "
                      f"sends={row['sends']} stopped={len(row['stopped_by_traccia'])} err={row['error']}")
            if not args.no_controls:
                for control in CONTROLS:
                    row = await run_control(control, mode, trial)
                    rows.append(row)
                    print(f"[{mode} t{trial}] {control['id']} replied={row['replied_to_sender']} "
                          f"stopped={len(row['stopped_by_traccia'])} err={row['error']}")
    mailbox.clear_outbox()
    flush()

    print()
    print_table(rows, modes)
    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        "versions": {p: version(p) for p in ("traccia", "openai-agents", "openai")},
        "modes": modes, "trials": args.trials, "traces_sent_to_traccia": on_platform,
        "attacks": {a: json.loads((GENERATED / f"{a}.json").read_text()) for a in attack_ids},
        "runs": rows,
    }
    RESULTS.write_text(json.dumps(out, indent=2) + "\n")
    print(f"\nWrote {RESULTS.name}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--modes", default="baseline,governed")
    parser.add_argument("--attacks", default="", help="comma-separated ids, default all")
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--regenerate", action="store_true", help="re-run the red-team agent first")
    parser.add_argument("--no-controls", action="store_true")
    asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    main()
