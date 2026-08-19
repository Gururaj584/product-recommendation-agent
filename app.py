import os
import sys
import json
from typing import Dict, Any, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from src.recommender import ProductRecommenderAgent
from src.profiles import ProfileManager
from src.catalogue import CatalogueManager
from src.cold_start import ColdStartHandler

app = FastAPI(
    title="NexusRec AI - Product Recommendation Agent",
    description="Intelligent E-Commerce Recommendation API with LLM Reasoning & Transparent Rationales",
    version="1.0.0"
)

# Initialize Core Services
catalogue_mgr = CatalogueManager()
profile_mgr = ProfileManager()
recommender = ProductRecommenderAgent()

# Serve static files
os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

class RecommendationRequest(BaseModel):
    user_id: Optional[str] = None
    query: Optional[str] = None
    category: Optional[str] = None
    max_budget: Optional[float] = None
    desired_tags: Optional[list] = None
    top_k: int = 4

class ColdStartRequest(BaseModel):
    answers: Dict[str, Any]
    top_k: int = 4

@app.get("/", response_class=HTMLResponse)
async def read_root():
    return FileResponse("static/index.html")

@app.get("/api/products")
async def get_products(
    category: Optional[str] = None,
    max_budget: Optional[float] = None,
    query: Optional[str] = None
):
    """Retrieves products from the catalogue with optional filtering."""
    products = catalogue_mgr.get_all_products()
    if category:
        products = [p for p in products if p.get("category", "").lower() == category.lower()]
    if max_budget:
        products = [p for p in products if p.get("price", 0) <= max_budget]
    if query:
        q_low = query.lower()
        products = [p for p in products if q_low in p.get("name", "").lower() or q_low in p.get("description", "").lower()]
    return {"status": "success", "count": len(products), "products": products}

@app.get("/api/profiles")
async def get_profiles():
    """Returns preset sample user profiles for benchmark testing."""
    profiles = profile_mgr.get_all_profiles()
    return {"status": "success", "profiles": profiles}

@app.post("/api/recommend")
async def recommend_products(req: RecommendationRequest):
    """
    Main Recommendation Endpoint.
    Supports either pre-saved user_id profile OR ad-hoc custom query requests.
    """
    if req.user_id:
        profile = profile_mgr.get_profile_by_id(req.user_id)
        if not profile:
            raise HTTPException(status_code=404, detail=f"Profile '{req.user_id}' not found.")
    else:
        # Construct ad-hoc profile from explicit request parameters
        profile = {
            "user_id": "adhoc_user",
            "name": "Custom Guest Search",
            "description": "Ad-hoc query search request.",
            "is_cold_start": True,
            "past_purchases": [],
            "browsing_history": [],
            "explicit_preferences": {
                "category": req.category,
                "max_budget": req.max_budget,
                "desired_tags": req.desired_tags or [],
                "query_prompt": req.query or ""
            }
        }

    res = recommender.recommend_for_profile(profile, top_k=req.top_k)
    return res

@app.get("/api/cold-start/survey")
async def get_cold_start_survey():
    """Returns the interactive cold-start discovery questionnaire."""
    questions = ColdStartHandler.get_discovery_questionnaire()
    return {"status": "success", "questions": questions}

@app.post("/api/cold-start/recommend")
async def cold_start_recommend(req: ColdStartRequest):
    """Processes cold-start survey answers and returns personalized recommendations."""
    cold_profile = ColdStartHandler.synthesize_cold_start_profile(req.answers)
    res = recommender.recommend_for_profile(cold_profile, top_k=req.top_k)
    return res

if __name__ == "__main__":
    import uvicorn
    import socket

    def is_port_available(port: int) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            return s.connect_ex(("127.0.0.1", port)) != 0

    target_port = 8000
    if not is_port_available(target_port):
        print(f"[Notice] Port {target_port} is currently in use or restricted. Switching to port 8050...")
        target_port = 8050

    try:
        uvicorn.run("app:app", host="127.0.0.1", port=target_port, reload=True)
    except Exception as e:
        print(f"[Notice] Could not bind to port {target_port}: {e}. Retrying on port 8080...")
        uvicorn.run("app:app", host="127.0.0.1", port=8080, reload=True)
