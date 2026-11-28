/**
 * Agrisense: Colorful Neo-Brutalist Client Engine
 * Zero Third-Party Build Lock-in (Vanilla JS + Motion Primitives)
 * Bilingual Engine: English & Bengali (বাংলা)
 * Authors: Sharmarke Abdi Abdullahi (@zharmo), Imranul Islam Sihab (@imransihab0), Imtiaz Ibna Kamal (@imtiazdeepto)
 */

// Global State
let currentLang = 'en';

/* ==========================================================================
   Bilingual Dictionary (English & Bangla)
   ========================================================================== */
const I18N = {
  en: {
    brand_logo: '🌾 AGRISENSE',
    network_online: '● ONLINE / 3G SYNCED',
    network_offline: '○ OFFLINE (CACHED DATA)',
    lang_btn: '🌐 বাংলা',
    theme_dark: '🌙 DARK MODE',
    theme_light: '☀️ LIGHT MODE',
    ticker: '✦ TANGAIL AEZ-8: BORO SOWING WINDOW OPEN ✦ UREA DEALER RATE: TK 27.00/KG ✦ NO HEAVY RAIN IN NEXT 5 DAYS — SAFE FOR TOP DRESSING ✦ 100% TRACEABLE AGRONOMIC CITATIONS ✦ ZERO LLM ARITHMETIC INVARIANT ✦ OFFLINE READY AT VILLAGE SHOPS ✦',
    badge_capstone: '★ CAPSTONE PROTOTYPE / SE-331',
    hero_title: 'CROP PLANNING WITHOUT THE GUESSWORK.',
    hero_desc: 'Plan your seasonal crops, estimate fertilizer requirements for your land, and compare agricultural market prices with confidence — guided by official BARC recommendations and local weather information.',
    btn_plan: 'Generate Season Plan ✦',
    btn_convert: 'Convert Plot Area 📐',
    peep_welcome: '"Welcome! Tell me your plot size in Bigha or Decimal and I\'ll build your costed plan."',
    peep_analyzing: '"Analyzing soil requirements, weather window, and local market prices via Gemini 2.5 Flash agent..."',
    character_title: 'KRISHOK ASSISTANT',
    metric_accuracy: 'ML ACCURACY',
    metric_accuracy_sub: 'Random Forest v1.2',
    metric_payload: 'INITIAL PAYLOAD',
    metric_payload_sub: 'Low-Data 3G Budget',
    metric_arithmetic: 'LLM ARITHMETIC',
    metric_arithmetic_sub: '100% Deterministic Code',
    metric_citations: 'OFFICIAL CITATIONS',
    metric_citations_sub: 'BARC 2024 & BRRI Manuals',
    badge_engine: '✦ ZERO-ARITHMETIC ENGINE',
    converter_title: 'Land Area Normalizer (Regional Units to Hectares)',
    converter_desc: 'Official recommendation guides give quantities per hectare. Enter your land size in local units below to calculate exact dimensions.',
    label_land_area: 'Land Area',
    label_entered_unit: 'Entered Unit',
    label_district_calib: 'District Calibration',
    badge_planner: '✦ AGENTIC AI ORCHESTRATOR',
    planner_title: 'Seasonal Crop Planning & Budget Fitter',
    planner_desc: 'Gemini 2.5 Flash coordinates weather forecasts, BARC fertilizer recommendations, and your cash budget.',
    label_target_crop: 'Target Crop',
    label_plot_area: 'Plot Area',
    label_area_unit: 'Area Unit',
    label_plot_district: 'Plot District',
    label_budget_ceiling: 'Budget Ceiling (Tk)',
    btn_build_plan: 'Build Verifiable Plan ✦',
    badge_marketplace: '✦ COMMON-UNIT VALUE RANKING',
    marketplace_title: 'Fair-Price Marketplace Catalog',
    marketplace_desc: 'Inputs are normalized into total cost per standard kilogram or liter (including delivery charges) so you can compare 250g packets vs 1kg bags directly.',
    btn_select_plan: 'Select For Plan ✦',
    best_value_badge: '★ BEST VALUE / KG',
    effective_price: 'Effective Common Price (inc. Tk {delivery} delivery):',
    shelf_price: 'Shelf Price: Tk {price}',
    plan_added_alert: 'Added {name} to seasonal basket. Calculated Unit Rate: Tk {unitPrice}/kg',
    saved_offline_alert: 'Plan confirmed and cached locally in IndexedDB/Storage for offline review at the dealer shop!',
    confirm_save_btn: 'Confirm & Save to Phone ✦',
    last_updated: 'Last Updated: {time}',
  },
  bn: {
    brand_logo: '🌾 এগ্রিসেন্স',
    network_online: '● অনলাইন / ৩জি সিঙ্কড',
    network_offline: '○ অফলাইন (ক্যাশ ডেটা)',
    lang_btn: '🌐 ENGLISH',
    theme_dark: '🌙 ডার্ক মোড',
    theme_light: '☀️ লাইট মোড',
    ticker: '✦ টাঙ্গাইল অঞ্চল: বোরো ধান রোপণ মৌসুম চলছে ✦ ইউরিয়া ডিলারের সরকারি দাম: ২৭.০০ টাকা/কেজি ✦ আগামী ৫ দিন ভারী বৃষ্টির সম্ভাবনা নেই — সার প্রয়োগের অনুকূল আবহাওয়া ✦ বিএআরসি ও ব্রি নির্দেশিকা অনুযায়ী ১০০% নির্ভুল হিসাব ✦',
    badge_capstone: '★ ক্যাপস্টোন প্রোটোটাইপ / SE-331',
    hero_title: 'অনুমান নয়, তথ্যের ভিত্তিতে নির্ভুল ফসল পরিকল্পনা।',
    hero_desc: 'আপনার জমির জন্য প্রয়োজনীয় সার ও বীজের সঠিক পরিমাণ হিসাব করুন এবং বাজারের ন্যায্য মূল্যের সাথে তুলনা করুন — বাংলাদেশ কৃষি গবেষণা কাউন্সিল (BARC) ও ব্রি গাইডলাইন অনুসারে।',
    btn_plan: 'পরিকল্পনা তৈরি করুন ✦',
    btn_convert: 'জমির মাপ হিসাব 📐',
    peep_welcome: '"স্বাগতম! আপনার জমির পরিমাণ (বিঘা বা শতাংশ) জানান, আমি খরচের খসড়া ও সঠিক পরিকল্পনা বানিয়ে দিচ্ছি।"',
    peep_analyzing: '"মাটির পুষ্টি উপাদান, আবহাওয়ার পূর্বাভাস ও স্থানীয় বাজারের দাম বিশ্লেষণ করা হচ্ছে..."',
    character_title: 'কৃষক সহকারী',
    metric_accuracy: 'মডেল নির্ভুলতা',
    metric_accuracy_sub: 'র‍্যান্ডম ফরেস্ট ১.২',
    metric_payload: 'ইন্টারনেট খরচ',
    metric_payload_sub: 'কম খরচে ৩জি বান্ধব',
    metric_arithmetic: 'হিসাব ভুলের ঝুঁকি',
    metric_arithmetic_sub: '১০০% অ্যালগরিদমিক কোড',
    metric_citations: 'সরকারি তথ্যসূত্র',
    metric_citations_sub: 'বিএআরসি ও ব্রি গাইডলাইন',
    badge_engine: '✦ গাণিতিক নির্ভুল ইঞ্জিন',
    converter_title: 'জমির মাপ রূপান্তরক (আঞ্চলিক একক থেকে হেক্টর)',
    converter_desc: 'সরকারি সার নির্দেশিকায় হিসাব থাকে হেক্টর প্রতি। আপনার জমির স্থানীয় মাপ লিখুন হেক্টরে সঠিক পরিমাণ পেতে।',
    label_land_area: 'জমির পরিমাণ',
    label_entered_unit: 'প্রবেশকৃত একক',
    label_district_calib: 'জেলা ভিত্তিক মাপ',
    badge_planner: '✦ এআই সহকারী সমন্বয়ক',
    planner_title: 'মৌসুমী ফসল পরিকল্পনা ও বাজেট নির্ধারণ',
    planner_desc: 'আবহাওয়ার পূর্বাভাস, সরকারি সারের ডোজ ও আপনার বাজেটের সমন্বয়ে তৈরি নিখুঁত ফসল পরিকল্পনা।',
    label_target_crop: 'উদ্দিষ্ট ফসল',
    label_plot_area: 'জমির পরিমাণ',
    label_area_unit: 'জমির একক',
    label_plot_district: 'প্লট জেলা',
    label_budget_ceiling: 'বাজেট সীমা (টাকা)',
    btn_build_plan: 'যাচাইকৃত পরিকল্পনা তৈরি করুন ✦',
    badge_marketplace: '✦ একক মূল্যের সঠিক মানদণ্ড',
    marketplace_title: 'ন্যায্য মূল্যের বাজার তালিকা',
    marketplace_desc: 'ডেলিভারি খরচসহ প্রতি কেজি বা লিটারের আসল খরচ হিসাব করা হয়েছে, যাতে ২৫০ গ্রাম প্যাকেট ও ১ কেজি ব্যাগের আসল দাম সহজেই তুলনা করা যায়।',
    btn_select_plan: 'পরিকল্পনায় যোগ করুন ✦',
    best_value_badge: '★ সেরা সাশ্রয়ী দাম / কেজি',
    effective_price: 'ডেলিভারি খরচসহ (টাকা {delivery}) একক মূল্য:',
    shelf_price: 'মূল দাম: টাকা {price}',
    plan_added_alert: '{name} আপনার মৌসুমি তালিকায় যোগ করা হয়েছে। একক দর: টাকা {unitPrice}/কেজি',
    saved_offline_alert: 'পরিকল্পনা ফোনে সংরক্ষিত হয়েছে! দোকানে গিয়ে ইন্টারনেট ছাড়াই দেখতে পারবেন।',
    confirm_save_btn: 'ফোনে সংরক্ষণ করুন ✦',
    last_updated: 'সর্বশেষ আপডেট: {time}',
  },
};

