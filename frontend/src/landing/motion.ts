import { useEffect, useRef, useState, type RefObject } from "react";

/** True when the visitor asked the system for less motion. */
export function useReducedMotion() {
  const query = "(prefers-reduced-motion: reduce)";
  const [reduced, setReduced] = useState(() => typeof window !== "undefined" && !!window.matchMedia?.(query).matches);
  useEffect(() => {
    const m = window.matchMedia?.(query);
    if (!m) return;
    const onChange = () => setReduced(m.matches);
    m.addEventListener("change", onChange);
    return () => m.removeEventListener("change", onChange);
  }, []);
  return reduced;
}

/**
 * Reveals every `.reveal` element inside the returned ref as it scrolls into view
 * (fade and rise, see styles.css). Each element reveals once.
 */
export function useReveal<T extends HTMLElement>(): RefObject<T | null> {
  const ref = useRef<T>(null);
  useEffect(() => {
    const root = ref.current;
    if (!root) return;
    const items = Array.from(root.querySelectorAll<HTMLElement>(".reveal"));
    if (typeof IntersectionObserver === "undefined") {
      items.forEach((el) => el.setAttribute("data-shown", ""));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) {
            e.target.setAttribute("data-shown", "");
            io.unobserve(e.target);
          }
        }
      },
      { rootMargin: "0px 0px -10% 0px", threshold: 0.12 },
    );
    items.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);
  return ref;
}

/**
 * How far the page has scrolled through a tall element, from 0 (its top reaches the
 * header) to 1 (its bottom reaches the bottom of the screen). Updated once per frame.
 */
export function useScrollProgress(ref: RefObject<HTMLElement | null>, offsetTop = 64) {
  const [progress, setProgress] = useState(0);
  useEffect(() => {
    let frame = 0;
    const measure = () => {
      frame = 0;
      const el = ref.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const travel = rect.height - (window.innerHeight - offsetTop);
      const p = travel > 0 ? (offsetTop - rect.top) / travel : rect.top < offsetTop ? 1 : 0;
      setProgress(Math.max(0, Math.min(1, p)));
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(measure);
    };
    measure();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, [ref, offsetTop]);
  return progress;
}

/** A number that counts towards `target` over `duration` ms (instantly with reduced motion). */
export function useTicker(target: number, duration = 250, start = true) {
  const reduced = useReducedMotion();
  const [value, setValue] = useState(start && !reduced ? 0 : target);
  const from = useRef(value);
  useEffect(() => {
    if (!start) return;
    if (reduced) {
      setValue(target);
      from.current = target;
      return;
    }
    const begin = performance.now();
    const origin = from.current;
    let frame = requestAnimationFrame(function step(now) {
      const t = Math.min(1, (now - begin) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      const v = origin + (target - origin) * eased;
      setValue(v);
      from.current = v;
      if (t < 1) frame = requestAnimationFrame(step);
    });
    return () => cancelAnimationFrame(frame);
  }, [target, duration, start, reduced]);
  return value;
}
