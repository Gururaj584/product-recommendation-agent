document.addEventListener("DOMContentLoaded", () => {
  let allProfiles = [];
  let activeProfile = null;
  let allProducts = [];

  // DOM Elements
  const personaGrid = document.getElementById("persona-grid");
  const bannerAvatar = document.getElementById("banner-avatar");
  const bannerName = document.getElementById("banner-name");
  const bannerDesc = document.getElementById("banner-desc");
  const bannerColdTag = document.getElementById("banner-cold-tag");
  const bannerQuery = document.getElementById("banner-query");
  const bannerBudget = document.getElementById("banner-budget");
  const bannerHistory = document.getElementById("banner-history");

  const recommendationsGrid = document.getElementById("recommendations-grid");
  const loadingSpinner = document.getElementById("loading-spinner");
  const searchForm = document.getElementById("search-form");
  const queryInput = document.getElementById("query-input");
  const budgetInput = document.getElementById("budget-input");

  // Modals
  const btnColdWizard = document.getElementById("btn-cold-start-wizard");
  const modalColdStart = document.getElementById("modal-cold-start");
  const closeColdModal = document.getElementById("close-cold-modal");
  const wizardBody = document.getElementById("wizard-body");

  const btnViewCat = document.getElementById("btn-view-catalogue");
  const modalCat = document.getElementById("modal-catalogue");
  const closeCatModal = document.getElementById("close-cat-modal");
  const catalogueGrid = document.getElementById("catalogue-grid");
  const catSearch = document.getElementById("cat-search");
  const catCategorySelect = document.getElementById("cat-category-select");

  // Initial Load
  init();

  async function init() {
    await fetchProfiles();
    await fetchCatalogue();
    setupEventListeners();
  }

  async function fetchProfiles() {
    try {
      const res = await fetch("/api/profiles");
      const data = await res.json();
      allProfiles = data.profiles || [];
      renderPersonaCards();
      if (allProfiles.length > 0) {
        selectPersona(allProfiles[0].user_id);
      }
    } catch (err) {
      console.error("Failed to load profiles:", err);
    }
  }

  async function fetchCatalogue() {
    try {
      const res = await fetch("/api/products");
      const data = await res.json();
      allProducts = data.products || [];
    } catch (err) {
      console.error("Failed to load catalogue:", err);
    }
  }

  function renderPersonaCards() {
    personaGrid.innerHTML = "";
    allProfiles.forEach(p => {
      const card = document.createElement("div");
      card.className = `persona-card ${activeProfile && activeProfile.user_id === p.user_id ? 'active' : ''}`;
      card.dataset.id = p.user_id;
      
      const tagText = p.is_cold_start ? "COLD START" : "HISTORY RICH";
      const tagClass = p.is_cold_start ? "tag-cold" : "tag-history";

      card.innerHTML = `
        <div class="persona-card-header">
          <span class="persona-name">${p.name}</span>
          <span class="${tagClass}">${tagText}</span>
        </div>
        <p class="persona-desc">${p.description}</p>
      `;

      card.addEventListener("click", () => selectPersona(p.user_id));
      personaGrid.appendChild(card);
    });
  }

  function selectPersona(userId) {
    const found = allProfiles.find(p => p.user_id === userId);
    if (!found) return;

    activeProfile = found;
    renderPersonaCards();
    updateUserBanner(found);
    triggerRecommendation(found.user_id);
  }

  function updateUserBanner(p) {
    bannerName.textContent = p.name;
    bannerDesc.textContent = p.description;
    
    if (p.is_cold_start) {
      bannerColdTag.textContent = "COLD START";
      bannerColdTag.className = "tag tag-cold";
      bannerAvatar.textContent = "❄️";
    } else {
      bannerColdTag.textContent = "ACTIVE SHOPPER";
      bannerColdTag.className = "tag tag-history";
      bannerAvatar.textContent = "👑";
    }

    const explicit = p.explicit_preferences || {};
    bannerQuery.textContent = explicit.query_prompt ? `"${explicit.query_prompt}"` : "None";
    bannerBudget.textContent = explicit.max_budget ? `$${explicit.max_budget.toLocaleString()}` : "No Limit";

    // History chips
    bannerHistory.innerHTML = "";
    if (!p.is_cold_start && p.past_purchases && p.past_purchases.length > 0) {
      p.past_purchases.forEach(item => {
        const chip = document.createElement("span");
        chip.className = "chip";
        chip.textContent = `Bought ${item.brand || item.id}`;
        bannerHistory.appendChild(chip);
      });
    } else {
      bannerHistory.innerHTML = `<span class="chip">Zero Interactions</span>`;
    }
  }

  async function triggerRecommendation(userId) {
    showSpinner(true);
    try {
      const res = await fetch("/api/recommend", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: userId, top_k: 4 })
      });
      const data = await res.json();
      renderRecommendations(data.recommendations || []);
    } catch (err) {
      console.error("Error fetching recommendations:", err);
    } finally {
      showSpinner(false);
    }
  }

  async function triggerCustomRecommendation(query, budget) {
    showSpinner(true);
    try {
      const res = await fetch("/api/recommend", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: query,
          max_budget: budget ? parseFloat(budget) : null,
          top_k: 4
        })
      });
      const data = await res.json();
      
      // Update banner to reflect ad-hoc query
      bannerName.textContent = "Custom Query Search";
      bannerDesc.textContent = `Ad-hoc search for: "${query}"`;
      bannerColdTag.textContent = "AD-HOC SEARCH";
      bannerColdTag.className = "tag tag-cold";
      bannerQuery.textContent = `"${query}"`;
      bannerBudget.textContent = budget ? `$${parseFloat(budget).toLocaleString()}` : "No Limit";
      bannerHistory.innerHTML = `<span class="chip">Custom Prompt</span>`;

      renderRecommendations(data.recommendations || []);
    } catch (err) {
      console.error("Error fetching custom recommendations:", err);
    } finally {
      showSpinner(false);
    }
  }

  function renderRecommendations(recs) {
    recommendationsGrid.innerHTML = "";
    if (recs.length === 0) {
      recommendationsGrid.innerHTML = `<p style="grid-column: 1/-1; text-align: center; color: var(--text-muted);">No products matched your exact filter constraints.</p>`;
      return;
    }

    recs.forEach(rec => {
      const card = document.createElement("div");
      card.className = "rec-card";

      const tagsHtml = (rec.tags || []).slice(0, 4).map(t => `<span class="tag-spec">${t}</span>`).join("");
      const specsHtml = Object.entries(rec.specs || {}).slice(0, 2).map(([k, v]) => `<div><strong>${k}:</strong> ${v}</div>`).join("");

      card.innerHTML = `
        <div>
          <div class="rec-badge-row">
            <span class="rank-badge">#${rec.rank} PICK</span>
            <span class="match-score-pill">⚡ ${rec.match_score}% MATCH</span>
          </div>

          <h3 class="product-title">${rec.name}</h3>
          
          <div class="product-meta">
            <span class="product-price">$${rec.price.toLocaleString(undefined, {minimumFractionDigits: 2})}</span>
            <span class="product-rating">⭐ ${rec.rating} (${rec.review_count || 0})</span>
          </div>

          <div class="rationale-box">
            <div class="rationale-title">💡 Why NexusRec AI Selected This:</div>
            <div class="rationale-text">${rec.rationale}</div>
          </div>
        </div>

        <div>
          <div style="font-size: 11px; color: var(--text-muted); margin-bottom: 6px;">${specsHtml}</div>
          <div class="product-tags">${tagsHtml}</div>
        </div>
      `;

      recommendationsGrid.appendChild(card);
    });
  }

  function showSpinner(show) {
    if (show) {
      loadingSpinner.classList.remove("hidden");
      recommendationsGrid.style.opacity = "0.3";
    } else {
      loadingSpinner.classList.add("hidden");
      recommendationsGrid.style.opacity = "1";
    }
  }

  function setupEventListeners() {
    searchForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const q = queryInput.value.trim();
      const b = budgetInput.value.trim();
      if (q) {
        // Deselect persona cards
        document.querySelectorAll(".persona-card").forEach(c => c.classList.remove("active"));
        triggerCustomRecommendation(q, b);
      }
    });

    // Cold-Start Modal
    btnColdWizard.addEventListener("click", launchColdStartWizard);
    closeColdModal.addEventListener("click", () => modalColdStart.classList.add("hidden"));

    // Catalogue Modal
    btnViewCat.addEventListener("click", renderCatalogueModal);
    closeCatModal.addEventListener("click", () => modalCat.classList.add("hidden"));
    catSearch.addEventListener("input", filterCatalogueModal);
    catCategorySelect.addEventListener("change", filterCatalogueModal);
  }

  async function launchColdStartWizard() {
    modalColdStart.classList.remove("hidden");
    wizardBody.innerHTML = `<div class="spinner"></div><p style="text-align:center;">Loading onboarding survey...</p>`;
    
    try {
      const res = await fetch("/api/cold-start/survey");
      const data = await res.json();
      const questions = data.questions || [];

      let formHtml = `<form id="wizard-form" style="display:flex; flex-direction:column; gap:16px;">`;
      questions.forEach((q, qIdx) => {
        formHtml += `
          <div>
            <label style="font-weight:700; display:block; margin-bottom:6px;">${qIdx + 1}. ${q.question}</label>
            <select name="${q.id}" class="input-query" style="width:100%;">
              ${q.options.map(opt => `<option value="${opt}">${opt}</option>`).join("")}
            </select>
          </div>
        `;
      });
      formHtml += `<button type="submit" class="btn btn-primary" style="margin-top:12px;">Get Recommendations</button></form>`;

      wizardBody.innerHTML = formHtml;

      document.getElementById("wizard-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const formData = new FormData(e.target);
        const answers = {};
        for (let [k, v] of formData.entries()) {
          answers[k] = v;
        }

        wizardBody.innerHTML = `<div class="spinner"></div><p style="text-align:center;">Synthesizing cold-start profile...</p>`;
        
        const recRes = await fetch("/api/cold-start/recommend", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ answers: answers, top_k: 4 })
        });
        const recData = await recRes.json();
        
        modalColdStart.classList.add("hidden");
        
        // Update banner
        bannerName.textContent = "Cold-Start Survey Shopper";
        bannerDesc.textContent = `Custom wizard answers: ${answers.category || ''} | ${answers.primary_use || ''}`;
        bannerColdTag.textContent = "DYNAMIC COLD START";
        bannerColdTag.className = "tag tag-cold";
        bannerQuery.textContent = `"${answers.category} for ${answers.primary_use}"`;
        bannerBudget.textContent = `${answers.max_budget || 'Flexible'}`;
        bannerHistory.innerHTML = `<span class="chip">Wizard Synthesized</span>`;

        renderRecommendations(recData.recommendations || []);
      });

    } catch (err) {
      console.error("Wizard error:", err);
    }
  }

  function renderCatalogueModal() {
    modalCat.classList.remove("hidden");
    filterCatalogueModal();
  }

  function filterCatalogueModal() {
    const query = catSearch.value.toLowerCase();
    const catFilter = catCategorySelect.value.toLowerCase();

    let filtered = allProducts.filter(p => {
      const matchCat = !catFilter || p.category.toLowerCase() === catFilter;
      const matchText = !query || p.name.toLowerCase().includes(query) || (p.tags || []).some(t => t.toLowerCase().includes(query));
      return matchCat && matchText;
    });

    catalogueGrid.innerHTML = "";
    filtered.forEach(p => {
      const card = document.createElement("div");
      card.className = "cat-item-card";
      card.innerHTML = `
        <div class="cat-item-title">${p.name}</div>
        <div style="font-size:12px; color:var(--accent-green); font-weight:700; margin-bottom:4px;">$${p.price.toFixed(2)}</div>
        <div style="font-size:11px; color:var(--text-muted);">${p.brand} • ${p.category}</div>
        <div style="font-size:11px; margin-top:6px; color:#cbd5e1;">⭐ ${p.rating} (${p.review_count} reviews)</div>
      `;
      catalogueGrid.appendChild(card);
    });
  }
});
