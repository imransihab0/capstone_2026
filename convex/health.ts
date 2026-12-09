import { internalQuery } from "./_generated/server";

/**
 * Liveness probe for the backend's /api/health endpoint.
 *
 * Returns real row counts rather than a bare "ok": at a defense, "the database
 * is connected" is only a claim until something reports what is actually in it.
 * Counts are capped with `.take()` so the probe stays cheap as tables grow.
 */
const COUNT_CAP = 1000;

export const ping = internalQuery({
  args: {},
  handler: async (ctx) => {
    const [profiles, messages, traces, plans, listings, orders] = await Promise.all([
      ctx.db.query("farmProfiles").take(COUNT_CAP),
      ctx.db.query("messages").take(COUNT_CAP),
      ctx.db.query("agentTraces").take(COUNT_CAP),
      ctx.db.query("seasonPlans").take(COUNT_CAP),
      ctx.db.query("inputListings").take(COUNT_CAP),
      ctx.db.query("orderRequests").take(COUNT_CAP),
    ]);
    const label = (rows: unknown[]) =>
      rows.length >= COUNT_CAP ? `${COUNT_CAP}+` : rows.length;
    return {
      serverTime: Date.now(),
      tables: {
        farmProfiles: label(profiles),
        messages: label(messages),
        agentTraces: label(traces),
        seasonPlans: label(plans),
        inputListings: label(listings),
        orderRequests: label(orders),
      },
    };
  },
});
