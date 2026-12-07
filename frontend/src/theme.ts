// S101: theme coherence — one owner for the theme lifecycle.
//
// Before this module the theme was a two-state "dark" | "light" toggle owned
// by Layout: auth pages (login/signup, outside the shell) always rendered
// dark regardless of the saved choice, "dark" was a hard default that ignored
// the OS, and the branded /docs pages (S100) had no way to know what the user
// was actually looking at. This file fixes all three:
//
// - three choices: "system" (follows prefers-color-scheme — the new default),
//   "light", "dark". The old localStorage key is reused, so an explicit
//   pre-S101 choice survives the upgrade byte-for-byte.
// - applyTheme() is called from main.tsx BEFORE React mounts, so the very
//   first paint on any page — including login/signup — carries the right
//   tokens (no dark-flash for light-OS users).
// - the resolved theme is mirrored into a same-site cookie that the backend
//   docs routes (core/docs_theme.py) read to serve the matching Swagger/ReDoc
//   palette. No secrets in it; it is one of exactly two literals.
//
// No dependencies, no new CSS: theme.css already owns the [data-theme] blocks.

export type ThemeChoice = "system" | "light" | "dark";
export type Theme = "light" | "dark";

const STORAGE_KEY = "theme";
export const THEME_COOKIE = "llmtuner_theme";
// A year: the mirror only needs to outlive a docs visit; the localStorage
// choice remains the source of truth.
const COOKIE_MAX_AGE = 60 * 60 * 24 * 365;

// OS preference, read live (never cached — laptops change light all day).
export function systemTheme(): Theme {
    return window.matchMedia("(prefers-color-scheme: light)").matches
        ? "light"
        : "dark";
}

// Normalize whatever sits in localStorage. Legacy values ("dark"/"light")
// keep working; anything unrecognizable (or absent) becomes "system".
export function readChoice(): ThemeChoice {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw === "light" || raw === "dark" ? raw : "system";
}

export function resolveTheme(choice: ThemeChoice): Theme {
    return choice === "system" ? systemTheme() : choice;
}

// Paint: <html data-theme> drives the CSS custom properties; the cookie
// mirrors the RESOLVED value (not the choice) so backend routes get a
// literal "light"/"dark" and never have to know about matchMedia.
export function applyTheme(choice: ThemeChoice): Theme {
    const resolved = resolveTheme(choice);
    document.documentElement.dataset.theme = resolved;
    document.cookie = `${THEME_COOKIE}=${resolved}; path=/; max-age=${COOKIE_MAX_AGE}; SameSite=Lax`;
    return resolved;
}

// The sidebar cycles one button through all three states; each click is a
// deliberate user choice, so "system" is only entered by landing on it, never
// by guessing.
export function nextChoice(current: ThemeChoice): ThemeChoice {
    return current === "system" ? "light" : current === "light" ? "dark" : "system";
}
