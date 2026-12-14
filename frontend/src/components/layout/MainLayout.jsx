
import { useState } from "react";

import Sidebar from "./Sidebar";
import Header from "./Header";

import "./MainLayout.css";

function MainLayout({
  children,
  apiStatus = "checking",
  onRefresh = () => {},
  onExport = () => {},
}) {
  const [activePage, setActivePage] = useState("Overview");
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="application-layout">

      <Sidebar
        activePage={activePage}
        setActivePage={setActivePage}
        collapsed={collapsed}
        setCollapsed={setCollapsed}
        mobileOpen={mobileOpen}
        setMobileOpen={setMobileOpen}
      />

      <main className={`main-content ${collapsed ? "expanded" : ""}`}>

        <Header
            activePage={activePage}
            apiStatus={apiStatus}
            onMenuClick={() => setMobileOpen(true)}
            onRefresh={onRefresh}
            onExport={onExport}
        />

        <div className="page-container">
          {typeof children === "function"
            ? children(activePage)
            : children}
        </div>

      </main>

    </div>
  );
}

export default MainLayout;
