import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, Minus, Plus } from "lucide-react";
import OptionChips from "@/components/shop/OptionChips";
import PincodeCheck from "@/components/shop/PincodeCheck";
import PriceTag from "@/components/shop/PriceTag";
import { useCart } from "@/context/CartContext";
import { useProduct, useStorefront } from "@/hooks/useShop";
import { rupees } from "@/lib/format";

export default function ProductPage() {
  const { slug } = useParams();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { add, setOpen } = useCart();
  const { data: product, isLoading, isError } = useProduct(slug);
  const { data: storefront } = useStorefront();

  const category = product?.category_info;
  const axes = useMemo(() => category?.variant_axes || [], [category]);
  const customisations = category?.customisations || [];

  const [options, setOptions] = useState({});
  const [custom, setCustom] = useState({});
  const [plan, setPlan] = useState(params.get("plan"));
  const [quantity, setQuantity] = useState(1);

  // Defaults once the product arrives: cheapest variant, default grind.
  useEffect(() => {
    if (!product) return;
    const cheapest = [...product.variants].sort((a, b) => a.price - b.price)[0];
    setOptions(cheapest.options);
    setCustom(Object.fromEntries((product.category_info.customisations || []).map((c) => [c.key, c.default])));
    setQuantity(1);
  }, [product]);

  useEffect(() => {
    if (product) document.title = `${product.name} — Elysian Roasters`;
  }, [product]);

  const variant = useMemo(
    () => product?.variants.find((v) => axes.every((a) => v.options[a.key] === options[a.key])),
    [product, axes, options],
  );
  const planInfo = storefront?.plans.find((p) => p.value === plan);
  // Same rounding as the server: plan discount to the nearest whole rupee.
  const unitPrice = variant ? variant.price - Math.round((variant.price * (planInfo?.discount_pct || 0)) / 10000) * 100 : 0;

  if (isLoading) return <main className="page"><div className="product-layout"><div className="skeleton-card tall" /></div></main>;
  if (isError || !product) {
    return (
      <main className="page narrow">
        <h1 className="page-title">Not found</h1>
        <p className="muted">This coffee isn't available any more.</p>
        <Link className="text-link light" to="/#collection">Back to the collection <ArrowRight size={16} /></Link>
      </main>
    );
  }

  const labels = {};
  axes.forEach((a) => { labels[a.key] = a.values.find((v) => v.value === options[a.key])?.label; });
  customisations.forEach((c) => { labels[c.key] = c.values.find((v) => v.value === custom[c.key])?.label; });

  const addToBag = (thenCheckout) => {
    add({
      product: product.slug, name: product.name, image: product.images?.[0],
      options, customisations: custom, plan: plan || null, unit_price: unitPrice, option_labels: labels,
    }, quantity);
    if (thenCheckout) navigate("/checkout");
    else setOpen(true);
  };

  const attributes = product.attributes || {};

  return (
    <main className="page product-page" data-testid="product-page">
      <Link className="back-link" to="/#collection"><ArrowLeft size={14} /> Collection</Link>
      <div className="product-layout">
        <div className="product-gallery">
          <img src={product.images?.[0]} alt={product.name} />
        </div>

        <div className="product-info">
          <span className="product-index">
            {category.name.toUpperCase()}{attributes.roast ? ` / ${attributes.roast.toUpperCase()} ROAST` : ""}
          </span>
          <h1>{product.name}</h1>
          <p className="product-tagline">{product.tagline}</p>

          {variant && (
            <div className="product-price">
              <PriceTag price={unitPrice} mrp={variant.mrp} size="lg" testId="product-price" />
              <small>Inclusive of all taxes</small>
            </div>
          )}

          {axes.map((axis) => (
            <OptionChips key={axis.key} name={`option-${axis.key}`} label={axis.label}
              options={axis.values.filter((v) => product.variants.some((pv) => pv.options[axis.key] === v.value))
                .map((v) => {
                  const pv = product.variants.find((x) => x.options[axis.key] === v.value);
                  return { ...v, extra: rupees(pv.price) };
                })}
              value={options[axis.key]} onChange={(value) => setOptions((o) => ({ ...o, [axis.key]: value }))} />
          ))}

          {customisations.map((c) => (
            <OptionChips key={c.key} name={`custom-${c.key}`} label={c.label}
              hint={c.key === "grind" ? "Ground fresh, just before dispatch" : null}
              options={c.values} value={custom[c.key]} onChange={(value) => setCustom((o) => ({ ...o, [c.key]: value }))} />
          ))}

          {category.subscribable && storefront?.plans && (
            <OptionChips name="plan" label="Purchase"
              options={[{ value: null, label: "One-time" },
                ...storefront.plans.map((p) => ({ value: p.value, label: p.label, extra: `−${p.discount_pct}%` }))]}
              value={plan || null} onChange={setPlan} />
          )}

          <div className="buy-row">
            <div className="quantity large" aria-label="Quantity">
              <button onClick={() => setQuantity((q) => Math.max(1, q - 1))} aria-label="Fewer"><Minus size={14} /></button>
              <span data-testid="product-quantity">{quantity}</span>
              <button onClick={() => setQuantity((q) => Math.min(20, q + 1))} aria-label="More"><Plus size={14} /></button>
            </div>
            <button className="gold-button light" onClick={() => addToBag(false)} disabled={!variant}
              data-testid="product-add-to-bag">
              Add to bag — {rupees(unitPrice * quantity)}
            </button>
          </div>
          <button className="outline-button" onClick={() => addToBag(true)} disabled={!variant}
            data-testid="product-buy-now">Buy now</button>

          <PincodeCheck />

          <dl className="spec-list">
            {category.attributes.filter((a) => attributes[a.key]).map((a) => (
              <div key={a.key}>
                <dt>{a.label}</dt>
                <dd>{Array.isArray(attributes[a.key]) ? attributes[a.key].join(", ") : attributes[a.key]}</dd>
              </div>
            ))}
            {(product.hsn || category.hsn) && <div><dt>HSN</dt><dd>{product.hsn || category.hsn}</dd></div>}
          </dl>
        </div>
      </div>
    </main>
  );
}
