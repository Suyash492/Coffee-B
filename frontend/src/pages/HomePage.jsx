import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowDownRight, ArrowRight, Check } from "lucide-react";
import ProductCard from "@/components/shop/ProductCard";
import { useCategories, useProducts, useStorefront } from "@/hooks/useShop";
import { scrollToElement } from "@/lib/lenis";

export default function HomePage() {
  const { hash } = useLocation();
  const navigate = useNavigate();
  const { data: products, isLoading, isError } = useProducts({ category: "coffee" });
  const { data: categories } = useCategories();
  const { data: storefront } = useStorefront();
  const [plan, setPlan] = useState("monthly");

  const category = categories?.find((c) => c.slug === "coffee");
  const items = products?.items || [];

  // Links like /#collection: scroll once the section exists.
  useEffect(() => {
    if (hash) scrollToElement(document.getElementById(hash.slice(1)));
  }, [hash, items.length]);

  const startSubscription = () => {
    if (items[0]) navigate(`/product/${items[0].slug}?plan=${plan}`);
  };

  return (
    <main id="top">
      <section className="hero" data-testid="hero-section">
        <div className="hero-copy">
          <p className="eyebrow reveal">EST. 2014 / SMALL BATCH ROASTERY</p>
          <h1>
            <span className="line">Coffee for</span>
            <span className="line accent-line">the <em>devoted.</em></span>
          </h1>
          <p className="hero-lede">Rare lots, roasted with restraint.<br />For mornings worth remembering.</p>
          <Link className="round-arrow" to="/#collection" aria-label="See the collection" data-testid="hero-collection-link">
            <ArrowDownRight />
          </Link>
        </div>
        <motion.div className="hero-image" initial={{ scale: 1.12, rotate: -2 }} animate={{ scale: 1, rotate: 0 }}
          transition={{ duration: 1.8, ease: [0.16, 1, 0.3, 1] }}>
          <img src="https://images.unsplash.com/photo-1514432324607-a09d9b4aefdd?auto=format&fit=crop&w=1200&q=80"
            alt="Coffee being poured into a ceramic cup" fetchpriority="high" data-testid="hero-image" />
          <div className="hero-stamp">COFFEE<br />WITHOUT<br />COMPROMISE</div>
        </motion.div>
        <div className="hero-foot"><span>01 — 03</span><span>SCROLL TO EXPLORE</span><span>↓</span></div>
      </section>

      <div className="marquee" data-testid="editorial-marquee" aria-hidden="true">
        <span>ORIGIN IS EVERYTHING</span><i>✳</i><span>ROAST WITH INTENTION</span><i>✳</i>
        <span>FRESHLY ROASTED, DELIVERED ACROSS INDIA</span><i>✳</i><span>ORIGIN IS EVERYTHING</span>
      </div>

      <section className="intro section-pad" id="ritual">
        <div className="section-label">/ 01 — OUR POINT OF VIEW</div>
        <div className="intro-grid">
          <h2>Good coffee is a <i>place</i> you can return to.</h2>
          <div>
            <p>We work with farmers who treat coffee as a living landscape. Every Elysian release is a small,
              deliberate study of altitude, soil, season and time. Ground to order for your brewer, from
              South Indian filter to espresso.</p>
            <Link to="/#collection" className="text-link" data-testid="intro-collection-link">
              Meet the current collection <ArrowRight size={16} />
            </Link>
          </div>
        </div>
      </section>

      <section className="collection section-pad" id="collection">
        <div className="section-top">
          <div>
            <div className="section-label">/ 02 — THE CURRENT DROP</div>
            <h2>Reasons<br /><i>to linger.</i></h2>
          </div>
          <span className="collection-note">ROASTED WEEKLY<br />DELIVERED ACROSS INDIA</span>
        </div>
        {isLoading && <div className="product-grid"><div className="skeleton-card" /><div className="skeleton-card" /><div className="skeleton-card" /></div>}
        {isError && <p className="error-text">We couldn't load the collection. Please refresh the page.</p>}
        <div className="product-grid">
          {items.map((product, index) => (
            <ProductCard key={product.slug} product={product} index={index} category={category} />
          ))}
        </div>
      </section>

      <section className="subscription section-pad" id="subscription">
        <div className="sub-image">
          <img src="https://images.unsplash.com/photo-1610632380989-680fe40816c6?auto=format&fit=crop&w=1000&q=80"
            alt="Coffee beans and brewing ritual" loading="lazy" decoding="async" />
        </div>
        <div className="sub-copy">
          <div className="section-label">/ 03 — THE ELYSIAN CLUB</div>
          <h2>Your best cup,<br /><i>on repeat.</i></h2>
          <p>Choose your rhythm and we’ll send the freshest seasonal lot to your door, ground for your brewer.
            Pause, change or skip whenever you like.</p>
          <div className="frequency-list">
            {(storefront?.plans || []).map((option) => (
              <button className={plan === option.value ? "frequency active" : "frequency"}
                onClick={() => setPlan(option.value)} key={option.value} data-testid={`subscription-${option.value}`}>
                <span>{plan === option.value ? <Check size={16} /> : <span className="radio" />}</span>
                <b>{option.label}</b>
                <small>Save {option.discount_pct}% on every bag</small>
              </button>
            ))}
          </div>
          <button className="gold-button" onClick={startSubscription} disabled={!items.length}
            data-testid="start-subscription-button">
            Start your ritual <ArrowRight size={17} />
          </button>
        </div>
      </section>

      <section className="manifesto">
        <div className="manifesto-word">ELYSIAN</div>
        <p>“The cup is only the beginning.”</p>
      </section>
    </main>
  );
}
