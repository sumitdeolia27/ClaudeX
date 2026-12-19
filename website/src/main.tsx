import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'

import './styles/tokens.css'
import './styles/base.css'
import './styles/nav.css'
import './styles/hero.css'
import './styles/sections.css'
import './styles/loop.css'
import './styles/phases.css'
import './styles/editions.css'
import './styles/download.css'
import './styles/start.css'
import './styles/footer.css'
import './styles/reveal.css'
import './styles/responsive.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
