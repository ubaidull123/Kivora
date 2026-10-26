"""Evaluation harness models (Spec §13, §14).

Defines structured benchmarks, results, and evaluation report schemas.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True)
class BenchmarkScenario:
    id: str
    name: str
    spec_section: str
    description: str


@dataclass
class BenchmarkResult:
    scenario_id: str
    name: str
    status: str  # "PASS" | "FAIL"
    duration_ms: float
    tool_calls: list[str] = field(default_factory=list)
    evidence_path: str | None = None
    notes: str | None = None
    metrics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EvaluationReport:
    timestamp: str
    total_scenarios: int
    passed: int
    failed: int
    total_duration_ms: float
    scenarios: list[BenchmarkResult] = field(default_factory=list)
    platform_matrix: dict[str, Any] = field(default_factory=dict)

    @property
    def pass_rate(self) -> float:
        if not self.total_scenarios:
            return 0.0
        return round((self.passed / self.total_scenarios) * 100, 1)

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "total_scenarios": self.total_scenarios,
            "passed": self.passed,
            "failed": self.failed,
            "pass_rate_pct": self.pass_rate,
            "total_duration_ms": self.total_duration_ms,
            "platform_matrix": self.platform_matrix,
            "scenarios": [s.to_dict() for s in self.scenarios],
        }

    @classmethod
    def create(
        cls,
        scenarios: list[BenchmarkResult],
        platform_matrix: dict[str, Any] | None = None,
    ) -> EvaluationReport:
        now = datetime.now(UTC).isoformat()
        passed = sum(1 for s in scenarios if s.status == "PASS")
        failed = sum(1 for s in scenarios if s.status == "FAIL")
        total_duration = sum(s.duration_ms for s in scenarios)
        return cls(
            timestamp=now,
            total_scenarios=len(scenarios),
            passed=passed,
            failed=failed,
            total_duration_ms=round(total_duration, 2),
            scenarios=scenarios,
            platform_matrix=platform_matrix or {},
        )
