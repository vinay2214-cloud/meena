const REPO_URL = "https://github.com/vinay2214-cloud/meena";

const linkClass =
  "rounded-sm underline underline-offset-4 hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none";

export function SiteFooter() {
  return (
    <footer className="border-t">
      <div className="mx-auto flex w-full max-w-7xl flex-col gap-2 px-4 py-6 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p>
          <strong className="font-semibold text-foreground">Not medical advice.</strong>{" "}
          Meena is an AI character for practice.
        </p>
        <ul className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <li>
            <a href={REPO_URL} rel="noreferrer" className={linkClass}>
              Source on GitHub
            </a>
          </li>
          <li>
            <a href={`${REPO_URL}/blob/main/LICENSE`} rel="noreferrer" className={linkClass}>
              MIT licence
            </a>
          </li>
        </ul>
      </div>
    </footer>
  );
}
