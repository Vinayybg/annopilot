import type { ReactNode } from "react";

/** A panel with viewfinder crop marks in its corners. */
export default function Frame({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section className={`frame ${className}`}>
      <i className="mark tl" />
      <i className="mark tr" />
      <i className="mark bl" />
      <i className="mark br" />
      {children}
    </section>
  );
}
