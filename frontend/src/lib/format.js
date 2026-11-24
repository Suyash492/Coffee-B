const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const inrPaise = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 2 });

/** Format an amount in paise as rupees: 74900 -> "₹749", 71333 -> "₹713.33". */
export function rupees(paise, { exact = false } = {}) {
  if (paise == null) return "";
  return exact || paise % 100 ? inrPaise.format(paise / 100) : inr.format(paise / 100);
}

export function percentOff(price, mrp) {
  return mrp > price ? Math.round(((mrp - price) / mrp) * 100) : 0;
}

/** "2026-12-02" -> "Wed, 2 Dec" */
export function shortDate(iso) {
  if (!iso) return "";
  return new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", {
    weekday: "short", day: "numeric", month: "short",
  });
}

export function longDate(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });
}

export function formatPhone(phone) {
  return phone ? `+91 ${phone.slice(0, 5)} ${phone.slice(5)}` : "";
}

const ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven",
  "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"];
const TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"];

function belowHundred(n) {
  return n < 20 ? ONES[n] : `${TENS[Math.floor(n / 10)]}${n % 10 ? ` ${ONES[n % 10]}` : ""}`;
}

function belowThousand(n) {
  const hundreds = Math.floor(n / 100);
  const rest = n % 100;
  return [hundreds ? `${ONES[hundreds]} Hundred` : "", rest ? belowHundred(rest) : ""].filter(Boolean).join(" ");
}

/** Indian numbering in words for invoices: 157800 paise -> "Rupees One Thousand Five Hundred Seventy Eight Only" */
export function amountInWords(paise) {
  let n = Math.floor(paise / 100);
  const p = paise % 100;
  if (n === 0 && p === 0) return "Rupees Zero Only";
  const parts = [];
  const units = [[10000000, "Crore"], [100000, "Lakh"], [1000, "Thousand"]];
  for (const [size, name] of units) {
    if (n >= size) {
      parts.push(`${size === 10000000 ? amountInWords(Math.floor(n / size) * 100).replace(/^Rupees | Only$/g, "") : belowHundred(Math.floor(n / size))} ${name}`);
      n %= size;
    }
  }
  if (n) parts.push(belowThousand(n));
  const words = `Rupees ${parts.join(" ")}`;
  return p ? `${words} and ${belowHundred(p)} Paise Only` : `${words} Only`;
}
