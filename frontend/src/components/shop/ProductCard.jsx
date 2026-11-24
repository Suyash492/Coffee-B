import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowUpRight } from "lucide-react";
import { useCart } from "@/context/CartContext";
import { rupees } from "@/lib/format";

/** The options a quick-add uses: cheapest variant plus each customisation's default. */
export function defaultSelection(product, category) {
  const variant = [...product.variants].sort((a, b) => a.price - b.price)[0];
  const customisations = {};
  const labels = {};
  for (const axis of category?.variant_axes || []) {
    const value = variant.options[axis.key];
    labels[axis.key] = axis.values.find((v) => v.value === value)?.label || value;
  }
  for (const custom of category?.customisations || []) {
    customisations[custom.key] = custom.default;
    labels[custom.key] = custom.values.find((v) => v.value === custom.default)?.label;
  }
  return { variant, customisations, labels };
}

/** Collection card. Quick-add puts the smallest size with the default grind in the bag. */
export default function ProductCard({ product, index, category }) {
  const { add, setOpen } = useCart();
  const { variant, customisations, labels } = defaultSelection(product, category);
  const facts = product.attributes || {};

  const quickAdd = () => {
    add({
      product: product.slug,
      name: product.name,
      image: product.images?.[0],
      options: variant.options,
      customisations,
      plan: null,
      unit_price: variant.price,
      option_labels: labels,
    });
    setOpen(true);
  };

  return (
    <motion.article className={`product-card product-${index % 3}`} whileHover={{ y: -8 }}
      data-testid={`product-card-${product.slug}`}>
      <Link className="product-image" to={`/product/${product.slug}`} data-testid={`product-details-${product.slug}`}>
        <img src={product.images?.[0]} alt={product.name} loading="lazy" decoding="async" />
        <span className="view-pill">VIEW DETAILS <ArrowUpRight size={14} /></span>
      </Link>
      <div className="product-meta">
        <div>
          <span className="product-index">{String(index + 1).padStart(2, "0")} / {facts.roast || category?.name}</span>
          <h3>{product.name}</h3>
          <p>{facts.origin || product.tagline}</p>
        </div>
        <button className="add-button" onClick={quickAdd} aria-label={`Add ${product.name} to bag`}
          data-testid={`add-to-cart-${product.slug}`}>
          + <span>{rupees(variant.price)}</span>
        </button>
      </div>
      {Array.isArray(facts.notes) && (
        <div className="notes">{facts.notes.map((note) => <span key={note}>{note}</span>)}</div>
      )}
    </motion.article>
  );
}
