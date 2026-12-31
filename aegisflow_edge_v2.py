import json
import time
from dataclasses import dataclass, asdict
from typing import List, Dict


@dataclass
class ZoneState:
    zone_id: str
    capacity: int
    current_count: int
    inflow_per_min: int
    outflow_per_min: int

    @property
    def density_ratio(self) -> float:
        return round(self.current_count / max(self.capacity, 1), 3)


@dataclass
class Scenario:
    name: str
    description: str
    zones: List[ZoneState]


class AegisFlowEdgeEngine:
    """Offline edge prototype for privacy-first crowd flow decision support."""

    def __init__(self) -> None:
        self.scenarios: List[Scenario] = self._build_default_scenarios()
        self.active_idx: int = 0
        self.audit_log: List[Dict] = []

    def _build_default_scenarios(self) -> List[Scenario]:
        return [
            Scenario(
                name="Normal Operations",
                description="Baseline flow within safe corridor thresholds.",
                zones=[
                    ZoneState("Gate-A", 500, 260, 45, 50),
                    ZoneState("Concourse-B", 800, 410, 60, 58),
                    ZoneState("Exit-C", 600, 220, 35, 45),
                ],
            ),
            Scenario(
                name="Surge Injection",
                description="Simulated sudden inflow spike at Gate-A.",
                zones=[
                    ZoneState("Gate-A", 500, 465, 130, 45),
                    ZoneState("Concourse-B", 800, 690, 110, 55),
                    ZoneState("Exit-C", 600, 480, 70, 40),
                ],
            ),
            Scenario(
                name="Bottleneck Cascade",
                description="Partial exit closure triggering downstream queue buildup.",
                zones=[
                    ZoneState("Gate-A", 500, 430, 95, 40),
                    ZoneState("Concourse-B", 800, 755, 90, 30),
                    ZoneState("Exit-C", 600, 570, 60, 15),
                ],
            ),
        ]

    @property
    def current_scenario(self) -> Scenario:
        return self.scenarios[self.active_idx]

    def switch_scenario(self) -> Scenario:
        self.active_idx = (self.active_idx + 1) % len(self.scenarios)
        return self.current_scenario

    def analyze(self) -> Dict:
        sc = self.current_scenario

        # 1. Baseline & 2. Injection/Variable state
        baseline_summary = [
            {
                "zone": z.zone_id,
                "density_ratio": z.density_ratio,
                "net_flow_per_min": z.inflow_per_min - z.outflow_per_min,
            }
            for z in sc.zones
        ]

        # 3. Cascade effect analysis (projected +5 min)
        cascades = []
        high_risk_zones = []
        for z in sc.zones:
            projected_5m = max(0, z.current_count + (z.inflow_per_min - z.outflow_per_min) * 5)
            projected_ratio = round(projected_5m / max(z.capacity, 1), 3)
            risk = "HIGH" if projected_ratio >= 0.95 else ("MEDIUM" if projected_ratio >= 0.80 else "LOW")
            if risk in ("HIGH", "MEDIUM"):
                high_risk_zones.append(z.zone_id)
            cascades.append(
                {
                    "zone": z.zone_id,
                    "projected_count_5m": projected_5m,
                    "projected_ratio_5m": projected_ratio,
                    "risk": risk,
                }
            )

        # 4. Alternative recommendation (decision support only)
        if "Exit-C" in high_risk_zones:
            recommendation = "Open secondary bypass lane at Exit-C and throttle Gate-A inflow by 30%."
        elif "Gate-A" in high_risk_zones:
            recommendation = "Divert incoming arrivals to Concourse-B holding buffer and stagger entry."
        else:
            recommendation = "Maintain current routing; continue privacy-preserving aggregate counting."

        return {
            "timestamp_utc": int(time.time()),
            "privacy_mode": "EDGE_ONLY_NO_BIOMETRICS_NO_IMAGES",
            "scenario": sc.name,
            "description": sc.description,
            "baseline": baseline_summary,
            "cascade_5m": cascades,
            "recommended_action": recommendation,
            "operator_verification_required": True,
        }

    def record_operator_decision(self, analysis: Dict, approved: bool, operator_note: str = "") -> Dict:
        packet = {
            "decision": "APPROVED" if approved else "REJECTED_OR_MODIFIED",
            "operator_note": operator_note.strip(),
            "analysis_snapshot": analysis,
        }
        self.audit_log.append(packet)
        return packet

    def export_audit_json(self, filename: str = "aegisflow_audit_report.json") -> str:
        payload = {
            "system": "AegisFlow Edge v2",
            "records_count": len(self.audit_log),
            "records": self.audit_log,
        }
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return filename


def run_cli() -> None:
    engine = AegisFlowEdgeEngine()
    print("AegisFlow Edge v2 ready (offline, privacy-by-design).")
    print("Commands: [s] switch scenario | [a] analyze | [v] verify/approve | [d] export JSON | [q] quit")

    last_analysis = engine.analyze()
    while True:
        cmd = input("\nCommand (s/a/v/d/q): ").strip().lower()
        if cmd == "s":
            sc = engine.switch_scenario()
            last_analysis = engine.analyze()
            print(f"Switched to: {sc.name} -> {last_analysis['recommended_action']}")
        elif cmd == "a":
            last_analysis = engine.analyze()
            print(json.dumps(last_analysis, ensure_ascii=False, indent=2))
        elif cmd == "v":
            ans = input("Approve recommended action? (y/n): ").strip().lower()
            note = input("Operator note (optional): ").strip()
            pkt = engine.record_operator_decision(last_analysis, approved=(ans == "y"), operator_note=note)
            print(f"Recorded: {pkt['decision']}")
        elif cmd == "d":
            path = engine.export_audit_json()
            print(f"Audit report exported to: {path}")
        elif cmd == "q":
            break
        else:
            print("Unknown command. Use s, a, v, d, or q.")


if __name__ == "__main__":
    run_cli()

