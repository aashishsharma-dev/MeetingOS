"""Compare alternative forecast policies without opening the user's workspace."""

from .forecast import ForecastPolicy
from .recommendations import practice


def main():
    first = practice()
    ev = first.forecast.evidence[0]
    print(f"1. Practice only · {first.account} · {first.deal.name} · {first.deal.id}")
    print(f"2. {ev.speaker} · L{ev.line} · {ev.excerpt}")
    print(f"3. CRM {first.deal.close_date} → signing {ev.value} · {first.forecast.days} days later")
    print("4. Keep the transcript fixed and vary the business rule")
    for label, policy in [
        ("Unknown milestone", ForecastPolicy()),
        ("Purchase order", ForecastPolicy(milestone="purchase_order")),
        ("Signing, finality unverified", ForecastPolicy(milestone="signing")),
        ("Final signing, all conditions clear", ForecastPolicy(milestone="signing", final=True)),
    ]:
        forecast = practice(policy).forecast
        print(f"   {label} → {forecast.status} · {forecast.reason}")
        if forecast.proposal:
            print("5. Proposed change for human review")
            print(forecast.proposal.model_dump_json(indent=2))
    print("No CRM changes, approvals or tasks were saved.")


if __name__ == "__main__":
    main()
