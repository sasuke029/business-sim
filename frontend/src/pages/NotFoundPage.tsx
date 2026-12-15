import { Link } from "react-router";

export function NotFoundPage({ what = "page" }: { what?: string }) {
  return (
    <div className="max-w-xl">
      <h1 className="wide text-3xl font-bold">There is no {what} here</h1>
      <p className="mt-3 text-muted">The link may be old, or the {what} was made on a different server.</p>
      <Link to="/" className="btn btn-quiet mt-6">
        Back to your businesses
      </Link>
    </div>
  );
}