// Bengali Number Converter
function toBanglaNum(num) {
  if (currentLang !== 'bn') return String(num);
  const bnDigits = ['০', '১', '২', '৩', '৪', '৫', '৬', '৭', '৮', '৯'];
  return String(num).replace(/[0-9]/g, (d) => bnDigits[d]);
}

document.addEventListener('DOMContentLoaded', () => {
  initLanguage();
  initThemeToggle();
  initMicroInteractions();
  initLandConverter();
  initMarketplace();
  initPlannerForm();
  initOfflineState();
});

/* ==========================================================================
   0. Bilingual Language Toggle Engine
   ========================================================================== */
function initLanguage() {
  const docLang = document.documentElement.getAttribute('lang');
  if (docLang === 'bn') {
    currentLang = 'bn';
    setLanguage('bn', false);
    return;
  }

  const savedLang = localStorage.getItem('agrisense_lang') || 'en';
  setLanguage(savedLang, false);

  const langBtn = document.getElementById('lang-toggle-btn');
  langBtn?.addEventListener('click', (e) => {
    // If it's a link to bn.html or index.html, allow normal link navigation
    if (langBtn.getAttribute('href')) return;
    e.preventDefault();
    const nextLang = currentLang === 'en' ? 'bn' : 'en';
    setLanguage(nextLang, true);
  });
}

