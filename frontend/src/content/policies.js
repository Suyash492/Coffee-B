/**
 * Store policies required by payment gateways for KYC and by Indian e-commerce rules.
 *
 * DRAFT TEXT: written as a sensible starting point for a small Indian online coffee shop.
 * Have it reviewed by a lawyer or your CA before launch. Seller details come from
 * backend/.env (SELLER_*, GRIEVANCE_OFFICER) via /api/storefront.
 *
 * Each policy is a function of `s` (store info) returning { title, updated, sections: [{ heading, body: [] }] }.
 */

const LAST_UPDATED = "25 November 2026";

const or = (value, placeholder) => value || `[${placeholder}]`;
const money = (paise) => `₹${(paise / 100).toLocaleString("en-IN")}`;

export const POLICY_LINKS = [
  ["shipping", "Shipping & delivery"],
  ["refunds", "Cancellations & refunds"],
  ["terms", "Terms of use"],
  ["privacy", "Privacy policy"],
  ["contact", "Contact us"],
];

export const POLICIES = {
  shipping: (s) => ({
    title: "Shipping & delivery",
    sections: [
      { heading: "Where we deliver", body: [
        "We deliver across India through trusted courier partners. Enter your pincode on any product page or at checkout to see whether we deliver to you and the expected delivery date.",
      ] },
      { heading: "Dispatch", body: [
        "Every bag is roasted in small batches and ground to order. Orders are usually dispatched within 1–2 working days. We don't dispatch on Sundays or public holidays.",
      ] },
      { heading: "Delivery times", body: [
        "After dispatch, delivery usually takes 1–3 days within the same region, 3–6 days to the rest of India, and up to 9 days to the North-East, Jammu & Kashmir, Ladakh, the Andaman & Nicobar Islands and Lakshadweep. These are estimates; courier delays can happen, especially in bad weather or during festivals.",
        "You'll receive SMS and WhatsApp updates when your order ships, with a tracking link.",
      ] },
      { heading: "Delivery charges", body: [
        `Delivery is free on orders of ${money(s.free_shipping_min)} or more. Below that, a delivery charge of ${money(s.shipping_fee)} applies.`,
        `Cash on delivery is available on orders up to ${money(s.cod_max)}, with a handling fee of ${money(s.cod_fee)}. All charges are shown at checkout before you pay and include GST.`,
      ] },
      { heading: "If you're not available", body: [
        "The courier will try to deliver up to three times. If delivery fails, the parcel returns to us. For prepaid orders we'll refund the amount less the delivery charges; for cash on delivery orders we may decline future cash on delivery orders.",
      ] },
      { heading: "Damaged parcels", body: [
        "If the outer packaging is visibly damaged or tampered with, please refuse the delivery or note it with the courier, and contact us within 48 hours with photos.",
      ] },
    ],
  }),

  refunds: (s) => ({
    title: "Cancellations & refunds",
    sections: [
      { heading: "Cancelling an order", body: [
        `You can cancel an order any time before it is dispatched. Write to us at ${or(s.email, "support email")} or call ${or(s.phone, "support phone")} with your order number. Prepaid orders cancelled before dispatch are refunded in full.`,
        "Once an order has been dispatched it can't be cancelled.",
      ] },
      { heading: "Returns", body: [
        "Coffee and tea are food products, so for hygiene and freshness reasons we can't accept returns of opened or unopened bags because you changed your mind.",
        "We will replace or refund your order if it arrives damaged, if you received the wrong item, or if the product is defective. Please contact us within 48 hours of delivery with your order number and photos of the product and packaging.",
        "Equipment (when sold) can be returned unused in its original packaging within 7 days of delivery, unless the product page says otherwise. Manufacturer warranties apply as stated on the product.",
      ] },
      { heading: "How refunds are paid", body: [
        "Approved refunds are made to the original payment method: UPI, card, netbanking or wallet. Refunds are started within 2 working days of approval and usually reach your account within 5–7 working days, depending on your bank.",
        "For cash on delivery orders, we'll refund to a UPI ID or bank account you share with us.",
        "If an online payment fails but money is deducted from your account, it is returned automatically by your bank or the payment gateway, usually within 5–7 working days.",
      ] },
      { heading: "Subscriptions", body: [
        "You can pause, change or cancel a repeat-delivery plan at any time before the next order is dispatched by contacting us. Deliveries already dispatched are covered by the policy above.",
      ] },
    ],
  }),

  terms: (s) => ({
    title: "Terms of use",
    sections: [
      { heading: "About us", body: [
        `This website is operated by ${or(s.name, "business name")}${s.address ? `, ${s.address}` : ""}. By using the site or placing an order, you agree to these terms.`,
      ] },
      { heading: "Products and prices", body: [
        "All prices are in Indian Rupees and include GST. Delivery and cash on delivery charges, where they apply, are shown at checkout before you pay.",
        "Coffee is a natural product: flavour, colour and aroma can vary between harvests and roasts. Product images are for illustration.",
        "We try to keep all information accurate. If a product is listed at a wrong price because of an error, we'll contact you before dispatch and you may cancel for a full refund.",
      ] },
      { heading: "Orders", body: [
        "An order is confirmed when you receive an order confirmation by SMS or WhatsApp. We may decline or cancel an order (with a full refund of any payment) if a product is unavailable, if we can't deliver to the address, or if we suspect fraud or misuse, including repeated refusal of cash on delivery orders.",
      ] },
      { heading: "Payments", body: [
        "Online payments are processed by our payment partner over a secure connection. We do not see or store your card details. Cash on delivery orders are paid to the courier at delivery.",
      ] },
      { heading: "Your account", body: [
        "You log in with a one-time code sent to your mobile number. Keep your phone secure; you're responsible for orders placed from your account.",
      ] },
      { heading: "Liability", body: [
        "To the extent allowed by law, our liability for any order is limited to the amount you paid for it. Nothing in these terms limits your rights under the Consumer Protection Act, 2019.",
      ] },
      { heading: "Governing law", body: [
        `These terms are governed by the laws of India. Courts at ${or(s.city, "city")} have jurisdiction over any dispute.`,
      ] },
    ],
  }),

  privacy: (s) => ({
    title: "Privacy policy",
    sections: [
      { heading: "What we collect", body: [
        "Your mobile number (to log you in and send order updates), your name and delivery address (to deliver your order), your email if you give it (for receipts), your GSTIN and business name if you ask for a GST invoice, and your order history.",
        "We do not collect or store card, UPI PIN or bank login details. Online payments are handled by our payment partner.",
      ] },
      { heading: "Why we use it", body: [
        "To process and deliver your orders, issue GST invoices, send order updates by SMS and WhatsApp, provide customer support, prevent fraud, and meet our legal and tax obligations. We use your data only for these purposes, in line with the Digital Personal Data Protection Act, 2023.",
      ] },
      { heading: "Who we share it with", body: [
        "Only with partners who need it to serve you: courier companies (name, phone, address), our payment gateway (phone and order amount), SMS and WhatsApp messaging providers (phone and message content), and authorities where the law requires it. We never sell your data.",
      ] },
      { heading: "How long we keep it", body: [
        "Order and invoice records are kept for at least 8 years, as required under GST law. Other data is deleted when it is no longer needed or when you ask us to delete your account, unless the law requires us to keep it.",
      ] },
      { heading: "Your rights", body: [
        `You can ask to see, correct or delete your personal data, or withdraw consent for messages, by writing to ${or(s.email, "support email")}. We'll respond within 30 days.`,
      ] },
      { heading: "Cookies and storage", body: [
        "We store your bag, last delivery address and login session in your browser so the site works smoothly. We don't use advertising cookies.",
      ] },
      { heading: "Grievance officer", body: [
        `${or(s.grievance_officer, "Grievance officer name")}, ${or(s.email, "email")}, ${or(s.phone, "phone")}. Complaints are acknowledged within 48 hours and resolved within one month.`,
      ] },
    ],
  }),

  contact: (s) => ({
    title: "Contact us",
    sections: [
      { heading: s.name || "Elysian Roasters", body: [
        `Email: ${or(s.email, "support email")}`,
        `Phone / WhatsApp: ${or(s.phone, "support phone")} (Monday to Saturday, 10 am to 6 pm)`,
        `Address: ${or(s.address, "registered business address")}`,
        ...(s.gstin ? [`GSTIN: ${s.gstin}`] : []),
        ...(s.fssai ? [`FSSAI licence no.: ${s.fssai}`] : []),
      ] },
      { heading: "Order help", body: [
        "Please include your order number (for example EL261125-AB12). You'll find it in your SMS or WhatsApp confirmation and under Account on this site.",
      ] },
      { heading: "Grievance officer", body: [
        `${or(s.grievance_officer, "Grievance officer name")}, reachable at ${or(s.email, "email")}. As required by the Consumer Protection (E-Commerce) Rules, 2020, we acknowledge complaints within 48 hours and resolve them within one month.`,
      ] },
    ],
  }),
};

export { LAST_UPDATED };
