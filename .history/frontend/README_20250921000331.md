# Shorai Frontend - AI-Powered Student Portfolio Generator

A stunning React + Vite frontend that transforms GitHub profiles into beautiful student portfolios using AI.

## 🎯 Features

- **Dark-Themed UI**: Modern, professional interface with smooth animations
- **GitHub Integration**: Enter any GitHub username to generate portfolios
- **Live Preview**: Real-time rendering of generated React components
- **Code Export**: Download or copy generated portfolio code
- **Responsive Design**: Works perfectly on all devices
- **Error Handling**: Graceful error messages with helpful suggestions
- **Loading States**: Beautiful animated loading indicators

## 🛠️ Tech Stack

- **React 18** - Modern React with hooks
- **Vite** - Lightning-fast build tool
- **Tailwind CSS** - Utility-first styling
- **Framer Motion** - Smooth animations
- **react-live** - Dynamic component rendering
- **Axios** - HTTP client for API calls
- **Lucide React** - Beautiful icons

## 📂 Project Structure

```
frontend/
├── src/
│   ├── App.jsx                 # Main application component
│   ├── main.jsx               # React entry point
│   ├── api/
│   │   └── shoraiClient.js    # Backend API integration
│   ├── components/
│   │   ├── InputForm.jsx      # GitHub username input form
│   │   ├── LoadingSpinner.jsx # Animated loading component
│   │   └── LivePreview.jsx    # Live portfolio preview
│   ├── styles/
│   │   └── globals.css        # Global styles and Tailwind setup
│   └── utils/
│       └── errorUtils.js      # Error handling utilities
├── index.html                 # HTML template
├── package.json              # Dependencies and scripts
├── vite.config.js            # Vite configuration
├── tailwind.config.js        # Tailwind CSS configuration
├── postcss.config.js         # PostCSS configuration
├── .env                      # Environment variables
└── .env.example              # Environment template
```

## 🚀 Quick Start

### 1. Install Dependencies

```bash
cd frontend
npm install
```

### 2. Configure Environment

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your backend URL
VITE_API_BASE_URL=http://localhost:8000
```

### 3. Start Development Server

```bash
npm run dev
```

The frontend will be available at **http://localhost:3000**

## 🎨 UI Components

### InputForm
- Animated GitHub username input
- Real-time validation
- Example username suggestions
- Smooth Framer Motion transitions

### LoadingSpinner
- Multi-step progress indicator
- Dynamic loading messages
- Beautiful circular progress bar
- Floating particle animations

### LivePreview
- Real-time component rendering with react-live
- Toggle between preview and code view
- Copy/download functionality
- Responsive preview with browser frame

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `VITE_API_BASE_URL` | Backend API URL | `http://localhost:8000` |
| `VITE_APP_TITLE` | Application title | `Shorai - AI Portfolio Generator` |
| `VITE_APP_DESCRIPTION` | App description | Portfolio generator description |

### Tailwind Configuration

Custom theme with:
- **Primary colors**: Blue/indigo theme
- **Dark mode**: Enabled by default
- **Animations**: Custom fade, slide, and glow effects
- **Typography**: Inter and JetBrains Mono fonts
- **Glass morphism**: Backdrop blur effects

## 🎭 Animations

Powered by Framer Motion:
- **Page transitions**: Smooth component mounting/unmounting
- **Hover effects**: Interactive button and card animations
- **Loading states**: Rotating spinners and progress indicators
- **Error states**: Shake and bounce animations
- **Form interactions**: Focus and validation animations

## 🔌 API Integration

### Backend Communication

```javascript
// Generate portfolio
const result = await shoraiAPI.generatePortfolio(username);

// Response structure
{
  portfolioData: { ... },    // Structured portfolio content
  componentCode: "...",      // React component string
  metadata: { ... }          // Generation metadata
}
```

### Error Handling

Comprehensive error categorization:
- **User not found**: GitHub profile doesn't exist
- **Rate limits**: API quota exceeded
- **Network errors**: Connection issues
- **Timeouts**: Long generation times
- **Data errors**: Invalid responses

## 🎯 User Flow

1. **Landing Page**: User sees animated input form
2. **Username Entry**: Real-time validation and suggestions
3. **Generation**: Beautiful loading states with progress
4. **Preview**: Live portfolio preview with code toggle
5. **Export**: Download or copy generated code

## 🎨 Design System

### Color Palette
- **Primary**: Blue (`#0ea5e9`)
- **Secondary**: Purple (`#8b5cf6`)
- **Success**: Green (`#10b981`)
- **Warning**: Yellow (`#f59e0b`)
- **Error**: Red (`#ef4444`)
- **Gray scale**: From `#f8fafc` to `#020617`

### Typography
- **Headings**: Inter, bold
- **Body**: Inter, regular
- **Code**: JetBrains Mono

### Spacing
- Consistent 8px grid system
- Responsive breakpoints
- Container max-widths

## 📱 Responsive Design

- **Mobile First**: Optimized for mobile devices
- **Tablet**: Improved layouts for medium screens
- **Desktop**: Full-featured experience
- **Large Screens**: Optimized for 4K displays

## 🔍 Performance

- **Code Splitting**: Automatic route-based splitting
- **Lazy Loading**: Components loaded on demand
- **Optimized Builds**: Vite's fast bundling
- **Asset Optimization**: Automatic image optimization
- **Caching**: Browser caching for static assets

## 🧪 Development

### Available Scripts

```bash
# Development server
npm run dev

# Production build
npm run build

# Preview production build
npm run preview

# Lint code
npm run lint
```

### Development Tips

1. **Hot Reload**: Changes reflect instantly
2. **Error Overlay**: Clear error messages
3. **DevTools**: React and Redux DevTools support
4. **Console Logging**: Comprehensive API logging

## 🚀 Deployment

### Build for Production

```bash
npm run build
```

### Deployment Platforms

**Vercel** (Recommended):
```bash
npm i -g vercel
vercel --prod
```

**Netlify**:
```bash
npm run build
# Upload dist/ folder to Netlify
```

**GitHub Pages**:
```bash
npm run build
# Deploy dist/ folder to gh-pages branch
```

## 🔧 Customization

### Themes

Modify `tailwind.config.js` for custom themes:

```javascript
theme: {
  extend: {
    colors: {
      primary: {
        // Your custom primary colors
      }
    }
  }
}
```

### Animations

Add custom animations in `globals.css`:

```css
@keyframes customAnimation {
  /* Your keyframes */
}

.custom-animate {
  animation: customAnimation 1s ease-in-out;
}
```

## 🐛 Troubleshooting

### Common Issues

1. **Backend Connection**
   - Ensure backend is running on port 8000
   - Check CORS configuration
   - Verify API_BASE_URL in .env

2. **Build Errors**
   - Clear node_modules and reinstall
   - Check Node.js version (16+)
   - Verify all dependencies

3. **Styling Issues**
   - Ensure Tailwind is properly configured
   - Check for conflicting CSS
   - Verify PostCSS setup

### Performance Issues

1. **Slow Loading**
   - Check network tab for large assets
   - Optimize images and fonts
   - Enable compression

2. **Memory Leaks**
   - Check for unsubscribed event listeners
   - Verify component cleanup
   - Use React DevTools Profiler

## 📄 License

This project is part of the Shorai student portfolio generator system.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## 📞 Support

- **Issues**: Report bugs via GitHub Issues
- **Documentation**: Check the README files
- **Discussions**: Use GitHub Discussions for questions

---

Built with ❤️ for students everywhere!