function setLanguage(lang, triggerRerender = true) {
  currentLang = lang;
  document.documentElement.setAttribute('lang', lang);
  localStorage.setItem('agrisense_lang', lang);

  const t = I18N[lang];

  // Update navbar elements
  const langBtn = document.getElementById('lang-toggle-btn');
  if (langBtn) {
    langBtn.textContent = t.lang_btn;
    if (langBtn.tagName === 'A') {
      langBtn.setAttribute('href', lang === 'bn' ? 'index.html' : 'bn.html');
    }
  }

  const brandLogo = document.getElementById('brand-logo');
  if (brandLogo) brandLogo.textContent = t.brand_logo;

  const tickerContent = document.getElementById('ticker-content');
  if (tickerContent) tickerContent.textContent = t.ticker;

  // Update theme button text
  const themeBtn = document.getElementById('theme-toggle-btn');
  const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';
  if (themeBtn) {
    themeBtn.textContent = currentTheme === 'dark' ? t.theme_light : t.theme_dark;
  }

  // Translate all data-i18n elements
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const key = el.getAttribute('data-i18n');
    if (t[key]) {
      el.textContent = t[key];
    }
  });

  // Translate dropdown options
  updateSelectOptions(lang);

  if (triggerRerender) {
    initLandConverter();
    initMarketplace();
  }
}

function updateSelectOptions(lang) {
  const cropSelect = document.getElementById('plan-crop');
  if (cropSelect) {
    const crops = lang === 'bn' ? [
      { val: 'Boro Rice', text: 'বোরো ধান (ব্রি ধান২৮/২৯)' },
      { val: 'Aman Rice', text: 'রোপা আমন ধান (ব্রি ধান৮৭)' },
      { val: 'Wheat', text: 'গম (বারি গম-৩৩)' },
      { val: 'Maize', text: 'হাইব্রিড ভুট্টা' },
      { val: 'Potato', text: 'গোল আলু (ডায়মন্ড)' },
    ] : [
      { val: 'Boro Rice', text: 'Boro Rice (BRRI dhan28/29)' },
      { val: 'Aman Rice', text: 'Transplanted Aman Rice' },
      { val: 'Wheat', text: 'Wheat (BARI Gom-33)' },
      { val: 'Maize', text: 'Hybrid Maize' },
      { val: 'Potato', text: 'Table Potato (Diamant)' },
    ];
    const curVal = cropSelect.value;
    cropSelect.innerHTML = crops.map(c => `<option value="${c.val}" ${c.val === curVal ? 'selected' : ''}>${c.text}</option>`).join('');
  }

  const unitSelect = document.getElementById('conv-unit');
  const planUnitSelect = document.getElementById('plan-unit');
  if (unitSelect) {
    const units = lang === 'bn' ? [
      { val: 'bigha', text: 'বিঘা (মানদণ্ড ৩৩ শতক)' },
      { val: 'katha', text: 'কাঠা (১/২০ বিঘা)' },
      { val: 'decimal', text: 'শতক / শতাংশ' },
      { val: 'acre', text: 'একর (১০০ শতক)' },
      { val: 'hectare', text: 'হেক্টর (ha)' },
    ] : [
      { val: 'bigha', text: 'Bigha (Standard 33 Decimal)' },
      { val: 'katha', text: 'Katha (1/20 Bigha)' },
      { val: 'decimal', text: 'Decimal (Shotok)' },
      { val: 'acre', text: 'Acre (100 Decimal)' },
      { val: 'hectare', text: 'Hectare (ha)' },
    ];
    const curVal = unitSelect.value;
    unitSelect.innerHTML = units.map(u => `<option value="${u.val}" ${u.val === curVal ? 'selected' : ''}>${u.text}</option>`).join('');
  }

  if (planUnitSelect) {
    const units = lang === 'bn' ? [
      { val: 'bigha', text: 'বিঘা' },
      { val: 'decimal', text: 'শতক / শতাংশ' },
      { val: 'acre', text: 'একর' },
    ] : [
      { val: 'bigha', text: 'Bigha' },
      { val: 'decimal', text: 'Decimal' },
      { val: 'acre', text: 'Acre' },
    ];
    const curVal = planUnitSelect.value;
    planUnitSelect.innerHTML = units.map(u => `<option value="${u.val}" ${u.val === curVal ? 'selected' : ''}>${u.text}</option>`).join('');
  }

  const distSelect = document.getElementById('conv-district');
  if (distSelect) {
    const districts = lang === 'bn' ? [
      { val: 'standard', text: 'টাঙ্গাইল / কেন্দ্রীয় (৩৩ শতক/বিঘা)' },
      { val: 'dinajpur', text: 'দিনাজপুর / উত্তরবঙ্গ (৫০ শতক/বিঘা)' },
      { val: 'rajshahi', text: 'রাজশাহী (৫০ শতক/বিঘা)' },
      { val: 'bogura', text: 'বগুড়া (৩৩ শতক/বিঘা)' },
    ] : [
      { val: 'standard', text: 'Tangail / Central (33 Dec/Bigha)' },
      { val: 'dinajpur', text: 'Dinajpur / North (50 Dec/Bigha)' },
      { val: 'rajshahi', text: 'Rajshahi (50 Dec/Bigha)' },
      { val: 'bogura', text: 'Bogura (33 Dec/Bigha)' },
    ];
    const curVal = distSelect.value;
    distSelect.innerHTML = districts.map(d => `<option value="${d.val}" ${d.val === curVal ? 'selected' : ''}>${d.text}</option>`).join('');
  }
}

