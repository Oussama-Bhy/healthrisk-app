"""Patient history for the no-show model, computed from the appointments stored in the database.

Pure Python (no Django import) so it can be tested alone. It applies the SAME rules as `data.add_history` used to train
the model, so the score a patient gets at booking is computed like the training data was:

- prev_appts / prev_noshows: appointments whose day has already passed AND whose outcome is known (venu / absent);
- pending_other: other appointments already booked and still to come.

Cancelled appointments and past appointments with no recorded outcome count for nothing.
"""
RESOLVED = ("attended", "missed")
OPEN = ("booked", "confirmed")


def history_counts(appointments, today, exclude_id=None) -> dict:
    """`appointments`: iterable of dicts with `id`, `date` (a date) and `status`. Returns the three model inputs."""
    prev = missed = pending = 0
    for a in appointments:
        if exclude_id is not None and a["id"] == exclude_id:
            continue
        if a["status"] in RESOLVED and a["date"] < today:
            prev += 1
            missed += a["status"] == "missed"
        elif a["status"] in OPEN and a["date"] >= today:
            pending += 1
    return {"prev_appts": prev, "prev_noshows": missed, "pending_other": pending}
