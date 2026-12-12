/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        terminal: {
          bg: "#0a0c0e",
          panel: "#111418",
          elevated: "#171c22",
          border: "#222831",
          amber: "#ff9900",
          green: "#00d084",
          red: "#ff4d4d",
          cyan: "#38bdf8",
          muted: "#6b7280",
          text: "#e5e7eb",
        },
      },
      fontFamily: {
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
        sans: ['"Inter"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
