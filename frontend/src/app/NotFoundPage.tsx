import { Link } from "react-router-dom";

export function NotFoundPage() {
  return <main className="not-found"><p className="eyebrow">404 · Route not found</p><h1>This workspace path doesn’t exist.</h1><p>The project may have moved, or the link may be incomplete.</p><Link className="button button--primary" to="/">Return to projects</Link></main>;
}
