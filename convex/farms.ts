import { v } from "convex/values";
import { internalMutation, internalQuery } from "./_generated/server";

/**
 * The agent's persistent farm memory.
 *
 * One row per session, merged field by field as the conversation reveals
 * facts. The validator below is the gate: a field the schema does not know
 * cannot be written, no matter what the model asked to save.
 */

/** Writable profile fields, mirrored by PROFILE_FIELDS in backend/app/db.py. */
const profileFields = {
  location: v.optional(v.string()),
  district: v.optional(v.string()),
  upazila: v.optional(v.string()),
  latitude: v.optional(v.number()),
  longitude: v.optional(v.number()),
  farm_size_acres: v.optional(v.number()),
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
};

/** Strip Convex bookkeeping so the backend sees only farm facts. */
function toProfile(row: Record<string, unknown> | null) {
  if (!row) return {};
  const { _id, _creationTime, sessionId, updatedAt, ...profile } = row;
  return profile;
}

export const getProfile = internalQuery({
  args: { sessionId: v.string() },
  handler: async (ctx, args) => {
    const row = await ctx.db
      .query("farmProfiles")
      .withIndex("by_session", (q) => q.eq("sessionId", args.sessionId))
      .first();
    return toProfile(row as Record<string, unknown> | null);
  },
});

export const saveProfile = internalMutation({
  args: { sessionId: v.string(), updates: v.object(profileFields) },
  handler: async (ctx, args) => {
    // Drop undefined so a partial update never blanks a known field.
    const updates = Object.fromEntries(
      Object.entries(args.updates).filter(([, value]) => value !== undefined)
    );
    const existing = await ctx.db
      .query("farmProfiles")
      .withIndex("by_session", (q) => q.eq("sessionId", args.sessionId))
      .first();

    if (existing) {
      await ctx.db.patch(existing._id, { ...updates, updatedAt: Date.now() });
      const row = await ctx.db.get(existing._id);
      return toProfile(row as Record<string, unknown> | null);
    }

    const id = await ctx.db.insert("farmProfiles", {
      sessionId: args.sessionId,
      ...updates,
      updatedAt: Date.now(),
    });
    const row = await ctx.db.get(id);
    return toProfile(row as Record<string, unknown> | null);
  },
});

/**
 * Right to be forgotten: delete every row belonging to one session.
 *
 * Deliberately exhaustive across all five session-scoped tables — a partial
 * delete that leaves the trace log behind would not be a deletion.
 */
export const resetSession = internalMutation({
  args: { sessionId: v.string() },
  handler: async (ctx, args) => {
    const deleted: Record<string, number> = {};

    const profile = await ctx.db
      .query("farmProfiles")
      .withIndex("by_session", (q) => q.eq("sessionId", args.sessionId))
      .first();
    if (profile) {
      await ctx.db.delete(profile._id);
      deleted.farmProfiles = 1;
    }

    const messages = await ctx.db
      .query("messages")
      .withIndex("by_session_time", (q) => q.eq("sessionId", args.sessionId))
      .collect();
    for (const row of messages) await ctx.db.delete(row._id);
    deleted.messages = messages.length;

    const traces = await ctx.db
      .query("agentTraces")
      .withIndex("by_session", (q) => q.eq("sessionId", args.sessionId))
      .collect();
    for (const row of traces) await ctx.db.delete(row._id);
    deleted.agentTraces = traces.length;

    const plans = await ctx.db
      .query("seasonPlans")
      .withIndex("by_session", (q) => q.eq("sessionId", args.sessionId))
      .collect();
    for (const row of plans) await ctx.db.delete(row._id);
    deleted.seasonPlans = plans.length;

    const alerts = await ctx.db
      .query("weatherAlerts")
      .withIndex("by_session_active", (q) => q.eq("sessionId", args.sessionId))
      .collect();
    for (const row of alerts) await ctx.db.delete(row._id);
    deleted.weatherAlerts = alerts.length;

    const dashboards = await ctx.db
      .query("dashboardStates")
      .withIndex("by_session", (q) => q.eq("sessionId", args.sessionId))
      .collect();
    for (const row of dashboards) await ctx.db.delete(row._id);
    deleted.dashboardStates = dashboards.length;

    return { ok: true, deleted };
  },
});