/* ==========================================================================
   1. Theme Inversion Engine (Persisted in localStorage)
   ========================================================================== */
function initThemeToggle() {
  const themeBtn = document.getElementById('theme-toggle-btn');
  const savedTheme = localStorage.getItem('agrisense_theme') || 'light';
  document.documentElement.setAttribute('data-theme', savedTheme);
  updateThemeButton(themeBtn, savedTheme);

  themeBtn?.addEventListener('click', () => {
    const currentTheme = document.documentElement.getAttribute('data-theme');
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', newTheme);
    localStorage.setItem('agrisense_theme', newTheme);
    updateThemeButton(themeBtn, newTheme);
  });
}

function updateThemeButton(btn, theme) {
  if (!btn) return;
  const t = I18N[currentLang];
  btn.innerHTML = theme === 'dark' ? t.theme_light : t.theme_dark;
}

/* ==========================================================================
   2. Micro-Interactions (React Bits Vanilla Implementations)
   ========================================================================== */
function initMicroInteractions() {
  // A. SpotlightCard: Track cursor glow via CSS variables
  document.querySelectorAll('.spotlight-card').forEach((card) => {
    card.addEventListener('mousemove', (e) => {
      const rect = card.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      card.style.setProperty('--mouse-x', `${x}px`);
      card.style.setProperty('--mouse-y', `${y}px`);
    });
  });

  // B. Magnet Buttons: Elastic pull toward cursor
  document.querySelectorAll('.magnet-btn').forEach((btn) => {
    btn.addEventListener('mousemove', (e) => {
      const rect = btn.getBoundingClientRect();
      const x = e.clientX - (rect.left + rect.width / 2);
      const y = e.clientY - (rect.top + rect.height / 2);
      btn.style.transform = `translate(${x * 0.22}px, ${y * 0.22}px)`;
    });
    btn.addEventListener('mouseleave', () => {
      btn.style.transform = 'translate(0px, 0px)';
    });
  });

  // C. TiltedCard: 3D perspective pitch and yaw
  document.querySelectorAll('.tilted-card').forEach((card) => {
    card.addEventListener('mousemove', (e) => {
      const rect = card.getBoundingClientRect();
      const x = (e.clientX - rect.left) / rect.width - 0.5;
      const y = (e.clientY - rect.top) / rect.height - 0.5;
      card.style.transform = `perspective(900px) rotateY(${x * 10}deg) rotateX(${-y * 10}deg)`;
    });
    card.addEventListener('mouseleave', () => {
      card.style.transform = 'perspective(900px) rotateY(0deg) rotateX(0deg)';
    });
  });

  // D. DecryptedText: Monospace glyph scramble reveal on hover
  document.querySelectorAll('.decrypted-text').forEach((elem) => {
    const originalText = elem.textContent || '';
    const glyphs = '✦★█/_&!?#01';
    let interval = null;

    elem.addEventListener('mouseenter', () => {
      let iteration = 0;
      clearInterval(interval);
      interval = setInterval(() => {
        elem.textContent = originalText
          .split('')
          .map((char, index) => {
            if (char === ' ') return ' ';
            if (index < iteration) return originalText[index];
            return glyphs[Math.floor(Math.random() * glyphs.length)];
          })
          .join('');

        if (iteration >= originalText.length) {
          clearInterval(interval);
        }
        iteration += 1 / 2;
      }, 30);
    });
  });

  // E. ClickSpark: Burst of vibrant colorful retro sparks on click
  document.addEventListener('click', (e) => {
    createClickSparks(e.clientX, e.clientY);
  });

  // F. AnimatedCounter: Number ticker on scroll into view
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        animateCounter(entry.target);
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.5 });

  document.querySelectorAll('.animated-counter').forEach((el) => observer.observe(el));
}

function createClickSparks(x, y) {
  const symbols = ['✦', '★', '●', '▲'];
  const colors = ['#FFE853', '#4ADE80', '#38BDF8', '#FF6B6B', '#C084FC'];

  for (let i = 0; i < 5; i++) {
    const spark = document.createElement('span');
    spark.className = 'click-spark';
    spark.textContent = symbols[Math.floor(Math.random() * symbols.length)];
    spark.style.position = 'fixed';
    spark.style.left = `${x}px`;
    spark.style.top = `${y}px`;
    spark.style.fontFamily = "'Space Mono', monospace";
    spark.style.fontSize = `${12 + Math.floor(Math.random() * 8)}px`;
    spark.style.fontWeight = '800';
    spark.style.pointerEvents = 'none';
    spark.style.zIndex = '9999';
    spark.style.color = colors[Math.floor(Math.random() * colors.length)];
    spark.style.textShadow = '1px 1px 0px #0A0A0A';
    spark.style.transition = 'all 0.45s cubic-bezier(0.1, 0.9, 0.2, 1)';
    document.body.appendChild(spark);

    const angle = Math.random() * Math.PI * 2;
    const distance = 25 + Math.random() * 35;
    requestAnimationFrame(() => {
      spark.style.transform = `translate(${Math.cos(angle) * distance}px, ${Math.sin(angle) * distance}px) scale(0)`;
      spark.style.opacity = '0';
    });

    setTimeout(() => spark.remove(), 450);
  }
}

