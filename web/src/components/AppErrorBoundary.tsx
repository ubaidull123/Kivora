import { Component, type ReactNode } from "react";
import { SupportReportDialog } from "./SupportReportDialog";

interface AppErrorBoundaryProps {
  children: ReactNode;
}

interface AppErrorBoundaryState {
  hasError: boolean;
  errorType: string;
  showReport: boolean;
}

export class AppErrorBoundary extends Component<
  AppErrorBoundaryProps,
  AppErrorBoundaryState
> {
  state: AppErrorBoundaryState = {
    hasError: false,
    errorType: "Error",
    showReport: false,
  };

  static getDerivedStateFromError(error: Error): AppErrorBoundaryState {
    return {
      hasError: true,
      errorType: error?.name?.slice(0, 80) || "Error",
      showReport: false,
    };
  }

  render() {
    if (!this.state.hasError) return this.props.children;

    return (
      <main className="flex min-h-screen items-center justify-center bg-paper px-5 py-10 text-ink-1">
        <section
          aria-labelledby="app-error-title"
          className="w-full max-w-lg rounded-3xl border border-border bg-surface-1 p-7 shadow-[var(--k-shadow)]"
        >
          <div className="mb-5 flex h-11 w-11 items-center justify-center rounded-2xl bg-danger-soft text-danger">
            <span aria-hidden="true" className="text-lg font-semibold">!</span>
          </div>
          <h1 id="app-error-title" className="font-display text-2xl font-semibold">
            Kivora hit a problem
          </h1>
          <p className="mt-2 text-sm leading-6 text-ink-2">
            Your study data is still saved. Reload the app, or report this app
            problem so it can be fixed.
          </p>
          <div className="mt-6 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="inline-flex h-9 items-center justify-center rounded-xl bg-accent px-3.5 text-[13px] font-medium text-paper hover:bg-accent/90"
            >
              Reload Kivora
            </button>
            <button
              type="button"
              onClick={() => this.setState({ showReport: true })}
              className="inline-flex h-9 items-center justify-center rounded-xl border border-border px-3.5 text-[13px] font-medium text-ink-2 hover:bg-surface-2"
            >
              Report app problem
            </button>
          </div>
          <p className="mt-4 text-xs text-ink-3">
            The report form includes only the page, error type, and time. It
            excludes your files, chat, and API keys.
          </p>
        </section>
        {this.state.showReport ? (
          <SupportReportDialog
            page={window.location.pathname}
            errorType={this.state.errorType}
            onClose={() => this.setState({ showReport: false })}
          />
        ) : null}
      </main>
    );
  }
}
