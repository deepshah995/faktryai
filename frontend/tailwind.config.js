const colors = require("tailwindcss/colors");

/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ["class"],
  content: [
    "./src/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "Inter", "system-ui", "sans-serif"],
        display: ["var(--font-display)", "Plus Jakarta Sans", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "JetBrains Mono", "ui-monospace", "monospace"],
      },
      colors: {
        // Warm food-industry palette: remap cool defaults so every existing utility class warms up.
        slate: colors.stone,
        blue: colors.orange,
        sky: colors.amber,
        indigo: { ...colors.orange, 500: "#d9772b", 600: "#c2641c", 700: "#a15016" },
        emerald: {
          50: "#f4f8ec", 100: "#e5efd0", 200: "#cbe0a4", 300: "#abcc73", 400: "#8eb64b",
          500: "#74993a", 600: "#5d7e2d", 700: "#496326", 800: "#3c5023", 900: "#334420", 950: "#1b2a0f",
        },
        stonebg: "#FBF6EE",
        stonesoft: "#FDF9F2",
        hairline: "#EDE3D3",
        ink: "#2B1D12",
        inkmuted: "#6F5E50",
        inksubtle: "#97877A",
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        primary: {
          DEFAULT: "hsl(var(--primary))",
          foreground: "hsl(var(--primary-foreground))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary))",
          foreground: "hsl(var(--secondary-foreground))",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive))",
          foreground: "hsl(var(--destructive-foreground))",
        },
        muted: {
          DEFAULT: "hsl(var(--muted))",
          foreground: "hsl(var(--muted-foreground))",
        },
        accent: {
          DEFAULT: "hsl(var(--accent))",
          foreground: "hsl(var(--accent-foreground))",
        },
        card: {
          DEFAULT: "hsl(var(--card))",
          foreground: "hsl(var(--card-foreground))",
        },
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
      },
    },
  },
  plugins: [],
};
