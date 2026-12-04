/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['var(--font-sans)', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
        mono: ['var(--font-mono)', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      colors: {
        canvas: '#FAF9F7',
        surface: {
          DEFAULT: '#FFFFFF',
          subtle: '#F4F2EE',
          muted: '#ECEAE4',
        },
        ink: {
          DEFAULT: '#141413',
          secondary: '#57534E',
          muted: '#78716C',
          subtle: '#A8A29E',
        },
        line: {
          DEFAULT: '#E6E4DF',
          strong: '#D6D3CC',
        },
        sidebar: {
          DEFAULT: '#111214',
          surface: '#191B1F',
          border: '#24272D',
          muted: '#8E95A2',
        },
        brand: {
          50: '#EFF4FF',
          100: '#DBE7FE',
          200: '#BFD4FE',
          500: '#2563EB',
          600: '#1D4ED8',
          700: '#1E40AF',
          800: '#1E3A8A',
          900: '#172554',
          950: '#0F172A',
        },
      },
      boxShadow: {
        card: '0 1px 2px 0 rgba(20, 20, 19, 0.04)',
        'card-hover': '0 4px 12px -2px rgba(20, 20, 19, 0.07), 0 1px 2px 0 rgba(20, 20, 19, 0.04)',
        dialog: '0 20px 50px -12px rgba(17, 18, 20, 0.25), 0 4px 16px -4px rgba(17, 18, 20, 0.1)',
      },
    },
  },
  plugins: [],
};
