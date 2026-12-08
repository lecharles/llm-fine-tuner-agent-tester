import { NavLink } from "react-router-dom";
import {
    SlidersHorizontal, Route, Database, Cpu, Box, Columns3, Sparkles, Cable, Library, History, Settings,
    PanelLeftClose, PanelLeft, Moon, Sun, MonitorSmartphone, Search, BookOpen,
} from "lucide-react";
import UserMenu from "./UserMenu";
import type { ThemeChoice } from "../theme";

type Props = {
    collapsed: boolean;
    onToggleCollapse: () => void;
    theme: ThemeChoice;
    onToggleTheme: () => void;
};

// S68: the sidebar's search trigger. It only dispatches the shell event the
// CommandPalette listens for — button and ⌘K key open exactly the same thing.
const openPalette = () => window.dispatchEvent(new Event("llmtuner:open-palette"));

// S101: the cycle is system → light → dark (see theme.nextChoice). This map
// only words the aria-label ("switch to the X theme") — the label under the
// icon names the CURRENT choice, never the next one, to avoid lie-on-click.
const NEXT_LABEL: Record<ThemeChoice, string> = {
    system: "light",
    light: "dark",
    dark: "system",
};

// Each destination carries its own accent, so the sidebar reads as a color-coded
// map. Red and coral are deliberately absent here: they mean delete and hosted.
const NAV = [
    { to: "/welcome", label: "Welcome", Icon: Sparkles, color: "var(--accent-guide)" },
    { to: "/get-started", label: "Get started", Icon: Route, color: "var(--accent-guide)" },
    { to: "/guides", label: "Guides", Icon: BookOpen, color: "var(--accent-guide)" },
    { to: "/datasets", label: "Datasets", Icon: Database, color: "var(--info)" },
    { to: "/train", label: "Train", Icon: Cpu, color: "var(--warning)" },
    { to: "/history", label: "History", Icon: History, color: "var(--info)" },
    { to: "/models", label: "Models", Icon: Box, color: "var(--success)" },
    { to: "/compare", label: "Compare", Icon: Columns3, color: "var(--primary)" },
    { to: "/library", label: "Library", Icon: Library, color: "var(--info)" },
    { to: "/bridge", label: "Bridge", Icon: Cable, color: "var(--accent-guide)" },
    { to: "/settings", label: "Settings", Icon: Settings, color: "var(--info)" },
];

export default function Sidebar({ collapsed, onToggleCollapse, theme, onToggleTheme }: Props) {
    return (
        <aside className="sidebar">
            <div className="sidebar-head">
                <div className="brand">
                    <span className="brand-mark">
                        <SlidersHorizontal size={14} style={{ color: "var(--primary)" }} />
                    </span>
                    <span className="brand-name">LLM Tuner</span>
                </div>
                <button
                    className="icon-btn"
                    onClick={onToggleCollapse}
                    aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                >
                    {collapsed ? <PanelLeft size={16} /> : <PanelLeftClose size={16} />}
                </button>
            </div>

            <button
                className="palette-trigger"
                onClick={openPalette}
                aria-label="Search (Ctrl or Command + K)"
                title={collapsed ? "Search (⌘K)" : undefined}
            >
                <Search size={16} style={{ color: "var(--primary)" }} />
                <span className="nav-label">Search</span>
                <span className="palette-kbd">⌘K</span>
            </button>

            <nav className="nav">
                {NAV.map(({ to, label, Icon, color }) => (
                    <NavLink key={to} to={to} className="nav-link" title={collapsed ? label : undefined}>
                        <Icon size={16} style={{ color }} />
                        <span className="nav-label">{label}</span>
                    </NavLink>
                ))}
            </nav>

            <div className="sidebar-foot">
                {/* S101: three choices instead of a binary flip — system
                    (follow the OS), light, dark. Labels read the CHOICE, not
                    the resolved paint, so "System" is honest even when the OS
                    says dark. */}
                <button
                    className="theme-toggle"
                    onClick={onToggleTheme}
                    aria-label={`Theme: ${theme}. Activate to switch to the ${NEXT_LABEL[theme]} theme.`}
                    title="Theme: system → light → dark"
                >
                    {theme === "dark" ? <Moon size={15} /> : theme === "light" ? <Sun size={15} /> : <MonitorSmartphone size={15} />}
                    <span className="theme-label">
                        {theme === "dark" ? "Dark" : theme === "light" ? "Light" : "System"}
                    </span>
                    <span className="switch" />
                </button>
                <UserMenu />
            </div>
        </aside>
    );
}