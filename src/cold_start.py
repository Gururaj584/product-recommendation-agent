from typing import Dict, Any, List

class ColdStartHandler:
    """Handles cold-start users with zero historical interactions."""

    @staticmethod
    def get_discovery_questionnaire() -> List[Dict[str, Any]]:
        """Returns structured questions for onboarding cold-start users."""
        return [
            {
                "id": "category",
                "question": "What product category are you shopping for today?",
                "options": ["Laptops", "Audio", "Smart Home", "Wearables", "Gaming & Accessories"]
            },
            {
                "id": "primary_use",
                "question": "What is your primary use case?",
                "options": ["School / College", "Work & Travel", "Gaming & High Performance", "Everyday & Casual", "Audiophile / Sound Quality"]
            },
            {
                "id": "max_budget",
                "question": "What is your maximum budget?",
                "options": ["Under $150", "Under $500", "Under $1000", "Under $1800", "No Strict Limit"]
            },
            {
                "id": "ecosystem",
                "question": "What tech ecosystem do you currently use?",
                "options": ["Apple (macOS / iOS)", "Windows / Android", "Multi-Platform / Any"]
            }
        ]

    @staticmethod
    def synthesize_cold_start_profile(answers: Dict[str, Any]) -> Dict[str, Any]:
        """
        Converts survey/questionnaire answers into a standard explicit preference payload.
        """
        category = answers.get("category", "Laptops")
        use_case = answers.get("primary_use", "Everyday & Casual")
        budget_str = str(answers.get("max_budget", "No Strict Limit"))
        ecosystem = answers.get("ecosystem", "Multi-Platform / Any")

        # Parse numerical budget
        budget_map = {
            "Under $150": 150.0,
            "Under $500": 500.0,
            "Under $1000": 1000.0,
            "Under $1800": 1800.0,
            "No Strict Limit": 5000.0
        }
        max_budget = budget_map.get(budget_str, 2000.0)
        if isinstance(answers.get("max_budget"), (int, float)):
            max_budget = float(answers["max_budget"])

        # Deriving tags from use case & ecosystem
        tags = []
        if "School" in use_case:
            tags.extend(["student", "lightweight", "long battery"])
        elif "Travel" in use_case:
            tags.extend(["anc", "portable", "wireless"])
        elif "Gaming" in use_case:
            tags.extend(["gaming", "performance", "high dpi", "240hz"])
        elif "Audiophile" in use_case:
            tags.extend(["audiophile", "anc", "spatial audio"])

        if "Apple" in ecosystem:
            tags.append("apple ecosystem")

        query_prompt = f"Looking for a {category} suited for {use_case} with a budget of ${max_budget} compatible with {ecosystem}."

        return {
            "user_id": "cold_start_dynamic",
            "name": "New Guest Shopper",
            "description": "Cold-start user dynamically surveyed upon session creation.",
            "is_cold_start": True,
            "past_purchases": [],
            "browsing_history": [],
            "explicit_preferences": {
                "category": category,
                "max_budget": max_budget,
                "desired_tags": tags,
                "preferred_brands": ["Apple"] if "Apple" in ecosystem else [],
                "query_prompt": query_prompt
            }
        }
