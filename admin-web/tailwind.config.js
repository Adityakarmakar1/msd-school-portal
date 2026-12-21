/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: '#102A42',
        headerDeep: '#0B1F33',
        gold: '#D89A15',
        goldLight: '#F4BA35',
        onPrimary: '#18212D',
        accentText: '#8A5900',
        accentSurface: '#FFF3D3',
        appbg: '#F5F7FA',
        ink: '#162234',
        secondary: '#526174',
        outline: '#E1E6ED',
        success: '#26834D',
        danger: '#B42318',
      },
      fontFamily: {
        sans: ['Roboto', 'system-ui', '-apple-system', '"Segoe UI"', 'Arial', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
