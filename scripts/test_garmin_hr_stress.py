
import json
from datetime import date

from app.services.garmin_service import GarminService


def main():
    service = GarminService()

    if not service.login():
        print("Garmin authentication failed")
        return

    dates = [
        date(2026, 11, 5),
        date(2026, 11, 6),
        date(2023, 2, 16),
    ]

    for target in dates:
        target_str = target.isoformat()

        print("\n" + "=" * 70)
        print(f"DATE: {target_str}")
        print("=" * 70)

        for name, method in (
            ("HEART RATE", "get_heart_rates"),
            ("STRESS", "get_stress_data"),
        ):
            print(f"\n--- {name} ---")

            try:
                function = getattr(service.api, method)
                result = function(target_str)

                print(json.dumps(
                    result,
                    ensure_ascii=False,
                    indent=2,
                    default=str,
                ))

            except Exception as exc:
                print(
                    f"ERROR: {type(exc).__name__}: {exc}"
                )


if __name__ == "__main__":
    main()
