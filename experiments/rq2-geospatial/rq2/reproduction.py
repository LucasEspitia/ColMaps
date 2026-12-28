"""Shared descriptive statistics and append-only run directories."""
import json
import math
from statistics import mean, median, quantiles, stdev
from uuid import uuid4

from .config import RESULTS
from .runner import timestamp


def allocate(kind, root=RESULTS):
    directory = root / kind / (timestamp()[:19].replace(":", "") + "_" + uuid4().hex[:10])
    directory.mkdir(parents=True, exist_ok=False)
    return directory


def emit(directory, filename, value):
    with (directory / filename).open("x", encoding="utf-8", newline="\n") as out:
        if isinstance(value, str):
            out.write(value.rstrip() + "\n")
        else:
            json.dump(value, out, indent=2, allow_nan=False)
            out.write("\n")


RULE = ("Inclusive quartiles, flags outside [Q1 - 1.5 IQR, Q3 + 1.5 IQR] "
        "for n >= 4. All flagged observations are retained.")


def describe(observations):
    """Pairs of (observation identifier, value), following f6c473b."""
    pairs = list(observations)
    values = [v for _, v in pairs]
    if not values or not all(math.isfinite(v) and v >= 0 for v in values):
        raise ValueError("Expected finite, non-negative observations")
    q1, _, q3 = quantiles(values, n=4, method="inclusive") if len(values) > 1 else [None]*3
    iqr = q3 - q1 if q1 is not None else None
    return dict(n=len(values), mean=mean(values), median=median(values),
                sample_sd=stdev(values) if len(values) > 1 else None,
                q1=q1, q3=q3, iqr=iqr, minimum=min(values), maximum=max(values),
                outliers=[i for i, v in pairs if len(values) >= 4 and
                          not q1 - 1.5*iqr <= v <= q3 + 1.5*iqr])
