import { useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Camera,
  Compass,
  FileText,
  Film,
  History,
  LayoutDashboard,
  MapPin,
  Menu,
  Satellite,
  SlidersHorizontal,
  X,
} from 'lucide-react';
import { useRoadDamage } from '../context/RoadDamageContext';
import { BackendSettingsModal } from './BackendSettingsModal';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/image-analysis', label: 'Image Analysis', icon: Camera },
  { to: '/video-analysis', label: 'Video Analysis', icon: Film },
  { to: '/history', label: 'Saved History', icon: History },
  { to: '/map', label: 'GPS Damage Map', icon: MapPin },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/reports', label: 'Reports', icon: FileText },
];

export function Layout({ children }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const { gpsMode, setGpsMode, backendHealth, connectionMode, setIsSettingsOpen } =
    useRoadDamage();

  const currentNav = NAV_ITEMS.find((n) => n.to === location.pathname) || NAV_ITEMS[0];

  const SidebarContent = (
    <div className="flex h-full flex-col justify-between bg-slate-900 text-slate-200">
      <div>
        <div className="flex items-center justify-between px-5 py-5 border-b border-slate-800">
          <NavLink
            to="/"
            onClick={() => setMobileOpen(false)}
            className="font-display text-lg font-bold tracking-tight text-white whitespace-nowrap shrink-0"
          >
            RoadDamageAI
          </NavLink>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden rounded-md p-1 text-slate-400 hover:text-white"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="px-3 py-4 space-y-1" aria-label="Main navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors whitespace-nowrap shrink-0 ${
                  isActive
                    ? 'bg-amber-500 text-slate-950 font-semibold'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="border-t border-slate-800 p-4 space-y-3">
        <div>
          <div className="flex items-center justify-between text-xs text-slate-400 mb-1.5">
            <span>GPS Mode</span>
            <span className="font-mono text-slate-300">
              {gpsMode === 'real' ? 'Device' : 'Simulated'}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-1 rounded-lg bg-slate-950 p-1">
            <button
              type="button"
              onClick={() => void setGpsMode('simulated')}
              className={`flex items-center justify-center gap-1 rounded-md px-2 py-1.5 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer ${
                gpsMode === 'simulated'
                  ? 'bg-slate-800 text-white'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Compass className="h-3.5 w-3.5 shrink-0" />
              <span>Simulated</span>
            </button>
            <button
              type="button"
              onClick={() => void setGpsMode('real')}
              className={`flex items-center justify-center gap-1 rounded-md px-2 py-1.5 text-xs font-medium transition-colors whitespace-nowrap cursor-pointer ${
                gpsMode === 'real'
                  ? 'bg-amber-500 text-slate-950 font-semibold'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Satellite className="h-3.5 w-3.5 shrink-0" />
              <span>Real GPS</span>
            </button>
          </div>
        </div>

        <button
          type="button"
          onClick={() => setIsSettingsOpen(true)}
          className="w-full flex items-center justify-between rounded-lg border border-slate-700 bg-slate-800/70 px-3 py-2 text-xs text-slate-200 hover:bg-slate-800 transition-colors cursor-pointer"
        >
          <span className="truncate font-medium">
            {backendHealth.connected
              ? 'FastAPI Connected'
              : connectionMode === 'preview'
                ? 'Backend offline'
                : 'Backend Settings'}
          </span>
          <SlidersHorizontal className="h-3.5 w-3.5 shrink-0 text-slate-400" />
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">
        {SidebarContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-950/50"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-64 max-w-[80vw] h-full">
            {SidebarContent}
          </aside>
        </div>
      )}

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-4 border-b border-slate-200 bg-white/95 backdrop-blur-sm px-4 sm:px-8 h-16">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-lg border border-slate-200 p-2 text-slate-700 hover:bg-slate-100"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="flex items-center gap-2 text-sm min-w-0">
              <span className="hidden sm:inline text-slate-400 whitespace-nowrap">
                RoadDamageAI
              </span>
              <span className="hidden sm:inline text-slate-300" aria-hidden="true">
                /
              </span>
              <h1 className="font-display text-base sm:text-lg font-semibold text-slate-900 truncate">
                {currentNav.label}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-4 shrink-0">
            <span className="hidden md:inline-flex items-center gap-1.5 text-xs text-slate-600 whitespace-nowrap">
              <span className="font-medium text-slate-800">
                {gpsMode === 'real' ? 'Real GPS' : 'Simulated GPS'}
              </span>
              <span aria-hidden="true">·</span>
              <span>{backendHealth.connected ? 'FastAPI Live' : 'Backend offline'}</span>
            </span>

            <button
              type="button"
              onClick={() => navigate('/image-analysis')}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-3.5 py-2 text-xs sm:text-sm font-medium text-white hover:bg-slate-800 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Camera className="h-4 w-4 shrink-0" />
              <span>Analyze Image</span>
            </button>
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-8 py-6 max-w-[1440px] w-full mx-auto">
          <div key={gpsMode}>{children}</div>
        </main>
      </div>

      <BackendSettingsModal />
    </div>
  );
}
