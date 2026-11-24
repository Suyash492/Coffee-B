import { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ArrowRight, Check, FileText } from "lucide-react";
import OrderSummary from "@/components/shop/OrderSummary";
import OtpLogin from "@/components/shop/OtpLogin";
import { useAuth } from "@/context/AuthContext";
import { useCart } from "@/context/CartContext";
import { useOrder } from "@/hooks/useShop";
import { api, errorMessage } from "@/lib/api";
import { longDate, rupees, shortDate } from "@/lib/format";
import { openCheckout } from "@/lib/payments";

const STEPS = [
  ["placed", "Order placed"],
  ["confirmed", "Confirmed"],
  ["shipped", "Shipped"],
  ["out_for_delivery", "Out for delivery"],
  ["delivered", "Delivered"],
];

function paymentLine(order) {
  const p = order.payment;
  if (p.method === "cod") {
    return p.status === "paid" ? "Paid on delivery" : `Cash on delivery · ${rupees(p.amount_due)} to pay`;
  }
  if (p.status === "refunded") return "Refunded to your original payment method";
  if (p.status === "partly_refunded") return `Paid online${p.instrument ? ` by ${p.instrument}` : ""} · partly refunded`;
  if (p.status === "paid") return `Paid online${p.instrument ? ` by ${p.instrument}` : ""} · ${rupees(p.amount_due)}`;
  return `Online payment · ${rupees(p.amount_due)}`;
}

function PaymentPending({ order }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const retry = async () => {
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post(`/orders/${order.number}/payment/retry`);
      await openCheckout(data.checkout);
    } catch (err) {
      setError(err?.response ? errorMessage(err) : err.message);
      setBusy(false);
    }
  };
  return (
    <section className="panel" data-testid="payment-pending">
      <h2>Waiting for your payment</h2>
      <p className="muted">
        If you've just paid, this page updates on its own in a few seconds. If you closed the payment page,
        you can finish paying below. Unpaid orders are cancelled automatically after about half an hour.
      </p>
      <button className="gold-button" onClick={retry} disabled={busy} data-testid="payment-retry-button">
        {busy ? "Opening payment…" : `Complete payment — ${rupees(order.payment.amount_due)}`} <ArrowRight size={16} />
      </button>
      {error && <p className="error-text" role="alert">{error}</p>}
    </section>
  );
}

export default function OrderPage() {
  const { number } = useParams();
  const [params] = useSearchParams();
  const { customer, ready } = useAuth();
  const { clear } = useCart();
  const returning = params.get("payment") === "return";
  const { data: order, isLoading, error } = useOrder(number, !!customer, {
    // Coming back from the gateway: keep asking until the payment is confirmed either way.
    refetchInterval: (query) => (query.state.data?.status === "pending_payment" ? 4000 : false),
  });

  // Empty the bag once an online order is confirmed (cash orders clear it at checkout).
  const cleared = useRef(false);
  useEffect(() => {
    if (returning && order?.payment?.status === "paid" && !cleared.current) {
      cleared.current = true;
      clear();
    }
  }, [returning, order, clear]);

  if (!ready) return <main className="page narrow"><p className="muted">Loading…</p></main>;
  if (!customer) {
    return (
      <main className="page narrow">
        <h1 className="page-title">Your order</h1>
        <div className="panel"><OtpLogin title="Log in to see this order" /></div>
      </main>
    );
  }
  if (isLoading) return <main className="page narrow"><p className="muted">Loading your order…</p></main>;
  if (error || !order) {
    return (
      <main className="page narrow">
        <h1 className="page-title">Order not found</h1>
        <p className="muted">{errorMessage(error, "We couldn't find this order on your account.")}</p>
        <Link className="text-link light" to="/account">Your orders <ArrowRight size={16} /></Link>
      </main>
    );
  }

  const reached = STEPS.findIndex(([key]) => key === order.status);
  const cancelled = order.status === "cancelled";
  const failed = order.status === "payment_failed";
  const pending = order.status === "pending_payment";
  const justPlaced = params.get("placed") || (returning && order.payment.status === "paid");

  return (
    <main className="page order-page" data-testid="order-page">
      {justPlaced && !pending && !failed && (
        <div className="order-banner" data-testid="order-confirmation">
          <Check />
          {order.payment.method === "online"
            ? "Payment received, thank you! Your order is placed and we've sent the details to your phone."
            : "Thank you! Your order is placed. We've sent the details to your phone."}
        </div>
      )}
      <h1 className="page-title">Order {order.number}</h1>
      <p className="muted">Placed on {longDate(order.created_at)} · {paymentLine(order)}</p>

      <div className="checkout-layout">
        <div className="checkout-steps">
          {pending && <PaymentPending order={order} />}

          {failed && (
            <section className="panel" data-testid="payment-failed">
              <h2>Payment not completed</h2>
              <p className="muted">
                This order was not placed. If any money left your account, it is returned automatically by your
                bank, usually within 5–7 working days. Your items are still in your bag.
              </p>
              <Link className="gold-button" to="/checkout">Try again <ArrowRight size={16} /></Link>
            </section>
          )}

          {!pending && !failed && (
            <section className="panel">
              <h2>Status</h2>
              {cancelled ? (
                <p className="error-text" data-testid="order-status">
                  This order was cancelled.
                  {order.payment.status === "refunded" && " Your payment has been refunded; it can take 5–7 working days to reach your account."}
                </p>
              ) : (
                <ol className="timeline" data-testid="order-status">
                  {STEPS.map(([key, label], i) => (
                    <li key={key} className={i <= reached ? "done" : ""}>
                      <span />{label}
                      {key === "delivered" && i > reached && order.delivery?.deliver_by && (
                        <small>Expected by {shortDate(order.delivery.deliver_by)}</small>
                      )}
                    </li>
                  ))}
                </ol>
              )}
              {order.tracking && (
                <p className="tracking">
                  {order.tracking.courier} {order.tracking.awb && `· AWB ${order.tracking.awb}`}
                  {order.tracking.url && <> · <a href={order.tracking.url} target="_blank" rel="noreferrer">Track shipment ↗</a></>}
                </p>
              )}
            </section>
          )}

          <section className="panel">
            <h2>Delivering to</h2>
            <address>
              <b>{order.address.name}</b><br />
              {order.address.line1}<br />
              {order.address.line2 && <>{order.address.line2}<br /></>}
              {order.address.landmark && <>Near {order.address.landmark}<br /></>}
              {order.address.city}, {order.address.state} {order.address.pincode}<br />
              +91 {order.address.phone}
            </address>
            {order.gst && <p className="muted small">GST invoice for {order.gst.business_name} ({order.gst.gstin})</p>}
          </section>
        </div>

        <aside className="checkout-summary panel">
          <h2>Summary</h2>
          <OrderSummary lines={order.lines} charges={order.charges} totals={order.totals} taxMode={order.tax_mode} />
          {order.invoice && (
            <Link className="outline-button" to={`/order/${order.number}/invoice`} data-testid="order-invoice-link">
              <FileText size={15} /> View GST invoice
            </Link>
          )}
        </aside>
      </div>
    </main>
  );
}
