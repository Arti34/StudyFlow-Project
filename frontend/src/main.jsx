import React from 'react';
import { createRoot } from 'react-dom/client';
import createStudyFlowApp from './StudyFlow.jsx';
import './styles.css';
const App=createStudyFlowApp(React);
createRoot(document.getElementById('root')).render(<App/>);
