import { SystemStatus } from "@/features/system-status";
import { env } from "@/shared/config/env";

const foundations = [
  {
    title: "Feature modules",
    description: "Product capabilities stay isolated behind small public APIs.",
  },
  {
    title: "Typed boundaries",
    description: "Configuration and transport concerns are explicit and testable.",
  },
  {
    title: "Deployment ready",
    description: "Vite builds static assets served by an unprivileged web server.",
  },
] as const;

export function App() {
  return (
    <main className="app-shell">
      <section className="hero" aria-labelledby="page-title">
        <div className="hero__content">
          <p className="eyebrow">Production foundation</p>
          <h1 id="page-title">{env.appName}</h1>
          <p className="hero__summary">
            A clean, modular starting point for intelligent workflows.
          </p>
          <SystemStatus />
        </div>

        <div className="hero__mark" aria-hidden="true">
          Y
        </div>
      </section>

      <section className="foundations" aria-labelledby="foundations-title">
        <div className="section-heading">
          <p className="eyebrow">Architecture</p>
          <h2 id="foundations-title">Ready for the first feature</h2>
        </div>

        <div className="foundation-grid">
          {foundations.map((foundation, index) => (
            <article className="foundation-card" key={foundation.title}>
              <span className="foundation-card__number">
                {String(index + 1).padStart(2, "0")}
              </span>
              <h3>{foundation.title}</h3>
              <p>{foundation.description}</p>
            </article>
          ))}
        </div>
      </section>

      <footer className="footer">
        <span>Yani AI</span>
        <span>React + TypeScript</span>
      </footer>
    </main>
  );
}
