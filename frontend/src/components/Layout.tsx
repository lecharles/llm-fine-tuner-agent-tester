import { useEffect, useState } from "react";
import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";
import CommandPalette from "./CommandPalette";
import {
    applyTheme,
    nextChoice,
    readChoice,
    type ThemeChoice,
} from "../theme";

// The app shell. The sidebar renders once here; each page swaps into <main>
// through the router's Outlet. Collapse and theme are state at this level.
// S68: the Command-K palette mounts here, once, so the hotkey works on every
// authenticated page — pages never own it themselves.
// S101: the theme moved out of Layout into theme.ts (main.tsx paints it
// before mount, so auth pages get it too). Layout only owns the interactive
// CYCLE (system → light → dark) and keeps re-applying on change; the old
// localStorage key is untouched, so pre-S101 explicit picks survive.
export default function Layout() {
    const [collapsed, setCollapsed] = useState(false);
    const [theme, setTheme] = useState<ThemeChoice>(readChoice);

    useEffect(() => {
        applyTheme(theme);
    }, [theme]);

    return (
        <div className={`app-shell${collapsed ? " is-collapsed" : ""}`}>
            {/* S19 a11y: first tab stop skips the sidebar and lands in the page. */}
            <a className="skip-link" href="#main-content">Skip to content</a>
            <Sidebar
                collapsed={collapsed}
                onToggleCollapse={() => setCollapsed((c) => !c)}
                theme={theme}
                onToggleTheme={() => setTheme((t) => nextChoice(t))}
            />
            <main className="app-main" id="main-content" tabIndex={-1}>
                <Outlet />
            </main>
            {/* S68: shell-wide search palette (⌘K / Ctrl+K). */}
            <CommandPalette />
        </div>
    );
}
