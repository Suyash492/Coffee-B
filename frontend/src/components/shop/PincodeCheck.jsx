import { useState } from "react";
import { MapPin } from "lucide-react";
import { usePincode } from "@/hooks/useShop";
import { shortDate } from "@/lib/format";

const SAVED_KEY = "elysian.pincode";

/** "Check delivery" box for product pages: serviceability, delivery date and COD. */
export default function PincodeCheck() {
  const [input, setInput] = useState(() => localStorage.getItem(SAVED_KEY) || "");
  const [pincode, setPincode] = useState(input.length === 6 ? input : "");
  const { data, isFetching, isError } = usePincode(pincode);

  const submit = (event) => {
    event.preventDefault();
    if (/^\d{6}$/.test(input)) {
      setPincode(input);
      localStorage.setItem(SAVED_KEY, input);
    }
  };

  return (
    <form className="pincode-check" onSubmit={submit} data-testid="pincode-check">
      <label htmlFor="pincode-check-input"><MapPin size={14} /> Check delivery</label>
      <div className="pincode-row">
        <input
          id="pincode-check-input"
          inputMode="numeric"
          maxLength={6}
          placeholder="Enter pincode"
          value={input}
          onChange={(e) => setInput(e.target.value.replace(/\D/g, ""))}
          data-testid="pincode-check-input"
        />
        <button type="submit" disabled={input.length !== 6} data-testid="pincode-check-button">Check</button>
      </div>
      <p className="pincode-result" aria-live="polite" data-testid="pincode-check-result">
        {isFetching && "Checking…"}
        {!isFetching && isError && "Couldn't check right now. Please try again."}
        {!isFetching && data && (data.serviceable ? (
          <>
            Delivery to {data.city ? `${data.city}, ` : ""}{data.state || data.pincode} by{" "}
            <b>{shortDate(data.deliver_by)}</b>
            {data.cod_available ? " · Cash on delivery available" : " · Prepaid only"}
          </>
        ) : (
          <span className="error-text">{data.error || "Sorry, we don't deliver to this pincode yet."}</span>
        ))}
      </p>
    </form>
  );
}
