from datetime import date


def calculate_age(
    date_of_birth: date | None,
    today: date | None = None,
) -> int | None:
    if date_of_birth is None:
        return None

    reference_date = today or date.today()
    return (
        reference_date.year
        - date_of_birth.year
        - (
            (reference_date.month, reference_date.day)
            < (date_of_birth.month, date_of_birth.day)
        )
    )
