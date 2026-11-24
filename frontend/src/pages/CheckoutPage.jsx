import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Check } from "lucide-react";
import OrderSummary from "@/components/shop/OrderSummary";
import OtpLogin from "@/components/shop/OtpLogin";
import { useAuth } from "@/context/AuthContext";
import { useCart } from "@/context/CartContext";
import { usePincode, useQuote, useStorefront } from "@/hooks/useShop";
import { api, errorMessage } from "@/lib/api";
import { openCheckout } from "@/lib/payments";
import { formatPhone, rupees, shortDate } from "@/lib/format";

const ADDRESS_KEY = "elysian.address";
const GSTIN_RE = /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/;
const EMPTY = { name: "", phone: "", line1: "", line2: "", landmark: "", pincode: "", city: "", state: "" };

function savedAddress() {
  try {
    return { ...EMPTY, ...JSON.parse(localStorage.getItem(ADDRESS_KEY) || "{}") };
  } catch {
    return EMPTY;
  }
}

export default function CheckoutPage() {
  const navigate = useNavigate();
  const { customer, ready } = useAuth();
  const { items, count, clear } = useCart();
  const { data: storefront } = useStorefront();

  const [address, setAddress] = useState(savedAddress);
  const [wantsGst, setWantsGst] = useState(false);
  const [gst, setGst] = useState({ gstin: "", business_name: "" });
  const [placing, setPlacing] = useState(false);
  const [error, setError] = useState("");
  const [chosenMethod, setChosenMethod] = useState(null);
  const autofilled = useRef({ city: "", state: "" });

  // Online payment is the default when the gateway is set up; otherwise cash on delivery.
  const onlineAvailable = !!storefront?.online_payment_available;
  const payment = chosenMethod || (onlineAvailable ? "online" : "cod");

  const { data: pin, isFetching: checkingPin } = usePincode(address.pincode);
  const { data: quote, error: quoteError } = useQuote(items, { state: address.state || null, paymentMethod: payment });

  // Phone defaults to the verified number.
  useEffect(() => {
    if (customer && !address.phone) setAddress((a) => ({ ...a, phone: customer.phone, name: a.name || customer.name }));
  }, [customer, address.phone]);

  // Autofill city/state from the pincode, without overwriting what the customer typed.
  useEffect(() => {
    if (!pin?.serviceable) return;
    setAddress((a) => ({
      ...a,
      city: !a.city || a.city === autofilled.current.city ? pin.city || a.city : a.city,
      state: !a.state || a.state === autofilled.current.state ? pin.state || a.state : a.state,
    }));
    autofilled.current = { city: pin.city || "", state: pin.state || "" };
  }, [pin]);

  const set = (field) => (event) => {
    let value = event.target.value;
    if (field === "pincode" || field === "phone") value = value.replace(/\D/g, "");
    setAddress((a) => ({ ...a, [field]: value }));
  };

  if (count === 0) {
    return (
      <main className="page narrow" data-testid="checkout-empty">
        <h1 className="page-title">Your bag is empty</h1>
        <Link className="text-link light" to="/#collection">Explore the collection <ArrowRight size={16} /></Link>
      </main>
    );
  }

  const gstValid = !wantsGst || (GSTIN_RE.test(gst.gstin) && gst.business_name.trim().length >= 2);
  const addressValid = address.name.trim().length >= 2 && /^[6-9]\d{9}$/.test(address.phone)
    && address.line1.trim().length >= 3 && /^\d{6}$/.test(address.pincode) && address.city.trim().length >= 2
    && address.state;
  const pinOk = pin?.serviceable && (payment === "online" || pin?.cod_available);
  const codOk = payment !== "cod" || quote?.cod_available !== false;
  const canPlace = customer && addressValid && pinOk && gstValid && quote?.totals && codOk && !placing;

  const placeOrder = async () => {
    setPlacing(true);
    setError("");
    try {
      const { data: order } = await api.post("/orders", {
        items,
        address,
        gst: wantsGst ? { gstin: gst.gstin, business_name: gst.business_name.trim() } : null,
        payment_method: payment,
      });
      localStorage.setItem(ADDRESS_KEY, JSON.stringify(address));
      if (order.checkout) {
        // Off to the gateway. The bag is kept until the payment is confirmed.
        await openCheckout(order.checkout);
        return;
      }
      clear();
      navigate(`/order/${order.number}?placed=1`, { replace: true });
    } catch (err) {
      setError(err?.response ? errorMessage(err) : err?.message || errorMessage(err));
      setPlacing(false);
    }
  };

  return (
    <main className="page checkout-page" data-testid="checkout-page">
      <h1 className="page-title">Checkout</h1>
      <div className="checkout-layout">
        <div className="checkout-steps">
          <section className="panel">
            <h2><span>1</span> Mobile number</h2>
            {!ready ? <p className="muted">Loading…</p> : customer ? (
              <p className="verified" data-testid="checkout-verified-phone">
                <Check size={16} /> Verified {formatPhone(customer.phone)}
              </p>
            ) : (
              <>
                <p className="muted">We'll send a one-time code to confirm your order. No password needed.</p>
                <OtpLogin title="" compact />
              </>
            )}
          </section>

          <section className={customer ? "panel" : "panel dimmed"}>
            <h2><span>2</span> Delivery address</h2>
            <div className="form-grid">
              <label className="field"><span>Full name</span>
                <input value={address.name} onChange={set("name")} autoComplete="name" data-testid="address-name" /></label>
              <label className="field"><span>Mobile for delivery</span>
                <input value={address.phone} onChange={set("phone")} inputMode="numeric" maxLength={10}
                  autoComplete="tel-national" data-testid="address-phone" /></label>
              <label className="field wide"><span>House / flat, building, street</span>
                <input value={address.line1} onChange={set("line1")} autoComplete="address-line1" data-testid="address-line1" /></label>
              <label className="field wide"><span>Area, locality (optional)</span>
                <input value={address.line2} onChange={set("line2")} autoComplete="address-line2" list="localities"
                  data-testid="address-line2" />
                <datalist id="localities">{(pin?.localities || []).map((l) => <option key={l} value={l} />)}</datalist>
              </label>
              <label className="field"><span>Landmark (optional)</span>
                <input value={address.landmark} onChange={set("landmark")} data-testid="address-landmark" /></label>
              <label className="field"><span>Pincode</span>
                <input value={address.pincode} onChange={set("pincode")} inputMode="numeric" maxLength={6}
                  autoComplete="postal-code" data-testid="address-pincode" /></label>
              <label className="field"><span>City / district</span>
                <input value={address.city} onChange={set("city")} autoComplete="address-level2" data-testid="address-city" /></label>
              <label className="field"><span>State</span>
                <select value={address.state} onChange={set("state")} data-testid="address-state">
                  <option value="">Choose state</option>
                  {(storefront?.states || []).map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </label>
            </div>
            <p className="pincode-result" aria-live="polite" data-testid="checkout-delivery-estimate">
              {address.pincode.length === 6 && checkingPin && "Checking delivery…"}
              {address.pincode.length === 6 && !checkingPin && pin && (pin.serviceable ? (
                <>
                  Arrives by <b>{shortDate(pin.deliver_by)}</b> ({pin.eta_min_days}–{pin.eta_max_days} days)
                  {!pin.cod_available && <span className="error-text"> · Cash on delivery isn't available here, please pay online.</span>}
                </>
              ) : <span className="error-text">{pin.error || "Sorry, we don't deliver to this pincode yet."}</span>)}
            </p>
          </section>

          <section className={customer ? "panel" : "panel dimmed"}>
            <h2><span>3</span> GST invoice</h2>
            <label className="check-row">
              <input type="checkbox" checked={wantsGst} onChange={(e) => setWantsGst(e.target.checked)}
                data-testid="gst-toggle" />
              I need a GST invoice for my business
            </label>
            {wantsGst && (
              <div className="form-grid">
                <label className="field"><span>GSTIN</span>
                  <input value={gst.gstin} maxLength={15}
                    onChange={(e) => setGst((g) => ({ ...g, gstin: e.target.value.toUpperCase().replace(/[^0-9A-Z]/g, "") }))}
                    data-testid="gst-gstin" />
                  {gst.gstin.length === 15 && !GSTIN_RE.test(gst.gstin) && <em className="error-text">Check the GSTIN</em>}
                </label>
                <label className="field"><span>Registered business name</span>
                  <input value={gst.business_name} onChange={(e) => setGst((g) => ({ ...g, business_name: e.target.value }))}
                    data-testid="gst-business-name" /></label>
              </div>
            )}
            <p className="muted small">Every order gets a GST invoice. Add your GSTIN to claim input tax credit.</p>
          </section>

          <section className={customer ? "panel" : "panel dimmed"}>
            <h2><span>4</span> Payment</h2>
            <label className={`pay-option${payment === "online" ? " active" : ""}${onlineAvailable ? "" : " disabled"}`}
              data-testid="payment-online">
              <input type="radio" name="payment" checked={payment === "online"} disabled={!onlineAvailable}
                onChange={() => setChosenMethod("online")} />
              <div>
                <b>UPI, cards, netbanking, wallets</b>
                <small>{onlineAvailable ? "Pay securely now · no extra fee" : "Coming soon"}</small>
                {onlineAvailable && storefront.payment_mode !== "production" && (
                  <small className="test-mode">Test mode: no real money is charged</small>
                )}
              </div>
            </label>
            <label className={`pay-option${payment === "cod" ? " active" : ""}`} data-testid="payment-cod">
              <input type="radio" name="payment" checked={payment === "cod"} onChange={() => setChosenMethod("cod")} />
              <div>
                <b>Cash on delivery</b>
                <small>Pay by cash or UPI to the delivery partner{storefront ? ` · ${rupees(storefront.cod_fee)} fee` : ""}</small>
              </div>
            </label>
            {!codOk && storefront && (
              <p className="error-text">Cash on delivery is available for orders up to {rupees(storefront.cod_max)}.
                {onlineAvailable && " Please pay online."}</p>
            )}
            {payment === "cod" && pin?.serviceable && !pin.cod_available && (
              <p className="error-text">Cash on delivery isn't available for this pincode.</p>
            )}
          </section>
        </div>

        <aside className="checkout-summary panel" data-lenis-prevent>
          <h2>Order summary</h2>
          {quoteError && <p className="error-text">{errorMessage(quoteError)}</p>}
          {quote?.totals && (
            <OrderSummary lines={quote.lines} charges={quote.charges} totals={quote.totals} taxMode={quote.tax_mode} />
          )}
          {error && <p className="error-text" role="alert" data-testid="checkout-error">{error}</p>}
          <button className="gold-button checkout-button" disabled={!canPlace} onClick={placeOrder}
            data-testid="place-order-button">
            {placing
              ? (payment === "online" ? "Opening secure payment…" : "Placing order…")
              : `${payment === "online" ? "Pay" : "Place order"}${quote?.totals ? ` — ${rupees(quote.totals.total)}` : ""}`}
            <ArrowRight size={17} />
          </button>
          {!customer && <p className="muted small center">Verify your mobile number to place the order.</p>}
        </aside>
      </div>
    </main>
  );
}
