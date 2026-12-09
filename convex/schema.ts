import { defineSchema, defineTable } from "convex/server";
import { v } from "convex/values";

/**
 * Agrisense data layer — Convex reactive document store.
 *
 * SE-331 Software Engineering Design Capstone, Daffodil International
 * University, Group 17.
 *
 * These validators are the project's single schema gate. The Python agent
 * backend never touches the database directly; it calls the named functions in
 * this directory over the Convex HTTP API with a server-side deploy key, so
 * every write in the system passes through the types declared below.
 *
 * Tables fall into three groups:
 *
 *   Agent state     farmProfiles, messages, seasonPlans, agentTraces,
 *                   weatherAlerts, dashboardStates
 *   Marketplace     sellers, inputListings, orderRequests
 *   Reference       crops
 *
 * Note on retrieval: the agronomy corpus is embedded and searched in ChromaDB
 * on the backend (local sentence-transformer, no API key, works offline), not
 * in Convex. There is deliberately no vector index here — a second, unused
 * embedding store would be dead weight and would misrepresent the design.
 */
export default defineSchema({
  // ---------------------------------------------------------------- agent
  /**
   * The agent's persistent memory, one row per session.
   *
   * Every field is optional because intake is incremental: a farmer reveals
   * their district in one message and their budget three messages later, and
   * the row must be valid at every step in between.
   */
  farmProfiles: defineTable({
    sessionId: v.string(),
    location: v.optional(v.string()),
    district: v.optional(v.string()),
    upazila: v.optional(v.string()),
    latitude: v.optional(v.number()),
    longitude: v.optional(v.number()),
    /** Plot size normalised to acres by the deterministic land-area engine. */
    farm_size_acres: v.optional(v.number()),
    /** What the farmer actually said, e.g. "2 bigha" — kept for display. */
    area_stated_as: v.optional(v.string()),
    soil_type: v.optional(v.string()),
    soil_ph: v.optional(v.number()),
    water_availability: v.optional(v.string()),
    budget_bdt: v.optional(v.number()),
    target_season: v.optional(v.string()),
    target_crop: v.optional(v.string()),
    chosen_crop: v.optional(v.string()),
    phone: v.optional(v.string()),
    notes: v.optional(v.string()),
    updatedAt: v.number(),
  }).index("by_session", ["sessionId"]),

  messages: defineTable({
    sessionId: v.string(),
    /** "user" | "assistant" | "system" */
    role: v.string(),
    content: v.string(),
    timestamp: v.number(),
  }).index("by_session_time", ["sessionId", "timestamp"]),

  seasonPlans: defineTable({
    sessionId: v.string(),
    /** The validated calendar exactly as the Python planner produced it. */
    plan: v.any(),
    crop: v.optional(v.string()),
    updatedAt: v.number(),
  }).index("by_session", ["sessionId"]),

  /**
   * The audit trail: one row per tool invocation.
   *
   * This is what makes invariant #3 (traceable ground truth) checkable rather
   * than aspirational — any number the farmer was shown can be traced to the
   * call that produced it, with its latency and its arguments.
   */
  agentTraces: defineTable({
    sessionId: v.string(),
    /** Groups every tool call made within one agent turn. */
    turnId: v.string(),
    /** Graph node, or "AgentLoop" under the ReAct engine. */
    node: v.string(),
    tool: v.string(),
    /** JSON-encoded, so a schema change in a tool cannot break the log. */
    params: v.string(),
    result: v.string(),
    latencyMs: v.number(),
    /** "success" | "error" */
    outcome: v.string(),
    timestamp: v.number(),
  })
    .index("by_session", ["sessionId", "timestamp"])
    .index("by_turn", ["turnId"]),

  weatherAlerts: defineTable({
    sessionId: v.string(),
    crop: v.string(),
    /** "high" | "medium" | "info" */
    severity: v.string(),
    message: v.string(),
    suggestion: v.string(),
    dateTrigger: v.string(),
    active: v.boolean(),
    createdAt: v.number(),
  }).index("by_session_active", ["sessionId", "active"]),

  dashboardStates: defineTable({
    sessionId: v.string(),
    state: v.any(),
    nextTaskId: v.number(),
    updatedAt: v.number(),
  }).index("by_session", ["sessionId"]),

  // ---------------------------------------------------------- marketplace
  sellers: defineTable({
    name: v.string(),
    phone: v.string(),
    district: v.string(),
    upazila: v.optional(v.string()),
    /** Verified dealers are ranked above unverified ones at equal price. */
    isVerified: v.boolean(),
    rating: v.optional(v.number()),
    createdAt: v.number(),
  })
    .index("by_district", ["district"])
    .index("by_verified", ["isVerified"]),

  /**
   * Input offers, stored already normalised.
   *
   * `pricePerUnit` and `priceStatus` are computed by the deterministic
   * fair-price engine before insertion, never by the language model. Storing
   * the normalised figure is what lets the marketplace be sorted by true cost
   * — the comparison a farmer cannot make across a 50 kg bag, a 1 kg scoop and
   * a 100 ml bottle.
   */
  inputListings: defineTable({
    sellerId: v.id("sellers"),
    productName: v.string(),
    /** Normalised type: urea, tsp, mop, dap, pesticide, seed, feed… */
    productType: v.string(),
    brand: v.string(),
    packSize: v.number(),
    /** kg | g | L | ml | packet | bag | piece */
    packUnit: v.string(),
    price: v.number(),
    deliveryCharge: v.number(),
    /** Pack size reduced to kg, L or piece. */
    baseAmount: v.number(),
    baseUnit: v.string(),
    /** (price + delivery) / baseAmount */
    pricePerUnit: v.number(),
    stockQuantity: v.number(),
    /** fair | overpriced | suspiciously_low | unverified */
    priceStatus: v.string(),
    updatedAt: v.number(),
  })
    .index("by_type", ["productType"])
    .index("by_type_unit_price", ["productType", "pricePerUnit"])
    .index("by_seller", ["sellerId"]),

  /**
   * A procurement request, raised only after an explicit farmer confirmation
   * (invariant #4). `confirmedAt` records when that consent was given.
   */
  orderRequests: defineTable({
    sessionId: v.string(),
    sellerId: v.optional(v.id("sellers")),
    phone: v.string(),
    items: v.array(
      v.object({
        listingId: v.optional(v.id("inputListings")),
        productName: v.string(),
        productType: v.string(),
        packSize: v.number(),
        packUnit: v.string(),
        quantityPacks: v.number(),
        unitPrice: v.number(),
        deliveryCharge: v.number(),
        lineTotal: v.number(),
      })
    ),
    totalBdt: v.number(),
    /** pending | confirmed | paid | failed | cancelled */
    status: v.string(),
    paymentRef: v.optional(v.string()),
    deliveryAddress: v.optional(v.string()),
    confirmedAt: v.optional(v.number()),
    createdAt: v.number(),
  })
    .index("by_session", ["sessionId"])
    .index("by_status", ["status"]),

  // ------------------------------------------------------------ reference
  crops: defineTable({
    key: v.string(),
    display: v.string(),
    /** rabi | kharif-1 | kharif-2 */
    season: v.string(),
    sowingWindow: v.string(),
    durationDays: v.number(),
    waterNeed: v.string(),
    riskLevel: v.string(),
    suitableSoils: v.array(v.string()),
    yieldKgPerAcre: v.number(),
  }).index("by_key", ["key"]),
});
