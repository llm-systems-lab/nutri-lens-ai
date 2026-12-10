import { extendTheme, type ThemeConfig } from "@chakra-ui/react";

const config: ThemeConfig = {
  initialColorMode: "light",
  useSystemColorMode: false,
};

/**
 * NutriLens design system.
 *
 * Emerald-forward food-tech identity: rich emerald (#087F5B) for primary actions, deep forest
 * (#064E3B) as the secondary, and fresh lime (#C5E86C) used sparingly for highlights. Warm
 * off-white in light mode, deep charcoal with muted forest surfaces in dark mode, and charcoal
 * text (never pure black). Categorical macro colors stay distinct for data legibility.
 */
const theme = extendTheme({
  config,
  fonts: {
    heading: `"Sora", -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif`,
    body: `"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif`,
  },
  fontSizes: {
    "2xs": "0.6875rem",
  },
  colors: {
    brand: {
      50: "#E7F5EF",
      100: "#C9EADD",
      200: "#9BD7BF",
      300: "#6CC4A1",
      400: "#34A981",
      500: "#087F5B",
      600: "#066B4B",
      700: "#05563C",
      800: "#064E3B",
      900: "#04392C",
    },
    lime: {
      50: "#F6FBE4",
      100: "#EDF7C9",
      200: "#E1F2A4",
      300: "#D6EC80",
      400: "#C5E86C",
      500: "#AFD54A",
      600: "#93B838",
    },
    protein: { 50: "#EAF1FF", 300: "#9CB9FF", 400: "#6E9BFF", 500: "#4F7FE6", 600: "#3560C4" },
    carbs: { 50: "#FEF3DE", 300: "#FBD27F", 400: "#F7B84B", 500: "#E29A1A", 600: "#B87A10" },
    fat: { 50: "#FFEAF2", 300: "#F7A7C6", 400: "#F47BAF", 500: "#D9437C", 600: "#B8305F" },
  },
  semanticTokens: {
    colors: {
      "app.bg": { default: "#F8F9F5", _dark: "#101312" },
      "app.bgAlt": { default: "#EEF2EA", _dark: "#141917" },
      surface: { default: "#FFFFFF", _dark: "#16201C" },
      surfaceRaised: { default: "#FFFFFF", _dark: "#1B2722" },
      surfaceSunken: { default: "#F0F3EC", _dark: "#111714" },
      "app.text": { default: "#1F2422", _dark: "#EDF2EE" },
      "app.muted": { default: "#5C6A62", _dark: "#9DB0A6" },
      "app.subtle": { default: "#7A8A80", _dark: "#6E7F76" },
      "app.border": { default: "#DCE6DC", _dark: "#26332C" },
      "app.borderStrong": { default: "#C8D6C8", _dark: "#33423A" },
      "brand.solid": { default: "#087F5B", _dark: "#0A9367" },
      "brand.contrast": { default: "#FFFFFF", _dark: "#04120C" },
      "brand.soft": { default: "#E7F5EF", _dark: "rgba(8,127,91,0.20)" },
      "brand.softText": { default: "#066B4B", _dark: "#8FD9BE" },
      "brand.deep": { default: "#064E3B", _dark: "#0A5F49" },
      "lime.soft": { default: "#EDF7C9", _dark: "rgba(197,232,108,0.16)" },
      "lime.softText": { default: "#4C5A16", _dark: "#D9EE9B" },
      "warn.soft": { default: "#FEF3DE", _dark: "rgba(226,154,26,0.18)" },
      "danger.soft": { default: "#FBE3E1", _dark: "rgba(214,72,58,0.18)" },
    },
  },
  radii: {
    xl: "0.875rem",
    "2xl": "1.125rem",
    "3xl": "1.5rem",
  },
  shadows: {
    soft: "0 1px 2px rgba(15,24,20,0.05), 0 10px 30px -16px rgba(15,24,20,0.22)",
    lifted: "0 24px 60px -28px rgba(15,24,20,0.45)",
    inset: "inset 0 1px 0 rgba(255,255,255,0.04)",
  },
  styles: {
    global: {
      "html, body": {
        bg: "app.bg",
        color: "app.text",
        WebkitFontSmoothing: "antialiased",
        textRendering: "optimizeLegibility",
      },
      "*::selection": { bg: "rgba(8,127,91,0.22)" },
      "*::-webkit-scrollbar": { width: "10px", height: "10px" },
      "*::-webkit-scrollbar-thumb": {
        bg: "app.borderStrong",
        borderRadius: "full",
        border: "2px solid transparent",
        backgroundClip: "content-box",
      },
      "@keyframes nutrilens-spin": {
        from: { transform: "rotate(0deg)" },
        to: { transform: "rotate(360deg)" },
      },
      "@keyframes nutrilens-pulse": {
        "0%": { transform: "scale(0.9)", opacity: 0.55 },
        "50%": { transform: "scale(1.08)", opacity: 1 },
        "100%": { transform: "scale(0.9)", opacity: 0.55 },
      },
    },
  },
  components: {
    Button: {
      baseStyle: { fontWeight: 600, borderRadius: "xl", letterSpacing: "-0.01em" },
      variants: {
        solid: {
          bg: "brand.solid",
          color: "brand.contrast",
          boxShadow: "0 10px 24px -12px rgba(8,127,91,0.65)",
          _hover: { _disabled: { bg: "brand.solid" }, bg: "brand.600", transform: "translateY(-1px)" },
          _active: { transform: "translateY(0)" },
        },
      },
    },
    Card: {
      baseStyle: {
        container: {
          bg: "surface",
          borderWidth: "1px",
          borderColor: "app.border",
          borderRadius: "2xl",
          boxShadow: "soft",
        },
      },
    },
    Tag: {
      baseStyle: { container: { borderRadius: "full", fontWeight: 600 } },
    },
  },
});

export default theme;
