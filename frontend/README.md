# Multi-Agent Research Assistant - Frontend

A modern React frontend for the AI-powered research orchestration system. Built with Vite, React 18, and responsive CSS.

## Features

- **Clean UI** — Deep navy (#0f172a) and white color scheme with Inter font
- **Topic Input** — Large input field with animated search button
- **Live Progress** — Real-time agent pipeline visualization with 4-step stepper
- **Report Viewer** — Displays research results with summary, claims, fact checks, and citations
- **Citation Cards** — Interactive cards with domain badges and direct source links
- **PDF Download** — Download generated research reports as PDF
- **Fully Responsive** — Mobile-friendly design that works on all devices
- **Error Handling** — Friendly error messages with retry functionality

## Quick Start

### Prerequisites
- Node.js 16+ and npm

### Installation

```bash
# Install dependencies
npm install
```

### Development

```bash
# Start development server (Vite hot-reload on http://localhost:5173)
npm run dev
```

The frontend will automatically proxy API calls to `http://localhost:8080` (backend).

### Environment Configuration

Create a `.env.local` file in the frontend directory:

```env
# Backend API URL
VITE_API_URL=http://localhost:8080
```

Or use the default (localhost:8080).

### Production Build

```bash
# Build for production
npm run build

# Preview production build locally
npm run preview
```

Output files are in the `dist/` directory.

## Project Structure

```
frontend/
├── src/
│   ├── App.jsx                 # Main app component with state management
│   ├── App.css                 # Global app styles
│   ├── main.jsx                # Entry point
│   └── components/
│       ├── TopicInput.jsx      # Research topic input with submit
│       ├── TopicInput.css
│       ├── AgentProgress.jsx   # 4-step pipeline status stepper
│       ├── AgentProgress.css
│       ├── ReportViewer.jsx    # Final report display
│       ├── ReportViewer.css
│       ├── CitationCard.jsx    # Individual source citation card
│       └── CitationCard.css
├── index.html                  # HTML entry point with Google Fonts
├── package.json
├── vite.config.js              # Vite configuration
└── .env.example                # Environment variables template
```

## Component Overview

### TopicInput.jsx
- Displays main heading and subheading
- Text input with animated "Research" button
- Pulsing loading indicator during research
- Error state with retry button
- Keyboard shortcut: Ctrl+Enter to submit

### AgentProgress.jsx
- Vertical stepper showing 4 research stages
- Stages: Searching Web → Fetching Pages → Fact Checking → Exporting Report
- Active step pulses, completed steps show green checkmark
- Polls `/status/{session_id}` every 2 seconds for updates
- Smooth animations and transitions

### ReportViewer.jsx
- Displays final research report with fade-in animation
- Sections:
  - **Executive Summary** — Formatted paragraphs
  - **Key Findings** — Numbered claim cards
  - **Fact Check Results** — Verdict badges + confidence progress bars
  - **Citations & Sources** — Citation cards grid
  - **Report Metadata** — File path and link
- Download PDF button that opens the report
- "New Research" button to start over

### CitationCard.jsx
- Compact card displaying source information
- Domain badge with color-coded initials
- Clickable URL link to open source in new tab
- Hover lift effect with smooth transitions
- Responsive grid layout

## API Integration

The frontend calls the following backend endpoints:

### POST /research
```json
{
  "topic": "climate change effects on agriculture"
}
```

Response:
```json
{
  "session_id": "uuid",
  "topic": "...",
  "result": {
    "topic": "...",
    "summary": "...",
    "key_claims": [...],
    "fact_check_results": [...],
    "citations": [...],
    "report_path": "..."
  }
}
```

### GET /status/{session_id}
Returns current session status and research progress.

### GET /report/{topic_slug}
Downloads the PDF report file.

## Styling Details

### Color Scheme
- **Background** — #0f172a (deep navy)
- **Cards** — #ffffff (white)
- **Text** — #0f172a (dark), #94a3b8 (light)
- **Primary** — #3b82f6 (blue)
- **Success** — #10b981 (green)
- **Error** — #dc2626 (red)

### Typography
- **Font** — Inter from Google Fonts
- **Headings** — Bold (700)
- **Body** — Regular (400)
- **Weights** — 400, 500, 600, 700

### Responsive Breakpoints
- **Desktop** — Full layout
- **Tablet** — 768px and below
- **Mobile** — 640px and below

## Performance

- **Code Splitting** — Vite automatically chunks code
- **Lazy Loading** — Components load on demand
- **CSS Minification** — Production builds are minified
- **Zero Dependencies** — No UI libraries (pure React + CSS)

## Browser Support

- Chrome/Edge 88+
- Firefox 78+
- Safari 12+
- Mobile browsers (iOS Safari, Chrome Mobile)

## Development Tips

1. **Hot Module Reloading** — Vite automatically reloads on file changes
2. **CSS Debugging** — All CSS is plain CSS (no preprocessor needed)
3. **API Proxy** — Vite proxies `/api/*` calls to backend
4. **Environment Variables** — Prefix with `VITE_` to access in frontend

## Troubleshooting

### API Connection Failed
- Ensure backend is running on http://localhost:8080
- Check VITE_API_URL environment variable
- Verify CORS is enabled on backend

### Styles Not Loading
- Clear browser cache (Ctrl+Shift+Delete)
- Check browser console for CSS errors
- Verify CSS files are in components/ directory

### Build Errors
- Run `npm install` again
- Delete `node_modules` and `.vite` cache
- Ensure Node.js version 16+

## License

MIT
