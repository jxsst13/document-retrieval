"""Cut a list of passages into parts that fit a model's input limit."""
from __future__ import annotations

from math import ceil


def pack(passages, size, limit, most=None):
    """Neighbouring passages together, as few parts as fit, of about equal size, cut between sections where possible.

    size(passage) -> tokens it adds to a request; limit: tokens per request; most: passages per request.
    A single passage over the limit still gets a part of its own.
    """
    sizes = [size(p) for p in passages]
    if not passages:
        return []
    parts_needed = max(ceil(sum(sizes) / max(1, limit)), ceil(len(passages) / most) if most else 1)
    target = min(limit, 1.1 * sum(sizes) / parts_needed)
    count = min(most or len(passages), ceil(1.1 * len(passages) / parts_needed) if parts_needed > 1 else len(passages))
    parts, start = [], 0
    while start < len(passages):
        end, total = start, 0
        while end < len(passages) and (end == start or total + sizes[end] <= target and end - start < count):
            total += sizes[end]
            end += 1
        if end < len(passages) and passages[end].section_id == passages[end - 1].section_id:
            border = next((n for n in range(end - 1, start, -1) if passages[n].section_id != passages[n - 1].section_id), None)
            if border and sum(sizes[start:border]) >= total / 2:      # step back to a section border, unless that wastes half a part
                end = border
        parts.append(passages[start:end])
        start = end
    return parts
