import { v } from "convex/values";
import { internalMutation, internalQuery } from "./_generated/server";

/**
 * The fair-price marketplace: sellers, normalised input offers, and the
 * procurement requests raised from them.
 *
 * Offers arrive here already normalised by the deterministic fair-price engine
 * (`backend/app/tools/fairprice.py`). Convex stores `pricePerUnit` and
 * `priceStatus`, it does not derive them — keeping the arithmetic in one
 * unit-tested place is invariant #1, and a second implementation in TypeScript
 * would be a second place for it to drift.
 */

/**
 * Delete every input listing, so seeding is a rebuild rather than an upsert.
 *
 * Upserting alone is not enough: when the seeder changes which pack sizes it
 * offers, rows keyed on the old sizes survive and the catalog accumulates
 * packaging that no seller actually stocks.
 */
export const clearListings = internalMutation({
  args: {},
  handler: async (ctx) => {
    const rows = await ctx.db.query("inputListings").collect();
    for (const row of rows) await ctx.db.delete(row._id);
    return { deleted: rows.length };
  },
});

export const upsertSeller = internalMutation({
  args: {
    name: v.string(),
    phone: v.string(),
    district: v.string(),
    upazila: v.optional(v.string()),
    isVerified: v.boolean(),
    rating: v.optional(v.number()),
  },
  handler: async (ctx, args) => {
    const existing = await ctx.db
      .query("sellers")
      .withIndex("by_district", (q) => q.eq("district", args.district))
      .collect();
    const match = existing.find((row) => row.phone === args.phone);
    if (match) {
      await ctx.db.patch(match._id, args);
      return { id: match._id, created: false };
    }
    const id = await ctx.db.insert("sellers", { ...args, createdAt: Date.now() });
    return { id, created: true };
  },
});

export const upsertListing = internalMutation({
  args: {
    sellerId: v.id("sellers"),
    productName: v.string(),
    productType: v.string(),
    brand: v.string(),
    packSize: v.number(),
    packUnit: v.string(),
    price: v.number(),
    deliveryCharge: v.number(),
    baseAmount: v.number(),
    baseUnit: v.string(),
    pricePerUnit: v.number(),
    stockQuantity: v.number(),
    priceStatus: v.string(),
  },
  handler: async (ctx, args) => {
    const sameType = await ctx.db
      .query("inputListings")
      .withIndex("by_type", (q) => q.eq("productType", args.productType))
      .collect();
    const match = sameType.find(
      (row) =>
        row.sellerId === args.sellerId &&
        row.productName === args.productName &&
        row.packSize === args.packSize &&
        row.packUnit === args.packUnit
    );
    if (match) {
      await ctx.db.patch(match._id, { ...args, updatedAt: Date.now() });
      return { id: match._id, created: false };
    }
    const id = await ctx.db.insert("inputListings", { ...args, updatedAt: Date.now() });
    return { id, created: true };
  },
});

/**
 * Offers for one product type, cheapest true unit price first.
 *
 * Ordering comes from the `by_type_unit_price` index, so the comparison a
 * farmer actually needs — real cost per kg including delivery — is the
 * database's natural sort order rather than something recomputed per request.
 */
export const listingsByType = internalQuery({
  args: { productType: v.string(), limit: v.optional(v.number()) },
  handler: async (ctx, args) => {
    const limit = Math.min(Math.max(args.limit ?? 20, 1), 100);
    const rows = await ctx.db
      .query("inputListings")
      .withIndex("by_type_unit_price", (q) => q.eq("productType", args.productType))
      .order("asc")
      .take(limit);
    const sellers = await Promise.all(rows.map((row) => ctx.db.get(row.sellerId)));
    return rows.map((row, index) => ({
      id: row._id,
      productName: row.productName,
      productType: row.productType,
      brand: row.brand,
      packSize: row.packSize,
      packUnit: row.packUnit,
      price: row.price,
      deliveryCharge: row.deliveryCharge,
      pricePerUnit: row.pricePerUnit,
      baseUnit: row.baseUnit,
      stockQuantity: row.stockQuantity,
      priceStatus: row.priceStatus,
      seller: sellers[index]
        ? {
            name: sellers[index]!.name,
            district: sellers[index]!.district,
            isVerified: sellers[index]!.isVerified,
            rating: sellers[index]!.rating,
          }
        : null,
    }));
  },
});

/**
 * Record a procurement request.
 *
 * `confirmedAt` is required to be non-null for any status past "pending":
 * invariant #4 says nothing is ordered without an explicit confirmation, and
 * this is where that rule is enforced in the data rather than in the prompt.
 */
export const createOrder = internalMutation({
  args: {
    sessionId: v.string(),
    phone: v.string(),
    items: v.array(
      v.object({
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
    status: v.string(),
    paymentRef: v.optional(v.string()),
    deliveryAddress: v.optional(v.string()),
    confirmed: v.boolean(),
  },
  handler: async (ctx, args) => {
    const { confirmed, ...order } = args;
    if (order.status !== "pending" && !confirmed) {
      throw new Error(
        "An order may only leave 'pending' after an explicit farmer confirmation"
      );
    }
    const id = await ctx.db.insert("orderRequests", {
      ...order,
      confirmedAt: confirmed ? Date.now() : undefined,
      createdAt: Date.now(),
    });
    return { id };
  },
});

export const ordersBySession = internalQuery({
  args: { sessionId: v.string() },
  handler: async (ctx, args) => {
    const rows = await ctx.db
      .query("orderRequests")
      .withIndex("by_session", (q) => q.eq("sessionId", args.sessionId))
      .order("desc")
      .take(50);
    return rows.map((row) => ({
      id: row._id,
      items: row.items,
      totalBdt: row.totalBdt,
      status: row.status,
      paymentRef: row.paymentRef,
      confirmedAt: row.confirmedAt,
      createdAt: row.createdAt,
    }));
  },
});
