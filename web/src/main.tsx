import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { Api } from './api';
import { App } from './App';
import './styles.css';

const TOKEN = 'token';

/** From the address the service printed. Taken out of it at once, and kept for a reload of this tab. */
function readToken(): string {
  const given = new URLSearchParams(window.location.hash.slice(1)).get('token');
  if (given) {
    window.sessionStorage.setItem(TOKEN, given);
    window.history.replaceState(null, '', window.location.pathname);
  }
  return window.sessionStorage.getItem(TOKEN) ?? '';
}

const token = readToken();

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App api={token ? new Api(token) : null} />
  </StrictMode>,
);
