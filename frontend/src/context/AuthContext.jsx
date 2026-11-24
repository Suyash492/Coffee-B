import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, TOKEN_KEY } from "@/lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const queryClient = useQueryClient();
  const [customer, setCustomer] = useState(null);
  const [ready, setReady] = useState(() => !localStorage.getItem(TOKEN_KEY));

  useEffect(() => {
    if (!localStorage.getItem(TOKEN_KEY)) return;
    api.get("/auth/me")
      .then((response) => setCustomer(response.data))
      .catch((error) => {
        if (error?.response?.status === 401) localStorage.removeItem(TOKEN_KEY);
      })
      .finally(() => setReady(true));
  }, []);

  const signIn = useCallback(({ token, customer: signedIn }) => {
    localStorage.setItem(TOKEN_KEY, token);
    setCustomer(signedIn);
    queryClient.invalidateQueries({ queryKey: ["orders"] });
  }, [queryClient]);

  const signOut = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setCustomer(null);
    queryClient.removeQueries({ queryKey: ["orders"] });
  }, [queryClient]);

  const value = useMemo(
    () => ({ customer, ready, signIn, signOut, setCustomer }),
    [customer, ready, signIn, signOut],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
