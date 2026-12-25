/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      colors: {
        studio: {
          950: '#070A10',
          900: '#0B1018',
          850: '#101723',
          800: '#162030',
          700: '#243146',
        },
        okabe: {
          amber: '#E69F00',
          sky: '#56B4E9',
          teal: '#009E73',
          yellow: '#F0E442',
          blue: '#0072B2',
          vermilion: '#D55E00',
        },
      },
    },
  },
  plugins: [],
};
