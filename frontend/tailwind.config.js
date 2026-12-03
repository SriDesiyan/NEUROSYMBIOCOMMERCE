/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#060c18',
          900: '#0b1526',
          800: '#112038',
          700: '#192d4d',
        },
        tealx: {
          600: '#0d9488',
          500: '#14b8a6',
          400: '#2dd4bf',
        },
        cyanx: {
          500: '#06b6d4',
          400: '#22d3ee',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'Segoe UI', 'sans-serif'],
        mono: ['JetBrains Mono', 'Cascadia Code', 'monospace'],
      },
    },
  },
  plugins: [],
}