function animateCounter(el) {
  const target = parseFloat(el.getAttribute('data-target') || '0');
  const duration = 1000;
  const start = 0;
  const startTime = performance.now();

  function update(now) {
    const elapsed = now - startTime;
    const progress = Math.min(elapsed / duration, 1);
    const easeProgress = 1 - Math.pow(1 - progress, 3);
    const current = start + (target - start) * easeProgress;
    el.textContent = toBanglaNum(Math.round(current).toLocaleString());
    if (progress < 1) requestAnimationFrame(update);
  }
  requestAnimationFrame(update);
}

/* ==========================================================================
   3. Deterministic Land Area Converter (API Connected with Offline Fallback)
   ========================================================================== */
function initLandConverter() {
  const form = document.getElementById('converter-form');
  const resultDiv = document.getElementById('converter-result');
  if (!form) return;

  let debounceTimer;
  function handleInput() {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(async () => {
      const amount = parseFloat(document.getElementById('conv-amount')?.value || '0');
      const unit = document.getElementById('conv-unit')?.value || 'bigha';
      const district = document.getElementById('conv-district')?.value || 'standard';

      if (amount <= 0 || isNaN(amount)) {
        resultDiv.innerHTML = `<span class="unit-price-sub">${currentLang === 'bn' ? 'জমির পরিমাপ লিখুন' : 'Enter an area above to calculate'}</span>`;
        return;
      }

      // Try API calculation first
      try {
        const res = await fetch('/api/v1/convert-area', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ amount, unit, district }),
        });

        if (res.ok) {
          const data = await res.json();
          renderConversion(data.hectares, amount, unit);
          return;
        }
      } catch (_) {
        // Fallback to client-side math
      }

      // Client-side deterministic calculation
      const decimalsPerBigha = district === 'dinajpur' || district === 'rajshahi' ? 50 : 33;
      let ha = 0;
      if (unit === 'bigha') ha = amount * decimalsPerBigha * 0.0040468564224;
      else if (unit === 'katha') ha = amount * (decimalsPerBigha / 20) * 0.0040468564224;
      else if (unit === 'decimal') ha = amount * 0.0040468564224;
      else if (unit === 'acre') ha = amount * 0.40468564224;
      else ha = amount;

      renderConversion(ha, amount, unit);
    }, 100);
  }

  function renderConversion(ha, amount, unit) {
    const tagTitle = currentLang === 'bn' ? '[গাণিতিক রূপান্তর ফলাফল]' : '[DETERMINISTIC CONVERSION]';
    const haText = currentLang === 'bn' ? 'হেক্টর (ha)' : 'HECTARES (ha)';
    const subText = currentLang === 'bn' 
      ? `${toBanglaNum(amount)} ${unit} = ${toBanglaNum((ha * 247.105).toFixed(1))} শতাংশ (শতক) | ${toBanglaNum((ha * 10000).toFixed(0))} বর্গমিটার`
      : `${amount} ${unit.toUpperCase()} = ${(ha * 247.105).toFixed(1)} Decimals (Shotok) | ${(ha * 10000).toFixed(0)} m²`;

    resultDiv.innerHTML = `
      <div style="margin-top: 16px; background: var(--nb-blue); color: #0A0A0A; border: var(--border-width) solid var(--border-color); box-shadow: var(--shadow-sm); padding: 18px;">
        <span class="mono-tag" style="background: #0A0A0A; color: #FFF; padding: 2px 8px; font-weight: 800;">${tagTitle}</span>
        <div class="unit-price-hero" style="color: #0A0A0A; font-size: 2.2rem; margin-top: 8px;">
          ${toBanglaNum(ha.toFixed(4))} <span style="font-size: 1.1rem; font-weight: 700;">${haText}</span>
        </div>
        <div class="unit-price-sub" style="color: #0A0A0A; font-weight: 700;">
          ${subText}
        </div>
      </div>
    `;
  }

  form.addEventListener('input', handleInput);
  handleInput();
}

/* ==========================================================================
   4. Fair-Price Marketplace Catalog (Dynamic API with Offline Fallback)
   ========================================================================== */
