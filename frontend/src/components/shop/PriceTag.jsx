import { percentOff, rupees } from "@/lib/format";

/** Selling price with the struck-through MRP and discount, e.g. ₹749 ₹849 12% off. */
export default function PriceTag({ price, mrp, size = "md", testId }) {
  const off = percentOff(price, mrp);
  return (
    <span className={`price-tag price-${size}`} data-testid={testId}>
      <span className="price-now">{rupees(price)}</span>
      {off > 0 && (
        <>
          <span className="price-mrp" aria-label={`MRP ${rupees(mrp)}`}>{rupees(mrp)}</span>
          <span className="price-off">{off}% off</span>
        </>
      )}
    </span>
  );
}
