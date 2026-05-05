import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: {
          DEFAULT: "#F4F1EA",
          alt: "#FBF9F4",
        },
        card: "#FFFFFF",
        ink: {
          DEFAULT: "#0A0E0C",
          2: "#2A2F2C",
        },
        muted: "#6B716F",
        line: "#E8E3D8",
        accent: {
          DEFAULT: "#0E7C4E",
          2: "#15A66B",
          glow: "#B8E5CF",
        },
        warn: "#C46B1E",
      },
      fontFamily: {
        display: ['"Cabinet Grotesk"', "ui-sans-serif", "system-ui", "sans-serif"],
        sans: ['"General Sans"', "ui-sans-serif", "system-ui", "sans-serif"],
      },
      boxShadow: {
        sm: "0 1px 2px rgba(15, 30, 20, 0.04)",
        md: "0 8px 24px -8px rgba(15, 30, 20, 0.08), 0 2px 6px rgba(15, 30, 20, 0.04)",
        lg: "0 24px 48px -16px rgba(15, 60, 35, 0.12), 0 4px 12px rgba(15, 30, 20, 0.04)",
        btn: "0 1px 0 rgba(255,255,255,0.1) inset, 0 6px 18px rgba(10, 14, 12, 0.22)",
        "btn-hover": "0 1px 0 rgba(255,255,255,0.1) inset, 0 10px 24px rgba(10, 14, 12, 0.3)",
      },
      borderRadius: {
        xl: "14px",
        "2xl": "20px",
      },
      animation: {
        "pulse-soft": "pulseSoft 1.6s ease-in-out infinite",
        "flash-green": "flashGreen 1.4s ease",
      },
      keyframes: {
        pulseSoft: {
          "0%, 100%": { opacity: "1", transform: "scale(1)" },
          "50%": { opacity: "0.6", transform: "scale(1.3)" },
        },
        flashGreen: {
          "0%, 100%": { backgroundColor: "#FFFFFF" },
          "50%": { backgroundColor: "#E5F5EC" },
        },
      },
    },
  },
  plugins: [],
};

export default config;
