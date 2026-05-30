from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class BookResult:
    book_id: str
    status: str  # "ok" | "skipped" | "failed"
    reason: str = ""
    review_pages: list[str] = field(default_factory=list)
    provenance: dict[str, int] = field(default_factory=dict)
    detector_failures: dict[str, str] = field(default_factory=dict)


@dataclass
class RunReport:
    results: list[BookResult] = field(default_factory=list)

    def has_failures(self) -> bool:
        return any(r.status == "failed" for r in self.results)

    def _counts(self) -> dict[str, int]:
        counts = {"ok": 0, "skipped": 0, "failed": 0}
        for r in self.results:
            counts[r.status] = counts.get(r.status, 0) + 1
        return counts

    def render(self, mode: str = "human") -> str:
        counts = self._counts()
        if mode == "llm":
            lines: list[str] = []
            for r in self.results:
                if r.status != "ok":
                    lines.append(f"{r.status.upper()} {r.book_id}: {r.reason}")
                if r.detector_failures:
                    lines.append(
                        f"DEGRADED {r.book_id}: {len(r.detector_failures)} detection failures"
                    )
            lines.append(f"total: {counts['failed']} errors, {counts['skipped']} skipped")
            return "\n".join(lines)
        lines = [f"{counts['ok']} ok, {counts['skipped']} skipped, {counts['failed']} failed"]
        for r in self.results:
            head = f"[{r.status}] {r.book_id}"
            if r.reason:
                head += f" — {r.reason}"
            lines.append(head)
            for page in r.review_pages:
                lines.append(f"    review: {page}")
            if r.provenance:
                lines.append(f"    panels by provenance: {dict(sorted(r.provenance.items()))}")
            if r.detector_failures:
                items = "; ".join(
                    f"{reason}: {img}" for img, reason in sorted(r.detector_failures.items())
                )
                lines.append(f"    detection failures: {len(r.detector_failures)} ({items})")
        return "\n".join(lines)
