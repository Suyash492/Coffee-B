import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Printer } from "lucide-react";
import OtpLogin from "@/components/shop/OtpLogin";
import { useAuth } from "@/context/AuthContext";
import { useInvoice } from "@/hooks/useShop";
import { errorMessage } from "@/lib/api";
import { amountInWords, longDate, rupees } from "@/lib/format";

/** Printable GST tax invoice. Use the browser's "Save as PDF" to download. */
export default function InvoicePage() {
  const { number } = useParams();
  const { customer, ready } = useAuth();
  const { data, isLoading, error } = useInvoice(number, !!customer);

  if (!ready || (customer && isLoading)) return <main className="page narrow"><p className="muted">Loading…</p></main>;
  if (!customer) {
    return <main className="page narrow"><div className="panel"><OtpLogin title="Log in to view this invoice" /></div></main>;
  }
  if (error || !data) return <main className="page narrow"><p className="error-text">{errorMessage(error)}</p></main>;

  const { order, seller } = data;
  const intra = order.tax_mode === "intra";
  const rows = [
    ...order.lines.map((l) => ({
      key: l.sku + (l.customisations?.grind || "") + (l.plan || ""),
      description: `${l.name} — ${Object.values(l.option_labels).join(", ")}${l.plan_label ? ` (${l.plan_label})` : ""}`,
      hsn: l.hsn, qty: l.quantity, rate: l.gst_rate, taxable: l.taxable, cgst: l.cgst, sgst: l.sgst, igst: l.igst,
      total: l.line_total,
    })),
    ...order.charges.map((c) => ({
      // Charges follow the principal supply (composite supply), so they carry its HSN and rate.
      key: c.key, description: c.label, hsn: order.lines[0]?.hsn, qty: 1, rate: c.gst_rate, taxable: c.taxable,
      cgst: c.cgst, sgst: c.sgst, igst: c.igst, total: c.amount,
    })),
  ];
  const money = (paise) => rupees(paise, { exact: true });

  return (
    <main className="invoice-page" data-testid="invoice-page">
      <div className="invoice-actions no-print">
        <Link to={`/order/${order.number}`}><ArrowLeft size={14} /> Back to order</Link>
        <button className="gold-button" onClick={() => window.print()}><Printer size={15} /> Print / save as PDF</button>
      </div>
      {!data.configured && (
        <p className="dev-note no-print">
          Seller GSTIN and address aren't set yet (SELLER_* in backend/.env). Fill them in before sharing invoices.
        </p>
      )}

      <article className="invoice">
        <header>
          <div>
            <h1>Tax Invoice</h1>
            <p><b>{seller.name}</b><br />{seller.address || "Seller address"}<br />
              {seller.state} ({seller.state_code})<br />
              GSTIN: {seller.gstin || "—"}{seller.fssai && <><br />FSSAI Lic. No.: {seller.fssai}</>}</p>
          </div>
          <dl>
            <div><dt>Invoice no.</dt><dd>{order.invoice.number}</dd></div>
            <div><dt>Invoice date</dt><dd>{longDate(order.invoice.date)}</dd></div>
            <div><dt>Order no.</dt><dd>{order.number}</dd></div>
            <div><dt>Place of supply</dt><dd>{data.place_of_supply}</dd></div>
            <div><dt>Payment</dt><dd>{order.payment.method === "online"
              ? `Paid online${order.payment.instrument ? ` (${order.payment.instrument})` : ""}` : "Cash on delivery"}</dd></div>
          </dl>
        </header>

        <section className="invoice-parties">
          <div>
            <h3>Bill to</h3>
            <p>
              <b>{order.gst?.business_name || order.address.name}</b><br />
              {order.gst && <>GSTIN: {order.gst.gstin}<br /></>}
              {order.address.line1}{order.address.line2 && `, ${order.address.line2}`}<br />
              {order.address.city}, {order.address.state} {order.address.pincode}<br />
              Phone: +91 {order.address.phone}
            </p>
          </div>
          <div>
            <h3>Ship to</h3>
            <p>
              <b>{order.address.name}</b><br />
              {order.address.line1}{order.address.line2 && `, ${order.address.line2}`}<br />
              {order.address.landmark && <>Near {order.address.landmark}<br /></>}
              {order.address.city}, {order.address.state} {order.address.pincode}
            </p>
          </div>
        </section>

        <table>
          <thead>
            <tr>
              <th>#</th><th>Description</th><th>HSN/SAC</th><th>Qty</th><th>Taxable value</th>
              {intra ? <><th>CGST</th><th>SGST</th></> : <th>IGST</th>}
              <th>Total</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={row.key}>
                <td>{i + 1}</td>
                <td>{row.description}</td>
                <td>{row.hsn || "—"}</td>
                <td>{row.qty}</td>
                <td>{money(row.taxable)}</td>
                {intra ? (
                  <><td>{money(row.cgst)}<small>{row.rate / 2}%</small></td><td>{money(row.sgst)}<small>{row.rate / 2}%</small></td></>
                ) : <td>{money(row.igst)}<small>{row.rate}%</small></td>}
                <td>{money(row.total)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td colSpan={4}>Total</td>
              <td>{money(order.totals.taxable)}</td>
              {intra ? <><td>{money(order.totals.cgst)}</td><td>{money(order.totals.sgst)}</td></> : <td>{money(order.totals.igst)}</td>}
              <td>{money(order.totals.total)}</td>
            </tr>
          </tfoot>
        </table>

        <p className="invoice-words"><b>Amount in words:</b> {amountInWords(order.totals.total)}</p>
        <p className="invoice-foot">
          Prices are inclusive of GST. This is a computer-generated invoice and does not require a signature.
        </p>
      </article>
    </main>
  );
}
