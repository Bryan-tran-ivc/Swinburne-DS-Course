"""The server's own payment history for one account, card or customer.

Three datasets (Xente, Sparkov, BankSim) have history features: the mean of the entity's earlier amounts, the
seconds since its previous payment, and how many payments and how much money it had in a trailing window. A
user cannot know these, so when a request names an ``entity_id`` the server computes them from the payments
this app has already scored and saved for the same dataset and entity (history source
``server``). The definitions follow Assignment 2's ``preprocess_data/data_loaders.py``: only *earlier* payments
count, and the window is 7 days for BankSim and 1 day for the other two.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Iterable

from app import db
from app.services import feature_builder

# Trailing window length per dataset (the same as the window in the history column names, e.g. "1D").
WINDOW_DAYS = {"xente": 1, "sparkov": 1, "banksim": 7}


def has_history(dataset: str) -> bool:
    """True when the dataset has history features at all."""
    return dataset in feature_builder.HISTORY


def server_history(dataset: str, entity_id: str | None, now: datetime) -> dict[str, float | None] | None:
    """Return the history of an entity under the dataset's history field names, or None.

    None means "the server knows nothing": the dataset has no history, no entity was given, or the app has not
    saved an earlier payment for that entity. ``now`` is the time of the payment being scored, so the window
    ends there. Example for Xente: ``{"acct_prev_mean_amt": 900.0, "acct_secs_since_prev": 60.0,
    "acct_count_1D": 3.0, "acct_amt_sum_1D": 2700.0}``.
    """
    if not has_history(dataset) or not entity_id:
        return None
    window_start = (now - timedelta(days=WINDOW_DAYS[dataset])).strftime(db.TIME_FORMAT)
    return history_from_stats(dataset, db.entity_stats(dataset, entity_id, window_start), now)


def history_from_stats(dataset: str, stats: dict[str, Any], now: datetime) -> dict[str, float | None] | None:
    """Turn the saved-payment summary of one entity (``db.entity_stats``) into history values, or None if empty.

    Split out of ``server_history`` so that a batch, which keeps the summaries in memory, derives its history
    with exactly the same arithmetic as a single payment.
    """
    if stats["count"] == 0:
        return None

    mean_name, secs_name, count_name, sum_name = feature_builder.history_fields(dataset)
    mean = stats["total"] / stats["count"]
    seconds = max((now - db.parse_time(stats["last_at"])).total_seconds(), 0.0)
    return {
        # Training replaced a mean of exactly 0 by "missing" (it would make the amount ratio meaningless).
        mean_name: mean if mean > 0 else None,
        secs_name: seconds,
        count_name: float(stats["window_count"]),
        sum_name: float(stats["window_total"]),
    }


class RunningHistory:
    """The entities' history while a batch is scored, as if its rows had been scored and saved one by one.

    A single payment reads its history from the database. In a batch, row 5 must also see rows 1 to 4 of the
    same file, but those are not saved yet (all rows are saved together at the end). So the summary of each
    entity is read from the database once, when the batch starts, and then kept up to date in memory: after each
    row, ``record`` adds that row's amount, exactly the way saving the row would change the summary.

    All rows of a batch share one ``now``, so a row saved earlier in the batch is "0 seconds ago" for the next one.
    """

    def __init__(self, dataset: str, entity_ids: Iterable[str], now: datetime):
        """Read the saved-payment summary of each entity once; ``now`` is the shared time of every row of the batch."""
        self.dataset = dataset
        self.now = now
        window_start = (now - timedelta(days=WINDOW_DAYS[dataset])).strftime(db.TIME_FORMAT)
        self._stats = db.entity_stats_many(dataset, list(entity_ids), window_start)

    def history_for(self, entity_id: str) -> dict[str, float | None] | None:
        """The history the next row of this entity sees (None when the app knows no earlier payment of it)."""
        return history_from_stats(self.dataset, self._stats[entity_id], self.now)

    def record(self, entity_id: str, amount: float | None) -> None:
        """Count a scored row of this entity. Rows without an amount are ignored, as ``entity_stats`` ignores them."""
        if amount is None or amount != amount:      # None or NaN is stored as NULL, which the SQL skips
            return
        stats = self._stats[entity_id]
        stats["count"] += 1
        stats["total"] += abs(amount)
        stats["last_at"] = self.now.strftime(db.TIME_FORMAT)
        stats["window_count"] += 1                  # created_at == now is always inside the window
        stats["window_total"] += abs(amount)
