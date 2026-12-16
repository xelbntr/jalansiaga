import 'leaflet/dist/leaflet.css';
import './app.css';
import { mount } from 'svelte';
import App from './App.svelte';

const target = document.getElementById('app');
if (!target) {
  throw new Error('Root element #app tidak ditemukan.');
}

const app = mount(App, { target });

export default app;
