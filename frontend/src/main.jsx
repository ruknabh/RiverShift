
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import "leaflet/dist/leaflet.css";

import App from './App.jsx';
import './styles/global.css';


// Mount the React application inside the root HTML element.
createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>
);
