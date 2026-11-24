import { rupees } from "@/lib/format";

/** Line items and the full money breakdown (from a quote or a placed order). */
export default function OrderSummary({ lines, charges = [], totals, taxMode, showLines = true }) {
  if (!totals) return null;
  return (
    <div className="order-summary" data-testid="order-summary">
      {showLines && (
        <ul className="summary-lines">
          {lines.map((line) => (
            <li key={`${line.sku}-${line.customisations?.grind}-${line.plan}`}>
              {line.image && <img src={line.image} alt="" loading="lazy" />}
              <div>
                <b>{line.name}</b>
                <small>
                  {Object.values(line.option_labels || {}).join(" · ")}
                  {line.plan_label ? ` · ${line.plan_label}` : ""}
                </small>
                <small>Qty {line.quantity} × {rupees(line.unit_price)}</small>
              </div>
              <span>{rupees(line.line_total)}</span>
            </li>
          ))}
        </ul>
      )}
      <dl className="summary-totals">
        <div><dt>MRP total</dt><dd>{rupees(totals.mrp_total)}</dd></div>
        {totals.savings > 0 && (
          <div className="saving"><dt>You save</dt><dd>−{rupees(totals.savings)}</dd></div>
        )}
        <div><dt>Subtotal</dt><dd>{rupees(totals.subtotal)}</dd></div>
        <div><dt>Delivery</dt><dd>{totals.shipping ? rupees(totals.shipping) : "Free"}</dd></div>
        {charges.filter((c) => c.key === "cod_fee").map((c) => (
          <div key={c.key}><dt>{c.label}</dt><dd>{rupees(c.amount)}</dd></div>
        ))}
        <div className="grand"><dt>Total</dt><dd data-testid="summary-total">{rupees(totals.total)}</dd></div>
      </dl>
      <p className="tax-note" data-testid="summary-tax">
        Includes GST of {rupees(totals.tax, { exact: true })}
        {taxMode === "intra"
          ? ` (CGST ${rupees(totals.cgst, { exact: true })} + SGST ${rupees(totals.sgst, { exact: true })})`
          : ` (IGST ${rupees(totals.igst, { exact: true })})`}
      </p>
    </div>
  );
}
