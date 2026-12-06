import type { ReactNode } from "react";
import { Brand } from "./ui/Brand";

/** The shell every page renders in: the product name and a main region. */
function AppLayout({
  children,
  toolbar,
}: {
  children: ReactNode;
  toolbar?: ReactNode;
}) {
  return (
    <>
      <a className="app-skip" href="#workspace-content">
        Skip to content
      </a>
      <header className="app-header">
        <div className="app-header-inner">
          <Brand />
          {toolbar}
        </div>
      </header>
      <main className="app-main" id="workspace-content" tabIndex={-1}>
        {children}
      </main>
    </>
  );
}

export default AppLayout;
