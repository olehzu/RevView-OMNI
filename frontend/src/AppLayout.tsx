import type { ReactNode } from "react";

/** The shell every page renders in: the product name and a main region. */
function AppLayout({ children }: { children: ReactNode }) {
  return (
    <div className="app-frame">
      <aside className="side-nav">
        <a className="brand" href="/">
          RO<span>◆</span>
        </a>
        <div className="brand-wordmark">
          RevView<span>/OMNI</span>
        </div>
        <nav aria-label="Primary navigation">
          <a className="nav-item nav-item-active" href="/">
            ◫ <span>Jira tickets</span>
          </a>
          <a className="nav-item" href="/?packages=1">
            ▣ <span>Review packages</span>
          </a>
          <a className="nav-item" href="/">
            ◌ <span>Activity</span>
          </a>
        </nav>
        <div className="nav-footer">
          <span className="avatar">AU</span>
          <span>Author workspace</span>
        </div>
      </aside>
      <div className="app-content">
        <header className="top-bar">
          <span className="breadcrumb">Engineering / Reviews</span>
          <span className="top-help">Synthetic Data · Central Time</span>
        </header>
        <main>{children}</main>
      </div>
    </div>
  );
}

export default AppLayout;