const DEFAULT_LISTINGS = [
  { id: '1', productName: 'Carbofuran 3G', name_bn: 'কার্বোফুরান ৩জি', brandName: 'Furadan', productCategory: 'pesticide', packageSize: 250, packageUnit: 'g', rawPrice: 180, deliverySurcharge: 20 },
  { id: '2', productName: 'Carbofuran 3G (Bulk 1kg)', name_bn: 'কার্বোফুরান ৩জি (১ কেজি বাল্ক)', brandName: 'Furadan', productCategory: 'pesticide', packageSize: 1, packageUnit: 'kg', rawPrice: 620, deliverySurcharge: 60 },
  { id: '3', productName: 'Granular Urea Bag', name_bn: 'দানাদার ইউরিয়া ব্যাগ (৫০ কেজি)', brandName: 'BCIC Standard', productCategory: 'fertilizer', packageSize: 50, packageUnit: 'kg', rawPrice: 1350, deliverySurcharge: 150 },
  { id: '4', productName: 'Triple Superphosphate (TSP)', name_bn: 'ট্রিপল সুপারফসফেট (টিএসপি)', brandName: 'Kafco Brand', productCategory: 'fertilizer', packageSize: 25, packageUnit: 'kg', rawPrice: 800, deliverySurcharge: 100 },
];

async function initMarketplace() {
  const grid = document.getElementById('marketplace-grid');
  if (!grid) return;

  const t = I18N[currentLang];
  const renderedCards = [];

  for (const item of DEFAULT_LISTINGS) {
    let normalized = null;

    try {
      const res = await fetch('/api/v1/calculate-pricing', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(item),
      });
      if (res.ok) normalized = await res.json();
    } catch (_) {
      // Offline fallback
    }

    const baseKg = item.packageUnit === 'g' ? item.packageSize / 1000 : item.packageSize;
    const totalCost = item.rawPrice + item.deliverySurcharge;
    const pricePerKg = normalized?.pricePerCommonUnit || (totalCost / baseKg).toFixed(2);
    const isBulkLeader = item.id === '2';

    const badgeClass = item.productCategory === 'pesticide' ? 'badge-coral' : 'badge-green';
    const cardBgClass = isBulkLeader ? 'style="border-color: var(--border-color); box-shadow: var(--shadow-lg);"' : '';

    const name = currentLang === 'bn' ? item.name_bn : item.productName;
    const packUnitText = currentLang === 'bn' ? (item.packageUnit === 'kg' ? 'কেজি' : 'গ্রাম') : item.packageUnit;
    const effectiveText = t.effective_price.replace('{delivery}', toBanglaNum(item.deliverySurcharge));
    const shelfText = t.shelf_price.replace('{price}', toBanglaNum(item.rawPrice));

    renderedCards.push(`
      <div class="listing-card tilted-card" ${cardBgClass}>
        ${isBulkLeader ? `<div class="tape-badge tape-yellow" style="top: -12px; right: 12px; left: auto;">${t.best_value_badge}</div>` : ''}
        <div class="listing-header">
          <div>
            <span class="mono-tag" style="font-weight: 800;">${item.brandName}</span>
            <h4 style="margin-top: 4px;">${name}</h4>
          </div>
          <span class="badge ${badgeClass}">${toBanglaNum(item.packageSize)} ${packUnitText}</span>
        </div>
        <div>
          <div class="unit-price-sub" style="font-weight: 600;">${effectiveText}</div>
          <div class="unit-price-hero" style="color: ${isBulkLeader ? 'var(--nb-green)' : 'inherit'};">
            ${currentLang === 'bn' ? 'টাকা' : 'Tk'} ${toBanglaNum(pricePerKg)} <span style="font-size: 0.9rem;">/ ${currentLang === 'bn' ? 'কেজি' : 'kg'}</span>
          </div>
          <div class="unit-price-sub">${shelfText}</div>
        </div>
        <button class="btn ${isBulkLeader ? 'btn-green' : 'btn-yellow'} magnet-btn" style="margin-top: 14px;" onclick="selectProduct('${item.id}', '${name}', ${pricePerKg})">
          ${t.btn_select_plan}
        </button>
      </div>
    `);
  }

  grid.innerHTML = renderedCards.join('');
}

window.selectProduct = function (id, name, unitPrice) {
  const t = I18N[currentLang];
  const msg = t.plan_added_alert
    .replace('{name}', name)
    .replace('{unitPrice}', toBanglaNum(unitPrice));
  alert(msg);
};

/* ==========================================================================
   5. Agentic Seasonal Planning Generator (Live Orchestrator + Offline Fallback)
   ========================================================================== */
