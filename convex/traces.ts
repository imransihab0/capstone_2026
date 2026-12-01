import { v } from "convex/values";
import { internalMutation, internalQuery } from "./_generated/server";

/**
 * The agent audit trail.
 *
 * Every tool invocation is appended here with its arguments, its result, and
 * how long it took. This is the evidence behind invariant #3: a figure in the
 * farmer's answer is only trustworthy if you can point at the call that
 * produced it, and this table is where you point.
 *
 * `params` and `result` arrive JSON-encoded as strings so that changing a
 * tool's return shape can never invalidate historical log rows.
 */

/** Long results are truncated; the trace is for provenance, not for storage. */
const MAX_FIELD_CHARS = 8000;

export const log = internalMutation({
  args: {
    sessionId: v.string(),
    turnId: v.string(),
    node: v.string(),
    tool: v.string(),
    params: v.string(),
    result: v.string(),
    latencyMs: v.number(),
    outcome: v.string(),
  },
  handler: async (ctx, args) => {
    await ctx.db.insert("agentTraces", {
      ...args,
      params: args.params.slice(0, MAX_FIELD_CHARS),
      result: args.result.slice(0, MAX_FIELD_CHARS),
      timestamp: Date.now(),
    });
    return { ok: true };
  },
});

export const list = internalQuery({
  args: { sessionId: v.string(), limit: v.optional(v.number()) },
  handler: async (ctx, args) => {
    const limit = Math.min(Math.max(args.limit ?? 60, 1), 200);
    const rows = await ctx.db
      .query("agentTraces")
      .withIndex("by_session", (q) => q.eq("sessionId", args.sessionId))
      .order("desc")
      .take(limit);
    return rows.reverse().map((row) => ({
      turnId: row.turnId,
      node: row.node,
      tool: row.tool,
      params: row.params,
      result: row.result,
      latencyMs: row.latencyMs,
      outcome: row.outcome,
      timestamp: row.timestamp,
    }));
  },
});
