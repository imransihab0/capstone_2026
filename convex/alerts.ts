import { v } from "convex/values";
import { internalMutation, internalQuery } from "./_generated/server";

/**
 * Weather alerts raised against a saved season plan.
 *
 * Alerts are *computed* deterministically on the backend (plan dates scored
 * against the live forecast) and persisted here so the dashboard can show the
 * current warnings without re-fetching a forecast on every page load.
 *
 * `replace` is a full swap rather than an append: an alert is a statement about
 * the latest forecast, so yesterday's warnings must not accumulate alongside
 * today's. Previous rows are deactivated and removed in the same transaction.
 */

export const replace = internalMutation({
  args: {
    sessionId: v.string(),
    crop: v.string(),
    alerts: v.array(
      v.object({
        severity: v.string(),
        message: v.string(),
        suggestion: v.string(),
        dateTrigger: v.string(),
      })
    ),
  },
  handler: async (ctx, args) => {
    const stale = await ctx.db
      .query("weatherAlerts")
      .withIndex("by_session_active", (q) => q.eq("sessionId", args.sessionId))
      .collect();
    for (const row of stale) await ctx.db.delete(row._id);

    const now = Date.now();
    for (const alert of args.alerts) {
      await ctx.db.insert("weatherAlerts", {
        sessionId: args.sessionId,
        crop: args.crop,
        severity: alert.severity,
        message: alert.message,
        suggestion: alert.suggestion,
        dateTrigger: alert.dateTrigger,
        active: true,
        createdAt: now,
      });
    }
    return { ok: true, replaced: stale.length, inserted: args.alerts.length };
  },
});

export const listActive = internalQuery({
  args: { sessionId: v.string() },
  handler: async (ctx, args) => {
    const rows = await ctx.db
      .query("weatherAlerts")
      .withIndex("by_session_active", (q) =>
        q.eq("sessionId", args.sessionId).eq("active", true)
      )
      .collect();
    return rows.map((row) => ({
      crop: row.crop,
      severity: row.severity,
      message: row.message,
      suggestion: row.suggestion,
      dateTrigger: row.dateTrigger,
      createdAt: row.createdAt,
    }));
  },
});
