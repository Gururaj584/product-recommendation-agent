import os
import json
import requests
from typing import List, Dict, Any, Optional
from src.catalogue import CatalogueManager
from src.profiles import ProfileManager
from src.cold_start import ColdStartHandler

class ProductRecommenderAgent:
    """
    AI Product Recommendation Agent.
    Combines hybrid candidate retrieval (filtering + vector/tag similarity)
    with LLM cognitive re-ranking and transparent rationale generation.
    """

    def __init__(self, catalogue_path: str = "data/products.json", profiles_path: str = "data/user_profiles.json"):
        self.catalogue = CatalogueManager(data_path=catalogue_path)
        self.profile_mgr = ProfileManager(data_path=profiles_path)
        self.gemini_api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        self.openai_api_key = os.environ.get("OPENAI_API_KEY")

    def recommend_for_profile(self, user_profile: Dict[str, Any], top_k: int = 4) -> Dict[str, Any]:
        """
        Executes end-to-end recommendation workflow:
        1. Parse profile & implicit history
        2. Filter & retrieve candidate products
        3. Rank via hybrid scoring algorithm
        4. Re-rank & generate LLM rationales (or offline heuristic fallback)
        """
        # Step 1: Extract implicit & explicit signals
        explicit = user_profile.get("explicit_preferences", {})
        query_prompt = explicit.get("query_prompt", "")
        category = explicit.get("category")
        max_budget = explicit.get("max_budget")
        desired_tags = explicit.get("desired_tags", [])
        preferred_brands = explicit.get("preferred_brands", [])

        implicit_summary = self.profile_mgr.extract_implicit_preferences(
            profile=user_profile,
            catalogue_by_id=self.catalogue.products_by_id
        )

        # Merge preferred brands from implicit if available
        combined_brands = list(set(preferred_brands + implicit_summary.get("implicit_brands", [])))
        history_categories = implicit_summary.get("implicit_categories", [])

        # Step 2 & 3: Stage 1 Hybrid Retrieval
        candidates = self.catalogue.rank_products_hybrid(
            query=query_prompt,
            category=category,
            max_budget=max_budget,
            desired_tags=desired_tags,
            preferred_brands=combined_brands,
            history_categories=history_categories,
            top_k=top_k * 2 # Fetch extra candidates for LLM selection
        )

        # Step 4: Cognitive Re-Ranking & Rationale Generation
        recommendations = self._generate_llm_rationales(
            user_profile=user_profile,
            implicit_summary=implicit_summary,
            candidates=candidates,
            top_k=top_k
        )

        return {
            "status": "success",
            "user_id": user_profile.get("user_id"),
            "user_name": user_profile.get("name"),
            "user_description": user_profile.get("description"),
            "is_cold_start": user_profile.get("is_cold_start", False),
            "explicit_constraints": {
                "category": category,
                "max_budget": max_budget,
                "desired_tags": desired_tags,
                "query": query_prompt
            },
            "implicit_history_summary": implicit_summary,
            "recommendations": recommendations
        }

    def _generate_llm_rationales(
        self,
        user_profile: Dict[str, Any],
        implicit_summary: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        top_k: int
    ) -> List[Dict[str, Any]]:
        """
        Invokes LLM (Gemini/OpenAI) or local fallback to generate tailored rationale explanations.
        """
        # Try Gemini API if key is present
        if self.gemini_api_key:
            try:
                llm_output = self._call_gemini_api(user_profile, implicit_summary, candidates, top_k)
                if llm_output:
                    return llm_output
            except Exception as e:
                print(f"[Warning] Gemini API call failed: {e}. Falling back to smart heuristic engine.")

        # Try OpenAI API if key is present
        if self.openai_api_key:
            try:
                llm_output = self._call_openai_api(user_profile, implicit_summary, candidates, top_k)
                if llm_output:
                    return llm_output
            except Exception as e:
                print(f"[Warning] OpenAI API call failed: {e}. Falling back to smart heuristic engine.")

        # Offline / Heuristic Fallback Engine
        return self._generate_heuristic_rationales(user_profile, implicit_summary, candidates, top_k)

    def _call_gemini_api(
        self,
        user_profile: Dict[str, Any],
        implicit_summary: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        top_k: int
    ) -> Optional[List[Dict[str, Any]]]:
        """Calls Google Gemini API for re-ranking and rationale generation."""
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={self.gemini_api_key}"
        
        prompt = self._build_llm_prompt(user_profile, implicit_summary, candidates, top_k)
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"response_mime_type": "application/json"}
        }

        resp = requests.post(url, json=payload, timeout=12)
        if resp.status_code == 200:
            data = resp.json()
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(raw_text)
            if isinstance(parsed, list):
                return self._enrich_llm_results(parsed, candidates)
            elif isinstance(parsed, dict) and "recommendations" in parsed:
                return self._enrich_llm_results(parsed["recommendations"], candidates)
        return None

    def _call_openai_api(
        self,
        user_profile: Dict[str, Any],
        implicit_summary: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        top_k: int
    ) -> Optional[List[Dict[str, Any]]]:
        """Calls OpenAI API for re-ranking and rationale generation."""
        url = "https://api.openai.com/v1/chat/completions"
        prompt = self._build_llm_prompt(user_profile, implicit_summary, candidates, top_k)
        payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": "You are a expert product recommendation AI agent. Respond in strict JSON."},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"}
        }
        headers = {
            "Authorization": f"Bearer {self.openai_api_key}",
            "Content-Type": "application/json"
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=12)
        if resp.status_code == 200:
            data = resp.json()
            raw_text = data["choices"][0]["message"]["content"]
            parsed = json.loads(raw_text)
            recs = parsed.get("recommendations", parsed) if isinstance(parsed, dict) else parsed
            return self._enrich_llm_results(recs, candidates)
        return None

    def _build_llm_prompt(
        self,
        user_profile: Dict[str, Any],
        implicit_summary: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        top_k: int
    ) -> str:
        explicit = user_profile.get("explicit_preferences", {})
        cand_summary = []
        for c in candidates:
            cand_summary.append({
                "product_id": c["id"],
                "name": c["name"],
                "brand": c["brand"],
                "price": c["price"],
                "rating": c["rating"],
                "tags": c.get("tags", []),
                "specs": c.get("specs", {}),
                "description": c.get("description", "")
            })

        return f"""You are an elite Product Recommendation Agent.
Given the following User Profile and candidate products, select the top {top_k} best recommendations.
Compute a match score (0-100%) and write a clear, personalized rationale (2-3 sentences) explaining WHY this product fits the user's explicit intent and implicit behavior.

USER PROFILE:
- Name: {user_profile.get('name')}
- Is Cold Start: {user_profile.get('is_cold_start')}
- Stated Query: "{explicit.get('query_prompt')}"
- Max Budget: ${explicit.get('max_budget')}
- Desired Tags: {explicit.get('desired_tags')}
- Historical Favorite Brands: {implicit_summary.get('implicit_brands')}
- Historical Avg Purchase Price: ${implicit_summary.get('historical_avg_price')}

CANDIDATE PRODUCTS:
{json.dumps(cand_summary, indent=2)}

Return a JSON object formatted as:
{{
  "recommendations": [
    {{
      "product_id": "id",
      "match_score": 95.0,
      "rationale": "Clear personalized explanation...",
      "key_highlights": ["Highlight 1", "Highlight 2"]
    }}
  ]
}}
"""

    def _enrich_llm_results(self, llm_recs: List[Dict[str, Any]], candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        cand_map = {c["id"]: c for c in candidates}
        enriched = []
        for rank_idx, rec in enumerate(llm_recs, start=1):
            pid = rec.get("product_id")
            if pid in cand_map:
                prod = cand_map[pid]
                item = dict(prod)
                item["rank"] = rank_idx
                item["match_score"] = float(rec.get("match_score", prod.get("hybrid_score", 0.8) * 100))
                item["rationale"] = rec.get("rationale", prod.get("description"))
                item["key_highlights"] = rec.get("key_highlights", prod.get("tags", [])[:3])
                enriched.append(item)
        return enriched

    def _generate_heuristic_rationales(
        self,
        user_profile: Dict[str, Any],
        implicit_summary: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        top_k: int
    ) -> List[Dict[str, Any]]:
        """
        Smart offline heuristic rationale generator.
        Constructs tailored explanations connecting product specs to explicit/implicit needs.
        """
        results = []
        explicit = user_profile.get("explicit_preferences", {})
        query = explicit.get("query_prompt", "").lower()
        max_budget = explicit.get("max_budget")
        desired_tags = explicit.get("desired_tags", [])
        is_cold = user_profile.get("is_cold_start", False)

        selected = candidates[:top_k]
        for rank_idx, p in enumerate(selected, start=1):
            h_score = p.get("hybrid_score", 0.75)
            match_pct = round(min(h_score * 100 + 10, 99.0), 1)

            # Build custom rationale components
            reasons = []

            # 1. Budget rationale
            price = p.get("price", 0)
            if max_budget:
                savings = max_budget - price
                if savings > 100:
                    reasons.append(f"At ${price:,.2f}, it fits comfortably within your ${max_budget:,.2f} budget saving you ${savings:,.2f}.")
                else:
                    reasons.append(f"Priced at ${price:,.2f}, it aligns precisely with your target budget limit.")

            # 2. Tag & Spec rationale
            p_tags = p.get("tags", [])
            matched_tags = [t for t in desired_tags if t.lower() in [pt.lower() for pt in p_tags]]
            if matched_tags:
                reasons.append(f"Features key requested attributes: {', '.join(matched_tags)}.")

            # 3. Brand & History rationale
            p_brand = p.get("brand")
            if p_brand in implicit_summary.get("implicit_brands", []):
                reasons.append(f"Matches your past brand preference for {p_brand}.")
            elif is_cold:
                reasons.append(f"Highly rated ({p.get('rating')}/5.0 stars with {p.get('review_count')} reviews), making it a reliable pick for new users.")

            # 4. Specs highlighting
            specs = p.get("specs", {})
            if "battery_life" in specs:
                reasons.append(f"Offers outstanding {specs['battery_life']} endurance.")
            elif "noise_cancellation" in specs:
                reasons.append(f"Includes {specs['noise_cancellation']}.")
            elif "display" in specs:
                reasons.append(f"Boasts a stunning {specs['display']}.")

            rationale_text = " ".join(reasons)
            if not rationale_text:
                rationale_text = f"Top-rated {p.get('category')} option with {p.get('rating')} star rating matching your search query."

            results.append({
                "rank": rank_idx,
                "id": p["id"],
                "name": p["name"],
                "brand": p["brand"],
                "category": p["category"],
                "price": p["price"],
                "rating": p["rating"],
                "review_count": p["review_count"],
                "in_stock": p["in_stock"],
                "tags": p["tags"],
                "specs": p.get("specs", {}),
                "compatibility": p.get("compatibility", []),
                "description": p["description"],
                "match_score": match_pct,
                "rationale": rationale_text,
                "key_highlights": p.get("tags", [])[:4]
            })

        return results
