import json
import os
import re
from typing import List, Dict, Any, Optional

class CatalogueManager:
    """Manages product catalogue loading, filtering, search, and feature matching."""

    def __init__(self, data_path: str = "data/products.json"):
        self.data_path = data_path
        self.products: List[Dict[str, Any]] = []
        self.products_by_id: Dict[str, Dict[str, Any]] = {}
        self.load_catalogue()

    def load_catalogue(self) -> None:
        if not os.path.exists(self.data_path):
            raise FileNotFoundError(f"Catalogue file not found at: {self.data_path}")
        with open(self.data_path, "r", encoding="utf-8") as f:
            self.products = json.load(f)
        self.products_by_id = {p["id"]: p for p in self.products}

    def get_all_products(self) -> List[Dict[str, Any]]:
        return self.products

    def get_product_by_id(self, product_id: str) -> Optional[Dict[str, Any]]:
        return self.products_by_id.get(product_id)

    def filter_candidates(
        self,
        category: Optional[str] = None,
        max_budget: Optional[float] = None,
        min_rating: Optional[float] = None,
        in_stock_only: bool = True,
        required_tags: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Filter products based on hard user constraints."""
        candidates = []
        for p in self.products:
            if in_stock_only and not p.get("in_stock", True):
                continue
            if category and p.get("category", "").lower() != category.lower():
                # Allow fallback if category is close or broad
                if not (category.lower() in p.get("category", "").lower()):
                    continue
            if max_budget is not None and p.get("price", 0) > max_budget:
                continue
            if min_rating is not None and p.get("rating", 0) < min_rating:
                continue
            if required_tags:
                p_tags = [t.lower() for t in p.get("tags", [])]
                if not any(req.lower() in p_tags for req in required_tags):
                    continue
            candidates.append(p)
        return candidates

    def compute_similarity_score(
        self,
        product: Dict[str, Any],
        query: str,
        desired_tags: List[str],
        preferred_brands: List[str] = None,
        history_categories: List[str] = None
    ) -> float:
        """
        Calculates a hybrid similarity score (0.0 to 1.0) combining:
        1. Query keyword overlap (TF-IDF style)
        2. Tag matching (Jaccard similarity)
        3. Brand preference boost
        4. Category affinity boost
        5. Normalized customer rating boost
        """
        score = 0.0
        query_words = set(re.findall(r'\w+', query.lower())) if query else set()
        
        # 1. Tag Similarity (Weight: 35%)
        p_tags = set(t.lower() for t in product.get("tags", []))
        d_tags = set(t.lower() for t in desired_tags) if desired_tags else set()
        if d_tags:
            tag_intersection = len(p_tags.intersection(d_tags))
            tag_score = tag_intersection / max(len(d_tags), 1)
            score += tag_score * 0.35
        else:
            score += 0.15 # Baseline if no explicit tags

        # 2. Query Text Keyword Match (Weight: 30%)
        if query_words:
            prod_text = f"{product.get('name', '')} {product.get('description', '')} {' '.join(product.get('tags', []))}".lower()
            prod_words = set(re.findall(r'\w+', prod_text))
            match_count = len(query_words.intersection(prod_words))
            text_score = min(match_count / max(len(query_words), 1), 1.0)
            score += text_score * 0.30

        # 3. Brand Preference Boost (Weight: 15%)
        if preferred_brands:
            p_brand = product.get("brand", "").lower()
            if any(b.lower() == p_brand for b in preferred_brands):
                score += 0.15

        # 4. History Category Affinity (Weight: 10%)
        if history_categories:
            p_cat = product.get("category", "").lower()
            if any(hc.lower() == p_cat for hc in history_categories):
                score += 0.10

        # 5. Rating & Popularity Normalized Boost (Weight: 10%)
        rating = product.get("rating", 4.0)
        norm_rating = (rating - 3.0) / 2.0  # Maps 3.0-5.0 to 0.0-1.0
        score += max(0.0, norm_rating) * 0.10

        return round(min(score, 1.0), 4)

    def rank_products_hybrid(
        self,
        query: str = "",
        category: Optional[str] = None,
        max_budget: Optional[float] = None,
        desired_tags: List[str] = None,
        preferred_brands: List[str] = None,
        history_categories: List[str] = None,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """Ranks all products using hybrid filtering and similarity scoring."""
        desired_tags = desired_tags or []
        preferred_brands = preferred_brands or []
        history_categories = history_categories or []

        # 1. Hard constraint filtering
        candidates = self.filter_candidates(category=category, max_budget=max_budget)
        
        # If budget filter is too strict, expand slightly to give candidate recommendations with warning
        if not candidates and max_budget:
            candidates = self.filter_candidates(category=category, max_budget=max_budget * 1.25)
        if not candidates:
            candidates = self.products

        # 2. Score candidates
        scored_items = []
        for p in candidates:
            s = self.compute_similarity_score(
                product=p,
                query=query,
                desired_tags=desired_tags,
                preferred_brands=preferred_brands,
                history_categories=history_categories
            )
            item_copy = dict(p)
            item_copy["hybrid_score"] = s
            scored_items.append(item_copy)

        # 3. Sort by hybrid score descending, then rating
        scored_items.sort(key=lambda x: (x["hybrid_score"], x.get("rating", 0)), reverse=True)
        return scored_items[:top_k]
