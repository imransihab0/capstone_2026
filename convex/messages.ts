import { v } from "convex/values";
import { internalMutation, internalQuery } from "./_generated/server";

/** Conversation history — the window the agent sees as context. */

export const add = internalMutation({
  args: { sessionId: v.string(), role: v.string(), content: v.string() },
  handler: async (ctx, args) => {
    const id = await ctx.db.insert("messages", {
      sessionId: args.sessionId,
      role: args.role,
      content: args.content,
      timestamp: Date.now(),
    });
    return { id };
  },
});

/**
 * The most recent `limit` messages, returned oldest-first.
 *
 * The window is taken from the newest end (that is the relevant context) but
 * handed back in chronological order, which is what the LLM needs.
 */
export const list = internalQuery({
  args: { sessionId: v.string(), limit: v.optional(v.number()) },
  handler: async (ctx, args) => {
    const limit = Math.min(Math.max(args.limit ?? 30, 1), 200);
    const rows = await ctx.db
      .query("messages")
      .withIndex("by_session_time", (q) => q.eq("sessionId", args.sessionId))
      .order("desc")
      .take(limit);
    return rows
      .reverse()
      .map((row) => ({ role: row.role, content: row.content, timestamp: row.timestamp }));
  },
});
