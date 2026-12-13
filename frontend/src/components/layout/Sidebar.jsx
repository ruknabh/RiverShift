
import {
  Activity,
  Map,
  TrendingUp,
  BrainCircuit,
  MapPin,
  FileText,
  Waves,
  PanelLeftClose,
  PanelLeftOpen
} from "lucide-react";

import "./Sidebar.css";

const navigationItems = [
  { label: "Overview", icon: Activity },
  { label: "GIS Explorer", icon: Map },
  { label: "Temporal Analysis", icon: TrendingUp },
  { label: "AI Model", icon: BrainCircuit },
  { label: "Hotspots", icon: MapPin },
  { label: "Reports", icon: FileText },
];

function Sidebar({
  activePage,
  setActivePage,
  collapsed,
  setCollapsed,
  mobileOpen,
  setMobileOpen
}) {
  return (
    <>
      <aside
        className={`sidebar ${collapsed ? "collapsed" : ""} ${
          mobileOpen ? "mobile-open" : ""
        }`}
      >
        {/* Application branding */}
        <div className="sidebar-brand">
          <div className="brand-icon">
            <Waves size={23} />
          </div>

          {!collapsed && <span>RiverShift</span>}
        </div>

        {/* Navigation */}
        <div className="sidebar-section-label">
          {!collapsed && "WORKSPACE"}
        </div>

        <nav className="sidebar-navigation">
          {navigationItems.map((item) => {
            const Icon = item.icon;

            return (
              <button
                key={item.label}
                className={`sidebar-nav-item ${
                  activePage === item.label ? "active" : ""
                }`}
                onClick={() => {
                  setActivePage(item.label);
                  setMobileOpen(false);
                }}
                title={collapsed ? item.label : ""}
              >
                <Icon size={19} strokeWidth={1.8} />

                {!collapsed && <span>{item.label}</span>}
              </button>
            );
          })}
        </nav>

        {/* Bottom section */}
        <div className="sidebar-bottom">

          {!collapsed && (
            <div className="project-information">
              <span className="project-status-dot" />

              <div>
                <strong>Lower Brahmaputra</strong>
                <small>Research workspace</small>
              </div>
            </div>
          )}

          <button
            className="sidebar-collapse-button"
            onClick={() => setCollapsed(!collapsed)}
          >
            {collapsed ? (
              <PanelLeftOpen size={18} />
            ) : (
              <PanelLeftClose size={18} />
            )}

            {!collapsed && <span>Collapse sidebar</span>}
          </button>

        </div>
      </aside>

      {/* Mobile overlay */}
      {mobileOpen && (
        <div
          className="sidebar-overlay"
          onClick={() => setMobileOpen(false)}
        />
      )}
    </>
  );
}

export default Sidebar;
