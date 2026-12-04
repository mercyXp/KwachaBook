export const THEME_STORAGE_KEY = "kwachabook.theme";

export const themeInitScript = `(function(){try{var k="kwachabook.theme";var s=localStorage.getItem(k);var t=s==="light"||s==="dark"?s:(window.matchMedia("(prefers-color-scheme: light)").matches?"light":"dark");var e=document.documentElement;e.setAttribute("data-theme",t);e.style.colorScheme=t;document.cookie=k+"="+t+";path=/;max-age=31536000;SameSite=Lax";}catch(err){document.documentElement.setAttribute("data-theme","dark");}})();`;

export type ThemeName = "light" | "dark";

export function applyTheme(theme: ThemeName) {
  const root = document.documentElement;
  root.setAttribute("data-theme", theme);
  root.style.colorScheme = theme;
  localStorage.setItem(THEME_STORAGE_KEY, theme);
  document.cookie = `${THEME_STORAGE_KEY}=${theme};path=/;max-age=31536000;SameSite=Lax`;
}

export function currentTheme(): ThemeName {
  return document.documentElement.dataset.theme === "light" ? "light" : "dark";
}
