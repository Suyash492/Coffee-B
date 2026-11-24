import { lazy, Suspense, useEffect } from "react";
import { Route, Routes, useLocation } from "react-router-dom";
import CartDrawer from "@/components/layout/CartDrawer";
import Footer from "@/components/layout/Footer";
import Header from "@/components/layout/Header";
import HomePage from "@/pages/HomePage";
import { scrollToTop, startSmoothScroll } from "@/lib/lenis";
import "@/App.css";
import "@/styles/shop.css";

// Everything except the home page loads on demand, keeping the first visit light on mobile data.
const ProductPage = lazy(() => import("@/pages/ProductPage"));
const CheckoutPage = lazy(() => import("@/pages/CheckoutPage"));
const OrderPage = lazy(() => import("@/pages/OrderPage"));
const InvoicePage = lazy(() => import("@/pages/InvoicePage"));
const AccountPage = lazy(() => import("@/pages/AccountPage"));
const PolicyPage = lazy(() => import("@/pages/PolicyPage"));
const NotFoundPage = lazy(() => import("@/pages/NotFoundPage"));

function ScrollManager() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (!hash) scrollToTop();
  }, [pathname, hash]);
  useEffect(() => {
    if (pathname === "/") document.title = "Elysian Roasters — Specialty coffee, delivered across India";
  }, [pathname]);
  return null;
}

export default function App() {
  useEffect(() => startSmoothScroll(), []);
  const { pathname } = useLocation();
  const isInvoice = pathname.endsWith("/invoice");

  return (
    <div className={isInvoice ? "site-shell print-shell" : "site-shell"}>
      <ScrollManager />
      {!isInvoice && <Header />}
      <Suspense fallback={<main className="page narrow"><p className="muted">Loading…</p></main>}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/product/:slug" element={<ProductPage />} />
          <Route path="/checkout" element={<CheckoutPage />} />
          <Route path="/order/:number" element={<OrderPage />} />
          <Route path="/order/:number/invoice" element={<InvoicePage />} />
          <Route path="/account" element={<AccountPage />} />
          <Route path="/policies/:slug" element={<PolicyPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
      {!isInvoice && <Footer />}
      <CartDrawer />
    </div>
  );
}
