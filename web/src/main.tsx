import React from 'react'
import ReactDOM from 'react-dom/client'
import 'tdesign-react/es/style/index.css'
import './styles.css'
import { App } from './App'

const container = document.getElementById('root')
if (!container) {
  throw new Error('root container missing')
}

ReactDOM.createRoot(container).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
