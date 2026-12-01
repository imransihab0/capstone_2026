import { v } from "convex/values";
import { internalMutation, internalQuery } from "./_generated/server";

/**
 * The supported crop catalog.
 *
 * `backend/data/crops.json` is the authoritative source — the planner and the
 * financial engine both read it directly — and this table is a queryable
 * mirror of it, populated by `backend/scripts/seed_convex.py`. Keeping one
 * authority and mirroring it (rather than maintaining the catalog in two
 * places) means the agent's numbers and the database can never disagree.
 */

export const upsert = internalMutation({
  args: {
    key: v.string(),
    display: v.string(),
    season: v.string(),
    sowingWindow: v.string(),
    durationDays: v.number(),
    waterNeed: v.string(),
    riskLevel: v.string(),
    suitableSoils: v.array(v.string()),
    yieldKgPerAcre: v.number(),
  },
  handler: async (ctx, args) => {
    const existing = await ctx.db
      .query("crops")
      .withIndex("by_key", (q) => q.eq("key", args.key))
      .first();
    if (existing) {
      await ctx.db.patch(existing._id, args);
      return { id: existing._id, created: false };
    }
    const id = await ctx.db.insert("crops", args);
    return { id, created: true };
  },
});

export const list = internalQuery({
  args: { season: v.optional(v.string()) },
  handler: async (ctx, args) => {
    const rows = await ctx.db.query("crops").collect();
    const filtered = args.season
      ? rows.filter((row) => row.season === args.season)
      : rows;
    return filtered.map((row) => ({
      key: row.key,
      display: row.display,
      season: row.season,
      sowingWindow: row.sowingWindow,
      durationDays: row.durationDays,
      waterNeed: row.waterNeed,
      riskLevel: row.riskLevel,
      suitableSoils: row.suitableSoils,
      yieldKgPerAcre: row.yieldKgPerAcre,
    }));
  },
});
