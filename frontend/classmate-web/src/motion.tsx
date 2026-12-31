import { motion, type HTMLMotionProps, type Transition } from "motion/react";
import { forwardRef, useState, type PointerEvent, type ReactNode } from "react";

// Under-damped springs: they overshoot slightly, then settle like a damped coil.
export const SPRING: Transition = { type: "spring", stiffness: 520, damping: 18, mass: 0.8 };
export const SPRING_SOFT: Transition = { type: "spring", stiffness: 260, damping: 20, mass: 1 };
export const SPRING_SNAPPY: Transition = { type: "spring", stiffness: 700, damping: 30 };

export const enter = {
  initial: { opacity: 0, y: 18, scale: 0.96 },
  animate: { opacity: 1, y: 0, scale: 1 },
  transition: SPRING_SOFT,
};

type PressProps = HTMLMotionProps<"button"> & {
  lift?: boolean;
  ripple?: boolean;
  /** Plain press: short eased tween, no spring overshoot. */
  plain?: boolean;
};

const PLAIN: Transition = { type: "tween", duration: 0.15, ease: "easeOut" };

interface Ripple {
  id: number;
  x: number;
  y: number;
  size: number;
}

let rippleId = 0;

/** Button with springy press, release, and a click ripple. */
const Press = forwardRef<HTMLButtonElement, PressProps>(function Press(
  {
    lift,
    plain,
    ripple = true,
    disabled,
    children,
    className = "",
    style,
    onPointerDown,
    ...props
  },
  ref,
) {
  const [ripples, setRipples] = useState<Ripple[]>([]);
  // Ripples need a positioned host; keep explicit absolute/fixed positioning intact.
  const positioned = /\b(absolute|fixed|relative|sticky)\b/.test(className);

  const handlePointerDown = (e: PointerEvent<HTMLButtonElement>) => {
    onPointerDown?.(e);
    if (disabled || !ripple) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    // Diameter reaching the farthest corner from the click point.
    const size = 2 * Math.hypot(Math.max(x, rect.width - x), Math.max(y, rect.height - y));
    setRipples((r) => [...r, { id: ++rippleId, x, y, size }]);
  };

  return (
    <motion.button
      ref={ref}
      disabled={disabled}
      whileHover={disabled || plain ? undefined : lift ? { y: -4, scale: 1.015 } : { scale: 1.06 }}
      whileTap={disabled ? undefined : plain ? { scale: 0.97 } : { scale: lift ? 0.97 : 0.88 }}
      transition={plain ? PLAIN : SPRING}
      className={className}
      style={positioned ? style : { position: "relative", ...style }}
      onPointerDown={handlePointerDown}
      {...props}
    >
      {children as ReactNode}
      <span
        aria-hidden
        className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit]"
      >
        {ripples.map((r) => (
          <motion.span
            key={r.id}
            className="absolute rounded-full bg-current"
            style={{
              left: r.x - r.size / 2,
              top: r.y - r.size / 2,
              width: r.size,
              height: r.size,
            }}
            initial={{ scale: 0, opacity: 0.28 }}
            animate={{ scale: 1, opacity: 0 }}
            transition={{
              scale: { type: "spring", stiffness: 120, damping: 20, mass: 0.6 },
              opacity: { duration: 0.7, ease: [0.4, 0, 0.6, 1] },
            }}
            onAnimationComplete={() =>
              setRipples((list) => list.filter((item) => item.id !== r.id))
            }
          />
        ))}
      </span>
    </motion.button>
  );
});

export default Press;
