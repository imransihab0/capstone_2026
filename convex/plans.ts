import { v } from "convex/values";
import { internalMutation, internalQuery } from "./_generated/server";

/**
 * The persisted season plan.
 *
 * One plan per session, replaced on regeneration. It is stored rather than
 * recomputed because the background alert watcher scores the *saved* dates
 * against each new forecast — a plan the farmer never saw cannot be watched.
 */

export const save = internalMutation({
  args: { sessionId: v.string(), plan: v.any() },
  handler: async (ctx, args) => {
    const crop =
      typeof args.plan?.crop === "string"
        ? args.plan.crop
        : typeof args.plan?.crop_key === "string"
          ? args.plan.crop_key
          : undefined;
    const existing = await ctx.db
      .query("seasonPlans")
      .withIndex("by_session", (q) => q.eq("sessionId", args.sessionId))
      .first();
    if (existing) {
      await ctx.db.patch(existing._id, { plan: args.plan, crop, updatedAt: Date.now() });
      return { ok: true, replaced: true };
    }
    await ctx.db.insert("seasonPlans", {
      sessionId: args.sessionId,
      plan: args.plan,
      crop,
      updatedAt: Date.now(),
    });
    return { ok: true, replaced: false };
  },
});

export const get = internalQuery({
  args: { sessionId: v.string() },
  handler: async (ctx, args) => {
    const row = await ctx.db
      .query("seasonPlans")
      .withIndex("by_session", (q) => q.eq("sessionId", args.sessionId))
      .first();
    return row ? row.plan : null;
  },
});
