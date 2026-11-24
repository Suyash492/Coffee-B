import { AnimatePresence, motion } from "framer-motion";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Minus, Plus, X } from "lucide-react";
import { useCart } from "@/context/CartContext";
import { useQuote, useStorefront } from "@/hooks/useShop";
import { errorMessage } from "@/lib/api";
import { rupees } from "@/lib/format";

export default function CartDrawer() {
  const { lines, items, count, setQuantity, open, setOpen } = useCart();
  const { data: quote, error, isFetching } = useQuote(items);
  const { data: storefront } = useStorefront();
  const navigate = useNavigate();

  // Server-priced lines line up with the bag order; fall back to the saved snapshot while loading.
  const priced = quote?.lines?.length === lines.length ? quote.lines : null;
  const totals = priced ? quote.totals : null;

  const checkout = () => {
    setOpen(false);
    navigate("/checkout");
  };

  return (
    <AnimatePresence>
      {open && (
        <motion.div className="drawer-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }}
          exit={{ opacity: 0 }} onClick={() => setOpen(false)}>
          <motion.aside className="cart-drawer" initial={{ x: "100%" }} animate={{ x: 0 }} exit={{ x: "100%" }}
            transition={{ type: "tween", ease: [0.16, 1, 0.3, 1], duration: 0.45 }}
            onClick={(e) => e.stopPropagation()} data-testid="cart-drawer" aria-label="Your bag" data-lenis-prevent>
            <div className="drawer-head">
              <span>YOUR BAG / {count}</span>
              <button onClick={() => setOpen(false)} aria-label="Close bag" data-testid="cart-close-button"><X /></button>
            </div>

            {lines.length === 0 ? (
              <div className="empty-cart" data-testid="empty-cart">
                Your bag is waiting.<br />
                <Link to="/#collection" onClick={() => setOpen(false)}>Explore the collection →</Link>
              </div>
            ) : (
              <>
                <div className="cart-items">
                  {lines.map((line, i) => {
                    const p = priced?.[i];
                    const labels = p?.option_labels || line.option_labels || {};
                    return (
                      <div className="cart-item" key={line.key} data-testid={`cart-item-${line.product}`}>
                        <img src={line.image} alt="" loading="lazy" />
                        <div>
                          <Link to={`/product/${line.product}`} onClick={() => setOpen(false)}><b>{line.name}</b></Link>
                          <small>
                            {Object.values(labels).filter(Boolean).join(" · ")}
                            {p?.plan_label ? ` · ${p.plan_label}` : ""}
                          </small>
                          <small>{rupees(p?.unit_price ?? line.unit_price)} each</small>
                          <div className="quantity">
                            <button onClick={() => setQuantity(line.key, line.quantity - 1)}
                              aria-label="Remove one" data-testid={`decrease-${line.product}`}><Minus size={13} /></button>
                            <span>{line.quantity}</span>
                            <button onClick={() => setQuantity(line.key, line.quantity + 1)} disabled={line.quantity >= 20}
                              aria-label="Add one" data-testid={`increase-${line.product}`}><Plus size={13} /></button>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {error && <p className="error-text" role="alert">{errorMessage(error)}</p>}

                {totals && (
                  <div className="drawer-summary" data-testid="cart-summary">
                    {quote.amount_to_free_shipping > 0 && (
                      <p className="free-ship-note">
                        Add {rupees(quote.amount_to_free_shipping)} more for free delivery
                      </p>
                    )}
                    {totals.savings > 0 && (
                      <div className="drawer-row saving"><span>You save</span><span>{rupees(totals.savings)}</span></div>
                    )}
                    <div className="drawer-row"><span>Delivery</span><span>{totals.shipping ? rupees(totals.shipping) : "Free"}</span></div>
                  </div>
                )}
                <div className="drawer-total">
                  <span>SUBTOTAL</span>
                  <strong data-testid="cart-subtotal">
                    {totals ? rupees(totals.subtotal + totals.shipping) : isFetching ? "…" : ""}
                  </strong>
                </div>
                <button className="gold-button checkout-button" onClick={checkout} disabled={!totals}
                  data-testid="checkout-button">
                  Checkout <ArrowRight size={17} />
                </button>
                <small className="secure-note">
                  Prices include GST ·{" "}
                  {storefront?.online_payment_available ? "UPI, cards or cash on delivery" : "Cash on delivery"}
                </small>
              </>
            )}
          </motion.aside>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
