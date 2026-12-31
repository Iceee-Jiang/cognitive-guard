import { motion } from "motion/react";
import type { ReactNode } from "react";
import { SPRING, SPRING_SOFT } from "./motion";

const TINTS = {
  violet: "bg-[#d0bab5]/70",
  red: "bg-[#f9e6d7]",
  blue: "bg-[#9da8b5]/45",
} as const;

/**
 * Frosted card on the flat ground. `tint` is kept for API compatibility.
 */
export default function Folder({
  tint = "violet",
  className = "",
  delay = 0,
  children,
}: {
  tint?: keyof typeof TINTS;
  className?: string;
  delay?: number;
  children: ReactNode;
}) {
  return (
    <motion.div
      variants={{
        hidden: { opacity: 0, y: 24 },
        rest: { opacity: 1, y: 0 },
      }}
      initial="hidden"
      animate="rest"
      whileHover={{ y: -2, transition: SPRING }}
      transition={{ ...SPRING_SOFT, delay }}
      className={`relative ${className}`}
    >
      <div className="pocket relative z-10 flex h-full flex-col overflow-hidden rounded-[22px] p-5">
        <div className="relative flex flex-1 flex-col">{children}</div>
      </div>
    </motion.div>
  );
}
