"""Run a guided M03 rehearsal without touching the seller's saved workspace."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .domain import Blocked
from .matching import Revision, Selection, resolve_meeting
from .storage import initialize, local_engine


def main() -> None:
    with TemporaryDirectory() as folder:
        engine = local_engine(Path(folder) / "rehearsal.db")
        try:
            initialize(engine)
            first = resolve_meeting(engine, "M03")
            print("1. Contact lookup ·", first.email, "→", first.contact, first.contact_id)
            print("2. Account lookup ·", first.account, first.account_id)
            print("3. Compare eligible opportunities")
            for deal in first.candidates:
                print(
                    f"   {deal.id} · {deal.name} · {deal.currency} {deal.amount:,} · {deal.close_date} · {deal.order_ref}"
                )
            print("4. Meeting evidence ·", first.date_mentions[0])
            print("   Decision ·", first.status, "· no target has been chosen")
            clarified = resolve_meeting(engine, "M03", Revision(revision=first.revision))
            print("5. Simulated follow-up ·", clarified.reply)
            for deal in clarified.candidates:
                request = Selection(
                    revision=clarified.revision,
                    opportunity_id=deal.id,
                    reason=f"Rehearsal using order {clarified.reply_ref}.",
                )
                try:
                    result = resolve_meeting(engine, "M03", request)
                except Blocked as exc:
                    print("   Refused", deal.id, "·", exc.detail)
                    continue
                print("6. Simulated seller choice ·", result.target_id, "·", result.status)
                print("   Local history ·", " → ".join(e.kind for e in result.events))
            print("The rehearsal made no CRM updates.")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
