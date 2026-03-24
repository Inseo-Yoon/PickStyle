// 1. localhost 대신 127.0.0.1 사용 (DNS 오류 방지)
const API_BASE = "http://127.0.0.1:8000/api";
const IMAGE_BASE = "http://127.0.0.1:8000/images";

let state = {
    currentInfluencerId: null,
    currentFeedId: null,
    currentFeedItems: [],       // YOLO 감지된 아이템들
    currentPriceRange: "all",
    currentShop: "all",
    recommendations: [],
    wishlist: JSON.parse(localStorage.getItem("pickstyle_wishlist") || "[]"),
};

// 기본 이미지 경로 (uploaded_images/default.png 가 서버에 있어야 함)
const DEFAULT_IMG = `${IMAGE_BASE}/default.png`;

async function apiFetch(path, options = {}) {
    try {
        const res = await fetch(`${API_BASE}${path}`, {
            headers: { "Content-Type": "application/json" },
            ...options,
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return await res.json();
    } catch (err) {
        console.error("API Error:", err);
        return null;
    }
}

// ── 인플루언서 바 ─────────────────────────────────────────────────────────────
async function loadInfluencers() {
    const nav = document.getElementById("influencerNav");
    const data = await apiFetch("/influencers");
    if (!data) return;

    nav.innerHTML = data.map(inf => {
        // 프로필 이미지가 없거나 주소가 아니면 로컬 경로 사용
        const profileImg = inf.profile_img && inf.profile_img.startsWith('http') 
            ? inf.profile_img 
            : `${IMAGE_BASE}/${inf.profile_img || 'default.png'}`;

        return `
            <div class="profile-item" data-id="${inf.id}" onclick="loadFeed(${inf.id})">
                <img src="${profileImg}" class="profile-img" onerror="this.src='${DEFAULT_IMG}'">
                <div class="profile-name">${inf.name}</div>
            </div>
        `;
    }).join("");

    if (data.length > 0) loadFeed(data[0].id);
}

// ── 피드 로드 ─────────────────────────────────────────────────────────────────
async function loadFeed(influencerId) {
    state.currentInfluencerId = influencerId;
    document.querySelectorAll(".profile-item").forEach(el =>
        el.classList.toggle("active", parseInt(el.dataset.id) === influencerId)
    );
    const grid = document.getElementById("feedGrid");
    grid.innerHTML = Array(9).fill(`<div class="feed-item skeleton"></div>`).join("");

    const data = await apiFetch(`/feeds?influencer_id=${influencerId}`);
    if (!data || data.length === 0) {
        grid.innerHTML = `<div class="empty-state"><div class="emoji">📷</div><p>피드가 없습니다.</p></div>`;
        return;
    }

    grid.innerHTML = data.map(feed => {
        const feedImg = feed.image_url.startsWith('http') 
            ? feed.image_url 
            : `${IMAGE_BASE}/${feed.image_url}`;

        return `
            <div class="feed-item" onclick="openModal(${feed.id}, '${feedImg}')">
                <img src="${feedImg}" loading="lazy" onerror="this.src='${DEFAULT_IMG}'">
                <div class="overlay"></div>
            </div>
        `;
    }).join("");
}

// ── 모달 열기 ────────────────────────────────────────────────────────────────
async function openModal(feedId, imgSrc) {
    state.currentFeedId = feedId;
    state.recommendations = [];

    document.getElementById("modalImg").src = imgSrc;
    document.getElementById("styleModal").style.display = "flex";
    document.getElementById("tagArea").innerHTML = "";
    document.getElementById("recommendList").innerHTML =
        `<div class="empty-state"><div class="emoji">👆</div><p>위 사진에서 아이템을 클릭하세요</p></div>`;

    const items = await apiFetch(`/feeds/${feedId}/items`);
    if (!items || items.length === 0) return;

    state.currentFeedItems = items;

    const img = document.getElementById("modalImg");
    const tagArea = document.getElementById("tagArea");

    if (img.complete) drawBboxes(img, tagArea, items);
    else img.onload = () => drawBboxes(img, tagArea, items);
}

function drawBboxes(img, tagArea, items) {
    const scaleX = img.clientWidth  / img.naturalWidth;
    const scaleY = img.clientHeight / img.naturalHeight;

    tagArea.innerHTML = items.map((item, idx) => {
        const [x1, y1, x2, y2] = item.bbox;
        const left   = x1 * scaleX;
        const top    = y1 * scaleY;
        const width  = (x2 - x1) * scaleX;
        const height = (y2 - y1) * scaleY;

        const label = { top: "상의", bottom: "하의", outer: "아우터", acc: "액세서리" }[item.category] || item.category;

        return `
            <div class="bbox-box" style="left:${left}px;top:${top}px;width:${width}px;height:${height}px;"
                 onclick="loadItemRecommend(${item.id})">
                <span class="bbox-label">${label}</span>
            </div>
        `;
    }).join("");
}

async function loadItemRecommend(feedItemId) {
    document.querySelectorAll(".bbox-box").forEach(el => el.classList.remove("selected"));
    event.currentTarget.classList.add("selected");

    document.getElementById("recommendList").innerHTML =
        `<div class="skeleton" style="height:80px;margin-bottom:8px;"></div>`.repeat(4);

    const data = await apiFetch(`/recommend/item/${feedItemId}`);
    state.recommendations = data || [];
    renderRecommendations();
}

// ── 추천 렌더링 (오타 수정됨) ──────────────────────────────────────────────────
function renderRecommendations() {
    const list = document.getElementById("recommendList");
    let items = [...state.recommendations];

    if (state.currentPriceRange === "low")  items = items.filter(i => i.price <= 30000);
    if (state.currentPriceRange === "mid")  items = items.filter(i => i.price > 30000 && i.price <= 70000);
    if (state.currentPriceRange === "high") items = items.filter(i => i.price > 70000);
    if (state.currentShop !== "all") items = items.filter(i => i.shop === state.currentShop);

    if (items.length === 0) {
        list.innerHTML = `<div class="empty-state"><div class="emoji">🔍</div><p>조건에 맞는 상품이 없어요.</p></div>`;
        return;
    }

    list.innerHTML = items.map((item, idx) => {
        const isWished = state.wishlist.some(w => w.id === item.id);
        const similarity = Math.round(item.similarity_score * 100);
        
        // 추천 상품 이미지 경로 처리
        const itemImg = item.image_url.startsWith('http') 
            ? item.image_url 
            : `${IMAGE_BASE}/${item.image_url}`;

        return `
            <a class="rec-card" href="${item.product_url}" target="_blank" rel="noopener">
                <img src="${itemImg}" onerror="this.src='${DEFAULT_IMG}'">
                <div class="rec-info">
                    <span class="shop-badge">${item.shop}</span>
                    <div class="name">${item.name}</div>
                    <div class="price">${item.price.toLocaleString()}원</div>
                    <div class="similarity">유사도 ${similarity}%</div>
                </div>
                <button class="wish-btn ${isWished ? "active" : ""}"
                        onclick="toggleWishlist(event, ${idx})">
                    ${isWished ? "❤️" : "♡"}
                </button>
            </a>
        `;
    }).join("");
}

function toggleWishlist(event, idx) {
    event.preventDefault(); event.stopPropagation();
    const item = state.recommendations[idx];
    const existIdx = state.wishlist.findIndex(w => w.id === item.id);
    if (existIdx > -1) state.wishlist.splice(existIdx, 1);
    else state.wishlist.push(item);
    localStorage.setItem("pickstyle_wishlist", JSON.stringify(state.wishlist));
    renderRecommendations();
}

// 필터 및 모달 관련 함수들 (기존과 동일)
document.getElementById("priceFilter").addEventListener("click", e => {
    const btn = e.target.closest(".price-btn");
    if (!btn) return;
    document.querySelectorAll(".price-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    state.currentPriceRange = btn.dataset.range;
    renderRecommendations();
});

document.getElementById("shopFilter").addEventListener("click", e => {
    const btn = e.target.closest(".shop-btn");
    if (!btn) return;
    document.querySelectorAll(".shop-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    state.currentShop = btn.dataset.shop;
    renderRecommendations();
});

function closeModal() { document.getElementById("styleModal").style.display = "none"; }

function openWishlistModal() {
    const modal = document.getElementById("wishlistModal");
    const content = document.getElementById("wishlistContent");
    modal.style.display = "flex";
    if (state.wishlist.length === 0) {
        content.innerHTML = `<div class="empty-state"><div class="emoji">❤️</div><p>찜한 상품이 없습니다.</p></div>`;
        return;
    }
    content.innerHTML = state.wishlist.map(item => {
        const itemImg = item.image_url.startsWith('http') ? item.image_url : `${IMAGE_BASE}/${item.image_url}`;
        return `
            <a class="rec-card" href="${item.product_url}" target="_blank" rel="noopener">
                <img src="${itemImg}" onerror="this.src='${DEFAULT_IMG}'">
                <div class="rec-info">
                    <span class="shop-badge">${item.shop}</span>
                    <div class="name">${item.name}</div>
                    <div class="price">${item.price.toLocaleString()}원</div>
                </div>
            </a>
        `;
    }).join("");
}

function closeWishlistModal() { document.getElementById("wishlistModal").style.display = "none"; }
function goHome() { if (state.currentInfluencerId) loadFeed(state.currentInfluencerId); }

document.getElementById("styleModal").addEventListener("click", e => { if (e.target === e.currentTarget) closeModal(); });
document.getElementById("wishlistModal").addEventListener("click", e => { if (e.target === e.currentTarget) closeWishlistModal(); });

window.onload = loadInfluencers;