import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

const get = (url, params) => api.get(url, { params }).then((response) => response.data);

export function useStorefront() {
  return useQuery({ queryKey: ["storefront"], queryFn: () => get("/storefront"), staleTime: 10 * 60_000 });
}

export function useProducts(params = {}) {
  return useQuery({ queryKey: ["products", params], queryFn: () => get("/products", params) });
}

export function useProduct(slug) {
  return useQuery({ queryKey: ["product", slug], queryFn: () => get(`/products/${slug}`), enabled: !!slug });
}

/** Server-side price of the bag: the same numbers checkout will charge. */
export function useQuote(items, { state = null, paymentMethod = "cod" } = {}) {
  return useQuery({
    queryKey: ["quote", items, state, paymentMethod],
    queryFn: () => api.post("/cart/quote", { items, state, payment_method: paymentMethod }).then((r) => r.data),
    enabled: items.length > 0,
    placeholderData: keepPreviousData,
    retry: false,
    staleTime: 30_000,
  });
}

export function usePincode(pincode) {
  return useQuery({
    queryKey: ["pincode", pincode],
    queryFn: () => get(`/pincode/${pincode}`),
    enabled: /^\d{6}$/.test(pincode || ""),
    staleTime: 60 * 60_000,
    retry: false,
  });
}

export function useOrders(enabled) {
  return useQuery({ queryKey: ["orders"], queryFn: () => get("/orders"), enabled });
}

export function useOrder(number, enabled, options = {}) {
  return useQuery({
    queryKey: ["orders", number], queryFn: () => get(`/orders/${number}`), enabled, retry: false, ...options,
  });
}

export function useInvoice(number, enabled) {
  return useQuery({
    queryKey: ["orders", number, "invoice"], queryFn: () => get(`/orders/${number}/invoice`), enabled, retry: false,
  });
}

export function useCategories() {
  return useQuery({ queryKey: ["categories"], queryFn: () => get("/categories"), staleTime: 10 * 60_000 });
}
