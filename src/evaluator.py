import json
import os
import sys
from typing import Dict, Any, List

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from src.recommender import ProductRecommenderAgent
from src.profiles import ProfileManager

class BenchmarkEvaluator:
    """Automated benchmark evaluation engine for NexusRec AI agent."""

    def __init__(self, output_dir: str = "sample_outputs"):
        self.agent = ProductRecommenderAgent()
        self.profile_mgr = ProfileManager()
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def run_all_benchmarks(self) -> List[Dict[str, Any]]:
        profiles = self.profile_mgr.get_all_profiles()
        results = []

        print("\n===========================================================")
        print("  🚀 RUNNING NEXUSREC AI AGENT BENCHMARK EVALUATION SUITE  ")
        print("===========================================================\n")

        for idx, profile in enumerate(profiles, start=1):
            u_id = profile["user_id"]
            u_name = profile["name"]
            print(f"[{idx}/{len(profiles)}] Evaluating Profile: {u_name} ({u_id})...")

            res = self.agent.recommend_for_profile(profile, top_k=3)
            
            # Compute evaluation metrics
            recs = res.get("recommendations", [])
            max_b = profile.get("explicit_preferences", {}).get("max_budget")
            
            budget_compliant = 0
            avg_match_score = 0.0
            
            if recs:
                avg_match_score = sum(r.get("match_score", 0) for r in recs) / len(recs)
                budget_compliant = sum(1 for r in recs if max_b is None or r.get("price", 0) <= max_b)

            compliance_rate = (budget_compliant / len(recs) * 100) if recs else 100.0

            summary = {
                "user_id": u_id,
                "profile_name": u_name,
                "is_cold_start": profile.get("is_cold_start", False),
                "recommendation_count": len(recs),
                "avg_match_score": round(avg_match_score, 2),
                "budget_compliance_rate": round(compliance_rate, 1),
                "top_recommendation": recs[0]["name"] if recs else "None",
                "top_recommendation_price": recs[0]["price"] if recs else 0,
                "top_rationale": recs[0]["rationale"] if recs else ""
            }
            results.append({
                "profile_summary": summary,
                "full_output": res
            })

            # Save individual JSON result
            out_file = os.path.join(self.output_dir, f"{u_id}_output.json")
            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(res, f, indent=2)

        # Generate markdown benchmark summary report
        self._write_markdown_report(results)
        print("\n===========================================================")
        print(f"  ✅ BENCHMARK COMPLETE! Results saved to '{self.output_dir}/'")
        print("===========================================================\n")
        return results

    def _write_markdown_report(self, results: List[Dict[str, Any]]) -> None:
        report_path = os.path.join(self.output_dir, "benchmark_report.md")
        lines = [
            "# NexusRec AI - Benchmark Evaluation Report",
            "",
            "This document presents automated benchmark results for the NexusRec AI Product Recommendation Agent across 4 real-world user profiles.",
            "",
            "## Summary Metrics Table",
            "",
            "| Profile ID | User Persona | Cold Start | Top Pick | Price | Avg Match Score | Budget Compliance |",
            "| --- | --- | --- | --- | --- | --- | --- |"
        ]

        for item in results:
            s = item["profile_summary"]
            cold_str = "Yes" if s["is_cold_start"] else "No"
            lines.append(f"| `{s['user_id']}` | {s['profile_name']} | {cold_str} | **{s['top_recommendation']}** | ${s['top_recommendation_price']:,.2f} | {s['avg_match_score']}% | {s['budget_compliance_rate']}% |")

        lines.extend([
            "",
            "---",
            "",
            "## Detailed Profile Rationales",
            ""
        ])

        for item in results:
            s = item["profile_summary"]
            full = item["full_output"]
            lines.append(f"### Persona: {s['profile_name']} (`{s['user_id']}`)")
            lines.append(f"- **Query**: \"{full.get('explicit_constraints', {}).get('query')}\"")
            lines.append(f"- **Max Budget**: ${full.get('explicit_constraints', {}).get('max_budget')}")
            lines.append(f"- **Recommendations Delivered**:")
            for r in full.get("recommendations", []):
                lines.append(f"  1. **#{r['rank']} {r['name']}** (${r['price']:,.2f}) — Match: `{r['match_score']}%`")
                lines.append(f"     - *Rationale*: {r['rationale']}")
            lines.append("")

        with open(report_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

if __name__ == "__main__":
    evaluator = BenchmarkEvaluator()
    evaluator.run_all_benchmarks()
