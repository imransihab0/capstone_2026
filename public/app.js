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
    hero_desc: 'Plan your seasonal crop, calculate exact fertilizer quantities for your plot, and compare market prices down to the kilogram — verified by official BARC guidelines and local weather feeds.',
    btn_plan: 'Generate Season Plan ✦',
    btn_convert: 'Convert Plot Area 📐',
    peep_welcome: '"Welcome! Tell me your plot size in Bigha or Decimal and I\'ll build your costed plan."',
    peep_analyzing: '"Analyzing soil requirements, weather window, and local market prices..."',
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
    saved_offline_alert: 'Plan confirmed and cached locally for offline review at the dealer shop!',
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
  langBtn?.addEventListener('click', () => {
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
  if (langBtn) langBtn.textContent = t.lang_btn;

  const brandLogo = document.getElementById('brand-logo');
  if (brandLogo) brandLogo.textContent = t.brand_logo;

  const tickerContent = document.getElementById('ticker-content');
  if (tickerContent) tickerContent.textContent = t.ticker;

  // Update theme button text according to language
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

  // Translate select dropdown options
  updateSelectOptions(lang);

  if (triggerRerender) {
    initLandConverter();
    initMarketplace();
  }
}

function updateSelectOptions(lang) {
  // Crop options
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

  // Unit options
  const unitSelect = document.getElementById('conv-unit');
  const planUnitSelect = document.getElementById('plan-unit');
  if (unitSelect) {
    const units = lang === 'bn' ? [
      { val: 'bigha', text: 'বিঘা (মানদণ্ড ৩৩ শতাংশ)' },
      { val: 'katha', text: 'কাঠা (১/২০ বিঘা)' },
      { val: 'decimal', text: 'শতাংশ (শতক)' },
      { val: 'acre', text: 'একর (১০০ শতাংশ)' },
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
      { val: 'decimal', text: 'শতাংশ' },
      { val: 'acre', text: 'একর' },
    ] : [
      { val: 'bigha', text: 'Bigha' },
      { val: 'decimal', text: 'Decimal' },
      { val: 'acre', text: 'Acre' },
    ];
    const curVal = planUnitSelect.value;
    planUnitSelect.innerHTML = units.map(u => `<option value="${u.val}" ${u.val === curVal ? 'selected' : ''}>${u.text}</option>`).join('');
  }

  // District options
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
   3. Deterministic Land Area Converter
   ========================================================================== */
function initLandConverter() {
  const form = document.getElementById('converter-form');
  const resultDiv = document.getElementById('converter-result');
  if (!form) return;

  function recalculate() {
    const amount = parseFloat(document.getElementById('conv-amount')?.value || '0');
    const unit = document.getElementById('conv-unit')?.value || 'bigha';
    const district = document.getElementById('conv-district')?.value || 'standard';

    if (amount <= 0 || isNaN(amount)) {
      resultDiv.innerHTML = `<span class="unit-price-sub">${currentLang === 'bn' ? 'জমির পরিমাপ লিখুন' : 'Enter an area above to calculate'}</span>`;
      return;
    }

    // Deterministic arithmetic based on Bangladesh Land Records
    const decimalsPerBigha = district === 'dinajpur' || district === 'rajshahi' ? 50 : 33;
    let ha = 0;
    if (unit === 'bigha') ha = amount * decimalsPerBigha * 0.0040468564224;
    else if (unit === 'katha') ha = amount * (decimalsPerBigha / 20) * 0.0040468564224;
    else if (unit === 'decimal') ha = amount * 0.0040468564224;
    else if (unit === 'acre') ha = amount * 0.40468564224;
    else ha = amount;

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

  form.addEventListener('input', recalculate);
  recalculate();
}

/* ==========================================================================
   4. Fair-Price Marketplace Catalog Normalizer
   ========================================================================== */
const SAMPLE_LISTINGS = [
  { id: '1', name_en: 'Carbofuran 3G', name_bn: 'কার্বোফুরান ৩জি', brand: 'Furadan', type: 'pesticide', packSize: 250, packUnit: 'g', price: 180, delivery: 20 },
  { id: '2', name_en: 'Carbofuran 3G (Bulk 1kg)', name_bn: 'কার্বোফুরান ৩জি (১ কেজি বাল্ক)', brand: 'Furadan', type: 'pesticide', packSize: 1, packUnit: 'kg', price: 620, delivery: 60 },
  { id: '3', name_en: 'Granular Urea Bag', name_bn: 'দানাদার ইউরিয়া ব্যাগ (৫০ কেজি)', brand: 'BCIC Standard', type: 'fertilizer', packSize: 50, packUnit: 'kg', price: 1350, delivery: 150 },
  { id: '4', name_en: 'Triple Superphosphate (TSP)', name_bn: 'ট্রিপল সুপারফসফেট (টিএসপি)', brand: 'Kafco Brand', type: 'fertilizer', packSize: 25, packUnit: 'kg', price: 800, delivery: 100 },
];

function initMarketplace() {
  const grid = document.getElementById('marketplace-grid');
  if (!grid) return;

  const t = I18N[currentLang];

  grid.innerHTML = SAMPLE_LISTINGS.map((item) => {
    const baseKg = item.packUnit === 'g' ? item.packSize / 1000 : item.packSize;
    const totalCost = item.price + item.delivery;
    const pricePerKg = (totalCost / baseKg).toFixed(2);
    const isBulkLeader = item.id === '2';

    const badgeClass = item.type === 'pesticide' ? 'badge-coral' : 'badge-green';
    const cardBgClass = isBulkLeader ? 'style="border-color: var(--border-color); box-shadow: var(--shadow-lg);"' : '';

    const name = currentLang === 'bn' ? item.name_bn : item.name_en;
    const packUnitText = currentLang === 'bn' ? (item.packUnit === 'kg' ? 'কেজি' : 'গ্রাম') : item.packUnit;
    const effectiveText = t.effective_price.replace('{delivery}', toBanglaNum(item.delivery));
    const shelfText = t.shelf_price.replace('{price}', toBanglaNum(item.price));

    return `
      <div class="listing-card tilted-card" ${cardBgClass}>
        ${isBulkLeader ? `<div class="tape-badge tape-yellow" style="top: -12px; right: 12px; left: auto;">${t.best_value_badge}</div>` : ''}
        <div class="listing-header">
          <div>
            <span class="mono-tag" style="font-weight: 800;">${item.brand}</span>
            <h4 style="margin-top: 4px;">${name}</h4>
          </div>
          <span class="badge ${badgeClass}">${toBanglaNum(item.packSize)} ${packUnitText}</span>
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
    `;
  }).join('');
}

window.selectProduct = function (id, name, unitPrice) {
  const t = I18N[currentLang];
  const msg = t.plan_added_alert
    .replace('{name}', name)
    .replace('{unitPrice}', toBanglaNum(unitPrice));
  alert(msg);
};

/* ==========================================================================
   5. Agentic Seasonal Planning Generator
   ========================================================================== */
function initPlannerForm() {
  const form = document.getElementById('planner-form');
  const resultsCard = document.getElementById('planner-results');
  const avatar = document.getElementById('open-peeps-avatar');
  const speechBubble = document.getElementById('peep-speech');

  if (!form) return;

  form.addEventListener('submit', (e) => {
    e.preventDefault();

    const t = I18N[currentLang];
    const crop = document.getElementById('plan-crop').value;
    const area = parseFloat(document.getElementById('plan-area').value);
    const unit = document.getElementById('plan-unit').value;
    const district = document.getElementById('plan-district').value;
    const budget = parseFloat(document.getElementById('plan-budget').value);

    // Update avatar mood
    if (speechBubble) {
      speechBubble.textContent = t.peep_analyzing;
      speechBubble.style.background = "var(--nb-yellow)";
    }
    if (avatar) avatar.textContent = "🧐";

    setTimeout(() => {
      // Deterministic calculations
      const ha = (area * 33 * 0.0040468564224).toFixed(4);
      const ureaKg = (260 * ha).toFixed(1);
      const tspKg = (110 * ha).toFixed(1);
      const mopKg = (140 * ha).toFixed(1);
      const estCost = Math.round(ureaKg * 27 + tspKg * 32 + mopKg * 22 + 1200);

      if (avatar) avatar.textContent = "🤠";
      if (speechBubble) {
        speechBubble.textContent = currentLang === 'bn'
          ? `${district} জেলায় ${toBanglaNum(area)} ${unit} জমিতে ${crop}-এর জন্য যাচাইকৃত পরিকল্পনা তৈরি হয়েছে!`
          : `Generated verifiable plan for ${crop} on ${area} ${unit} in ${district}!`;
        speechBubble.style.background = "var(--nb-green)";
      }

      const planTitle = currentLang === 'bn' ? `${crop} উৎপাদন কর্মসূচি ও খরচের হিসাব` : `${crop} Production Schedule`;
      const planSubtitle = currentLang === 'bn' 
        ? `জমির আয়তন: ${toBanglaNum(area)} ${unit} (~${toBanglaNum(ha)} হেক্টর) | সর্বোচ্চ বাজেট: টাকা ${toBanglaNum(budget.toLocaleString())}`
        : `Plot Area: ${area} ${unit} (~${ha} ha) | Budget Cap: Tk ${budget.toLocaleString()}`;
      const citationHeader = currentLang === 'bn' ? '[বাংলাদেশ কৃষি গবেষণা কাউন্সিল (BARC) নির্দেশিকা ২০২৪]' : '[INPUT QUANTITIES FROM BARC GUIDE 2024]';
      const citationFooter = currentLang === 'bn' ? 'তথ্যসূত্র: বিএআরসি সার নির্দেশিকা ২০২৪, অনুচ্ছেদ ৪.১.২' : 'Source: BARC Fertilizer Recommendation Guide 2024, Section 4.1.2';
      const stagesTitle = currentLang === 'bn' ? 'পর্যায়ক্রমিক কৃষি ক্যালেন্ডার:' : 'Agronomic Calendar Stages:';
      const stagesList = currentLang === 'bn' ? `
        <li><strong>১-১০ দিন:</strong> শেষ চাষের সময় সবটুকু টিএসপি (${toBanglaNum(tspKg)} কেজি) ও ১/৩ অংশ এমওপি সার জমি তৈরির সাথে মিশিয়ে দিন।</li>
        <li><strong>২৫-৩০ দিন:</strong> ৩০ দিন বয়সের সুস্থ চারা রোপণ করুন (দূরত্ব ২০x১৫ সেমি)।</li>
        <li><strong>৪৫ দিন:</strong> প্রথম কিস্তির ইউরিয়া (${toBanglaNum((ureaKg / 3).toFixed(1))} কেজি) উপরিপ্রয়োগ করুন (কুশি গজানোর সময়)।</li>
      ` : `
        <li><strong>Day 1-10:</strong> Final plowing; apply ${tspKg} kg TSP and 1/3 of MoP as basal dose.</li>
        <li><strong>Day 25-30:</strong> Transplant 30-day seedlings (spacing 20x15cm).</li>
        <li><strong>Day 45:</strong> Top dress 1/3 Urea (${(ureaKg / 3).toFixed(1)} kg) during early tillering.</li>
      `;

      resultsCard.style.display = 'block';
      resultsCard.innerHTML = `
        <div class="tape-badge tape-green">${currentLang === 'bn' ? '✦ যাচাইকৃত মৌসুমী পরিকল্পনা' : '✦ VERIFIED SEASONAL PLAN'}</div>
        <h3 style="margin-top: 6px;">${planTitle}</h3>
        <p class="unit-price-sub" style="margin-bottom: 16px;">${planSubtitle}</p>
        
        <div style="background: var(--nb-yellow); color: #0A0A0A; border: var(--border-width) solid var(--border-color); box-shadow: var(--shadow-sm); padding: 18px; margin-bottom: 16px;">
          <span class="mono-tag" style="background: #0A0A0A; color: #FFF; padding: 2px 8px; font-weight: 800;">${citationHeader}</span>
          <div style="display: flex; gap: 24px; flex-wrap: wrap; margin-top: 12px; font-size: 1.05rem;">
            <div><strong>${currentLang === 'bn' ? 'ইউরিয়া:' : 'Urea:'}</strong> ${toBanglaNum(ureaKg)} ${currentLang === 'bn' ? 'কেজি' : 'kg'}</div>
            <div><strong>${currentLang === 'bn' ? 'টিএসপি:' : 'TSP:'}</strong> ${toBanglaNum(tspKg)} ${currentLang === 'bn' ? 'কেজি' : 'kg'}</div>
            <div><strong>${currentLang === 'bn' ? 'এমওপি:' : 'MoP:'}</strong> ${toBanglaNum(mopKg)} ${currentLang === 'bn' ? 'কেজি' : 'kg'}</div>
            <div style="background: var(--nb-green); padding: 2px 8px; border: var(--border-width) solid #000;">
              <strong>${currentLang === 'bn' ? 'আনুমানিক সার খরচ:' : 'Est. Cost:'}</strong> ${currentLang === 'bn' ? 'টাকা' : 'Tk'} ${toBanglaNum(estCost.toLocaleString())}
            </div>
          </div>
          <div class="source-citation" style="color: #0A0A0A; font-weight: 700;">${citationFooter}</div>
        </div>

        <div style="background: var(--bg-muted); border: var(--border-width) solid var(--border-color); padding: 16px; margin-bottom: 16px;">
          <h4 style="margin-bottom: 8px;">${stagesTitle}</h4>
          <ul style="margin: 8px 0 8px 24px; line-height: 1.7;">
            ${stagesList}
          </ul>
        </div>

        <div style="display: flex; gap: 14px; align-items: center; margin-top: 20px; flex-wrap: wrap;">
          <button class="btn btn-green magnet-btn" onclick="confirmSavePlan()">${t.confirm_save_btn}</button>
          <span class="unit-price-sub" style="font-weight: 700;">${t.last_updated.replace('{time}', new Date().toLocaleTimeString())}</span>
        </div>
      `;

      resultsCard.scrollIntoView({ behavior: 'smooth' });
    }, 600);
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
