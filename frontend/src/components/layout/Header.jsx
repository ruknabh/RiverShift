
import {
  Menu,
  Download,
  RefreshCw
} from "lucide-react";

import "./Header.css";

function Header({
  activePage,
  onMenuClick,
  apiStatus = "checking",
  onRefresh = () => {},
  onExport = () => {},
}) {
  return (
    <header className="app-header">

      {/* Left side */}
      <div className="header-left">

        <button
          className="header-icon-button mobile-menu-button"
          onClick={onMenuClick}
          aria-label="Open navigation"
        >
          <Menu size={19} />
        </button>

        <div className="breadcrumb">
          <span>RiverShift</span>
          <span className="breadcrumb-separator">/</span>
          <strong>{activePage}</strong>
        </div>

      </div>

      {/* Right side */}
      <div className="header-right">

        <div className={`api-status ${apiStatus}`}>
          <span className="api-status-dot" />

          {apiStatus === "online"
            ? "API Connected"
            : apiStatus === "offline"
            ? "API Offline"
            : "Checking API"}
        </div>

        <button
          className="header-icon-button"
          onClick={onRefresh}
          title="Refresh"
        >
          <RefreshCw size={17} />
        </button>

        {/* <button
          className="export-button"
          onClick={onExport}
        >
          <Download size={15} />
          <span>Export Report</span>
        </button> */}

      </div>
    </header>
  );
}

export default Header;
