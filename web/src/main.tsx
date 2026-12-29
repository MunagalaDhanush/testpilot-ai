import '@fontsource/b612/400.css';
import '@fontsource/b612/700.css';
import '@fontsource/ibm-plex-mono/latin-400.css';
import '@fontsource/ibm-plex-mono/latin-700.css';
import { createRoot } from 'react-dom/client';
import { App } from './App.tsx';
import { ErrorScreen } from './components/ErrorScreen.tsx';
import './styles/base.css';
import './styles/home.css';
import './styles/work.css';

createRoot(document.getElementById('root')!).render(<ErrorScreen><App /></ErrorScreen>);
