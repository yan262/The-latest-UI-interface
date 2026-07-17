export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{vue,js}'],
  theme: {
    extend: {
      colors: {
        clinical: {
          blue: '#4EA3D8',
          blueSoft: '#EEF8FD',
          pink: '#F8DDE7',
          coral: '#F9735B',
          ink: '#1F2A37'
        }
      },
      boxShadow: {
        clinical: '0 18px 46px rgba(25, 93, 128, 0.12)'
      }
    }
  },
  plugins: []
}
