/** Opens the payment gateway's checkout. The backend decides the gateway; this just follows it. */

const SCRIPTS = {
  cashfree: "https://sdk.cashfree.com/js/v3/cashfree.js",
};

const loading = {};

function loadScript(src) {
  if (!loading[src]) {
    loading[src] = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = src;
      script.async = true;
      script.onload = resolve;
      script.onerror = () => {
        delete loading[src];
        reject(new Error("Couldn't load the payment page. Check your connection and try again."));
      };
      document.head.appendChild(script);
    });
  }
  return loading[src];
}

/** Redirects the browser to the gateway. It comes back to /order/<number>?payment=return. */
export async function openCheckout(checkout) {
  if (checkout?.provider === "cashfree") {
    await loadScript(SCRIPTS.cashfree);
    const cashfree = window.Cashfree({ mode: checkout.mode === "production" ? "production" : "sandbox" });
    return cashfree.checkout({ paymentSessionId: checkout.payment_session_id, redirectTarget: "_self" });
  }
  throw new Error("This payment method isn't available right now.");
}
