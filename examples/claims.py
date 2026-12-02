"""Tiny healthcare-billing style helpers (relevant to revenue cycle work)."""


def patient_responsibility(allowed_amount, deductible_remaining, coinsurance_rate):
    """Compute what a patient owes for a claim.

    The patient first pays any remaining deductible (up to the allowed amount).
    Of the amount left after the deductible, the patient pays coinsurance_rate
    (0.0-1.0). Return the total patient responsibility rounded to 2 decimals.
    Raise ValueError for negative amounts or a rate outside 0-1.
    """
    if allowed_amount < 0 or deductible_remaining < 0:
        raise ValueError("amounts must be non-negative")
    if not 0 <= coinsurance_rate <= 1:
        raise ValueError("coinsurance_rate must be between 0 and 1")
    deductible_part = min(allowed_amount, deductible_remaining)
    remainder = allowed_amount - deductible_part
    return round(deductible_part + remainder * coinsurance_rate, 2)


def is_timely_filing(days_since_service, limit_days=90):
    """Return True if a claim is filed within the payer's timely filing limit.
    A claim filed exactly on the limit day is still timely."""
    return days_since_service <= limit_days


def denial_rate(denied_claims, total_claims):
    """Return the denial rate as a percentage rounded to 1 decimal.
    Return 0.0 if total_claims is 0."""
    if total_claims == 0:
        return 0.0
    return round(denied_claims / total_claims * 100, 1)
