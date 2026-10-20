import { Link } from "react-router-dom";
import { Button } from "../components/ui/Button";
import { Card, CardContent } from "../components/ui/Card";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-lg py-16">
      <Card>
        <CardContent className="pt-8 text-center">
          <p className="text-sm font-medium text-accent">404</p>
          <h1 className="mt-2 text-2xl font-semibold text-ink-1">
            This page was moved or deleted.
          </h1>
          <p className="mt-2 text-sm text-ink-2">
            Try the home page, or search for what you need.
          </p>
          <Link to="/" className="mt-5 inline-block">
            <Button>Go to home</Button>
          </Link>
        </CardContent>
      </Card>
    </div>
  );
}
