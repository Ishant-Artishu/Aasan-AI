/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        burgundy: {
          DEFAULT: '#722F37',
          dark: '#572229',
          light: '#8E3F49',
        },
        ivory: {
          DEFAULT: '#FAF6ED',
          dark: '#F1EAD8',
        },
        gold: {
          DEFAULT: '#C5A059',
          light: '#DFC48C',
          dark: '#A4823E',
        },
        emerald: {
          brand: '#15803D',
        },
        amber: {
          brand: '#D97706',
        },
        critical: '#DC2626',
        charcoal: '#202124',
      },
      fontFamily: {
        serif: ['"Playfair Display"', 'Georgia', 'serif'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
