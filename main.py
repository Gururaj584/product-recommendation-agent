import argparse
import json
import sys
import os

# Ensure UTF-8 output encoding on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from src.recommender import ProductRecommenderAgent
from src.profiles import ProfileManager
from src.cold_start import ColdStartHandler
from src.evaluator import BenchmarkEvaluator

def print_header():
    print("""
===============================================================
  NEXUSREC AI -- Intelligent Product Recommendation Agent
  Hybrid Search + LLM Reasoning + Transparent Rationales
===============================================================
""")

def print_recommendation_card(rec: dict):
    rank = rec.get("rank", 1)
    name = rec.get("name", "Unknown Product")
    price = rec.get("price", 0.0)
    rating = rec.get("rating", 0.0)
    score = rec.get("match_score", 0.0)
    brand = rec.get("brand", "")
    rationale = rec.get("rationale", "")
    specs = rec.get("specs", {})

    print(f"  [#{rank}] {name} ({brand})")
    print(f"      💰 Price: ${price:,.2f}  |  ⭐ Rating: {rating}/5.0  |  🎯 Match Score: {score}%")
    print(f"      💡 Rationale: {rationale}")
    if specs:
        spec_str = ", ".join([f"{k}: {v}" for k, v in list(specs.items())[:3]])
        print(f"      ⚙️ Specs: {spec_str}")
    print("  " + "─" * 60)

def main():
    parser = argparse.ArgumentParser(description="NexusRec AI Product Recommendation Agent CLI")
    parser.add_argument("--profile", type=int, choices=[1, 2, 3, 4], help="Run recommendation for sample profile 1-4")
    parser.add_argument("--eval", action="store_true", help="Run full benchmark evaluation suite")
    parser.add_argument("--interactive", action="store_true", help="Run interactive prompt mode")
    parser.add_argument("--cold-start", action="store_true", help="Run dynamic cold-start wizard")
    parser.add_argument("--json", action="store_true", help="Output raw JSON format")

    args = parser.parse_args()
    print_header()

    recommender = ProductRecommenderAgent()
    profile_mgr = ProfileManager()

    if args.eval:
        evaluator = BenchmarkEvaluator()
        evaluator.run_all_benchmarks()
        return

    if args.cold_start:
        print("📋 LAUNCHING COLD-START QUESTIONNAIRE FOR NEW USERS\n")
        survey = ColdStartHandler.get_discovery_questionnaire()
        answers = {}
        for q in survey:
            print(f"❓ {q['question']}")
            for idx, opt in enumerate(q['options'], 1):
                print(f"   [{idx}] {opt}")
            try:
                choice = input("Select option (1-5) or type custom answer: ").strip()
                if choice.isdigit() and 1 <= int(choice) <= len(q['options']):
                    answers[q['id']] = q['options'][int(choice) - 1]
                else:
                    answers[q['id']] = choice if choice else q['options'][0]
            except (KeyboardInterrupt, EOFError):
                print("\nExiting questionnaire.")
                return
            print()

        cold_profile = ColdStartHandler.synthesize_cold_start_profile(answers)
        print("⚡ Generating personalized recommendations based on survey...")
        result = recommender.recommend_for_profile(cold_profile, top_k=4)

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print("\n🎯 TOP PRODUCT RECOMMENDATIONS FOR YOU:")
            print("=" * 64)
            for rec in result.get("recommendations", []):
                print_recommendation_card(rec)
        return

    if args.interactive:
        print("💬 INTERACTIVE SHOPPING ASSISTANT MODE")
        print("Type your product request or 'exit' to quit.\n")
        while True:
            try:
                user_query = input("\n🛍️ What product are you looking for? (e.g. 'headphones for travel under $400'): ").strip()
                if not user_query or user_query.lower() in ["exit", "quit", "q"]:
                    print("Goodbye!")
                    break
                
                budget_str = input("💵 Maximum budget (optional, press Enter to skip): ").strip()
                budget = float(budget_str) if budget_str.replace('.', '', 1).isdigit() else None

                adhoc_profile = {
                    "user_id": "adhoc_user",
                    "name": "Guest Shopper",
                    "is_cold_start": True,
                    "explicit_preferences": {
                        "category": None,
                        "max_budget": budget,
                        "query_prompt": user_query
                    }
                }
                print("\n🔍 Thinking and ranking recommendations...")
                result = recommender.recommend_for_profile(adhoc_profile, top_k=3)

                print("\n🎯 RECOMMENDED FOR YOU:")
                print("=" * 64)
                for rec in result.get("recommendations", []):
                    print_recommendation_card(rec)

            except (KeyboardInterrupt, EOFError):
                print("\nSession ended.")
                break
        return

    # Default or --profile specified
    target_profile_idx = (args.profile - 1) if args.profile else 0
    all_profiles = profile_mgr.get_all_profiles()
    if target_profile_idx >= len(all_profiles):
        target_profile_idx = 0

    selected_profile = all_profiles[target_profile_idx]
    print(f"👤 Selected Persona: {selected_profile['name']} ({selected_profile['user_id']})")
    print(f"📝 Description: {selected_profile['description']}")
    print(f"💬 Query: \"{selected_profile.get('explicit_preferences', {}).get('query_prompt')}\"")
    print("\n⚡ Processing recommendations through NexusRec AI Agent...\n")

    result = recommender.recommend_for_profile(selected_profile, top_k=4)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("🎯 RANKED RECOMMENDATIONS WITH RATIONALES:")
        print("=" * 64)
        for rec in result.get("recommendations", []):
            print_recommendation_card(rec)

        print("\n💡 Tip: Run 'python main.py --profile 2' (or 3, 4) to test other user personas.")
        print("       Run 'python main.py --eval' to execute the full benchmark suite.")
        print("       Run 'python main.py --cold-start' to launch the dynamic onboarding wizard.")

if __name__ == "__main__":
    main()
