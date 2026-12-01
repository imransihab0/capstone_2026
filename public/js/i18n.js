/**
 * Interface strings in English and Bengali.
 *
 * The *agent* mirrors whichever language the farmer writes in; this covers
 * only the chrome around it. Both languages are kept in one table so a missing
 * translation is visible at a glance rather than discovered in the field.
 */

const STRINGS = {
  en: {
    hero: "A costed season plan — grounded, not guessed.",
    heroSub:
      "Tell me your district, your plot size in your own unit, and what you want to grow. Every number comes from an official document, a live forecast or a unit-tested calculation — and you can inspect each one.",
    placeholder: "e.g. I have 2 bigha in Bogura, what should I grow this Rabi?",
    attachTitle: "Attach a crop photo",
    sendTitle: "Send",
    photoAttached: "Photo attached — I'll look at it with your question.",
    traceTitle: "Agent trace",
    traceEmpty:
      "Every tool the agent calls appears here as it happens — the arguments it passed, what came back, and how long it took. Ask something to begin.",
    planTitle: "Season plan",
    planSub:
      "The dated calendar and the costing behind it. Dates are computed by the planner and validated; they are never written by the language model.",
    marketTitle: "Fair-price market",
    marketSub:
      "The same input in different pack sizes, reduced to one honest price per common unit with delivery included. A price far below the median is flagged, not recommended — that is the signature of adulterated stock.",
    auditTitle: "Audit trail",
    auditSub:
      "Every tool call this session has made, newest last, read back from the database. This is the evidence behind each number you were shown.",
    aboutTitle: "How it works",
    aboutSub:
      "What the system guarantees, and how each guarantee is enforced in code rather than asked for in a prompt.",
    refresh: "Refresh",
    cancel: "Cancel",
    confirmPay: "Confirm",
    you: "You",
    agent: "Agrisense",
    working: "Working",
    sources: "Sources",
    noPlan: "No season plan yet",
    noPlanHint:
      "Ask the agent for a plan — for example “2 bigha in Bogura, Rabi season”. Once it builds one, the dated calendar and its costing appear here.",
    noTrace: "Nothing recorded yet",
    noTraceHint: "Ask the agent something; every tool call it makes is logged here.",
    suggestions: [
      ["PLAN", "I have 2 bigha in Bogura. What should I grow this Rabi season, and what will it cost?"],
      ["DOSE", "How much urea do I need for 2 bigha of Boro rice in Bogura, and when do I apply it?"],
      ["PRICE", "Which urea offer is actually cheapest once delivery is included?"],
      ["RISK", "What pest risk does my crop face given this week's weather?"],
    ],
  },
  bn: {
    hero: "খরচসহ মৌসুম পরিকল্পনা — অনুমান নয়, তথ্যভিত্তিক।",
    heroSub:
      "আপনার জেলা, নিজের এককে জমির পরিমাণ আর কী চাষ করতে চান — এটুকু বলুন। প্রতিটি সংখ্যা সরকারি নথি, সরাসরি আবহাওয়া বা যাচাই করা হিসাব থেকে আসে, আর প্রত্যেকটি আপনি দেখে নিতে পারবেন।",
    placeholder: "যেমন: বগুড়ায় আমার ২ বিঘা জমি, এই রবি মৌসুমে কী চাষ করব?",
    attachTitle: "ফসলের ছবি দিন",
    sendTitle: "পাঠান",
    photoAttached: "ছবি যোগ হয়েছে — প্রশ্নের সাথে দেখে নেব।",
    traceTitle: "এজেন্ট ট্রেস",
    traceEmpty:
      "এজেন্ট যে টুল ব্যবহার করে, সাথে সাথেই এখানে দেখা যাবে — কী পাঠাল, কী ফিরে এল, কত সময় লাগল। শুরু করতে কিছু জিজ্ঞাসা করুন।",
    planTitle: "মৌসুম পরিকল্পনা",
    planSub:
      "তারিখসহ ক্যালেন্ডার আর তার পেছনের খরচের হিসাব। তারিখগুলো প্ল্যানার হিসাব করে যাচাই করে — ভাষা মডেল কখনও তারিখ লেখে না।",
    marketTitle: "ন্যায্য দামের বাজার",
    marketSub:
      "একই সার-বীজ বিভিন্ন প্যাকে — ডেলিভারিসহ এক সাধারণ এককে প্রকৃত দাম। মাঝারি দামের অনেক নিচের দামকে সুপারিশ নয়, সতর্কতা হিসেবে দেখানো হয় — ভেজাল পণ্যের লক্ষণ এটাই।",
    auditTitle: "নিরীক্ষা তালিকা",
    auditSub:
      "এই সেশনে এজেন্টের করা প্রতিটি টুল কল, ডেটাবেস থেকে পড়া। আপনাকে দেখানো প্রতিটি সংখ্যার প্রমাণ এটাই।",
    aboutTitle: "কীভাবে কাজ করে",
    aboutSub:
      "সিস্টেম কী নিশ্চিত করে, আর প্রতিটি নিশ্চয়তা প্রম্পটে অনুরোধ নয় — কোডে কীভাবে বলবৎ করা হয়েছে।",
    refresh: "নতুন করে দেখুন",
    cancel: "বাতিল",
    confirmPay: "নিশ্চিত করুন",
    you: "আপনি",
    agent: "এগ্রিসেন্স",
    working: "কাজ চলছে",
    sources: "সূত্র",
    noPlan: "এখনও কোনো পরিকল্পনা নেই",
    noPlanHint:
      "এজেন্টকে পরিকল্পনা চান — যেমন “বগুড়ায় ২ বিঘা, রবি মৌসুম”। তৈরি হলে তারিখসহ ক্যালেন্ডার ও খরচ এখানে আসবে।",
    noTrace: "এখনও কিছু রেকর্ড হয়নি",
    noTraceHint: "এজেন্টকে কিছু জিজ্ঞাসা করুন; তার প্রতিটি টুল কল এখানে জমা হবে।",
    suggestions: [
      ["পরিকল্পনা", "বগুড়ায় আমার ২ বিঘা জমি আছে। এই রবি মৌসুমে কী চাষ করব, আর খরচ কত পড়বে?"],
      ["সার", "বগুড়ায় ২ বিঘা বোরো ধানের জন্য কত ইউরিয়া লাগবে, আর কখন দিতে হবে?"],
      ["দাম", "ডেলিভারি ধরলে কোন ইউরিয়ার অফারটি আসলে সবচেয়ে সস্তা?"],
      ["ঝুঁকি", "এই সপ্তাহের আবহাওয়ায় আমার ফসলে কোন পোকার ঝুঁকি আছে?"],
    ],
  },
};

const LANG_KEY = "agrisense.lang";
let current = "en";

try {
  const saved = localStorage.getItem(LANG_KEY);
  if (saved === "bn" || saved === "en") current = saved;
} catch {
  /* blocked storage: English default */
}

export function lang() {
  return current;
}

export function t(key) {
  const table = STRINGS[current] || STRINGS.en;
  return key in table ? table[key] : STRINGS.en[key] ?? key;
}

export function setLang(next) {
  current = next === "bn" ? "bn" : "en";
  try {
    localStorage.setItem(LANG_KEY, current);
  } catch {
    /* preference is per-page-load only */
  }
  apply();
  return current;
}

export function toggleLang() {
  return setLang(current === "en" ? "bn" : "en");
}

/** Push the active language into the document and every tagged element. */
export function apply() {
  document.documentElement.lang = current;
  for (const node of document.querySelectorAll("[data-i18n]")) {
    node.textContent = t(node.dataset.i18n);
  }
  for (const node of document.querySelectorAll("[data-i18n-ph]")) {
    node.placeholder = t(node.dataset.i18nPh);
  }
  for (const node of document.querySelectorAll("[data-i18n-title]")) {
    node.title = t(node.dataset.i18nTitle);
  }
}
