import { NavLink } from "react-router-dom";

const nav = [
  { label: "Dashboard",  to: "/",         icon: "📊" },
  { label: "Jobs",       to: "/jobs",      icon: "💼" },
  { label: "Contacts",   to: "/contacts",  icon: "👥" },
  { label: "Companies",  to: "/companies", icon: "🏢" },
  { label: "Email",      to: "/email",     icon: "📧" },
  { label: "Import",     to: "/import",    icon: "📂" },
  { label: "Settings",   to: "/settings",  icon: "⚙️" },
];

export function Sidebar() {
  return (
    <aside className="flex w-56 flex-col border-r border-gray-200 bg-white">
      {/* Logo */}
      <div className="flex h-14 items-center px-4 border-b border-gray-200">
        <span className="font-bold text-indigo-600 text-lg">JobTracker</span>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-0.5 p-2 overflow-y-auto">
        {nav.map(({ label, to, icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            className={({ isActive }) =>
              [
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                isActive
                  ? "bg-indigo-50 text-indigo-700"
                  : "text-gray-600 hover:bg-gray-100 hover:text-gray-900",
              ].join(" ")
            }
          >
            <span>{icon}</span>
            {label}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}
