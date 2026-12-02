import React from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter, Route, Routes, Link} from 'react-router-dom';
import './styles/globals.css';
import './styles/theme.css';

const Landing = React.lazy(() => import('./pages/Landing'));
const Documentation = React.lazy(() => import('./pages/Documentation'));
const Workspace = React.lazy(() => import('./pages/Workspace'));

function NotFound() {
  return <main className="docs"><h1>Page not found</h1><p>This page does not exist.</p><Link className="button primary" to="/workspace">Open workspace</Link></main>;
}

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <React.Suspense fallback={<div className="center">Loading Cortex…</div>}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/docs" element={<Documentation />} />
        <Route path="/workspace" element={<Workspace />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
      </React.Suspense>
    </BrowserRouter>
  </React.StrictMode>,
);
