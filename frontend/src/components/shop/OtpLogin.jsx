import { useEffect, useRef, useState } from "react";
import { ArrowRight } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { formatPhone } from "@/lib/format";
import { useAuth } from "@/context/AuthContext";

/** Mobile number + one-time code. Used for login and for guest checkout. */
export default function OtpLogin({ onDone, title = "Log in with your mobile number", compact = false }) {
  const { signIn } = useAuth();
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState("phone");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [devCode, setDevCode] = useState("");
  const [wait, setWait] = useState(0);
  const codeInput = useRef(null);

  useEffect(() => {
    if (wait <= 0) return undefined;
    const timer = setTimeout(() => setWait((s) => s - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);

  useEffect(() => {
    if (step === "code") codeInput.current?.focus();
  }, [step]);

  const sendCode = async (event) => {
    event?.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/auth/otp", { phone });
      setStep("code");
      setCode("");
      setWait(data.resend_after || 30);
      setDevCode(data.dev_otp || "");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const verify = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/auth/verify", { phone, code });
      signIn(data);
      onDone?.(data.customer);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  };

  return (
    <div className={compact ? "otp-login compact" : "otp-login"} data-testid="otp-login">
      {title && <h3>{title}</h3>}
      {step === "phone" ? (
        <form onSubmit={sendCode}>
          <label className="field">
            <span>Mobile number</span>
            <div className="phone-input">
              <span>+91</span>
              <input
                type="tel"
                inputMode="numeric"
                autoComplete="tel-national"
                maxLength={10}
                placeholder="10-digit mobile number"
                value={phone}
                onChange={(e) => setPhone(e.target.value.replace(/\D/g, ""))}
                data-testid="otp-phone-input"
              />
            </div>
          </label>
          <button className="gold-button" disabled={busy || phone.length !== 10} data-testid="otp-send-button">
            {busy ? "Sending…" : "Send code"} <ArrowRight size={16} />
          </button>
        </form>
      ) : (
        <form onSubmit={verify}>
          <p className="muted">
            Enter the 6-digit code sent to <b>{formatPhone(phone)}</b>.{" "}
            <button type="button" className="link-button" onClick={() => setStep("phone")}>Change</button>
          </p>
          {devCode && (
            <p className="dev-note" data-testid="otp-dev-code">Test mode: SMS isn't connected yet. Your code is <b>{devCode}</b>.</p>
          )}
          <label className="field">
            <span>Verification code</span>
            <input
              ref={codeInput}
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
              data-testid="otp-code-input"
            />
          </label>
          <button className="gold-button" disabled={busy || code.length !== 6} data-testid="otp-verify-button">
            {busy ? "Verifying…" : "Verify"} <ArrowRight size={16} />
          </button>
          <button type="button" className="link-button resend" disabled={wait > 0 || busy} onClick={sendCode}
            data-testid="otp-resend-button">
            {wait > 0 ? `Resend code in ${wait}s` : "Resend code"}
          </button>
        </form>
      )}
      {error && <p className="error-text" role="alert" data-testid="otp-error">{error}</p>}
    </div>
  );
}
