import json
import os
from typing import List, Dict, Any, Optional

class ProfileManager:
    """Manages user profiles, historical interactions, and preference extraction."""

    def __init__(self, data_path: str = "data/user_profiles.json"):
        self.data_path = data_path
        self.profiles: List[Dict[str, Any]] = []
        self.profiles_by_id: Dict[str, Dict[str, Any]] = {}
        self.load_profiles()

    def load_profiles(self) -> None:
        if not os.path.exists(self.data_path):
            raise FileNotFoundError(f"User profiles file not found at: {self.data_path}")
        with open(self.data_path, "r", encoding="utf-8") as f:
            self.profiles = json.load(f)
        self.profiles_by_id = {p["user_id"]: p for p in self.profiles}

    def get_all_profiles(self) -> List[Dict[str, Any]]:
        return self.profiles

    def get_profile_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        return self.profiles_by_id.get(user_id)

    def extract_implicit_preferences(self, profile: Dict[str, Any], catalogue_by_id: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyzes user's purchase and browsing history to extract implicit brand loyalty,
        frequent categories, price tier tendencies, and recurring feature tags.
        """
        purchases = profile.get("past_purchases", [])
        browsing = profile.get("browsing_history", [])

        brands = []
        categories = []
        prices = []
        tags = []

        # Process purchases (given 2x weight)
        for item in purchases:
            p_id = item.get("id")
            if p_id in catalogue_by_id:
                prod = catalogue_by_id[p_id]
                brands.extend([prod.get("brand")] * 2)
                categories.extend([prod.get("category")] * 2)
                prices.append(prod.get("price", 0))
                tags.extend(prod.get("tags", []))

        # Process browsing history
        for p_id in browsing:
            if p_id in catalogue_by_id:
                prod = catalogue_by_id[p_id]
                brands.append(prod.get("brand"))
                categories.append(prod.get("category"))
                prices.append(prod.get("price", 0))
                tags.extend(prod.get("tags", []))

        # Calculate dominant preferences
        fav_brands = list(set(b for b in brands if b))
        fav_categories = list(set(c for c in categories if c))
        avg_price = sum(prices) / len(prices) if prices else 0

        # Frequency count for top tags
        tag_counts: Dict[str, int] = {}
        for t in tags:
            tag_counts[t] = tag_counts.get(t, 0) + 1
        top_tags = sorted(tag_counts.keys(), key=lambda x: tag_counts[x], reverse=True)[:5]

        return {
            "implicit_brands": fav_brands,
            "implicit_categories": fav_categories,
            "historical_avg_price": round(avg_price, 2),
            "frequent_tags": top_tags,
            "has_history": len(purchases) > 0 or len(browsing) > 0
        }
