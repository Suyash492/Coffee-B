import Lenis from "lenis";

let instance = null;

/** Start smooth scrolling once for the whole app; returns a cleanup function. */
export function startSmoothScroll() {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return () => {};
  instance = new Lenis({ duration: 1.2, smoothWheel: true });
  let frame;
  const raf = (time) => {
    instance.raf(time);
    frame = requestAnimationFrame(raf);
  };
  frame = requestAnimationFrame(raf);
  return () => {
    cancelAnimationFrame(frame);
    instance.destroy();
    instance = null;
  };
}

export function scrollToTop() {
  if (instance) instance.scrollTo(0, { immediate: true });
  else window.scrollTo(0, 0);
}

export function scrollToElement(element) {
  if (!element) return;
  if (instance) instance.scrollTo(element, { offset: -82 });
  else element.scrollIntoView({ behavior: "smooth" });
}
