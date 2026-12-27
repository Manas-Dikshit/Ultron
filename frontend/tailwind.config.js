/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{js,ts,jsx,tsx}", "./components/**/*.{js,ts,jsx,tsx}", "./lib/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "#080B12",
        foreground: "#E8EDF5",
        card: "#151D2B",
        border: "#293548",
        primary: "#5B8CFF",
        "primary-surface": "#37C6D0",
        positive: "#42C98B",
        warning: "#E8B45A",
        critical: "#EF6471",
        muted: "#69778E",
      },
    },
  },
  plugins: [],
};
