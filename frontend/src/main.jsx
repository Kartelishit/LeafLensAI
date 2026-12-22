import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.jsx';
import './index.css';
import './polish.css';
import './polish2.css';
import './polish3.css';
import './premium.css';
import './perf.css';
createRoot(document.getElementById('root')).render(<React.StrictMode><App /></React.StrictMode>);

fetch((import.meta.env.VITE_API_BASE || 'https://leaflensai.onrender.com') + '/health').catch(() => {});
