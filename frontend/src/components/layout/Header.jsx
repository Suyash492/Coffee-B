import { Link } from "react-router-dom";
import { ShoppingBag, User } from "lucide-react";
import { useCart } from "@/context/CartContext";
import { useAuth } from "@/context/AuthContext";

export default function Header() {
  const { count, setOpen } = useCart();
  const { customer } = useAuth();

  return (
    <header className="nav" data-testid="site-header">
      <Link className="brand" to="/" data-testid="brand-home">
        <span className="brand-mark">E</span>
        <span>ELYSIAN<br /><i>ROASTERS</i></span>
      </Link>
      <nav>
        <Link to="/#collection" data-testid="nav-collection">Collection</Link>
        <Link to="/#ritual" data-testid="nav-ritual">The ritual</Link>
        <Link to="/#subscription" data-testid="nav-subscription">Subscription</Link>
      </nav>
      <div className="nav-actions">
        <Link className="cart-button" to="/account" data-testid="nav-account">
          <User size={16} /> <span className="nav-label">{customer ? "Account" : "Log in"}</span>
        </Link>
        <button className="cart-button" onClick={() => setOpen(true)} data-testid="cart-open-button">
          <ShoppingBag size={17} /> <span className="nav-label">Bag</span>
          <b data-testid="cart-count">{String(count).padStart(2, "0")}</b>
        </button>
      </div>
    </header>
  );
}
