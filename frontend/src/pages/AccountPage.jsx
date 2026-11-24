import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import OtpLogin from "@/components/shop/OtpLogin";
import { useAuth } from "@/context/AuthContext";
import { useOrders } from "@/hooks/useShop";
import { api, errorMessage } from "@/lib/api";
import { formatPhone, longDate, rupees } from "@/lib/format";

const STATUS_LABELS = {
  pending_payment: "Awaiting payment", payment_failed: "Not completed",
  placed: "Placed", confirmed: "Confirmed", shipped: "Shipped",
  out_for_delivery: "Out for delivery", delivered: "Delivered", cancelled: "Cancelled",
};

export default function AccountPage() {
  const { customer, ready, signOut, setCustomer } = useAuth();
  const { data: orders, isLoading } = useOrders(!!customer);
  const [profile, setProfile] = useState({ name: "", email: "" });
  const [saved, setSaved] = useState("");

  useEffect(() => {
    if (customer) setProfile({ name: customer.name || "", email: customer.email || "" });
  }, [customer]);

  if (!ready) return <main className="page narrow"><p className="muted">Loading…</p></main>;
  if (!customer) {
    return (
      <main className="page narrow" data-testid="account-login">
        <h1 className="page-title">Log in</h1>
        <div className="panel"><OtpLogin title="Log in or sign up with your mobile number" /></div>
      </main>
    );
  }

  const saveProfile = async (event) => {
    event.preventDefault();
    setSaved("");
    try {
      const { data } = await api.patch("/auth/me", profile);
      setCustomer(data);
      setSaved("Saved");
    } catch (err) {
      setSaved(errorMessage(err));
    }
  };

  return (
    <main className="page account-page" data-testid="account-page">
      <h1 className="page-title">Your account</h1>
      <div className="checkout-layout">
        <section className="panel">
          <h2>Orders</h2>
          {isLoading && <p className="muted">Loading…</p>}
          {orders?.length === 0 && (
            <p className="muted">No orders yet. <Link to="/#collection">Start with the collection →</Link></p>
          )}
          <ul className="order-list">
            {orders?.map((order) => (
              <li key={order.number}>
                <Link to={`/order/${order.number}`} data-testid={`account-order-${order.number}`}>
                  <div>
                    <b>{order.number}</b>
                    <small>{longDate(order.created_at)} · {order.lines.length} item{order.lines.length > 1 ? "s" : ""}</small>
                  </div>
                  <span className={`status-pill ${order.status}`}>{STATUS_LABELS[order.status]}</span>
                  <span>{rupees(order.totals.total)}</span>
                  <ArrowRight size={15} />
                </Link>
              </li>
            ))}
          </ul>
        </section>

        <aside className="panel">
          <h2>Profile</h2>
          <p className="muted">{formatPhone(customer.phone)}</p>
          <form onSubmit={saveProfile}>
            <label className="field"><span>Name</span>
              <input value={profile.name} onChange={(e) => setProfile((p) => ({ ...p, name: e.target.value }))} /></label>
            <label className="field"><span>Email (for receipts)</span>
              <input type="email" value={profile.email}
                onChange={(e) => setProfile((p) => ({ ...p, email: e.target.value }))} /></label>
            <button className="gold-button">Save</button>
            {saved && <p className="muted small">{saved}</p>}
          </form>
          <button className="link-button logout" onClick={signOut} data-testid="logout-button">Log out</button>
        </aside>
      </div>
    </main>
  );
}
