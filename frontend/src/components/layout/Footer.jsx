import { Link } from "react-router-dom";
import { POLICY_LINKS } from "@/content/policies";
import { useStorefront } from "@/hooks/useShop";

export default function Footer() {
  const { data } = useStorefront();
  const seller = data?.seller;
  return (
    <footer className="site-footer">
      <nav className="footer-links" aria-label="Store policies">
        {POLICY_LINKS.map(([key, label]) => (
          <Link key={key} to={`/policies/${key}`} data-testid={`footer-${key}`}>{label}</Link>
        ))}
      </nav>
      <div className="footer-meta">
        <span>© {new Date().getFullYear()} {seller?.name || "Elysian Roasters"}</span>
        <span>GOOD COFFEE / GOOD COMPANY</span>
        <span>
          {seller?.fssai ? `FSSAI LIC. NO. ${seller.fssai}` : "PRICES INCLUDE GST"}
          {seller?.gstin && ` · GSTIN ${seller.gstin}`}
        </span>
      </div>
    </footer>
  );
}
