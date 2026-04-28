/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        job:  '#1E3A5F',
        loan: '#1A4731',
        cream: '#F5F0E7',
        paper: '#FDFAF7',
        ink:   '#1A1410',
        rule:  '#DDD5C8',
      },
      fontFamily: {
        serif: ['"Libre Baskerville"', 'Georgia', 'serif'],
        mono:  ['"DM Mono"', 'monospace'],
      },
    },
  },
  plugins: [],
}
