import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from "react-router-dom";
import App from './App.tsx'
import './theme.css'
import { applyTheme, readChoice } from './theme'

// S101: paint the saved/OS theme BEFORE the first render so every page —
// including the unauthenticated login/signup screens, which live outside
// Layout — starts on the right tokens (no dark flash for light-OS users).
applyTheme(readChoice());
// Follow the OS while the tab is open (only meaningful for the "system"
// choice; applyTheme re-reads it, so an explicit pick is never overridden).
window
    .matchMedia("(prefers-color-scheme: light)")
    .addEventListener("change", () => applyTheme(readChoice()));

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
)
