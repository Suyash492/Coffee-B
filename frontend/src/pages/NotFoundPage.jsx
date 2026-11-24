import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";

export default function NotFoundPage() {
  return (
    <main className="page narrow">
      <h1 className="page-title">Page not found</h1>
      <p className="muted">The page you're looking for has moved or never existed.</p>
      <Link className="text-link light" to="/">Back to the shop <ArrowRight size={16} /></Link>
    </main>
  );
}