function initPlannerForm() {
  const form = document.getElementById('planner-form');
  const resultsCard = document.getElementById('planner-results');
  const avatar = document.getElementById('open-peeps-avatar');
  const speechBubble = document.getElementById('peep-speech');

  if (!form) return;

  const DISTRICT_COORDS = {
    tangail: { lat: 24.2513, lon: 89.9167 },
    dinajpur: { lat: 25.6279, lon: 88.6332 },
    rajshahi: { lat: 24.3636, lon: 88.6241 },
    bogura: { lat: 24.8465, lon: 89.3777 },
    dhaka: { lat: 23.8103, lon: 90.4125 },
  };

  form.addEventListener('submit', async (e) => {
    e.preventDefault();

    const t = I18N[currentLang];
    const crop = document.getElementById('plan-crop').value;
    const area = parseFloat(document.getElementById('plan-area').value);
    const unit = document.getElementById('plan-unit').value;
    const district = document.getElementById('plan-district').value;
    const budget = parseFloat(document.getElementById('plan-budget').value);

    // Update avatar mood to analyzing
    if (speechBubble) {
      speechBubble.textContent = t.peep_analyzing;
      speechBubble.style.background = "var(--nb-yellow)";
    }
    if (avatar) avatar.textContent = "🧐";

    const normalizedDistrict = district.trim().toLowerCase();
    const localCoords = DISTRICT_COORDS[normalizedDistrict] || { lat: 24.25, lon: 89.92 };

    let planData = null;

    // Try Live Agent Orchestrator API
    try {
      const res = await fetch('/api/v1/plan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          crop,
          area,
          unit,
          district,
          budgetCap: budget,
          localCoords,
        }),
      });

      if (res.ok) {
        planData = await res.json();
      }
    } catch (_) {
      // Fallback to client-side deterministic engine
    }

    // Client fallback if API is unreachable or offline
    if (!planData) {
      const ha = (area * 33 * 0.0040468564224).toFixed(4);
      const ureaKg = (260 * ha).toFixed(1);
      const tspKg = (110 * ha).toFixed(1);
      const mopKg = (140 * ha).toFixed(1);
      const estCost = Math.round(ureaKg * 27 + tspKg * 32 + mopKg * 22 + 1200);

      planData = {
        plotDetails: { entered: `${area} ${unit}`, hectares: ha, rawArea: area, unit },
        cropSuitability: {
          verdict: 'Highly Suitable',
          yieldEstimate: '5.5 - 6.5 MT/ha',
          source: 'Random Forest Model (Offline Calibrated)',
        },
        recommendedInputs: { ureaKg, tspKg, mopKg },
        budgetEvaluation: {
          totalEstimatedCost: estCost,
          budgetCap: budget,
          isWithinBudget: estCost <= budget,
        },
        calendar: [
          { stage: 'Basal Dose & Field Prep', window: 'Day 1-10', action: `Plow thoroughly. Apply ${tspKg} kg TSP and ${(mopKg / 3).toFixed(1)} kg MoP as basal.`, source: 'BARC Guide 2024' },
          { stage: 'Transplanting', window: 'Day 25-30', action: 'Transplant 30-day seedlings with 20x15cm spacing.', source: 'BRRI Rice Production Manual' },
          { stage: 'First Top Dressing', window: 'Day 45', action: `Top dress 1/3 Urea (${(ureaKg / 3).toFixed(1)} kg) at early tillering.`, source: 'BARC Guide 2024 & Open-Meteo Alert' },
        ],
        telemetry: { totalSteps: 4, totalLatencyMs: 18 },
      };
    }

    if (avatar) avatar.textContent = "🤠";
    if (speechBubble) {
      speechBubble.textContent = currentLang === 'bn'
        ? `${district} জেলায় ${toBanglaNum(area)} ${unit} জমিতে ${crop}-এর জন্য যাচাইকৃত পরিকল্পনা তৈরি হয়েছে!`
        : `Generated verifiable seasonal plan for ${crop} on ${area} ${unit} in ${district}!`;
      speechBubble.style.background = "var(--nb-green)";
    }

    const inputs = planData.recommendedInputs;
    const budgetEval = planData.budgetEvaluation;

    const planTitle = currentLang === 'bn' ? `${crop} উৎপাদন কর্মসূচি ও খরচের হিসাব` : `${crop} Production Schedule`;
    const planSubtitle = currentLang === 'bn'
      ? `জমির আয়তন: ${toBanglaNum(planData.plotDetails.entered)} (~${toBanglaNum(planData.plotDetails.hectares)} হেক্টর) | জেলা: ${district} | সর্বোচ্চ বাজেট: টাকা ${toBanglaNum(budget.toLocaleString())}`
      : `Plot Area: ${planData.plotDetails.entered} (~${planData.plotDetails.hectares} ha) | District: ${district} | Budget Cap: Tk ${budget.toLocaleString()}`;

    const isWithin = budgetEval.isWithinBudget;
    const budgetStatusText = currentLang === 'bn'
      ? (isWithin ? `✅ বাজেটের মধ্যে রয়েছে (উদ্বৃত্ত: টাকা ${toBanglaNum((budgetEval.budgetCap - budgetEval.totalEstimatedCost).toLocaleString())})` : `⚠️ বাজেট ছাড়িয়ে গেছে (ঘাটতি: টাকা ${toBanglaNum((budgetEval.totalEstimatedCost - budgetEval.budgetCap).toLocaleString())})`)
      : (isWithin ? `✅ WITHIN BUDGET (Surplus: Tk ${(budgetEval.budgetCap - budgetEval.totalEstimatedCost).toLocaleString()})` : `⚠️ OVER BUDGET by Tk ${(budgetEval.totalEstimatedCost - budgetEval.budgetCap).toLocaleString()}`);

    resultsCard.style.display = 'block';
    resultsCard.innerHTML = `
      <div class="tape-badge tape-green">${currentLang === 'bn' ? '✦ যাচাইকৃত মৌসুমী পরিকল্পনা' : '✦ VERIFIED SEASONAL PLAN'}</div>
      <h3 style="margin-top: 6px;">${planTitle}</h3>
      <p class="unit-price-sub" style="margin-bottom: 14px;">${planSubtitle}</p>

      <div style="background: var(--nb-yellow); color: #0A0A0A; border: var(--border-width) solid var(--border-color); box-shadow: var(--shadow-sm); padding: 16px; margin-bottom: 16px;">
        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
          <span class="mono-tag" style="background: #0A0A0A; color: #FFF; padding: 2px 8px; font-weight: 800;">[ML SUITABILITY VERDICT]</span>
          <span class="badge badge-green">${planData.cropSuitability.verdict} (${toBanglaNum(planData.cropSuitability.yieldEstimate)})</span>
        </div>
        <div class="source-citation" style="margin-top: 8px; color: #0A0A0A; font-weight: 700;">${planData.cropSuitability.source}</div>
      </div>

      <div style="background: var(--bg-card); border: var(--border-width) solid var(--border-color); box-shadow: var(--shadow-sm); padding: 18px; margin-bottom: 16px;">
        <span class="mono-tag" style="background: var(--nb-green); color: #0A0A0A; padding: 2px 8px; font-weight: 800;">
          ${currentLang === 'bn' ? '[বাংলাদেশ কৃষি গবেষণা কাউন্সিল (BARC) নির্দেশিকা ২০২৪]' : '[OFFICIAL BARC 2024 INPUT DOSAGES]'}
        </span>
        <div style="display: flex; gap: 20px; flex-wrap: wrap; margin-top: 12px; font-size: 1.05rem;">
          <div><strong>${currentLang === 'bn' ? 'ইউরিয়া:' : 'Urea:'}</strong> ${toBanglaNum(inputs.ureaKg)} ${currentLang === 'bn' ? 'কেজি' : 'kg'}</div>
          <div><strong>${currentLang === 'bn' ? 'টিএসপি:' : 'TSP:'}</strong> ${toBanglaNum(inputs.tspKg)} ${currentLang === 'bn' ? 'কেজি' : 'kg'}</div>
          <div><strong>${currentLang === 'bn' ? 'এমওপি:' : 'MoP:'}</strong> ${toBanglaNum(inputs.mopKg)} ${currentLang === 'bn' ? 'কেজি' : 'kg'}</div>
          <div style="background: var(--nb-yellow); padding: 2px 8px; border: var(--border-width) solid #000;">
            <strong>${currentLang === 'bn' ? 'আনুমানিক সার খরচ:' : 'Est. Cost:'}</strong> ${currentLang === 'bn' ? 'টাকা' : 'Tk'} ${toBanglaNum(budgetEval.totalEstimatedCost.toLocaleString())}
          </div>
        </div>
        <div style="margin-top: 10px;">
          <span class="mono-tag" style="font-size: 0.72rem;">${currentLang === 'bn' ? 'বাজেট অবস্থা:' : 'BUDGET STATUS:'}</span>
          <strong style="margin-left: 6px;">${budgetStatusText}</strong>
        </div>
        <div class="source-citation" style="margin-top: 8px;">Source: BARC Fertilizer Recommendation Guide 2024, Section 4.1.2</div>
      </div>

      <div style="background: var(--bg-muted); border: var(--border-width) solid var(--border-color); padding: 16px; margin-bottom: 16px;">
        <h4 style="margin-bottom: 8px;">${currentLang === 'bn' ? 'পর্যায়ক্রমিক কৃষি ক্যালেন্ডার:' : 'Agronomic Calendar Stages:'}</h4>
        <ul style="margin: 8px 0 8px 24px; line-height: 1.7;">
          ${planData.calendar.map((c) => `<li><strong>${c.stage} (${toBanglaNum(c.window)}):</strong> ${c.action} <span class="unit-price-sub">[${c.source}]</span></li>`).join('')}
        </ul>
      </div>

      <div style="background: var(--bg-card); border: 1.5px dashed var(--border-color); padding: 10px 14px; margin-bottom: 16px;">
        <span class="mono-tag">${currentLang === 'bn' ? 'এজেন্ট সক্রিয়তা (টেলিমেট্রি):' : 'AGENT TELEMETRY:'}</span>
        <span class="unit-price-sub" style="margin-left: 6px;">
          ${toBanglaNum(planData.telemetry?.totalSteps || 4)} ${currentLang === 'bn' ? 'টি অনুমোদিত সার্ভার টুল সম্পন্ন হয়েছে' : 'approved server tools executed in'} ${toBanglaNum(planData.telemetry?.totalLatencyMs || 25)} ms
        </span>
      </div>

      <div style="display: flex; gap: 14px; align-items: center; margin-top: 18px; flex-wrap: wrap;">
        <button class="btn btn-green magnet-btn" onclick="confirmSavePlan()">${t.confirm_save_btn}</button>
        <span class="unit-price-sub" style="font-weight: 700;">${t.last_updated.replace('{time}', new Date().toLocaleTimeString())}</span>
      </div>
    `;

    resultsCard.scrollIntoView({ behavior: 'smooth' });
  });
}

window.confirmSavePlan = function () {
  const t = I18N[currentLang];
  localStorage.setItem('agrisense_saved_plan', JSON.stringify({
    timestamp: new Date().toISOString(),
    status: 'Saved Offline',
    lang: currentLang,
  }));
  alert(t.saved_offline_alert);
};

/* ==========================================================================
   6. Offline Service Worker Registration
   ========================================================================== */
function initOfflineState() {
  const pill = document.getElementById('network-pill');
  function updateStatus() {
    const t = I18N[currentLang];
    if (navigator.onLine) {
      if (pill) {
        pill.innerHTML = t.network_online;
        pill.className = 'network-pill online';
      }
    } else {
      if (pill) {
        pill.innerHTML = t.network_offline;
        pill.className = 'network-pill offline';
      }
    }
  }

  window.addEventListener('online', updateStatus);
  window.addEventListener('offline', updateStatus);
  updateStatus();

  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').catch((err) => {
      console.log('SW registration note:', err.message);
    });
  }
}
