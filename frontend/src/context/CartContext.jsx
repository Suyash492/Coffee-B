import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

const STORAGE_KEY = "elysian.cart.v1";
const CartContext = createContext(null);

/** One bag line per product + options + grind + plan combination. */
export function lineKey({ product, options = {}, customisations = {}, plan = null }) {
  const parts = [product, ...Object.entries(options).sort(), ...Object.entries(customisations).sort(), plan || "once"];
  return parts.flat().join("|");
}

function readStoredCart() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(saved) ? saved.filter((line) => line && line.product && line.quantity > 0) : [];
  } catch {
    return [];
  }
}

export function CartProvider({ children }) {
  const [lines, setLines] = useState(readStoredCart);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(lines));
  }, [lines]);

  const add = useCallback((item, quantity = 1) => {
    const key = lineKey(item);
    setLines((current) => {
      const existing = current.find((line) => line.key === key);
      if (existing) {
        return current.map((line) =>
          line.key === key ? { ...line, quantity: Math.min(20, line.quantity + quantity) } : line);
      }
      return [...current, { ...item, key, quantity: Math.min(20, quantity) }];
    });
  }, []);

  const setQuantity = useCallback((key, quantity) => {
    setLines((current) => current
      .map((line) => (line.key === key ? { ...line, quantity: Math.min(20, quantity) } : line))
      .filter((line) => line.quantity > 0));
  }, []);

  const clear = useCallback(() => setLines([]), []);

  const value = useMemo(() => ({
    lines,
    count: lines.reduce((sum, line) => sum + line.quantity, 0),
    /** What the API needs to price or order the bag: choices only, never prices. */
    items: lines.map(({ product, options, customisations, plan, quantity }) => ({
      product, options, customisations, plan, quantity,
    })),
    add,
    setQuantity,
    clear,
    open,
    setOpen,
  }), [lines, add, setQuantity, clear, open]);

  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart() {
  const context = useContext(CartContext);
  if (!context) throw new Error("useCart must be used inside <CartProvider>");
  return context;
}
